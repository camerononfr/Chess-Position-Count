// Clean-Room Independent C++20 Two-King Exact Counter for Experiment 045 (SPEC_R3.md)
//
// Written strictly from experiments/045-two-king/SPEC_R3.md and SOUNDNESS_PROOF.md alone
// (strict double-blind clean-room protocol: zero contact with counter/ or post_run_job/).
//
// Orthogonal architecture:
//   - Non-removable HARD_CHECK 256-bit unsigned (U256) & sign-magnitude signed (S256) arithmetic
//     and checked __int128 DP accumulators (zero floating-point arithmetic anywhere).
//   - Independently constructed & Myhill-Nerode minimized Mode A DFAs:
//       * Unified 45-state DFA (exact minK in 0..6 across all 7^8 = 5,764,801 sequences)
//       * Per-cap binary failure DFAs DFA_fail[c] for c = 1..5 (exact minK > c)
//   - Unified 8-file left-to-right 3-bit outward ray automaton (handling all 8 rays from s_k
//     with exact s_K ray truncation L_r(s_k, s_K), zero 15,552-tuple explosion) + independent
//     direct ray-tuple enumerator in --selftest for 0-digit cross-verification!
//   - Dual orthogonal B2 implementations:
//       * Primary: Signed Local Inclusion-Exclusion ((-1)^|v| * gamma_r(|u|)) directly in the
//         8-file DP with sound promotion lower-bound pruning W'_min(v) + wP <= 8, B'_min(u) + bP <= 8
//         and 3-stage contraction (eliminating (ko, kd, v) then (kp, u) then Free(e0', e1')).
//       * Orthogonal self-check: Direct k_np = 0 + k_np = 1 partition (Theorem 3.4(1)) via
//         Active-Cell DP + BBank_minus1[5], cross-checked digit-for-digit in --selftest!
//
// Compile (out-of-tree binary, single-threaded via run_capped.ps1 -Slot B):
//   D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++20 -Wall -Wextra -static ^
//       experiments\045-two-king\verify_exact\clean_twoking_counter.cpp ^
//       -o D:\tools\tmp\045\v_exact\clean_twoking_counter.exe

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>

// Non-removable runtime safety check (immune to -DNDEBUG)
#define HARD_CHECK(cond, msg)                                                           \
    do {                                                                                \
        if (!(cond)) {                                                                  \
            std::fprintf(stderr, "HARD_CHECK FAILED at %s:%d: %s\n", __FILE__, __LINE__, \
                         (msg));                                                        \
            std::fflush(stderr);                                                        \
            std::abort();                                                               \
        }                                                                               \
    } while (0)

using u64 = uint64_t;
using i64 = int64_t;
using u128 = unsigned __int128;
using i128 = __int128;

// Checked i128 addition and multiplication (bounds well below 2^120)
static inline i128 i128_add_checked(i128 a, i128 b) {
    static constexpr i128 LIM = (static_cast<i128>(1) << 120);
    i128 res = a + b;
    HARD_CHECK(res > -LIM && res < LIM, "i128_add_checked overflow");
    return res;
}

static inline i128 i128_mul_checked(i128 a, i128 b) {
    if (a == 0 || b == 0) return 0;
    static constexpr u128 LIM = (static_cast<u128>(1) << 120);
    static constexpr u128 FAST_HALF = (static_cast<u128>(1) << 60);
    static constexpr u128 FAST_A = (static_cast<u128>(1) << 96);
    static constexpr u128 FAST_B = (static_cast<u128>(1) << 24);
    u128 ua = (a < 0) ? static_cast<u128>(-a) : static_cast<u128>(a);
    u128 ub = (b < 0) ? static_cast<u128>(-b) : static_cast<u128>(b);
    if (!((ua < FAST_HALF && ub < FAST_HALF) || (ua < FAST_A && ub < FAST_B) ||
          (ub < FAST_A && ua < FAST_B))) {
        HARD_CHECK(ua <= LIM / ub, "i128_mul_checked overflow");
    }
    u128 p = ua * ub;
    bool neg = (a < 0) ^ (b < 0);
    return neg ? -static_cast<i128>(p) : static_cast<i128>(p);
}

// =============================================================================
// 1. Exact 256-Bit Unsigned (U256) & Sign-Magnitude Signed (S256) Arithmetic
// =============================================================================

struct U256 {
    u64 w[4]{0, 0, 0, 0};

    constexpr U256() = default;
    constexpr explicit U256(u64 v) : w{v, 0, 0, 0} {}
    static U256 from_u128(u128 v) {
        U256 r;
        r.w[0] = static_cast<u64>(v);
        r.w[1] = static_cast<u64>(v >> 64);
        return r;
    }

    bool is_zero() const { return (w[0] | w[1] | w[2] | w[3]) == 0; }

    bool operator==(const U256& o) const {
        return w[0] == o.w[0] && w[1] == o.w[1] && w[2] == o.w[2] && w[3] == o.w[3];
    }
    bool operator!=(const U256& o) const { return !(*this == o); }
    bool operator<(const U256& o) const {
        for (int i = 3; i >= 0; --i) {
            if (w[i] != o.w[i]) return w[i] < o.w[i];
        }
        return false;
    }
    bool operator<=(const U256& o) const { return !(o < *this); }

    static U256 add(const U256& a, const U256& b) {
        U256 r;
        u128 c = 0;
        for (int i = 0; i < 4; ++i) {
            u128 s = static_cast<u128>(a.w[i]) + b.w[i] + c;
            r.w[i] = static_cast<u64>(s);
            c = s >> 64;
        }
        HARD_CHECK(c == 0, "U256::add overflow");
        return r;
    }

    static U256 sub(const U256& a, const U256& b) {
        U256 r;
        u64 borrow = 0;
        for (int i = 0; i < 4; ++i) {
            u128 av = a.w[i];
            u128 bv = static_cast<u128>(b.w[i]) + borrow;
            if (av >= bv) {
                r.w[i] = static_cast<u64>(av - bv);
                borrow = 0;
            } else {
                r.w[i] = static_cast<u64>((static_cast<u128>(1) << 64) + av - bv);
                borrow = 1;
            }
        }
        HARD_CHECK(borrow == 0, "U256::sub underflow");
        return r;
    }

    static U256 mul_u64(const U256& a, u64 m) {
        if (m == 0 || a.is_zero()) return U256(0);
        U256 r;
        u128 c = 0;
        for (int i = 0; i < 4; ++i) {
            u128 p = static_cast<u128>(a.w[i]) * m + c;
            r.w[i] = static_cast<u64>(p);
            c = p >> 64;
        }
        HARD_CHECK(c == 0, "U256::mul_u64 overflow");
        return r;
    }

    static U256 mul_u256(const U256& a, const U256& b) {
        if (a.is_zero() || b.is_zero()) return U256(0);
        u64 tmp[8]{0, 0, 0, 0, 0, 0, 0, 0};
        for (int i = 0; i < 4; ++i) {
            if (a.w[i] == 0) continue;
            u128 c = 0;
            for (int j = 0; j < 4; ++j) {
                u128 cur = static_cast<u128>(a.w[i]) * b.w[j] + tmp[i + j] + c;
                tmp[i + j] = static_cast<u64>(cur);
                c = cur >> 64;
            }
            int k = i + 4;
            while (c != 0) {
                HARD_CHECK(k < 8, "U256::mul_u256 internal limb overflow");
                u128 cur = static_cast<u128>(tmp[k]) + c;
                tmp[k] = static_cast<u64>(cur);
                c = cur >> 64;
                ++k;
            }
        }
        HARD_CHECK((tmp[4] | tmp[5] | tmp[6] | tmp[7]) == 0, "U256::mul_u256 overflow");
        U256 r;
        for (int i = 0; i < 4; ++i) r.w[i] = tmp[i];
        return r;
    }

    static std::pair<U256, u64> divmod_u64(const U256& a, u64 d) {
        HARD_CHECK(d != 0, "U256::divmod_u64 divide by zero");
        U256 q;
        u128 rem = 0;
        for (int i = 3; i >= 0; --i) {
            u128 cur = (rem << 64) | a.w[i];
            q.w[i] = static_cast<u64>(cur / d);
            rem = cur % d;
        }
        return {q, static_cast<u64>(rem)};
    }

    std::string to_dec() const {
        if (is_zero()) return "0";
        static constexpr u64 BASE = 1000000000000000000ULL;  // 10^18
        U256 cur = *this;
        std::vector<u64> chunks;
        while (!cur.is_zero()) {
            auto [q, r] = divmod_u64(cur, BASE);
            chunks.push_back(r);
            cur = q;
        }
        std::ostringstream oss;
        oss << chunks.back();
        for (int i = static_cast<int>(chunks.size()) - 2; i >= 0; --i) {
            oss << std::setw(18) << std::setfill('0') << chunks[i];
        }
        return oss.str();
    }

    static U256 from_dec(const std::string& s) {
        HARD_CHECK(!s.empty(), "U256::from_dec empty");
        U256 r(0);
        for (char ch : s) {
            HARD_CHECK(ch >= '0' && ch <= '9', "U256::from_dec bad char");
            r = mul_u64(r, 10);
            r = add(r, U256(static_cast<u64>(ch - '0')));
        }
        return r;
    }
};

struct S256 {
    bool neg{false};
    U256 mag{};

    constexpr S256() = default;
    static S256 zero() { return S256(); }
    static S256 from_u256(const U256& u) {
        S256 r;
        r.neg = false;
        r.mag = u;
        return r;
    }
    static S256 from_i64(i64 v) {
        S256 r;
        if (v < 0) {
            r.neg = true;
            r.mag = U256(static_cast<u64>(-(v + 1)) + 1ULL);
        } else {
            r.neg = false;
            r.mag = U256(static_cast<u64>(v));
        }
        return r;
    }
    static S256 from_i128(i128 v) {
        S256 r;
        if (v < 0) {
            r.neg = true;
            r.mag = U256::from_u128(static_cast<u128>(-v));
        } else {
            r.neg = false;
            r.mag = U256::from_u128(static_cast<u128>(v));
        }
        return r;
    }

    void normalize() {
        if (mag.is_zero()) neg = false;
    }
    bool is_zero() const { return mag.is_zero(); }

    bool operator==(const S256& o) const { return neg == o.neg && mag == o.mag; }
    bool operator!=(const S256& o) const { return !(*this == o); }

    S256 negated() const {
        S256 r = *this;
        if (!r.mag.is_zero()) r.neg = !r.neg;
        return r;
    }

    static S256 add(const S256& a, const S256& b) {
        if (a.is_zero()) return b;
        if (b.is_zero()) return a;
        S256 r;
        if (a.neg == b.neg) {
            r.neg = a.neg;
            r.mag = U256::add(a.mag, b.mag);
        } else {
            if (a.mag < b.mag) {
                r.neg = b.neg;
                r.mag = U256::sub(b.mag, a.mag);
            } else {
                r.neg = a.neg;
                r.mag = U256::sub(a.mag, b.mag);
            }
        }
        r.normalize();
        return r;
    }

    static S256 sub(const S256& a, const S256& b) { return add(a, b.negated()); }

    static S256 mul_u64(const S256& a, u64 m) {
        if (a.is_zero() || m == 0) return zero();
        S256 r;
        r.neg = a.neg;
        r.mag = U256::mul_u64(a.mag, m);
        r.normalize();
        return r;
    }

    static S256 mul_i64(const S256& a, i64 m) {
        if (a.is_zero() || m == 0) return zero();
        u64 um = (m < 0) ? (static_cast<u64>(-(m + 1)) + 1ULL) : static_cast<u64>(m);
        S256 r;
        r.neg = a.neg ^ (m < 0);
        r.mag = U256::mul_u64(a.mag, um);
        r.normalize();
        return r;
    }

    static S256 mul_u256(const S256& a, const U256& u) {
        if (a.is_zero() || u.is_zero()) return zero();
        S256 r;
        r.neg = a.neg;
        r.mag = U256::mul_u256(a.mag, u);
        r.normalize();
        return r;
    }

    static S256 mul_s256(const S256& a, const S256& b) {
        if (a.is_zero() || b.is_zero()) return zero();
        S256 r;
        r.neg = a.neg ^ b.neg;
        r.mag = U256::mul_u256(a.mag, b.mag);
        r.normalize();
        return r;
    }

    U256 to_u256() const {
        HARD_CHECK(!neg, "S256::to_u256 received negative value");
        return mag;
    }

    std::string to_dec() const {
        if (mag.is_zero()) return "0";
        return neg ? ("-" + mag.to_dec()) : mag.to_dec();
    }
};

// =============================================================================
// 2. Precomputed Binomial Coefficients & Combinatorial Helpers
// =============================================================================

static u64 COMB64[65][65];
static U256 COMB256[70][70];
static u64 FACT64[21];
static uint8_t TRI_IDX[16][16];
static uint8_t TRI_LW[136];
static uint8_t TRI_DW[136];
static uint8_t V1_OF[225], V2_OF[225], V3_OF[225];

static void init_comb() {
    std::memset(COMB64, 0, sizeof(COMB64));
    for (int n = 0; n <= 64; ++n) {
        COMB64[n][0] = 1;
        for (int k = 1; k <= n; ++k) {
            u128 v = static_cast<u128>(COMB64[n - 1][k - 1]) + COMB64[n - 1][k];
            HARD_CHECK(v <= std::numeric_limits<u64>::max(), "COMB64 overflow");
            COMB64[n][k] = static_cast<u64>(v);
        }
    }
    for (int n = 0; n < 70; ++n) {
        COMB256[n][0] = U256(1);
        for (int k = 1; k <= n; ++k) {
            COMB256[n][k] = U256::add(COMB256[n - 1][k - 1], COMB256[n - 1][k]);
        }
    }
    FACT64[0] = 1;
    for (int i = 1; i <= 20; ++i) {
        u128 v = static_cast<u128>(FACT64[i - 1]) * i;
        HARD_CHECK(v <= std::numeric_limits<u64>::max(), "FACT64 overflow");
        FACT64[i] = static_cast<u64>(v);
    }
    int tid = 0;
    for (int lw = 0; lw <= 15; ++lw) {
        for (int dw = 0; dw <= 15 - lw; ++dw) {
            TRI_IDX[lw][dw] = static_cast<uint8_t>(tid);
            TRI_LW[tid] = static_cast<uint8_t>(lw);
            TRI_DW[tid] = static_cast<uint8_t>(dw);
            ++tid;
        }
    }
    HARD_CHECK(tid == 136, "TRI_IDX size");
    for (int v1 = 0; v1 <= 4; ++v1) {
        for (int v2 = 0; v2 <= 4; ++v2) {
            for (int v3 = 0; v3 <= 8; ++v3) {
                int idx = (v1 * 5 + v2) * 9 + v3;
                V1_OF[idx] = static_cast<uint8_t>(v1);
                V2_OF[idx] = static_cast<uint8_t>(v2);
                V3_OF[idx] = static_cast<uint8_t>(v3);
            }
        }
    }
}

static inline int gamma_b2(int r_budget, int u) {
    if (r_budget < 0) return 0;
    if (r_budget == 0) return (u & 1) ? -1 : 1;
    if (r_budget == 1) {
        if (u == 0) return 1;
        if (u == 1) return 0;
        return ((u - 1) & 1) ? -(u - 1) : (u - 1);
    }
    HARD_CHECK(false, "Unexpected r_budget in gamma_b2");
    return 0;
}

// =============================================================================
// 3. Coordinates, Zones, Rays (SPEC_R3.md Sections 1, 2.2, 3.1, 4.4)
// =============================================================================

static inline int sq_idx(int f, int r) { return 8 * (r - 1) + f; }
static inline int sq_file(int s) { return s & 7; }
static inline int sq_rank(int s) { return (s >> 3) + 1; }
static inline bool is_light_fr(int f, int r) { return ((f + r) & 1) == 0; }
static inline bool is_light_sq(int s) { return is_light_fr(sq_file(s), sq_rank(s)); }
static inline u64 sq_bit(int s) { return 1ULL << s; }

static std::string sq_name(int s) {
    std::string out;
    out.push_back(static_cast<char>('a' + sq_file(s)));
    out.push_back(static_cast<char>('0' + sq_rank(s)));
    return out;
}

static int parse_sq(const std::string& s) {
    HARD_CHECK(s.size() == 2 && s[0] >= 'a' && s[0] <= 'h' && s[1] >= '1' && s[1] <= '8',
               "parse_sq invalid square");
    return sq_idx(s[0] - 'a', s[1] - '0');
}

static inline bool kings_non_adjacent(int sk, int sK) {
    int df = std::abs(sq_file(sk) - sq_file(sK));
    int dr = std::abs(sq_rank(sk) - sq_rank(sK));
    return std::max(df, dr) >= 2;
}

struct KingZones {
    u64 orth{0}, diag{0}, knight{0}, pawn{0};
};

static KingZones compute_king_zones(int s, bool is_white_king) {
    KingZones z;
    int fk = sq_file(s), rk = sq_rank(s);
    for (int df = -1; df <= 1; ++df) {
        for (int dr = -1; dr <= 1; ++dr) {
            if (df == 0 && dr == 0) continue;
            int nf = fk + df, nr = rk + dr;
            if (nf >= 0 && nf < 8 && nr >= 1 && nr <= 8) {
                u64 b = sq_bit(sq_idx(nf, nr));
                if (std::abs(df) + std::abs(dr) == 1)
                    z.orth |= b;
                else
                    z.diag |= b;
            }
        }
    }
    static constexpr int KOFF[8][2] = {{-2, -1}, {-2, 1}, {-1, -2}, {-1, 2},
                                       {1, -2},  {1, 2},  {2, -1},  {2, 1}};
    for (auto& off : KOFF) {
        int nf = fk + off[0], nr = rk + off[1];
        if (nf >= 0 && nf < 8 && nr >= 1 && nr <= 8) {
            z.knight |= sq_bit(sq_idx(nf, nr));
        }
    }
    int pr = is_white_king ? (rk + 1) : (rk - 1);
    if (pr >= 2 && pr <= 7) {
        if (fk - 1 >= 0) z.pawn |= sq_bit(sq_idx(fk - 1, pr));
        if (fk + 1 < 8) z.pawn |= sq_bit(sq_idx(fk + 1, pr));
    }
    return z;
}

// 8 compass rays: 0..3 orth (E, W, N, S), 4..7 diag (NE, SE, NW, SW)
static constexpr int RAY_DF[8] = {1, -1, 0, 0, 1, 1, -1, -1};
static constexpr int RAY_DR[8] = {0, 0, 1, -1, 1, -1, 1, -1};

struct TruncatedRays {
    // Length L_r(s_k, s_K) truncated strictly before s_K
    int len[8]{0, 0, 0, 0, 0, 0, 0, 0};
    int sq[8][8]{};  // sq[r][d] for d = 1..len[r]
};

static TruncatedRays compute_truncated_rays(int sk, int sK) {
    TruncatedRays tr;
    int fk = sq_file(sk), rk = sq_rank(sk);
    for (int r = 0; r < 8; ++r) {
        int d = 1;
        while (true) {
            int nf = fk + d * RAY_DF[r];
            int nr = rk + d * RAY_DR[r];
            if (nf < 0 || nf >= 8 || nr < 1 || nr > 8) break;
            int ns = sq_idx(nf, nr);
            if (ns == sK) break;  // SPEC_R3.md Sec 4.4: strictly truncated before s_K
            tr.sq[r][d] = ns;
            tr.len[r] = d;
            ++d;
        }
    }
    return tr;
}

// =============================================================================
// 4. Mode A 7-Role Classification & Minimized DFAs (Unified 45-State + Per-Cap)
// =============================================================================

static constexpr int ROLE_MASKS[7] = {30, 25, 10, 20, 8, 16, 0};

static inline bool pair_cost1_allowed(int ml, int mr) {
    return ((ml & 4) && (mr & 8)) || ((mr & 4) && (ml & 8)) ||
           ((ml & 2) && (mr & 16)) || ((mr & 2) && (ml & 16));
}

static int col_role_from_bits(int len, int wmask) {
    // wmask bit i (0..len-1) is 1 for 'W', 0 for 'B' from rank 2 upward
    if (len == 0) return 0;  // ""
    if (len == 1) return (wmask & 1) ? 2 : 3;  // "W" or "B"
    if (len == 2) {
        if (wmask == 0b01) return 1;  // "WB"
        if (wmask == 0b11) return 4;  // "WW"
        if (wmask == 0b00) return 5;  // "BB"
        return 6;                      // "BW"
    }
    if (len == 3) {
        // bit 0 = bottom, bit 1 = middle, bit 2 = top
        // "WWB" -> 0b011, "WBW" -> 0b101 => role 4
        // "WBB" -> 0b001, "BWB" -> 0b010 => role 5
        if (wmask == 0b011 || wmask == 0b101) return 4;
        if (wmask == 0b001 || wmask == 0b010) return 5;
        return 6;
    }
    return 6;
}

static int direct_mink_8(const int roles[8]) {
    int dp[9];
    for (int i = 0; i <= 8; ++i) dp[i] = 99;
    dp[0] = 0;
    for (int r = 1; r <= 8; ++r) {
        int m = ROLE_MASKS[roles[r - 1]];
        if (m & 1)
            dp[r] = std::min(dp[r], dp[r - 1]);
        else if (m & 6)
            dp[r] = std::min(dp[r], dp[r - 1] + 1);
        if (r >= 2) {
            int c2 = pair_cost1_allowed(ROLE_MASKS[roles[r - 2]], m) ? 1 : 2;
            dp[r] = std::min(dp[r], dp[r - 2] + c2);
        }
        for (int L = 0; L <= r - 3; ++L) {
            dp[r] = std::min(dp[r], dp[L] + (r - L - 1));
        }
    }
    return dp[8];
}

struct LayeredDFA {
    int layer_size[9]{};
    std::vector<std::array<int, 7>> trans[8];
    std::vector<int> final_val;  // value at layer 8 (minK for unified, 0/1 for fail_cap)
};

struct ModeADFAs {
    LayeredDFA unified;
    LayeredDFA fail_cap[6];  // indices 1..5: final_val == 1 iff minK > c
};

static LayeredDFA build_minimized_modea_dfa(int fail_cap_c /* -1 for unified minK, 1..5 for minK > c */) {
    using RawSt = std::tuple<int, int, int, int>;  // (dp_cur, dp_prv, last_role, B_val)
    static constexpr int CAP = 6;
    static constexpr int INF = 7;

    std::vector<std::set<RawSt>> raw_layers(9);
    std::vector<std::map<RawSt, std::array<RawSt, 7>>> raw_trans(8);

    raw_layers[0].insert({0, INF, -1, INF});
    for (int i = 0; i < 8; ++i) {
        for (const auto& st : raw_layers[i]) {
            auto [dp_cur, dp_prv, last_r, B_val] = st;
            std::array<RawSt, 7> row{};
            for (int role = 0; role < 7; ++role) {
                int m = ROLE_MASKS[role];
                int best = INF;
                if (m & 1) best = std::min(best, dp_cur);
                else if (m & 6) best = std::min(best, dp_cur + 1);
                if (i >= 1) {
                    int c2 = pair_cost1_allowed(ROLE_MASKS[last_r], m) ? 1 : 2;
                    best = std::min(best, dp_prv + c2);
                }
                if (i >= 2) best = std::min(best, B_val);
                if (best > CAP) best = CAP;
                int nxt_B = (i >= 1) ? std::min({INF, B_val + 1, dp_prv + 2}) : INF;
                RawSt nxt{best, dp_cur, role, nxt_B};
                raw_layers[i + 1].insert(nxt);
                row[role] = nxt;
            }
            raw_trans[i][st] = row;
        }
    }

    LayeredDFA dfa;
    std::vector<std::map<RawSt, int>> sid(9);
    std::map<int, int> val_to_id;
    for (const auto& st : raw_layers[8]) {
        int mk = std::get<0>(st);
        int out_v = (fail_cap_c < 0) ? mk : ((mk > fail_cap_c) ? 1 : 0);
        if (val_to_id.find(out_v) == val_to_id.end()) {
            int nid = static_cast<int>(dfa.final_val.size());
            val_to_id[out_v] = nid;
            dfa.final_val.push_back(out_v);
        }
        sid[8][st] = val_to_id[out_v];
    }
    dfa.layer_size[8] = static_cast<int>(dfa.final_val.size());

    for (int i = 7; i >= 0; --i) {
        std::map<std::array<int, 7>, int> sig_to_id;
        for (const auto& st : raw_layers[i]) {
            std::array<int, 7> sig{};
            const auto& row = raw_trans[i][st];
            for (int r = 0; r < 7; ++r) sig[r] = sid[i + 1][row[r]];
            auto it = sig_to_id.find(sig);
            int id;
            if (it == sig_to_id.end()) {
                id = static_cast<int>(dfa.trans[i].size());
                sig_to_id[sig] = id;
                dfa.trans[i].push_back(sig);
            } else {
                id = it->second;
            }
            sid[i][st] = id;
        }
        dfa.layer_size[i] = static_cast<int>(dfa.trans[i].size());
    }
    HARD_CHECK(dfa.layer_size[0] == 1, "ModeA DFA root must have 1 state");
    return dfa;
}

static ModeADFAs g_modea;

static void init_modea_dfas() {
    g_modea.unified = build_minimized_modea_dfa(-1);
    for (int c = 1; c <= 5; ++c) {
        g_modea.fail_cap[c] = build_minimized_modea_dfa(c);
    }
}

// =============================================================================
// 5. Exact Precomputed Army Tables (Canonicalized by col0 = color(s_k))
// =============================================================================

struct WEntry {
    uint8_t W_prom, nW, LW, DW;  // Vandermonde-folded: coeff includes COMB[LW][remB0]*COMB[DW][remB1]
    i64 coeff;
};

struct BEntry {
    uint8_t B_prom, nB, LB, DB;  // Vandermonde-folded: coeff includes COMB[LB][remB0]*COMB[DB][remB1]
    i64 coeff;
};

static inline int v_index(int v1, int v2, int v3) { return (v1 * 5 + v2) * 9 + v3; }

// Sound promotion lower bounds for pruning (verified against every WBank/BBank entry at startup!)
// Exact identity: ray ortho sliders ko and local ortho IE squares v1 BOTH pick {Q, R} on mutually
// exclusive directions (distance-1 square is in M whenever ray is active), so V1 = ko + v1 <= 4
// and identically V2 = kd + v2 <= 4, with Vandermonde sum C(V1, q_o)*C(V2, q_d) and sign (-1)^(V1+V2+V3)!
static inline int w_prom_min_bound(int fixwr, int V1, int V2, int V3) {
    int m1 = std::max(0, V1 - (3 - fixwr));
    int m2 = std::max(0, V2 - 2);
    int m12 = std::max(0, V1 + V2 - (4 - fixwr));
    int mn = std::max(0, V3 - 2);
    return std::max({m1, m2, m12}) + mn;
}

static inline int b_prom_min_bound(int fixbr, int u1, int u2, int u3) {
    int m1 = std::max(0, u1 - (3 - fixbr));
    int m2 = std::max(0, u2 - 2);
    int m12 = std::max(0, u1 + u2 - (4 - fixbr));
    int mn = std::max(0, u3 - 2);
    return std::max({m1, m2, m12}) + mn;
}

struct WGroup {
    uint8_t W_prom, nW, min_LW, min_DW;
    std::vector<std::pair<uint8_t, i64>> cells;  // (tri_idx(LW, DW), signed_coeff)
};

struct WTable {
    std::array<std::vector<WEntry>, 225> by_v;
    std::array<std::vector<WGroup>, 225> groups_by_v;
    bool built{false};
};

struct BGroup {
    uint8_t B_prom, nB, max_LB, max_DB;
    std::vector<std::tuple<uint8_t, uint8_t, u64>> items;  // (LB, DB, coeff)
};

struct BTable {
    std::array<std::vector<BEntry>, 225> by_u;
    std::array<std::vector<BGroup>, 225> groups_by_u;
    bool built{false};
};

static WTable g_wbank[3];                // [fixwr] ONLY! (V1=ko+v1, V2=kd+v2 merged!)
static BTable g_bbank[3][2];             // [fixbr][same_col]
static BTable g_bbank_m1[3][2][5];       // [fixbr][same_col][tau: 0=q1,1=r1,2=q2,3=b2,4=n3]

static const WTable& get_wtable(int fixwr) {
    WTable& wt = g_wbank[fixwr];
    if (wt.built) return wt;

    // Flat per-vi buffers + sort-merge (zero std::map red-black tree overhead!)
    std::array<std::vector<std::pair<uint32_t, i64>>, 225> raw;

    for (int wQ = 0; wQ <= 9; ++wQ) {
        int pQ = std::max(wQ - 1, 0);
        for (int wR = fixwr; wR <= 10 - pQ; ++wR) {
            int pQR = pQ + std::max(wR - 2, 0);
            if (pQR > 8) break;
            for (int wB0 = 0; wB0 <= 9 - pQR; ++wB0) {
                int pQRL = pQR + std::max(wB0 - 1, 0);
                if (pQRL > 8) break;
                for (int wB1 = 0; wB1 <= 9 - pQRL; ++wB1) {
                    int pQRLD = pQRL + std::max(wB1 - 1, 0);
                    if (pQRLD > 8) break;
                    for (int wN = 0; wN <= 10 - pQRLD; ++wN) {
                        int W_prom = pQRLD + std::max(wN - 2, 0);
                        if (W_prom > 8) break;
                        int nW = wQ + wR + wB0 + wB1 + wN;
                        if (nW > 15) continue;

                        int uQ = wQ;
                        int uR = wR - fixwr;
                        int uB0 = wB0;
                        int uB1 = wB1;
                        int uN = wN;
                        for (int v1Q = 0; v1Q <= std::min(4, uQ); ++v1Q) {
                            for (int v1R = 0; v1R <= std::min(4 - v1Q, uR); ++v1R) {
                                int V1 = v1Q + v1R;
                                int remQ1 = uQ - v1Q;
                                int remR = uR - v1R;
                                u64 c_v1 = COMB64[V1][v1Q];
                                for (int v2Q = 0; v2Q <= std::min(4, remQ1); ++v2Q) {
                                    for (int v2B = 0; v2B <= std::min(4 - v2Q, uB0); ++v2B) {
                                        int V2 = v2Q + v2B;
                                        int remQ = remQ1 - v2Q;
                                        int remB0 = uB0 - v2B;
                                        int remB1 = uB1;
                                        u64 c_v12 = c_v1 * COMB64[V2][v2Q];
                                        int max_v3 = std::min(8, uN);
                                        for (int V3 = 0; V3 <= max_v3; ++V3) {
                                            int remN = uN - V3;
                                            int rem_cb = remQ + remR + remN;
                                            u64 cb_mult =
                                                FACT64[rem_cb] /
                                                (FACT64[remQ] * FACT64[remR] * FACT64[remN]);
                                            HARD_CHECK(
                                                W_prom >= w_prom_min_bound(fixwr, V1, V2, V3),
                                                "w_prom_min_bound violated!");
                                            i128 term = static_cast<i128>(c_v12) * cb_mult;
                                            if ((V1 + V2 + V3) & 1) term = -term;
                                            HARD_CHECK(term >= std::numeric_limits<i64>::min() &&
                                                           term <= std::numeric_limits<i64>::max(),
                                                       "WTable term exceeds i64");
                                            int vi = v_index(V1, V2, V3);
                                            uint32_t pk = (static_cast<uint32_t>(W_prom) << 16) |
                                                          (static_cast<uint32_t>(nW) << 12) |
                                                          (static_cast<uint32_t>(remB0) << 8) |
                                                          (static_cast<uint32_t>(remB1) << 4) |
                                                          static_cast<uint32_t>(rem_cb);
                                            raw[vi].push_back({pk, static_cast<i64>(term)});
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

    // Fold (remB0, remB1, rem_cb) into Vandermonde (LW, DW) with weight COMB[LW][remB0]*COMB[DW][remB1]!
    // Pack key: (W_prom << 12) | (nW << 8) | (LW << 4) | DW (16 bits!)
    for (int vi = 0; vi < 225; ++vi) {
        auto& vec = raw[vi];
        if (vec.empty()) continue;
        std::sort(vec.begin(), vec.end(),
                  [](const auto& a, const auto& b) { return a.first < b.first; });
        std::vector<std::pair<uint32_t, i128>> ld_raw;
        size_t i = 0;
        while (i < vec.size()) {
            uint32_t pk = vec[i].first;
            i128 sum = 0;
            while (i < vec.size() && vec[i].first == pk) {
                sum = i128_add_checked(sum, vec[i].second);
                ++i;
            }
            if (sum == 0) continue;
            int Wp = static_cast<int>((pk >> 16) & 15U);
            int nW = static_cast<int>((pk >> 12) & 15U);
            int rB0 = static_cast<int>((pk >> 8) & 15U);
            int rB1 = static_cast<int>((pk >> 4) & 15U);
            int rcb = static_cast<int>(pk & 15U);
            int n_rem = rB0 + rB1 + rcb;
            for (int j = 0; j <= rcb; ++j) {
                int LW = rB0 + j;
                int DW = n_rem - LW;
                u64 vmult = COMB64[LW][rB0] * COMB64[DW][rB1];
                uint32_t ldk = (static_cast<uint32_t>(Wp) << 12) |
                               (static_cast<uint32_t>(nW) << 8) |
                               (static_cast<uint32_t>(LW) << 4) | static_cast<uint32_t>(DW);
                ld_raw.push_back({ldk, i128_mul_checked(sum, static_cast<i128>(vmult))});
            }
        }
        std::sort(ld_raw.begin(), ld_raw.end(),
                  [](const auto& a, const auto& b) { return a.first < b.first; });
        size_t j = 0;
        while (j < ld_raw.size()) {
            uint32_t ldk = ld_raw[j].first;
            i128 sum = 0;
            while (j < ld_raw.size() && ld_raw[j].first == ldk) {
                sum = i128_add_checked(sum, ld_raw[j].second);
                ++j;
            }
            if (sum == 0) continue;
            HARD_CHECK(sum >= std::numeric_limits<i64>::min() &&
                           sum <= std::numeric_limits<i64>::max(),
                       "WTable Vandermonde coeff exceeds i64");
            uint8_t Wp = static_cast<uint8_t>((ldk >> 12) & 15U);
            uint8_t nW = static_cast<uint8_t>((ldk >> 8) & 15U);
            uint8_t LW = static_cast<uint8_t>((ldk >> 4) & 15U);
            uint8_t DW = static_cast<uint8_t>(ldk & 15U);
            i64 sc = static_cast<i64>(sum);
            wt.by_v[vi].push_back(WEntry{Wp, nW, LW, DW, sc});
            if (wt.groups_by_v[vi].empty() || wt.groups_by_v[vi].back().W_prom != Wp ||
                wt.groups_by_v[vi].back().nW != nW) {
                wt.groups_by_v[vi].push_back(WGroup{Wp, nW, LW, DW, {}});
            } else {
                auto& bk = wt.groups_by_v[vi].back();
                if (LW < bk.min_LW) bk.min_LW = LW;
                if (DW < bk.min_DW) bk.min_DW = DW;
            }
            wt.groups_by_v[vi].back().cells.push_back({TRI_IDX[LW][DW], sc});
        }
    }
    wt.built = true;
    return wt;
}

static void build_btable_single(int fixbr, int same_col, int tau /* -1 for full, 0..4 for m1 */,
                                BTable& dst) {
    if (dst.built) return;
    static constexpr int M1_D[5][4] = {
        {1, 0, 0, 0}, {0, 1, 0, 0}, {1, 0, 0, 0}, {0, 0, 1, 0}, {0, 0, 0, 1},
    };
    int dq = (tau < 0) ? 0 : M1_D[tau][0];
    int dr = (tau < 0) ? 0 : M1_D[tau][1];
    int dbs = (tau < 0) ? 0 : M1_D[tau][2];
    int dn = (tau < 0) ? 0 : M1_D[tau][3];

    std::array<std::vector<std::pair<uint32_t, i64>>, 225> raw;

    for (int bQ = 0; bQ <= 9; ++bQ) {
        int pQ = std::max(bQ - 1, 0);
        for (int bR = fixbr; bR <= 10 - pQ; ++bR) {
            int pQR = pQ + std::max(bR - 2, 0);
            if (pQR > 8) break;
            for (int bB0 = 0; bB0 <= 9 - pQR; ++bB0) {
                int pQRL = pQR + std::max(bB0 - 1, 0);
                if (pQRL > 8) break;
                for (int bB1 = 0; bB1 <= 9 - pQRL; ++bB1) {
                    int pQRLD = pQRL + std::max(bB1 - 1, 0);
                    if (pQRLD > 8) break;
                    for (int bN = 0; bN <= 10 - pQRLD; ++bN) {
                        int B_prom = pQRLD + std::max(bN - 2, 0);
                        if (B_prom > 8) break;
                        int nB = bQ + bR + bB0 + bB1 + bN;
                        if (nB > 15) continue;
                        int uQ = bQ - dq;
                        int uR = bR - fixbr - dr;
                        int uBs = (same_col ? bB0 : bB1) - dbs;
                        int uBo = same_col ? bB1 : bB0;
                        int uN = bN - dn;
                        if (uQ < 0 || uR < 0 || uBs < 0 || uN < 0) continue;

                        for (int u1q = 0; u1q <= std::min(4, uQ); ++u1q) {
                            for (int u1r = 0; u1r <= std::min(4 - u1q, uR); ++u1r) {
                                int u1 = u1q + u1r;
                                int remq1 = uQ - u1q;
                                int remr = uR - u1r;
                                u64 c_u1 = COMB64[u1][u1q];
                                for (int u2q = 0; u2q <= std::min(4, remq1); ++u2q) {
                                    for (int u2b = 0; u2b <= std::min(4 - u2q, uBs); ++u2b) {
                                        int u2 = u2q + u2b;
                                        int remq = remq1 - u2q;
                                        int remBs = uBs - u2b;
                                        int remB0 = same_col ? remBs : uBo;
                                        int remB1 = same_col ? uBo : remBs;
                                        u64 c_u12 = c_u1 * COMB64[u2][u2q];
                                        int max_u3 = std::min(8, uN);
                                        for (int u3 = 0; u3 <= max_u3; ++u3) {
                                            int remn = uN - u3;
                                            int rem_cb = remq + remr + remn;
                                            u64 cb_mult =
                                                FACT64[rem_cb] /
                                                (FACT64[remq] * FACT64[remr] * FACT64[remn]);
                                            if (tau < 0) {
                                                HARD_CHECK(B_prom >= b_prom_min_bound(fixbr, u1, u2, u3),
                                                           "b_prom_min_bound violated!");
                                            }
                                            u64 term = c_u12 * cb_mult;
                                            HARD_CHECK(term <= static_cast<u64>(std::numeric_limits<i64>::max()),
                                                       "BTable term exceeds i64");
                                            int ui = v_index(u1, u2, u3);
                                            uint32_t pk = (static_cast<uint32_t>(B_prom) << 16) |
                                                          (static_cast<uint32_t>(nB) << 12) |
                                                          (static_cast<uint32_t>(remB0) << 8) |
                                                          (static_cast<uint32_t>(remB1) << 4) |
                                                          static_cast<uint32_t>(rem_cb);
                                            raw[ui].push_back({pk, static_cast<i64>(term)});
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

    // Fold (remB0, remB1, rem_cb) into Vandermonde (LB, DB) with weight COMB[LB][remB0]*COMB[DB][remB1]!
    for (int ui = 0; ui < 225; ++ui) {
        auto& vec = raw[ui];
        if (vec.empty()) continue;
        std::sort(vec.begin(), vec.end(),
                  [](const auto& a, const auto& b) { return a.first < b.first; });
        std::vector<std::pair<uint32_t, i128>> ld_raw;
        size_t i = 0;
        while (i < vec.size()) {
            uint32_t pk = vec[i].first;
            i128 sum = 0;
            while (i < vec.size() && vec[i].first == pk) {
                sum = i128_add_checked(sum, vec[i].second);
                ++i;
            }
            if (sum == 0) continue;
            int Bp = static_cast<int>((pk >> 16) & 15U);
            int nB = static_cast<int>((pk >> 12) & 15U);
            int rB0 = static_cast<int>((pk >> 8) & 15U);
            int rB1 = static_cast<int>((pk >> 4) & 15U);
            int rcb = static_cast<int>(pk & 15U);
            int n_rem = rB0 + rB1 + rcb;
            for (int j = 0; j <= rcb; ++j) {
                int LB = rB0 + j;
                int DB = n_rem - LB;
                u64 vmult = COMB64[LB][rB0] * COMB64[DB][rB1];
                uint32_t ldk = (static_cast<uint32_t>(Bp) << 12) |
                               (static_cast<uint32_t>(nB) << 8) |
                               (static_cast<uint32_t>(LB) << 4) | static_cast<uint32_t>(DB);
                ld_raw.push_back({ldk, i128_mul_checked(sum, static_cast<i128>(vmult))});
            }
        }
        std::sort(ld_raw.begin(), ld_raw.end(),
                  [](const auto& a, const auto& b) { return a.first < b.first; });
        size_t j = 0;
        while (j < ld_raw.size()) {
            uint32_t ldk = ld_raw[j].first;
            i128 sum = 0;
            while (j < ld_raw.size() && ld_raw[j].first == ldk) {
                sum = i128_add_checked(sum, ld_raw[j].second);
                ++j;
            }
            if (sum == 0) continue;
            HARD_CHECK(sum > 0 && sum <= std::numeric_limits<i64>::max(),
                       "BTable Vandermonde coeff exceeds i64");
            dst.by_u[ui].push_back(BEntry{
                static_cast<uint8_t>((ldk >> 12) & 15U), static_cast<uint8_t>((ldk >> 8) & 15U),
                static_cast<uint8_t>((ldk >> 4) & 15U), static_cast<uint8_t>(ldk & 15U),
                static_cast<i64>(sum)});
        }
        // Group dst.by_u[ui] by (B_prom, nB) for ultra-fast u128 B_hat transform!
        std::map<std::pair<uint8_t, uint8_t>, size_t> gmap;
        for (const auto& be : dst.by_u[ui]) {
            auto key = std::make_pair(be.B_prom, be.nB);
            auto it = gmap.find(key);
            size_t gi;
            if (it == gmap.end()) {
                gi = dst.groups_by_u[ui].size();
                gmap[key] = gi;
                dst.groups_by_u[ui].push_back(BGroup{be.B_prom, be.nB, 0, 0, {}});
            } else {
                gi = it->second;
            }
            auto& gr = dst.groups_by_u[ui][gi];
            gr.max_LB = std::max(gr.max_LB, be.LB);
            gr.max_DB = std::max(gr.max_DB, be.DB);
            gr.items.push_back({be.LB, be.DB, static_cast<u64>(be.coeff)});
        }
    }
    dst.built = true;
}

static const BTable& get_btable(int fixbr, int same_col) {
    build_btable_single(fixbr, same_col, -1, g_bbank[fixbr][same_col]);
    return g_bbank[fixbr][same_col];
}

static const BTable& get_btable_m1(int fixbr, int same_col, int tau) {
    build_btable_single(fixbr, same_col, tau, g_bbank_m1[fixbr][same_col][tau]);
    return g_bbank_m1[fixbr][same_col][tau];
}

// =============================================================================
// 6. Subcase / Pair Problem Spec & Fast Non-Pawn Contraction
// =============================================================================

struct PairConfig {
    int sk{0};
    int sK{0};
    int fixwr{0}, fixbr{0};
    int fix_wP{0}, fix_bP{0};
    u64 fixed_occ_mask{0};   // {sk, sK} U F_fix^W U F_fix^B U F_fix^emp
    u64 fixed_wP_mask{0};    // fixed EP 'P'
    u64 fixed_bP_mask{0};    // fixed EP 'p'
    u64 no_wpawn_mask{0};    // EP Branch R (bf-1, 5)
    int k_fix{0};            // 0 or 1 (SPEC_R3.md Section 4.2)
};

// (Vandermonde-separated contraction uses COMB64 directly without free_ways_u256/pack_rem_key)

// Fast L1/L2-cache-friendly open-addressed hash map with 31-bit inner DP key -> i128 value
// Parallel keys (4B) and vals (16B) arrays keep probing at 16 keys per cache line!
struct SmallDPMap {
    std::vector<uint32_t> keys;
    std::vector<i128> vals;
    std::vector<uint32_t> used_slots;
    uint32_t mask{0};
    static constexpr uint32_t EMPTY = ~0U;

    void init(size_t cap_pow2 = 256) {
        size_t sz = 16;
        while (sz < cap_pow2) sz <<= 1;
        keys.assign(sz, EMPTY);
        vals.assign(sz, 0);
        mask = static_cast<uint32_t>(sz - 1);
        used_slots.clear();
        used_slots.reserve(sz / 2);
    }

    static inline uint32_t hash_u32(uint32_t x) {
        x ^= x >> 16;
        x *= 0x7feb352dU;
        x ^= x >> 15;
        x *= 0x846ca68bU;
        x ^= x >> 16;
        return x;
    }

    void rehash(size_t new_sz) {
        std::vector<uint32_t> old_k = std::move(keys);
        std::vector<i128> old_v = std::move(vals);
        std::vector<uint32_t> old_u = std::move(used_slots);
        keys.assign(new_sz, EMPTY);
        vals.assign(new_sz, 0);
        mask = static_cast<uint32_t>(new_sz - 1);
        used_slots.clear();
        used_slots.reserve(old_u.size() * 2);
        for (uint32_t s : old_u) {
            if (old_v[s] != 0) {
                add(old_k[s], old_v[s]);
            }
        }
    }

    inline void add(uint32_t key, i128 delta) {
        if (delta == 0) return;
        HARD_CHECK(key != EMPTY, "SmallDPMap reserved key collision");
        if (keys.empty()) init(256);
        if ((used_slots.size() + 1) * 10 >= keys.size() * 7) {
            rehash(keys.size() * 2);
        }
        uint32_t idx = hash_u32(key) & mask;
        while (true) {
            uint32_t k = keys[idx];
            if (k == key) {
                vals[idx] = i128_add_checked(vals[idx], delta);
                return;
            }
            if (k == EMPTY) {
                keys[idx] = key;
                vals[idx] = delta;
                used_slots.push_back(idx);
                return;
            }
            idx = (idx + 1U) & mask;
        }
    }

    size_t size() const { return used_slots.size(); }
};

// Partitioned DP: keyed by grp = (ract << 16) | (ui << 8) | vi -> L1/L2-resident SmallDPMap!
struct PartitionedDP {
    std::unordered_map<uint32_t, SmallDPMap> by_grp;

    static inline uint32_t pack_grp(int vi, int ui, int ract) {
        return (static_cast<uint32_t>(ract) << 16) | (static_cast<uint32_t>(ui) << 8) |
               static_cast<uint32_t>(vi);
    }

    size_t total_states() const {
        size_t tot = 0;
        for (const auto& [g, mp] : by_grp) tot += mp.size();
        return tot;
    }
};

// =============================================================================
// 7. Primary Clean-Room Engine: Partitioned 8-File Signed-IE DP +
//    Unified V1=ko+v1, V2=kd+v2 Merger + Rank-1/8 & Horiz-Ray Decoupling +
//    3-Bit Outward Ray Automaton + Zero-Sort L1-Cache Vandermonde Contraction
// =============================================================================
//
// Inner DP key packing into uint32_t (31 bits, zero collisions!):
//   Bits  0.. 3 (4b): wP   (0..8)
//   Bits  4.. 7 (4b): bP   (0..8)
//   Bits  8..11 (4b): O    (0..8)
//   Bits 12..17 (6b): st   (0..44; 0 if dfa_mode == -1)
//   Bit  18     (1b): kp   (0..1 when use_b2, else 0)
//   Bits 19..24 (6b): occ0 (0..32: unfixed pawns + rays + S_W + S_B on col0)
//   Bits 25..30 (6b): occ1 (0..32: unfixed pawns + rays + S_W + S_B on col1)

static inline uint32_t pack_inner_key(int wP, int bP, int O, int st, int kp, int occ0, int occ1) {
    return (static_cast<uint32_t>(wP)) | (static_cast<uint32_t>(bP) << 4) |
           (static_cast<uint32_t>(O) << 8) | (static_cast<uint32_t>(st) << 12) |
           (static_cast<uint32_t>(kp) << 18) | (static_cast<uint32_t>(occ0) << 19) |
           (static_cast<uint32_t>(occ1) << 25);
}

struct FileDelta {
    uint8_t dw, db, opp, role, dkp, docc0, docc1;
    i64 ways;  // positive count of ways on this file
};

struct FileDeltaGroup {
    uint8_t dv1, dv2, dv3, du1, du2, du3;
    std::vector<FileDelta> items;
};

// Enumerate all exact (pawn, S_W, S_B) transitions on a single file f for a fixed ray mask M_f,
// skipping any square in skip_local_mask (decoupled Rank-1/8 squares convolved after file 7),
// grouped by (dv1, dv2, dv3, du1, du2, du3)!
static std::vector<FileDeltaGroup> build_file_delta_groups(int f, const PairConfig& cfg,
                                                           const KingZones& Z, const KingZones& W,
                                                           bool sk_light, u64 M_f,
                                                           u64 skip_local_mask, bool use_b2,
                                                           bool track_role) {
    struct SqOpt {
        uint8_t kind;  // 0=empty, 1=unfixP, 2=unfixp, 3=SW, 4=SB, 5=fixedP, 6=fixedp, 7=ray
        uint8_t zzone; // 0..3
        uint8_t wzone; // 0..3
        bool col0;
        bool in_wpawn;
    };
    std::vector<SqOpt> opts[8];
    for (int r = 1; r <= 8; ++r) {
        int s = sq_idx(f, r);
        u64 b = sq_bit(s);
        bool c0 = (is_light_sq(s) == sk_light);
        uint8_t zz = (Z.orth & b) ? 1 : ((Z.diag & b) ? 2 : ((Z.knight & b) ? 3 : 0));
        uint8_t wz = (W.orth & b) ? 1 : ((W.diag & b) ? 2 : ((W.knight & b) ? 3 : 0));
        bool in_wp = ((W.pawn & b) != 0);

        if (cfg.fixed_occ_mask & b) {
            if (cfg.fixed_wP_mask & b)
                opts[r - 1].push_back(SqOpt{5, 0, 0, c0, false});
            else if (cfg.fixed_bP_mask & b)
                opts[r - 1].push_back(SqOpt{6, 0, 0, c0, false});
            else
                opts[r - 1].push_back(SqOpt{0, 0, 0, c0, false});
        } else if (M_f & b) {
            opts[r - 1].push_back(SqOpt{7, 0, 0, c0, false});
        } else {
            opts[r - 1].push_back(SqOpt{0, 0, 0, c0, false});
            if (r >= 2 && r <= 7) {
                if (!((Z.pawn | cfg.no_wpawn_mask) & b)) {
                    opts[r - 1].push_back(SqOpt{1, 0, 0, c0, false});
                }
                if (!use_b2 || !in_wp || cfg.k_fix == 0) {
                    opts[r - 1].push_back(SqOpt{2, 0, 0, c0, in_wp});
                }
            }
            if (!(skip_local_mask & b)) {
                if (zz > 0) opts[r - 1].push_back(SqOpt{3, zz, 0, c0, false});
                if (use_b2 && wz > 0) opts[r - 1].push_back(SqOpt{4, 0, wz, c0, false});
            }
        }
    }

    std::unordered_map<u64, i64> grp;
    grp.reserve(512);

    auto rec = [&](auto& self, int ri, int dw, int db, int hasP, int opp, int col_len, int col_wm,
                   int dkp, int docc0, int docc1, int dv1, int dv2, int dv3, int du1, int du2,
                   int du3) -> void {
        if (ri == 8) {
            int role = track_role ? col_role_from_bits(col_len, col_wm) : 0;
            u64 dk = (static_cast<u64>(dw)) | (static_cast<u64>(db) << 4) |
                     (static_cast<u64>(opp) << 8) | (static_cast<u64>(role) << 9) |
                     (static_cast<u64>(dkp) << 12) | (static_cast<u64>(docc0) << 14) |
                     (static_cast<u64>(docc1) << 18) | (static_cast<u64>(dv1) << 22) |
                     (static_cast<u64>(dv2) << 25) | (static_cast<u64>(dv3) << 28) |
                     (static_cast<u64>(du1) << 32) | (static_cast<u64>(du2) << 35) |
                     (static_cast<u64>(du3) << 38);
            grp[dk] += 1;
            return;
        }
        for (const auto& o : opts[ri]) {
            int ndw = dw, ndb = db, nhP = hasP, nopp = opp, ncl = col_len, ncwm = col_wm;
            int ndkp = dkp, nd0 = docc0, nd1 = docc1;
            int ndv1 = dv1, ndv2 = dv2, ndv3 = dv3, ndu1 = du1, ndu2 = du2, ndu3 = du3;
            switch (o.kind) {
                case 0:
                    break;
                case 1:
                    ++ndw;
                    nhP = 1;
                    if (ncl < 4) ncwm |= (1 << ncl);
                    ++ncl;
                    if (o.col0) ++nd0; else ++nd1;
                    break;
                case 2:
                    ++ndb;
                    if (nhP) nopp = 1;
                    ++ncl;
                    if (use_b2 && o.in_wpawn) {
                        ++ndkp;
                        if (cfg.k_fix + ndkp > 1) continue;
                    }
                    if (o.col0) ++nd0; else ++nd1;
                    break;
                case 3:
                    if (o.zzone == 1) ++ndv1;
                    else if (o.zzone == 2) ++ndv2;
                    else ++ndv3;
                    if (o.col0) ++nd0; else ++nd1;
                    break;
                case 4:
                    if (o.wzone == 1) ++ndu1;
                    else if (o.wzone == 2) ++ndu2;
                    else ++ndu3;
                    if (o.col0) ++nd0; else ++nd1;
                    break;
                case 5:
                    nhP = 1;
                    if (ncl < 4) ncwm |= (1 << ncl);
                    ++ncl;
                    break;
                case 6:
                    if (nhP) nopp = 1;
                    ++ncl;
                    break;
                case 7:
                    if (o.col0) ++nd0; else ++nd1;
                    break;
            }
            if (cfg.fix_wP + ndw > 8 || cfg.fix_bP + ndb > 8) continue;
            self(self, ri + 1, ndw, ndb, nhP, nopp, ncl, ncwm, ndkp, nd0, nd1, ndv1, ndv2, ndv3,
                 ndu1, ndu2, ndu3);
        }
    };
    rec(rec, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);

    std::unordered_map<uint32_t, size_t> vu_to_idx;
    std::vector<FileDeltaGroup> out;
    for (const auto& [dk, ways] : grp) {
        uint8_t dv1 = static_cast<uint8_t>((dk >> 22) & 7ULL);
        uint8_t dv2 = static_cast<uint8_t>((dk >> 25) & 7ULL);
        uint8_t dv3 = static_cast<uint8_t>((dk >> 28) & 15ULL);
        uint8_t du1 = static_cast<uint8_t>((dk >> 32) & 7ULL);
        uint8_t du2 = static_cast<uint8_t>((dk >> 35) & 7ULL);
        uint8_t du3 = static_cast<uint8_t>((dk >> 38) & 15ULL);
        uint32_t vuk = static_cast<uint32_t>(dv1) | (static_cast<uint32_t>(dv2) << 3) |
                       (static_cast<uint32_t>(dv3) << 6) | (static_cast<uint32_t>(du1) << 10) |
                       (static_cast<uint32_t>(du2) << 13) | (static_cast<uint32_t>(du3) << 16);
        auto it = vu_to_idx.find(vuk);
        size_t gi;
        if (it == vu_to_idx.end()) {
            gi = out.size();
            vu_to_idx[vuk] = gi;
            out.push_back(FileDeltaGroup{dv1, dv2, dv3, du1, du2, du3, {}});
        } else {
            gi = it->second;
        }
        out[gi].items.push_back(FileDelta{
            static_cast<uint8_t>(dk & 15ULL), static_cast<uint8_t>((dk >> 4) & 15ULL),
            static_cast<uint8_t>((dk >> 8) & 1ULL), static_cast<uint8_t>((dk >> 9) & 7ULL),
            static_cast<uint8_t>((dk >> 12) & 3ULL), static_cast<uint8_t>((dk >> 14) & 15ULL),
            static_cast<uint8_t>((dk >> 18) & 15ULL), ways});
    }
    return out;
}

struct EvalResult {
    U256 no_modea{0};
    U256 with_modea{0};
    S256 signed_no_modea{};
    S256 signed_with_modea{};
    size_t max_dp_states{0};
    size_t final_dp_states{0};
    size_t n_buckets{0};
    double t_dp_ms{0.0};
    double t_contract_ms{0.0};
};

// Zero-sort L1-cache Vandermonde contraction:
//   - Collapses O into suffix sums per (vi, wP, bP, out_v) BEFORE touching WTable!
//   - Uses pre-grouped WGroup (W_prom, nW) + BGroup (B_prom, nB) with stack i128 w_all[136]!
//   - Direct c == dfa_mode exact filter on Mode A c=1..5 slices!
//   - Pure u128 TB[LB][DW] + Bhat transforms and exact S256 dot products!
static EvalResult contract_final_dp_with_bt(const PartitionedDP& dp, const PairConfig& cfg,
                                            bool sk_light, bool /*sK_light*/, bool use_b2,
                                            int dfa_mode, const BTable& bt, bool strict_knp0,
                                            int req_kp_exact = -1) {
    int U0_base = 0, U1_base = 0;
    for (int s = 0; s < 64; ++s) {
        if (cfg.fixed_occ_mask & sq_bit(s)) continue;
        if (is_light_sq(s) == sk_light) ++U0_base;
        else ++U1_base;
    }

    const LayeredDFA* dfa = nullptr;
    if (dfa_mode == 0) dfa = &g_modea.unified;
    else if (dfa_mode >= 1 && dfa_mode <= 5) dfa = &g_modea.fail_cap[dfa_mode];

    const WTable& wt = get_wtable(cfg.fixwr);

    struct EEntry {
        uint8_t wP, bP, O, out_v, kp, vi, ui;
        i128 val;
    };
    std::unordered_map<uint16_t, std::vector<EEntry>> by_ee;
    by_ee.reserve(512);

    for (const auto& [grp, mp] : dp.by_grp) {
        int ract = static_cast<int>((grp >> 16) & 7U);
        HARD_CHECK(ract == 0, "Non-zero ray_act at file 7!");
        uint8_t ui = static_cast<uint8_t>((grp >> 8) & 255U);
        uint8_t vi = static_cast<uint8_t>(grp & 255U);
        for (uint32_t sl : mp.used_slots) {
            i128 val = mp.vals[sl];
            if (val == 0) continue;
            uint32_t ik = mp.keys[sl];
            int kp = static_cast<int>((ik >> 18) & 1U);
            if (req_kp_exact >= 0 && kp != req_kp_exact) continue;
            int st = static_cast<int>((ik >> 12) & 63U);
            int out_v = 0;
            if (dfa_mode == 0) {
                out_v = dfa->final_val[st];
            } else if (dfa_mode >= 1 && dfa_mode <= 5) {
                if (dfa->final_val[st] == 0) continue;
                out_v = dfa_mode;
            }
            int occ0 = static_cast<int>((ik >> 19) & 63U);
            int occ1 = static_cast<int>((ik >> 25) & 63U);
            int e0p = U0_base - occ0;
            int e1p = U1_base - occ1;
            HARD_CHECK(e0p >= 0 && e1p >= 0, "Negative e0p/e1p at contraction!");
            uint16_t eek = static_cast<uint16_t>((e0p << 6) | e1p);
            by_ee[eek].push_back(EEntry{
                static_cast<uint8_t>(ik & 15U), static_cast<uint8_t>((ik >> 4) & 15U),
                static_cast<uint8_t>((ik >> 8) & 15U), static_cast<uint8_t>(out_v),
                static_cast<uint8_t>(kp), vi, ui, val});
        }
    }

    S256 tot_all = S256::zero();
    S256 tot_ma = S256::zero();

    static constexpr u128 U128_LIM = (static_cast<u128>(1) << 124);
    static constexpr i128 I128_ACC_LIM = (static_cast<i128>(1) << 124);
    auto add_i128_safe = [](i128& dst, i128 d) {
        i128 r = dst + d;
        HARD_CHECK(r > -I128_ACC_LIM && r < I128_ACC_LIM, "contract i128 overflow");
        dst = r;
    };

    u128 TB[16][16];
    // 2D prefix-sum contraction over (X_c, Y_c) eliminating ALL (wP, O, vi, wg) loops from gi!
    // Exact C19 equivalence (since O <= min(wP, bP), (O) implies (G1) & (G2) identically):
    //   - dfa_mode <= 0:  X = wP+bP+nW <= 30-nB  => xc = max(0, X-15) in 0..15
    //                     Y = 2(wP+bP)+Wp+nW-O <= 38-(Bp+nB) => yc = max(0, Y-15) in 0..23
    //   - dfa_mode 1..5:  X == 30-dfa_mode-nB    => xc = X-10 in 0..19 (exact slice, 1D prefix on yc!)
    //                     Y <= 38-(Bp+nB)        => yc = max(0, Y-15) in 0..23
    static constexpr int NX_DIM = 20;
    static constexpr int NY_DIM = 24;
    using Grid2D = std::array<std::array<i128, NY_DIM>, NX_DIM>;
    std::vector<Grid2D> grid_all(136);
    std::vector<Grid2D> grid_ma(dfa_mode == 0 ? 136 : 0);
    uint8_t cell_seen[136];
    uint8_t cell_ma_seen[136];
    uint8_t cell_max_x[136], cell_max_y[136];
    uint8_t cell_ma_max_x[136], cell_ma_max_y[136];
    uint8_t act_cells[136], act_ma_cells[136];
    std::memset(cell_seen, 0, sizeof(cell_seen));
    std::memset(cell_ma_seen, 0, sizeof(cell_ma_seen));

    std::vector<std::array<i128, 136>> w_for_g_all;
    std::vector<std::array<i128, 136>> w_for_g_ma;
    std::vector<std::array<uint8_t, 136>> g_cell_seen;
    std::vector<std::vector<uint8_t>> g_nz_cells;

    const bool exact_c_mode = (dfa_mode >= 1 && dfa_mode <= 5);
    const int x_dim_used = exact_c_mode ? 20 : 16;

    for (const auto& [eek, entries] : by_ee) {
        int e0p = static_cast<int>(eek >> 6);
        int e1p = static_cast<int>(eek & 63U);

        std::unordered_map<uint8_t, std::vector<size_t>> by_ui;
        for (size_t idx = 0; idx < entries.size(); ++idx) {
            by_ui[entries[idx].ui].push_back(idx);
        }

        for (const auto& [ui, idxs] : by_ui) {
            const auto& bgroups = bt.groups_by_u[ui];
            if (bgroups.empty()) continue;

            int u_sum = V1_OF[ui] + V2_OF[ui] + V3_OF[ui];
            size_t ng = bgroups.size();
            if (w_for_g_all.size() < ng) {
                w_for_g_all.resize(ng);
                if (dfa_mode == 0) w_for_g_ma.resize(ng);
                g_cell_seen.resize(ng);
                g_nz_cells.resize(ng);
            }
            for (size_t gi = 0; gi < ng; ++gi) {
                for (uint8_t c : g_nz_cells[gi]) g_cell_seen[gi][c] = 0;
                g_nz_cells[gi].clear();
            }

            // Group idxs ONLY by bP in 0..8 (<= 9 tiny groups, ZERO wP / O / vi loop in gi!)
            std::array<std::vector<size_t>, 9> by_bP;
            for (size_t idx : idxs) {
                by_bP[entries[idx].bP].push_back(idx);
            }

            for (int bP = 0; bP <= 8; ++bP) {
                if (by_bP[bP].empty()) continue;
                int max_bp_allowed = 8 - bP;
                int n_act = 0;
                int n_ma_act = 0;

                // Step 1: Scatter DP * W into compact L1-resident grid_all[cell][xc][yc]
                for (size_t idx : by_bP[bP]) {
                    const auto& e = entries[idx];
                    HARD_CHECK(e.O <= e.wP && e.O <= e.bP, "O > min(wP, bP) violated!");
                    int g = 1;
                    if (use_b2) {
                        if (strict_knp0) g = (u_sum & 1) ? -1 : 1;
                        else {
                            g = gamma_b2(1 - cfg.k_fix - e.kp, u_sum);
                            if (g == 0) continue;
                        }
                    }
                    i128 vg = (g == 1) ? e.val : i128_mul_checked(e.val, g);
                    int max_wp_allowed = 8 - e.wP;
                    int pb = e.wP + bP;
                    int base_Y = 2 * pb - e.O;

                    for (const auto& wg : wt.groups_by_v[e.vi]) {
                        if (wg.W_prom > max_wp_allowed) break;
                        if (wg.min_LW > e0p || wg.min_DW > e1p) continue;
                        int X = pb + wg.nW;
                        int Y = base_Y + wg.W_prom + wg.nW;
                        if (Y > 38) continue;
                        int yc = (Y <= 15) ? 0 : (Y - 15);

                        int xc = -1;
                        if (exact_c_mode) {
                            if (X >= 10 && X <= 29) xc = X - 10;
                        } else {
                            if (X <= 30) xc = (X <= 15) ? 0 : (X - 15);
                        }
                        int xc_ma = -1;
                        if (dfa_mode == 0) {
                            int Xm = X + e.out_v;
                            if (Xm <= 30) xc_ma = (Xm <= 15) ? 0 : (Xm - 15);
                        }
                        if (xc < 0 && xc_ma < 0) continue;

                        for (auto [cell, cf] : wg.cells) {
                            if (TRI_LW[cell] > e0p || TRI_DW[cell] > e1p) continue;
                            i128 prod = i128_mul_checked(vg, static_cast<i128>(cf));
                            if (xc >= 0) {
                                if (!cell_seen[cell]) {
                                    cell_seen[cell] = 1;
                                    act_cells[n_act++] = cell;
                                    cell_max_x[cell] = static_cast<uint8_t>(xc);
                                    cell_max_y[cell] = static_cast<uint8_t>(yc);
                                    std::memset(grid_all[cell].data(), 0,
                                                sizeof(grid_all[cell][0]) * x_dim_used);
                                } else {
                                    if (xc > cell_max_x[cell])
                                        cell_max_x[cell] = static_cast<uint8_t>(xc);
                                    if (yc > cell_max_y[cell])
                                        cell_max_y[cell] = static_cast<uint8_t>(yc);
                                }
                                add_i128_safe(grid_all[cell][xc][yc], prod);
                            }
                            if (xc_ma >= 0) {
                                if (!cell_ma_seen[cell]) {
                                    cell_ma_seen[cell] = 1;
                                    act_ma_cells[n_ma_act++] = cell;
                                    cell_ma_max_x[cell] = static_cast<uint8_t>(xc_ma);
                                    cell_ma_max_y[cell] = static_cast<uint8_t>(yc);
                                    std::memset(grid_ma[cell].data(), 0,
                                                sizeof(grid_ma[cell][0]) * 16);
                                } else {
                                    if (xc_ma > cell_ma_max_x[cell])
                                        cell_ma_max_x[cell] = static_cast<uint8_t>(xc_ma);
                                    if (yc > cell_ma_max_y[cell])
                                        cell_ma_max_y[cell] = static_cast<uint8_t>(yc);
                                }
                                add_i128_safe(grid_ma[cell][xc_ma][yc], prod);
                            }
                        }
                    }
                }
                if (n_act == 0 && n_ma_act == 0) continue;

                // Step 2: 2D (or 1D for exact_c_mode) prefix sum on ONLY touched cells!
                for (int t = 0; t < n_act; ++t) {
                    int cell = act_cells[t];
                    auto& grd = grid_all[cell];
                    int mx = cell_max_x[cell];
                    int my = cell_max_y[cell];
                    for (int x = 0; x <= mx; ++x) {
                        for (int y = 1; y <= my; ++y) {
                            add_i128_safe(grd[x][y], grd[x][y - 1]);
                        }
                    }
                    if (!exact_c_mode) {
                        for (int x = 1; x <= mx; ++x) {
                            for (int y = 0; y <= my; ++y) {
                                add_i128_safe(grd[x][y], grd[x - 1][y]);
                            }
                        }
                    }
                }
                if (dfa_mode == 0) {
                    for (int t = 0; t < n_ma_act; ++t) {
                        int cell = act_ma_cells[t];
                        auto& grd = grid_ma[cell];
                        int mx = cell_ma_max_x[cell];
                        int my = cell_ma_max_y[cell];
                        for (int x = 0; x <= mx; ++x) {
                            for (int y = 1; y <= my; ++y) {
                                add_i128_safe(grd[x][y], grd[x][y - 1]);
                            }
                        }
                        for (int x = 1; x <= mx; ++x) {
                            for (int y = 0; y <= my; ++y) {
                                add_i128_safe(grd[x][y], grd[x - 1][y]);
                            }
                        }
                    }
                }

                // Step 3: O(1) prefix-sum lookup per (gi, active_cell) — ZERO wgid / wP / O / vi!
                for (size_t gi = 0; gi < ng; ++gi) {
                    const auto& gr = bgroups[gi];
                    if (gr.B_prom > max_bp_allowed) continue;
                    int KB = static_cast<int>(gr.B_prom) + static_cast<int>(gr.nB);
                    HARD_CHECK(KB <= 23, "KB > 23");
                    int limY = 23 - KB;
                    int limX = exact_c_mode ? (20 - dfa_mode - static_cast<int>(gr.nB))
                                            : (15 - static_cast<int>(gr.nB));
                    if (limX < 0 || limX >= x_dim_used) continue;

                    auto& dst_all = w_for_g_all[gi];
                    auto& seen_g = g_cell_seen[gi];
                    auto& nz_g = g_nz_cells[gi];

                    for (int t = 0; t < n_act; ++t) {
                        uint8_t cell = act_cells[t];
                        int mx = cell_max_x[cell];
                        if (exact_c_mode && limX > mx) continue;
                        int qx = exact_c_mode ? limX : std::min(limX, mx);
                        int qy = std::min(limY, static_cast<int>(cell_max_y[cell]));
                        i128 vv = grid_all[cell][qx][qy];
                        if (vv == 0) continue;
                        if (!seen_g[cell]) {
                            seen_g[cell] = 1;
                            nz_g.push_back(cell);
                            dst_all[cell] = 0;
                            if (dfa_mode == 0) w_for_g_ma[gi][cell] = 0;
                        }
                        add_i128_safe(dst_all[cell], vv);
                    }
                    if (dfa_mode == 0) {
                        auto& dst_ma = w_for_g_ma[gi];
                        for (int t = 0; t < n_ma_act; ++t) {
                            uint8_t cell = act_ma_cells[t];
                            int qx = std::min(limX, static_cast<int>(cell_ma_max_x[cell]));
                            int qy = std::min(limY, static_cast<int>(cell_ma_max_y[cell]));
                            i128 vv = grid_ma[cell][qx][qy];
                            if (vv == 0) continue;
                            if (!seen_g[cell]) {
                                seen_g[cell] = 1;
                                nz_g.push_back(cell);
                                dst_all[cell] = 0;
                                dst_ma[cell] = 0;
                            }
                            add_i128_safe(dst_ma[cell], vv);
                        }
                    }
                }

                for (int t = 0; t < n_act; ++t) cell_seen[act_cells[t]] = 0;
                for (int t = 0; t < n_ma_act; ++t) cell_ma_seen[act_ma_cells[t]] = 0;
            }

            // Step 4: Pure u128 TB[LB][DW] + Bhat transform + exact S256 dot product per active gi!
            for (size_t gi = 0; gi < ng; ++gi) {
                const auto& nz_g = g_nz_cells[gi];
                if (nz_g.empty()) continue;
                const auto& gr = bgroups[gi];
                int max_LW = -1, max_DW = -1;
                for (uint8_t cell : nz_g) {
                    int lw = TRI_LW[cell], dw = TRI_DW[cell];
                    if (lw > max_LW) max_LW = lw;
                    if (dw > max_DW) max_DW = dw;
                }
                int max_LB = std::min<int>(gr.max_LB, e0p);
                for (int LB = 0; LB <= max_LB; ++LB) {
                    for (int DW = 0; DW <= max_DW; ++DW) TB[LB][DW] = 0;
                }
                for (auto [LB, DB, cf] : gr.items) {
                    if (LB > max_LB || DB > e1p) continue;
                    int lim_DW = std::min(max_DW, e1p - DB);
                    for (int DW = 0; DW <= lim_DW; ++DW) {
                        TB[LB][DW] += static_cast<u128>(cf) * COMB64[e1p - DW][DB];
                        HARD_CHECK(TB[LB][DW] < U128_LIM, "TB u128 overflow");
                    }
                }
                const auto& dst_all = w_for_g_all[gi];
                for (uint8_t cell : nz_g) {
                    i128 va = dst_all[cell];
                    i128 vm = (dfa_mode == 0) ? w_for_g_ma[gi][cell] : 0;
                    if (va == 0 && vm == 0) continue;
                    int LW = TRI_LW[cell], DW = TRI_DW[cell];
                    int lim_LB = std::min(max_LB, e0p - LW);
                    u128 acc_b = 0;
                    for (int LB = 0; LB <= lim_LB; ++LB) {
                        u128 tv = TB[LB][DW];
                        if (tv == 0) continue;
                        u64 cm = COMB64[e0p - LW][LB];
                        HARD_CHECK(tv <= U128_LIM / cm, "Bhat u128 mul overflow");
                        acc_b += tv * cm;
                        HARD_CHECK(acc_b < U128_LIM, "Bhat u128 add overflow");
                    }
                    if (acc_b == 0) continue;
                    U256 mult = U256::mul_u64(
                        U256::mul_u64(U256::from_u128(acc_b), COMB64[e0p][LW]), COMB64[e1p][DW]);
                    if (va != 0) {
                        tot_all = S256::add(tot_all, S256::mul_u256(S256::from_i128(va), mult));
                    }
                    if (vm != 0) {
                        tot_ma = S256::add(tot_ma, S256::mul_u256(S256::from_i128(vm), mult));
                    }
                }
            }
        }
    }

    EvalResult res;
    res.signed_no_modea = tot_all;
    res.signed_with_modea = tot_ma;
    res.n_buckets = by_ee.size();
    if (dfa_mode != 0) {
        if (!tot_all.neg) res.no_modea = tot_all.mag;
    } else {
        if (!tot_all.neg) res.no_modea = tot_all.mag;
        if (!tot_ma.neg) res.with_modea = tot_ma.mag;
    }
    return res;
}

static EvalResult contract_final_dp(const PartitionedDP& dp, const PairConfig& cfg, bool sk_light,
                                    bool sK_light, bool use_b2, int dfa_mode) {
    int same_col = (sk_light == sK_light) ? 1 : 0;
    const BTable& bt = get_btable(cfg.fixbr, same_col);
    return contract_final_dp_with_bt(dp, cfg, sk_light, sK_light, use_b2, dfa_mode, bt, false, -1);
}

// Run partitioned 8-file DP with V1=ko+v1, V2=kd+v2 merger, Rank-1/8 & Horiz-Ray decoupling,
// and optimal file order for (!use_rays && dfa_mode == -1)!
static EvalResult run_pair_dp(const PairConfig& cfg, bool use_b2, bool use_rays, int dfa_mode,
                              u64 M_explicit = 0, int exp_ko = 0, int exp_kd = 0) {
    auto t_start = std::chrono::steady_clock::now();
    KingZones Z = compute_king_zones(cfg.sk, false);
    KingZones W = compute_king_zones(cfg.sK, true);
    bool sk_light = is_light_sq(cfg.sk);
    bool sK_light = is_light_sq(cfg.sK);
    int fk = sq_file(cfg.sk);
    int rk = sq_rank(cfg.sk);

    TruncatedRays tr = compute_truncated_rays(cfg.sk, cfg.sK);

    // Decouple horizontal rays E/W when use_rays && (rk == 1 || rk == 8):
    // they lie strictly on rank rk (zero pawns, zero collisions with rays 2..7)!
    bool decouple_horiz = use_rays && (rk == 1 || rk == 8);

    // Mask of all squares reachable by rays that stay INSIDE the 8-file DP
    u64 ray_in_dp_mask = M_explicit;
    if (use_rays) {
        ray_in_dp_mask = 0;
        for (int r_idx = 0; r_idx < 8; ++r_idx) {
            if (decouple_horiz && (r_idx == 0 || r_idx == 1)) continue;
            if (tr.len[r_idx] >= 2) {
                for (int d = 1; d <= tr.len[r_idx]; ++d) {
                    ray_in_dp_mask |= sq_bit(tr.sq[r_idx][d]);
                }
            }
        }
    }

    // Decoupled Rank-1 & Rank-8 squares (no pawns ever, not fixed, not touched by in-DP rays)
    u64 local_all = Z.orth | Z.diag | Z.knight | (use_b2 ? (W.orth | W.diag | W.knight) : 0ULL);
    u64 r18_mask = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r : {1, 8}) {
            int s = sq_idx(f, r);
            u64 b = sq_bit(s);
            if ((cfg.fixed_occ_mask & b) || (ray_in_dp_mask & b)) continue;
            if (local_all & b) r18_mask |= b;
        }
    }

    const LayeredDFA* dfa = nullptr;
    if (dfa_mode == 0) dfa = &g_modea.unified;
    else if (dfa_mode >= 1 && dfa_mode <= 5) dfa = &g_modea.fail_cap[dfa_mode];

    PartitionedDP cur, nxt;
    {
        // Note: WTable includes (-1)^(V1+V2+V3). For explicit ray mask (!use_rays), cancel
        // (-1)^(exp_ko+exp_kd) in init_val so explicit ray S_k terms stay positive!
        i128 init_val = (!use_rays && ((exp_ko + exp_kd) & 1)) ? -1 : 1;
        int init_vi = v_index(exp_ko, exp_kd, 0);
        uint32_t g0 = PartitionedDP::pack_grp(init_vi, 0, 0);
        cur.by_grp[g0].init(64);
        cur.by_grp[g0].add(pack_inner_key(cfg.fix_wP, cfg.fix_bP, 0, 0, 0, 0, 0), init_val);
    }

    size_t max_states = 1;
    int min_O_req = (dfa_mode >= 1 && dfa_mode <= 5) ? std::max(0, 8 - 2 * dfa_mode) : 0;
    int max_kp = use_b2 ? (1 - cfg.k_fix) : 0;

    // Group active cur groups by ract (0..7) ONCE per file + cache delta groups by M_f
    std::array<std::vector<std::pair<uint32_t, const SmallDPMap*>>, 8> by_ract;
    std::unordered_map<u64, std::vector<FileDeltaGroup>> delta_cache;

    auto apply_file_step = [&](int f, int step_idx, int req_in_ract, int out_ract, u64 M_f,
                               int dV1_ray, int dV2_ray) {
        const auto& grps_in = by_ract[req_in_ract];
        if (grps_in.empty()) return;
        auto it_d = delta_cache.find(M_f);
        if (it_d == delta_cache.end()) {
            it_d = delta_cache
                       .emplace(M_f, build_file_delta_groups(f, cfg, Z, W, sk_light, M_f, r18_mask,
                                                             use_b2, dfa != nullptr))
                       .first;
        }
        const auto& dgroups = it_d->second;
        if (dgroups.empty()) return;
        int rem_files = 7 - step_idx;

        for (const auto& [in_grp, src_mp] : grps_in) {
            int in_vi = static_cast<int>(in_grp & 255U);
            int in_ui = static_cast<int>((in_grp >> 8) & 255U);
            int v1 = V1_OF[in_vi], v2 = V2_OF[in_vi], v3 = V3_OF[in_vi];
            int u1 = V1_OF[in_ui], u2 = V2_OF[in_ui], u3 = V3_OF[in_ui];

            for (const auto& dg : dgroups) {
                int nv1 = v1 + dg.dv1 + dV1_ray;
                int nv2 = v2 + dg.dv2 + dV2_ray;
                int nv3 = v3 + dg.dv3;
                if (nv1 > 4 || nv2 > 4 || nv3 > 8) continue;
                int max_wP = 8 - w_prom_min_bound(cfg.fixwr, nv1, nv2, nv3);
                if (max_wP < cfg.fix_wP) continue;

                int nu1 = u1 + dg.du1, nu2 = u2 + dg.du2, nu3 = u3 + dg.du3;
                if (nu1 > 4 || nu2 > 4 || nu3 > 8) continue;
                int max_bP = use_b2 ? (8 - b_prom_min_bound(cfg.fixbr, nu1, nu2, nu3)) : 8;
                if (max_bP < cfg.fix_bP) continue;

                int nvi = v_index(nv1, nv2, nv3);
                int nui = use_b2 ? v_index(nu1, nu2, nu3) : 0;
                uint32_t out_grp = PartitionedDP::pack_grp(nvi, nui, out_ract);
                SmallDPMap& dst = nxt.by_grp[out_grp];
                if (dst.keys.empty()) {
                    dst.init(std::max<size_t>(64, src_mp->size() * 2));
                }

                for (uint32_t sl : src_mp->used_slots) {
                    i128 bv = src_mp->vals[sl];
                    if (bv == 0) continue;
                    uint32_t ik = src_mp->keys[sl];
                    int wP = static_cast<int>(ik & 15U);
                    int bP = static_cast<int>((ik >> 4) & 15U);
                    int O = static_cast<int>((ik >> 8) & 15U);
                    int st = static_cast<int>((ik >> 12) & 63U);
                    int kp = static_cast<int>((ik >> 18) & 1U);
                    int o0 = static_cast<int>((ik >> 19) & 63U);
                    int o1 = static_cast<int>((ik >> 25) & 63U);

                    for (const auto& fd : dg.items) {
                        int nw = wP + fd.dw;
                        if (nw > max_wP) continue;
                        int nb = bP + fd.db;
                        if (nb > max_bP) continue;
                        int nO = O + fd.opp;
                        if (nO + rem_files < min_O_req) continue;
                        int nkp = kp + fd.dkp;
                        if (nkp > max_kp) continue;
                        int nst = dfa ? dfa->trans[f][st][fd.role] : 0;
                        dst.add(pack_inner_key(nw, nb, nO, nst, use_b2 ? nkp : 0, o0 + fd.docc0,
                                               o1 + fd.docc1),
                                i128_mul_checked(bv, static_cast<i128>(fd.ways)));
                    }
                }
            }
        }
    };

    // Determine file processing order:
    //   - When !use_rays && dfa_mode == -1, files are 100% commutative -> put non-local files FIRST!
    //   - Otherwise strictly f = 0..7!
    int file_order[8] = {0, 1, 2, 3, 4, 5, 6, 7};
    if (!use_rays && dfa_mode == -1) {
        int score[8];
        for (int f = 0; f < 8; ++f) {
            int cnt = 0;
            for (int r = 2; r <= 7; ++r) {
                u64 b = sq_bit(sq_idx(f, r));
                if ((cfg.fixed_occ_mask | M_explicit) & b) continue;
                if (local_all & b) ++cnt;
            }
            score[f] = cnt * 16 + f;
        }
        std::sort(file_order, file_order + 8, [&](int a, int b) { return score[a] < score[b]; });
    }

    for (int step = 0; step < 8; ++step) {
        int f = file_order[step];
        for (int r = 0; r < 8; ++r) by_ract[r].clear();
        for (const auto& [grp, mp] : cur.by_grp) {
            if (mp.size() == 0) continue;
            int ract = static_cast<int>((grp >> 16) & 7U);
            by_ract[ract].push_back({grp, &mp});
        }
        delta_cache.clear();
        nxt.by_grp.clear();

        if (!use_rays) {
            u64 file_mask = 0;
            for (int r = 1; r <= 8; ++r) file_mask |= sq_bit(sq_idx(f, r));
            apply_file_step(f, step, 0, 0, M_explicit & file_mask, 0, 0);
        } else if (f < fk) {
            static constexpr int L_RAY[3] = {1, 6, 7};  // W, NW, SW
            int dist = fk - f;
            for (int in_act = 0; in_act < 8; ++in_act) {
                if (by_ract[in_act].empty()) continue;
                int can_start_mask = 0;
                for (int b = 0; b < 3; ++b) {
                    if (decouple_horiz && b == 0) continue;
                    if (!(in_act & (1 << b))) {
                        if (dist >= 2 && dist <= tr.len[L_RAY[b]]) can_start_mask |= (1 << b);
                    }
                }
                for (int start_sub = can_start_mask;; start_sub = (start_sub - 1) & can_start_mask) {
                    int active_here = in_act | start_sub;
                    u64 M_f = 0;
                    int dV1 = 0, dV2 = 0;
                    bool ok = true;
                    for (int b = 0; b < 3; ++b) {
                        if (active_here & (1 << b)) {
                            int r_idx = L_RAY[b];
                            if (dist > tr.len[r_idx]) {
                                ok = false;
                                break;
                            }
                            M_f |= sq_bit(tr.sq[r_idx][dist]);
                        }
                        if (start_sub & (1 << b)) {
                            if (b == 0) ++dV1;
                            else ++dV2;
                        }
                    }
                    if (ok) {
                        int out_act = (f == fk - 1) ? 0 : active_here;
                        apply_file_step(f, step, in_act, out_act, M_f, dV1, dV2);
                    }
                    if (start_sub == 0) break;
                }
            }
        } else if (f == fk) {
            for (int dN = 0; dN <= tr.len[2]; ++dN) {
                if (dN == 1) continue;
                u64 maskN = 0;
                for (int j = 1; j <= dN; ++j) maskN |= sq_bit(tr.sq[2][j]);
                for (int dS = 0; dS <= tr.len[3]; ++dS) {
                    if (dS == 1) continue;
                    u64 maskS = 0;
                    for (int j = 1; j <= dS; ++j) maskS |= sq_bit(tr.sq[3][j]);
                    int dV1 = (dN >= 2 ? 1 : 0) + (dS >= 2 ? 1 : 0);
                    apply_file_step(f, step, 0, 0, maskN | maskS, dV1, 0);
                }
            }
        } else {
            static constexpr int R_RAY[3] = {0, 4, 5};  // E, NE, SE
            int dist = f - fk;
            if (dist == 1) {
                int can_act = 0;
                for (int b = 0; b < 3; ++b) {
                    if (decouple_horiz && b == 0) continue;
                    if (tr.len[R_RAY[b]] >= 2) can_act |= (1 << b);
                }
                for (int act = can_act;; act = (act - 1) & can_act) {
                    u64 M_f = 0;
                    int dV1 = 0, dV2 = 0;
                    for (int b = 0; b < 3; ++b) {
                        if (act & (1 << b)) {
                            M_f |= sq_bit(tr.sq[R_RAY[b]][1]);
                            if (b == 0) ++dV1;
                            else ++dV2;
                        }
                    }
                    apply_file_step(f, step, 0, act, M_f, dV1, dV2);
                    if (act == 0) break;
                }
            } else {
                for (int in_act = 0; in_act < 8; ++in_act) {
                    if (by_ract[in_act].empty()) continue;
                    u64 M_f = 0;
                    int can_cont = 0;
                    bool ok = true;
                    for (int b = 0; b < 3; ++b) {
                        if (in_act & (1 << b)) {
                            int r_idx = R_RAY[b];
                            if (dist > tr.len[r_idx]) {
                                ok = false;
                                break;
                            }
                            M_f |= sq_bit(tr.sq[r_idx][dist]);
                            if (dist < tr.len[r_idx]) can_cont |= (1 << b);
                        }
                    }
                    if (!ok) continue;
                    for (int out_act = can_cont;; out_act = (out_act - 1) & can_cont) {
                        apply_file_step(f, step, in_act, out_act, M_f, 0, 0);
                        if (out_act == 0) break;
                    }
                }
            }
        }

        cur = std::move(nxt);
        max_states = std::max(max_states, cur.total_states());
    }

    // Post-file-7 exact convolution of decoupled Rank-1/8 squares AND Rank-1/8 horizontal rays!
    if (r18_mask != 0 || decouple_horiz) {
        struct R18Delta {
            uint8_t dv1, dv2, dv3, du1, du2, du3, docc0, docc1;
            i64 ways;
        };
        std::unordered_map<u64, i64> r18_map;

        int max_dE = decouple_horiz ? tr.len[0] : 0;
        int max_dW = decouple_horiz ? tr.len[1] : 0;

        for (int dE = 0; dE <= max_dE; ++dE) {
            if (dE == 1) continue;
            u64 mE = 0;
            for (int j = 1; j <= dE; ++j) mE |= sq_bit(tr.sq[0][j]);
            for (int dW = 0; dW <= max_dW; ++dW) {
                if (dW == 1) continue;
                u64 mW = 0;
                for (int j = 1; j <= dW; ++j) mW |= sq_bit(tr.sq[1][j]);
                u64 mH = mE | mW;
                int base_dv1 = (dE >= 2 ? 1 : 0) + (dW >= 2 ? 1 : 0);
                int base_o0 = 0, base_o1 = 0;
                for (u64 tmp = mH; tmp; tmp &= tmp - 1) {
                    int s = __builtin_ctzll(tmp);
                    if (is_light_sq(s) == sk_light) ++base_o0;
                    else ++base_o1;
                }

                // Collect remaining r18 squares NOT covered by mH
                int sqs[16];
                int nsq = 0;
                for (u64 rem = r18_mask & ~mH; rem; rem &= rem - 1) {
                    sqs[nsq++] = __builtin_ctzll(rem);
                }

                auto dfs = [&](auto& self, int idx, int dv1, int dv2, int dv3, int du1, int du2,
                               int du3, int o0, int o1) -> void {
                    if (idx == nsq) {
                        u64 k = static_cast<u64>(dv1) | (static_cast<u64>(dv2) << 4) |
                                (static_cast<u64>(dv3) << 8) | (static_cast<u64>(du1) << 12) |
                                (static_cast<u64>(du2) << 16) | (static_cast<u64>(du3) << 20) |
                                (static_cast<u64>(o0) << 24) | (static_cast<u64>(o1) << 30);
                        r18_map[k] += 1;
                        return;
                    }
                    int s = sqs[idx];
                    u64 b = sq_bit(s);
                    bool c0 = (is_light_sq(s) == sk_light);
                    int zz = (Z.orth & b) ? 1 : ((Z.diag & b) ? 2 : ((Z.knight & b) ? 3 : 0));
                    int wz = (W.orth & b) ? 1 : ((W.diag & b) ? 2 : ((W.knight & b) ? 3 : 0));
                    // 0: empty
                    self(self, idx + 1, dv1, dv2, dv3, du1, du2, du3, o0, o1);
                    // 1: S_W
                    if (zz > 0) {
                        self(self, idx + 1, dv1 + (zz == 1), dv2 + (zz == 2), dv3 + (zz == 3), du1,
                             du2, du3, o0 + (c0 ? 1 : 0), o1 + (c0 ? 0 : 1));
                    }
                    // 2: S_B
                    if (use_b2 && wz > 0) {
                        self(self, idx + 1, dv1, dv2, dv3, du1 + (wz == 1), du2 + (wz == 2),
                             du3 + (wz == 3), o0 + (c0 ? 1 : 0), o1 + (c0 ? 0 : 1));
                    }
                };
                dfs(dfs, 0, base_dv1, 0, 0, 0, 0, 0, base_o0, base_o1);
            }
        }

        std::vector<R18Delta> r18_deltas;
        r18_deltas.reserve(r18_map.size());
        for (const auto& [k, ways] : r18_map) {
            r18_deltas.push_back(R18Delta{
                static_cast<uint8_t>(k & 15ULL), static_cast<uint8_t>((k >> 4) & 15ULL),
                static_cast<uint8_t>((k >> 8) & 15ULL), static_cast<uint8_t>((k >> 12) & 15ULL),
                static_cast<uint8_t>((k >> 16) & 15ULL), static_cast<uint8_t>((k >> 20) & 15ULL),
                static_cast<uint8_t>((k >> 24) & 63ULL), static_cast<uint8_t>((k >> 30) & 63ULL),
                ways});
        }

        nxt.by_grp.clear();
        for (const auto& [in_grp, src_mp] : cur.by_grp) {
            if (src_mp.size() == 0) continue;
            int ract = static_cast<int>((in_grp >> 16) & 7U);
            HARD_CHECK(ract == 0, "Non-zero ract before R18 convolution!");
            int in_vi = static_cast<int>(in_grp & 255U);
            int in_ui = static_cast<int>((in_grp >> 8) & 255U);
            int v1 = V1_OF[in_vi], v2 = V2_OF[in_vi], v3 = V3_OF[in_vi];
            int u1 = V1_OF[in_ui], u2 = V2_OF[in_ui], u3 = V3_OF[in_ui];

            for (const auto& rd : r18_deltas) {
                int nv1 = v1 + rd.dv1, nv2 = v2 + rd.dv2, nv3 = v3 + rd.dv3;
                if (nv1 > 4 || nv2 > 4 || nv3 > 8) continue;
                int max_wP = 8 - w_prom_min_bound(cfg.fixwr, nv1, nv2, nv3);
                if (max_wP < cfg.fix_wP) continue;
                int nu1 = u1 + rd.du1, nu2 = u2 + rd.du2, nu3 = u3 + rd.du3;
                if (nu1 > 4 || nu2 > 4 || nu3 > 8) continue;
                int max_bP = use_b2 ? (8 - b_prom_min_bound(cfg.fixbr, nu1, nu2, nu3)) : 8;
                if (max_bP < cfg.fix_bP) continue;

                uint32_t out_grp = PartitionedDP::pack_grp(
                    v_index(nv1, nv2, nv3), use_b2 ? v_index(nu1, nu2, nu3) : 0, 0);
                SmallDPMap& dst = nxt.by_grp[out_grp];
                if (dst.keys.empty()) dst.init(std::max<size_t>(64, src_mp.size() * 2));

                for (uint32_t sl : src_mp.used_slots) {
                    i128 bv = src_mp.vals[sl];
                    if (bv == 0) continue;
                    uint32_t ik = src_mp.keys[sl];
                    int wP = static_cast<int>(ik & 15U);
                    int bP = static_cast<int>((ik >> 4) & 15U);
                    if (wP > max_wP || bP > max_bP) continue;
                    int o0 = static_cast<int>((ik >> 19) & 63U) + rd.docc0;
                    int o1 = static_cast<int>((ik >> 25) & 63U) + rd.docc1;
                    uint32_t nk = (ik & 0x7FFFFU) | (static_cast<uint32_t>(o0) << 19) |
                                  (static_cast<uint32_t>(o1) << 25);
                    dst.add(nk, i128_mul_checked(bv, static_cast<i128>(rd.ways)));
                }
            }
        }
        cur = std::move(nxt);
        max_states = std::max(max_states, cur.total_states());
    }

    auto t_mid = std::chrono::steady_clock::now();
    EvalResult res = contract_final_dp(cur, cfg, sk_light, sK_light, use_b2, dfa_mode);
    auto t_end = std::chrono::steady_clock::now();
    res.max_dp_states = max_states;
    res.final_dp_states = cur.total_states();
    res.t_dp_ms = std::chrono::duration<double, std::milli>(t_mid - t_start).count();
    res.t_contract_ms = std::chrono::duration<double, std::milli>(t_end - t_mid).count();
    return res;
}

// Convenience wrapper: compute (no_modea, with_modea) using fast per-cap subtraction c=1..5!
struct FullPairResult {
    U256 R0, R0A, R0B, R0AB;
    U256 R1, R2, R1B, R3;
    size_t max_dp_states{0};
};

static std::pair<U256, U256> eval_pair_fast(const PairConfig& cfg, bool use_b2, bool use_rays,
                                            size_t* out_max_states = nullptr) {
    EvalResult base = run_pair_dp(cfg, use_b2, use_rays, -1);
    HARD_CHECK(!base.signed_no_modea.neg, "Negative base count in eval_pair_fast!");
    U256 val_all = base.signed_no_modea.to_u256();
    size_t mx = base.max_dp_states;

    U256 tot_fail(0);
    for (int c = 1; c <= 5; ++c) {
        EvalResult fc = run_pair_dp(cfg, use_b2, use_rays, c);
        HARD_CHECK(!fc.signed_no_modea.neg, "Negative Mode A fail count!");
        tot_fail = U256::add(tot_fail, fc.signed_no_modea.to_u256());
        mx = std::max(mx, fc.max_dp_states);
    }
    U256 val_ma = U256::sub(val_all, tot_fail);
    if (out_max_states) *out_max_states = mx;
    return {val_all, val_ma};
}

// =============================================================================
// 8. Orthogonal Engine #2 (for --selftest): Direct k_np = 0 + k_np = 1 Partition
//    AND Direct Explicit All-Ray Tuple Enumerator
// =============================================================================

static std::pair<U256, U256> eval_pair_direct_k0k1_nonray(const PairConfig& cfg) {
    // Runs Signed Local IE ONLY for k_np = 0 (strictly (-1)^u, NEVER using gamma_1(u)!)
    // plus explicit sum over placing 1 designated Black attacker ('q'/'r' in W1, 'q'/'b' in W2,
    // 'n' in W3) on one free square s in W_loc, removing s from board & 1 piece from Black army!
    // Deliberately uses plain f=0..7 order with NO Rank-1/8 decoupling as an independent cross-check!
    KingZones Z = compute_king_zones(cfg.sk, false);
    KingZones W = compute_king_zones(cfg.sK, true);
    bool sk_light = is_light_sq(cfg.sk);
    bool sK_light = is_light_sq(cfg.sK);
    int same_col = (sk_light == sK_light) ? 1 : 0;

    auto eval_knp0_custom = [&](const PairConfig& c2, int b_tau /* -1 for full BTable, 0..4 for m1 */,
                                int req_kp_exact /* -1 for kp <= 1-k_fix, 0 for kp==0 only */) -> U256 {
        PartitionedDP cur, nxt;
        uint32_t g0 = PartitionedDP::pack_grp(0, 0, 0);
        cur.by_grp[g0].init(64);
        cur.by_grp[g0].add(pack_inner_key(c2.fix_wP, c2.fix_bP, 0, 0, 0, 0, 0), 1);
        int max_kp = (req_kp_exact >= 0) ? std::min(req_kp_exact, 1 - c2.k_fix) : (1 - c2.k_fix);
        for (int f = 0; f < 8; ++f) {
            nxt.by_grp.clear();
            auto dgroups = build_file_delta_groups(f, c2, Z, W, sk_light, 0, 0, true, false);
            for (const auto& [in_grp, src_mp] : cur.by_grp) {
                int in_vi = static_cast<int>(in_grp & 255U);
                int in_ui = static_cast<int>((in_grp >> 8) & 255U);
                int v1 = V1_OF[in_vi], v2 = V2_OF[in_vi], v3 = V3_OF[in_vi];
                int u1 = V1_OF[in_ui], u2 = V2_OF[in_ui], u3 = V3_OF[in_ui];
                for (const auto& dg : dgroups) {
                    int nv1 = v1 + dg.dv1, nv2 = v2 + dg.dv2, nv3 = v3 + dg.dv3;
                    if (nv1 > 4 || nv2 > 4 || nv3 > 8) continue;
                    int max_wP = 8 - w_prom_min_bound(c2.fixwr, nv1, nv2, nv3);
                    if (max_wP < c2.fix_wP) continue;
                    int nu1 = u1 + dg.du1, nu2 = u2 + dg.du2, nu3 = u3 + dg.du3;
                    if (nu1 > 4 || nu2 > 4 || nu3 > 8) continue;
                    uint32_t out_grp = PartitionedDP::pack_grp(v_index(nv1, nv2, nv3),
                                                               v_index(nu1, nu2, nu3), 0);
                    SmallDPMap& dst = nxt.by_grp[out_grp];
                    if (dst.keys.empty()) dst.init(std::max<size_t>(64, src_mp.size() * 2));
                    for (uint32_t sl : src_mp.used_slots) {
                        i128 bv = src_mp.vals[sl];
                        if (bv == 0) continue;
                        uint32_t ik = src_mp.keys[sl];
                        int wP = static_cast<int>(ik & 15U);
                        int bP = static_cast<int>((ik >> 4) & 15U);
                        int O = static_cast<int>((ik >> 8) & 15U);
                        int kp = static_cast<int>((ik >> 18) & 1U);
                        int o0 = static_cast<int>((ik >> 19) & 63U);
                        int o1 = static_cast<int>((ik >> 25) & 63U);
                        for (const auto& fd : dg.items) {
                            int nw = wP + fd.dw;
                            if (nw > max_wP) continue;
                            int nb = bP + fd.db;
                            if (nb > 8) continue;
                            int nkp = kp + fd.dkp;
                            if (nkp > max_kp) continue;
                            dst.add(pack_inner_key(nw, nb, O + fd.opp, 0, nkp, o0 + fd.docc0,
                                                   o1 + fd.docc1),
                                    i128_mul_checked(bv, static_cast<i128>(fd.ways)));
                        }
                    }
                }
            }
            cur = std::move(nxt);
        }

        const BTable& bt = (b_tau < 0) ? get_btable(c2.fixbr, same_col)
                                       : get_btable_m1(c2.fixbr, same_col, b_tau);
        EvalResult er =
            contract_final_dp_with_bt(cur, c2, sk_light, sK_light, true, -1, bt, true, req_kp_exact);
        return er.signed_no_modea.to_u256();
    };

    // Part A: k_np == 0 (for all kp <= 1 - k_fix)
    U256 ans_all = eval_knp0_custom(cfg, -1, -1);

    // Part B: k_np == 1 (only possible when k_fix == 0 and kp == 0!)
    if (cfg.k_fix == 0) {
        auto add_zone = [&](u64 zmask, std::initializer_list<int> taus) {
            for (int s = 0; s < 64; ++s) {
                u64 b = sq_bit(s);
                if (!(zmask & b)) continue;
                if (cfg.fixed_occ_mask & b) continue;
                PairConfig c2 = cfg;
                c2.fixed_occ_mask |= b;
                for (int tau : taus) {
                    ans_all = U256::add(ans_all, eval_knp0_custom(c2, tau, 0));
                }
            }
        };
        add_zone(W.orth, {0, 1});
        add_zone(W.diag, {2, 3});
        add_zone(W.knight, {4});
    }
    return {ans_all, U256(0)};
}

// Naive explicit ray-tuple enumerator (for --selftest cross-check against 3-bit outward automaton!)
struct RayOrderResult {
    U256 total_all, total_ma;
    U256 S_all[9], S_ma[9];
};

static RayOrderResult eval_pair_naive_rays(const PairConfig& cfg, bool use_b2) {
    TruncatedRays tr = compute_truncated_rays(cfg.sk, cfg.sK);
    RayOrderResult out;
    // DFS over all 8 rays explicitly
    auto dfs = [&](auto& self, int r_idx, u64 M, int ko, int kd) -> void {
        if (r_idx == 8) {
            EvalResult base = run_pair_dp(cfg, use_b2, false, -1, M, ko, kd);
            U256 a = base.signed_no_modea.to_u256();
            U256 tot_f(0);
            for (int c = 1; c <= 5; ++c) {
                EvalResult fc = run_pair_dp(cfg, use_b2, false, c, M, ko, kd);
                tot_f = U256::add(tot_f, fc.signed_no_modea.to_u256());
            }
            U256 ma = U256::sub(a, tot_f);
            int ord = ko + kd;
            out.S_all[ord] = U256::add(out.S_all[ord], a);
            out.S_ma[ord] = U256::add(out.S_ma[ord], ma);
            return;
        }
        // Ray inactive
        self(self, r_idx + 1, M, ko, kd);
        // Ray active at distance d = 2..tr.len[r_idx]
        u64 seg = 0;
        for (int d = 1; d <= tr.len[r_idx]; ++d) {
            seg |= sq_bit(tr.sq[r_idx][d]);
            if (d >= 2) {
                if (r_idx < 4) self(self, r_idx + 1, M | seg, ko + 1, kd);
                else self(self, r_idx + 1, M | seg, ko, kd + 1);
            }
        }
    };
    dfs(dfs, 0, 0ULL, 0, 0);

    S256 sa = S256::zero(), sma = S256::zero();
    for (int k = 0; k <= 8; ++k) {
        S256 ta = S256::from_u256(out.S_all[k]);
        S256 tma = S256::from_u256(out.S_ma[k]);
        if (k & 1) {
            sa = S256::sub(sa, ta);
            sma = S256::sub(sma, tma);
        } else {
            sa = S256::add(sa, ta);
            sma = S256::add(sma, tma);
        }
    }
    out.total_all = sa.to_u256();
    out.total_ma = sma.to_u256();
    return out;
}

// =============================================================================
// 9. Exact 32-Subcase & 1,806-Pair Generator (SPEC_R3.md Section 4)
// =============================================================================

struct SubcaseDef {
    int wc;    // bit 0 = K (h1), bit 1 = Q (a1) -> 0..3
    int bc;    // bit 0 = k (h8), bit 1 = q (a8) -> 0..3
    int fixp;  // 0 or 1
    std::string label;
    int fixwr() const { return __builtin_popcount(wc); }
    int fixbr() const { return __builtin_popcount(bc); }
    int case18_id() const { return (fixwr() * 3 + fixbr()) * 2 + fixp; }
};

static std::string wc_str(int wc) {
    static const char* T[4] = {"-", "K", "Q", "KQ"};
    return T[wc];
}
static std::string bc_str(int bc) {
    static const char* T[4] = {"-", "k", "q", "kq"};
    return T[bc];
}

static std::vector<SubcaseDef> all_32_subcases() {
    std::vector<SubcaseDef> v;
    for (int wc = 0; wc < 4; ++wc) {
        for (int bc = 0; bc < 4; ++bc) {
            for (int fixp = 0; fixp < 2; ++fixp) {
                v.push_back(SubcaseDef{
                    wc, bc, fixp,
                    "(" + wc_str(wc) + "," + bc_str(bc) + "," + (fixp ? "EP" : "noEP") + ")"});
            }
        }
    }
    return v;
}

struct EPBranch {
    int bf, wf;
    bool is_branch_r;  // if true, (bf-1, 5) is in no_wpawn_mask
    int weight;        // 1 normally; 2 if L-R symmetric on (-,-,EP)
};

static std::vector<EPBranch> ep_branches_for_subcase(const SubcaseDef& sc, bool allow_mirror) {
    std::vector<EPBranch> out;
    if (sc.fixp == 0) return out;
    bool sym = allow_mirror && (sc.wc == 0 && sc.bc == 0);
    int max_bf = sym ? 3 : 7;
    int w = sym ? 2 : 1;
    for (int bf = 0; bf <= max_bf; ++bf) {
        if (bf == 0) {
            out.push_back(EPBranch{0, 1, false, w});
        } else if (bf == 7) {
            out.push_back(EPBranch{7, 6, false, w});
        } else {
            out.push_back(EPBranch{bf, bf - 1, false, w});  // Branch L
            out.push_back(EPBranch{bf, bf + 1, true, w});   // Branch R
        }
    }
    return out;
}

// Build PairConfig for (subcase, optional EPBranch, sk, sK), returning false if invalid pair!
static bool make_pair_config(const SubcaseDef& sc, const EPBranch* ep, int sk, int sK,
                             PairConfig& out) {
    if (!kings_non_adjacent(sk, sK)) return false;
    u64 f_occ = 0, f_wP = 0, f_bP = 0, no_wp = 0;
    int e1 = sq_idx(4, 1), h1 = sq_idx(7, 1), a1 = sq_idx(0, 1);
    int e8 = sq_idx(4, 8), h8 = sq_idx(7, 8), a8 = sq_idx(0, 8);

    if (sc.wc != 0) {
        if (sK != e1) return false;
        f_occ |= sq_bit(e1);
        if (sc.wc & 1) f_occ |= sq_bit(h1);
        if (sc.wc & 2) f_occ |= sq_bit(a1);
    }
    if (sc.bc != 0) {
        if (sk != e8) return false;
        f_occ |= sq_bit(e8);
        if (sc.bc & 1) f_occ |= sq_bit(h8);
        if (sc.bc & 2) f_occ |= sq_bit(a8);
    }
    if (sc.fixp == 1) {
        HARD_CHECK(ep != nullptr, "Missing EPBranch when fixp==1");
        int bp_sq = sq_idx(ep->bf, 5);
        int wp_sq = sq_idx(ep->wf, 5);
        int ep6 = sq_idx(ep->bf, 6);
        int ep7 = sq_idx(ep->bf, 7);
        f_occ |= sq_bit(bp_sq) | sq_bit(wp_sq) | sq_bit(ep6) | sq_bit(ep7);
        f_bP |= sq_bit(bp_sq);
        f_wP |= sq_bit(wp_sq);
        if (ep->is_branch_r) {
            no_wp |= sq_bit(sq_idx(ep->bf - 1, 5));
        }
    }
    // Check free kings do not collide with fixed squares
    if (sc.bc == 0 && (f_occ & sq_bit(sk))) return false;
    if (sc.wc == 0 && (f_occ & sq_bit(sK))) return false;
    f_occ |= sq_bit(sk) | sq_bit(sK);

    // Condition 4 (SPEC_R3.md Sec 4.1): no fixed White local attack on s_k
    if ((sc.wc & 1) && (sk == sq_idx(6, 1) || sk == sq_idx(7, 2))) return false;
    if ((sc.wc & 2) && (sk == sq_idx(1, 1) || sk == sq_idx(0, 2))) return false;
    if (sc.fixp == 1) {
        if (ep->wf - 1 >= 0 && sk == sq_idx(ep->wf - 1, 6)) return false;
        if (ep->wf + 1 < 8 && sk == sq_idx(ep->wf + 1, 6)) return false;
    }

    // Exact k_fix (SPEC_R3.md Sec 4.2)
    int kfix = 0;
    if ((sc.bc & 1) && (sK == sq_idx(6, 8) || sK == sq_idx(7, 7))) ++kfix;
    if ((sc.bc & 2) && (sK == sq_idx(0, 7) || sK == sq_idx(1, 8))) ++kfix;
    if (sc.fixp == 1) {
        if (ep->bf - 1 >= 0 && sK == sq_idx(ep->bf - 1, 4)) ++kfix;
        if (ep->bf + 1 < 8 && sK == sq_idx(ep->bf + 1, 4)) ++kfix;
    }
    HARD_CHECK(kfix == 0 || kfix == 1, "k_fix must lie in {0, 1}");

    out.sk = sk;
    out.sK = sK;
    out.fixwr = sc.fixwr();
    out.fixbr = sc.fixbr();
    out.fix_wP = sc.fixp;
    out.fix_bP = sc.fixp;
    out.fixed_occ_mask = f_occ;
    out.fixed_wP_mask = f_wP;
    out.fixed_bP_mask = f_bP;
    out.no_wpawn_mask = no_wp;
    out.k_fix = kfix;
    return true;
}

static std::vector<std::pair<int, int>> canonical_1806_pairs() {
    std::vector<std::pair<int, int>> pairs;
    pairs.reserve(1806);
    for (int r = 1; r <= 8; ++r) {
        for (int f = 0; f < 4; ++f) {
            int sk = sq_idx(f, r);
            for (int sK = 0; sK < 64; ++sK) {
                if (kings_non_adjacent(sk, sK)) pairs.push_back({sk, sK});
            }
        }
    }
    HARD_CHECK(pairs.size() == 1806, "Canonical case 000 pair count must be 1806!");
    return pairs;
}

// =============================================================================
// 10. Comprehensive Built-In Self-Test Suite (--selftest)
// =============================================================================

static void run_selftest() {
    auto t0 = std::chrono::steady_clock::now();
    std::cout << "=== CLEAN-ROOM C++20 SELF-TEST SUITE ===\n";

    // Test 1: U256 / S256 arithmetic
    {
        U256 a = U256::from_dec("985277214587862047462011545154379649487140090");
        U256 b = U256::from_dec("1215562875469655780634318851823800906663725238");
        U256 diff = U256::sub(b, a);
        HARD_CHECK(U256::add(a, diff) == b, "U256 add/sub mismatch");
        S256 s = S256::sub(S256::from_u256(a), S256::from_u256(b));
        HARD_CHECK(s.neg && s.mag == diff, "S256 signed sub mismatch");
        U256 p = U256::mul_u256(U256::from_dec("100000000000000000000"),
                                U256::from_dec("100000000000000000000"));
        HARD_CHECK(p.to_dec() == "10000000000000000000000000000000000000000", "U256 mul mismatch");
        std::cout << "[PASS] Test 1: U256 / S256 exact arithmetic & decimal formatting\n";
    }

    // Test 2: Exhaustive 7^8 = 5,764,801 Mode A Unified 45-State + Per-Cap c=1..5 DFAs
    {
        int roles[8];
        u64 checked = 0;
        u64 dist[7]{0, 0, 0, 0, 0, 0, 0};
        auto dfs = [&](auto& self, int pos, int u_st, int c1, int c2, int c3, int c4, int c5) -> void {
            if (pos == 8) {
                ++checked;
                int exp = direct_mink_8(roles);
                int got = g_modea.unified.final_val[u_st];
                HARD_CHECK(got == exp, "Unified ModeA DFA mismatch!");
                HARD_CHECK(g_modea.fail_cap[1].final_val[c1] == (exp > 1 ? 1 : 0), "DFA c=1 mismatch");
                HARD_CHECK(g_modea.fail_cap[2].final_val[c2] == (exp > 2 ? 1 : 0), "DFA c=2 mismatch");
                HARD_CHECK(g_modea.fail_cap[3].final_val[c3] == (exp > 3 ? 1 : 0), "DFA c=3 mismatch");
                HARD_CHECK(g_modea.fail_cap[4].final_val[c4] == (exp > 4 ? 1 : 0), "DFA c=4 mismatch");
                HARD_CHECK(g_modea.fail_cap[5].final_val[c5] == (exp > 5 ? 1 : 0), "DFA c=5 mismatch");
                ++dist[got];
                return;
            }
            for (int r = 0; r < 7; ++r) {
                roles[pos] = r;
                self(self, pos + 1, g_modea.unified.trans[pos][u_st][r],
                     g_modea.fail_cap[1].trans[pos][c1][r],
                     g_modea.fail_cap[2].trans[pos][c2][r],
                     g_modea.fail_cap[3].trans[pos][c3][r],
                     g_modea.fail_cap[4].trans[pos][c4][r],
                     g_modea.fail_cap[5].trans[pos][c5][r]);
            }
        };
        dfs(dfs, 0, 0, 0, 0, 0, 0, 0);
        HARD_CHECK(checked == 5764801ULL, "Expected 7^8 checks");
        std::cout << "[PASS] Test 2: Exhaustive 7^8 = 5,764,801 ModeA unified (max "
                  << g_modea.unified.layer_size[7] << " states) + per-cap c=1..5 DFAs ("
                  << g_modea.fail_cap[1].layer_size[7] << ","
                  << g_modea.fail_cap[2].layer_size[7] << ","
                  << g_modea.fail_cap[3].layer_size[7] << ","
                  << g_modea.fail_cap[4].layer_size[7] << ","
                  << g_modea.fail_cap[5].layer_size[7] << ")\n";
    }

    // Test 3: 044 exact reproduction + Unified vs Per-Cap + Formulation 1 (Signed IE) vs
    //         Formulation 2 (Direct k_np=0 + k_np=1) on castling, fixed-rook, EP, and case000!
    {
        auto check_slice = [&](const std::string& label, const SubcaseDef& sc, const EPBranch* ep,
                               int sk, int sK, const std::string& exp_r0,
                               const std::string& exp_r0a, bool check_uni, bool check_f2) {
            auto ts = std::chrono::steady_clock::now();
            PairConfig cfg;
            HARD_CHECK(make_pair_config(sc, ep, sk, sK, cfg), "Invalid selftest pair");
            size_t mx0 = 0, mx1 = 0;
            auto [r0, r0a] = eval_pair_fast(cfg, false, false, &mx0);
            auto [r0b, r0ab] = eval_pair_fast(cfg, true, false, &mx1);
            if (check_uni) {
                EvalResult uni_on = run_pair_dp(cfg, true, false, 0);
                HARD_CHECK(uni_on.no_modea == r0b && uni_on.with_modea == r0ab,
                           "Unified DFA != Per-Cap subtraction!");
            }
            if (!exp_r0.empty()) HARD_CHECK(r0.to_dec() == exp_r0, "044 R0 mismatch!");
            if (!exp_r0a.empty()) HARD_CHECK(r0a.to_dec() == exp_r0a, "044 R0A mismatch!");
            if (check_f2) {
                auto [f2_b, _unused] = eval_pair_direct_k0k1_nonray(cfg);
                (void)_unused;
                HARD_CHECK(f2_b == r0b,
                           "Orthogonal Formulation 2 (Direct k0+k1) != Formulation 1 (Signed IE)!");
            }
            double dts = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
            std::cout << "[PASS] Test 3 (" << label << ", k_fix=" << cfg.k_fix
                      << ", uni=" << (check_uni ? "OK" : "skip")
                      << ", F2=" << (check_f2 ? "OK" : "skip")
                      << ", " << std::fixed << std::setprecision(2) << dts
                      << "s, max_dp=" << mx0 << "/" << mx1 << "): "
                      << "R0=" << r0.to_dec() << " R0A=" << r0a.to_dec()
                      << " R0B=" << r0b.to_dec() << " R0AB=" << r0ab.to_dec() << "\n"
                      << std::flush;
        };

        // Fast corner/edge pairs first to verify unified DFA + F2 + timings immediately!
        check_slice("case000_a1_h8", SubcaseDef{0, 0, 0, ""}, nullptr, parse_sq("a1"), parse_sq("h8"),
                    "", "", true, true);
        check_slice("case000_a1_a3", SubcaseDef{0, 0, 0, ""}, nullptr, parse_sq("a1"), parse_sq("a3"),
                    "", "", true, true);

        // Castling single-pair slices (exact 044 match!)
        check_slice("KQ_kq_noEP", SubcaseDef{3, 3, 0, ""}, nullptr, parse_sq("e8"), parse_sq("e1"),
                    "1387006328684210102126864885058332213",
                    "1164485097529899639359085925839848977", false, false);
        check_slice("K_kq_noEP", SubcaseDef{1, 3, 0, ""}, nullptr, parse_sq("e8"), parse_sq("e1"),
                    "33757641144059115666430678183233612224",
                    "27950957233968149627297097016616940760", false, false);
        check_slice("Q_kq_noEP", SubcaseDef{2, 3, 0, ""}, nullptr, parse_sq("e8"), parse_sq("e1"),
                    "33830217605658368849339562595916249008",
                    "28006051382706212472422395976690668064", false, false);

        // Fixed-rook edge cases (-, k, noEP)
        check_slice("bc_k_e8_h7", SubcaseDef{0, 1, 0, ""}, nullptr, parse_sq("e8"), parse_sq("h7"),
                    "", "", false, true);
        check_slice("bc_k_e8_g8", SubcaseDef{0, 1, 0, ""}, nullptr, parse_sq("e8"), parse_sq("g8"),
                    "", "", false, true);
        check_slice("bc_k_e8_g7", SubcaseDef{0, 1, 0, ""}, nullptr, parse_sq("e8"), parse_sq("g7"),
                    "", "", false, false);

        // Fixed-EP & Branch-R no_wpawn edge cases
        EPBranch epL{4, 3, false, 1};
        EPBranch epR{4, 5, true, 1};
        check_slice("ep_e6_L_a8_d4", SubcaseDef{0, 0, 1, ""}, &epL, parse_sq("a8"), parse_sq("d4"),
                    "", "", false, true);
        check_slice("ep_e6_R_d5_a1", SubcaseDef{0, 0, 1, ""}, &epR, parse_sq("d5"), parse_sq("a1"),
                    "", "", false, false);
    }

    // Test 4: 3-Bit Outward Ray Automaton vs Naive Explicit Ray-Tuple Enumerator + Right-Half Mirror!
    {
        SubcaseDef c000{0, 0, 0, ""};
        auto check_rays = [&](const std::string& sks, const std::string& sKs, bool check_naive) {
            auto ts = std::chrono::steady_clock::now();
            PairConfig cfg;
            HARD_CHECK(make_pair_config(c000, nullptr, parse_sq(sks), parse_sq(sKs), cfg), "bad pair");
            size_t mx_off = 0, mx_on = 0;
            auto [r1_auto, r2_auto] = eval_pair_fast(cfg, false, true, &mx_off);
            auto [r1b_auto, r3_auto] = eval_pair_fast(cfg, true, true, &mx_on);
            if (check_naive) {
                RayOrderResult naive_off = eval_pair_naive_rays(cfg, false);
                RayOrderResult naive_on = eval_pair_naive_rays(cfg, true);
                HARD_CHECK(r1_auto == naive_off.total_all && r2_auto == naive_off.total_ma,
                           "3-bit ray automaton != naive rays (B2 off)!");
                HARD_CHECK(r1b_auto == naive_on.total_all && r3_auto == naive_on.total_ma,
                           "3-bit ray automaton != naive rays (B2 on)!");
            }
            double dts = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
            std::cout << "[PASS] Test 4 Rays (" << sks << "," << sKs << ", naive="
                      << (check_naive ? "OK" : "skip") << ", " << std::fixed << std::setprecision(2)
                      << dts << "s, max_dp=" << mx_off << "/" << mx_on << "): "
                      << "R1=" << r1_auto.to_dec() << " R2=" << r2_auto.to_dec()
                      << " R1B=" << r1b_auto.to_dec() << " R3=" << r3_auto.to_dec() << "\n"
                      << std::flush;
            return std::make_tuple(r1_auto, r2_auto, r1b_auto, r3_auto);
        };
        auto t_a1a3 = check_rays("a1", "a3", true);
        auto t_h1h3 = check_rays("h1", "h3", false);
        HARD_CHECK(t_a1a3 == t_h1h3, "Direct non-mirrored (a1,a3) != (h1,h3)!");
        auto t_a1h8 = check_rays("a1", "h8", false);
        auto t_h1a8 = check_rays("h1", "a8", false);
        HARD_CHECK(t_a1h8 == t_h1a8, "Direct non-mirrored (a1,h8) != (h1,a8)!");
        std::cout << "[PASS] Test 4 Direct L-R Mirrors (a1,a3)==(h1,h3) & (a1,h8)==(h1,a8) EXACT!\n";
    }

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "=== ALL SELF-TESTS PASSED in " << std::fixed << std::setprecision(2) << dt
              << "s ===\n";
}

// =============================================================================
// 11. Standard Verification Modes (SPEC_R3.md Section 5.1 & 5.2)
// =============================================================================

static void run_slices_mode() {
    auto t0 = std::chrono::steady_clock::now();
    std::cout << "=== SPEC_R3.md SECTION 5.2 VERIFICATION SLICES ===\n";
    SubcaseDef c000{0, 0, 0, ""};

    // 1. 8 canonical pairs + 5 direct right-half mirrors (BOTH non-ray AND exact 8-ray!)
    const std::vector<std::pair<std::string, std::string>> pairs = {
        {"a1", "h8"}, {"a1", "a3"}, {"a1", "b3"}, {"d4", "d6"},
        {"d4", "e6"}, {"d4", "h8"}, {"d4", "d1"}, {"a7", "h2"},
        {"h1", "a8"}, {"h1", "h3"}, {"e4", "e6"}, {"e4", "d6"}, {"e4", "e1"},
    };
    std::map<std::string, std::array<U256, 8>> saved;
    for (const auto& [sks, sKs] : pairs) {
        auto tp = std::chrono::steady_clock::now();
        PairConfig cfg;
        HARD_CHECK(make_pair_config(c000, nullptr, parse_sq(sks), parse_sq(sKs), cfg), "bad pair");
        size_t mx0 = 0, mx1 = 0, mx2 = 0, mx3 = 0;
        auto [r0, r0a] = eval_pair_fast(cfg, false, false, &mx0);
        auto [r0b, r0ab] = eval_pair_fast(cfg, true, false, &mx1);
        auto [r1, r2] = eval_pair_fast(cfg, false, true, &mx2);
        auto [r1b, r3] = eval_pair_fast(cfg, true, true, &mx3);
        double dtp = std::chrono::duration<double>(std::chrono::steady_clock::now() - tp).count();
        std::string key = sks + "_" + sKs;
        saved[key] = {r0, r0a, r0b, r0ab, r1, r2, r1b, r3};
        std::cout << "PAIR (" << sks << "," << sKs << ") elapsed=" << std::fixed
                  << std::setprecision(2) << dtp << "s max_dp=(" << mx0 << "," << mx1 << "," << mx2
                  << "," << mx3 << ")\n"
                  << "  R0   = " << r0.to_dec() << "\n"
                  << "  R0A  = " << r0a.to_dec() << "\n"
                  << "  R0B  = " << r0b.to_dec() << "\n"
                  << "  R0AB = " << r0ab.to_dec() << "\n"
                  << "  R1   = " << r1.to_dec() << "\n"
                  << "  R2   = " << r2.to_dec() << "\n"
                  << "  R1B  = " << r1b.to_dec() << "\n"
                  << "  R3   = " << r3.to_dec() << "\n"
                  << std::flush;
    }

    // Assert all 5 direct non-mirrored right-half L-R mirrors!
    const std::vector<std::pair<std::string, std::string>> mirrors = {
        {"a1_h8", "h1_a8"}, {"a1_a3", "h1_h3"}, {"d4_d6", "e4_e6"},
        {"d4_e6", "e4_d6"}, {"d4_d1", "e4_e1"},
    };
    for (const auto& [L, R] : mirrors) {
        for (int i = 0; i < 8; ++i) {
            HARD_CHECK(saved[L][i] == saved[R][i], "Right-half mirror mismatch!");
        }
        std::cout << "[PASS] Direct Mirror " << L << " == " << R << " (all 8 exact metrics)\n";
    }

    // 2. Castling & EP Fixed-Attacker Edge Slices
    auto print_edge = [&](const std::string& label, const SubcaseDef& sc, const EPBranch* ep,
                          const std::string& sks, const std::string& sKs) {
        PairConfig cfg;
        HARD_CHECK(make_pair_config(sc, ep, parse_sq(sks), parse_sq(sKs), cfg), "bad edge");
        auto [r0, r0a] = eval_pair_fast(cfg, false, false);
        auto [r0b, r0ab] = eval_pair_fast(cfg, true, false);
        std::cout << "EDGE " << label << " (" << sks << "," << sKs << ") k_fix=" << cfg.k_fix
                  << "\n"
                  << "  R0   = " << r0.to_dec() << "\n"
                  << "  R0A  = " << r0a.to_dec() << "\n"
                  << "  R0B  = " << r0b.to_dec() << "\n"
                  << "  R0AB = " << r0ab.to_dec() << "\n"
                  << std::flush;
    };
    print_edge("KQ_kq_noEP", SubcaseDef{3, 3, 0, ""}, nullptr, "e8", "e1");
    print_edge("K_kq_noEP", SubcaseDef{1, 3, 0, ""}, nullptr, "e8", "e1");
    print_edge("Q_kq_noEP", SubcaseDef{2, 3, 0, ""}, nullptr, "e8", "e1");
    print_edge("bc_k_e8_h7", SubcaseDef{0, 1, 0, ""}, nullptr, "e8", "h7");
    print_edge("bc_k_e8_g8", SubcaseDef{0, 1, 0, ""}, nullptr, "e8", "g8");
    print_edge("bc_k_e8_g7", SubcaseDef{0, 1, 0, ""}, nullptr, "e8", "g7");
    EPBranch epL{4, 3, false, 1}, epR{4, 5, true, 1};
    print_edge("ep_e6_L_a8_d4", SubcaseDef{0, 0, 1, ""}, &epL, "a8", "d4");
    print_edge("ep_e6_L_a8_f4", SubcaseDef{0, 0, 1, ""}, &epL, "a8", "f4");
    print_edge("ep_e6_L_a8_e4", SubcaseDef{0, 0, 1, ""}, &epL, "a8", "e4");
    print_edge("ep_e6_R_d5_a1", SubcaseDef{0, 0, 1, ""}, &epR, "d5", "a1");
    print_edge("ep_e6_R_a8_d5", SubcaseDef{0, 0, 1, ""}, &epR, "a8", "d5");

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "=== SLICES COMPLETE in " << std::fixed << std::setprecision(2) << dt << "s ===\n";
}

static void run_family_mode(const std::string& sk_str, bool do_b2_off, bool do_b2_on,
                            bool do_rays) {
    auto t0 = std::chrono::steady_clock::now();
    int sk = parse_sq(sk_str);
    SubcaseDef c000{0, 0, 0, ""};
    U256 sum_r0(0), sum_r0a(0), sum_r0b(0), sum_r0ab(0);
    U256 sum_r1(0), sum_r2(0), sum_r1b(0), sum_r3(0);
    int n_pairs = 0;

    for (int sK = 0; sK < 64; ++sK) {
        if (!kings_non_adjacent(sk, sK)) continue;
        ++n_pairs;
        PairConfig cfg;
        HARD_CHECK(make_pair_config(c000, nullptr, sk, sK, cfg), "bad family pair");
        if (do_b2_off) {
            auto [a, ma] = eval_pair_fast(cfg, false, false);
            sum_r0 = U256::add(sum_r0, a);
            sum_r0a = U256::add(sum_r0a, ma);
            if (do_rays) {
                auto [r1, r2] = eval_pair_fast(cfg, false, true);
                sum_r1 = U256::add(sum_r1, r1);
                sum_r2 = U256::add(sum_r2, r2);
            }
        }
        if (do_b2_on) {
            auto [a, ma] = eval_pair_fast(cfg, true, false);
            sum_r0b = U256::add(sum_r0b, a);
            sum_r0ab = U256::add(sum_r0ab, ma);
            if (do_rays) {
                auto [r1b, r3] = eval_pair_fast(cfg, true, true);
                sum_r1b = U256::add(sum_r1b, r1b);
                sum_r3 = U256::add(sum_r3, r3);
            }
        }
    }
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "FAMILY case000 s_k=" << sk_str << " n_pairs=" << n_pairs
              << " elapsed=" << std::fixed << std::setprecision(2) << dt << "s\n";
    if (do_b2_off) {
        std::cout << "  R0   = " << sum_r0.to_dec() << "\n"
                  << "  R0A  = " << sum_r0a.to_dec() << "\n";
        if (do_rays) {
            std::cout << "  R1   = " << sum_r1.to_dec() << "\n"
                      << "  R2   = " << sum_r2.to_dec() << "\n";
        }
    }
    if (do_b2_on) {
        std::cout << "  R0B  = " << sum_r0b.to_dec() << "\n"
                  << "  R0AB = " << sum_r0ab.to_dec() << "\n";
        if (do_rays) {
            std::cout << "  R1B  = " << sum_r1b.to_dec() << "\n"
                      << "  R3   = " << sum_r3.to_dec() << "\n";
        }
    }
}

static void run_subcases_mode(bool use_b2, bool use_rays_000, bool only_other31, bool only_case000,
                              bool allow_mirror) {
    auto t0 = std::chrono::steady_clock::now();
    auto subcases = all_32_subcases();
    U256 case18_all[18], case18_ma[18];
    U256 tot_000_all(0), tot_000_ma(0);
    U256 tot_o31_all(0), tot_o31_ma(0);

    std::cout << "=== SUBCASES RUN (b2=" << (use_b2 ? "on" : "off")
              << " rays000=" << (use_rays_000 ? "on" : "off")
              << " mirror=" << (allow_mirror ? "on" : "off") << ") ===\n";

    for (const auto& sc : subcases) {
        bool is_000 = (sc.wc == 0 && sc.bc == 0 && sc.fixp == 0);
        if (only_other31 && is_000) continue;
        if (only_case000 && !is_000) continue;

        auto ts = std::chrono::steady_clock::now();
        U256 sc_all(0), sc_ma(0);
        int eval_pairs = 0;

        if (is_000) {
            if (allow_mirror) {
                auto pairs = canonical_1806_pairs();
                for (auto [sk, sK] : pairs) {
                    PairConfig cfg;
                    HARD_CHECK(make_pair_config(sc, nullptr, sk, sK, cfg), "bad 000 pair");
                    auto [a, ma] = eval_pair_fast(cfg, use_b2, use_rays_000);
                    sc_all = U256::add(sc_all, U256::mul_u64(a, 2));
                    sc_ma = U256::add(sc_ma, U256::mul_u64(ma, 2));
                    ++eval_pairs;
                }
            } else {
                for (int sk = 0; sk < 64; ++sk) {
                    for (int sK = 0; sK < 64; ++sK) {
                        PairConfig cfg;
                        if (!make_pair_config(sc, nullptr, sk, sK, cfg)) continue;
                        auto [a, ma] = eval_pair_fast(cfg, use_b2, use_rays_000);
                        sc_all = U256::add(sc_all, a);
                        sc_ma = U256::add(sc_ma, ma);
                        ++eval_pairs;
                    }
                }
            }
            tot_000_all = sc_all;
            tot_000_ma = sc_ma;
        } else if (sc.fixp == 0) {
            int sk_lo = (sc.bc != 0) ? sq_idx(4, 8) : 0;
            int sk_hi = (sc.bc != 0) ? sq_idx(4, 8) : 63;
            int sK_lo = (sc.wc != 0) ? sq_idx(4, 1) : 0;
            int sK_hi = (sc.wc != 0) ? sq_idx(4, 1) : 63;
            for (int sk = sk_lo; sk <= sk_hi; ++sk) {
                for (int sK = sK_lo; sK <= sK_hi; ++sK) {
                    PairConfig cfg;
                    if (!make_pair_config(sc, nullptr, sk, sK, cfg)) continue;
                    auto [a, ma] = eval_pair_fast(cfg, use_b2, false);
                    sc_all = U256::add(sc_all, a);
                    sc_ma = U256::add(sc_ma, ma);
                    ++eval_pairs;
                }
            }
            tot_o31_all = U256::add(tot_o31_all, sc_all);
            tot_o31_ma = U256::add(tot_o31_ma, sc_ma);
        } else {
            auto branches = ep_branches_for_subcase(sc, allow_mirror);
            int sk_lo = (sc.bc != 0) ? sq_idx(4, 8) : 0;
            int sk_hi = (sc.bc != 0) ? sq_idx(4, 8) : 63;
            int sK_lo = (sc.wc != 0) ? sq_idx(4, 1) : 0;
            int sK_hi = (sc.wc != 0) ? sq_idx(4, 1) : 63;
            for (const auto& br : branches) {
                for (int sk = sk_lo; sk <= sk_hi; ++sk) {
                    for (int sK = sK_lo; sK <= sK_hi; ++sK) {
                        PairConfig cfg;
                        if (!make_pair_config(sc, &br, sk, sK, cfg)) continue;
                        auto [a, ma] = eval_pair_fast(cfg, use_b2, false);
                        if (br.weight == 2) {
                            a = U256::mul_u64(a, 2);
                            ma = U256::mul_u64(ma, 2);
                        }
                        sc_all = U256::add(sc_all, a);
                        sc_ma = U256::add(sc_ma, ma);
                        ++eval_pairs;
                    }
                }
            }
            tot_o31_all = U256::add(tot_o31_all, sc_all);
            tot_o31_ma = U256::add(tot_o31_ma, sc_ma);
        }

        int cid = sc.case18_id();
        case18_all[cid] = U256::add(case18_all[cid], sc_all);
        case18_ma[cid] = U256::add(case18_ma[cid], sc_ma);

        double dts = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
        std::cout << "SUBCASE " << sc.label << " pairs=" << eval_pairs << " elapsed=" << std::fixed
                  << std::setprecision(2) << dts << "s ALL=" << sc_all.to_dec()
                  << " MODEA=" << sc_ma.to_dec() << "\n"
                  << std::flush;
    }

    std::cout << "--- 18 AGGREGATED CASES (WTM) ---\n";
    for (int fwr = 0; fwr <= 2; ++fwr) {
        for (int fbr = 0; fbr <= 2; ++fbr) {
            for (int fp = 0; fp <= 1; ++fp) {
                int cid = (fwr * 3 + fbr) * 2 + fp;
                std::cout << "CASE18 " << fwr << fbr << fp << " ALL=" << case18_all[cid].to_dec()
                          << " MODEA=" << case18_ma[cid].to_dec() << "\n";
            }
        }
    }

    U256 wtm_all = U256::add(tot_000_all, tot_o31_all);
    U256 wtm_ma = U256::add(tot_000_ma, tot_o31_ma);
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "--- TOTALS (elapsed=" << std::fixed << std::setprecision(2) << dt << "s) ---\n"
              << "CASE000_WTM_ALL   = " << tot_000_all.to_dec() << "\n"
              << "CASE000_WTM_MODEA = " << tot_000_ma.to_dec() << "\n"
              << "OTHER31_WTM_ALL   = " << tot_o31_all.to_dec() << "\n"
              << "OTHER31_WTM_MODEA = " << tot_o31_ma.to_dec() << "\n"
              << "TOTAL_WTM_ALL     = " << wtm_all.to_dec() << "\n"
              << "TOTAL_WTM_MODEA   = " << wtm_ma.to_dec() << "\n"
              << "GRAND_2X_ALL      = " << U256::mul_u64(wtm_all, 2).to_dec() << "\n"
              << "GRAND_2X_MODEA    = " << U256::mul_u64(wtm_ma, 2).to_dec() << "\n";
}

static void run_shard_mode(int p_start, int p_end, bool use_b2, bool use_rays) {
    auto t0 = std::chrono::steady_clock::now();
    auto pairs = canonical_1806_pairs();
    HARD_CHECK(p_start >= 0 && p_end <= 1806 && p_start <= p_end, "Invalid shard bounds");
    SubcaseDef c000{0, 0, 0, ""};
    U256 sum_all(0), sum_ma(0);

    std::cout << "=== SHARD [" << p_start << ", " << p_end << ") b2=" << (use_b2 ? "on" : "off")
              << " rays=" << (use_rays ? "on" : "off") << " ===\n";
    for (int idx = p_start; idx < p_end; ++idx) {
        auto [sk, sK] = pairs[idx];
        PairConfig cfg;
        HARD_CHECK(make_pair_config(c000, nullptr, sk, sK, cfg), "bad shard pair");
        auto [a, ma] = eval_pair_fast(cfg, use_b2, use_rays);
        sum_all = U256::add(sum_all, a);
        sum_ma = U256::add(sum_ma, ma);
        std::cout << "IDX " << idx << " (" << sq_name(sk) << "," << sq_name(sK)
                  << ") ALL=" << a.to_dec() << " MODEA=" << ma.to_dec() << "\n";
    }
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "SHARD_SUM_UNWEIGHTED_ALL   = " << sum_all.to_dec() << "\n"
              << "SHARD_SUM_UNWEIGHTED_MODEA = " << sum_ma.to_dec() << "\n"
              << "SHARD_SUM_2X_WTM_ALL       = " << U256::mul_u64(sum_all, 2).to_dec() << "\n"
              << "SHARD_SUM_2X_WTM_MODEA     = " << U256::mul_u64(sum_ma, 2).to_dec() << "\n"
              << "SHARD_ELAPSED_S            = " << std::fixed << std::setprecision(2) << dt
              << "\n";
}

int main(int argc, char** argv) {
    init_comb();
    init_modea_dfas();

    std::string mode = "selftest";
    bool use_b2 = true;
    bool use_rays = true;
    bool allow_mirror = true;
    std::string sk_arg = "a1";
    int pair_start = 0, pair_end = 1806;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--selftest") mode = "selftest";
        else if (a == "--mode" && i + 1 < argc) mode = argv[++i];
        else if (a == "--b2" && i + 1 < argc) use_b2 = (std::string(argv[++i]) == "on");
        else if (a == "--rays" && i + 1 < argc) use_rays = (std::string(argv[++i]) == "on");
        else if (a == "--no-mirror") allow_mirror = false;
        else if (a == "--sk" && i + 1 < argc) sk_arg = argv[++i];
        else if (a == "--pair-start" && i + 1 < argc) pair_start = std::stoi(argv[++i]);
        else if (a == "--pair-end" && i + 1 < argc) pair_end = std::stoi(argv[++i]);
        else {
            std::cerr << "Unknown arg: " << a << "\n";
            return 2;
        }
    }

    if (mode == "profile") {
        std::ofstream live("D:\\tools\\tmp\\045\\v_exact\\profile_live.txt");
        auto log_both = [&](const std::string& s) {
            std::cout << s << std::flush;
            live << s << std::flush;
        };
        {
            auto t0 = std::chrono::steady_clock::now();
            (void)get_wtable(0);
            auto t1 = std::chrono::steady_clock::now();
            (void)get_btable(0, 1);
            auto t2 = std::chrono::steady_clock::now();
            std::ostringstream oss;
            oss << "INIT wtable(0)="
                << std::chrono::duration<double, std::milli>(t1 - t0).count()
                << "ms btable(0,1)="
                << std::chrono::duration<double, std::milli>(t2 - t1).count() << "ms\n";
            log_both(oss.str());
        }
        auto prof = [&](const std::string& name, SubcaseDef sc, const std::string& sks,
                        const std::string& sKs, bool b2, bool rays, int dfa_m) {
            PairConfig cfg;
            HARD_CHECK(make_pair_config(sc, nullptr, parse_sq(sks), parse_sq(sKs), cfg), "bad");
            EvalResult r = run_pair_dp(cfg, b2, rays, dfa_m);
            std::ostringstream oss;
            oss << name << " (b2=" << b2 << " rays=" << rays << " dfa=" << dfa_m << "): "
                << "dp=" << std::fixed << std::setprecision(1) << r.t_dp_ms
                << "ms contract=" << r.t_contract_ms
                << "ms max_st=" << r.max_dp_states << " fin_st=" << r.final_dp_states
                << " bkts=" << r.n_buckets
                << " val=" << r.signed_no_modea.to_dec() << "\n";
            log_both(oss.str());
        };
        SubcaseDef c000{0, 0, 0, ""}, cKQ{3, 3, 0, ""};
        prof("a1_h8", c000, "a1", "h8", false, false, -1);
        prof("a1_h8", c000, "a1", "h8", true, false, -1);
        prof("a1_a3", c000, "a1", "a3", true, false, -1);
        prof("KQ_kq", cKQ, "e8", "e1", false, false, -1);
        prof("KQ_kq", cKQ, "e8", "e1", true, false, -1);
        prof("a1_h8", c000, "a1", "h8", false, true, -1);
        prof("a1_a3", c000, "a1", "a3", true, true, -1);
        prof("a1_h8", c000, "a1", "h8", true, true, -1);
    } else if (mode == "selftest") {
        run_selftest();
    } else if (mode == "slices") {
        run_slices_mode();
    } else if (mode == "family") {
        run_family_mode(sk_arg, true, true, use_rays);
    } else if (mode == "family_off") {
        run_family_mode(sk_arg, true, false, use_rays);
    } else if (mode == "family_on") {
        run_family_mode(sk_arg, false, true, use_rays);
    } else if (mode == "all32") {
        run_subcases_mode(use_b2, use_rays, false, false, allow_mirror);
    } else if (mode == "other31") {
        run_subcases_mode(use_b2, false, true, false, allow_mirror);
    } else if (mode == "case000") {
        run_subcases_mode(use_b2, use_rays, false, true, allow_mirror);
    } else if (mode == "shard") {
        run_shard_mode(pair_start, pair_end, use_b2, use_rays);
    } else {
        std::cerr << "Unknown mode: " << mode << "\n";
        return 2;
    }
    return 0;
}
