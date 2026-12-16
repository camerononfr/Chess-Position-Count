// =============================================================================
// Experiment 045 — Independent Clean-Room C++20 Two-King Exact Counter (Fast)
// Architecture: Pawn-Only 8-File Geometry DP + 3-Bit Outward Ray Automaton +
//               Rank-1/8 Horizontal-Ray Decoupling + Memoized W_loc / B_loc +
//               Exact Colour-Separated Transform (ZERO S_W/S_B in 8-File DP!)
//
// Written strictly from experiments/045-two-king/SPEC_R3.md & SOUNDNESS_PROOF.md
// (and 044/m2_exact/SPEC_R.md for R_2 context) WITHOUT reading any file in
// experiments/045-two-king/counter/ or post_run_job/.
//
// Exact U256 / S256 / checked i128 integer arithmetic ONLY (zero floats,
// non-removable HARD_CHECK overflow guards throughout).
// =============================================================================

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
#include <sstream>
#include <string>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>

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

static constexpr i128 I128_ADD_LIM = (static_cast<i128>(1) << 124);
static constexpr u128 U128_MUL_LIM = (static_cast<u128>(1) << 122);

static inline i128 i128_add_checked(i128 a, i128 b) {
    i128 res = a + b;
    HARD_CHECK(res > -I128_ADD_LIM && res < I128_ADD_LIM, "i128_add_checked overflow");
    return res;
}

static inline i128 i128_mul_checked(i128 a, i128 b) {
    if (a == 0 || b == 0) return 0;
    static constexpr u128 FAST_HALF = (static_cast<u128>(1) << 60);
    static constexpr u128 FAST_A = (static_cast<u128>(1) << 96);
    static constexpr u128 FAST_B = (static_cast<u128>(1) << 24);
    static constexpr u128 FAST_HI = (static_cast<u128>(1) << 74);
    static constexpr u128 FAST_LO = (static_cast<u128>(1) << 48);
    u128 ua = (a < 0) ? static_cast<u128>(-a) : static_cast<u128>(a);
    u128 ub = (b < 0) ? static_cast<u128>(-b) : static_cast<u128>(b);
    if (!((ua < FAST_HALF && ub < FAST_HALF) || (ua < FAST_A && ub < FAST_B) ||
          (ub < FAST_A && ua < FAST_B) || (ua < FAST_HI && ub < FAST_LO) ||
          (ub < FAST_HI && ua < FAST_LO))) {
        HARD_CHECK(ua <= U128_MUL_LIM / ub, "i128_mul_checked overflow");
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
                HARD_CHECK(k < 8, "U256::mul_u256 limb overflow");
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

    u64 div_mod_u64(u64 d) {
        u128 rem = 0;
        for (int i = 3; i >= 0; --i) {
            u128 cur = (rem << 64) | w[i];
            w[i] = static_cast<u64>(cur / d);
            rem = cur % d;
        }
        return static_cast<u64>(rem);
    }

    std::string to_dec() const {
        if (is_zero()) return "0";
        U256 tmp = *this;
        std::vector<u64> chunks;
        static constexpr u64 BASE = 1000000000000000000ULL;  // 10^18
        while (!tmp.is_zero()) chunks.push_back(tmp.div_mod_u64(BASE));
        std::ostringstream oss;
        oss << chunks.back();
        for (int i = static_cast<int>(chunks.size()) - 2; i >= 0; --i) {
            oss << std::setw(18) << std::setfill('0') << chunks[i];
        }
        return oss.str();
    }

    static U256 from_dec(const std::string& s) {
        U256 r(0);
        for (char ch : s) {
            if (ch == ',' || ch == '_') continue;
            HARD_CHECK(ch >= '0' && ch <= '9', "Invalid decimal digit");
            r = add(mul_u64(r, 10), U256(static_cast<u64>(ch - '0')));
        }
        return r;
    }
};

struct S256 {
    bool neg{false};
    U256 mag{0};

    static S256 zero() { return S256{false, U256(0)}; }
    static S256 from_u256(const U256& u) { return S256{false, u}; }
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
        } else if (a.mag < b.mag) {
            r.neg = b.neg;
            r.mag = U256::sub(b.mag, a.mag);
        } else {
            r.neg = a.neg;
            r.mag = U256::sub(a.mag, b.mag);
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
// 2. Precomputed Combinatorics & Compact Index Tables
// =============================================================================

static u64 COMB64[65][65];
static u64 FACT64[21];

// Compact triangle index for (LW, DW) with LW + DW <= 15 -> 0..135
static uint8_t TRI_IDX[16][16];
static uint8_t TRI_LW[136], TRI_DW[136];
static uint8_t V1_OF[225], V2_OF[225], V3_OF[225];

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

static inline int v_index(int v1, int v2, int v3) { return (v1 * 5 + v2) * 9 + v3; }

// =============================================================================
// 3. Coordinates, King Zones, and Truncated 8 Rays (SPEC_R3.md Sec 1, 2.2, 3.1, 4.4)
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
               "parse_sq invalid");
    return sq_idx(s[0] - 'a', s[1] - '0');
}

static inline bool kings_non_adjacent(int sk, int sK) {
    return std::max(std::abs(sq_file(sk) - sq_file(sK)), std::abs(sq_rank(sk) - sq_rank(sK))) >= 2;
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
                if (std::abs(df) + std::abs(dr) == 1) z.orth |= b;
                else z.diag |= b;
            }
        }
    }
    static constexpr int KOFF[8][2] = {{-2, -1}, {-2, 1}, {-1, -2}, {-1, 2},
                                       {1, -2},  {1, 2},  {2, -1},  {2, 1}};
    for (auto& off : KOFF) {
        int nf = fk + off[0], nr = rk + off[1];
        if (nf >= 0 && nf < 8 && nr >= 1 && nr <= 8) z.knight |= sq_bit(sq_idx(nf, nr));
    }
    int pr = is_white_king ? (rk + 1) : (rk - 1);
    if (pr >= 2 && pr <= 7) {
        if (fk - 1 >= 0) z.pawn |= sq_bit(sq_idx(fk - 1, pr));
        if (fk + 1 < 8) z.pawn |= sq_bit(sq_idx(fk + 1, pr));
    }
    return z;
}

// 8 compass rays: 0=E, 1=W, 2=N, 3=S (ortho); 4=NE, 5=SE, 6=NW, 7=SW (diag)
static constexpr int RAY_DIR[8][2] = {
    {1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1},
};

struct TruncatedRays {
    int len[8]{0, 0, 0, 0, 0, 0, 0, 0};
    int sq[8][8]{};  // sq[r][d] for d = 1..len[r]
};

static TruncatedRays compute_truncated_rays(int sk, int sK) {
    TruncatedRays tr;
    int fk = sq_file(sk), rk = sq_rank(sk);
    for (int r = 0; r < 8; ++r) {
        int df = RAY_DIR[r][0], dr = RAY_DIR[r][1];
        int d = 1;
        while (true) {
            int nf = fk + d * df, nr = rk + d * dr;
            if (nf < 0 || nf >= 8 || nr < 1 || nr > 8) break;
            int s = sq_idx(nf, nr);
            if (s == sK) break;  // Strictly truncated BEFORE s_K (SPEC_R3.md Sec 4.4)
            tr.sq[r][d] = s;
            tr.len[r] = d;
            ++d;
        }
    }
    return tr;
}

// =============================================================================
// 4. Independent 7-Role Mode A Minimized Layered DFAs (SPEC_R3.md Sec 2.3)
// =============================================================================

static constexpr int ROLE_MASK[7] = {30, 25, 10, 20, 8, 16, 0};

static inline bool pair_cost1(int rL, int rR) {
    int mL = ROLE_MASK[rL], mR = ROLE_MASK[rR];
    return (((mL & 4) && (mR & 8)) || ((mR & 4) && (mL & 8)) || ((mL & 2) && (mR & 16)) ||
            ((mR & 2) && (mL & 16)));
}

static int direct_mink_8(const int roles[8]) {
    int dp[9];
    dp[0] = 0;
    for (int i = 1; i <= 8; ++i) {
        int best = 99;
        int m = ROLE_MASK[roles[i - 1]];
        if (m & 1) best = std::min(best, dp[i - 1]);
        if (m & 6) best = std::min(best, dp[i - 1] + 1);
        if (i >= 2) {
            best = std::min(best, dp[i - 2] + (pair_cost1(roles[i - 2], roles[i - 1]) ? 1 : 2));
        }
        for (int len = 3; len <= i; ++len) {
            best = std::min(best, dp[i - len] + (len - 1));
        }
        dp[i] = best;
    }
    return dp[8];
}

struct LayeredDFA {
    int layer_size[9]{};
    std::vector<std::array<int, 7>> trans[8];
    std::vector<int> final_val;
};

struct ModeADFABundle {
    LayeredDFA unified;
    LayeredDFA fail_cap[6];
};
static ModeADFABundle g_modea;

static LayeredDFA build_minimized_dfa(int mode_cap /* -1 = unified, 1..5 = fail > cap */) {
    struct RawSt {
        int8_t d0, d1, d2, d3, prev_r;
        bool operator<(const RawSt& o) const {
            return std::tie(d0, d1, d2, d3, prev_r) < std::tie(o.d0, o.d1, o.d2, o.d3, o.prev_r);
        }
        bool operator==(const RawSt& o) const {
            return d0 == o.d0 && d1 == o.d1 && d2 == o.d2 && d3 == o.d3 && prev_r == o.prev_r;
        }
    };
    auto step_raw = [](const RawSt& s, int pos, int r) -> RawSt {
        int cur = 6;
        int m = ROLE_MASK[r];
        if (m & 1) cur = std::min<int>(cur, s.d0);
        if (m & 6) cur = std::min<int>(cur, s.d0 + 1);
        if (pos >= 1) {
            cur = std::min<int>(cur, s.d1 + (pair_cost1(s.prev_r, r) ? 1 : 2));
        }
        if (pos >= 2) cur = std::min<int>(cur, s.d2 + 2);
        if (pos >= 3) cur = std::min<int>(cur, s.d3 + 3);
        int nd3 = std::min<int>(6, std::min<int>(s.d2, s.d3 + 1));
        return RawSt{static_cast<int8_t>(cur), s.d0, s.d1, static_cast<int8_t>(nd3),
                     static_cast<int8_t>(r)};
    };

    std::vector<RawSt> layers[9];
    std::map<RawSt, int> idx_map[9];
    std::vector<std::array<int, 7>> raw_tr[8];
    RawSt s0{0, 6, 6, 6, -1};
    layers[0].push_back(s0);
    idx_map[0][s0] = 0;

    for (int f = 0; f < 8; ++f) {
        raw_tr[f].resize(layers[f].size());
        for (size_t i = 0; i < layers[f].size(); ++i) {
            for (int r = 0; r < 7; ++r) {
                RawSt ns = step_raw(layers[f][i], f, r);
                auto it = idx_map[f + 1].find(ns);
                int nid;
                if (it == idx_map[f + 1].end()) {
                    nid = static_cast<int>(layers[f + 1].size());
                    idx_map[f + 1][ns] = nid;
                    layers[f + 1].push_back(ns);
                } else {
                    nid = it->second;
                }
                raw_tr[f][i][r] = nid;
            }
        }
    }

    std::vector<int> cls[9];
    int ncls[9]{};
    {
        std::map<int, int> cmap;
        cls[8].resize(layers[8].size());
        for (size_t i = 0; i < layers[8].size(); ++i) {
            int val = (mode_cap < 0) ? static_cast<int>(layers[8][i].d0)
                                     : (layers[8][i].d0 > mode_cap ? 1 : 0);
            auto it = cmap.find(val);
            if (it == cmap.end()) {
                int id = static_cast<int>(cmap.size());
                cmap[val] = id;
                cls[8][i] = id;
            } else {
                cls[8][i] = it->second;
            }
        }
        ncls[8] = static_cast<int>(cmap.size());
    }
    for (int f = 7; f >= 0; --f) {
        std::map<std::array<int, 7>, int> smap;
        cls[f].resize(layers[f].size());
        for (size_t i = 0; i < layers[f].size(); ++i) {
            std::array<int, 7> sig;
            for (int r = 0; r < 7; ++r) sig[r] = cls[f + 1][raw_tr[f][i][r]];
            auto it = smap.find(sig);
            if (it == smap.end()) {
                int id = static_cast<int>(smap.size());
                smap[sig] = id;
                cls[f][i] = id;
            } else {
                cls[f][i] = it->second;
            }
        }
        ncls[f] = static_cast<int>(smap.size());
    }

    LayeredDFA dfa;
    for (int f = 0; f <= 8; ++f) dfa.layer_size[f] = ncls[f];
    for (int f = 0; f < 8; ++f) {
        dfa.trans[f].assign(ncls[f], std::array<int, 7>{});
        std::vector<bool> done(ncls[f], false);
        for (size_t i = 0; i < layers[f].size(); ++i) {
            int c = cls[f][i];
            if (!done[c]) {
                done[c] = true;
                for (int r = 0; r < 7; ++r) dfa.trans[f][c][r] = cls[f + 1][raw_tr[f][i][r]];
            }
        }
    }
    dfa.final_val.assign(ncls[8], 0);
    for (size_t i = 0; i < layers[8].size(); ++i) {
        int val = (mode_cap < 0) ? static_cast<int>(layers[8][i].d0)
                                 : (layers[8][i].d0 > mode_cap ? 1 : 0);
        dfa.final_val[cls[8][i]] = val;
    }
    return dfa;
}

static void init_modea_dfas() {
    g_modea.unified = build_minimized_dfa(-1);
    for (int c = 1; c <= 5; ++c) g_modea.fail_cap[c] = build_minimized_dfa(c);
}

static inline int col_role_from_bits(int len, int wmask) {
    if (len == 0) return 0;
    if (len == 1) return (wmask == 1) ? 2 : 3;
    if (len == 2) {
        if (wmask == 1) return 1;  // "WB"
        if (wmask == 3) return 4;  // "WW"
        if (wmask == 0) return 5;  // "BB"
        return 6;
    }
    if (len == 3) {
        if (wmask == 3 || wmask == 5) return 4;  // "WWB", "WBW"
        if (wmask == 1 || wmask == 2) return 5;  // "WBB", "BWB"
        return 6;
    }
    return 6;
}

// =============================================================================
// 5. Base Army Tables WTable (Unified V1=ko+v1, V2=kd+v2) & BTable +
//    Memoized Local-Zone Tables W_loc & B_loc!
// =============================================================================

struct WGroup {
    uint8_t W_prom, nW, min_LW, min_DW;
    std::vector<std::pair<uint8_t, i64>> cells;  // (tri_idx(LW, DW), signed_coeff)
};

struct WTable {
    std::array<std::vector<WGroup>, 225> groups_by_v;
    bool built{false};
};

struct BGroup {
    uint8_t B_prom, nB, max_LB, max_DB;
    std::vector<std::tuple<uint8_t, uint8_t, u64>> items;  // (LB, DB, coeff)
};

struct BTable {
    std::array<std::vector<BGroup>, 225> groups_by_u;
    bool built{false};
};

static WTable g_wbank[3];          // [fixwr]
static BTable g_bbank[3][2];       // [fixbr][same_col]
static BTable g_bbank_m1[3][2][5]; // [fixbr][same_col][tau: 0=q1,1=r1,2=q2,3=b2,4=n3]

static const WTable& get_wtable(int fixwr) {
    WTable& wt = g_wbank[fixwr];
    if (wt.built) return wt;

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
                        int uQ = wQ, uR = wR - fixwr, uB0 = wB0, uB1 = wB1, uN = wN;
                        for (int v1Q = 0; v1Q <= std::min(4, uQ); ++v1Q) {
                            for (int v1R = 0; v1R <= std::min(4 - v1Q, uR); ++v1R) {
                                int V1 = v1Q + v1R;
                                int remQ1 = uQ - v1Q, remR = uR - v1R;
                                u64 c_v1 = COMB64[V1][v1Q];
                                for (int v2Q = 0; v2Q <= std::min(4, remQ1); ++v2Q) {
                                    for (int v2B = 0; v2B <= std::min(4 - v2Q, uB0); ++v2B) {
                                        int V2 = v2Q + v2B;
                                        int remQ = remQ1 - v2Q, remB0 = uB0 - v2B, remB1 = uB1;
                                        u64 c_v12 = c_v1 * COMB64[V2][v2Q];
                                        int max_v3 = std::min(8, uN);
                                        for (int V3 = 0; V3 <= max_v3; ++V3) {
                                            int remN = uN - V3;
                                            int rem_cb = remQ + remR + remN;
                                            u64 cb_mult =
                                                FACT64[rem_cb] /
                                                (FACT64[remQ] * FACT64[remR] * FACT64[remN]);
                                            i128 term = static_cast<i128>(c_v12) * cb_mult;
                                            if ((V1 + V2 + V3) & 1) term = -term;
                                            HARD_CHECK(term >= std::numeric_limits<i64>::min() &&
                                                           term <= std::numeric_limits<i64>::max(),
                                                       "WTable term i64 overflow");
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
                       "WTable Vandermonde i64 overflow");
            uint8_t Wp = static_cast<uint8_t>((ldk >> 12) & 15U);
            uint8_t nW = static_cast<uint8_t>((ldk >> 8) & 15U);
            uint8_t LW = static_cast<uint8_t>((ldk >> 4) & 15U);
            uint8_t DW = static_cast<uint8_t>(ldk & 15U);
            if (wt.groups_by_v[vi].empty() || wt.groups_by_v[vi].back().W_prom != Wp ||
                wt.groups_by_v[vi].back().nW != nW) {
                wt.groups_by_v[vi].push_back(WGroup{Wp, nW, LW, DW, {}});
            } else {
                auto& bk = wt.groups_by_v[vi].back();
                if (LW < bk.min_LW) bk.min_LW = LW;
                if (DW < bk.min_DW) bk.min_DW = DW;
            }
            wt.groups_by_v[vi].back().cells.push_back({TRI_IDX[LW][DW], static_cast<i64>(sum)});
        }
    }
    wt.built = true;
    return wt;
}

static void build_btable_single(int fixbr, int same_col, int tau, BTable& dst) {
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
                                int remq1 = uQ - u1q, remr = uR - u1r;
                                u64 c_u1 = COMB64[u1][u1q];
                                for (int u2q = 0; u2q <= std::min(4, remq1); ++u2q) {
                                    for (int u2b = 0; u2b <= std::min(4 - u2q, uBs); ++u2b) {
                                        int u2 = u2q + u2b;
                                        int remq = remq1 - u2q, remBs = uBs - u2b;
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
                                            u64 term = c_u12 * cb_mult;
                                            HARD_CHECK(
                                                term <= static_cast<u64>(
                                                            std::numeric_limits<i64>::max()),
                                                "BTable term i64 overflow");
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
                       "BTable Vandermonde i64 overflow");
            uint8_t Bp = static_cast<uint8_t>((ldk >> 12) & 15U);
            uint8_t nB = static_cast<uint8_t>((ldk >> 8) & 15U);
            uint8_t LB = static_cast<uint8_t>((ldk >> 4) & 15U);
            uint8_t DB = static_cast<uint8_t>(ldk & 15U);
            if (dst.groups_by_u[ui].empty() || dst.groups_by_u[ui].back().B_prom != Bp ||
                dst.groups_by_u[ui].back().nB != nB) {
                dst.groups_by_u[ui].push_back(BGroup{Bp, nB, LB, DB, {}});
            } else {
                auto& bk = dst.groups_by_u[ui].back();
                if (LB > bk.max_LB) bk.max_LB = LB;
                if (DB > bk.max_DB) bk.max_DB = DB;
            }
            dst.groups_by_u[ui].back().items.push_back({LB, DB, static_cast<u64>(sum)});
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
// 5b. Memoized Zone-Folded BLocTable & Overlap-Split SplitW Cache
// =============================================================================

struct BLocGroup {
    uint8_t B_prom, nB;
    i64 max_abs_cf{0};
    std::vector<std::pair<uint8_t, uint8_t>> uniq_b0lb;  // (b0, LB), size <= 136
    struct Item {
        uint8_t loc_b0lb, b1, DB;
        i64 coeff;
    };
    std::vector<Item> items;
};

struct BLocTable {
    std::vector<BLocGroup> groups;
    std::array<std::vector<uint8_t>, 9> by_Bp;
    int min_nB{16}, max_nB{0}, min_KB{24};
};

static std::unordered_map<u64, BLocTable> g_bloc_cache;

static const BLocTable& get_bloc(int fixbr, int same_col, int w1, int w2, int w3,
                                 int rb /* -1 = b2 off, 0 or 1 = b2 on */,
                                 int tau = -1 /* -1 full, 0..4 m1 */) {
    u64 key = static_cast<u64>(fixbr) | (static_cast<u64>(same_col) << 2) |
              (static_cast<u64>(w1) << 3) | (static_cast<u64>(w2) << 6) |
              (static_cast<u64>(w3) << 9) | (static_cast<u64>(rb + 2) << 13) |
              (static_cast<u64>(tau + 2) << 16);
    auto it = g_bloc_cache.find(key);
    if (it != g_bloc_cache.end()) return it->second;

    const BTable& bt = (tau < 0) ? get_btable(fixbr, same_col) : get_btable_m1(fixbr, same_col, tau);
    BLocTable out;
    // Bucket by (B_prom in 0..8, nB in 0..15) -> 144 slots
    std::array<std::vector<std::pair<uint32_t, i128>>, 144> acc;

    int max_u1 = (rb < 0) ? 0 : std::min(4, w1);
    int max_u2 = (rb < 0) ? 0 : std::min(4, w2);
    int max_u3 = (rb < 0) ? 0 : std::min(8, w3);

    for (int u1 = 0; u1 <= max_u1; ++u1) {
        u64 m1 = (rb < 0) ? 1 : COMB64[w1][u1];
        for (int u2 = 0; u2 <= max_u2; ++u2) {
            u64 m12 = m1 * ((rb < 0) ? 1 : COMB64[w2][u2]);
            for (int u3 = 0; u3 <= max_u3; ++u3) {
                int g = (rb < 0) ? 1 : gamma_b2(rb, u1 + u2 + u3);
                if (g == 0) continue;
                i64 m123 = static_cast<i64>(m12 * ((rb < 0) ? 1 : COMB64[w3][u3])) * g;
                int b0 = same_col ? u2 : (u1 + u3);
                int b1 = same_col ? (u1 + u3) : u2;
                int ui = v_index(u1, u2, u3);
                for (const auto& bg : bt.groups_by_u[ui]) {
                    int bslot = static_cast<int>(bg.B_prom) * 16 + static_cast<int>(bg.nB);
                    auto& dst = acc[bslot];
                    for (auto [LB, DB, cf] : bg.items) {
                        uint32_t ck = (static_cast<uint32_t>(b0) << 12) |
                                      (static_cast<uint32_t>(LB) << 8) |
                                      (static_cast<uint32_t>(b1) << 4) | static_cast<uint32_t>(DB);
                        dst.push_back({ck, i128_mul_checked(static_cast<i128>(m123),
                                                            static_cast<i128>(cf))});
                    }
                }
            }
        }
    }

    for (int bslot = 0; bslot < 144; ++bslot) {
        auto& v = acc[bslot];
        if (v.empty()) continue;
        std::sort(v.begin(), v.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
        BLocGroup grp;
        grp.B_prom = static_cast<uint8_t>(bslot / 16);
        grp.nB = static_cast<uint8_t>(bslot % 16);
        uint8_t b0lb_map[256];
        std::memset(b0lb_map, 255, sizeof(b0lb_map));
        size_t i = 0;
        while (i < v.size()) {
            uint32_t ck = v[i].first;
            i128 sum = 0;
            while (i < v.size() && v[i].first == ck) {
                sum = i128_add_checked(sum, v[i].second);
                ++i;
            }
            if (sum == 0) continue;
            HARD_CHECK(sum >= std::numeric_limits<i64>::min() &&
                           sum <= std::numeric_limits<i64>::max(),
                       "BLoc coeff exceeds i64");
            uint8_t b0 = static_cast<uint8_t>((ck >> 12) & 15U);
            uint8_t LB = static_cast<uint8_t>((ck >> 8) & 15U);
            uint8_t b1 = static_cast<uint8_t>((ck >> 4) & 15U);
            uint8_t DB = static_cast<uint8_t>(ck & 15U);
            uint8_t k2 = static_cast<uint8_t>((b0 << 4) | LB);
            if (b0lb_map[k2] == 255) {
                b0lb_map[k2] = static_cast<uint8_t>(grp.uniq_b0lb.size());
                grp.uniq_b0lb.push_back({b0, LB});
            }
            i64 cf64 = static_cast<i64>(sum);
            i64 acf = (cf64 < 0) ? -cf64 : cf64;
            if (acf > grp.max_abs_cf) grp.max_abs_cf = acf;
            grp.items.push_back(BLocGroup::Item{b0lb_map[k2], b1, DB, cf64});
        }
        if (!grp.items.empty()) {
            HARD_CHECK(grp.uniq_b0lb.size() <= 136, "uniq_b0lb > 136");
            HARD_CHECK(grp.items.size() <= 16384 && grp.max_abs_cf < (1LL << 50),
                       "BLocGroup fast TB bound exceeded");
            uint8_t gi = static_cast<uint8_t>(out.groups.size());
            out.by_Bp[grp.B_prom].push_back(gi);
            if (grp.nB < out.min_nB) out.min_nB = grp.nB;
            if (grp.nB > out.max_nB) out.max_nB = grp.nB;
            int kb = static_cast<int>(grp.B_prom) + static_cast<int>(grp.nB);
            if (kb < out.min_KB) out.min_KB = kb;
            out.groups.push_back(std::move(grp));
        }
    }

    return g_bloc_cache.emplace(key, std::move(out)).first->second;
}

struct SplitW {
    uint8_t w1, w2, w3, vi, d0_w, d1_w;
    u64 mult;
};

struct SplitWKey {
    std::array<uint8_t, 16> cells;
    uint8_t ko, kd, flags;  // flags = (fixwr << 2) | (same_col << 1) | (use_b2 ? 1 : 0)
    bool operator==(const SplitWKey& o) const {
        return ko == o.ko && kd == o.kd && flags == o.flags && cells == o.cells;
    }
};

struct SplitWKeyHash {
    size_t operator()(const SplitWKey& k) const noexcept {
        u64 h = (static_cast<u64>(k.ko) << 16) | (static_cast<u64>(k.kd) << 8) | k.flags;
        for (int i = 1; i < 16; ++i) h = h * 1315423911ULL + k.cells[i] + 1;
        return static_cast<size_t>(h ^ (h >> 32));
    }
};

static std::unordered_map<SplitWKey, std::vector<SplitW>, SplitWKeyHash> g_splitw_cache;

static const std::vector<SplitW>& get_split_w(const std::array<uint8_t, 16>& c, int ko, int kd,
                                              bool use_b2, int same_col, int fixwr) {
    uint8_t flags = static_cast<uint8_t>((fixwr << 2) | (same_col << 1) | (use_b2 ? 1 : 0));
    SplitWKey sk{c, static_cast<uint8_t>(ko), static_cast<uint8_t>(kd), flags};
    auto it = g_splitw_cache.find(sk);
    if (it != g_splitw_cache.end()) return it->second;
    if (g_splitw_cache.size() >= 65536) g_splitw_cache.clear();

    const WTable& wt = get_wtable(fixwr);
    std::vector<std::pair<uint32_t, u128>> raw;
    auto push_r = [&](int w1, int w2, int w3, int a1, int a2, int a3, int tv1, int tv2, int tv3,
                      u64 mt) {
        if (ko + tv1 > 4 || kd + tv2 > 4 || tv3 > 8) return;
        int mr1 = std::min(a1, 4 - ko - tv1);
        int mr2 = std::min(a2, 4 - kd - tv2);
        int mr3 = std::min(a3, 8 - tv3);
        for (int r1 = 0; r1 <= mr1; ++r1) {
            u64 m1 = mt * COMB64[a1][r1];
            int V1 = ko + tv1 + r1;
            for (int r2 = 0; r2 <= mr2; ++r2) {
                u64 m12 = m1 * COMB64[a2][r2];
                int V2 = kd + tv2 + r2;
                int d0 = tv2 + r2;
                for (int r3 = 0; r3 <= mr3; ++r3) {
                    int V3 = tv3 + r3;
                    int vi = v_index(V1, V2, V3);
                    if (wt.groups_by_v[vi].empty()) continue;
                    int d1 = (tv1 + r1) + V3;
                    u128 m123 = static_cast<u128>(m12) * COMB64[a3][r3];
                    uint32_t pk = static_cast<uint32_t>(w1) | (static_cast<uint32_t>(w2) << 3) |
                                  (static_cast<uint32_t>(w3) << 6) |
                                  (static_cast<uint32_t>(vi) << 10) |
                                  (static_cast<uint32_t>(d0) << 18) |
                                  (static_cast<uint32_t>(d1) << 22);
                    raw.push_back({pk, m123});
                }
            }
        }
    };

    if (!use_b2) {
        int a1 = c[4] + c[5] + c[6] + c[7];
        int a2 = c[8] + c[9] + c[10] + c[11];
        int a3 = c[12] + c[13] + c[14] + c[15];
        push_r(0, 0, 0, a1, a2, a3, 0, 0, 0, 1ULL);
    } else if (same_col) {
        HARD_CHECK(c[6] == 0 && c[9] == 0 && c[11] == 0 && c[14] == 0,
                   "same_col opposite-colour overlap nonzero");
        int a2 = c[8], b2 = c[2], d22 = c[10];
        int a1 = c[4], a3 = c[12], b1 = c[1], b3 = c[3];
        int d11 = c[5], d13 = c[7], d31 = c[13], d33 = c[15];
        for (int t22 = 0; t22 <= d22; ++t22) {
            u64 c22 = COMB64[d22][t22];
            for (int t11 = 0; t11 <= d11; ++t11) {
                u64 c11 = c22 * COMB64[d11][t11];
                for (int t13 = 0; t13 <= d13; ++t13) {
                    u64 c13 = c11 * COMB64[d13][t13];
                    for (int t31 = 0; t31 <= d31; ++t31) {
                        u64 c31 = c13 * COMB64[d31][t31];
                        for (int t33 = 0; t33 <= d33; ++t33) {
                            u64 mt = c31 * COMB64[d33][t33];
                            int w1 = b1 + (d11 - t11) + (d31 - t31);
                            int w2 = b2 + (d22 - t22);
                            int w3 = b3 + (d13 - t13) + (d33 - t33);
                            push_r(w1, w2, w3, a1, a2, a3, t11 + t13, t22, t31 + t33, mt);
                        }
                    }
                }
            }
        }
    } else {
        HARD_CHECK(c[5] == 0 && c[7] == 0 && c[10] == 0 && c[13] == 0 && c[15] == 0,
                   "diff_col same-colour overlap nonzero");
        int a2 = c[8], b1 = c[1], b3 = c[3], d21 = c[9], d23 = c[11];
        int a1 = c[4], a3 = c[12], b2 = c[2], d12 = c[6], d32 = c[14];
        for (int t21 = 0; t21 <= d21; ++t21) {
            u64 c21 = COMB64[d21][t21];
            for (int t23 = 0; t23 <= d23; ++t23) {
                u64 c23 = c21 * COMB64[d23][t23];
                for (int t12 = 0; t12 <= d12; ++t12) {
                    u64 c12 = c23 * COMB64[d12][t12];
                    for (int t32 = 0; t32 <= d32; ++t32) {
                        u64 mt = c12 * COMB64[d32][t32];
                        int w1 = b1 + (d21 - t21);
                        int w2 = b2 + (d12 - t12) + (d32 - t32);
                        int w3 = b3 + (d23 - t23);
                        push_r(w1, w2, w3, a1, a2, a3, t12, t21 + t23, t32, mt);
                    }
                }
            }
        }
    }

    std::sort(raw.begin(), raw.end(),
              [](const auto& a, const auto& b) { return a.first < b.first; });
    std::vector<SplitW> out;
    out.reserve(raw.size());
    size_t i = 0;
    while (i < raw.size()) {
        uint32_t pk = raw[i].first;
        u128 sum = 0;
        while (i < raw.size() && raw[i].first == pk) {
            sum += raw[i].second;
            ++i;
        }
        if (sum == 0) continue;
        HARD_CHECK(sum <= std::numeric_limits<u64>::max(), "SplitW mult u64 overflow");
        out.push_back(SplitW{
            static_cast<uint8_t>(pk & 7U), static_cast<uint8_t>((pk >> 3) & 7U),
            static_cast<uint8_t>((pk >> 6) & 15U), static_cast<uint8_t>((pk >> 10) & 255U),
            static_cast<uint8_t>((pk >> 18) & 15U), static_cast<uint8_t>((pk >> 22) & 15U),
            static_cast<u64>(sum)});
    }
    return g_splitw_cache.emplace(sk, std::move(out)).first->second;
}

// =============================================================================
// 6. Fast L1/L2-Cache SmallDPMap & Pawn-Only Geometry DP Engine
// =============================================================================

struct PairConfig {
    int sk{0}, sK{0};
    int fixwr{0}, fixbr{0};
    int fix_wP{0}, fix_bP{0};
    u64 fixed_occ_mask{0};
    u64 fixed_wP_mask{0};
    u64 fixed_bP_mask{0};
    u64 no_wpawn_mask{0};
    int k_fix{0};
};

struct SmallDPMap {
    std::vector<uint32_t> keys;
    std::vector<i128> vals;
    std::vector<uint32_t> used_slots;
    uint32_t mask{0};
    static constexpr uint32_t EMPTY = ~0U;

    void init(size_t cap_pow2 = 64) {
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
            if (old_v[s] != 0) add(old_k[s], old_v[s]);
        }
    }

    inline void add(uint32_t key, i128 delta) {
        if (delta == 0) return;
        HARD_CHECK(key != EMPTY, "SmallDPMap reserved key");
        if (keys.empty()) init(64);
        if ((used_slots.size() + 1) * 10 >= keys.size() * 7) rehash(keys.size() * 2);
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

static inline uint32_t pack_inner_key(int wP, int bP, int O, int st, int kp, int occ0, int occ1) {
    return (static_cast<uint32_t>(wP)) | (static_cast<uint32_t>(bP) << 4) |
           (static_cast<uint32_t>(O) << 8) | (static_cast<uint32_t>(st) << 12) |
           (static_cast<uint32_t>(kp) << 18) | (static_cast<uint32_t>(occ0) << 19) |
           (static_cast<uint32_t>(occ1) << 25);
}

struct PawnFileDelta {
    uint8_t dw, db, opp, role, dkp, docc0, docc1;
    i64 ways;
};

struct PawnFileDeltaGroup {
    u64 dcell_packed;  // 4 bits per active cell (sum of 4-bit counts; safe because <= 8 per cell!)
    std::vector<PawnFileDelta> items;
};

static std::vector<PawnFileDeltaGroup> build_pawn_file_deltas(
    int f, const PairConfig& cfg, const KingZones& Z, const KingZones& W, bool sk_light, u64 M_f,
    const int8_t sq_act_pos[64], bool use_b2, bool track_role) {
    struct SqOpt {
        uint8_t kind;  // 0=empty, 1=unfixP, 2=unfixp, 5=fixedP, 6=fixedp, 7=ray
        bool col0;
        bool in_wpawn;
        int8_t act_p;  // -1 if not in active cells, else 0..10
    };
    std::vector<SqOpt> opts[8];
    for (int r = 1; r <= 8; ++r) {
        int s = sq_idx(f, r);
        u64 b = sq_bit(s);
        bool c0 = (is_light_sq(s) == sk_light);
        bool in_wp = ((W.pawn & b) != 0);
        int8_t ap = sq_act_pos[s];

        if (cfg.fixed_occ_mask & b) {
            if (cfg.fixed_wP_mask & b) opts[r - 1].push_back(SqOpt{5, c0, false, -1});
            else if (cfg.fixed_bP_mask & b) opts[r - 1].push_back(SqOpt{6, c0, false, -1});
            else opts[r - 1].push_back(SqOpt{0, c0, false, -1});
        } else if (M_f & b) {
            opts[r - 1].push_back(SqOpt{7, c0, false, ap});
        } else {
            opts[r - 1].push_back(SqOpt{0, c0, false, -1});
            if (r >= 2 && r <= 7) {
                if (!((Z.pawn | cfg.no_wpawn_mask) & b)) {
                    opts[r - 1].push_back(SqOpt{1, c0, false, ap});
                }
                if (!use_b2 || !in_wp || cfg.k_fix == 0) {
                    opts[r - 1].push_back(SqOpt{2, c0, in_wp, ap});
                }
            }
        }
    }

    // Group by (dcell_packed, inner_delta)
    struct PairKeyHash {
        size_t operator()(const std::pair<u64, uint32_t>& p) const noexcept {
            u64 h = p.first * 0x9e3779b97f4a7c15ULL ^ (static_cast<u64>(p.second) * 0xbf58476d1ce4e5b9ULL);
            return static_cast<size_t>(h ^ (h >> 30));
        }
    };
    std::unordered_map<std::pair<u64, uint32_t>, i64, PairKeyHash> grp;
    grp.reserve(256);

    auto rec = [&](auto& self, int ri, int dw, int db, int hasP, int opp, int col_len, int col_wm,
                   int dkp, int docc0, int docc1, u64 dcell) -> void {
        if (ri == 8) {
            int role = track_role ? col_role_from_bits(col_len, col_wm) : 0;
            uint32_t ik = static_cast<uint32_t>(dw) | (static_cast<uint32_t>(db) << 4) |
                          (static_cast<uint32_t>(opp) << 8) | (static_cast<uint32_t>(role) << 9) |
                          (static_cast<uint32_t>(dkp) << 12) | (static_cast<uint32_t>(docc0) << 14) |
                          (static_cast<uint32_t>(docc1) << 18);
            grp[{dcell, ik}] += 1;
            return;
        }
        for (const auto& o : opts[ri]) {
            int ndw = dw, ndb = db, nhP = hasP, nopp = opp, ncl = col_len, ncwm = col_wm;
            int ndkp = dkp, nd0 = docc0, nd1 = docc1;
            u64 ndc = dcell;
            switch (o.kind) {
                case 0:
                    break;
                case 1:  // unfixed 'P'
                    ++ndw;
                    nhP = 1;
                    if (ncl < 4) ncwm |= (1 << ncl);
                    ++ncl;
                    if (o.col0) ++nd0; else ++nd1;
                    if (o.act_p >= 0) ndc += (1ULL << (4 * o.act_p));
                    break;
                case 2:  // unfixed 'p'
                    ++ndb;
                    if (nhP) nopp = 1;
                    ++ncl;
                    if (use_b2 && o.in_wpawn) {
                        ++ndkp;
                        if (cfg.k_fix + ndkp > 1) continue;
                    }
                    if (o.col0) ++nd0; else ++nd1;
                    if (o.act_p >= 0) ndc += (1ULL << (4 * o.act_p));
                    break;
                case 5:  // fixed 'P'
                    nhP = 1;
                    if (ncl < 4) ncwm |= (1 << ncl);
                    ++ncl;
                    break;
                case 6:  // fixed 'p'
                    if (nhP) nopp = 1;
                    ++ncl;
                    break;
                case 7:  // ray square
                    if (o.col0) ++nd0; else ++nd1;
                    if (o.act_p >= 0) ndc += (1ULL << (4 * o.act_p));
                    break;
            }
            if (cfg.fix_wP + ndw > 8 || cfg.fix_bP + ndb > 8) continue;
            self(self, ri + 1, ndw, ndb, nhP, nopp, ncl, ncwm, ndkp, nd0, nd1, ndc);
        }
    };
    rec(rec, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0ULL);

    std::unordered_map<u64, size_t> dc_to_idx;
    std::vector<PawnFileDeltaGroup> out;
    for (const auto& [pk, ways] : grp) {
        u64 dc = pk.first;
        uint32_t ik = pk.second;
        auto it = dc_to_idx.find(dc);
        size_t gi;
        if (it == dc_to_idx.end()) {
            gi = out.size();
            dc_to_idx[dc] = gi;
            out.push_back(PawnFileDeltaGroup{dc, {}});
        } else {
            gi = it->second;
        }
        out[gi].items.push_back(PawnFileDelta{
            static_cast<uint8_t>(ik & 15U), static_cast<uint8_t>((ik >> 4) & 15U),
            static_cast<uint8_t>((ik >> 8) & 1U), static_cast<uint8_t>((ik >> 9) & 7U),
            static_cast<uint8_t>((ik >> 12) & 3U), static_cast<uint8_t>((ik >> 14) & 15U),
            static_cast<uint8_t>((ik >> 18) & 15U), ways});
    }
    return out;
}

// =============================================================================
// 7. Main PawnGeomEngine Driver (run_pair_dp) + Exact Hybrid Contractor
// =============================================================================

struct EvalResult {
    U256 no_modea{0};
    U256 with_modea{0};
    S256 signed_no_modea{};
    S256 signed_with_modea{};
    size_t max_dp_states{0};
    size_t final_geoms{0};
    double t_dp_ms{0.0};
    double t_contract_ms{0.0};
    double t_exp_ms{0.0};
    double t_s1_ms{0.0};
    double t_s23_ms{0.0};
    double t_s4_ms{0.0};
};

static EvalResult run_pair_dp(const PairConfig& cfg, bool use_b2, bool use_rays, int dfa_mode,
                              u64 M_explicit = 0, int exp_ko = 0, int exp_kd = 0,
                              int b_tau = -1, int req_kp_exact = -1, bool force_knp0 = false) {
    auto t_start = std::chrono::steady_clock::now();
    HARD_CHECK(!use_rays || (cfg.fixed_occ_mask == (sq_bit(cfg.sk) | sq_bit(cfg.sK))),
               "use_rays is only valid on case 000");
    KingZones Z = compute_king_zones(cfg.sk, false);
    KingZones W = compute_king_zones(cfg.sK, true);
    bool sk_light = is_light_sq(cfg.sk);
    bool sK_light = is_light_sq(cfg.sK);
    int same_col = (sk_light == sK_light) ? 1 : 0;
    int fk = sq_file(cfg.sk);
    int rk = sq_rank(cfg.sk);

    TruncatedRays tr = compute_truncated_rays(cfg.sk, cfg.sK);
    bool decouple_horiz = use_rays && (rk == 1 || rk == 8);

    // Compute in-DP ray squares mask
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

    // Assign cell index 0..15 to each square, compute base_cells & U0_base/U1_base,
    // and identify active cells that can be occupied during the 8-file DP!
    uint8_t sq_cell[64];
    int base_cells[16]{};
    int U0_base = 0, U1_base = 0;
    bool cell_can_occ[16]{};
    for (int s = 0; s < 64; ++s) {
        u64 b = sq_bit(s);
        int zz = (Z.orth & b) ? 1 : ((Z.diag & b) ? 2 : ((Z.knight & b) ? 3 : 0));
        int wz = use_b2 ? ((W.orth & b) ? 1 : ((W.diag & b) ? 2 : ((W.knight & b) ? 3 : 0))) : 0;
        int cidx = zz * 4 + wz;
        sq_cell[s] = static_cast<uint8_t>(cidx);
        if (cfg.fixed_occ_mask & b) continue;
        if (is_light_sq(s) == sk_light) ++U0_base;
        else ++U1_base;
        base_cells[cidx] += 1;
        if (cidx > 0) {
            int r = sq_rank(s);
            if ((r >= 2 && r <= 7) || (ray_in_dp_mask & b)) {
                cell_can_occ[cidx] = true;
            }
        }
    }

    int act_cells[16];
    int n_act = 0;
    int8_t cidx_to_act[16];
    std::memset(cidx_to_act, -1, sizeof(cidx_to_act));
    for (int c = 1; c < 16; ++c) {
        if (cell_can_occ[c]) {
            cidx_to_act[c] = static_cast<int8_t>(n_act);
            act_cells[n_act++] = c;
        }
    }
    HARD_CHECK(n_act <= 11, "At most 11 active (z, w) cells can exist!");

    int8_t sq_act_pos[64];
    for (int s = 0; s < 64; ++s) {
        sq_act_pos[s] = (cfg.fixed_occ_mask & sq_bit(s)) ? -1 : cidx_to_act[sq_cell[s]];
    }

    const LayeredDFA* dfa = nullptr;
    if (dfa_mode == 0) dfa = &g_modea.unified;
    else if (dfa_mode >= 1 && dfa_mode <= 5) dfa = &g_modea.fail_cap[dfa_mode];

    auto pack_outer = [](u64 cpack, int ko, int kd, int ract) -> u64 {
        return cpack | (static_cast<u64>(ko) << 44) | (static_cast<u64>(kd) << 47) |
               (static_cast<u64>(ract) << 50);
    };

    std::unordered_map<u64, SmallDPMap> cur, nxt;
    {
        i128 init_val = (!use_rays && ((exp_ko + exp_kd) & 1)) ? -1 : 1;
        u64 g0 = pack_outer(0ULL, exp_ko, exp_kd, 0);
        cur[g0].init(64);
        cur[g0].add(pack_inner_key(cfg.fix_wP, cfg.fix_bP, 0, 0, 0, 0, 0), init_val);
    }

    size_t max_states = 1;
    int min_O_req = (dfa_mode >= 1 && dfa_mode <= 5) ? std::max(0, 8 - 2 * dfa_mode) : 0;
    int max_kp = use_b2 ? ((req_kp_exact >= 0) ? std::min(req_kp_exact, 1 - cfg.k_fix)
                                               : (1 - cfg.k_fix))
                        : 0;

    std::array<std::vector<std::pair<u64, const SmallDPMap*>>, 8> by_ract;
    std::unordered_map<u64, std::vector<PawnFileDeltaGroup>> delta_cache;

    auto apply_file_step = [&](int f, int step_idx, int req_in_ract, int out_ract, u64 M_f,
                               int dko, int dkd) {
        const auto& grps_in = by_ract[req_in_ract];
        if (grps_in.empty()) return;
        auto it_d = delta_cache.find(M_f);
        if (it_d == delta_cache.end()) {
            it_d = delta_cache
                       .emplace(M_f, build_pawn_file_deltas(f, cfg, Z, W, sk_light, M_f, sq_act_pos,
                                                            use_b2, dfa != nullptr))
                       .first;
        }
        const auto& dgroups = it_d->second;
        if (dgroups.empty()) return;
        int rem_files = 7 - step_idx;

        for (const auto& [in_grp, src_mp] : grps_in) {
            u64 in_cpack = in_grp & ((1ULL << 44) - 1ULL);
            int ko = static_cast<int>((in_grp >> 44) & 7ULL);
            int kd = static_cast<int>((in_grp >> 47) & 7ULL);
            int nko = ko + dko, nkd = kd + dkd;
            if (nko > 4 || nkd > 4) continue;
            // Sound promotion bound on ray endpoints alone:
            int wpm_ray = std::max({std::max(0, nko - (3 - cfg.fixwr)), std::max(0, nkd - 2),
                                    std::max(0, nko + nkd - (4 - cfg.fixwr))});
            int max_wP = 8 - wpm_ray;
            if (max_wP < cfg.fix_wP) continue;

            for (const auto& dg : dgroups) {
                u64 out_grp = pack_outer(in_cpack + dg.dcell_packed, nko, nkd, out_ract);
                SmallDPMap& dst = nxt[out_grp];
                if (dst.keys.empty()) dst.init(16);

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
                        if (nb > 8) continue;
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

    // Optimal file order when !use_rays && dfa_mode == -1 (files with 0 active cells FIRST!)
    int file_order[8] = {0, 1, 2, 3, 4, 5, 6, 7};
    if (!use_rays && dfa_mode == -1) {
        int score[8];
        for (int f = 0; f < 8; ++f) {
            int cnt = 0;
            for (int r = 2; r <= 7; ++r) {
                if (sq_act_pos[sq_idx(f, r)] >= 0) ++cnt;
            }
            score[f] = cnt * 16 + f;
        }
        std::sort(file_order, file_order + 8, [&](int a, int b) { return score[a] < score[b]; });
    }

    for (int step = 0; step < 8; ++step) {
        int f = file_order[step];
        for (int r = 0; r < 8; ++r) by_ract[r].clear();
        for (const auto& [grp, mp] : cur) {
            if (mp.size() == 0) continue;
            int ract = static_cast<int>((grp >> 50) & 7ULL);
            by_ract[ract].push_back({grp, &mp});
        }
        delta_cache.clear();
        nxt.clear();

        if (!use_rays) {
            u64 file_mask = 0;
            for (int r = 1; r <= 8; ++r) file_mask |= sq_bit(sq_idx(f, r));
            apply_file_step(f, step, 0, 0, M_explicit & file_mask, 0, 0);
        } else if (f < fk) {
            static constexpr int L_RAY[3] = {1, 6, 7};
            int dist = fk - f;
            for (int in_act = 0; in_act < 8; ++in_act) {
                if (by_ract[in_act].empty()) continue;
                int can_start = 0;
                for (int b = 0; b < 3; ++b) {
                    if (decouple_horiz && b == 0) continue;
                    if (!(in_act & (1 << b)) && dist >= 2 && dist <= tr.len[L_RAY[b]])
                        can_start |= (1 << b);
                }
                for (int ssub = can_start;; ssub = (ssub - 1) & can_start) {
                    int act_h = in_act | ssub;
                    u64 M_f = 0;
                    int dko = 0, dkd = 0;
                    bool ok = true;
                    for (int b = 0; b < 3; ++b) {
                        if (act_h & (1 << b)) {
                            int r_idx = L_RAY[b];
                            if (dist > tr.len[r_idx]) {
                                ok = false;
                                break;
                            }
                            M_f |= sq_bit(tr.sq[r_idx][dist]);
                        }
                        if (ssub & (1 << b)) {
                            if (b == 0) ++dko;
                            else ++dkd;
                        }
                    }
                    if (ok) {
                        int out_act = (f == fk - 1) ? 0 : act_h;
                        apply_file_step(f, step, in_act, out_act, M_f, dko, dkd);
                    }
                    if (ssub == 0) break;
                }
            }
        } else if (f == fk) {
            for (int dN = 0; dN <= tr.len[2]; ++dN) {
                if (dN == 1) continue;
                u64 mN = 0;
                for (int j = 1; j <= dN; ++j) mN |= sq_bit(tr.sq[2][j]);
                for (int dS = 0; dS <= tr.len[3]; ++dS) {
                    if (dS == 1) continue;
                    u64 mS = 0;
                    for (int j = 1; j <= dS; ++j) mS |= sq_bit(tr.sq[3][j]);
                    int dko = (dN >= 2 ? 1 : 0) + (dS >= 2 ? 1 : 0);
                    apply_file_step(f, step, 0, 0, mN | mS, dko, 0);
                }
            }
        } else {
            static constexpr int R_RAY[3] = {0, 4, 5};
            int dist = f - fk;
            if (dist == 1) {
                int can_act = 0;
                for (int b = 0; b < 3; ++b) {
                    if (decouple_horiz && b == 0) continue;
                    if (tr.len[R_RAY[b]] >= 2) can_act |= (1 << b);
                }
                for (int act = can_act;; act = (act - 1) & can_act) {
                    u64 M_f = 0;
                    int dko = 0, dkd = 0;
                    for (int b = 0; b < 3; ++b) {
                        if (act & (1 << b)) {
                            M_f |= sq_bit(tr.sq[R_RAY[b]][1]);
                            if (b == 0) ++dko;
                            else ++dkd;
                        }
                    }
                    apply_file_step(f, step, 0, act, M_f, dko, dkd);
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
        size_t tot_st = 0;
        for (const auto& [g, mp] : cur) tot_st += mp.size();
        max_states = std::max(max_states, tot_st);
    }

    auto t_mid = std::chrono::steady_clock::now();

    // Build exact decoupled horizontal-ray options (if decouple_horiz)
    struct HorizOpt {
        int dko, ho0, ho1;
        uint8_t dec_cells[16];
    };
    std::vector<HorizOpt> h_opts;
    if (decouple_horiz) {
        for (int dE = 0; dE <= tr.len[0]; ++dE) {
            if (dE == 1) continue;
            u64 mE = 0;
            for (int j = 1; j <= dE; ++j) mE |= sq_bit(tr.sq[0][j]);
            for (int dW = 0; dW <= tr.len[1]; ++dW) {
                if (dW == 1) continue;
                u64 mW = 0;
                for (int j = 1; j <= dW; ++j) mW |= sq_bit(tr.sq[1][j]);
                u64 mH = mE | mW;
                HorizOpt ho{};
                ho.dko = (dE >= 2 ? 1 : 0) + (dW >= 2 ? 1 : 0);
                for (u64 tmp = mH; tmp; tmp &= tmp - 1) {
                    int s = __builtin_ctzll(tmp);
                    if (is_light_sq(s) == sk_light) ++ho.ho0;
                    else ++ho.ho1;
                    if (!(cfg.fixed_occ_mask & sq_bit(s)) && sq_cell[s] > 0) {
                        ++ho.dec_cells[sq_cell[s]];
                    }
                }
                h_opts.push_back(ho);
            }
        }
    } else {
        HorizOpt ho{};
        h_opts.push_back(ho);
    }

    // Expand cur directly via cached SplitW into decoupled (w1, w2, w3, rb, e0_w, e1_w) buckets!
    // ZERO intermediate by_geom hash table; 1 buckets[bk] lookup per ((rb, e0, e1) run, sw).
    std::unordered_map<uint32_t, SmallDPMap> buckets;
    buckets.reserve(4096);
    std::vector<std::pair<uint32_t, i128>> flat;
    flat.reserve(1024);

    for (const auto& [grp, mp] : cur) {
        if (mp.size() == 0) continue;
        int ract = static_cast<int>((grp >> 50) & 7ULL);
        HARD_CHECK(ract == 0, "Non-zero ract at file 7");
        u64 cpack = grp & ((1ULL << 44) - 1ULL);
        int base_ko = static_cast<int>((grp >> 44) & 7ULL);
        int base_kd = static_cast<int>((grp >> 47) & 7ULL);

        std::array<uint8_t, 16> c_rem{};
        for (int c = 1; c < 16; ++c) c_rem[c] = static_cast<uint8_t>(base_cells[c]);
        for (int p = 0; p < n_act; ++p) {
            int occ = static_cast<int>((cpack >> (4 * p)) & 15ULL);
            int cidx = act_cells[p];
            HARD_CHECK(occ <= c_rem[cidx], "cell_occ > base_cells");
            c_rem[cidx] = static_cast<uint8_t>(c_rem[cidx] - occ);
        }

        for (const auto& ho : h_opts) {
            int ko = base_ko + ho.dko;
            int kd = base_kd;
            if (ko > 4 || kd > 4) continue;
            std::array<uint8_t, 16> cells = c_rem;
            bool ok = true;
            for (int c = 1; c < 16; ++c) {
                if (ho.dec_cells[c] > cells[c]) {
                    ok = false;
                    break;
                }
                cells[c] = static_cast<uint8_t>(cells[c] - ho.dec_cells[c]);
            }
            if (!ok) continue;

            const auto& splits = get_split_w(cells, ko, kd, use_b2, same_col, cfg.fixwr);
            if (splits.empty()) continue;

            flat.clear();
            for (uint32_t sl : mp.used_slots) {
                i128 val = mp.vals[sl];
                if (val == 0) continue;
                uint32_t ik = mp.keys[sl];
                int kp = static_cast<int>((ik >> 18) & 1U);
                if (req_kp_exact >= 0 && kp != req_kp_exact) continue;
                int8_t rb = -1;
                if (use_b2) {
                    if (force_knp0) rb = 0;
                    else {
                        rb = static_cast<int8_t>(1 - cfg.k_fix - kp);
                        if (rb < 0) continue;
                    }
                }
                int st = static_cast<int>((ik >> 12) & 63U);
                int out_v = 0;
                if (dfa_mode == 0) out_v = dfa->final_val[st];
                else if (dfa_mode >= 1 && dfa_mode <= 5) {
                    if (dfa->final_val[st] == 0) continue;
                    out_v = dfa_mode;
                }
                int o0 = static_cast<int>((ik >> 19) & 63U) + ho.ho0;
                int o1 = static_cast<int>((ik >> 25) & 63U) + ho.ho1;
                int e0 = U0_base - o0;
                int e1 = U1_base - o1;
                HARD_CHECK(e0 >= 0 && e1 >= 0 && e0 <= 32 && e1 <= 32, "e0/e1 out of range");

                uint32_t wbo_k = (ik & 0xFFFU) | (static_cast<uint32_t>(out_v) << 12);
                uint32_t fk = (static_cast<uint32_t>(rb + 1) << 28) |
                              (static_cast<uint32_t>(e0) << 22) |
                              (static_cast<uint32_t>(e1) << 16) | wbo_k;
                flat.push_back({fk, val});
            }
            if (flat.empty()) continue;

            std::sort(flat.begin(), flat.end(),
                      [](const auto& a, const auto& b) { return a.first < b.first; });
            // In-place merge identical 30-bit keys
            size_t m = 0;
            for (size_t i = 0; i < flat.size();) {
                uint32_t k = flat[i].first;
                i128 s = flat[i].second;
                ++i;
                while (i < flat.size() && flat[i].first == k) {
                    s = i128_add_checked(s, flat[i].second);
                    ++i;
                }
                if (s != 0) flat[m++] = {k, s};
            }
            flat.resize(m);

            // Process contiguous runs sharing head = (rb+1, e0, e1)
            size_t r_lo = 0;
            while (r_lo < m) {
                uint32_t head = flat[r_lo].first >> 16;
                size_t r_hi = r_lo + 1;
                while (r_hi < m && (flat[r_hi].first >> 16) == head) ++r_hi;
                uint32_t rb_bits = ((head >> 12) & 3U) << 10;
                int e0 = static_cast<int>((head >> 6) & 63U);
                int e1 = static_cast<int>(head & 63U);

                for (const auto& sw : splits) {
                    int e0_w = e0 - static_cast<int>(sw.d0_w);
                    int e1_w = e1 - static_cast<int>(sw.d1_w);
                    if (e0_w < 0 || e1_w < 0) continue;
                    int max_wP_sw =
                        8 - w_prom_min_bound(cfg.fixwr, V1_OF[sw.vi], V2_OF[sw.vi], V3_OF[sw.vi]);
                    if (max_wP_sw < cfg.fix_wP) continue;

                    uint32_t bk = static_cast<uint32_t>(sw.w1) | (static_cast<uint32_t>(sw.w2) << 3) |
                                  (static_cast<uint32_t>(sw.w3) << 6) | rb_bits |
                                  (static_cast<uint32_t>(e0_w) << 12) |
                                  (static_cast<uint32_t>(e1_w) << 18);
                    SmallDPMap& bmp = buckets[bk];
                    if (bmp.keys.empty()) bmp.init(16);
                    uint32_t vi_bits = static_cast<uint32_t>(sw.vi) << 16;
                    i128 sm = static_cast<i128>(sw.mult);

                    for (size_t p = r_lo; p < r_hi; ++p) {
                        uint32_t wk = flat[p].first & 0xFFFFU;
                        if (static_cast<int>(wk & 15U) > max_wP_sw) continue;
                        i128 v = flat[p].second;
                        bmp.add(wk | vi_bits, (sw.mult == 1) ? v : i128_mul_checked(v, sm));
                    }
                }
                r_lo = r_hi;
            }
        }
    }
    cur.clear();
    flat.clear();
    flat.shrink_to_fit();

    auto t_after_exp = std::chrono::steady_clock::now();
    double acc_s1_ms = 0.0, acc_s23_ms = 0.0, acc_s4_ms = 0.0;

    // Contract every unique (w1, w2, w3, rb, e0_w, e1_w) bucket via:
    //   Cumulative bP (0..8) + per-(vi, wg) collapsed scatter + g00[136] + L1 2D-prefix-sum + fast TB/Bhat!
    const WTable& wt = get_wtable(cfg.fixwr);
    S256 tot_all = S256::zero();
    S256 tot_ma = S256::zero();

    static constexpr i128 I128_ACC_LIM = (static_cast<i128>(1) << 124);
    static constexpr i128 FAST_TB_LIM = (static_cast<i128>(1) << 68);
    auto add_i128_safe = [](i128& dst, i128 d) {
        i128 r = dst + d;
        HARD_CHECK(r > -I128_ACC_LIM && r < I128_ACC_LIM, "contract i128 overflow");
        dst = r;
    };

    static constexpr int NX_DIM = 20;
    static constexpr int NY_DIM = 24;
    using Grid2D = std::array<std::array<i128, NY_DIM>, NX_DIM>;
    std::vector<Grid2D> raw_all(136);
    std::vector<Grid2D> raw_ma(dfa_mode == 0 ? 136 : 0);
    i128 g00_all[136], g00_ma[136];
    uint8_t cell_active[136]{}, cell_has_hi[136]{}, cell_mx[136]{}, cell_my[136]{};
    uint8_t cell_ma_active[136]{}, cell_ma_has_hi[136]{}, cell_ma_mx[136]{}, cell_ma_my[136]{};
    uint8_t act_list[136], act_ma_list[136];
    i128 ps[NX_DIM][NY_DIM];

    // Tiny L1 scratch for collapsing (wP, O, out_v) per (vi, wg) BEFORE multiplying by wg.cells!
    i128 tmp_g[NX_DIM][NY_DIM];
    uint8_t tmp_seen[NX_DIM][NY_DIM]{};
    std::pair<uint8_t, uint8_t> tmp_nz[NX_DIM * NY_DIM];
    i128 tmp_g_ma[NX_DIM][NY_DIM];
    uint8_t tmp_seen_ma[NX_DIM][NY_DIM]{};
    std::pair<uint8_t, uint8_t> tmp_nz_ma[NX_DIM * NY_DIM];

    std::array<std::vector<uint32_t>, 225> by_vi;
    uint8_t vi_list[225];

    std::vector<std::array<i128, 136>> w_for_g_all;
    std::vector<std::array<i128, 136>> w_for_g_ma;
    std::vector<std::array<uint8_t, 136>> g_cell_seen;
    std::vector<std::vector<uint8_t>> g_nz_cells;
    i128 TB[136][16];
    u64 F0[136][16];
    uint8_t nz_bi[16][136];
    uint8_t nz_bi_cnt[16];

    const bool exact_c_mode = (dfa_mode >= 1 && dfa_mode <= 5);

    for (auto& [bk, bmp] : buckets) {
        if (bmp.size() == 0) continue;
        int w1 = static_cast<int>(bk & 7U);
        int w2 = static_cast<int>((bk >> 3) & 7U);
        int w3 = static_cast<int>((bk >> 6) & 15U);
        int rb = static_cast<int>((bk >> 10) & 3U) - 1;
        int e0_w = static_cast<int>((bk >> 12) & 63U);
        int e1_w = static_cast<int>((bk >> 18) & 63U);
        HARD_CHECK(e0_w <= 32 && e1_w <= 32, "e0_w/e1_w > 32");

        const BLocTable& bloc = get_bloc(cfg.fixbr, same_col, w1, w2, w3, rb, b_tau);
        if (bloc.groups.empty()) continue;

        int max_limY = 23 - bloc.min_KB;
        int min_limX = exact_c_mode ? std::max(0, 20 - dfa_mode - bloc.max_nB) : 0;
        int max_limX = exact_c_mode ? std::min(19, 20 - dfa_mode - bloc.min_nB)
                                    : (15 - bloc.min_nB);
        if (max_limX < min_limX || max_limY < 0) continue;

        size_t ng = bloc.groups.size();
        size_t old_sz = w_for_g_all.size();
        if (old_sz < ng) {
            w_for_g_all.resize(ng);
            if (dfa_mode == 0) w_for_g_ma.resize(ng);
            g_cell_seen.resize(ng);
            g_nz_cells.resize(ng);
            for (size_t gi = old_sz; gi < ng; ++gi) g_cell_seen[gi].fill(0);
        }
        for (size_t gi = 0; gi < ng; ++gi) {
            for (uint8_t c : g_nz_cells[gi]) g_cell_seen[gi][c] = 0;
            g_nz_cells[gi].clear();
        }

        std::array<std::vector<uint32_t>, 9> by_bP;
        for (uint32_t sl : bmp.used_slots) {
            if (bmp.vals[sl] == 0) continue;
            int bP = static_cast<int>((bmp.keys[sl] >> 4) & 15U);
            by_bP[bP].push_back(sl);
        }

        int n_act = 0, n_ma_act = 0;

        // Cumulative bP loop (0..8): each BLocGroup with B_prom = k is queried ONCE at bP = 8 - k!
        for (int bP = 0; bP <= 8; ++bP) {
            auto ts1_a = std::chrono::steady_clock::now();
            if (!by_bP[bP].empty()) {
                int n_vi = 0;
                for (uint32_t sl : by_bP[bP]) {
                    uint8_t vi = static_cast<uint8_t>((bmp.keys[sl] >> 16) & 255U);
                    if (by_vi[vi].empty()) vi_list[n_vi++] = vi;
                    by_vi[vi].push_back(sl);
                }

                for (int iv = 0; iv < n_vi; ++iv) {
                    uint8_t vi = vi_list[iv];
                    const auto& slots = by_vi[vi];
                    if (slots.size() == 1) {
                        uint32_t sl = slots[0];
                        i128 val = bmp.vals[sl];
                        uint32_t k = bmp.keys[sl];
                        int wP = static_cast<int>(k & 15U);
                        int O = static_cast<int>((k >> 8) & 15U);
                        int out_v = static_cast<int>((k >> 12) & 15U);
                        HARD_CHECK(O <= wP && O <= bP, "O > min(wP, bP) violated");
                        int max_wp_ok = 8 - wP;
                        int pb = wP + bP;
                        int base_Y = 2 * pb - O;
                        for (const auto& wg : wt.groups_by_v[vi]) {
                            if (wg.W_prom > max_wp_ok) break;
                            if (wg.min_LW > e0_w || wg.min_DW > e1_w) continue;
                            int Y = base_Y + wg.W_prom + wg.nW;
                            int yc = (Y <= 15) ? 0 : (Y - 15);
                            if (yc > max_limY) continue;
                            int X = pb + wg.nW;
                            int xc = -1;
                            if (exact_c_mode) {
                                int xt = X - 10;
                                if (xt >= min_limX && xt <= max_limX) xc = xt;
                            } else {
                                int xt = (X <= 15) ? 0 : (X - 15);
                                if (xt <= max_limX) xc = xt;
                            }
                            int xc_ma = -1;
                            if (dfa_mode == 0) {
                                int Xm = X + out_v;
                                int xtm = (Xm <= 15) ? 0 : (Xm - 15);
                                if (xtm <= max_limX) xc_ma = xtm;
                            }
                            if (xc < 0 && xc_ma < 0) continue;
                            for (auto [cell, cf] : wg.cells) {
                                if (TRI_LW[cell] > e0_w || TRI_DW[cell] > e1_w) continue;
                                i128 prod = i128_mul_checked(val, static_cast<i128>(cf));
                                if (xc >= 0) {
                                    if (!cell_active[cell]) {
                                        cell_active[cell] = 1;
                                        cell_has_hi[cell] = 0;
                                        g00_all[cell] = 0;
                                        act_list[n_act++] = cell;
                                    }
                                    if (!exact_c_mode && xc == 0 && yc == 0) {
                                        add_i128_safe(g00_all[cell], prod);
                                    } else {
                                        if (!cell_has_hi[cell]) {
                                            cell_has_hi[cell] = 1;
                                            cell_mx[cell] = static_cast<uint8_t>(xc);
                                            cell_my[cell] = static_cast<uint8_t>(yc);
                                            std::memset(raw_all[cell].data(), 0,
                                                        sizeof(raw_all[cell][0]) * (max_limX + 1));
                                        } else {
                                            if (xc > cell_mx[cell])
                                                cell_mx[cell] = static_cast<uint8_t>(xc);
                                            if (yc > cell_my[cell])
                                                cell_my[cell] = static_cast<uint8_t>(yc);
                                        }
                                        add_i128_safe(raw_all[cell][xc][yc], prod);
                                    }
                                }
                                if (xc_ma >= 0) {
                                    if (!cell_ma_active[cell]) {
                                        cell_ma_active[cell] = 1;
                                        cell_ma_has_hi[cell] = 0;
                                        g00_ma[cell] = 0;
                                        act_ma_list[n_ma_act++] = cell;
                                    }
                                    if (xc_ma == 0 && yc == 0) {
                                        add_i128_safe(g00_ma[cell], prod);
                                    } else {
                                        if (!cell_ma_has_hi[cell]) {
                                            cell_ma_has_hi[cell] = 1;
                                            cell_ma_mx[cell] = static_cast<uint8_t>(xc_ma);
                                            cell_ma_my[cell] = static_cast<uint8_t>(yc);
                                            std::memset(raw_ma[cell].data(), 0,
                                                        sizeof(raw_ma[cell][0]) * (max_limX + 1));
                                        } else {
                                            if (xc_ma > cell_ma_mx[cell])
                                                cell_ma_mx[cell] = static_cast<uint8_t>(xc_ma);
                                            if (yc > cell_ma_my[cell])
                                                cell_ma_my[cell] = static_cast<uint8_t>(yc);
                                        }
                                        add_i128_safe(raw_ma[cell][xc_ma][yc], prod);
                                    }
                                }
                            }
                        }
                        by_vi[vi].clear();
                        continue;
                    }

                    int min_wP = 8;
                    for (uint32_t sl : slots) {
                        int wp = static_cast<int>(bmp.keys[sl] & 15U);
                        if (wp < min_wP) min_wP = wp;
                    }
                    int max_Wp_vi = 8 - min_wP;
                    for (const auto& wg : wt.groups_by_v[vi]) {
                        if (wg.W_prom > max_Wp_vi) break;
                        if (wg.min_LW > e0_w || wg.min_DW > e1_w) continue;
                        int max_wP_wg = 8 - static_cast<int>(wg.W_prom);
                        int wg_wn = static_cast<int>(wg.W_prom) + static_cast<int>(wg.nW);
                        int wg_nW = static_cast<int>(wg.nW);

                        i128 s00 = 0, s00_ma = 0;
                        int n_tnz = 0, n_tnz_ma = 0;

                        for (uint32_t sl : slots) {
                            uint32_t k = bmp.keys[sl];
                            int wP = static_cast<int>(k & 15U);
                            if (wP > max_wP_wg) continue;
                            int O = static_cast<int>((k >> 8) & 15U);
                            HARD_CHECK(O <= wP && O <= bP, "O > min(wP, bP) violated");
                            int pb = wP + bP;
                            int Y = 2 * pb - O + wg_wn;
                            int yc = (Y <= 15) ? 0 : (Y - 15);
                            if (yc > max_limY) continue;

                            i128 val = bmp.vals[sl];
                            int X = pb + wg_nW;
                            if (exact_c_mode) {
                                int xt = X - 10;
                                if (xt >= min_limX && xt <= max_limX) {
                                    if (!tmp_seen[xt][yc]) {
                                        tmp_seen[xt][yc] = 1;
                                        tmp_g[xt][yc] = val;
                                        tmp_nz[n_tnz++] = {static_cast<uint8_t>(xt),
                                                           static_cast<uint8_t>(yc)};
                                    } else {
                                        add_i128_safe(tmp_g[xt][yc], val);
                                    }
                                }
                            } else {
                                int xt = (X <= 15) ? 0 : (X - 15);
                                if (xt <= max_limX) {
                                    if (xt == 0 && yc == 0) {
                                        add_i128_safe(s00, val);
                                    } else {
                                        if (!tmp_seen[xt][yc]) {
                                            tmp_seen[xt][yc] = 1;
                                            tmp_g[xt][yc] = val;
                                            tmp_nz[n_tnz++] = {static_cast<uint8_t>(xt),
                                                               static_cast<uint8_t>(yc)};
                                        } else {
                                            add_i128_safe(tmp_g[xt][yc], val);
                                        }
                                    }
                                }
                                if (dfa_mode == 0) {
                                    int out_v = static_cast<int>((k >> 12) & 15U);
                                    int Xm = X + out_v;
                                    int xtm = (Xm <= 15) ? 0 : (Xm - 15);
                                    if (xtm <= max_limX) {
                                        if (xtm == 0 && yc == 0) {
                                            add_i128_safe(s00_ma, val);
                                        } else {
                                            if (!tmp_seen_ma[xtm][yc]) {
                                                tmp_seen_ma[xtm][yc] = 1;
                                                tmp_g_ma[xtm][yc] = val;
                                                tmp_nz_ma[n_tnz_ma++] = {static_cast<uint8_t>(xtm),
                                                                         static_cast<uint8_t>(yc)};
                                            } else {
                                                add_i128_safe(tmp_g_ma[xtm][yc], val);
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        if (s00 != 0 || n_tnz > 0) {
                            for (auto [cell, cf] : wg.cells) {
                                if (TRI_LW[cell] > e0_w || TRI_DW[cell] > e1_w) continue;
                                i128 cf128 = static_cast<i128>(cf);
                                if (!cell_active[cell]) {
                                    cell_active[cell] = 1;
                                    cell_has_hi[cell] = 0;
                                    g00_all[cell] = 0;
                                    act_list[n_act++] = cell;
                                }
                                if (s00 != 0) {
                                    add_i128_safe(g00_all[cell], i128_mul_checked(s00, cf128));
                                }
                                if (n_tnz > 0) {
                                    if (!cell_has_hi[cell]) {
                                        cell_has_hi[cell] = 1;
                                        cell_mx[cell] = 0;
                                        cell_my[cell] = 0;
                                        std::memset(raw_all[cell].data(), 0,
                                                    sizeof(raw_all[cell][0]) * (max_limX + 1));
                                    }
                                    auto& dst = raw_all[cell];
                                    uint8_t cmx = cell_mx[cell], cmy = cell_my[cell];
                                    for (int j = 0; j < n_tnz; ++j) {
                                        uint8_t xc = tmp_nz[j].first, yc = tmp_nz[j].second;
                                        i128 sv = tmp_g[xc][yc];
                                        if (sv == 0) continue;
                                        if (xc > cmx) cmx = xc;
                                        if (yc > cmy) cmy = yc;
                                        add_i128_safe(dst[xc][yc], i128_mul_checked(sv, cf128));
                                    }
                                    cell_mx[cell] = cmx;
                                    cell_my[cell] = cmy;
                                }
                            }
                            for (int j = 0; j < n_tnz; ++j) {
                                tmp_seen[tmp_nz[j].first][tmp_nz[j].second] = 0;
                            }
                        }

                        if (dfa_mode == 0 && (s00_ma != 0 || n_tnz_ma > 0)) {
                            for (auto [cell, cf] : wg.cells) {
                                if (TRI_LW[cell] > e0_w || TRI_DW[cell] > e1_w) continue;
                                i128 cf128 = static_cast<i128>(cf);
                                if (!cell_ma_active[cell]) {
                                    cell_ma_active[cell] = 1;
                                    cell_ma_has_hi[cell] = 0;
                                    g00_ma[cell] = 0;
                                    act_ma_list[n_ma_act++] = cell;
                                }
                                if (s00_ma != 0) {
                                    add_i128_safe(g00_ma[cell], i128_mul_checked(s00_ma, cf128));
                                }
                                if (n_tnz_ma > 0) {
                                    if (!cell_ma_has_hi[cell]) {
                                        cell_ma_has_hi[cell] = 1;
                                        cell_ma_mx[cell] = 0;
                                        cell_ma_my[cell] = 0;
                                        std::memset(raw_ma[cell].data(), 0,
                                                    sizeof(raw_ma[cell][0]) * (max_limX + 1));
                                    }
                                    auto& dst = raw_ma[cell];
                                    uint8_t cmx = cell_ma_mx[cell], cmy = cell_ma_my[cell];
                                    for (int j = 0; j < n_tnz_ma; ++j) {
                                        uint8_t xc = tmp_nz_ma[j].first, yc = tmp_nz_ma[j].second;
                                        i128 sv = tmp_g_ma[xc][yc];
                                        if (sv == 0) continue;
                                        if (xc > cmx) cmx = xc;
                                        if (yc > cmy) cmy = yc;
                                        add_i128_safe(dst[xc][yc], i128_mul_checked(sv, cf128));
                                    }
                                    cell_ma_mx[cell] = cmx;
                                    cell_ma_my[cell] = cmy;
                                }
                            }
                            for (int j = 0; j < n_tnz_ma; ++j) {
                                tmp_seen_ma[tmp_nz_ma[j].first][tmp_nz_ma[j].second] = 0;
                            }
                        }
                    }
                    by_vi[vi].clear();
                }
            }

            auto ts1_b = std::chrono::steady_clock::now();
            acc_s1_ms += std::chrono::duration<double, std::milli>(ts1_b - ts1_a).count();

            int target_Bp = 8 - bP;
            const auto& tg = bloc.by_Bp[target_Bp];
            if (tg.empty()) continue;

            // Query all BLocGroups with B_prom == target_Bp (each group queried AT MOST ONCE!)
            for (int t = 0; t < n_act; ++t) {
                uint8_t cell = act_list[t];
                if (!cell_has_hi[cell]) {
                    i128 vv = g00_all[cell];
                    if (vv == 0) continue;
                    for (uint8_t gi : tg) {
                        const auto& gr = bloc.groups[gi];
                        int limY = 23 - (static_cast<int>(gr.B_prom) + static_cast<int>(gr.nB));
                        int limX = 15 - static_cast<int>(gr.nB);
                        if (limX < 0 || limY < 0) continue;
                        if (!g_cell_seen[gi][cell]) {
                            g_cell_seen[gi][cell] = 1;
                            g_nz_cells[gi].push_back(cell);
                            w_for_g_all[gi][cell] = 0;
                            if (dfa_mode == 0) w_for_g_ma[gi][cell] = 0;
                        }
                        add_i128_safe(w_for_g_all[gi][cell], vv);
                    }
                } else if (!exact_c_mode) {
                    int mx = cell_mx[cell], my = cell_my[cell];
                    const auto& src = raw_all[cell];
                    for (int x = 0; x <= mx; ++x) {
                        for (int y = 0; y <= my; ++y) ps[x][y] = src[x][y];
                    }
                    add_i128_safe(ps[0][0], g00_all[cell]);
                    for (int x = 0; x <= mx; ++x) {
                        for (int y = 1; y <= my; ++y) add_i128_safe(ps[x][y], ps[x][y - 1]);
                    }
                    for (int x = 1; x <= mx; ++x) {
                        for (int y = 0; y <= my; ++y) add_i128_safe(ps[x][y], ps[x - 1][y]);
                    }
                    for (uint8_t gi : tg) {
                        const auto& gr = bloc.groups[gi];
                        int limY = 23 - (static_cast<int>(gr.B_prom) + static_cast<int>(gr.nB));
                        int limX = 15 - static_cast<int>(gr.nB);
                        if (limX < 0 || limY < 0) continue;
                        i128 vv = ps[std::min(limX, mx)][std::min(limY, my)];
                        if (vv == 0) continue;
                        if (!g_cell_seen[gi][cell]) {
                            g_cell_seen[gi][cell] = 1;
                            g_nz_cells[gi].push_back(cell);
                            w_for_g_all[gi][cell] = 0;
                            if (dfa_mode == 0) w_for_g_ma[gi][cell] = 0;
                        }
                        add_i128_safe(w_for_g_all[gi][cell], vv);
                    }
                } else {
                    int mx = cell_mx[cell], my = cell_my[cell];
                    const auto& src = raw_all[cell];
                    for (uint8_t gi : tg) {
                        const auto& gr = bloc.groups[gi];
                        int limY = 23 - (static_cast<int>(gr.B_prom) + static_cast<int>(gr.nB));
                        int limX = 20 - dfa_mode - static_cast<int>(gr.nB);
                        if (limX < min_limX || limX > mx || limY < 0) continue;
                        int qy = std::min(limY, my);
                        i128 vv = 0;
                        for (int y = 0; y <= qy; ++y) add_i128_safe(vv, src[limX][y]);
                        if (vv == 0) continue;
                        if (!g_cell_seen[gi][cell]) {
                            g_cell_seen[gi][cell] = 1;
                            g_nz_cells[gi].push_back(cell);
                            w_for_g_all[gi][cell] = 0;
                        }
                        add_i128_safe(w_for_g_all[gi][cell], vv);
                    }
                }
            }

            if (dfa_mode == 0) {
                for (int t = 0; t < n_ma_act; ++t) {
                    uint8_t cell = act_ma_list[t];
                    if (!cell_ma_has_hi[cell]) {
                        i128 vv = g00_ma[cell];
                        if (vv == 0) continue;
                        for (uint8_t gi : tg) {
                            const auto& gr = bloc.groups[gi];
                            int limY = 23 - (static_cast<int>(gr.B_prom) + static_cast<int>(gr.nB));
                            int limX = 15 - static_cast<int>(gr.nB);
                            if (limX < 0 || limY < 0) continue;
                            if (!g_cell_seen[gi][cell]) {
                                g_cell_seen[gi][cell] = 1;
                                g_nz_cells[gi].push_back(cell);
                                w_for_g_all[gi][cell] = 0;
                                w_for_g_ma[gi][cell] = 0;
                            }
                            add_i128_safe(w_for_g_ma[gi][cell], vv);
                        }
                    } else {
                        int mx = cell_ma_mx[cell], my = cell_ma_my[cell];
                        const auto& src = raw_ma[cell];
                        for (int x = 0; x <= mx; ++x) {
                            for (int y = 0; y <= my; ++y) ps[x][y] = src[x][y];
                        }
                        add_i128_safe(ps[0][0], g00_ma[cell]);
                        for (int x = 0; x <= mx; ++x) {
                            for (int y = 1; y <= my; ++y) add_i128_safe(ps[x][y], ps[x][y - 1]);
                        }
                        for (int x = 1; x <= mx; ++x) {
                            for (int y = 0; y <= my; ++y) add_i128_safe(ps[x][y], ps[x - 1][y]);
                        }
                        for (uint8_t gi : tg) {
                            const auto& gr = bloc.groups[gi];
                            int limY = 23 - (static_cast<int>(gr.B_prom) + static_cast<int>(gr.nB));
                            int limX = 15 - static_cast<int>(gr.nB);
                            if (limX < 0 || limY < 0) continue;
                            i128 vv = ps[std::min(limX, mx)][std::min(limY, my)];
                            if (vv == 0) continue;
                            if (!g_cell_seen[gi][cell]) {
                                g_cell_seen[gi][cell] = 1;
                                g_nz_cells[gi].push_back(cell);
                                w_for_g_all[gi][cell] = 0;
                                w_for_g_ma[gi][cell] = 0;
                            }
                            add_i128_safe(w_for_g_ma[gi][cell], vv);
                        }
                    }
                }
            }
            auto ts23_b = std::chrono::steady_clock::now();
            acc_s23_ms += std::chrono::duration<double, std::milli>(ts23_b - ts1_b).count();
        }

        for (int t = 0; t < n_act; ++t) {
            uint8_t c = act_list[t];
            cell_active[c] = 0;
            cell_has_hi[c] = 0;
        }
        for (int t = 0; t < n_ma_act; ++t) {
            uint8_t c = act_ma_list[t];
            cell_ma_active[c] = 0;
            cell_ma_has_hi[c] = 0;
        }

        auto ts4_a = std::chrono::steady_clock::now();
        // Step 4: Fast BLoc TB[bi][DW] + precomputed F0[bi][LW] + nz_bi sparse dot + exact S256!
        for (size_t gi = 0; gi < ng; ++gi) {
            const auto& nz_g = g_nz_cells[gi];
            if (nz_g.empty()) continue;
            const auto& gr = bloc.groups[gi];
            int nb0 = static_cast<int>(gr.uniq_b0lb.size());
            int max_LW = -1, max_DW = -1;
            for (uint8_t cell : nz_g) {
                int lw = TRI_LW[cell], dw = TRI_DW[cell];
                if (lw > max_LW) max_LW = lw;
                if (dw > max_DW) max_DW = dw;
            }
            for (int bi = 0; bi < nb0; ++bi) {
                for (int dw = 0; dw <= max_DW; ++dw) TB[bi][dw] = 0;
            }
            // Soundness: BLocGroup verified max_abs_cf < 2^50 and items <= 16384; f1 < 2^46 => |TB| < 2^110 << 2^124
            for (const auto& it : gr.items) {
                int rem1 = e1_w - static_cast<int>(it.b1);
                if (rem1 < static_cast<int>(it.DB)) continue;
                int lim_DW = std::min(max_DW, rem1 - static_cast<int>(it.DB));
                i128 bcf = static_cast<i128>(it.coeff);
                i128* row = TB[it.loc_b0lb];
                const u64* c_rem1 = COMB64[rem1];
                int db = static_cast<int>(it.DB);
                for (int dw = 0; dw <= lim_DW; ++dw) {
                    u64 f1 = c_rem1[dw] * COMB64[rem1 - dw][db];
                    row[dw] += bcf * static_cast<i128>(f1);
                }
            }
            i128 max_abs_tb = 0;
            for (int dw = 0; dw <= max_DW; ++dw) nz_bi_cnt[dw] = 0;
            for (int bi = 0; bi < nb0; ++bi) {
                for (int dw = 0; dw <= max_DW; ++dw) {
                    i128 v = TB[bi][dw];
                    if (v == 0) continue;
                    nz_bi[dw][nz_bi_cnt[dw]++] = static_cast<uint8_t>(bi);
                    i128 av = (v < 0) ? -v : v;
                    if (av > max_abs_tb) max_abs_tb = av;
                }
            }
            HARD_CHECK(max_abs_tb < I128_ACC_LIM, "TB i128 overflow");
            if (max_abs_tb == 0) continue;
            bool fast_i128 = (max_abs_tb < FAST_TB_LIM);

            // Precompute F0[bi][lw] ONCE per gi instead of inside nz_g!
            for (int bi = 0; bi < nb0; ++bi) {
                int b0 = gr.uniq_b0lb[bi].first;
                int LB = gr.uniq_b0lb[bi].second;
                int rem0 = e0_w - b0;
                u64* frow = F0[bi];
                if (rem0 < LB) {
                    for (int lw = 0; lw <= max_LW; ++lw) frow[lw] = 0;
                } else {
                    int lim_lw = std::min(max_LW, rem0 - LB);
                    const u64* c_rem0 = COMB64[rem0];
                    for (int lw = 0; lw <= lim_lw; ++lw) {
                        frow[lw] = c_rem0[lw] * COMB64[rem0 - lw][LB];
                    }
                    for (int lw = lim_lw + 1; lw <= max_LW; ++lw) frow[lw] = 0;
                }
            }

            const auto& dst_all = w_for_g_all[gi];
            for (uint8_t cell : nz_g) {
                i128 va = dst_all[cell];
                i128 vm = (dfa_mode == 0) ? w_for_g_ma[gi][cell] : 0;
                if (va == 0 && vm == 0) continue;
                int LW = TRI_LW[cell], DW = TRI_DW[cell];
                int nzb = nz_bi_cnt[DW];
                if (nzb == 0) continue;
                const uint8_t* blist = nz_bi[DW];
                S256 acc_b = S256::zero();
                if (fast_i128) {
                    // Soundness: nzb <= 136, |TB| < 2^68, F0 < 2^46 => |acc_f| < 2^122 < 2^124
                    i128 acc_f = 0;
                    for (int k = 0; k < nzb; ++k) {
                        int bi = blist[k];
                        u64 f0 = F0[bi][LW];
                        if (f0) acc_f += TB[bi][DW] * static_cast<i128>(f0);
                    }
                    HARD_CHECK(acc_f > -I128_ACC_LIM && acc_f < I128_ACC_LIM,
                               "acc_f fast_i128 overflow");
                    if (acc_f == 0) continue;
                    acc_b = S256::from_i128(acc_f);
                } else {
                    for (int k = 0; k < nzb; ++k) {
                        int bi = blist[k];
                        u64 f0 = F0[bi][LW];
                        if (f0) acc_b = S256::add(acc_b, S256::mul_u64(S256::from_i128(TB[bi][DW]), f0));
                    }
                    if (acc_b.is_zero()) continue;
                }
                if (va != 0) {
                    tot_all = S256::add(tot_all, S256::mul_s256(S256::from_i128(va), acc_b));
                }
                if (vm != 0) {
                    tot_ma = S256::add(tot_ma, S256::mul_s256(S256::from_i128(vm), acc_b));
                }
            }
        }
        auto ts4_b = std::chrono::steady_clock::now();
        acc_s4_ms += std::chrono::duration<double, std::milli>(ts4_b - ts4_a).count();
        bmp = SmallDPMap();
    }

    auto t_end = std::chrono::steady_clock::now();
    EvalResult res;
    res.signed_no_modea = tot_all;
    res.signed_with_modea = tot_ma;
    if (!tot_all.neg) res.no_modea = tot_all.mag;
    if (dfa_mode == 0 && !tot_ma.neg) res.with_modea = tot_ma.mag;
    res.max_dp_states = max_states;
    res.final_geoms = buckets.size();
    res.t_dp_ms = std::chrono::duration<double, std::milli>(t_mid - t_start).count();
    res.t_contract_ms = std::chrono::duration<double, std::milli>(t_end - t_mid).count();
    res.t_exp_ms = std::chrono::duration<double, std::milli>(t_after_exp - t_mid).count();
    res.t_s1_ms = acc_s1_ms;
    res.t_s23_ms = acc_s23_ms;
    res.t_s4_ms = acc_s4_ms;
    return res;
}

static std::pair<U256, U256> eval_pair_fast(const PairConfig& cfg, bool use_b2, bool use_rays,
                                            size_t* out_max_geoms = nullptr) {
    EvalResult base = run_pair_dp(cfg, use_b2, use_rays, -1);
    HARD_CHECK(!base.signed_no_modea.neg, "Negative base count in eval_pair_fast");
    U256 val_all = base.signed_no_modea.to_u256();
    size_t mx = base.final_geoms;

    U256 tot_fail(0);
    for (int c = 1; c <= 5; ++c) {
        EvalResult fc = run_pair_dp(cfg, use_b2, use_rays, c);
        HARD_CHECK(!fc.signed_no_modea.neg, "Negative Mode A fail count");
        tot_fail = U256::add(tot_fail, fc.signed_no_modea.to_u256());
        mx = std::max(mx, fc.final_geoms);
    }
    U256 val_ma = U256::sub(val_all, tot_fail);
    if (out_max_geoms) *out_max_geoms = mx;
    return {val_all, val_ma};
}

// =============================================================================
// 9. Orthogonal Engines for --selftest:
//    (A) Direct k_np = 0 + k_np = 1 (NEVER using gamma_1(u)!)
//    (B) Naive Explicit All-8-Ray Tuple Enumerator (NEVER using 3-bit automaton!)
// =============================================================================

static U256 eval_pair_direct_k0k1_nonray(const PairConfig& cfg) {
    KingZones W = compute_king_zones(cfg.sK, true);
    // Part A: strictly k_np == 0 (for all kp <= 1 - k_fix)
    EvalResult r0 = run_pair_dp(cfg, true, false, -1, 0ULL, 0, 0, -1, -1, true);
    U256 ans = r0.signed_no_modea.to_u256();

    // Part B: k_np == 1 (only when k_fix == 0 and kp == 0!)
    if (cfg.k_fix == 0) {
        auto add_zone = [&](u64 zmask, std::initializer_list<int> taus) {
            for (int s = 0; s < 64; ++s) {
                u64 b = sq_bit(s);
                if (!(zmask & b) || (cfg.fixed_occ_mask & b)) continue;
                PairConfig c2 = cfg;
                c2.fixed_occ_mask |= b;
                for (int tau : taus) {
                    EvalResult rt = run_pair_dp(c2, true, false, -1, 0ULL, 0, 0, tau, 0, true);
                    ans = U256::add(ans, rt.signed_no_modea.to_u256());
                }
            }
        };
        add_zone(W.orth, {0, 1});
        add_zone(W.diag, {2, 3});
        add_zone(W.knight, {4});
    }
    return ans;
}

struct RayOrderResult {
    U256 total_all, total_ma;
    U256 S_all[9], S_ma[9];
};

static RayOrderResult eval_pair_naive_rays(const PairConfig& cfg, bool use_b2,
                                           bool include_modea = true) {
    TruncatedRays tr = compute_truncated_rays(cfg.sk, cfg.sK);
    RayOrderResult out;
    auto dfs = [&](auto& self, int r_idx, u64 M, int ko, int kd) -> void {
        if (r_idx == 8) {
            EvalResult base = run_pair_dp(cfg, use_b2, false, -1, M, ko, kd);
            U256 a = base.signed_no_modea.to_u256();
            U256 ma(0);
            if (include_modea) {
                U256 tf(0);
                for (int c = 1; c <= 5; ++c) {
                    EvalResult fc = run_pair_dp(cfg, use_b2, false, c, M, ko, kd);
                    tf = U256::add(tf, fc.signed_no_modea.to_u256());
                }
                ma = U256::sub(a, tf);
            }
            int ord = ko + kd;
            out.S_all[ord] = U256::add(out.S_all[ord], a);
            if (include_modea) out.S_ma[ord] = U256::add(out.S_ma[ord], ma);
            return;
        }
        self(self, r_idx + 1, M, ko, kd);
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
        if (k & 1) sa = S256::sub(sa, ta);
        else sa = S256::add(sa, ta);
        if (include_modea) {
            S256 tma = S256::from_u256(out.S_ma[k]);
            if (k & 1) sma = S256::sub(sma, tma);
            else sma = S256::add(sma, tma);
        }
    }
    out.total_all = sa.to_u256();
    if (include_modea) out.total_ma = sma.to_u256();
    return out;
}

// =============================================================================
// 10. Exact 32-Subcase & 1,806-Pair Generator (SPEC_R3.md Sec 4)
// =============================================================================

struct SubcaseDef {
    int wc, bc, fixp;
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
    bool is_branch_r;
    int weight;
};

static std::vector<EPBranch> ep_branches_for_subcase(const SubcaseDef& sc, bool allow_mirror) {
    std::vector<EPBranch> out;
    if (sc.fixp == 0) return out;
    bool sym = allow_mirror && (sc.wc == 0 && sc.bc == 0);
    int max_bf = sym ? 3 : 7;
    int w = sym ? 2 : 1;
    for (int bf = 0; bf <= max_bf; ++bf) {
        if (bf == 0) out.push_back(EPBranch{0, 1, false, w});
        else if (bf == 7) out.push_back(EPBranch{7, 6, false, w});
        else {
            out.push_back(EPBranch{bf, bf - 1, false, w});
            out.push_back(EPBranch{bf, bf + 1, true, w});
        }
    }
    return out;
}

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
        HARD_CHECK(ep != nullptr, "Missing EPBranch");
        int bp_sq = sq_idx(ep->bf, 5), wp_sq = sq_idx(ep->wf, 5);
        int ep6 = sq_idx(ep->bf, 6), ep7 = sq_idx(ep->bf, 7);
        f_occ |= sq_bit(bp_sq) | sq_bit(wp_sq) | sq_bit(ep6) | sq_bit(ep7);
        f_bP |= sq_bit(bp_sq);
        f_wP |= sq_bit(wp_sq);
        if (ep->is_branch_r) no_wp |= sq_bit(sq_idx(ep->bf - 1, 5));
    }
    if (sc.bc == 0 && (f_occ & sq_bit(sk))) return false;
    if (sc.wc == 0 && (f_occ & sq_bit(sK))) return false;
    f_occ |= sq_bit(sk) | sq_bit(sK);

    // Condition 4 (SPEC_R3.md Sec 4.1)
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
    HARD_CHECK(kfix == 0 || kfix == 1, "k_fix must be 0 or 1");

    out = PairConfig{sk, sK, sc.fixwr(), sc.fixbr(), sc.fixp, sc.fixp,
                     f_occ, f_wP, f_bP, no_wp, kfix};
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
    HARD_CHECK(pairs.size() == 1806, "Canonical pair count must be 1806");
    return pairs;
}

// =============================================================================
// 11. CLI Modes: profile, selftest, slices, family, all32, other31, case000, shard
// =============================================================================

static void run_selftest() {
    auto t0 = std::chrono::steady_clock::now();
    std::cout << "=== CLEAN-ROOM FAST C++20 (PawnGeomEngine) SELF-TEST SUITE ===\n";

    // Test 1: U256 / S256
    {
        U256 a = U256::from_dec("985277214587862047462011545154379649487140090");
        U256 b = U256::from_dec("1215562875469655780634318851823800906663725238");
        U256 diff = U256::sub(b, a);
        HARD_CHECK(U256::add(a, diff) == b, "U256 add/sub");
        S256 s = S256::sub(S256::from_u256(a), S256::from_u256(b));
        HARD_CHECK(s.neg && s.mag == diff, "S256 sub");
        std::cout << "[PASS] Test 1: U256 / S256 arithmetic\n" << std::flush;
    }

    // Test 2: Exhaustive 7^8 = 5,764,801 Mode A DFAs
    {
        int roles[8];
        u64 checked = 0;
        auto dfs = [&](auto& self, int pos, int u_st, int c1, int c2, int c3, int c4, int c5) -> void {
            if (pos == 8) {
                ++checked;
                int exp = direct_mink_8(roles);
                HARD_CHECK(g_modea.unified.final_val[u_st] == exp, "Unified DFA");
                HARD_CHECK(g_modea.fail_cap[1].final_val[c1] == (exp > 1 ? 1 : 0), "DFA c1");
                HARD_CHECK(g_modea.fail_cap[2].final_val[c2] == (exp > 2 ? 1 : 0), "DFA c2");
                HARD_CHECK(g_modea.fail_cap[3].final_val[c3] == (exp > 3 ? 1 : 0), "DFA c3");
                HARD_CHECK(g_modea.fail_cap[4].final_val[c4] == (exp > 4 ? 1 : 0), "DFA c4");
                HARD_CHECK(g_modea.fail_cap[5].final_val[c5] == (exp > 5 ? 1 : 0), "DFA c5");
                return;
            }
            for (int r = 0; r < 7; ++r) {
                roles[pos] = r;
                self(self, pos + 1, g_modea.unified.trans[pos][u_st][r],
                     g_modea.fail_cap[1].trans[pos][c1][r], g_modea.fail_cap[2].trans[pos][c2][r],
                     g_modea.fail_cap[3].trans[pos][c3][r], g_modea.fail_cap[4].trans[pos][c4][r],
                     g_modea.fail_cap[5].trans[pos][c5][r]);
            }
        };
        dfs(dfs, 0, 0, 0, 0, 0, 0, 0);
        HARD_CHECK(checked == 5764801ULL, "7^8");
        std::cout << "[PASS] Test 2: Exhaustive 7^8 = 5,764,801 Mode A unified ("
                  << g_modea.unified.layer_size[7] << ") + per-cap c=1..5 DFAs\n"
                  << std::flush;
    }

    // Test 3: 044 exact castling reproduction + cross-check vs v12 + Unified DFA + Direct k0+k1 F2!
    {
        auto check_slice = [&](const std::string& label, const SubcaseDef& sc, const EPBranch* ep,
                               int sk, int sK, const std::string& exp_r0, const std::string& exp_r0a,
                               const std::string& exp_r0b, bool check_uni, bool check_f2) {
            auto ts = std::chrono::steady_clock::now();
            PairConfig cfg;
            HARD_CHECK(make_pair_config(sc, ep, sk, sK, cfg), "bad pair");
            size_t g0 = 0, g1 = 0;
            auto [r0, r0a] = eval_pair_fast(cfg, false, false, &g0);
            auto [r0b, r0ab] = eval_pair_fast(cfg, true, false, &g1);
            if (!exp_r0.empty()) HARD_CHECK(r0.to_dec() == exp_r0, "R0 mismatch!");
            if (!exp_r0a.empty()) HARD_CHECK(r0a.to_dec() == exp_r0a, "R0A mismatch!");
            if (!exp_r0b.empty()) HARD_CHECK(r0b.to_dec() == exp_r0b, "R0B mismatch vs v12!");
            if (check_uni) {
                EvalResult uni = run_pair_dp(cfg, true, false, 0);
                HARD_CHECK(uni.no_modea == r0b && uni.with_modea == r0ab, "Unified != Per-Cap!");
            }
            if (check_f2) {
                U256 f2 = eval_pair_direct_k0k1_nonray(cfg);
                HARD_CHECK(f2 == r0b, "Direct F2 (k0+k1) != Signed IE (gamma_b2)!");
            }
            double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
            std::cout << "[PASS] Test 3 (" << label << ", k_fix=" << cfg.k_fix
                      << ", uni=" << (check_uni ? "OK" : "skip")
                      << ", F2=" << (check_f2 ? "OK" : "skip") << ", " << std::fixed
                      << std::setprecision(2) << dt << "s, geoms=" << g0 << "/" << g1
                      << "): R0=" << r0.to_dec() << " R0A=" << r0a.to_dec()
                      << " R0B=" << r0b.to_dec() << " R0AB=" << r0ab.to_dec() << "\n"
                      << std::flush;
        };

        check_slice("case000_a1_h8", SubcaseDef{0, 0, 0, ""}, nullptr, parse_sq("a1"), parse_sq("h8"),
                    "504741812546390988927735782191451148320040", "",
                    "485113225696852714205205303777922836623686", true, true);
        check_slice("case000_a1_a3", SubcaseDef{0, 0, 0, ""}, nullptr, parse_sq("a1"), parse_sq("a3"),
                    "", "", "401287599613738741639827069938951052028292", false, true);
        check_slice("KQ_kq_noEP", SubcaseDef{3, 3, 0, ""}, nullptr, parse_sq("e8"), parse_sq("e1"),
                    "1387006328684210102126864885058332213",
                    "1164485097529899639359085925839848977",
                    "1229895247128215426712696501907284805", false, false);
        check_slice("K_kq_noEP", SubcaseDef{1, 3, 0, ""}, nullptr, parse_sq("e8"), parse_sq("e1"),
                    "33757641144059115666430678183233612224",
                    "27950957233968149627297097016616940760", "", false, false);
        check_slice("Q_kq_noEP", SubcaseDef{2, 3, 0, ""}, nullptr, parse_sq("e8"), parse_sq("e1"),
                    "33830217605658368849339562595916249008",
                    "28006051382706212472422395976690668064", "", false, false);

        // Fixed-rook & EP edge cases (direct F2 k0+k1 verified across k_fix=1, k_fix=0, Branch-L/R!)
        check_slice("bc_k_e8_h7", SubcaseDef{0, 1, 0, ""}, nullptr, parse_sq("e8"), parse_sq("h7"),
                    "", "", "", true, true);
        check_slice("bc_k_e8_g8", SubcaseDef{0, 1, 0, ""}, nullptr, parse_sq("e8"), parse_sq("g8"),
                    "", "", "", false, true);
        check_slice("bc_k_e8_g7", SubcaseDef{0, 1, 0, ""}, nullptr, parse_sq("e8"), parse_sq("g7"),
                    "", "", "", false, false);
        EPBranch epL{4, 3, false, 1}, epR{4, 5, true, 1};
        check_slice("ep_e6_L_a8_d4", SubcaseDef{0, 0, 1, ""}, &epL, parse_sq("a8"), parse_sq("d4"),
                    "", "", "", false, true);
        check_slice("ep_e6_R_d5_a1", SubcaseDef{0, 0, 1, ""}, &epR, parse_sq("d5"), parse_sq("a1"),
                    "", "", "", false, true);
    }

    // Test 4: 3-Bit Outward Ray Automaton + Horiz-Ray Decoupling vs Naive Explicit Ray Enumerator
    //         + Cross-check v12 R1(a1,h8) + Direct Right-Half L-R Mirrors!
    {
        SubcaseDef c000{0, 0, 0, ""};
        auto check_rays = [&](const std::string& sks, const std::string& sKs,
                              const std::string& exp_r1, int naive_mode /*0=no,1=b2off,2=both_nomodea*/) {
            auto ts = std::chrono::steady_clock::now();
            PairConfig cfg;
            HARD_CHECK(make_pair_config(c000, nullptr, parse_sq(sks), parse_sq(sKs), cfg), "bad");
            auto [r1, r2] = eval_pair_fast(cfg, false, true);
            auto [r1b, r3] = eval_pair_fast(cfg, true, true);
            if (!exp_r1.empty()) HARD_CHECK(r1.to_dec() == exp_r1, "R1 mismatch vs v12!");
            if (naive_mode >= 1) {
                RayOrderResult n_off = eval_pair_naive_rays(cfg, false, true);
                HARD_CHECK(r1 == n_off.total_all && r2 == n_off.total_ma, "Rays off != naive!");
            }
            if (naive_mode >= 2) {
                RayOrderResult n_on = eval_pair_naive_rays(cfg, true, false);
                HARD_CHECK(r1b == n_on.total_all, "Rays on R1B != naive!");
            }
            double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
            std::cout << "[PASS] Test 4 Rays (" << sks << "," << sKs << ", naive="
                      << (naive_mode == 2 ? "BOTH_OK" : (naive_mode == 1 ? "OFF_OK" : "skip"))
                      << ", " << std::fixed << std::setprecision(2)
                      << dt << "s): R1=" << r1.to_dec() << " R2=" << r2.to_dec()
                      << " R1B=" << r1b.to_dec() << " R3=" << r3.to_dec() << "\n"
                      << std::flush;
            return std::make_tuple(r1, r2, r1b, r3);
        };
        auto t_a1a3 = check_rays("a1", "a3", "", 2);
        auto t_h1h3 = check_rays("h1", "h3", "", 0);
        HARD_CHECK(t_a1a3 == t_h1h3, "(a1,a3) != (h1,h3)!");
        auto t_a1h8 = check_rays("a1", "h8", "330140849987692029906017620066025169630062", 0);
        auto t_h1a8 = check_rays("h1", "a8", "330140849987692029906017620066025169630062", 0);
        HARD_CHECK(t_a1h8 == t_h1a8, "(a1,h8) != (h1,a8)!");
        std::cout << "[PASS] Test 4 Direct L-R Mirrors + Naive Ray Enumerator EXACT!\n" << std::flush;
    }

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "=== ALL SELF-TESTS PASSED in " << std::fixed << std::setprecision(2) << dt
              << "s ===\n";
}

static void run_edges_and_castling9_mode() {
    auto t0 = std::chrono::steady_clock::now();
    std::cout << "=== CLEAN-ROOM SPEC_R3.md SEC 5.2(5) CASTLING & EP EDGES + ALL 9 FIXED-KING CASTLING SUBCASES ===\n"
              << std::flush;
    auto run_edge = [&](const std::string& label, const SubcaseDef& sc, const EPBranch* ep,
                        const std::string& sks, const std::string& sKs) {
        auto ts = std::chrono::steady_clock::now();
        PairConfig cfg;
        HARD_CHECK(make_pair_config(sc, ep, parse_sq(sks), parse_sq(sKs), cfg), "bad edge");
        auto [r0, r0a] = eval_pair_fast(cfg, false, false);
        auto [r0b, r0ab] = eval_pair_fast(cfg, true, false);
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
        std::cout << "EDGE " << label << " (" << sks << "," << sKs << ", k_fix=" << cfg.k_fix
                  << ") elapsed=" << std::fixed << std::setprecision(2) << dt << "s\n"
                  << "  R0   = " << r0.to_dec() << "\n"
                  << "  R0A  = " << r0a.to_dec() << "\n"
                  << "  R0B  = " << r0b.to_dec() << "\n"
                  << "  R0AB = " << r0ab.to_dec() << "\n"
                  << std::flush;
    };

    // All 9 fixed-king noEP castling subcases (each 1 pair (e8, e1))!
    for (int wc = 1; wc <= 3; ++wc) {
        for (int bc = 1; bc <= 3; ++bc) {
            SubcaseDef sc{wc, bc, 0, ""};
            run_edge(wc_str(wc) + "_" + bc_str(bc) + "_noEP", sc, nullptr, "e8", "e1");
        }
    }
    // Fixed-rook close-range attacker pairs inside (-, k, noEP)
    run_edge("bc_k_noEP_e8_h7", SubcaseDef{0, 1, 0, ""}, nullptr, "e8", "h7");
    run_edge("bc_k_noEP_e8_g8", SubcaseDef{0, 1, 0, ""}, nullptr, "e8", "g8");
    run_edge("bc_k_noEP_e8_g7", SubcaseDef{0, 1, 0, ""}, nullptr, "e8", "g7");
    // Fixed-EP-pawn & Branch-R no_wpawn pairs inside (-, -, EP) at bf=4 (ep=e6)
    EPBranch epL{4, 3, false, 1}, epR{4, 5, true, 1};
    run_edge("ep_e6_L_a8_d4", SubcaseDef{0, 0, 1, ""}, &epL, "a8", "d4");
    run_edge("ep_e6_L_a8_f4", SubcaseDef{0, 0, 1, ""}, &epL, "a8", "f4");
    run_edge("ep_e6_L_a8_e4", SubcaseDef{0, 0, 1, ""}, &epL, "a8", "e4");
    run_edge("ep_e6_R_d5_a1", SubcaseDef{0, 0, 1, ""}, &epR, "d5", "a1");
    run_edge("ep_e6_R_a8_d5", SubcaseDef{0, 0, 1, ""}, &epR, "a8", "d5");

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "=== EDGES + CASTLING9 COMPLETED in " << std::fixed << std::setprecision(2) << dt
              << "s ===\n";
}

static void run_slices_mode(bool do_rays, bool include_central_central = true) {
    auto t0 = std::chrono::steady_clock::now();
    std::cout << "=== CLEAN-ROOM SPEC_R3.md SEC 5.2 CANONICAL SLICES (EXACT, rays="
              << (do_rays ? "on" : "off") << ", cc=" << (include_central_central ? "on" : "off")
              << ") ===\n";
    SubcaseDef c000{0, 0, 0, ""};

    struct PairSpec {
        const char* sk;
        const char* sK;
        const char* tag;
    };
    std::vector<PairSpec> c000_pairs = {
        {"a1", "h8", "canon1_disjoint_corner"},
        {"h1", "a8", "mirror_of_a1_h8"},
        {"a1", "a3", "canon2_blocked_N_overlap"},
        {"h1", "h3", "mirror_of_a1_a3"},
        {"a1", "b3", "canon3_knight_jump"},
        {"a7", "h2", "canon8_disjoint_edges"},
        {"d4", "h8", "canon6_disjoint_center_corner"},
        {"d4", "d1", "canon7_Z3_Wpawn_overlap"},
        {"e4", "e1", "mirror_of_d4_d1"},
    };
    if (include_central_central) {
        c000_pairs.push_back({"d4", "d6", "canon4_max_overlap_center"});
        c000_pairs.push_back({"e4", "e6", "mirror_of_d4_d6"});
        c000_pairs.push_back({"d4", "e6", "canon5_knight_jump_center"});
        c000_pairs.push_back({"e4", "d6", "mirror_of_d4_e6"});
    }

    std::map<std::string, std::array<U256, 8>> saved;
    for (const auto& ps : c000_pairs) {
        auto ts = std::chrono::steady_clock::now();
        PairConfig cfg;
        HARD_CHECK(make_pair_config(c000, nullptr, parse_sq(ps.sk), parse_sq(ps.sK), cfg), "bad");
        auto [r0, r0a] = eval_pair_fast(cfg, false, false);
        auto [r0b, r0ab] = eval_pair_fast(cfg, true, false);
        U256 r1(0), r2(0), r1b(0), r3(0);
        if (do_rays) {
            std::tie(r1, r2) = eval_pair_fast(cfg, false, true);
            std::tie(r1b, r3) = eval_pair_fast(cfg, true, true);
        }
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
        std::string key = std::string(ps.sk) + "_" + ps.sK;
        saved[key] = {r0, r0a, r0b, r0ab, r1, r2, r1b, r3};
        std::cout << "PAIR " << ps.sk << "," << ps.sK << " [" << ps.tag << "] elapsed="
                  << std::fixed << std::setprecision(2) << dt << "s\n"
                  << "  R0   = " << r0.to_dec() << "\n"
                  << "  R0A  = " << r0a.to_dec() << "\n"
                  << "  R0B  = " << r0b.to_dec() << "\n"
                  << "  R0AB = " << r0ab.to_dec() << "\n";
        if (do_rays) {
            std::cout << "  R1   = " << r1.to_dec() << "\n"
                      << "  R2   = " << r2.to_dec() << "\n"
                      << "  R1B  = " << r1b.to_dec() << "\n"
                      << "  R3   = " << r3.to_dec() << "\n";
        }
        std::cout << std::flush;
    }

    auto verify_mirror = [&](const std::string& a, const std::string& b) {
        if (!saved.count(a) || !saved.count(b)) return;
        HARD_CHECK(saved[a] == saved[b], ("Mirror mismatch: " + a + " vs " + b).c_str());
        std::cout << "[PASS] Direct non-mirrored L-R symmetry: " << a << " == " << b
                  << " (exact!)\n"
                  << std::flush;
    };
    verify_mirror("a1_h8", "h1_a8");
    verify_mirror("a1_a3", "h1_h3");
    verify_mirror("d4_d1", "e4_e1");
    verify_mirror("d4_d6", "e4_e6");
    verify_mirror("d4_e6", "e4_d6");

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "=== CANONICAL SLICES COMPLETED in " << std::fixed << std::setprecision(2)
              << dt << "s ===\n";
}

static void run_family_mode(const std::string& sk_str, bool do_off, bool do_on, bool use_rays) {
    auto t0 = std::chrono::steady_clock::now();
    int sk = parse_sq(sk_str);
    SubcaseDef c000{0, 0, 0, ""};
    U256 s_r0(0), s_r0a(0), s_r0b(0), s_r0ab(0), s_r1(0), s_r2(0), s_r1b(0), s_r3(0);
    int npairs = 0;

    std::cout << "=== FAMILY case000 s_k=" << sk_str << " (rays=" << (use_rays ? "on" : "off")
              << ") ===\n"
              << std::flush;
    for (int sK = 0; sK < 64; ++sK) {
        if (!kings_non_adjacent(sk, sK)) continue;
        ++npairs;
        PairConfig cfg;
        HARD_CHECK(make_pair_config(c000, nullptr, sk, sK, cfg), "bad family pair");
        auto ts = std::chrono::steady_clock::now();
        std::cout << "  (" << sk_str << "," << sq_name(sK) << ")";
        if (do_off) {
            auto [a, ma] = eval_pair_fast(cfg, false, false);
            s_r0 = U256::add(s_r0, a);
            s_r0a = U256::add(s_r0a, ma);
            std::cout << " R0=" << a.to_dec() << " R0A=" << ma.to_dec();
            if (use_rays) {
                auto [r1, r2] = eval_pair_fast(cfg, false, true);
                s_r1 = U256::add(s_r1, r1);
                s_r2 = U256::add(s_r2, r2);
                std::cout << " R1=" << r1.to_dec() << " R2=" << r2.to_dec();
            }
        }
        if (do_on) {
            auto [ab, mab] = eval_pair_fast(cfg, true, false);
            s_r0b = U256::add(s_r0b, ab);
            s_r0ab = U256::add(s_r0ab, mab);
            std::cout << " R0B=" << ab.to_dec() << " R0AB=" << mab.to_dec();
            if (use_rays) {
                auto [r1b, r3] = eval_pair_fast(cfg, true, true);
                s_r1b = U256::add(s_r1b, r1b);
                s_r3 = U256::add(s_r3, r3);
                std::cout << " R1B=" << r1b.to_dec() << " R3=" << r3.to_dec();
            }
        }
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
        std::cout << " [" << std::fixed << std::setprecision(2) << dt << "s]\n" << std::flush;
    }

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "FAMILY_SUMMARY s_k=" << sk_str << " pairs=" << npairs << " elapsed="
              << std::fixed << std::setprecision(2) << dt << "s\n";
    if (do_off) {
        std::cout << "  WTM_R0   = " << s_r0.to_dec() << "\n"
                  << "  WTM_R0A  = " << s_r0a.to_dec() << "\n";
        if (use_rays) {
            std::cout << "  WTM_R1   = " << s_r1.to_dec() << "\n"
                      << "  WTM_R2   = " << s_r2.to_dec() << "\n";
        }
    }
    if (do_on) {
        std::cout << "  WTM_R0B  = " << s_r0b.to_dec() << "\n"
                  << "  WTM_R0AB = " << s_r0ab.to_dec() << "\n";
        if (use_rays) {
            std::cout << "  WTM_R1B  = " << s_r1b.to_dec() << "\n"
                      << "  WTM_R3   = " << s_r3.to_dec() << "\n";
        }
    }
}

static void run_subcases_mode(bool use_b2, bool use_rays_case000, bool only_other31,
                              bool only_case000, bool allow_mirror) {
    auto t0 = std::chrono::steady_clock::now();
    auto subcases = all_32_subcases();
    U256 tot_000_all(0), tot_000_ma(0), tot_o31_all(0), tot_o31_ma(0);
    std::array<U256, 18> case18_all{}, case18_ma{};

    std::cout << "=== CLEAN-ROOM FAST SUBCASE RUN b2=" << (use_b2 ? "on" : "off")
              << " rays_case000=" << (use_rays_case000 ? "on" : "off")
              << " mirror=" << (allow_mirror ? "on" : "off") << " ===\n"
              << std::flush;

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
                for (size_t idx = 0; idx < pairs.size(); ++idx) {
                    auto [sk, sK] = pairs[idx];
                    PairConfig cfg;
                    HARD_CHECK(make_pair_config(sc, nullptr, sk, sK, cfg), "bad 000");
                    auto [a, ma] = eval_pair_fast(cfg, use_b2, use_rays_case000);
                    sc_all = U256::add(sc_all, U256::mul_u64(a, 2));
                    sc_ma = U256::add(sc_ma, U256::mul_u64(ma, 2));
                    ++eval_pairs;
                    if ((idx + 1) % 100 == 0 || idx + 1 == pairs.size()) {
                        double dtc = std::chrono::duration<double>(
                                         std::chrono::steady_clock::now() - ts)
                                         .count();
                        std::cout << "  [case000 progress " << (idx + 1) << "/1806 elapsed="
                                  << std::fixed << std::setprecision(1) << dtc << "s]\n"
                                  << std::flush;
                    }
                }
            } else {
                for (int sk = 0; sk < 64; ++sk) {
                    for (int sK = 0; sK < 64; ++sK) {
                        PairConfig cfg;
                        if (!make_pair_config(sc, nullptr, sk, sK, cfg)) continue;
                        auto [a, ma] = eval_pair_fast(cfg, use_b2, use_rays_case000);
                        sc_all = U256::add(sc_all, a);
                        sc_ma = U256::add(sc_ma, ma);
                        ++eval_pairs;
                    }
                }
            }
            tot_000_all = U256::add(tot_000_all, sc_all);
            tot_000_ma = U256::add(tot_000_ma, sc_ma);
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
              << " rays=" << (use_rays ? "on" : "off") << " ===\n"
              << std::flush;
    for (int idx = p_start; idx < p_end; ++idx) {
        auto [sk, sK] = pairs[idx];
        PairConfig cfg;
        HARD_CHECK(make_pair_config(c000, nullptr, sk, sK, cfg), "bad shard pair");
        auto ts = std::chrono::steady_clock::now();
        auto [a, ma] = eval_pair_fast(cfg, use_b2, use_rays);
        double dtp = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
        sum_all = U256::add(sum_all, a);
        sum_ma = U256::add(sum_ma, ma);
        std::cout << "IDX " << idx << " (" << sq_name(sk) << "," << sq_name(sK)
                  << ") ALL=" << a.to_dec() << " MODEA=" << ma.to_dec() << " [" << std::fixed
                  << std::setprecision(2) << dtp << "s]\n"
                  << std::flush;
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
    std::string sK_arg = "h8";
    int pair_start = 0, pair_end = 1806;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--selftest") mode = "selftest";
        else if (a == "--mode" && i + 1 < argc) mode = argv[++i];
        else if (a == "--b2" && i + 1 < argc) use_b2 = (std::string(argv[++i]) == "on");
        else if (a == "--rays" && i + 1 < argc) use_rays = (std::string(argv[++i]) == "on");
        else if (a == "--no-mirror") allow_mirror = false;
        else if (a == "--sk" && i + 1 < argc) sk_arg = argv[++i];
        else if (a == "--sK" && i + 1 < argc) sK_arg = argv[++i];
        else if (a == "--pair-start" && i + 1 < argc) pair_start = std::stoi(argv[++i]);
        else if (a == "--pair-end" && i + 1 < argc) pair_end = std::stoi(argv[++i]);
        else {
            std::cerr << "Unknown arg: " << a << "\n";
            return 2;
        }
    }

    if (mode == "profile") {
        std::ofstream live("D:\\tools\\tmp\\045\\v_exact\\profile_fast_live.txt");
        auto log_both = [&](const std::string& s) {
            std::cout << s << std::flush;
            live << s << std::flush;
        };
        auto prof = [&](const std::string& name, SubcaseDef sc, const std::string& sks,
                        const std::string& sKs, bool b2, bool rays, int dfa_m) {
            PairConfig cfg;
            HARD_CHECK(make_pair_config(sc, nullptr, parse_sq(sks), parse_sq(sKs), cfg), "bad");
            EvalResult r = run_pair_dp(cfg, b2, rays, dfa_m);
            std::ostringstream oss;
            oss << name << " (b2=" << b2 << " rays=" << rays << " dfa=" << dfa_m << "): "
                << "dp=" << std::fixed << std::setprecision(1) << r.t_dp_ms
                << "ms contract=" << r.t_contract_ms << "ms [exp=" << r.t_exp_ms
                << " s1=" << r.t_s1_ms << " s23=" << r.t_s23_ms << " s4=" << r.t_s4_ms << "]"
                << " max_st=" << r.max_dp_states << " bkts=" << r.final_geoms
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
        prof("a1_h8", c000, "a1", "h8", true, true, -1);
        prof("a1_h8_ma", c000, "a1", "h8", true, false, 0);
        prof("a1_h8_c1", c000, "a1", "h8", true, false, 1);
        prof("a1_h8_c5", c000, "a1", "h8", true, false, 5);
    } else if (mode == "selftest") {
        run_selftest();
    } else if (mode == "edges") {
        run_edges_and_castling9_mode();
    } else if (mode == "slices") {
        run_slices_mode(use_rays, true);
    } else if (mode == "slices_noncc") {
        run_slices_mode(use_rays, false);
    } else if (mode == "pair") {
        SubcaseDef c000{0, 0, 0, ""};
        PairConfig cfg;
        HARD_CHECK(make_pair_config(c000, nullptr, parse_sq(sk_arg), parse_sq(sK_arg), cfg), "bad");
        auto ts = std::chrono::steady_clock::now();
        auto [a, ma] = eval_pair_fast(cfg, use_b2, use_rays);
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - ts).count();
        std::cout << "PAIR " << sk_arg << "," << sK_arg << " b2=" << (use_b2 ? "on" : "off")
                  << " rays=" << (use_rays ? "on" : "off") << " elapsed=" << std::fixed
                  << std::setprecision(2) << dt << "s ALL=" << a.to_dec()
                  << " MODEA=" << ma.to_dec() << "\n";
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
