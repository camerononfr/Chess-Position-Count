// Exact Two-King Multiplicity-1 Counter for Experiment 045 (R_0B, R_0AB, R_1B, R_3).
// Specification: experiments/045-two-king/SPEC_R3.md & SOUNDNESS_PROOF.md.
//
// Core Algorithm (100% exact, zero floating-point arithmetic, non-removable HARD_CHECK guards):
//   1. Exact Polynomial-Evaluation Dual-Kernel Engine under Double Signed Local Inclusion-Exclusion:
//        - White local NTM violations V <= Z(s_k) carry (-1)^{|V|};
//        - Black close-range STM attackers U <= W(s_K) \ V carry omega_T(|U|) where
//          T = 1 - k_fix(s_K) - c_p in {0, 1} (omega_0(u) = (-1)^u, omega_1(u) = (-1)^{u-1}(u-1);
//          --b2 off uses T = 2 with omega_2(u) = 1[u == 0]).
//        - Mutual exclusivity V intersect U == empty is enforced automatically at every square.
//        - Centered shifted evaluation grid Y_GRID = {0, 1, -1, 2, -2, 3, -3, 4, -4} placed on the
//          smaller / later-swept zone (W or Z), tiled in B_TILE SIMD lanes after a shared cur_N=1
//          prefix checkpoint, followed by 3 exact 1D integer inverse Vandermonde transforms with
//          mandatory HARD_CHECK(rem == 0 && q >= 0) on every single interpolated coefficient.
//        - Non-ray-touchable rank 1 & 8 squares factored completely outside the 8-file pawn DP.
//        - Per-zone disjoint-occupancy tracking (p_a instead of v_a whenever A_a intersect Y == empty).
//   2. Exact 3-Stage Outward Ray Automaton on case 000 with strict s_K ray truncation and exact
//      ray-W_loc overlap (including ray-touchable rank 1/8 squares), unified 45-state Myhill-Nerode
//      Mode A DFA, and exact S_0..S_8 alternating IE with HARD_CHECK(pos >= neg).
//   3. Exact Factorized Stage 2 Army Contraction (W3_15, B3_15, Phi_wb, s512 -> exact division by
//      (15!)^2 * (9!)^2 with HARD_CHECK(rem == 0) -> u256), supporting both single-pair and
//      batch-aggregated Q contraction across pairs sharing (fixwr, fixbr, fixp, same_col).
//
// Build strictly out-of-tree via run_capped.ps1 -Slot A:
//   g++ -O3 -std=c++20 -Wall -Wextra -static experiments/045-two-king/counter/twoking_counter.cpp
//       -o D:\tools\builds\twoking045\twoking_counter.exe

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <tuple>
#include <type_traits>
#include <unordered_map>
#include <utility>
#include <vector>
#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

static double proc_cpu_sec() {
#ifdef _WIN32
    FILETIME ct, et, kt, ut;
    if (GetProcessTimes(GetCurrentProcess(), &ct, &et, &kt, &ut)) {
        ULARGE_INTEGER k, u;
        k.LowPart = kt.dwLowDateTime; k.HighPart = kt.dwHighDateTime;
        u.LowPart = ut.dwLowDateTime; u.HighPart = ut.dwHighDateTime;
        return static_cast<double>(k.QuadPart + u.QuadPart) * 1e-7;
    }
#endif
    return 0.0;
}

struct Stage2Prof {
    bool enabled = false;
    std::uint64_t n_slices = 0, n_bg = 0, n_bg_aw = 0, n_bops_no = 0, n_bops_fail = 0;
    double t_setup = 0, t_h1 = 0, t_bops = 0, t_h2 = 0, t_tbg = 0, t_flush = 0, t_final = 0;
    void reset() {
        n_slices = n_bg = n_bg_aw = n_bops_no = n_bops_fail = 0;
        t_setup = t_h1 = t_bops = t_h2 = t_tbg = t_flush = t_final = 0;
    }
    void print(const char* tag) const {
        if (!enabled) return;
        double sum = t_setup + t_h1 + t_bops + t_h2 + t_tbg + t_flush + t_final;
        std::printf("  [S2PROF %s] slices=%llu bg=%llu bg_aw=%llu bops_no=%llu bops_fail=%llu | "
                    "setup=%.3fs h1=%.3fs bops=%.3fs h2=%.3fs tbg=%.3fs flush=%.3fs final=%.3fs (sum=%.3fs)\n",
                    tag,
                    static_cast<unsigned long long>(n_slices),
                    static_cast<unsigned long long>(n_bg),
                    static_cast<unsigned long long>(n_bg_aw),
                    static_cast<unsigned long long>(n_bops_no),
                    static_cast<unsigned long long>(n_bops_fail),
                    t_setup, t_h1, t_bops, t_h2, t_tbg, t_flush, t_final, sum);
        std::fflush(stdout);
    }
} G_S2PROF;

#define HARD_CHECK(cond, msg)                                                                      \
    do {                                                                                           \
        if (!(cond)) {                                                                             \
            std::fprintf(stderr, "HARD_CHECK FAILED at %s:%d: %s\n", __FILE__, __LINE__, (msg));   \
            std::fflush(stderr);                                                                   \
            std::exit(1);                                                                          \
        }                                                                                          \
    } while (0)

using u64 = std::uint64_t;
using i64 = std::int64_t;
using u128 = unsigned __int128;
using i128 = __int128;

// ==============================================================================
// Section 1: Exact Overflow-Guarded Arithmetic (u64, u128, i128, u256, s256, u512, s512)
// ==============================================================================

static constexpr i128 I128_LIM = (static_cast<i128>(1) << 122);

static inline u64 safe_add_u64(u64 a, u64 b) {
    u64 c = a + b;
    HARD_CHECK(c >= a, "u64 add overflow");
    return c;
}

static inline u64 safe_mul_u64(u64 a, u64 b) {
    u128 p = static_cast<u128>(a) * static_cast<u128>(b);
    HARD_CHECK(p <= static_cast<u128>(UINT64_MAX), "u64 mul overflow");
    return static_cast<u64>(p);
}

static inline u128 safe_add_u128(u128 a, u128 b) {
    u128 c = a + b;
    HARD_CHECK(c >= a, "u128 add overflow");
    return c;
}

static inline u128 safe_mul_u128(u128 a, u128 b) {
    if (a == 0 || b == 0) return 0;
    u128 c = a * b;
    HARD_CHECK(c / a == b, "u128 mul overflow");
    return c;
}

static inline void check_i128_safe(i128 x) {
    HARD_CHECK(x > -I128_LIM && x < I128_LIM, "i128 headroom limit exceeded");
}

static inline i128 safe_add_i128(i128 a, i128 b) {
    i128 c = a + b;
    check_i128_safe(c);
    return c;
}

static inline i128 safe_mul_i128_i64(i128 a, i64 b) {
    if (a == 0 || b == 0) return 0;
    bool neg = (a < 0) ^ (b < 0);
    u128 ua = (a < 0) ? static_cast<u128>(-a) : static_cast<u128>(a);
    u128 ub = (b < 0) ? static_cast<u128>(-static_cast<i128>(b)) : static_cast<u128>(b);
    u128 p = safe_mul_u128(ua, ub);
    HARD_CHECK(p < static_cast<u128>(I128_LIM), "i128*i64 headroom exceeded");
    return neg ? -static_cast<i128>(p) : static_cast<i128>(p);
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
        HARD_CHECK(c == 0, "u256 add overflow");
    }

    void sub_inplace(const u256& o) {
        HARD_CHECK(*this >= o, "u256 sub underflow");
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

    u256 mul_u64(u64 m) const {
        u256 r;
        if (m == 0 || is_zero()) return r;
        u128 carry = 0;
        for (int i = 0; i < 4; ++i) {
            u128 p = static_cast<u128>(w[i]) * static_cast<u128>(m) + carry;
            r.w[i] = static_cast<u64>(p);
            carry = p >> 64;
        }
        HARD_CHECK(carry == 0, "u256 mul_u64 overflow");
        return r;
    }

    void add_mul_u64(const u256& a, u64 m) {
        if (m == 0 || a.is_zero()) return;
        add_inplace(a.mul_u64(m));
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
            for (int i = 0; i < 3; ++i) {
                u128 p = static_cast<u128>(a.w[i]) * static_cast<u128>(hi) + carry;
                prod.w[i + 1] = static_cast<u64>(p);
                carry = p >> 64;
            }
            HARD_CHECK(carry == 0, "u256 mul_u128 carry overflow");
            add_inplace(prod);
        }
    }

    static u256 mul_u128_u64(u128 a, u64 b) {
        u256 r = u256::from_u128(a);
        return r.mul_u64(b);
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
            u256 ten = r.mul_u64(10);
            ten.add_inplace(u256(static_cast<u64>(*p - '0')));
            r = ten;
        }
        return r;
    }
};

struct s256 {
    bool neg = false;
    u256 mag;

    s256() = default;
    s256(bool n, const u256& m) : neg(m.is_zero() ? false : n), mag(m) {}
    static s256 from_i64(i64 x) {
        if (x < 0) return s256(true, u256(static_cast<u64>(-static_cast<i128>(x))));
        return s256(false, u256(static_cast<u64>(x)));
    }
    static s256 from_i128(i128 x) {
        if (x < 0) return s256(true, u256::from_u128(static_cast<u128>(-x)));
        return s256(false, u256::from_u128(static_cast<u128>(x)));
    }
    bool is_zero() const { return mag.is_zero(); }

    void add_signed(bool o_neg, const u256& o_mag) {
        if (o_mag.is_zero()) return;
        if (mag.is_zero()) {
            neg = o_neg;
            mag = o_mag;
            return;
        }
        if (neg == o_neg) {
            mag.add_inplace(o_mag);
        } else if (mag >= o_mag) {
            mag.sub_inplace(o_mag);
            if (mag.is_zero()) neg = false;
        } else {
            u256 tmp = o_mag;
            tmp.sub_inplace(mag);
            mag = tmp;
            neg = o_neg;
        }
    }

    void add_inplace(const s256& o) { add_signed(o.neg, o.mag); }
    void sub_inplace(const s256& o) { add_signed(!o.neg, o.mag); }

    void add_mul_u128_i64(u128 q, i64 m) {
        if (q == 0 || m == 0) return;
        bool m_neg = (m < 0);
        u64 um = m_neg ? static_cast<u64>(-static_cast<i128>(m)) : static_cast<u64>(m);
        u256 p = u256::mul_u128_u64(q, um);
        add_signed(m_neg, p);
    }

    void add_mul_s256_i64(const s256& a, i64 m) {
        if (a.is_zero() || m == 0) return;
        bool m_neg = (m < 0);
        u64 um = m_neg ? static_cast<u64>(-static_cast<i128>(m)) : static_cast<u64>(m);
        u256 p = a.mag.mul_u64(um);
        add_signed(a.neg ^ m_neg, p);
    }

    u256 require_nonneg() const {
        HARD_CHECK(!neg || mag.is_zero(), "s256 expected non-negative");
        return mag;
    }
};

// Branchless two's-complement 256-bit signed integer (ZERO sign-flip branch mispredictions!)
struct i256 {
    u64 w[4];
    constexpr i256() : w{0, 0, 0, 0} {}
    bool is_zero() const { return (w[0] | w[1] | w[2] | w[3]) == 0; }
    inline void check_headroom() const {
        i64 top = static_cast<i64>(w[3]);
        HARD_CHECK(top > -(1LL << 58) && top < (1LL << 58), "i256 headroom exceeded");
    }
    inline void add_inplace(const i256& o) {
        u128 c = 0;
        for (int i = 0; i < 4; ++i) {
            u128 s = static_cast<u128>(w[i]) + static_cast<u128>(o.w[i]) + c;
            w[i] = static_cast<u64>(s);
            c = s >> 64;
        }
    }
    inline void add_mul_u128_i64(u128 q, i64 m) {
        if (q == 0 || m == 0) return;
        u64 q0 = static_cast<u64>(q);
        u64 q1 = static_cast<u64>(q >> 64);
        if (m > 0) {
            u64 um = static_cast<u64>(m);
            u128 p0 = static_cast<u128>(q0) * um;
            u128 p1 = static_cast<u128>(q1) * um + (p0 >> 64);
            u64 a0 = static_cast<u64>(p0), a1 = static_cast<u64>(p1), a2 = static_cast<u64>(p1 >> 64);
            u128 c = static_cast<u128>(w[0]) + a0; w[0] = static_cast<u64>(c); c >>= 64;
            c += static_cast<u128>(w[1]) + a1;     w[1] = static_cast<u64>(c); c >>= 64;
            c += static_cast<u128>(w[2]) + a2;     w[2] = static_cast<u64>(c); c >>= 64;
            w[3] += static_cast<u64>(c);
        } else {
            u64 um = static_cast<u64>(-static_cast<i128>(m));
            u128 p0 = static_cast<u128>(q0) * um;
            u128 p1 = static_cast<u128>(q1) * um + (p0 >> 64);
            u64 a0 = static_cast<u64>(p0), a1 = static_cast<u64>(p1), a2 = static_cast<u64>(p1 >> 64);
            // w -= (a0, a1, a2, 0) via two's complement ~a + 1
            u128 c = static_cast<u128>(w[0]) + (~a0) + 1ULL; w[0] = static_cast<u64>(c); c >>= 64;
            c += static_cast<u128>(w[1]) + (~a1);            w[1] = static_cast<u64>(c); c >>= 64;
            c += static_cast<u128>(w[2]) + (~a2);            w[2] = static_cast<u64>(c); c >>= 64;
            w[3] += static_cast<u64>(c) + (~0ULL);
        }
    }
    inline void add_mul_pos(const i256& a, u64 um) {
        u128 mc = 0, ac = 0;
        for (int i = 0; i < 4; ++i) {
            u128 p = static_cast<u128>(a.w[i]) * um + mc;
            mc = p >> 64;
            u128 s = static_cast<u128>(w[i]) + static_cast<u64>(p) + ac;
            w[i] = static_cast<u64>(s);
            ac = s >> 64;
        }
    }
    inline void sub_mul_pos(const i256& a, u64 um) {
        u128 mc = 0, ac = 1;
        for (int i = 0; i < 4; ++i) {
            u128 p = static_cast<u128>(a.w[i]) * um + mc;
            mc = p >> 64;
            u128 s = static_cast<u128>(w[i]) + (~static_cast<u64>(p)) + ac;
            w[i] = static_cast<u64>(s);
            ac = s >> 64;
        }
    }
    inline void add_mul_i64(const i256& a, i64 m) {
        if (m > 0) add_mul_pos(a, static_cast<u64>(m));
        else if (m < 0) sub_mul_pos(a, static_cast<u64>(-static_cast<i128>(m)));
    }
    s256 to_s256() const {
        check_headroom();
        bool neg = (w[3] >> 63) != 0;
        u256 mag;
        if (!neg) {
            for (int i = 0; i < 4; ++i) mag.w[i] = w[i];
        } else {
            u128 c = 1;
            for (int i = 0; i < 4; ++i) {
                u128 s = static_cast<u128>(~w[i]) + c;
                mag.w[i] = static_cast<u64>(s);
                c = s >> 64;
            }
        }
        return s256(neg, mag);
    }
};

// Branchless two's-complement 384-bit signed integer (6 limbs = 48 bytes, >120 bits headroom in T_bg!)
struct i384 {
    u64 w[6];
    constexpr i384() : w{0, 0, 0, 0, 0, 0} {}
    bool is_zero() const { return (w[0] | w[1] | w[2] | w[3] | w[4] | w[5]) == 0; }
    inline void add_inplace(const i384& o) {
        u128 c = 0;
        for (int i = 0; i < 6; ++i) {
            u128 s = static_cast<u128>(w[i]) + static_cast<u128>(o.w[i]) + c;
            w[i] = static_cast<u64>(s);
            c = s >> 64;
        }
    }
    inline void add_mul_i256_u64(const i256& a, u64 um) {
        u64 sx = static_cast<u64>(static_cast<i64>(a.w[3]) >> 63);
        u128 mc = 0, ac = 0;
        for (int i = 0; i < 4; ++i) {
            u128 p = static_cast<u128>(a.w[i]) * um + mc;
            mc = p >> 64;
            u128 s = static_cast<u128>(w[i]) + static_cast<u64>(p) + ac;
            w[i] = static_cast<u64>(s);
            ac = s >> 64;
        }
        {
            u128 p = static_cast<u128>(sx) * um + mc;
            mc = p >> 64;
            u128 s = static_cast<u128>(w[4]) + static_cast<u64>(p) + ac;
            w[4] = static_cast<u64>(s);
            ac = s >> 64;
        }
        {
            u128 p = static_cast<u128>(sx) * um + mc;
            w[5] += static_cast<u64>(p) + static_cast<u64>(ac);
        }
    }
};

struct u512 {
    u64 w[8];
    constexpr u512() : w{0, 0, 0, 0, 0, 0, 0, 0} {}
    bool is_zero() const {
        return (w[0] | w[1] | w[2] | w[3] | w[4] | w[5] | w[6] | w[7]) == 0;
    }
    bool operator<(const u512& o) const {
        for (int i = 7; i >= 0; --i) {
            if (w[i] != o.w[i]) return w[i] < o.w[i];
        }
        return false;
    }
    bool operator>=(const u512& o) const { return !(*this < o); }

    void add_inplace(const u512& o) {
        u128 c = 0;
        for (int i = 0; i < 8; ++i) {
            u128 s = static_cast<u128>(w[i]) + static_cast<u128>(o.w[i]) + c;
            w[i] = static_cast<u64>(s);
            c = s >> 64;
        }
        HARD_CHECK(c == 0, "u512 add overflow");
    }

    void sub_inplace(const u512& o) {
        HARD_CHECK(*this >= o, "u512 sub underflow");
        u64 borrow = 0;
        for (int i = 0; i < 8; ++i) {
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
        HARD_CHECK(borrow == 0, "u512 borrow error");
    }

    static u512 mul_u256(const u256& a, const u256& b) {
        u512 r;
        if (a.is_zero() || b.is_zero()) return r;
        for (int i = 0; i < 4; ++i) {
            if (a.w[i] == 0) continue;
            u128 carry = 0;
            for (int j = 0; j < 4; ++j) {
                u128 cur = static_cast<u128>(r.w[i + j]) +
                           static_cast<u128>(a.w[i]) * static_cast<u128>(b.w[j]) + carry;
                r.w[i + j] = static_cast<u64>(cur);
                carry = cur >> 64;
            }
            int k = i + 4;
            while (carry != 0) {
                HARD_CHECK(k < 8, "u512 mul_u256 carry overflow");
                u128 cur = static_cast<u128>(r.w[k]) + carry;
                r.w[k] = static_cast<u64>(cur);
                carry = cur >> 64;
                k++;
            }
        }
        return r;
    }

    static u512 mul_u256_u64(const u256& a, u64 m) {
        u512 r;
        if (m == 0 || a.is_zero()) return r;
        u128 carry = 0;
        for (int i = 0; i < 4; ++i) {
            u128 cur = static_cast<u128>(a.w[i]) * static_cast<u128>(m) + carry;
            r.w[i] = static_cast<u64>(cur);
            carry = cur >> 64;
        }
        r.w[4] = static_cast<u64>(carry);
        return r;
    }

    static u512 mul_u512_u256(const u512& a, const u256& b) {
        u512 r;
        if (a.is_zero() || b.is_zero()) return r;
        for (int i = 0; i < 8; ++i) {
            if (a.w[i] == 0) continue;
            u128 carry = 0;
            for (int j = 0; j < 4; ++j) {
                if (i + j >= 8) {
                    HARD_CHECK(b.w[j] == 0, "u512*u256 limb overflow");
                    continue;
                }
                u128 cur = static_cast<u128>(r.w[i + j]) +
                           static_cast<u128>(a.w[i]) * static_cast<u128>(b.w[j]) + carry;
                r.w[i + j] = static_cast<u64>(cur);
                carry = cur >> 64;
            }
            int k = i + 4;
            while (carry != 0) {
                HARD_CHECK(k < 8, "u512*u256 carry overflow");
                u128 cur = static_cast<u128>(r.w[k]) + carry;
                r.w[k] = static_cast<u64>(cur);
                carry = cur >> 64;
                k++;
            }
        }
        return r;
    }

    void div_exact_u64(u64 d) {
        HARD_CHECK(d != 0, "u512 div by zero");
        u128 rem = 0;
        for (int i = 7; i >= 0; --i) {
            u128 cur = (rem << 64) | w[i];
            w[i] = static_cast<u64>(cur / d);
            rem = cur % d;
        }
        HARD_CHECK(rem == 0, "u512 exact division remainder != 0");
    }

    u256 to_u256_exact() const {
        HARD_CHECK((w[4] | w[5] | w[6] | w[7]) == 0, "u512 exceeds u256");
        u256 r;
        for (int i = 0; i < 4; ++i) r.w[i] = w[i];
        return r;
    }
};

struct s512 {
    bool neg = false;
    u512 mag;

    bool is_zero() const { return mag.is_zero(); }

    void add_signed(bool o_neg, const u512& o_mag) {
        if (o_mag.is_zero()) return;
        if (mag.is_zero()) {
            neg = o_neg;
            mag = o_mag;
            return;
        }
        if (neg == o_neg) {
            mag.add_inplace(o_mag);
        } else if (mag >= o_mag) {
            mag.sub_inplace(o_mag);
            if (mag.is_zero()) neg = false;
        } else {
            u512 tmp = o_mag;
            tmp.sub_inplace(mag);
            mag = tmp;
            neg = o_neg;
        }
    }

    void add_mul_s256_u64(const s256& a, u64 m) {
        if (a.is_zero() || m == 0) return;
        u512 p = u512::mul_u256_u64(a.mag, m);
        add_signed(a.neg, p);
    }

    void add_mul_s256_u128(const s256& a, u128 m) {
        if (a.is_zero() || m == 0) return;
        u256 bm = u256::from_u128(m);
        u512 p = u512::mul_u256(a.mag, bm);
        add_signed(a.neg, p);
    }

    void add_mul_s256_u256(const s256& a, const u256& b) {
        if (a.is_zero() || b.is_zero()) return;
        u512 p = u512::mul_u256(a.mag, b);
        add_signed(a.neg, p);
    }

    void add_mul_s512_u256(const s512& a, const u256& b) {
        if (a.is_zero() || b.is_zero()) return;
        u512 p = u512::mul_u512_u256(a.mag, b);
        add_signed(a.neg, p);
    }

    void add_mul_i384_u256(const i384& a, const u256& b) {
        if (a.is_zero() || b.is_zero()) return;
        i64 top = static_cast<i64>(a.w[5]);
        HARD_CHECK(top > -(1LL << 58) && top < (1LL << 58), "i384 headroom exceeded");
        bool a_neg = (a.w[5] >> 63) != 0;
        u512 amag;
        if (!a_neg) {
            for (int i = 0; i < 6; ++i) amag.w[i] = a.w[i];
        } else {
            u128 c = 1;
            for (int i = 0; i < 6; ++i) {
                u128 s = static_cast<u128>(~a.w[i]) + c;
                amag.w[i] = static_cast<u64>(s);
                c = s >> 64;
            }
        }
        u512 p = u512::mul_u512_u256(amag, b);
        add_signed(a_neg, p);
    }

    void add_inplace(const s512& o) { add_signed(o.neg, o.mag); }
};

// ==============================================================================
// Section 2: Combinatorics, Coordinates, and Exact Centered Vandermonde Tables
// ==============================================================================

static u64 COMB[65][65];
static u64 FACT[21];
static u256 FALL_FACT[65][35];  // FALL_FACT[n][k] = n! / (n-k)! for 0 <= k <= min(n, 34)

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
    for (int n = 0; n <= 64; ++n) {
        FALL_FACT[n][0] = u256(1);
        for (int k = 1; k <= 34; ++k) {
            if (k > n) {
                FALL_FACT[n][k] = u256(0);
            } else {
                FALL_FACT[n][k] = FALL_FACT[n][k - 1].mul_u64(static_cast<u64>(n - k + 1));
            }
        }
    }
}

static inline u64 binom(int n, int k) {
    if (k < 0 || n < 0 || k > n) return 0;
    HARD_CHECK(n <= 64, "binom n > 64");
    return COMB[n][k];
}

static constexpr int Y_GRID[9] = {0, 1, -1, 2, -2, 3, -3, 4, -4};

struct InvVand {
    i64 den = 1;
    i64 A[9][9] = {};  // Q[u] = (1/den) * sum_{j=0..d} A[u][j] * P(Y_GRID[j])
};

static InvVand G_VAND[9];

static i128 gcd_i128(i128 a, i128 b) {
    if (a < 0) a = -a;
    if (b < 0) b = -b;
    while (b != 0) {
        i128 t = a % b;
        a = b;
        b = t;
    }
    return a == 0 ? 1 : a;
}

struct Rat128 {
    i128 num = 0;
    i128 den = 1;
    void norm() {
        HARD_CHECK(den != 0, "Rat128 div by zero");
        if (den < 0) {
            num = -num;
            den = -den;
        }
        i128 g = gcd_i128(num, den);
        num /= g;
        den /= g;
    }
    Rat128() = default;
    Rat128(i128 n, i128 d = 1) : num(n), den(d) { norm(); }
    Rat128 operator-(const Rat128& o) const {
        i128 g = gcd_i128(den, o.den);
        return Rat128(num * (o.den / g) - o.num * (den / g), (den / g) * o.den);
    }
    Rat128 operator*(const Rat128& o) const { return Rat128(num * o.num, den * o.den); }
    Rat128 operator/(const Rat128& o) const { return Rat128(num * o.den, den * o.num); }
};

static void init_vandermonde() {
    for (int d = 0; d <= 8; ++d) {
        int n = d + 1;
        std::vector<std::vector<Rat128>> M(n, std::vector<Rat128>(2 * n));
        for (int j = 0; j < n; ++j) {
            i128 t = Y_GRID[j] - 1;
            i128 pw = 1;
            for (int u = 0; u < n; ++u) {
                M[j][u] = Rat128(pw, 1);
                pw *= t;
            }
            for (int i = 0; i < n; ++i) M[j][n + i] = Rat128(i == j ? 1 : 0, 1);
        }
        for (int col = 0; col < n; ++col) {
            int piv = col;
            while (piv < n && M[piv][col].num == 0) ++piv;
            HARD_CHECK(piv < n, "Vandermonde singular");
            if (piv != col) std::swap(M[col], M[piv]);
            Rat128 pv = M[col][col];
            for (int c = 0; c < 2 * n; ++c) M[col][c] = M[col][c] / pv;
            for (int r = 0; r < n; ++r) {
                if (r != col && M[r][col].num != 0) {
                    Rat128 fac = M[r][col];
                    for (int c = 0; c < 2 * n; ++c) M[r][c] = M[r][c] - fac * M[col][c];
                }
            }
        }
        i128 den = 1;
        for (int u = 0; u < n; ++u) {
            for (int j = 0; j < n; ++j) {
                i128 g = gcd_i128(den, M[u][n + j].den);
                den = (den / g) * M[u][n + j].den;
            }
        }
        HARD_CHECK(den > 0 && den < (static_cast<i128>(1) << 40), "Vandermonde den overflow");
        G_VAND[d].den = static_cast<i64>(den);
        for (int u = 0; u < n; ++u) {
            for (int j = 0; j < n; ++j) {
                i128 v = M[u][n + j].num * (den / M[u][n + j].den);
                HARD_CHECK(v > -(static_cast<i128>(1) << 50) && v < (static_cast<i128>(1) << 50),
                           "Vandermonde A overflow");
                G_VAND[d].A[u][j] = static_cast<i64>(v);
            }
        }
        // Self-check A * V == den * I
        for (int u = 0; u < n; ++u) {
            for (int u2 = 0; u2 < n; ++u2) {
                i128 s = 0;
                for (int j = 0; j < n; ++j) {
                    i128 t = Y_GRID[j] - 1;
                    i128 pw = 1;
                    for (int p = 0; p < u2; ++p) pw *= t;
                    s += static_cast<i128>(G_VAND[d].A[u][j]) * pw;
                }
                HARD_CHECK(s == (u == u2 ? den : 0), "Vandermonde A*V != den*I");
            }
        }
    }
}

static inline int sq_of(int f, int r0) { return r0 * 8 + f; }
static inline int file_of(int sq) { return sq & 7; }
static inline int rank0_of(int sq) { return sq >> 3; }
static inline int is_light(int f, int r0) { return (f + r0) & 1; }  // a1=(0,0)->0 dark, h1=(7,0)->1 light
static inline int is_light_sq(int sq) { return is_light(sq & 7, sq >> 3); }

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

static int parse_sq(const std::string& s) {
    HARD_CHECK(s.size() == 2 && s[0] >= 'a' && s[0] <= 'h' && s[1] >= '1' && s[1] <= '8', "bad sq");
    return sq_of(s[0] - 'a', s[1] - '1');
}

static int parse_wc(const std::string& s) {
    for (int i = 0; i < 4; ++i) if (s == WC_NAMES[i]) return i;
    HARD_CHECK(false, "bad wc");
    return 0;
}

static int parse_bc(const std::string& s) {
    for (int i = 0; i < 4; ++i) if (s == BC_NAMES[i]) return i;
    HARD_CHECK(false, "bad bc");
    return 0;
}

// ==============================================================================
// Section 3: Mode A 7-Role Classification & Minimized 45-State Layered DFA
// ==============================================================================

static constexpr int ROLE_MASKS[7] = {30, 25, 10, 20, 8, 16, 0};

static int classify_pawn_col_arr(const char* col, int len) {
    if (len == 0) return 0;
    if (len == 1) return (col[0] == 'W') ? 2 : 3;
    if (len == 2) {
        if (col[0] == 'W' && col[1] == 'B') return 1;
        if (col[0] == 'W' && col[1] == 'W') return 4;
        if (col[0] == 'B' && col[1] == 'B') return 5;
        return 6;
    }
    if (len == 3) {
        if ((col[0] == 'W' && col[1] == 'W' && col[2] == 'B') ||
            (col[0] == 'W' && col[1] == 'B' && col[2] == 'W')) return 4;
        if ((col[0] == 'W' && col[1] == 'B' && col[2] == 'B') ||
            (col[0] == 'B' && col[1] == 'W' && col[2] == 'B')) return 5;
        return 6;
    }
    return 6;
}

static inline bool pair_cost1(int r0, int r1) {
    int m0 = ROLE_MASKS[r0], m1 = ROLE_MASKS[r1];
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
    int layer_sizes[9] = {};
    int trans[8][64][7] = {};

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
                for (int r = 0; r < 7; ++r) sig[r] = cls_map[t + 1][raw_trans[t][s][r]];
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
        HARD_CHECK(cls_map[0][0] == 0 && layer_sizes[0] == 1, "Mode A root != 0");
    }

    int eval(const int roles[8]) const {
        int st = 0;
        for (int t = 0; t < 8; ++t) st = trans[t][st][roles[t]];
        return st;
    }
} G_DFA;

// ==============================================================================
// Section 4: Exact Two-King Army Tables (W3_15, B3_15) & Factorized Stage 2 Contraction
// ==============================================================================

static inline i64 omega_T(int T, int u_tot) {
    if (T == 2) return (u_tot == 0) ? 1 : 0;  // --b2 off
    if (T == 0) return (u_tot & 1) ? -1 : 1;  // 1[k_np == 0]
    if (T == 1) {
        // (-1)^{u-1} * (u - 1): u=0:+1, u=1:0, u=2:-1, u=3:+2, u=4:-3, ...
        if (u_tot == 0) return 1;
        if (u_tot == 1) return 0;
        return ((u_tot - 1) & 1) ? -static_cast<i64>(u_tot - 1) : static_cast<i64>(u_tot - 1);
    }
    HARD_CHECK(false, "invalid T in omega_T");
    return 0;
}

static inline int v_idx225(int v1, int v2, int v3) { return (v1 * 5 + v2) * 9 + v3; }

struct SparseTerm225 {
    uint8_t a1, a2, a3;
    uint8_t vid;
    i64 mult;  // exact signed 15!-scaled local weight
};

struct W3Group {
    int w_noO;      // total White pieces excluding opposite-colour bishops bWo
    int W_prom_noO; // promotions excluding max(bWo-1, 0)
    int bWc_p;      // remaining same-colour (c_k) White bishops after v2B
    std::vector<SparseTerm225> terms;  // (v1, v2, v3) -> signed 15!-scaled weight
    // Also indexed by vid for O(1) lookup
    std::array<i64, 225> by_vid{};
};

struct B3Group {
    int b_noO;      // total Black pieces excluding opposite-colour bishops bBo (1 - c_K)
    int B_prom_noO; // promotions excluding max(bBo-1, 0)
    int bBc_p;      // remaining same-colour (c_K) Black bishops after u2b
    std::vector<SparseTerm225> terms_T[3];  // T in {0, 1, 2}
};

struct ArmyCache {
    // Black groups cached by (fixbr in 0..2, fixp in 0..1, bp in 0..8)
    std::vector<B3Group> black_cache[3][2][9];
    bool black_ready[3][2] = {};

    // White groups cached by (fixwr in 0..2, fixp in 0..1, wp in 0..8, ko in 0..4, kd in 0..4)
    std::map<std::tuple<int, int, int, int, int>, std::vector<W3Group>> white_cache;

    const std::vector<B3Group>& get_black(int fixbr, int fixp, int bp) {
        if (!black_ready[fixbr][fixp]) {
            black_ready[fixbr][fixp] = true;
            int np_max = 8 - fixp;
            int ur_b = 2 - fixbr;
            for (int bp_i = 0; bp_i <= np_max; ++bp_i) {
                std::map<std::tuple<int, int, int>, std::array<i64, 225>> raw_unsigned;
                for (int qB = 0; qB <= 1 + np_max; ++qB) {
                    int p1 = std::max(qB - 1, 0);
                    for (int rB = 0; rB <= ur_b + (np_max - p1); ++rB) {
                        int p2 = p1 + std::max(rB - ur_b, 0);
                        for (int bBc = 0; bBc <= 1 + (np_max - p2); ++bBc) {
                            int p3 = p2 + std::max(bBc - 1, 0);
                            for (int nB = 0; nB <= 2 + (np_max - p3); ++nB) {
                                int prom_noO = p3 + std::max(nB - 2, 0);
                                if (bp_i + prom_noO > np_max) continue;
                                int b_noO = 1 + bp_i + fixp + fixbr + qB + rB + bBc + nB;
                                int max_u1 = std::min(4, qB + rB);
                                int max_u2 = std::min(4, qB + bBc);
                                int max_u3 = std::min(8, nB);
                                for (int u1r = 0; u1r <= std::min(4, rB); ++u1r) {
                                    int rBp = rB - u1r;
                                    for (int u1q = 0; u1q <= std::min(4 - u1r, qB); ++u1q) {
                                        int u1 = u1r + u1q;
                                        if (u1 > max_u1) break;
                                        u64 cu1 = binom(u1, u1r);
                                        for (int u2b = 0; u2b <= std::min(4, bBc); ++u2b) {
                                            int bBc_p = bBc - u2b;
                                            auto& arr = raw_unsigned[{b_noO, prom_noO, bBc_p}];
                                            for (int u2q = 0; u2q <= std::min(4 - u2b, qB - u1q); ++u2q) {
                                                int u2 = u2b + u2q;
                                                if (u2 > max_u2) break;
                                                int qBp = qB - u1q - u2q;
                                                u64 cu12 = safe_mul_u64(cu1, binom(u2, u2b));
                                                u64 den_qrb = safe_mul_u64(safe_mul_u64(FACT[qBp], FACT[rBp]), FACT[bBc_p]);
                                                for (int u3 = 0; u3 <= max_u3; ++u3) {
                                                    int nBp = nB - u3;
                                                    HARD_CHECK(qBp + rBp + nBp + bBc_p <= 15, "B rem > 15");
                                                    u64 den = safe_mul_u64(den_qrb, FACT[nBp]);
                                                    HARD_CHECK(FACT[15] % den == 0, "15! not div by B den");
                                                    u64 w15 = FACT[15] / den;
                                                    u64 term = safe_mul_u64(cu12, w15);
                                                    int uid = v_idx225(u1, u2, u3);
                                                    i128 nv = static_cast<i128>(arr[uid]) + static_cast<i128>(term);
                                                    HARD_CHECK(nv < (static_cast<i128>(1) << 61), "B3_15 i64 overflow");
                                                    arr[uid] = static_cast<i64>(nv);
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                auto& out = black_cache[fixbr][fixp][bp_i];
                out.reserve(raw_unsigned.size());
                for (const auto& kv : raw_unsigned) {
                    B3Group bg;
                    std::tie(bg.b_noO, bg.B_prom_noO, bg.bBc_p) = kv.first;
                    for (int T = 0; T < 3; ++T) {
                        for (int u1 = 0; u1 <= 4; ++u1)
                            for (int u2 = 0; u2 <= 4; ++u2)
                                for (int u3 = 0; u3 <= 8; ++u3) {
                                    int uid = v_idx225(u1, u2, u3);
                                    i64 base = kv.second[uid];
                                    if (base == 0) continue;
                                    i64 om = omega_T(T, u1 + u2 + u3);
                                    if (om == 0) continue;
                                    i128 p = static_cast<i128>(base) * static_cast<i128>(om);
                                    HARD_CHECK(p > -(static_cast<i128>(1) << 62) && p < (static_cast<i128>(1) << 62),
                                               "B3 omega overflow");
                                    bg.terms_T[T].push_back({static_cast<uint8_t>(u1), static_cast<uint8_t>(u2),
                                                             static_cast<uint8_t>(u3), static_cast<uint8_t>(uid),
                                                             static_cast<i64>(p)});
                                }
                    }
                    out.push_back(std::move(bg));
                }
            }
        }
        return black_cache[fixbr][fixp][bp];
    }

    const std::vector<W3Group>& get_white(int fixwr, int fixp, int wp, int ko, int kd) {
        auto key = std::make_tuple(fixwr, fixp, wp, ko, kd);
        auto it = white_cache.find(key);
        if (it != white_cache.end()) return it->second;

        int np_max = 8 - fixp;
        int ur_w = 2 - fixwr;
        std::map<std::tuple<int, int, int>, std::array<i64, 225>> raw_signed;

        for (int qW0 = 0; qW0 <= 1 + np_max; ++qW0) {
            int p1 = std::max(qW0 - 1, 0);
            for (int rW0 = 0; rW0 <= ur_w + (np_max - p1); ++rW0) {
                int p2 = p1 + std::max(rW0 - ur_w, 0);
                for (int bWc0 = 0; bWc0 <= 1 + (np_max - p2); ++bWc0) {
                    int p3 = p2 + std::max(bWc0 - 1, 0);
                    for (int nW0 = 0; nW0 <= 2 + (np_max - p3); ++nW0) {
                        int prom_noO = p3 + std::max(nW0 - 2, 0);
                        if (wp + prom_noO > np_max) continue;
                        int w_noO = 1 + wp + fixp + fixwr + qW0 + rW0 + bWc0 + nW0;

                        for (int jR = 0; jR <= std::min(ko, rW0); ++jR) {
                            u64 co = binom(ko, jR);
                            for (int jB = 0; jB <= std::min(kd, bWc0); ++jB) {
                                int dq = (ko - jR) + (kd - jB);
                                if (qW0 < dq) continue;
                                u64 c_ray = safe_mul_u64(co, binom(kd, jB));
                                int qW = qW0 - dq;
                                int rW = rW0 - jR;
                                int bWc = bWc0 - jB;
                                int nW = nW0;

                                int max_v1 = std::min(4, qW + rW);
                                int max_v2 = std::min(4, qW + bWc);
                                int max_v3 = std::min(8, nW);
                                for (int v1R = 0; v1R <= std::min(4, rW); ++v1R) {
                                    int rWp = rW - v1R;
                                    for (int v1Q = 0; v1Q <= std::min(4 - v1R, qW); ++v1Q) {
                                        int v1 = v1R + v1Q;
                                        if (v1 > max_v1) break;
                                        u64 cv1 = safe_mul_u64(c_ray, binom(v1, v1R));
                                        for (int v2B = 0; v2B <= std::min(4, bWc); ++v2B) {
                                            int bWc_p = bWc - v2B;
                                            auto& arr = raw_signed[{w_noO, prom_noO, bWc_p}];
                                            for (int v2Q = 0; v2Q <= std::min(4 - v2B, qW - v1Q); ++v2Q) {
                                                int v2 = v2B + v2Q;
                                                if (v2 > max_v2) break;
                                                int qWp = qW - v1Q - v2Q;
                                                u64 cv12 = safe_mul_u64(cv1, binom(v2, v2B));
                                                u64 den_qrb = safe_mul_u64(safe_mul_u64(FACT[qWp], FACT[rWp]), FACT[bWc_p]);
                                                for (int v3 = 0; v3 <= max_v3; ++v3) {
                                                    int nWp = nW - v3;
                                                    HARD_CHECK(qWp + rWp + nWp + bWc_p <= 15, "W rem > 15");
                                                    u64 den = safe_mul_u64(den_qrb, FACT[nWp]);
                                                    HARD_CHECK(FACT[15] % den == 0, "15! not div by W den");
                                                    u64 w15 = FACT[15] / den;
                                                    u64 term = safe_mul_u64(cv12, w15);
                                                    int vid = v_idx225(v1, v2, v3);
                                                    bool odd = ((v1 + v2 + v3) & 1) != 0;
                                                    i128 nv = static_cast<i128>(arr[vid]) +
                                                              (odd ? -static_cast<i128>(term) : static_cast<i128>(term));
                                                    HARD_CHECK(nv > -(static_cast<i128>(1) << 62) &&
                                                               nv < (static_cast<i128>(1) << 62),
                                                               "W3_15 i64 overflow");
                                                    arr[vid] = static_cast<i64>(nv);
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
        }

        std::vector<W3Group> out;
        out.reserve(raw_signed.size());
        for (const auto& kv : raw_signed) {
            W3Group wg;
            std::tie(wg.w_noO, wg.W_prom_noO, wg.bWc_p) = kv.first;
            wg.by_vid = kv.second;
            for (int v1 = 0; v1 <= 4; ++v1)
                for (int v2 = 0; v2 <= 4; ++v2)
                    for (int v3 = 0; v3 <= 8; ++v3) {
                        int vid = v_idx225(v1, v2, v3);
                        i64 val = kv.second[uid_from(v1, v2, v3)];
                        if (val != 0) {
                            wg.terms.push_back({static_cast<uint8_t>(v1), static_cast<uint8_t>(v2),
                                                static_cast<uint8_t>(v3), static_cast<uint8_t>(vid), val});
                        }
                    }
            if (!wg.terms.empty()) out.push_back(std::move(wg));
        }
        return white_cache.emplace(key, std::move(out)).first->second;
    }

    static inline int uid_from(int a1, int a2, int a3) { return v_idx225(a1, a2, a3); }
} G_ARMY;

// Exact Stage 2 Contraction for ONE (fixwr, fixbr, fixp, same_col, wp, bp, ko, kd, F, T) slice!
// Input Q entries: (opp, minK, F_C, v1, v2, v3, u1, u2, u3, cnt) -> returns {ans_no_ma, ans_with_ma}.
struct QCell {
    uint8_t opp, minK, F_C, v1, v2, v3, u1, u2, u3;
    u128 cnt;
};

struct ContractResult {
    u256 no_ma;
    u256 with_ma;
};

// Fast exact factorized contraction v4:
//   - Branchless two's-complement i256 / i384 (ZERO sign-flip branch mispredictions, HARD_CHECK headroom!)
//   - Exact Mode A failure split (H1_fail for c < max_minK_Q ONLY -> skips >92% of Mode A Stage 2 work!)
//   - Contiguous L1-cache H1_cv layout with hoisted wm sign & O(1) flat bops lookup (ZERO linear scan!)
//   - Dedicated T==2 (--b2 off) 2-step bishop contraction + deduplicated flat_b
static ContractResult contract_2king_slice(
    int fixwr, int fixbr, int fixp, int same_col,
    int wp, int bp, int ko, int kd, int F, int T,
    bool ma_on,
    const std::vector<QCell>& cells)
{
    static_assert(std::is_trivially_copyable_v<i256>, "i256 must be trivially copyable");
    static_assert(std::is_trivially_copyable_v<i384>, "i384 must be trivially copyable");

    ContractResult out;
    if (cells.empty()) return out;
    HARD_CHECK(F >= 0 && F <= 63, "F out of range");

    const bool prof = G_S2PROF.enabled;
    auto pt0 = prof ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
    if (prof) G_S2PROF.n_slices++;

    const auto& wgroups = G_ARMY.get_white(fixwr, fixp, wp, ko, kd);
    const auto& bgroups = G_ARMY.get_black(fixbr, fixp, bp);
    if (wgroups.empty() || bgroups.empty()) return out;

    int slot_of[9][7];
    std::memset(slot_of, -1, sizeof(slot_of));
    std::vector<std::pair<int, int>> slot_om;
    uint8_t active_v[225] = {};
    int max_v1 = 0, max_v2 = 0, max_v3 = 0;
    int max_opp_Q = 0;
    int max_minK_Q = 0;

    for (const auto& c : cells) {
        if (c.cnt == 0) continue;
        int mk = ma_on ? c.minK : 0;
        if (slot_of[c.opp][mk] < 0) {
            slot_of[c.opp][mk] = static_cast<int>(slot_om.size());
            slot_om.push_back({c.opp, mk});
        }
        if (c.opp > max_opp_Q) max_opp_Q = c.opp;
        if (mk > max_minK_Q) max_minK_Q = mk;
        int vid = v_idx225(c.v1, c.v2, c.v3);
        active_v[vid] = 1;
        if (c.v1 > max_v1) max_v1 = c.v1;
        if (c.v2 > max_v2) max_v2 = c.v2;
        if (c.v3 > max_v3) max_v3 = c.v3;
    }
    const int n_slots = static_cast<int>(slot_om.size());
    if (n_slots == 0) return out;

    const bool slice_ma = ma_on && (max_minK_Q > 0);
    const int n_mo_cap = max_opp_Q + 1;
    const int n_fc_cap = slice_ma ? (n_mo_cap * max_minK_Q) : 0;
    HARD_CHECK(n_fc_cap <= 54, "n_fc_cap overflow");

    int v_to_cv[225];
    std::memset(v_to_cv, -1, sizeof(v_to_cv));
    std::vector<std::tuple<int, int, int, int>> cv_info;
    for (int v1 = 0; v1 <= max_v1; ++v1)
        for (int v2 = 0; v2 <= max_v2; ++v2)
            for (int v3 = 0; v3 <= max_v3; ++v3) {
                int vid = v_idx225(v1, v2, v3);
                if (active_v[vid]) {
                    v_to_cv[vid] = static_cast<int>(cv_info.size());
                    cv_info.push_back({v1, v2, v3, vid});
                }
            }
    const int n_cv = static_cast<int>(cv_info.size());

    struct QByU {
        uint8_t slot;
        uint8_t F_C;
        uint8_t cv;
        u128 cnt;
    };
    std::vector<QByU> q_by_u[225];
    for (const auto& c : cells) {
        if (c.cnt == 0) continue;
        int mk = ma_on ? c.minK : 0;
        int sl = slot_of[c.opp][mk];
        int uid = v_idx225(c.u1, c.u2, c.u3);
        int cv = v_to_cv[v_idx225(c.v1, c.v2, c.v3)];
        q_by_u[uid].push_back({static_cast<uint8_t>(sl), c.F_C, static_cast<uint8_t>(cv), c.cnt});
    }

    struct ActiveW3 {
        const W3Group* wg;
        std::vector<std::tuple<uint8_t, uint8_t, uint8_t, i64>> terms;  // (cv, vC, vO, mult)
    };
    std::vector<ActiveW3> act_w3;
    act_w3.reserve(wgroups.size());
    for (const auto& wg : wgroups) {
        ActiveW3 aw;
        aw.wg = &wg;
        for (const auto& tm : wg.terms) {
            int cv = v_to_cv[tm.vid];
            if (cv < 0) continue;
            uint8_t vC = tm.a2;
            uint8_t vO = static_cast<uint8_t>(tm.a1 + tm.a3);
            aw.terms.push_back({static_cast<uint8_t>(cv), vC, vO, tm.mult});
        }
        if (!aw.terms.empty()) act_w3.push_back(std::move(aw));
    }
    if (act_w3.empty()) return out;

    const int np_max = 8 - fixp;
    const int wP_tot = wp + fixp;
    const int bP_tot = bp + fixp;
    static constexpr int R_DIM = 33 * 33;
    static constexpr int BKEY_DIM = 19 * 19 * 64;  // (BC_p * 19 + BO_p) * 64 + E_final

    s512 tot_no_ma, tot_fail;
    if (prof) {
        auto pt1 = std::chrono::steady_clock::now();
        G_S2PROF.t_setup += std::chrono::duration<double>(pt1 - pt0).count();
    }

    if (T == 2) {
        // Dedicated --b2 off ultra-fast path: u == (0,0,0) ONLY, 2-step bishop contraction + H1_fail!
        const auto& ql0 = q_by_u[0];
        if (ql0.empty()) return out;

        std::vector<int> fc_map(33, -1);
        std::vector<int> fc_list;
        for (const auto& q : ql0) {
            if (fc_map[q.F_C] < 0) {
                fc_map[q.F_C] = static_cast<int>(fc_list.size());
                fc_list.push_back(q.F_C);
            }
        }
        const int n_fc = static_cast<int>(fc_list.size());
        std::vector<u128> Q_no(static_cast<size_t>(n_fc) * n_mo_cap * n_cv, 0);
        std::vector<u128> Q_fail;
        if (slice_ma) Q_fail.assign(static_cast<size_t>(n_fc) * n_fc_cap * n_cv, 0);

        for (const auto& q : ql0) {
            int rp = fc_map[q.F_C];
            int opp = slot_om[q.slot].first;
            int mk = slot_om[q.slot].second;
            for (int mo = 0; mo <= opp; ++mo) {
                size_t idx = (static_cast<size_t>(rp) * n_mo_cap + mo) * n_cv + q.cv;
                Q_no[idx] = safe_add_u128(Q_no[idx], q.cnt);
            }
            if (slice_ma && mk >= 1) {
                for (int mo = 0; mo <= opp; ++mo) {
                    for (int cc = 0; cc < mk; ++cc) {
                        size_t idx = (static_cast<size_t>(rp) * n_fc_cap + (mo * max_minK_Q + cc)) * n_cv + q.cv;
                        Q_fail[idx] = safe_add_u128(Q_fail[idx], q.cnt);
                    }
                }
            }
        }

        std::vector<std::vector<int>> fc_by_cv(n_cv);
        for (int rp = 0; rp < n_fc; ++rp) {
            for (int cv = 0; cv < n_cv; ++cv) {
                if (Q_no[(static_cast<size_t>(rp) * n_mo_cap + 0) * n_cv + cv] != 0) fc_by_cv[cv].push_back(rp);
            }
        }

        // Deduplicated flat_b over (b_Tot, B_prom, bBc_p, bBo)
        static constexpr int FB_DIM = 17 * 9 * 10 * 10;
        static std::vector<int> g_fb_pos(FB_DIM, -1);
        std::vector<int> dirty_fb;
        struct FlatB { int b_Tot, B_prom, bBc_p, bBo; u128 mult_b; };
        std::vector<FlatB> flat_b;
        for (const auto& bg : bgroups) {
            if (bg.terms_T[2].empty()) continue;
            HARD_CHECK(bg.terms_T[2].size() == 1 && bg.terms_T[2][0].vid == 0 && bg.terms_T[2][0].mult > 0,
                       "T==2 bg must have single positive u=0 term");
            u64 bm = static_cast<u64>(bg.terms_T[2][0].mult);
            int max_bBo = std::min(9, std::min(16 - bg.b_noO, 1 + (np_max - bp - bg.B_prom_noO)));
            for (int bBo = 0; bBo <= max_bBo; ++bBo) {
                int B_prom = bg.B_prom_noO + std::max(bBo - 1, 0);
                if (bp + B_prom > np_max) break;
                int b_Tot = bg.b_noO + bBo;
                if (b_Tot > 16) break;
                int fk = ((b_Tot * 9 + B_prom) * 10 + bg.bBc_p) * 10 + bBo;
                int pos = g_fb_pos[fk];
                u128 mb = safe_mul_u128(bm, FACT[9] / FACT[bBo]);
                if (pos < 0) {
                    g_fb_pos[fk] = static_cast<int>(flat_b.size());
                    dirty_fb.push_back(fk);
                    flat_b.push_back({b_Tot, B_prom, bg.bBc_p, bBo, mb});
                } else {
                    flat_b[pos].mult_b = safe_add_u128(flat_b[pos].mult_b, mb);
                }
            }
        }
        for (int fk : dirty_fb) g_fb_pos[fk] = -1;

        static std::vector<int> g_bkey_id(BKEY_DIM, -1);
        std::vector<int> dirty_bkeys;
        struct BKeyInfo { uint8_t BC_p, BO_p, E_final; u64 no_mask; u64 fail_mask; };
        std::vector<BKeyInfo> bk_list;
        std::vector<u128> bval_no;
        std::vector<u128> bval_fail;

        std::vector<int> s_map(R_DIM, -1);
        std::vector<std::pair<int, int>> s_list;
        std::vector<i256> H2_no, H2_fail;

        for (const auto& aw : act_w3) {
            const W3Group& wg = *aw.wg;
            int max_bWo = std::min(9, std::min(16 - wg.w_noO, 1 + (np_max - wp - wg.W_prom_noO)));

            dirty_bkeys.clear();
            bk_list.clear();
            bval_no.clear();
            if (slice_ma) bval_fail.clear();
            u64 need_no = 0ULL, need_fail = 0ULL;
            int max_BC = 0, max_BO = 0;

            for (int bWo = 0; bWo <= max_bWo; ++bWo) {
                int W_prom = wg.W_prom_noO + std::max(bWo - 1, 0);
                if (wp + W_prom > np_max) break;
                int w_Tot = wg.w_noO + bWo;
                if (w_Tot > 16) break;
                u64 w9 = FACT[9] / FACT[bWo];
                int w_np_rem = w_Tot - 1 - wp - fixp - fixwr - ko - kd;
                for (const auto& fb : flat_b) {
                    int c = 32 - w_Tot - fb.b_Tot;
                    if (c < 0) continue;
                    if ((8 - bP_tot - fb.B_prom) + c - W_prom < 0) continue;
                    if ((8 - wP_tot - W_prom) + c - fb.B_prom < 0) continue;
                    int minopp = std::max(0, (wP_tot + W_prom) + (bP_tot + fb.B_prom) - 8 - c);
                    if (minopp > max_opp_Q) continue;
                    int b_np_rem = fb.b_Tot - 1 - bp - fixp - fixbr;
                    int E_final = F - w_np_rem - b_np_rem;
                    if (E_final < 0) continue;
                    int BC_p = same_col ? (wg.bWc_p + fb.bBc_p) : (wg.bWc_p + fb.bBo);
                    int BO_p = same_col ? (bWo + fb.bBo) : (bWo + fb.bBc_p);
                    if (BC_p > 18 || BO_p > 18) continue;

                    int bk = (BC_p * 19 + BO_p) * 64 + E_final;
                    int id = g_bkey_id[bk];
                    if (id < 0) {
                        id = static_cast<int>(bk_list.size());
                        g_bkey_id[bk] = id;
                        dirty_bkeys.push_back(bk);
                        bk_list.push_back({static_cast<uint8_t>(BC_p), static_cast<uint8_t>(BO_p),
                                           static_cast<uint8_t>(E_final), 0ULL, 0ULL});
                        bval_no.resize(static_cast<size_t>(id + 1) * n_mo_cap, 0);
                        if (slice_ma) bval_fail.resize(static_cast<size_t>(id + 1) * n_fc_cap, 0);
                        if (BC_p > max_BC) max_BC = BC_p;
                        if (BO_p > max_BO) max_BO = BO_p;
                    }
                    u128 wmult = safe_mul_u128(fb.mult_b, w9);
                    bval_no[static_cast<size_t>(id) * n_mo_cap + minopp] =
                        safe_add_u128(bval_no[static_cast<size_t>(id) * n_mo_cap + minopp], wmult);
                    bk_list[id].no_mask |= (1ULL << minopp);
                    need_no |= (1ULL << minopp);
                    if (slice_ma && c < max_minK_Q) {
                        int fc = minopp * max_minK_Q + c;
                        bval_fail[static_cast<size_t>(id) * n_fc_cap + fc] =
                            safe_add_u128(bval_fail[static_cast<size_t>(id) * n_fc_cap + fc], wmult);
                        bk_list[id].fail_mask |= (1ULL << fc);
                        need_fail |= (1ULL << fc);
                    }
                }
            }
            for (int bk : dirty_bkeys) g_bkey_id[bk] = -1;
            if (bk_list.empty()) continue;

            s_list.clear();
            int stot_map[65];
            std::memset(stot_map, -1, sizeof(stot_map));
            std::vector<int> stot_list;
            for (const auto& [cv, vC, vO, wm] : aw.terms) {
                for (int rp : fc_by_cv[cv]) {
                    int sC = fc_list[rp] - vC;
                    int sO = (F - fc_list[rp]) - vO;
                    if (sC < 0 || sO < 0) continue;
                    int sid = sC * 33 + sO;
                    if (s_map[sid] < 0) {
                        s_map[sid] = static_cast<int>(s_list.size());
                        s_list.push_back({sC, sO});
                        int st = sC + sO;
                        if (stot_map[st] < 0) {
                            stot_map[st] = static_cast<int>(stot_list.size());
                            stot_list.push_back(st);
                        }
                    }
                }
            }
            const int n_s = static_cast<int>(s_list.size());
            const int n_st = static_cast<int>(stot_list.size());
            if (n_s == 0) continue;

            int no_list[9], no_pos[9], n_no = 0;
            for (u64 mm = need_no; mm; mm &= mm - 1) {
                int mo = __builtin_ctzll(mm);
                no_pos[mo] = n_no;
                no_list[n_no++] = mo;
            }
            int fail_list[54], fail_pos[54], n_fail = 0;
            if (need_fail) {
                for (u64 mm = need_fail; mm; mm &= mm - 1) {
                    int fc = __builtin_ctzll(mm);
                    fail_pos[fc] = n_fail;
                    fail_list[n_fail++] = fc;
                }
            }

            H2_no.assign(static_cast<size_t>(n_s) * n_no, i256());
            if (n_fail > 0) {
                H2_fail.assign(static_cast<size_t>(n_s) * n_fail, i256());
            }
            for (const auto& [cv, vC, vO, wm] : aw.terms) {
                for (int rp : fc_by_cv[cv]) {
                    int sC = fc_list[rp] - vC;
                    int sO = (F - fc_list[rp]) - vO;
                    if (sC < 0 || sO < 0) continue;
                    int sp = s_map[sC * 33 + sO];
                    i256* dno = &H2_no[static_cast<size_t>(sp) * n_no];
                    for (int k = 0; k < n_no; ++k) {
                        u128 qv = Q_no[(static_cast<size_t>(rp) * n_mo_cap + no_list[k]) * n_cv + cv];
                        if (qv != 0) dno[k].add_mul_u128_i64(qv, wm);
                    }
                    if (n_fail > 0) {
                        i256* dfa = &H2_fail[static_cast<size_t>(sp) * n_fail];
                        for (int k = 0; k < n_fail; ++k) {
                            u128 qv = Q_fail[(static_cast<size_t>(rp) * n_fc_cap + fail_list[k]) * n_cv + cv];
                            if (qv != 0) dfa[k].add_mul_u128_i64(qv, wm);
                        }
                    }
                }
            }
            for (const auto& ss : s_list) s_map[ss.first * 33 + ss.second] = -1;

            const int dBC = max_BC + 1, dBO = max_BO + 1;
            std::vector<u512> U1_no(static_cast<size_t>(n_st) * dBC * dBO * n_no);
            std::vector<u512> U1_fail;
            if (n_fail > 0) U1_fail.resize(static_cast<size_t>(n_st) * dBC * dBO * n_fail);

            for (size_t id = 0; id < bk_list.size(); ++id) {
                int BC_p = bk_list[id].BC_p, BO_p = bk_list[id].BO_p, E_final = bk_list[id].E_final;
                for (int sti = 0; sti < n_st; ++sti) {
                    int Mp = stot_list[sti] - BC_p - BO_p;
                    if (Mp < E_final) continue;
                    int nonB = Mp - E_final;
                    HARD_CHECK(nonB >= 0 && nonB <= 34, "T2 nonB oob");
                    const u256& ff = FALL_FACT[Mp][nonB];
                    size_t base_no = ((static_cast<size_t>(sti) * dBC + BC_p) * dBO + BO_p) * n_no;
                    for (u64 mm = bk_list[id].no_mask; mm; mm &= mm - 1) {
                        int mo = __builtin_ctzll(mm);
                        u128 wm = bval_no[id * n_mo_cap + mo];
                        U1_no[base_no + no_pos[mo]].add_inplace(u512::mul_u256(u256::from_u128(wm), ff));
                    }
                    if (bk_list[id].fail_mask) {
                        size_t base_fa = ((static_cast<size_t>(sti) * dBC + BC_p) * dBO + BO_p) * n_fail;
                        for (u64 mm = bk_list[id].fail_mask; mm; mm &= mm - 1) {
                            int fc = __builtin_ctzll(mm);
                            u128 wm = bval_fail[id * n_fc_cap + fc];
                            U1_fail[base_fa + fail_pos[fc]].add_inplace(u512::mul_u256(u256::from_u128(wm), ff));
                        }
                    }
                }
            }

            std::vector<std::vector<int>> sp_by_st(n_st);
            for (int sp = 0; sp < n_s; ++sp) {
                int sti = stot_map[s_list[sp].first + s_list[sp].second];
                sp_by_st[sti].push_back(sp);
            }

            for (int sti = 0; sti < n_st; ++sti) {
                for (int sp : sp_by_st[sti]) {
                    int sC = s_list[sp].first, sO = s_list[sp].second;
                    int bc_hi = std::min(max_BC, sC);
                    int bo_hi = std::min(max_BO, sO);
                    for (int k = 0; k < n_no; ++k) {
                        const i256& hi = H2_no[static_cast<size_t>(sp) * n_no + k];
                        if (hi.is_zero()) continue;
                        s256 hv = hi.to_s256();
                        u512 phi;
                        for (int BC_p = 0; BC_p <= bc_hi; ++BC_p) {
                            u512 inner;
                            for (int BO_p = 0; BO_p <= bo_hi; ++BO_p) {
                                const u512& u1v = U1_no[((static_cast<size_t>(sti) * dBC + BC_p) * dBO + BO_p) * n_no + k];
                                if (!u1v.is_zero()) inner.add_inplace(u512::mul_u512_u256(u1v, FALL_FACT[sO][BO_p]));
                            }
                            if (!inner.is_zero()) phi.add_inplace(u512::mul_u512_u256(inner, FALL_FACT[sC][BC_p]));
                        }
                        if (!phi.is_zero()) tot_no_ma.add_signed(hv.neg, u512::mul_u512_u256(phi, hv.mag));
                    }
                    if (n_fail > 0) {
                        for (int k = 0; k < n_fail; ++k) {
                            const i256& hi = H2_fail[static_cast<size_t>(sp) * n_fail + k];
                            if (hi.is_zero()) continue;
                            s256 hv = hi.to_s256();
                            u512 phi;
                            for (int BC_p = 0; BC_p <= bc_hi; ++BC_p) {
                                u512 inner;
                                for (int BO_p = 0; BO_p <= bo_hi; ++BO_p) {
                                    const u512& u1v = U1_fail[((static_cast<size_t>(sti) * dBC + BC_p) * dBO + BO_p) * n_fail + k];
                                    if (!u1v.is_zero()) inner.add_inplace(u512::mul_u512_u256(u1v, FALL_FACT[sO][BO_p]));
                                }
                                if (!inner.is_zero()) phi.add_inplace(u512::mul_u512_u256(inner, FALL_FACT[sC][BC_p]));
                            }
                            if (!phi.is_zero()) tot_fail.add_signed(hv.neg, u512::mul_u512_u256(phi, hv.mag));
                        }
                    }
                }
            }
        }
    } else {
        // General T in {0, 1} (--b2 on) v4:
        //   Branchless i256/i384 + L1-cache H1_cv layout + H1_fail Mode A + O(1) flat bops!
        std::vector<int> r_map(R_DIM, -1);
        std::vector<std::pair<int, int>> r_list;
        std::vector<i256> H1_b, H1_no, H1_fail;

        std::vector<int> s_map_bg(R_DIM, -1);
        std::vector<std::pair<int, int>> s_list_bg;

        static std::vector<int> g_bkey_slice(BKEY_DIM, -1);
        std::vector<int> dirty_slice_bkeys;
        struct BTriple { uint8_t BC_p, BO_p, E_final; };
        std::vector<BTriple> slice_b_list;

        std::vector<int> s_map_slice(R_DIM, -1);
        std::vector<std::pair<int, int>> slice_s_list;

        for (const auto& c : cells) {
            if (c.cnt == 0) continue;
            int vC = c.v2, vO = c.v1 + c.v3;
            int uC = same_col ? c.u2 : (c.u1 + c.u3);
            int uO = same_col ? (c.u1 + c.u3) : c.u2;
            int sC = static_cast<int>(c.F_C) - vC - uC;
            int sO = (F - static_cast<int>(c.F_C)) - vO - uO;
            if (sC < 0 || sO < 0 || sC > 32 || sO > 32) continue;
            int sid = sC * 33 + sO;
            if (s_map_slice[sid] < 0) {
                s_map_slice[sid] = static_cast<int>(slice_s_list.size());
                slice_s_list.push_back({sC, sO});
            }
        }
        const int n_s_slice = static_cast<int>(slice_s_list.size());
        if (n_s_slice == 0) return out;

        std::vector<i384> T_slice_no, T_slice_fail;
        std::vector<uint8_t> slice_has_fail;
        T_slice_no.reserve(static_cast<size_t>(2048) * n_s_slice);
        if (slice_ma) T_slice_fail.reserve(static_cast<size_t>(2048) * n_s_slice);

        static std::vector<int> g_bkey_bg(BKEY_DIM, -1);
        static std::vector<int> g_bop_no_pos(4096 * 9, -1);
        static std::vector<int> g_bop_fail_pos(4096 * 54, -1);
        std::vector<int> dirty_bg_bkeys;
        std::vector<int> bg_to_slice_b;
        std::vector<uint8_t> bg_has_fail;
        std::vector<i384> T_bg_no, T_bg_fail;

        std::vector<i256> H2_no, H2_fail;
        std::vector<std::vector<int>> cv_sp(n_cv);
        std::vector<std::vector<i256>> H1_cv_no(n_cv), H1_cv_fail(n_cv);

        struct BopFast { int bg_bid; uint8_t idx; u64 o9; };
        std::vector<BopFast> bops_no, bops_fail;
        bops_no.reserve(128);
        bops_fail.reserve(128);

        for (const auto& bg : bgroups) {
            bool any_u = false;
            for (const auto& tm : bg.terms_T[T]) {
                if (!q_by_u[tm.vid].empty()) { any_u = true; break; }
            }
            if (!any_u) continue;
            if (prof) G_S2PROF.n_bg++;

            auto th0 = prof ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};

            // Step 1: Build H1_b[r_pos, slot, cv] in branchless i256
            r_list.clear();
            for (const auto& tm : bg.terms_T[T]) {
                const auto& ql = q_by_u[tm.vid];
                if (ql.empty()) continue;
                int uC = same_col ? tm.a2 : (tm.a1 + tm.a3);
                int uO = same_col ? (tm.a1 + tm.a3) : tm.a2;
                for (const auto& q : ql) {
                    int rC = static_cast<int>(q.F_C) - uC;
                    int rO = (F - static_cast<int>(q.F_C)) - uO;
                    if (rC < 0 || rO < 0 || rC > 32 || rO > 32) continue;
                    int rid = rC * 33 + rO;
                    if (r_map[rid] < 0) {
                        r_map[rid] = static_cast<int>(r_list.size());
                        r_list.push_back({rC, rO});
                    }
                }
            }
            const int n_r = static_cast<int>(r_list.size());
            if (n_r == 0) continue;

            H1_b.assign(static_cast<size_t>(n_r) * n_slots * n_cv, i256());
            for (const auto& tm : bg.terms_T[T]) {
                const auto& ql = q_by_u[tm.vid];
                if (ql.empty()) continue;
                int uC = same_col ? tm.a2 : (tm.a1 + tm.a3);
                int uO = same_col ? (tm.a1 + tm.a3) : tm.a2;
                i64 bm = tm.mult;
                for (const auto& q : ql) {
                    int rC = static_cast<int>(q.F_C) - uC;
                    int rO = (F - static_cast<int>(q.F_C)) - uO;
                    if (rC < 0 || rO < 0 || rC > 32 || rO > 32) continue;
                    int rp = r_map[rC * 33 + rO];
                    H1_b[(static_cast<size_t>(rp) * n_slots + q.slot) * n_cv + q.cv].add_mul_u128_i64(q.cnt, bm);
                }
            }
            for (const auto& rr : r_list) r_map[rr.first * 33 + rr.second] = -1;

            // Step 1.5: Prefix-sum H1_b -> H1_no & H1_fail, and pack contiguous L1-cache H1_cv!
            H1_no.assign(static_cast<size_t>(n_r) * n_mo_cap * n_cv, i256());
            if (slice_ma) {
                H1_fail.assign(static_cast<size_t>(n_r) * n_fc_cap * n_cv, i256());
            }
            std::vector<std::vector<int>> rpos_by_cv(n_cv);

            s_list_bg.clear();
            std::vector<int> bg_s_to_slice;
            for (int rp = 0; rp < n_r; ++rp) {
                for (int cv = 0; cv < n_cv; ++cv) {
                    bool any_nz = false;
                    for (int sl = 0; sl < n_slots; ++sl) {
                        const i256& hv = H1_b[(static_cast<size_t>(rp) * n_slots + sl) * n_cv + cv];
                        if (hv.is_zero()) continue;
                        any_nz = true;
                        int opp = slot_om[sl].first;
                        H1_no[(static_cast<size_t>(rp) * n_mo_cap + opp) * n_cv + cv].add_inplace(hv);
                        if (slice_ma) {
                            int mk = slot_om[sl].second;
                            if (mk >= 1) {
                                H1_fail[(static_cast<size_t>(rp) * n_fc_cap + (opp * max_minK_Q + (mk - 1))) * n_cv + cv].add_inplace(hv);
                            }
                        }
                    }
                    if (!any_nz) continue;
                    rpos_by_cv[cv].push_back(rp);
                    int v1, v2, v3, vid;
                    std::tie(v1, v2, v3, vid) = cv_info[cv];
                    int sC = r_list[rp].first - v2;
                    int sO = r_list[rp].second - (v1 + v3);
                    if (sC >= 0 && sO >= 0 && sC <= 32 && sO <= 32) {
                        int sid = sC * 33 + sO;
                        if (s_map_bg[sid] < 0) {
                            HARD_CHECK(s_map_slice[sid] >= 0, "bg (sC,sO) missing from slice_s_list");
                            s_map_bg[sid] = static_cast<int>(s_list_bg.size());
                            s_list_bg.push_back({sC, sO});
                            bg_s_to_slice.push_back(s_map_slice[sid]);
                        }
                    }
                    for (int mo = max_opp_Q - 1; mo >= 0; --mo) {
                        H1_no[(static_cast<size_t>(rp) * n_mo_cap + mo) * n_cv + cv].add_inplace(
                            H1_no[(static_cast<size_t>(rp) * n_mo_cap + (mo + 1)) * n_cv + cv]);
                    }
                    if (slice_ma) {
                        for (int opp = 0; opp <= max_opp_Q; ++opp)
                            for (int cc = max_minK_Q - 2; cc >= 0; --cc)
                                H1_fail[(static_cast<size_t>(rp) * n_fc_cap + (opp * max_minK_Q + cc)) * n_cv + cv].add_inplace(
                                    H1_fail[(static_cast<size_t>(rp) * n_fc_cap + (opp * max_minK_Q + cc + 1)) * n_cv + cv]);
                        for (int mo = max_opp_Q - 1; mo >= 0; --mo)
                            for (int cc = 0; cc < max_minK_Q; ++cc)
                                H1_fail[(static_cast<size_t>(rp) * n_fc_cap + (mo * max_minK_Q + cc)) * n_cv + cv].add_inplace(
                                    H1_fail[(static_cast<size_t>(rp) * n_fc_cap + ((mo + 1) * max_minK_Q + cc)) * n_cv + cv]);
                    }
                }
            }
            const int n_s_bg = static_cast<int>(s_list_bg.size());
            if (n_s_bg == 0) continue;

            // Pack H1_cv_no[cv][mo * len + j] and H1_cv_fail[cv][fc * len + j] contiguously for L1 cache!
            for (int cv = 0; cv < n_cv; ++cv) {
                cv_sp[cv].clear();
                std::vector<int> valid_rp;
                int v1, v2, v3, vid;
                std::tie(v1, v2, v3, vid) = cv_info[cv];
                for (int rp : rpos_by_cv[cv]) {
                    int sC = r_list[rp].first - v2;
                    int sO = r_list[rp].second - (v1 + v3);
                    if (sC >= 0 && sO >= 0 && sC <= 32 && sO <= 32) {
                        valid_rp.push_back(rp);
                        cv_sp[cv].push_back(s_map_bg[sC * 33 + sO]);
                    }
                }
                const size_t len = valid_rp.size();
                H1_cv_no[cv].resize(static_cast<size_t>(n_mo_cap) * len);
                for (int mo = 0; mo < n_mo_cap; ++mo) {
                    i256* dst = &H1_cv_no[cv][static_cast<size_t>(mo) * len];
                    for (size_t j = 0; j < len; ++j) {
                        const i256& v = H1_no[(static_cast<size_t>(valid_rp[j]) * n_mo_cap + mo) * n_cv + cv];
                        v.check_headroom();
                        dst[j] = v;
                    }
                }
                if (slice_ma) {
                    H1_cv_fail[cv].resize(static_cast<size_t>(n_fc_cap) * len);
                    for (int fc = 0; fc < n_fc_cap; ++fc) {
                        i256* dst = &H1_cv_fail[cv][static_cast<size_t>(fc) * len];
                        for (size_t j = 0; j < len; ++j) {
                            const i256& v = H1_fail[(static_cast<size_t>(valid_rp[j]) * n_fc_cap + fc) * n_cv + cv];
                            v.check_headroom();
                            dst[j] = v;
                        }
                    }
                }
            }
            for (const auto& ss : s_list_bg) s_map_bg[ss.first * 33 + ss.second] = -1;

            if (prof) {
                auto th1 = std::chrono::steady_clock::now();
                G_S2PROF.t_h1 += std::chrono::duration<double>(th1 - th0).count();
            }

            const int max_bBo_lim = std::min(9, std::min(16 - bg.b_noO, 1 + (np_max - bp - bg.B_prom_noO)));
            dirty_bg_bkeys.clear();
            bg_to_slice_b.clear();
            bg_has_fail.clear();
            T_bg_no.clear();
            if (slice_ma) T_bg_fail.clear();

            for (const auto& aw : act_w3) {
                const W3Group& wg = *aw.wg;
                int max_bWo = std::min(9, std::min(16 - wg.w_noO, 1 + (np_max - wp - wg.W_prom_noO)));
                if (prof) G_S2PROF.n_bg_aw++;

                auto tb0 = prof ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
                bops_no.clear();
                bops_fail.clear();
                u64 need_no = 0ULL, need_fail = 0ULL;

                for (int bWo = 0; bWo <= max_bWo; ++bWo) {
                    int W_prom = wg.W_prom_noO + std::max(bWo - 1, 0);
                    if (wp + W_prom > np_max) break;
                    int w_Tot = wg.w_noO + bWo;
                    if (w_Tot > 16) break;
                    u64 w9 = FACT[9] / FACT[bWo];
                    int w_np_rem = w_Tot - 1 - wp - fixp - fixwr - ko - kd;
                    int max_bBo = std::min(max_bBo_lim, 32 - w_Tot - bg.b_noO);

                    for (int bBo = 0; bBo <= max_bBo; ++bBo) {
                        int B_prom = bg.B_prom_noO + std::max(bBo - 1, 0);
                        if (bp + B_prom > np_max) break;
                        int b_Tot = bg.b_noO + bBo;
                        int c = 32 - w_Tot - b_Tot;
                        if ((8 - bP_tot - B_prom) + c - W_prom < 0) continue;
                        if ((8 - wP_tot - W_prom) + c - B_prom < 0) continue;
                        int minopp = std::max(0, (wP_tot + W_prom) + (bP_tot + B_prom) - 8 - c);
                        if (minopp > max_opp_Q) continue;
                        int b_np_rem = b_Tot - 1 - bp - fixp - fixbr;
                        int E_final = F - w_np_rem - b_np_rem;
                        if (E_final < 0) continue;
                        int BC_p = same_col ? (wg.bWc_p + bg.bBc_p) : (wg.bWc_p + bBo);
                        int BO_p = same_col ? (bWo + bBo) : (bWo + bg.bBc_p);
                        if (BC_p > 18 || BO_p > 18) continue;

                        int bkey = (BC_p * 19 + BO_p) * 64 + E_final;
                        int bg_bid = g_bkey_bg[bkey];
                        if (bg_bid < 0) {
                            bg_bid = static_cast<int>(bg_to_slice_b.size());
                            g_bkey_bg[bkey] = bg_bid;
                            dirty_bg_bkeys.push_back(bkey);
                            int sl_bid = g_bkey_slice[bkey];
                            if (sl_bid < 0) {
                                sl_bid = static_cast<int>(slice_b_list.size());
                                g_bkey_slice[bkey] = sl_bid;
                                dirty_slice_bkeys.push_back(bkey);
                                slice_b_list.push_back({static_cast<uint8_t>(BC_p), static_cast<uint8_t>(BO_p),
                                                        static_cast<uint8_t>(E_final)});
                                slice_has_fail.push_back(0);
                                T_slice_no.resize(static_cast<size_t>(sl_bid + 1) * n_s_slice);
                                if (slice_ma) T_slice_fail.resize(static_cast<size_t>(sl_bid + 1) * n_s_slice);
                            }
                            bg_to_slice_b.push_back(sl_bid);
                            bg_has_fail.push_back(0);
                            T_bg_no.resize(static_cast<size_t>(bg_bid + 1) * n_s_bg);
                            if (slice_ma) T_bg_fail.resize(static_cast<size_t>(bg_bid + 1) * n_s_bg);
                            if (static_cast<size_t>(bg_bid + 1) * 9 > g_bop_no_pos.size()) {
                                g_bop_no_pos.resize(static_cast<size_t>(bg_bid + 256) * 9, -1);
                            }
                            if (slice_ma && static_cast<size_t>(bg_bid + 1) * 54 > g_bop_fail_pos.size()) {
                                g_bop_fail_pos.resize(static_cast<size_t>(bg_bid + 256) * 54, -1);
                            }
                        }

                        u64 o9 = safe_mul_u64(w9, FACT[9] / FACT[bBo]);
                        int nk = bg_bid * 9 + minopp;
                        int np = g_bop_no_pos[nk];
                        if (np < 0) {
                            g_bop_no_pos[nk] = static_cast<int>(bops_no.size());
                            bops_no.push_back({bg_bid, static_cast<uint8_t>(minopp), o9});
                            need_no |= (1ULL << minopp);
                        } else {
                            bops_no[np].o9 = safe_add_u64(bops_no[np].o9, o9);
                        }

                        if (slice_ma && c < max_minK_Q) {
                            int fc = minopp * max_minK_Q + c;
                            int fk = bg_bid * 54 + fc;
                            int fp = g_bop_fail_pos[fk];
                            if (fp < 0) {
                                g_bop_fail_pos[fk] = static_cast<int>(bops_fail.size());
                                bops_fail.push_back({bg_bid, static_cast<uint8_t>(fc), o9});
                                need_fail |= (1ULL << fc);
                                bg_has_fail[bg_bid] = 1;
                                slice_has_fail[bg_to_slice_b[bg_bid]] = 1;
                            } else {
                                bops_fail[fp].o9 = safe_add_u64(bops_fail[fp].o9, o9);
                            }
                        }
                    }
                }
                for (const auto& bt : bops_no) g_bop_no_pos[bt.bg_bid * 9 + bt.idx] = -1;
                for (const auto& bt : bops_fail) g_bop_fail_pos[bt.bg_bid * 54 + bt.idx] = -1;

                if (prof) {
                    auto tb1 = std::chrono::steady_clock::now();
                    G_S2PROF.t_bops += std::chrono::duration<double>(tb1 - tb0).count();
                    G_S2PROF.n_bops_no += bops_no.size();
                    G_S2PROF.n_bops_fail += bops_fail.size();
                }
                if (bops_no.empty()) continue;

                auto th2_0 = prof ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};

                int no_idx_list[9], n_no_idx = 0, no_pos[9];
                for (u64 mm = need_no; mm; mm &= mm - 1) {
                    int mo = __builtin_ctzll(mm);
                    no_pos[mo] = n_no_idx;
                    no_idx_list[n_no_idx++] = mo;
                }
                H2_no.assign(static_cast<size_t>(n_no_idx) * n_s_bg, i256());

                for (int k = 0; k < n_no_idx; ++k) {
                    int mo = no_idx_list[k];
                    i256* dst = &H2_no[static_cast<size_t>(k) * n_s_bg];
                    for (const auto& [cv, vC, vO, wm] : aw.terms) {
                        const auto& sp_v = cv_sp[cv];
                        const size_t len = sp_v.size();
                        if (len == 0) continue;
                        const i256* src = &H1_cv_no[cv][static_cast<size_t>(mo) * len];
                        if (wm > 0) {
                            u64 um = static_cast<u64>(wm);
                            for (size_t j = 0; j < len; ++j) dst[sp_v[j]].add_mul_pos(src[j], um);
                        } else {
                            u64 um = static_cast<u64>(-static_cast<i128>(wm));
                            for (size_t j = 0; j < len; ++j) dst[sp_v[j]].sub_mul_pos(src[j], um);
                        }
                    }
                    for (int sp = 0; sp < n_s_bg; ++sp) dst[sp].check_headroom();
                }

                int fail_idx_list[54], n_fail_idx = 0, fail_pos[54];
                if (need_fail) {
                    for (u64 mm = need_fail; mm; mm &= mm - 1) {
                        int fc = __builtin_ctzll(mm);
                        fail_pos[fc] = n_fail_idx;
                        fail_idx_list[n_fail_idx++] = fc;
                    }
                    H2_fail.assign(static_cast<size_t>(n_fail_idx) * n_s_bg, i256());
                    for (int k = 0; k < n_fail_idx; ++k) {
                        int fc = fail_idx_list[k];
                        i256* dst = &H2_fail[static_cast<size_t>(k) * n_s_bg];
                        for (const auto& [cv, vC, vO, wm] : aw.terms) {
                            const auto& sp_v = cv_sp[cv];
                            const size_t len = sp_v.size();
                            if (len == 0) continue;
                            const i256* src = &H1_cv_fail[cv][static_cast<size_t>(fc) * len];
                            if (wm > 0) {
                                u64 um = static_cast<u64>(wm);
                                for (size_t j = 0; j < len; ++j) dst[sp_v[j]].add_mul_pos(src[j], um);
                            } else {
                                u64 um = static_cast<u64>(-static_cast<i128>(wm));
                                for (size_t j = 0; j < len; ++j) dst[sp_v[j]].sub_mul_pos(src[j], um);
                            }
                        }
                        for (int sp = 0; sp < n_s_bg; ++sp) dst[sp].check_headroom();
                    }
                }

                auto tt0 = prof ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
                if (prof) G_S2PROF.t_h2 += std::chrono::duration<double>(tt0 - th2_0).count();

                // Pure branchless contiguous L2-cache streaming i384 accumulation!
                for (const auto& bt : bops_no) {
                    i384* dst = &T_bg_no[static_cast<size_t>(bt.bg_bid) * n_s_bg];
                    const i256* src = &H2_no[static_cast<size_t>(no_pos[bt.idx]) * n_s_bg];
                    u64 o9 = bt.o9;
                    for (int sp = 0; sp < n_s_bg; ++sp) {
                        dst[sp].add_mul_i256_u64(src[sp], o9);
                    }
                }
                if (!bops_fail.empty()) {
                    for (const auto& bt : bops_fail) {
                        i384* dst = &T_bg_fail[static_cast<size_t>(bt.bg_bid) * n_s_bg];
                        const i256* src = &H2_fail[static_cast<size_t>(fail_pos[bt.idx]) * n_s_bg];
                        u64 o9 = bt.o9;
                        for (int sp = 0; sp < n_s_bg; ++sp) {
                            dst[sp].add_mul_i256_u64(src[sp], o9);
                        }
                    }
                }
                if (prof) {
                    auto tt1 = std::chrono::steady_clock::now();
                    G_S2PROF.t_tbg += std::chrono::duration<double>(tt1 - tt0).count();
                }
            }

            auto tf0 = prof ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
            // Flush L2-cache branchless i384 T_bg -> slice-wide i384 T_slice!
            for (size_t bg_bid = 0; bg_bid < bg_to_slice_b.size(); ++bg_bid) {
                int sl_bid = bg_to_slice_b[bg_bid];
                i384* dst_no = &T_slice_no[static_cast<size_t>(sl_bid) * n_s_slice];
                const i384* src_no = &T_bg_no[bg_bid * n_s_bg];
                for (int sp = 0; sp < n_s_bg; ++sp) {
                    dst_no[bg_s_to_slice[sp]].add_inplace(src_no[sp]);
                }
                if (bg_has_fail[bg_bid]) {
                    i384* dst_fa = &T_slice_fail[static_cast<size_t>(sl_bid) * n_s_slice];
                    const i384* src_fa = &T_bg_fail[bg_bid * n_s_bg];
                    for (int sp = 0; sp < n_s_bg; ++sp) {
                        dst_fa[bg_s_to_slice[sp]].add_inplace(src_fa[sp]);
                    }
                }
            }
            for (int bk : dirty_bg_bkeys) g_bkey_bg[bk] = -1;
            if (prof) {
                auto tf1 = std::chrono::steady_clock::now();
                G_S2PROF.t_flush += std::chrono::duration<double>(tf1 - tf0).count();
            }
        }
        for (int bk : dirty_slice_bkeys) g_bkey_slice[bk] = -1;

        auto tfin0 = prof ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
        // Final Step (ONCE per slice!): multiply each active (sl_bid, sp) by P_fall!
        for (size_t sl_bid = 0; sl_bid < slice_b_list.size(); ++sl_bid) {
            int BC_p = slice_b_list[sl_bid].BC_p;
            int BO_p = slice_b_list[sl_bid].BO_p;
            int E_final = slice_b_list[sl_bid].E_final;
            const i384* row_no = &T_slice_no[sl_bid * n_s_slice];
            const i384* row_fa = slice_has_fail[sl_bid] ? &T_slice_fail[sl_bid * n_s_slice] : nullptr;
            for (int sp = 0; sp < n_s_slice; ++sp) {
                bool nz_no = !row_no[sp].is_zero();
                bool nz_fa = (row_fa != nullptr) && !row_fa[sp].is_zero();
                if (!nz_no && !nz_fa) continue;
                int sC = slice_s_list[sp].first, sO = slice_s_list[sp].second;
                if (sC < BC_p || sO < BO_p) continue;
                int Mp = sC + sO - BC_p - BO_p;
                if (Mp < E_final) continue;
                int nonB = Mp - E_final;
                HARD_CHECK(nonB >= 0 && nonB <= 34, "slice nonB oob");

                u256 pf = FALL_FACT[sC][BC_p];
                pf = u512::mul_u256(pf, FALL_FACT[sO][BO_p]).to_u256_exact();
                pf = u512::mul_u256(pf, FALL_FACT[Mp][nonB]).to_u256_exact();
                if (nz_no) tot_no_ma.add_mul_i384_u256(row_no[sp], pf);
                if (nz_fa) tot_fail.add_mul_i384_u256(row_fa[sp], pf);
            }
        }
        if (prof) {
            auto tfin1 = std::chrono::steady_clock::now();
            G_S2PROF.t_final += std::chrono::duration<double>(tfin1 - tfin0).count();
        }
    }

    auto finalize_s512 = [](s512 acc) -> u256 {
        HARD_CHECK(!acc.neg || acc.mag.is_zero(), "Stage 2 final scaled total < 0!");
        if (acc.mag.is_zero()) return u256(0);
        acc.mag.div_exact_u64(FACT[15]);
        acc.mag.div_exact_u64(FACT[15]);
        acc.mag.div_exact_u64(FACT[9]);
        acc.mag.div_exact_u64(FACT[9]);
        return acc.mag.to_u256_exact();
    };
    out.no_ma = finalize_s512(tot_no_ma);
    if (slice_ma) {
        s512 tot_with_ma = tot_no_ma;
        if (!tot_fail.is_zero()) tot_with_ma.add_signed(!tot_fail.neg, tot_fail.mag);
        out.with_ma = finalize_s512(tot_with_ma);
    } else {
        out.with_ma = out.no_ma;
    }
    return out;
}

// ==============================================================================
// Section 5: Subcase / EP / Two-King Geometry Setup (`SPEC_R3.md` Section 4)
// ==============================================================================

struct EpBranch {
    int bf = -1;
    int wf = -1;
    char branch = '-';  // 'L' or 'R'
    u64 extra_no_wpawn = 0ULL;
};

static std::vector<EpBranch> get_all_ep_branches() {
    std::vector<EpBranch> out;
    out.push_back({0, 1, 'R', 0ULL});
    for (int bf = 1; bf <= 6; ++bf) {
        out.push_back({bf, bf - 1, 'L', 0ULL});
        out.push_back({bf, bf + 1, 'R', 1ULL << sq_of(bf - 1, 4)});  // forbid 'P' on (bf-1, rank 5)
    }
    out.push_back({7, 6, 'L', 0ULL});
    return out;
}

struct TwoKingGeom {
    int wc = 0, bc = 0, fixp = 0;
    int fixwr = 0, fixbr = 0;
    EpBranch ep;
    int sk = 0, sK = 0;
    int ck = 0, cK = 0, same_col = 0;
    int k_fix = 0;
    bool valid = false;

    u64 fixed_occ = 0ULL;     // {sk, sK} U F_fix^W U F_fix^B U F_fix^emp
    u64 no_wpawn_mask = 0ULL; // Z_pawn(sk) U Branch-R (bf-1, 5)
    u64 bp_chk_mask = 0ULL;   // W_pawn(sK) \ fixed_occ
    u64 no_bpawn_mask = 0ULL; // if b2_on && k_fix==1 -> bp_chk_mask!

    uint8_t z_of[64] = {};    // 0..3 for Z_loc(sk)
    uint8_t w_of[64] = {};    // 0..3 for W_loc(sK)
    int F_C0 = 0, F_O0 = 0;   // free squares outside fixed_occ on colour c_k and 1-c_k

    // 8-ray data on case 000 (strictly truncated before sK!)
    int L_ray[8] = {};
    u64 ray_reach_mask = 0ULL;
};

static TwoKingGeom make_twoking_geom(int wc, int bc, int fixp, const EpBranch& ep, int sk, int sK, bool ray_on) {
    TwoKingGeom g;
    g.wc = wc; g.bc = bc; g.fixp = fixp;
    g.fixwr = (wc == 3) ? 2 : (wc > 0 ? 1 : 0);
    g.fixbr = (bc == 3) ? 2 : (bc > 0 ? 1 : 0);
    g.ep = ep;
    g.sk = sk; g.sK = sK;
    int fk = file_of(sk), rk = rank0_of(sk);
    int fK = file_of(sK), rK = rank0_of(sK);
    g.ck = is_light(fk, rk);
    g.cK = is_light(fK, rK);
    g.same_col = (g.ck == g.cK) ? 1 : 0;

    // 1. Fixed castling & EP squares (`SPEC_R3.md` Section 4.1)
    u64 f_fix_other = 0ULL;  // excluding sk, sK themselves unless forced
    if (wc & 1) f_fix_other |= (1ULL << sq_of(7, 0));  // h1 'R'
    if (wc & 2) f_fix_other |= (1ULL << sq_of(0, 0));  // a1 'R'
    if (bc & 1) f_fix_other |= (1ULL << sq_of(7, 7));  // h8 'r'
    if (bc & 2) f_fix_other |= (1ULL << sq_of(0, 7));  // a8 'r'
    if (fixp == 1) {
        f_fix_other |= (1ULL << sq_of(ep.wf, 4));
        f_fix_other |= (1ULL << sq_of(ep.bf, 4));
        f_fix_other |= (1ULL << sq_of(ep.bf, 5));
        f_fix_other |= (1ULL << sq_of(ep.bf, 6));
    }

    // Condition 1: Black king sk
    if (bc != 0) {
        if (sk != sq_of(4, 7)) return g;
    } else {
        if ((f_fix_other >> sk) & 1ULL) return g;
        if (wc != 0 && sk == sq_of(4, 0)) return g;
    }
    // Condition 2: White king sK
    if (wc != 0) {
        if (sK != sq_of(4, 0)) return g;
    } else {
        if ((f_fix_other >> sK) & 1ULL) return g;
        if (bc != 0 && sK == sq_of(4, 7)) return g;
    }
    // Condition 3: Non-adjacent kings (adjK)
    if (std::max(std::abs(fK - fk), std::abs(rK - rk)) < 2) return g;

    // Condition 4: No fixed White local attack on sk
    if ((wc & 1) && (sk == sq_of(6, 0) || sk == sq_of(7, 1))) return g;  // g1, h2
    if ((wc & 2) && (sk == sq_of(1, 0) || sk == sq_of(0, 1))) return g;  // b1, a2
    if (fixp == 1 && rk == 5 && std::abs(fk - ep.wf) == 1) return g;     // (wf +- 1, rank 6)

    g.valid = true;
    g.fixed_occ = f_fix_other | (1ULL << sk) | (1ULL << sK);

    // Fixed Black close-range attackers k_fix(sK) (`SPEC_R3.md` Section 4.2)
    g.k_fix = 0;
    if ((bc & 1) && (sK == sq_of(6, 7) || sK == sq_of(7, 6))) g.k_fix += 1;  // g8, h7
    if ((bc & 2) && (sK == sq_of(0, 6) || sK == sq_of(1, 7))) g.k_fix += 1;  // a7, b8
    if (fixp == 1 && rK == 3 && std::abs(fK - ep.bf) == 1) g.k_fix += 1;     // (bf +- 1, rank 4)
    HARD_CHECK(g.k_fix == 0 || g.k_fix == 1, "k_fix must be 0 or 1");

    // Local pawn attack masks
    g.no_wpawn_mask = (fixp == 1) ? ep.extra_no_wpawn : 0ULL;
    if (rk >= 2 && rk <= 7) {  // r0-1 in 1..6 (ranks 2..7)
        if (fk > 0) g.no_wpawn_mask |= (1ULL << sq_of(fk - 1, rk - 1));
        if (fk < 7) g.no_wpawn_mask |= (1ULL << sq_of(fk + 1, rk - 1));
    }
    g.bp_chk_mask = 0ULL;
    if (rK >= 0 && rK <= 5) {  // r0+1 in 1..6 (ranks 2..7)
        if (fK > 0) g.bp_chk_mask |= (1ULL << sq_of(fK - 1, rK + 1));
        if (fK < 7) g.bp_chk_mask |= (1ULL << sq_of(fK + 1, rK + 1));
    }
    g.bp_chk_mask &= ~g.fixed_occ;

    for (int s = 0; s < 64; ++s) {
        if ((g.fixed_occ >> s) & 1ULL) continue;
        int f = file_of(s), r = rank0_of(s);
        if (is_light(f, r) == g.ck) g.F_C0++;
        else g.F_O0++;

        int df = std::abs(f - fk), dr = std::abs(r - rk);
        if (df + dr == 1) g.z_of[s] = 1;
        else if (df == 1 && dr == 1) g.z_of[s] = 2;
        else if ((df == 1 && dr == 2) || (df == 2 && dr == 1)) g.z_of[s] = 3;

        df = std::abs(f - fK); dr = std::abs(r - rK);
        if (df + dr == 1) g.w_of[s] = 1;
        else if (df == 1 && dr == 1) g.w_of[s] = 2;
        else if ((df == 1 && dr == 2) || (df == 2 && dr == 1)) g.w_of[s] = 3;
    }

    if (ray_on) {
        HARD_CHECK(wc == 0 && bc == 0 && fixp == 0, "8-ray only defined on case 000");
        static constexpr int DF8[8] = {1, -1, 0, 0, 1, 1, -1, -1};
        static constexpr int DR8[8] = {0, 0, 1, -1, 1, -1, 1, -1};
        for (int dir = 0; dir < 8; ++dir) {
            int len = 0;
            for (int d = 1; d <= 7; ++d) {
                int nf = fk + d * DF8[dir], nr = rk + d * DR8[dir];
                if (nf < 0 || nf > 7 || nr < 0 || nr > 7) break;
                int ns = sq_of(nf, nr);
                if (ns == sK) break;  // strictly truncated before sK!
                len = d;
            }
            g.L_ray[dir] = (len >= 2) ? len : 0;
            if (g.L_ray[dir] >= 2) {
                for (int d = 1; d <= g.L_ray[dir]; ++d) {
                    g.ray_reach_mask |= (1ULL << sq_of(fk + d * DF8[dir], rk + d * DR8[dir]));
                }
            }
        }
    }
    return g;
}

// ==============================================================================
// Section 6: Exact File Transition Generator (Tiled Vectorized y-Evaluation!)
// ==============================================================================

struct TileYConfig {
    bool put_y_on_W = true;  // true: y on W, DP tracks Z; false: y on Z, DP tracks W
    bool is_occ[4] = {};     // is_occ[a] = true iff tracked zone A_a in dp_sqs is disjoint from Y in dp_sqs
    int A_dp_cnt[4] = {};    // count of A_a squares in dp_sqs (used when is_occ[a]==true)
    int d_y[4] = {};         // degree of y_1, y_2, y_3 in dp_sqs (0 when --b2 off)
    int D_y[4] = {1, 1, 1, 1};
    int N_pts = 1;           // D_y[1] * D_y[2] * D_y[3]
    u64 dp_sqs_mask = 0ULL;  // ranks 2..7 free U (ranks 1,8 free intersect ray_reach_mask)

    // Precomputed y-coordinates for every point p in 0..N_pts-1
    std::vector<std::array<int, 4>> y_at_pt;  // y_at_pt[p][b] = Y_GRID[j_b] (with [0] = 1)
};

static TileYConfig build_y_config(const TwoKingGeom& g, bool b2_on, bool ray_on, bool force_y_on_W_if_tie, int preferred_y_side = -1) {
    TileYConfig cfg;
    for (int s = 0; s < 64; ++s) {
        if ((g.fixed_occ >> s) & 1ULL) continue;
        int r0 = rank0_of(s);
        if ((r0 >= 1 && r0 <= 6) || (ray_on && ((g.ray_reach_mask >> s) & 1ULL))) {
            cfg.dp_sqs_mask |= (1ULL << s);
        }
    }

    if (!b2_on) {
        cfg.put_y_on_W = true;
        cfg.d_y[1] = cfg.d_y[2] = cfg.d_y[3] = 0;
        cfg.D_y[1] = cfg.D_y[2] = cfg.D_y[3] = 1;
        cfg.N_pts = 1;
        cfg.y_at_pt.push_back({1, 1, 1, 1});
        for (int a = 1; a <= 3; ++a) {
            cfg.is_occ[a] = true;
            cfg.A_dp_cnt[a] = 0;
        }
        for (int s = 0; s < 64; ++s) {
            if (!((cfg.dp_sqs_mask >> s) & 1ULL)) continue;
            if (g.z_of[s]) cfg.A_dp_cnt[g.z_of[s]]++;
        }
        return cfg;
    }

    int z_cnt[4] = {}, w_cnt[4] = {};
    bool z_ov[4] = {}, w_ov[4] = {};
    for (int s = 0; s < 64; ++s) {
        if (!((cfg.dp_sqs_mask >> s) & 1ULL)) continue;
        int zt = g.z_of[s], wt = g.w_of[s];
        if (zt) z_cnt[zt]++;
        if (wt) w_cnt[wt]++;
        if (zt && wt) { z_ov[zt] = true; w_ov[wt] = true; }
    }
    int pZ = (z_cnt[1] + 1) * (z_cnt[2] + 1) * (z_cnt[3] + 1);
    int pW = (w_cnt[1] + 1) * (w_cnt[2] + 1) * (w_cnt[3] + 1);
    // Estimate tracked DP state factor for each side (overlapping zones expand full (cnt+1), disjoint zones are sparse ~1+cnt/3)
    auto est_state = [](const int cnt[4], const bool ov[4]) -> double {
        double f = 1.0;
        for (int a = 1; a <= 3; ++a) f *= ov[a] ? (cnt[a] + 1.0) : (1.0 + 0.35 * cnt[a]);
        return f;
    };
    double cost_yW = static_cast<double>(pW) * est_state(z_cnt, z_ov);
    double cost_yZ = static_cast<double>(pZ) * est_state(w_cnt, w_ov);
    // Penalize large tracked state space (cache/RAM pressure!)
    if (est_state(w_cnt, w_ov) > 30.0) cost_yZ *= 2.0;
    if (est_state(z_cnt, z_ov) > 30.0) cost_yW *= 2.0;

    if (preferred_y_side == 1) cfg.put_y_on_W = true;
    else if (preferred_y_side == 0) cfg.put_y_on_W = false;
    else cfg.put_y_on_W = (cost_yW < cost_yZ) || (cost_yW == cost_yZ && (pW < pZ || (pW == pZ && force_y_on_W_if_tie)));

    const uint8_t* y_arr = cfg.put_y_on_W ? g.w_of : g.z_of;
    const uint8_t* a_arr = cfg.put_y_on_W ? g.z_of : g.w_of;

    for (int b = 1; b <= 3; ++b) {
        cfg.d_y[b] = cfg.put_y_on_W ? w_cnt[b] : z_cnt[b];
        cfg.D_y[b] = cfg.d_y[b] + 1;
        cfg.is_occ[b] = true;
        cfg.A_dp_cnt[b] = 0;
    }
    for (int s = 0; s < 64; ++s) {
        if (!((cfg.dp_sqs_mask >> s) & 1ULL)) continue;
        int at = a_arr[s], yt = y_arr[s];
        if (at) {
            cfg.A_dp_cnt[at]++;
            if (yt) cfg.is_occ[at] = false;
        }
    }
    cfg.N_pts = cfg.D_y[1] * cfg.D_y[2] * cfg.D_y[3];
    cfg.y_at_pt.resize(cfg.N_pts);
    for (int j1 = 0; j1 < cfg.D_y[1]; ++j1)
        for (int j2 = 0; j2 < cfg.D_y[2]; ++j2)
            for (int j3 = 0; j3 < cfg.D_y[3]; ++j3) {
                int p = (j1 * cfg.D_y[2] + j2) * cfg.D_y[3] + j3;
                cfg.y_at_pt[p] = {1, Y_GRID[j1], Y_GRID[j2], Y_GRID[j3]};
            }
    return cfg;
}

// One file transition carrying exact polynomial exponents (e1, e2, e3) in y_1, y_2, y_3!
// Evaluated weight at point p is: mult * y1^e1 * y2^e2 * y3^e3 (exact i64!)
struct PolyFileOpt {
    uint8_t dwp, dbp, dopp, dcp, role;
    uint8_t da1, da2, da3;
    uint8_t duC, duO;
    // Sparse polynomial sum of (e1, e2, e3) -> count, or directly evaluated for a tile!
    std::vector<std::tuple<uint8_t, uint8_t, uint8_t, uint32_t>> poly;
};

static std::vector<PolyFileOpt> build_poly_file_opts(
    const TwoKingGeom& g, const TileYConfig& cfg,
    int f, u64 ray_col_mask, bool b2_on, bool ma_on)
{
    const uint8_t* y_arr = cfg.put_y_on_W ? g.w_of : g.z_of;
    const uint8_t* a_arr = cfg.put_y_on_W ? g.z_of : g.w_of;

    const u64 no_bp_mask = (b2_on && g.k_fix == 1) ? g.bp_chk_mask : 0ULL;
    const bool track_cp = (b2_on && g.k_fix == 0 && g.bp_chk_mask != 0ULL);

    // Base contributions from ray_col_mask squares on file f (ranks 1..8)
    int base_duC = 0, base_duO = 0;
    int base_da[4] = {};
    for (int r0 = 0; r0 < 8; ++r0) {
        int s = sq_of(f, r0);
        if ((ray_col_mask >> s) & 1ULL) {
            HARD_CHECK(!((g.fixed_occ >> s) & 1ULL), "ray hit fixed_occ");
            if (is_light(f, r0) == g.ck) base_duC++;
            else base_duO++;
            int at = a_arr[s];
            if (at && cfg.is_occ[at]) base_da[at]++;
        }
    }

    // Collect squares on file f to enumerate
    // Ranks 1..6 (r0 = 1..6): always visited (for pawn col & Opp & Mode A!)
    // Ranks 0, 7 (r0 = 0, 7): visited ONLY if in dp_sqs_mask AND NOT in ray_col_mask!
    int ep_fixed_r0_w = (g.fixp == 1 && f == g.ep.wf) ? 4 : -1;
    int ep_fixed_r0_b = (g.fixp == 1 && f == g.ep.bf) ? 4 : -1;

    // Collect extra ray-touchable free rank-1/8 squares on file f
    int r18_sqs[2];
    int n_r18 = 0;
    for (int r0 : {0, 7}) {
        int s = sq_of(f, r0);
        if (((cfg.dp_sqs_mask >> s) & 1ULL) && !((ray_col_mask >> s) & 1ULL)) {
            r18_sqs[n_r18++] = s;
        }
    }

    std::map<u64, std::map<uint16_t, uint32_t>> grouped;
    char col_buf[6];

    auto rec_r18 = [&](auto&& self_r18, int idx, int da1, int da2, int da3, int e1, int e2, int e3,
                       u64 base_key) -> void {
        if (idx == n_r18) {
            u64 k = base_key | (static_cast<u64>(da1) << 24) | (static_cast<u64>(da2) << 28) |
                    (static_cast<u64>(da3) << 32);
            uint16_t ek = static_cast<uint16_t>((e1 * 9 + e2) * 9 + e3);
            grouped[k][ek]++;
            return;
        }
        int s = r18_sqs[idx];
        int yt = b2_on ? y_arr[s] : 0;
        int at = a_arr[s];
        // Choice 1: empty / in Y -> weight y_{yt}
        self_r18(self_r18, idx + 1, da1, da2, da3,
                 e1 + (yt == 1), e2 + (yt == 2), e3 + (yt == 3), base_key);
        // Choice 2: in A (only if at > 0 && !is_occ[at])
        if (at && !cfg.is_occ[at]) {
            self_r18(self_r18, idx + 1, da1 + (at == 1), da2 + (at == 2), da3 + (at == 3),
                     e1, e2, e3, base_key);
        }
    };

    auto rec_27 = [&](auto&& self, int r0, int clen, int dwp, int dbp, int dcp,
                      int da1, int da2, int da3, int duC, int duO, int e1, int e2, int e3) -> void {
        if (r0 == 7) {
            int dopp = 0;
            for (int i = 0; i + 1 < clen; ++i) {
                if (col_buf[i] == 'W' && col_buf[i + 1] == 'B') {
                    dopp = 1;
                    break;
                }
            }
            int role = ma_on ? classify_pawn_col_arr(col_buf, clen) : 0;
            u64 bk = static_cast<u64>(dwp) | (static_cast<u64>(dbp) << 4) |
                     (static_cast<u64>(dopp) << 8) | (static_cast<u64>(dcp) << 9) |
                     (static_cast<u64>(role) << 11) | (static_cast<u64>(duC) << 14) |
                     (static_cast<u64>(duO) << 19);
            rec_r18(rec_r18, 0, da1, da2, da3, e1, e2, e3, bk);
            return;
        }
        int s = sq_of(f, r0);
        if (r0 == ep_fixed_r0_w) {
            col_buf[clen] = 'W';
            self(self, r0 + 1, clen + 1, dwp, dbp, dcp, da1, da2, da3, duC, duO, e1, e2, e3);
            return;
        }
        if (r0 == ep_fixed_r0_b) {
            col_buf[clen] = 'B';
            self(self, r0 + 1, clen + 1, dwp, dbp, dcp, da1, da2, da3, duC, duO, e1, e2, e3);
            return;
        }
        if (((g.fixed_occ | ray_col_mask) >> s) & 1ULL) {
            self(self, r0 + 1, clen, dwp, dbp, dcp, da1, da2, da3, duC, duO, e1, e2, e3);
            return;
        }

        int yt = b2_on ? y_arr[s] : 0;
        int at = a_arr[s];
        int isC = (is_light(f, r0) == g.ck) ? 1 : 0;

        // 1. Empty or in Y -> weight y_{yt}
        self(self, r0 + 1, clen, dwp, dbp, dcp, da1, da2, da3, duC, duO,
             e1 + (yt == 1), e2 + (yt == 2), e3 + (yt == 3));

        // 2. In A (only when at > 0 and !is_occ[at])
        if (at && !cfg.is_occ[at]) {
            self(self, r0 + 1, clen, dwp, dbp, dcp,
                 da1 + (at == 1), da2 + (at == 2), da3 + (at == 3), duC, duO, e1, e2, e3);
        }

        // 3. White pawn 'P' (occupies square -> if is_occ[at], da[at] += 1!)
        int p_da1 = da1 + ((at == 1 && cfg.is_occ[1]) ? 1 : 0);
        int p_da2 = da2 + ((at == 2 && cfg.is_occ[2]) ? 1 : 0);
        int p_da3 = da3 + ((at == 3 && cfg.is_occ[3]) ? 1 : 0);
        if (!((g.no_wpawn_mask >> s) & 1ULL)) {
            col_buf[clen] = 'W';
            self(self, r0 + 1, clen + 1, dwp + 1, dbp, dcp,
                 p_da1, p_da2, p_da3, duC + isC, duO + (1 - isC), e1, e2, e3);
        }

        // 4. Black pawn 'p'
        if (!((no_bp_mask >> s) & 1ULL)) {
            int ndcp = dcp + ((track_cp && ((g.bp_chk_mask >> s) & 1ULL)) ? 1 : 0);
            if (ndcp <= 1) {
                col_buf[clen] = 'B';
                self(self, r0 + 1, clen + 1, dwp, dbp + 1, ndcp,
                     p_da1, p_da2, p_da3, duC + isC, duO + (1 - isC), e1, e2, e3);
            }
        }
    };

    rec_27(rec_27, 1, 0, 0, 0, 0, base_da[1], base_da[2], base_da[3], base_duC, base_duO, 0, 0, 0);

    std::vector<PolyFileOpt> out;
    out.reserve(grouped.size());
    for (const auto& kv : grouped) {
        u64 k = kv.first;
        PolyFileOpt op;
        op.dwp = static_cast<uint8_t>(k & 15u);
        op.dbp = static_cast<uint8_t>((k >> 4) & 15u);
        op.dopp = static_cast<uint8_t>((k >> 8) & 1u);
        op.dcp = static_cast<uint8_t>((k >> 9) & 3u);
        op.role = static_cast<uint8_t>((k >> 11) & 7u);
        op.duC = static_cast<uint8_t>((k >> 14) & 31u);
        op.duO = static_cast<uint8_t>((k >> 19) & 31u);
        op.da1 = static_cast<uint8_t>((k >> 24) & 15u);
        op.da2 = static_cast<uint8_t>((k >> 28) & 15u);
        op.da3 = static_cast<uint8_t>((k >> 32) & 15u);
        for (const auto& pk : kv.second) {
            int ek = pk.first;
            uint8_t e3 = static_cast<uint8_t>(ek % 9); ek /= 9;
            uint8_t e2 = static_cast<uint8_t>(ek % 9);
            uint8_t e1 = static_cast<uint8_t>(ek / 9);
            op.poly.push_back({e1, e2, e3, pk.second});
        }
        out.push_back(std::move(op));
    }
    return out;
}

static inline i64 ipow_small(int base, int exp) {
    i64 r = 1;
    for (int i = 0; i < exp; ++i) r *= base;
    return r;
}

// Evaluate PolyFileOpt on tile [p0, p0 + tile_len)
struct EvalOptTile {
    uint8_t dwp, dbp, dopp, dcp, role, da1, da2, da3, duC, duO;
    i64 w[16];  // up to B_TILE <= 16
    bool all_zero = true;
};

static std::vector<EvalOptTile> eval_opts_on_tile(
    const std::vector<PolyFileOpt>& opts, const TileYConfig& cfg, int p0, int tlen)
{
    std::vector<EvalOptTile> out;
    out.reserve(opts.size());
    for (const auto& op : opts) {
        EvalOptTile e;
        e.dwp = op.dwp; e.dbp = op.dbp; e.dopp = op.dopp; e.dcp = op.dcp;
        e.role = op.role; e.da1 = op.da1; e.da2 = op.da2; e.da3 = op.da3;
        e.duC = op.duC; e.duO = op.duO;
        bool az = true;
        for (int ti = 0; ti < tlen; ++ti) {
            const auto& yv = cfg.y_at_pt[p0 + ti];
            i128 s = 0;
            for (const auto& [e1, e2, e3, cnt] : op.poly) {
                i64 term = ipow_small(yv[1], e1) * ipow_small(yv[2], e2) * ipow_small(yv[3], e3);
                s += static_cast<i128>(term) * static_cast<i128>(cnt);
            }
            HARD_CHECK(s > -(static_cast<i128>(1) << 24) && s < (static_cast<i128>(1) << 24),
                       "file opt weight >= 2^24");
            e.w[ti] = static_cast<i64>(s);
            if (e.w[ti] != 0) az = false;
        }
        e.all_zero = az;
        if (!az) out.push_back(e);
    }
    return out;
}

// ==============================================================================
// Section 7: Fast Slab-Backed FlatMap for Tiled Vectorized DP States
// ==============================================================================

static inline u64 pack_dp_key(int wp, int bp, int opp, int cp, int a1, int a2, int a3, int uC, int uO) {
    return static_cast<u64>(wp) |
           (static_cast<u64>(bp) << 4) |
           (static_cast<u64>(opp) << 8) |
           (static_cast<u64>(cp) << 12) |
           (static_cast<u64>(a1) << 13) |
           (static_cast<u64>(a2) << 16) |
           (static_cast<u64>(a3) << 19) |
           (static_cast<u64>(uC) << 23) |
           (static_cast<u64>(uO) << 29);
}

static inline void unpack_dp_key(u64 k, int& wp, int& bp, int& opp, int& cp,
                                 int& a1, int& a2, int& a3, int& uC, int& uO) {
    wp  = static_cast<int>(k & 15u);
    bp  = static_cast<int>((k >> 4) & 15u);
    opp = static_cast<int>((k >> 8) & 15u);
    cp  = static_cast<int>((k >> 12) & 1u);
    a1  = static_cast<int>((k >> 13) & 7u);
    a2  = static_cast<int>((k >> 16) & 7u);
    a3  = static_cast<int>((k >> 19) & 15u);
    uC  = static_cast<int>((k >> 23) & 63u);
    uO  = static_cast<int>((k >> 29) & 63u);
}

struct VecSlabMap {
    static constexpr u64 EMPTY = UINT64_MAX;
    int stride = 1;  // number of i128 elements per key (= L_dfa * tlen)
    std::vector<u64> ht_keys;
    std::vector<uint32_t> ht_idx;
    std::vector<u64> keys;
    std::vector<i128> vals;
    size_t mask = 0;

    void reset(int new_stride, size_t init_cap = 4096) {
        stride = new_stride;
        size_t cap = 16;
        while (cap < init_cap) cap <<= 1;
        ht_keys.assign(cap, EMPTY);
        ht_idx.assign(cap, 0u);
        keys.clear();
        vals.clear();
        mask = cap - 1;
    }

    void clear_keep_cap(int new_stride) {
        stride = new_stride;
        std::fill(ht_keys.begin(), ht_keys.end(), EMPTY);
        keys.clear();
        vals.clear();
    }

    static inline size_t hash64(u64 x) {
        x ^= x >> 30;
        x *= 0xbf58476d1ce4e5b9ULL;
        x ^= x >> 27;
        x *= 0x94d049bb133111ebULL;
        x ^= x >> 31;
        return static_cast<size_t>(x);
    }

    void rehash(size_t new_cap) {
        ht_keys.assign(new_cap, EMPTY);
        ht_idx.assign(new_cap, 0u);
        mask = new_cap - 1;
        for (uint32_t i = 0; i < static_cast<uint32_t>(keys.size()); ++i) {
            size_t p = hash64(keys[i]) & mask;
            while (ht_keys[p] != EMPTY) p = (p + 1) & mask;
            ht_keys[p] = keys[i];
            ht_idx[p] = i;
        }
    }

    i128* get_or_insert(u64 k) {
        if ((keys.size() + 1) * 10 >= ht_keys.size() * 7) {
            rehash(ht_keys.empty() ? 4096 : ht_keys.size() * 2);
        }
        size_t p = hash64(k) & mask;
        while (ht_keys[p] != EMPTY) {
            if (ht_keys[p] == k) return &vals[static_cast<size_t>(ht_idx[p]) * stride];
            p = (p + 1) & mask;
        }
        uint32_t id = static_cast<uint32_t>(keys.size());
        ht_keys[p] = k;
        ht_idx[p] = id;
        keys.push_back(k);
        vals.resize(static_cast<size_t>(id + 1) * stride, 0);
        return &vals[static_cast<size_t>(id) * stride];
    }

    void free_mem() {
        std::vector<u64>().swap(ht_keys);
        std::vector<uint32_t>().swap(ht_idx);
        std::vector<u64>().swap(keys);
        std::vector<i128>().swap(vals);
        mask = 0;
    }

    size_t size() const { return keys.size(); }
};

static inline void check_i128_96(i128 x) {
    i64 hi = static_cast<i64>(x >> 64);
    HARD_CHECK(hi > -(1LL << 32) && hi < (1LL << 32), "i128 96-bit headroom exceeded");
}

// Advance one DP step (with role pre-collapse when ma_on == true) over tile of size tlen!
static void advance_tiled_step(
    const VecSlabMap& src,
    const std::vector<EvalOptTile>& opts,
    int step, bool ma_on, int np_max, int tlen,
    VecSlabMap& dst)
{
    if (src.size() == 0 || opts.empty()) return;
    const int L_cur = ma_on ? G_DFA.layer_sizes[step] : 1;
    const int L_nxt = ma_on ? G_DFA.layer_sizes[step + 1] : 1;
    HARD_CHECK(src.stride == L_cur * tlen, "src stride mismatch");
    HARD_CHECK(dst.stride == L_nxt * tlen, "dst stride mismatch");

    // Verify all src entries < 2^96 ONCE (guarantees zero i128 overflow with |op.w[t]| < 2^24!)
    for (i128 v : src.vals) check_i128_96(v);

    if (!ma_on) {
        for (size_t i = 0; i < src.size(); ++i) {
            const i128* sv = &src.vals[i * tlen];
            bool any_nz = false;
            for (int t = 0; t < tlen; ++t) if (sv[t] != 0) { any_nz = true; break; }
            if (!any_nz) continue;

            int wp, bp, opp, cp, a1, a2, a3, uC, uO;
            unpack_dp_key(src.keys[i], wp, bp, opp, cp, a1, a2, a3, uC, uO);

            for (const auto& op : opts) {
                int nwp = wp + op.dwp;
                int nbp = bp + op.dbp;
                int ncp = cp + op.dcp;
                if (nwp > np_max || nbp > np_max || ncp > 1) continue;
                u64 nk = pack_dp_key(nwp, nbp, opp + op.dopp, ncp,
                                     a1 + op.da1, a2 + op.da2, a3 + op.da3,
                                     uC + op.duC, uO + op.duO);
                i128* dv = dst.get_or_insert(nk);
                for (int t = 0; t < tlen; ++t) {
                    dv[t] += sv[t] * static_cast<i128>(op.w[t]);
                }
            }
        }
        for (i128 v : dst.vals) check_i128_96(v);
        return;
    }

    // Mode A ON: group options by role in 0..6 and pre-collapse DFA transitions!
    std::vector<const EvalOptTile*> by_role[7];
    for (const auto& op : opts) by_role[op.role].push_back(&op);
    const auto& tr = G_DFA.trans[step];

    int act_s[64];
    i128 r_sum[64][16];
    int r_ns[64];

    for (size_t i = 0; i < src.size(); ++i) {
        const i128* sbase = &src.vals[i * L_cur * tlen];
        int n_act = 0;
        for (int s = 0; s < L_cur; ++s) {
            const i128* sv = &sbase[s * tlen];
            bool nz = false;
            for (int t = 0; t < tlen; ++t) if (sv[t] != 0) { nz = true; break; }
            if (nz) act_s[n_act++] = s;
        }
        if (n_act == 0) continue;

        int wp, bp, opp, cp, a1, a2, a3, uC, uO;
        unpack_dp_key(src.keys[i], wp, bp, opp, cp, a1, a2, a3, uC, uO);

        for (int r = 0; r < 7; ++r) {
            const auto& ropts = by_role[r];
            if (ropts.empty()) continue;

            // Pre-collapse active DFA states for role r
            int n_r = 0;
            bool seen[64] = {};
            for (int ai = 0; ai < n_act; ++ai) {
                int s = act_s[ai];
                int ns = tr[s][r];
                const i128* sv = &sbase[s * tlen];
                if (!seen[ns]) {
                    seen[ns] = true;
                    r_ns[n_r++] = ns;
                    for (int t = 0; t < tlen; ++t) r_sum[ns][t] = sv[t];
                } else {
                    for (int t = 0; t < tlen; ++t) r_sum[ns][t] += sv[t];
                }
            }

            for (const EvalOptTile* op : ropts) {
                int nwp = wp + op->dwp;
                int nbp = bp + op->dbp;
                int ncp = cp + op->dcp;
                if (nwp > np_max || nbp > np_max || ncp > 1) continue;
                u64 nk = pack_dp_key(nwp, nbp, opp + op->dopp, ncp,
                                     a1 + op->da1, a2 + op->da2, a3 + op->da3,
                                     uC + op->duC, uO + op->duO);
                i128* dbase = dst.get_or_insert(nk);
                for (int j = 0; j < n_r; ++j) {
                    int ns = r_ns[j];
                    i128* dv = &dbase[ns * tlen];
                    const i128* rv = r_sum[ns];
                    for (int t = 0; t < tlen; ++t) {
                        dv[t] += rv[t] * static_cast<i128>(op->w[t]);
                    }
                }
            }
        }
    }
    for (i128 v : dst.vals) check_i128_96(v);
}

// ==============================================================================
// Section 8: Interpolation (Exact 3D Inverse Vandermonde + is_occ Binomial + Rank 1/8 Convolution)
// ==============================================================================

// Given P_grid[(wp,bp,opp,cp,minK,uC,uO,a1,a2,a3)] -> array of N_pts i128 values,
// interpolates exact non-negative QCells (with HARD_CHECK(rem==0 && q>=0)), applies is_occ
// binomial expansion and static rank-1/8 square convolutions, and appends into Q_buckets!
struct FlatU128Map {
    static constexpr u64 EMPTY = UINT64_MAX;
    std::vector<u64> ht_keys;
    std::vector<u128> ht_vals;
    size_t mask = 0;
    size_t count = 0;

    void init_cap(size_t cap) {
        size_t c = 16;
        while (c < cap) c <<= 1;
        ht_keys.assign(c, EMPTY);
        ht_vals.assign(c, 0);
        mask = c - 1;
        count = 0;
    }

    void rehash(size_t new_cap) {
        std::vector<u64> ok = std::move(ht_keys);
        std::vector<u128> ov = std::move(ht_vals);
        ht_keys.assign(new_cap, EMPTY);
        ht_vals.assign(new_cap, 0);
        mask = new_cap - 1;
        for (size_t i = 0; i < ok.size(); ++i) {
            if (ok[i] == EMPTY) continue;
            size_t p = VecSlabMap::hash64(ok[i]) & mask;
            while (ht_keys[p] != EMPTY) p = (p + 1) & mask;
            ht_keys[p] = ok[i];
            ht_vals[p] = ov[i];
        }
    }

    inline void add(u64 k, u128 delta) {
        if (ht_keys.empty()) init_cap(64);
        else if ((count + 1) * 10 >= ht_keys.size() * 7) rehash(ht_keys.size() * 2);
        size_t p = VecSlabMap::hash64(k) & mask;
        while (ht_keys[p] != EMPTY) {
            if (ht_keys[p] == k) {
                ht_vals[p] = safe_add_u128(ht_vals[p], delta);
                return;
            }
            p = (p + 1) & mask;
        }
        ht_keys[p] = k;
        ht_vals[p] = delta;
        count++;
    }

    size_t size() const { return count; }
};

struct QBucketKey {
    uint8_t wp, bp, ko, kd, F, T;
    bool operator<(const QBucketKey& o) const {
        return std::tie(wp, bp, ko, kd, F, T) < std::tie(o.wp, o.bp, o.ko, o.kd, o.F, o.T);
    }
};

struct QAccumulator {
    // Aggregates QCells by (wp, bp, ko, kd, F, T) -> FlatU128Map<(opp,minK,FC,v1,v2,v3,u1,u2,u3), u128>
    std::map<QBucketKey, FlatU128Map> buckets;

    static inline u64 pack_cell_key(int opp, int minK, int FC, int v1, int v2, int v3, int u1, int u2, int u3) {
        return static_cast<u64>(opp) |
               (static_cast<u64>(minK) << 4) |
               (static_cast<u64>(FC) << 7) |
               (static_cast<u64>(v1) << 13) |
               (static_cast<u64>(v2) << 16) |
               (static_cast<u64>(v3) << 19) |
               (static_cast<u64>(u1) << 23) |
               (static_cast<u64>(u2) << 26) |
               (static_cast<u64>(u3) << 29);
    }

    static inline QCell unpack_cell(u64 k, u128 cnt) {
        QCell c;
        c.opp  = static_cast<uint8_t>(k & 15u);
        c.minK = static_cast<uint8_t>((k >> 4) & 7u);
        c.F_C  = static_cast<uint8_t>((k >> 7) & 63u);
        c.v1   = static_cast<uint8_t>((k >> 13) & 7u);
        c.v2   = static_cast<uint8_t>((k >> 16) & 7u);
        c.v3   = static_cast<uint8_t>((k >> 19) & 15u);
        c.u1   = static_cast<uint8_t>((k >> 23) & 7u);
        c.u2   = static_cast<uint8_t>((k >> 26) & 7u);
        c.u3   = static_cast<uint8_t>((k >> 29) & 15u);
        c.cnt  = cnt;
        return c;
    }

    void add_cell(int wp, int bp, int ko, int kd, int F, int T,
                  int opp, int minK, int FC, int v1, int v2, int v3, int u1, int u2, int u3, u128 cnt) {
        if (cnt == 0) return;
        QBucketKey bk{static_cast<uint8_t>(wp), static_cast<uint8_t>(bp),
                      static_cast<uint8_t>(ko), static_cast<uint8_t>(kd),
                      static_cast<uint8_t>(F), static_cast<uint8_t>(T)};
        u64 ck = pack_cell_key(opp, minK, FC, v1, v2, v3, u1, u2, u3);
        buckets[bk].add(ck, cnt);
    }

    void clear() { buckets.clear(); }

    size_t total_cells() const {
        size_t n = 0;
        for (const auto& kv : buckets) n += kv.second.size();
        return n;
    }
};

static void interpolate_and_accumulate(
    const TwoKingGeom& g, const TileYConfig& cfg,
    bool b2_on, bool ma_on, int ko, int kd,
    const VecSlabMap& p_full,  // stride = L_end * N_pts
    QAccumulator& acc)
{
    if (p_full.size() == 0) return;
    const int L_end = ma_on ? 7 : 1;
    const int D1 = cfg.D_y[1], D2 = cfg.D_y[2], D3 = cfg.D_y[3];
    const int N_pts = cfg.N_pts;
    HARD_CHECK(p_full.stride == L_end * N_pts, "p_full stride mismatch");

    const auto& V1 = G_VAND[cfg.d_y[1]];
    const auto& V2 = G_VAND[cfg.d_y[2]];
    const auto& V3 = G_VAND[cfg.d_y[3]];

    // Collect static rank 1/8 squares (not in fixed_occ and not in dp_sqs_mask) that touch Z or W
    struct StaticSq { uint8_t zt, wt; };
    std::vector<StaticSq> stat_sqs;
    for (int s = 0; s < 64; ++s) {
        if ((g.fixed_occ >> s) & 1ULL) continue;
        if ((cfg.dp_sqs_mask >> s) & 1ULL) continue;
        uint8_t zt = g.z_of[s];
        uint8_t wt = b2_on ? g.w_of[s] : 0;
        if (zt > 0 || wt > 0) stat_sqs.push_back({zt, wt});
    }

    // Group p_full entries by packed u64 base key (wp, bp, opp, cp, dfa, uC, uO) via flat sort (ZERO std::map!)
    struct StateRef {
        u64 bkey;
        uint8_t a1, a2, a3;
        size_t val_off;
    };
    auto pack_bkey = [](int wp, int bp, int opp, int cp, int dfa, int uC, int uO) -> u64 {
        return static_cast<u64>(wp) | (static_cast<u64>(bp) << 4) |
               (static_cast<u64>(opp) << 8) | (static_cast<u64>(cp) << 12) |
               (static_cast<u64>(dfa) << 13) | (static_cast<u64>(uC) << 17) |
               (static_cast<u64>(uO) << 23);
    };
    std::vector<StateRef> refs;
    refs.reserve(p_full.size() * L_end);

    for (size_t i = 0; i < p_full.size(); ++i) {
        int wp, bp, opp, cp, a1, a2, a3, uC, uO;
        unpack_dp_key(p_full.keys[i], wp, bp, opp, cp, a1, a2, a3, uC, uO);
        for (int dfa = 0; dfa < L_end; ++dfa) {
            size_t off = (i * L_end + dfa) * N_pts;
            bool nz = false;
            for (int p = 0; p < N_pts; ++p) if (p_full.vals[off + p] != 0) { nz = true; break; }
            if (!nz) continue;
            refs.push_back({pack_bkey(wp, bp, opp, cp, dfa, uC, uO),
                            static_cast<uint8_t>(a1), static_cast<uint8_t>(a2), static_cast<uint8_t>(a3), off});
        }
    }
    std::sort(refs.begin(), refs.end(), [](const StateRef& a, const StateRef& b) { return a.bkey < b.bkey; });

    // Determine max (v1,v2,v3) and (u1,u2,u3) across ALL free squares of g
    int Z_max[4] = {}, W_max[4] = {};
    for (int s = 0; s < 64; ++s) {
        if ((g.fixed_occ >> s) & 1ULL) continue;
        if (g.z_of[s]) Z_max[g.z_of[s]]++;
        if (b2_on && g.w_of[s]) W_max[g.w_of[s]]++;
    }
    const int nV1 = Z_max[1] + 1, nV2 = Z_max[2] + 1, nV3 = Z_max[3] + 1;
    const int nU1 = W_max[1] + 1, nU2 = W_max[2] + 1, nU3 = W_max[3] + 1;
    const int sU = nU1 * nU2 * nU3;
    const int sV = nV1 * nV2 * nV3;
    auto vu_idx = [&](int v1, int v2, int v3, int u1, int u2, int u3) -> size_t {
        int vi = (v1 * nV2 + v2) * nV3 + v3;
        int ui = (u1 * nU2 + u2) * nU3 + u3;
        return static_cast<size_t>(vi) * sU + ui;
    };

    std::vector<u128> grid_vu(static_cast<size_t>(sV) * sU, 0);
    i128 t1[5][5][9], t2[5][5][9];

    size_t r_beg = 0;
    while (r_beg < refs.size()) {
        u64 bkey = refs[r_beg].bkey;
        size_t r_end = r_beg + 1;
        while (r_end < refs.size() && refs[r_end].bkey == bkey) r_end++;

        int bk_wp  = static_cast<int>(bkey & 15u);
        int bk_bp  = static_cast<int>((bkey >> 4) & 15u);
        int bk_opp = static_cast<int>((bkey >> 8) & 15u);
        int bk_cp  = static_cast<int>((bkey >> 12) & 1u);
        int bk_dfa = static_cast<int>((bkey >> 13) & 15u);
        int bk_uC  = static_cast<int>((bkey >> 17) & 63u);
        int bk_uO  = static_cast<int>((bkey >> 23) & 63u);

        int FC = g.F_C0 - bk_uC;
        int FO = g.F_O0 - bk_uO;
        HARD_CHECK(FC >= 0 && FO >= 0, "neg FC/FO after DP");
        int F = FC + FO;
        int T = !b2_on ? 2 : (1 - g.k_fix - bk_cp);
        HARD_CHECK(T >= 0 && T <= 2, "invalid T budget");

        std::fill(grid_vu.begin(), grid_vu.end(), static_cast<u128>(0));

        for (size_t ri = r_beg; ri < r_end; ++ri) {
            const StateRef& sr = refs[ri];
            const i128* pv = &p_full.vals[sr.val_off];
            // 3 exact 1D inverse Vandermonde transforms (proven overflow-free: |pv|<2^96, |V.A|<2^20!)
            for (int b1 = 0; b1 < D1; ++b1) {
                for (int j2 = 0; j2 < D2; ++j2) {
                    for (int j3 = 0; j3 < D3; ++j3) {
                        i128 s = 0;
                        for (int j1 = 0; j1 < D1; ++j1) {
                            int p = (j1 * D2 + j2) * D3 + j3;
                            s += pv[p] * static_cast<i128>(V1.A[b1][j1]);
                        }
                        HARD_CHECK(s % V1.den == 0, "Vandermonde axis 1 rem != 0");
                        t1[b1][j2][j3] = s / V1.den;
                    }
                }
            }
            for (int b1 = 0; b1 < D1; ++b1) {
                for (int b2 = 0; b2 < D2; ++b2) {
                    for (int j3 = 0; j3 < D3; ++j3) {
                        i128 s = 0;
                        for (int j2 = 0; j2 < D2; ++j2) {
                            s += t1[b1][j2][j3] * static_cast<i128>(V2.A[b2][j2]);
                        }
                        HARD_CHECK(s % V2.den == 0, "Vandermonde axis 2 rem != 0");
                        t2[b1][b2][j3] = s / V2.den;
                    }
                }
            }

            int f1 = cfg.is_occ[1] ? (cfg.A_dp_cnt[1] - sr.a1) : sr.a1;
            int f2 = cfg.is_occ[2] ? (cfg.A_dp_cnt[2] - sr.a2) : sr.a2;
            int f3 = cfg.is_occ[3] ? (cfg.A_dp_cnt[3] - sr.a3) : sr.a3;
            HARD_CHECK(f1 >= 0 && f2 >= 0 && f3 >= 0, "neg free tracked zone");
            int a1_lo = cfg.is_occ[1] ? 0 : f1, a1_hi = f1;
            int a2_lo = cfg.is_occ[2] ? 0 : f2, a2_hi = f2;
            int a3_lo = cfg.is_occ[3] ? 0 : f3, a3_hi = f3;

            for (int b1 = 0; b1 < D1; ++b1) {
                for (int b2 = 0; b2 < D2; ++b2) {
                    for (int b3 = 0; b3 < D3; ++b3) {
                        i128 s = 0;
                        for (int j3 = 0; j3 < D3; ++j3) {
                            s += t2[b1][b2][j3] * static_cast<i128>(V3.A[b3][j3]);
                        }
                        HARD_CHECK(s % V3.den == 0, "Vandermonde axis 3 rem != 0");
                        i128 q = s / V3.den;
                        HARD_CHECK(q >= 0, "Interpolated Q coefficient < 0!");
                        if (q == 0) continue;
                        u128 uq = static_cast<u128>(q);
                        HARD_CHECK((uq >> 96) == 0, "uq >= 2^96");

                        for (int a1 = a1_lo; a1 <= a1_hi; ++a1) {
                            u64 c1 = cfg.is_occ[1] ? binom(f1, a1) : 1ULL;
                            for (int a2 = a2_lo; a2 <= a2_hi; ++a2) {
                                u64 c12 = c1 * (cfg.is_occ[2] ? binom(f2, a2) : 1ULL);
                                for (int a3 = a3_lo; a3 <= a3_hi; ++a3) {
                                    u64 c123 = c12 * (cfg.is_occ[3] ? binom(f3, a3) : 1ULL);
                                    int v1 = cfg.put_y_on_W ? a1 : b1;
                                    int v2 = cfg.put_y_on_W ? a2 : b2;
                                    int v3 = cfg.put_y_on_W ? a3 : b3;
                                    int u1 = cfg.put_y_on_W ? b1 : a1;
                                    int u2 = cfg.put_y_on_W ? b2 : a2;
                                    int u3 = cfg.put_y_on_W ? b3 : a3;
                                    size_t idx = vu_idx(v1, v2, v3, u1, u2, u3);
                                    grid_vu[idx] = safe_add_u128(grid_vu[idx], uq * static_cast<u128>(c123));
                                }
                            }
                        }
                    }
                }
            }
        }

        // Exact convolution of static rank 1/8 squares (iterating in strictly descending order!)
        for (const auto& st : stat_sqs) {
            int dv1 = (st.zt == 1), dv2 = (st.zt == 2), dv3 = (st.zt == 3);
            int du1 = (st.wt == 1), du2 = (st.wt == 2), du3 = (st.wt == 3);
            for (int v1 = nV1 - 1; v1 >= 0; --v1)
                for (int v2 = nV2 - 1; v2 >= 0; --v2)
                    for (int v3 = nV3 - 1; v3 >= 0; --v3)
                        for (int u1 = nU1 - 1; u1 >= 0; --u1)
                            for (int u2 = nU2 - 1; u2 >= 0; --u2)
                                for (int u3 = nU3 - 1; u3 >= 0; --u3) {
                                    u128 cur = grid_vu[vu_idx(v1, v2, v3, u1, u2, u3)];
                                    if (cur == 0) continue;
                                    if (st.zt > 0) {
                                        HARD_CHECK(v1 + dv1 < nV1 && v2 + dv2 < nV2 && v3 + dv3 < nV3, "stat Z oob");
                                        size_t dst_i = vu_idx(v1 + dv1, v2 + dv2, v3 + dv3, u1, u2, u3);
                                        grid_vu[dst_i] = safe_add_u128(grid_vu[dst_i], cur);
                                    }
                                    if (st.wt > 0) {
                                        HARD_CHECK(u1 + du1 < nU1 && u2 + du2 < nU2 && u3 + du3 < nU3, "stat W oob");
                                        size_t dst_i = vu_idx(v1, v2, v3, u1 + du1, u2 + du2, u3 + du3);
                                        grid_vu[dst_i] = safe_add_u128(grid_vu[dst_i], cur);
                                    }
                                }
        }

        // Look up QBucket ONCE per BaseKey (NOT once per (v, u) cell!)
        QBucketKey qbk{static_cast<uint8_t>(bk_wp), static_cast<uint8_t>(bk_bp),
                       static_cast<uint8_t>(ko), static_cast<uint8_t>(kd),
                       static_cast<uint8_t>(F), static_cast<uint8_t>(T)};
        auto& mp = acc.buckets[qbk];
        for (int v1 = 0; v1 < nV1; ++v1)
            for (int v2 = 0; v2 < nV2; ++v2)
                for (int v3 = 0; v3 < nV3; ++v3)
                    for (int u1 = 0; u1 < nU1; ++u1)
                        for (int u2 = 0; u2 < nU2; ++u2)
                            for (int u3 = 0; u3 < nU3; ++u3) {
                                u128 c = grid_vu[vu_idx(v1, v2, v3, u1, u2, u3)];
                                if (c != 0) {
                                    u64 ck = QAccumulator::pack_cell_key(bk_opp, bk_dfa, FC, v1, v2, v3, u1, u2, u3);
                                    mp.add(ck, c);
                                }
                            }
        r_beg = r_end;
    }
}

// Disk-spilled 81-way (wp * 9 + bp) P_full accumulator under D:\tools\tmp\045\ for large N_pts (> 24)!
// Guarantees peak p_full RAM < 250 MB (81x smaller than monolithic p_full!) even on (d4, d6) ma=1!
struct SpilledPFull {
    struct RecHdr {
        u64 key;
        uint16_t p0;
        uint8_t idx25;
        uint8_t tlen;
    };
    int L_end = 1;
    int N_pts = 1;
    std::string prefix;
    std::FILE* fp[81] = {};
    bool used[81] = {};
    std::vector<char> buf[81];
    static constexpr size_t BUF_CAP = 32768;

    static u64 next_seq() {
        static u64 s = 0;
        return ++s;
    }

    void init(int l_end, int n_pts) {
        L_end = l_end;
        N_pts = n_pts;
#ifdef _WIN32
        CreateDirectoryA("D:\\tools", nullptr);
        CreateDirectoryA("D:\\tools\\tmp", nullptr);
        CreateDirectoryA("D:\\tools\\tmp\\045", nullptr);
        unsigned long pid = GetCurrentProcessId();
        prefix = "D:\\tools\\tmp\\045\\pf_" + std::to_string(pid) + "_" + std::to_string(next_seq()) + "_";
#else
        prefix = "/tmp/pf_" + std::to_string(next_seq()) + "_";
#endif
        for (int wb = 0; wb < 81; ++wb) {
            fp[wb] = nullptr;
            used[wb] = false;
            buf[wb].clear();
            buf[wb].reserve(BUF_CAP);
        }
    }

    void flush_wb(int wb) {
        if (buf[wb].empty()) return;
        if (!fp[wb]) {
            std::string path = prefix + std::to_string(wb) + ".bin";
            fp[wb] = std::fopen(path.c_str(), "wb");
            HARD_CHECK(fp[wb] != nullptr, "SpilledPFull failed to open shard file");
            used[wb] = true;
        }
        size_t nw = std::fwrite(buf[wb].data(), 1, buf[wb].size(), fp[wb]);
        HARD_CHECK(nw == buf[wb].size(), "SpilledPFull fwrite short write");
        buf[wb].clear();
    }

    void scatter(uint8_t idx25, int p0, int tlen, const VecSlabMap& src) {
        if (src.size() == 0) return;
        HARD_CHECK(src.stride == L_end * tlen, "SpilledPFull scatter stride mismatch");
        const size_t val_bytes = static_cast<size_t>(L_end) * tlen * sizeof(i128);
        const size_t rec_bytes = sizeof(RecHdr) + val_bytes;
        for (size_t i = 0; i < src.size(); ++i) {
            const i128* sv = &src.vals[i * L_end * tlen];
            bool nz = false;
            for (int j = 0; j < L_end * tlen; ++j) if (sv[j] != 0) { nz = true; break; }
            if (!nz) continue;
            u64 k = src.keys[i];
            int wp = static_cast<int>(k & 15u);
            int bp = static_cast<int>((k >> 4) & 15u);
            int wb = wp * 9 + bp;
            HARD_CHECK(wb >= 0 && wb < 81, "SpilledPFull wb oob");
            if (buf[wb].size() + rec_bytes > BUF_CAP) flush_wb(wb);
            RecHdr hdr{k, static_cast<uint16_t>(p0), idx25, static_cast<uint8_t>(tlen)};
            size_t old_sz = buf[wb].size();
            buf[wb].resize(old_sz + rec_bytes);
            std::memcpy(buf[wb].data() + old_sz, &hdr, sizeof(RecHdr));
            std::memcpy(buf[wb].data() + old_sz + sizeof(RecHdr), sv, val_bytes);
        }
    }

    void finish_and_interpolate(
        const TwoKingGeom& g, const TileYConfig& cfg, bool b2_on, bool ma_on,
        int max_idx25, QAccumulator& acc,
        const std::function<void(QAccumulator&)>& on_wb_done = nullptr)
    {
        for (int wb = 0; wb < 81; ++wb) {
            flush_wb(wb);
            if (fp[wb]) { std::fclose(fp[wb]); fp[wb] = nullptr; }
            std::vector<char>().swap(buf[wb]);
        }

        std::vector<i128> tmp_vals;
        std::vector<VecSlabMap> p_wb(static_cast<size_t>(max_idx25));
        for (int wb = 0; wb < 81; ++wb) {
            if (!used[wb]) continue;
            std::string path = prefix + std::to_string(wb) + ".bin";
            std::FILE* rf = std::fopen(path.c_str(), "rb");
            HARD_CHECK(rf != nullptr, "SpilledPFull failed to reopen shard for read");

            for (int idx = 0; idx < max_idx25; ++idx) p_wb[idx].reset(L_end * N_pts, 64);
            RecHdr hdr;
            while (std::fread(&hdr, sizeof(RecHdr), 1, rf) == 1) {
                size_t n_el = static_cast<size_t>(L_end) * hdr.tlen;
                tmp_vals.resize(n_el);
                HARD_CHECK(std::fread(tmp_vals.data(), sizeof(i128), n_el, rf) == n_el, "SpilledPFull short read");
                HARD_CHECK(hdr.idx25 < max_idx25, "SpilledPFull idx25 oob");
                i128* dst = p_wb[hdr.idx25].get_or_insert(hdr.key);
                for (int dfa = 0; dfa < L_end; ++dfa) {
                    for (int t = 0; t < hdr.tlen; ++t) {
                        dst[dfa * N_pts + hdr.p0 + t] += tmp_vals[static_cast<size_t>(dfa) * hdr.tlen + t];
                    }
                }
            }
            std::fclose(rf);
            std::remove(path.c_str());
            used[wb] = false;

            for (int idx = 0; idx < max_idx25; ++idx) {
                if (p_wb[idx].size() > 0) {
                    for (i128 v : p_wb[idx].vals) check_i128_96(v);
                    int ko = idx / 5, kd = idx % 5;
                    interpolate_and_accumulate(g, cfg, b2_on, ma_on, ko, kd, p_wb[idx], acc);
                }
                p_wb[idx].free_mem();
            }
            if (on_wb_done) on_wb_done(acc);
        }
    }

    ~SpilledPFull() {
        for (int wb = 0; wb < 81; ++wb) {
            if (fp[wb]) { std::fclose(fp[wb]); fp[wb] = nullptr; }
            if (used[wb]) {
                std::string path = prefix + std::to_string(wb) + ".bin";
                std::remove(path.c_str());
                used[wb] = false;
            }
        }
    }
};

// ==============================================================================
// Section 9: Exact Non-Ray 2-King Engine (`R_0, R_0A, R_0B, R_0AB`)
// ==============================================================================

static void run_nonray_pair_stage1(
    const TwoKingGeom& g, bool b2_on, bool ma_on, QAccumulator& acc,
    const std::function<void(QAccumulator&)>& on_wb_done = nullptr)
{
    if (!g.valid) return;
    TileYConfig cfg = build_y_config(g, b2_on, /*ray_on=*/false, /*force_y_on_W_if_tie=*/true);
    const uint8_t* y_arr = cfg.put_y_on_W ? g.w_of : g.z_of;
    const uint8_t* a_arr = cfg.put_y_on_W ? g.z_of : g.w_of;

    // Choose optimal file sweep order:
    // - If ma_on == false: files are 100% commutative -> put non-Y files FIRST (and non-A files before A)!
    // - If ma_on == true: choose 0..7 vs 7..0 to push first Y-file as LATE as possible!
    int order[8] = {0, 1, 2, 3, 4, 5, 6, 7};
    bool file_has_y[8] = {};
    int file_a_score[8] = {};
    for (int f = 0; f < 8; ++f) {
        for (int r0 = 1; r0 <= 6; ++r0) {
            int s = sq_of(f, r0);
            if (!((cfg.dp_sqs_mask >> s) & 1ULL)) continue;
            if (b2_on && y_arr[s]) file_has_y[f] = true;
            if (a_arr[s]) file_a_score[f] += (cfg.is_occ[a_arr[s]] ? 1 : 10);
        }
    }
    if (!ma_on) {
        std::sort(order, order + 8, [&](int f1, int f2) {
            int k1 = (file_has_y[f1] ? 1000 : 0) + file_a_score[f1] * 10 + f1;
            int k2 = (file_has_y[f2] ? 1000 : 0) + file_a_score[f2] * 10 + f2;
            return k1 < k2;
        });
    } else {
        int first_fwd = 8, first_rev = 8;
        for (int s = 0; s < 8; ++s) if (file_has_y[s]) { first_fwd = s; break; }
        for (int s = 0; s < 8; ++s) if (file_has_y[7 - s]) { first_rev = s; break; }
        if (first_rev > first_fwd) {
            for (int s = 0; s < 8; ++s) order[s] = 7 - s;
        }
    }

    int step_y0 = 8;
    for (int s = 0; s < 8; ++s) if (file_has_y[order[s]]) { step_y0 = s; break; }

    // Prebuild PolyFileOpts for all 8 files
    std::vector<PolyFileOpt> fopts[8];
    for (int s = 0; s < 8; ++s) {
        fopts[s] = build_poly_file_opts(g, cfg, order[s], 0ULL, b2_on, ma_on);
    }

    const int np_max = 8 - g.fixp;
    const int L_end = ma_on ? 7 : 1;

    // Prefix steps [0 .. step_y0) run ONCE at cur_N = 1!
    VecSlabMap dp_cur, dp_nxt;
    dp_cur.reset(1, 256);
    dp_cur.get_or_insert(pack_dp_key(0, 0, 0, 0, 0, 0, 0, 0, 0))[0] = 1;

    for (int step = 0; step < step_y0; ++step) {
        auto st0 = G_S2PROF.enabled ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
        int L_nxt = ma_on ? G_DFA.layer_sizes[step + 1] : 1;
        dp_nxt.reset(L_nxt, std::max<size_t>(256, dp_cur.size() * 2));
        auto eopts = eval_opts_on_tile(fopts[step], cfg, 0, 1);
        advance_tiled_step(dp_cur, eopts, step, ma_on, np_max, 1, dp_nxt);
        std::swap(dp_cur, dp_nxt);
        if (G_S2PROF.enabled) {
            double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - st0).count();
            std::printf("  [S1PROF pre step=%d f=%d] opts=%zu keys=%zu L=%d dt=%.3fs\n",
                        step, order[step], eopts.size(), dp_cur.size(), L_nxt, dt);
            std::fflush(stdout);
        }
    }

    if (step_y0 == 8) {
        HARD_CHECK(cfg.N_pts == 1, "step_y0==8 but N_pts > 1");
        auto it0 = G_S2PROF.enabled ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
        interpolate_and_accumulate(g, cfg, b2_on, ma_on, 0, 0, dp_cur, acc);
        if (on_wb_done) on_wb_done(acc);
        if (G_S2PROF.enabled) {
            double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - it0).count();
            std::printf("  [S1PROF interp] keys=%zu dt=%.3fs\n", dp_cur.size(), dt);
            std::fflush(stdout);
        }
        return;
    }

    // Adaptive B_TILE keeps peak t_cur + t_nxt RAM bounded even on (d4, d6) ma=1!
    const int B_TILE = !ma_on ? 16 : (cfg.N_pts <= 64 ? 4 : 2);
    const bool use_spill = (cfg.N_pts > 24);
    VecSlabMap p_full;
    SpilledPFull spilled;
    if (use_spill) spilled.init(L_end, cfg.N_pts);
    else p_full.reset(L_end * cfg.N_pts, std::max<size_t>(1024, dp_cur.size() * 2));

    const int L_y0 = ma_on ? G_DFA.layer_sizes[step_y0] : 1;
    VecSlabMap t_cur, t_nxt;

    for (int p0 = 0; p0 < cfg.N_pts; p0 += B_TILE) {
        int tlen = std::min(B_TILE, cfg.N_pts - p0);
        t_cur.reset(L_y0 * tlen, std::max<size_t>(256, dp_cur.size() * 2));
        for (size_t i = 0; i < dp_cur.size(); ++i) {
            i128* dst = t_cur.get_or_insert(dp_cur.keys[i]);
            const i128* src = &dp_cur.vals[i * L_y0];
            for (int dfa = 0; dfa < L_y0; ++dfa) {
                i128 v = src[dfa];
                for (int t = 0; t < tlen; ++t) dst[dfa * tlen + t] = v;
            }
        }
        for (int step = step_y0; step < 8; ++step) {
            auto st0 = (G_S2PROF.enabled && p0 == 0) ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
            int L_nxt = ma_on ? G_DFA.layer_sizes[step + 1] : 1;
            t_nxt.reset(L_nxt * tlen, std::max<size_t>(256, t_cur.size() * 2));
            auto eopts = eval_opts_on_tile(fopts[step], cfg, p0, tlen);
            advance_tiled_step(t_cur, eopts, step, ma_on, np_max, tlen, t_nxt);
            std::swap(t_cur, t_nxt);
            if (G_S2PROF.enabled && p0 == 0) {
                double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - st0).count();
                std::printf("  [S1PROF tile0 step=%d f=%d] opts=%zu keys=%zu L=%d tlen=%d N_pts=%d spill=%d dt=%.3fs\n",
                            step, order[step], eopts.size(), t_cur.size(), L_nxt, tlen, cfg.N_pts, use_spill ? 1 : 0, dt);
                std::fflush(stdout);
            }
        }
        if (use_spill) {
            spilled.scatter(0, p0, tlen, t_cur);
        } else {
            for (size_t i = 0; i < t_cur.size(); ++i) {
                i128* dst = p_full.get_or_insert(t_cur.keys[i]);
                const i128* src = &t_cur.vals[i * L_end * tlen];
                for (int dfa = 0; dfa < L_end; ++dfa) {
                    for (int t = 0; t < tlen; ++t) {
                        dst[dfa * cfg.N_pts + p0 + t] = src[dfa * tlen + t];
                    }
                }
            }
        }
    }
    dp_cur.free_mem();
    dp_nxt.free_mem();
    t_cur.free_mem();
    t_nxt.free_mem();

    auto it0 = G_S2PROF.enabled ? std::chrono::steady_clock::now() : std::chrono::steady_clock::time_point{};
    if (use_spill) {
        spilled.finish_and_interpolate(g, cfg, b2_on, ma_on, 1, acc, on_wb_done);
    } else {
        interpolate_and_accumulate(g, cfg, b2_on, ma_on, 0, 0, p_full, acc);
        p_full.free_mem();
        if (on_wb_done) on_wb_done(acc);
    }
    if (G_S2PROF.enabled) {
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - it0).count();
        std::printf("  [S1PROF interp] N_pts=%d spill=%d dt=%.3fs\n", cfg.N_pts, use_spill ? 1 : 0, dt);
        std::fflush(stdout);
    }
}

static ContractResult contract_accumulator(
    int fixwr, int fixbr, int fixp, int same_col, bool ma_on, const QAccumulator& acc)
{
    ContractResult tot;
    std::vector<QCell> cells;
    for (const auto& kv : acc.buckets) {
        const QBucketKey& bk = kv.first;
        const FlatU128Map& fm = kv.second;
        cells.clear();
        cells.reserve(fm.size());
        for (size_t i = 0; i < fm.ht_keys.size(); ++i) {
            if (fm.ht_keys[i] != FlatU128Map::EMPTY && fm.ht_vals[i] != 0) {
                cells.push_back(QAccumulator::unpack_cell(fm.ht_keys[i], fm.ht_vals[i]));
            }
        }
        if (cells.empty()) continue;
        ContractResult sub = contract_2king_slice(
            fixwr, fixbr, fixp, same_col, bk.wp, bk.bp, bk.ko, bk.kd, bk.F, bk.T, ma_on, cells);
        tot.no_ma.add_inplace(sub.no_ma);
        tot.with_ma.add_inplace(sub.with_ma);
    }
    return tot;
}

// ==============================================================================
// Section 10: Exact 8-Ray 2-King Engine on case 000 (`R_1, R_2, R_1B, R_3`)
// ==============================================================================
// Exact 3-Stage Outward Ray Automaton with strict s_K ray truncation + tiled vectorized y-evaluation!

struct Ray8Result {
    u256 S_no_ma[9];
    u256 S_with_ma[9];
    u256 r1_val;  // exact K_far == 0 (no Mode A)
    u256 r2_val;  // exact K_far == 0 (with Mode A)
};

static u256 alt_sum_9(const u256 S[9]) {
    u256 pos, neg;
    for (int k = 0; k <= 8; ++k) {
        if ((k & 1) == 0) pos.add_inplace(S[k]);
        else neg.add_inplace(S[k]);
    }
    HARD_CHECK(pos >= neg, "8-ray alternating sum pos < neg!");
    pos.sub_inplace(neg);
    return pos;
}

// Run 3-Stage Outward Ray Automaton on tile [p0, p0+tlen) and scatter via scatter_to_full!
static void run_8ray_tile(
    const TwoKingGeom& g, const TileYConfig& cfg,
    bool b2_on, bool ma_on, int p0, int tlen,
    const std::function<void(int, const VecSlabMap&)>& scatter_to_full)
{
    const int fk = file_of(g.sk), rk = rank0_of(g.sk);
    const bool left_half = (fk <= 3);
    const int df_far = left_half ? +1 : -1;
    const int f_start = left_half ? 7 : 0;
    const int f_end = left_half ? 0 : 7;
    const int f_step = left_half ? -1 : +1;
    auto step_of = [left_half](int f) -> int { return left_half ? (7 - f) : f; };
    const int L_end = ma_on ? 7 : 1;

    static constexpr int DR_3[3] = {0, +1, -1};
    // Map ray lengths from g.L_ray[0..7] (dirs: 0:+1,0; 1:-1,0; 2:0,+1; 3:0,-1; 4:+1,+1; 5:+1,-1; 6:-1,+1; 7:-1,-1)
    auto ray_len_dir = [&](int df, int dr) -> int {
        static constexpr int DF8[8] = {1, -1, 0, 0, 1, 1, -1, -1};
        static constexpr int DR8[8] = {0, 0, 1, -1, 1, -1, 1, -1};
        for (int i = 0; i < 8; ++i) if (DF8[i] == df && DR8[i] == dr) return g.L_ray[i];
        HARD_CHECK(false, "bad ray dir");
        return 0;
    };

    const int L_F[3] = {ray_len_dir(df_far, 0), ray_len_dir(df_far, +1), ray_len_dir(df_far, -1)};
    const int L_N[3] = {ray_len_dir(f_step, 0), ray_len_dir(f_step, +1), ray_len_dir(f_step, -1)};
    const int L_up = ray_len_dir(0, +1);
    const int L_dn = ray_len_dir(0, -1);

    // Stage 1: Far side (f_start -> fk, exclusive)
    VecSlabMap dp_F[8], pre_F[8];
    for (int m = 0; m < 8; ++m) dp_F[m].reset(tlen, 64);
    {
        i128* v0 = dp_F[0].get_or_insert(pack_dp_key(0, 0, 0, 0, 0, 0, 0, 0, 0));
        for (int t = 0; t < tlen; ++t) v0[t] = 1;
    }

    for (int f = f_start; f != fk; f += f_step) {
        int d = std::abs(f - fk);
        int step = step_of(f);
        int L_cur = ma_on ? G_DFA.layer_sizes[step] : 1;
        int L_nxt = ma_on ? G_DFA.layer_sizes[step + 1] : 1;

        for (int m = 0; m < 8; ++m) pre_F[m].reset(L_cur * tlen, 64);

        for (int act = 0; act < 8; ++act) {
            if (dp_F[act].size() == 0) continue;
            for (int nm = 0; nm < 8; ++nm) {
                if ((act & ~nm) != 0) continue;
                int started = nm & ~act;
                bool ok = true;
                for (int i = 0; i < 3; ++i) {
                    if ((started >> i) & 1) {
                        if (d < 2 || d > L_F[i]) { ok = false; break; }
                    }
                }
                if (!ok) continue;
                for (size_t ki = 0; ki < dp_F[act].size(); ++ki) {
                    i128* dst = pre_F[nm].get_or_insert(dp_F[act].keys[ki]);
                    const i128* src = &dp_F[act].vals[ki * L_cur * tlen];
                    for (int idx = 0; idx < L_cur * tlen; ++idx) {
                        if (src[idx] != 0) dst[idx] = safe_add_i128(dst[idx], src[idx]);
                    }
                }
            }
        }

        for (int m = 0; m < 8; ++m) dp_F[m].reset(L_nxt * tlen, 64);
        for (int nm = 0; nm < 8; ++nm) {
            if (pre_F[nm].size() == 0) continue;
            u64 col_mask = 0ULL;
            for (int i = 0; i < 3; ++i) {
                if ((nm >> i) & 1) col_mask |= (1ULL << sq_of(f, rk + d * DR_3[i]));
            }
            auto popts = build_poly_file_opts(g, cfg, f, col_mask, b2_on, ma_on);
            auto eopts = eval_opts_on_tile(popts, cfg, p0, tlen);
            advance_tiled_step(pre_F[nm], eopts, step, ma_on, 8, tlen, dp_F[nm]);
        }
    }

    // Collapse dp_F[0..7] -> col_F[0..5] (ko_F in 0..1, kd_F in 0..2)
    int step_fk = step_of(fk);
    int L_at_fk = ma_on ? G_DFA.layer_sizes[step_fk] : 1;
    int L_after_fk = ma_on ? G_DFA.layer_sizes[step_fk + 1] : 1;
    VecSlabMap col_F[6];
    for (int b6 = 0; b6 < 6; ++b6) col_F[b6].reset(L_at_fk * tlen, 64);
    for (int m = 0; m < 8; ++m) {
        if (dp_F[m].size() == 0) continue;
        int b6 = (m & 1) * 3 + (((m >> 1) & 1) + ((m >> 2) & 1));
        for (size_t ki = 0; ki < dp_F[m].size(); ++ki) {
            i128* dst = col_F[b6].get_or_insert(dp_F[m].keys[ki]);
            const i128* src = &dp_F[m].vals[ki * L_at_fk * tlen];
            for (int idx = 0; idx < L_at_fk * tlen; ++idx) {
                if (src[idx] != 0) dst[idx] = safe_add_i128(dst[idx], src[idx]);
            }
        }
        dp_F[m].reset(1, 16);
        pre_F[m].reset(1, 16);
    }

    // Stage 2: Vertical rays (N, S) on file fk
    struct VChoice { u64 mask; int ko_V; };
    std::vector<VChoice> v_choices;
    std::vector<std::pair<u64, int>> up_list = {{0ULL, 0}};
    for (int d = 2; d <= L_up; ++d) {
        u64 m = 0ULL;
        for (int j = 1; j <= d; ++j) m |= (1ULL << sq_of(fk, rk + j));
        up_list.push_back({m, 1});
    }
    std::vector<std::pair<u64, int>> dn_list = {{0ULL, 0}};
    for (int d = 2; d <= L_dn; ++d) {
        u64 m = 0ULL;
        for (int j = 1; j <= d; ++j) m |= (1ULL << sq_of(fk, rk - j));
        dn_list.push_back({m, 1});
    }
    for (const auto& u : up_list)
        for (const auto& dn : dn_list)
            v_choices.push_back({u.first | dn.first, u.second + dn.second});

    VecSlabMap col_FV[12];
    for (int b12 = 0; b12 < 12; ++b12) col_FV[b12].reset(L_after_fk * tlen, 64);

    for (const auto& vc : v_choices) {
        auto popts = build_poly_file_opts(g, cfg, fk, vc.mask, b2_on, ma_on);
        auto eopts = eval_opts_on_tile(popts, cfg, p0, tlen);
        for (int ko_F = 0; ko_F <= 1; ++ko_F) {
            for (int kd_F = 0; kd_F <= 2; ++kd_F) {
                int b6 = ko_F * 3 + kd_F;
                if (col_F[b6].size() == 0) continue;
                int b12 = (ko_F + vc.ko_V) * 3 + kd_F;
                advance_tiled_step(col_F[b6], eopts, step_fk, ma_on, 8, tlen, col_FV[b12]);
            }
        }
    }
    for (int b6 = 0; b6 < 6; ++b6) col_F[b6].free_mem();

    // Stage 3: Near side (`n_near = |f_end - fk| in 0..3`)
    int n_near = std::abs(f_end - fk);
    HARD_CHECK(n_near >= 0 && n_near <= 3, "n_near out of 0..3");

    if (n_near == 0) {
        for (int ko_FV = 0; ko_FV <= 3; ++ko_FV)
            for (int kd_F = 0; kd_F <= 2; ++kd_F)
                scatter_to_full(ko_FV * 5 + kd_F, col_FV[ko_FV * 3 + kd_F]);
        return;
    }

    if (n_near == 1) {
        auto popts = build_poly_file_opts(g, cfg, f_end, 0ULL, b2_on, ma_on);
        auto eopts = eval_opts_on_tile(popts, cfg, p0, tlen);
        VecSlabMap tmp;
        for (int ko_FV = 0; ko_FV <= 3; ++ko_FV) {
            for (int kd_F = 0; kd_F <= 2; ++kd_F) {
                int b12 = ko_FV * 3 + kd_F;
                if (col_FV[b12].size() == 0) continue;
                tmp.reset(L_end * tlen, std::max<size_t>(64, col_FV[b12].size()));
                advance_tiled_step(col_FV[b12], eopts, 7, ma_on, 8, tlen, tmp);
                scatter_to_full(ko_FV * 5 + kd_F, tmp);
            }
        }
        return;
    }

    int mask_L2 = ((L_N[0] >= 2) ? 1 : 0) | ((L_N[1] >= 2) ? 2 : 0) | ((L_N[2] >= 2) ? 4 : 0);
    int mask_L3 = ((L_N[0] >= 3) ? 1 : 0) | ((L_N[1] >= 3) ? 2 : 0) | ((L_N[2] >= 3) ? 4 : 0);
    auto near_col_mask = [&](int d, int m) -> u64 {
        int f = fk + d * f_step;
        u64 cm = 0ULL;
        for (int i = 0; i < 3; ++i)
            if ((m >> i) & 1) cm |= (1ULL << sq_of(f, rk + d * DR_3[i]));
        return cm;
    };

    if (n_near == 2) {
        int f1 = fk + f_step, f2 = f_end;
        std::vector<EvalOptTile> e1[8], e2[8];
        for (int m1 = 0; m1 < 8; ++m1) {
            if ((m1 & ~mask_L2) != 0) continue;
            e1[m1] = eval_opts_on_tile(build_poly_file_opts(g, cfg, f1, near_col_mask(1, m1), b2_on, ma_on), cfg, p0, tlen);
            e2[m1] = eval_opts_on_tile(build_poly_file_opts(g, cfg, f2, near_col_mask(2, m1), b2_on, ma_on), cfg, p0, tlen);
        }
        int L_s7 = ma_on ? G_DFA.layer_sizes[7] : 1;
        VecSlabMap tmp_d1, tmp_d2;
        for (int ko_FV = 0; ko_FV <= 3; ++ko_FV) {
            for (int kd_F = 0; kd_F <= 2; ++kd_F) {
                int b12 = ko_FV * 3 + kd_F;
                if (col_FV[b12].size() == 0) continue;
                for (int m1 = 0; m1 < 8; ++m1) {
                    if ((m1 & ~mask_L2) != 0) continue;
                    tmp_d1.reset(L_s7 * tlen, std::max<size_t>(64, col_FV[b12].size()));
                    advance_tiled_step(col_FV[b12], e1[m1], 6, ma_on, 8, tlen, tmp_d1);
                    tmp_d2.reset(L_end * tlen, std::max<size_t>(64, tmp_d1.size()));
                    advance_tiled_step(tmp_d1, e2[m1], 7, ma_on, 8, tlen, tmp_d2);
                    int idx25 = (ko_FV + (m1 & 1)) * 5 + (kd_F + ((m1 >> 1) & 1) + ((m1 >> 2) & 1));
                    scatter_to_full(idx25, tmp_d2);
                }
            }
        }
        return;
    }

    // n_near == 3 (`fk == 3` or `fk == 4`)
    int f1 = fk + f_step, f2 = fk + 2 * f_step, f3 = f_end;
    std::vector<EvalOptTile> e1[8], e2[8], e3[8];
    for (int m = 0; m < 8; ++m) {
        if ((m & ~mask_L2) == 0) {
            e1[m] = eval_opts_on_tile(build_poly_file_opts(g, cfg, f1, near_col_mask(1, m), b2_on, ma_on), cfg, p0, tlen);
            e2[m] = eval_opts_on_tile(build_poly_file_opts(g, cfg, f2, near_col_mask(2, m), b2_on, ma_on), cfg, p0, tlen);
        }
        if ((m & ~mask_L3) == 0) {
            e3[m] = eval_opts_on_tile(build_poly_file_opts(g, cfg, f3, near_col_mask(3, m), b2_on, ma_on), cfg, p0, tlen);
        }
    }
    int L_s6 = ma_on ? G_DFA.layer_sizes[6] : 1;
    int L_s7 = ma_on ? G_DFA.layer_sizes[7] : 1;
    VecSlabMap tmp_d1, d2_for_m1[8], merged_one, tmp_d3;

    for (int ko_tot = 0; ko_tot <= 4; ++ko_tot) {
        for (int kd_tot = 0; kd_tot <= 4; ++kd_tot) {
            int idx25 = ko_tot * 5 + kd_tot;
            bool any_m1 = false;
            for (int m1 = 0; m1 < 8; ++m1) {
                d2_for_m1[m1].reset(L_s7 * tlen, 64);
                if ((m1 & ~mask_L2) != 0) continue;
                int ko_N = m1 & 1;
                int kd_N = ((m1 >> 1) & 1) + ((m1 >> 2) & 1);
                int ko_FV = ko_tot - ko_N;
                int kd_F = kd_tot - kd_N;
                if (ko_FV < 0 || ko_FV > 3 || kd_F < 0 || kd_F > 2) continue;
                int b12 = ko_FV * 3 + kd_F;
                if (col_FV[b12].size() == 0) continue;

                tmp_d1.reset(L_s6 * tlen, std::max<size_t>(64, col_FV[b12].size()));
                advance_tiled_step(col_FV[b12], e1[m1], 5, ma_on, 8, tlen, tmp_d1);
                advance_tiled_step(tmp_d1, e2[m1], 6, ma_on, 8, tlen, d2_for_m1[m1]);
                if (d2_for_m1[m1].size() > 0) any_m1 = true;
            }
            if (!any_m1) continue;

            for (int m3 = 0; m3 < 8; ++m3) {
                if ((m3 & ~mask_L3) != 0) continue;
                merged_one.reset(L_s7 * tlen, 256);
                for (int m1 = 0; m1 < 8; ++m1) {
                    if ((m3 & ~m1) != 0 || d2_for_m1[m1].size() == 0) continue;
                    for (size_t ki = 0; ki < d2_for_m1[m1].size(); ++ki) {
                        i128* dst = merged_one.get_or_insert(d2_for_m1[m1].keys[ki]);
                        const i128* src = &d2_for_m1[m1].vals[ki * L_s7 * tlen];
                        for (int idx = 0; idx < L_s7 * tlen; ++idx) {
                            if (src[idx] != 0) dst[idx] = safe_add_i128(dst[idx], src[idx]);
                        }
                    }
                }
                if (merged_one.size() > 0) {
                    tmp_d3.reset(L_end * tlen, std::max<size_t>(64, merged_one.size()));
                    advance_tiled_step(merged_one, e3[m3], 7, ma_on, 8, tlen, tmp_d3);
                    scatter_to_full(idx25, tmp_d3);
                }
            }
        }
    }
}

static void run_8ray_pair_stage1(
    const TwoKingGeom& g, bool b2_on, bool ma_on, QAccumulator& acc,
    const std::function<void(QAccumulator&)>& on_wb_done = nullptr)
{
    if (!g.valid) return;
    TileYConfig cfg = build_y_config(g, b2_on, /*ray_on=*/true, /*force_y_on_W_if_tie=*/true);
    const int L_end = ma_on ? 7 : 1;
    const int B_TILE = !ma_on ? 8 : (cfg.N_pts <= 24 ? 2 : 1);
    const bool use_spill = (cfg.N_pts > 24);

    VecSlabMap p_full_by_idx25[25];
    SpilledPFull spilled;
    if (use_spill) {
        spilled.init(L_end, cfg.N_pts);
    } else {
        for (int idx25 = 0; idx25 < 25; ++idx25) p_full_by_idx25[idx25].reset(L_end * cfg.N_pts, 64);
    }

    for (int p0 = 0; p0 < cfg.N_pts; p0 += B_TILE) {
        int tlen = std::min(B_TILE, cfg.N_pts - p0);
        auto scatter_fn = [&](int idx25, const VecSlabMap& src) {
            if (src.size() == 0) return;
            HARD_CHECK(src.stride == L_end * tlen, "scatter stride mismatch");
            if (use_spill) {
                spilled.scatter(static_cast<uint8_t>(idx25), p0, tlen, src);
            } else {
                auto& dst_map = p_full_by_idx25[idx25];
                for (size_t i = 0; i < src.size(); ++i) {
                    i128* dst = dst_map.get_or_insert(src.keys[i]);
                    const i128* sv = &src.vals[i * L_end * tlen];
                    for (int dfa = 0; dfa < L_end; ++dfa) {
                        for (int t = 0; t < tlen; ++t) {
                            dst[dfa * cfg.N_pts + p0 + t] += sv[dfa * tlen + t];
                        }
                    }
                }
            }
        };
        run_8ray_tile(g, cfg, b2_on, ma_on, p0, tlen, scatter_fn);
    }

    if (use_spill) {
        spilled.finish_and_interpolate(g, cfg, b2_on, ma_on, 25, acc, on_wb_done);
    } else {
        for (int ko = 0; ko <= 4; ++ko) {
            for (int kd = 0; kd <= 4; ++kd) {
                int idx25 = ko * 5 + kd;
                if (p_full_by_idx25[idx25].size() > 0) {
                    for (i128 v : p_full_by_idx25[idx25].vals) check_i128_96(v);
                    interpolate_and_accumulate(g, cfg, b2_on, ma_on, ko, kd, p_full_by_idx25[idx25], acc);
                }
                p_full_by_idx25[idx25].free_mem();
            }
        }
        if (on_wb_done) on_wb_done(acc);
    }
}

static void contract_8ray_into_S(int same_col, bool ma_on, const QAccumulator& acc,
                                 u256 S_no_ma[9], u256 S_with_ma[9]) {
    std::vector<QCell> cells;
    for (const auto& kv : acc.buckets) {
        const QBucketKey& bk = kv.first;
        const FlatU128Map& fm = kv.second;
        int k_ord = bk.ko + bk.kd;
        HARD_CHECK(k_ord >= 0 && k_ord <= 8, "k_ord out of 0..8");
        cells.clear();
        cells.reserve(fm.size());
        for (size_t i = 0; i < fm.ht_keys.size(); ++i) {
            if (fm.ht_keys[i] != FlatU128Map::EMPTY && fm.ht_vals[i] != 0) {
                cells.push_back(QAccumulator::unpack_cell(fm.ht_keys[i], fm.ht_vals[i]));
            }
        }
        if (cells.empty()) continue;
        ContractResult sub = contract_2king_slice(0, 0, 0, same_col, bk.wp, bk.bp, bk.ko, bk.kd, bk.F, bk.T, ma_on, cells);
        S_no_ma[k_ord].add_inplace(sub.no_ma);
        S_with_ma[k_ord].add_inplace(sub.with_ma);
    }
}

static Ray8Result contract_8ray_accumulator(int same_col, bool ma_on, const QAccumulator& acc) {
    Ray8Result res;
    contract_8ray_into_S(same_col, ma_on, acc, res.S_no_ma, res.S_with_ma);
    res.r1_val = alt_sum_9(res.S_no_ma);
    res.r2_val = ma_on ? alt_sum_9(res.S_with_ma) : res.r1_val;
    return res;
}

// ==============================================================================
// Section 11: Unit Tests & Direct Brute-Force Stage 2 Kernel Verification
// ==============================================================================

// Direct textbook kernel_2king for unit-test cross-checking of contract_2king_slice!
static s256 direct_kernel_2king_cell(
    int fixwr, int fixbr, int fixp, int same_col,
    int wp, int bp, int ko, int kd, int F, int T,
    int opp, int minK, bool ma_on,
    int FC, int v1, int v2, int v3, int u1, int u2, int u3)
{
    int np_max = 8 - fixp;
    int ur_w = 2 - fixwr, ur_b = 2 - fixbr;
    int wP_tot = wp + fixp, bP_tot = bp + fixp;
    int vC = v2, vO = v1 + v3;
    int uC = same_col ? u2 : (u1 + u3);
    int uO = same_col ? (u1 + u3) : u2;
    int fC = FC - vC - uC;
    int fO = (F - FC) - vO - uO;
    if (fC < 0 || fO < 0) return s256();

    i64 om = omega_T(T, u1 + u2 + u3);
    if (om == 0) return s256();
    bool sgn_neg = (((v1 + v2 + v3) & 1) != 0) ^ (om < 0);
    u64 abs_om = (om < 0) ? static_cast<u64>(-om) : static_cast<u64>(om);

    struct WA { int w_Tot, W_prom, bWCp, bWO, SWp; u64 mult; };
    std::vector<WA> Ws;
    for (int q0 = 0; q0 <= 1 + np_max; ++q0)
        for (int r0 = 0; r0 <= ur_w + np_max; ++r0)
            for (int bC0 = 0; bC0 <= 1 + np_max; ++bC0)
                for (int bO0 = 0; bO0 <= 1 + np_max; ++bO0)
                    for (int n0 = 0; n0 <= 2 + np_max; ++n0) {
                        int prom = std::max(q0-1,0)+std::max(r0-ur_w,0)+std::max(bC0-1,0)+std::max(bO0-1,0)+std::max(n0-2,0);
                        if (wp + prom > np_max) continue;
                        int w_Tot = 1 + wp + fixp + fixwr + q0 + r0 + bC0 + bO0 + n0;
                        if (w_Tot > 16) continue;
                        for (int jR = 0; jR <= std::min(ko, r0); ++jR)
                            for (int jB = 0; jB <= std::min(kd, bC0); ++jB) {
                                int dq = (ko - jR) + (kd - jB);
                                if (q0 < dq) continue;
                                u64 cray = binom(ko, jR) * binom(kd, jB);
                                int q = q0 - dq, r = r0 - jR, bC = bC0 - jB, n = n0;
                                if (v3 > n) continue;
                                for (int v1R = 0; v1R <= std::min(v1, r); ++v1R) {
                                    int v1Q = v1 - v1R;
                                    for (int v2B = 0; v2B <= std::min(v2, bC); ++v2B) {
                                        int v2Q = v2 - v2B;
                                        if (v1Q + v2Q > q) continue;
                                        int qp = q - v1Q - v2Q, rp = r - v1R, np_ = n - v3;
                                        int SWp = qp + rp + np_;
                                        u64 mW = FACT[SWp] / (FACT[qp] * FACT[rp] * FACT[np_]);
                                        u64 tot_m = cray * binom(v1, v1R) * binom(v2, v2B) * mW;
                                        Ws.push_back({w_Tot, prom, bC - v2B, bO0, SWp, tot_m});
                                    }
                                }
                            }
                    }

    struct BA { int b_Tot, B_prom, bBCp, bBOp, SBp; u64 mult; };
    std::vector<BA> Bs;
    for (int q = 0; q <= 1 + np_max; ++q)
        for (int r = 0; r <= ur_b + np_max; ++r)
            for (int bC = 0; bC <= 1 + np_max; ++bC)
                for (int bO = 0; bO <= 1 + np_max; ++bO)
                    for (int n = 0; n <= 2 + np_max; ++n) {
                        int prom = std::max(q-1,0)+std::max(r-ur_b,0)+std::max(bC-1,0)+std::max(bO-1,0)+std::max(n-2,0);
                        if (bp + prom > np_max) continue;
                        int b_Tot = 1 + bp + fixp + fixbr + q + r + bC + bO + n;
                        if (b_Tot > 16) continue;
                        if (u3 > n) continue;
                        for (int u1r = 0; u1r <= std::min(u1, r); ++u1r) {
                            int u1q = u1 - u1r;
                            for (int u2b = 0; u2b <= std::min(u2, bC); ++u2b) {
                                int u2q = u2 - u2b;
                                if (u1q + u2q > q) continue;
                                int qp = q - u1q - u2q, rp = r - u1r, np_ = n - u3;
                                int SBp = qp + rp + np_;
                                u64 mB = FACT[SBp] / (FACT[qp] * FACT[rp] * FACT[np_]);
                                u64 tot_m = binom(u1, u1r) * binom(u2, u2b) * mB;
                                int bBCp = same_col ? (bC - u2b) : bO;
                                int bBOp = same_col ? bO : (bC - u2b);
                                Bs.push_back({b_Tot, prom, bBCp, bBOp, SBp, tot_m});
                            }
                        }
                    }

    u256 sum_mag;
    for (const auto& w : Ws) {
        for (const auto& b : Bs) {
            int c = 32 - w.w_Tot - b.b_Tot;
            if (c < 0) continue;
            if ((8 - bP_tot - b.B_prom) + c - w.W_prom < 0) continue;
            if ((8 - wP_tot - w.W_prom) + c - b.B_prom < 0) continue;
            int minopp = std::max(0, (wP_tot + w.W_prom) + (bP_tot + b.B_prom) - 8 - c);
            if (minopp > opp) continue;
            if (ma_on && minK > c) continue;
            int BCp = w.bWCp + b.bBCp;
            int BOp = w.bWO + b.bBOp;
            if (BCp > fC || BOp > fO) continue;
            int Mp = (fC - BCp) + (fO - BOp);
            if (w.SWp + b.SBp > Mp) continue;
            u256 t(w.mult);
            t = t.mul_u64(b.mult);
            t = t.mul_u64(binom(fC, BCp));
            t = t.mul_u64(binom(BCp, w.bWCp));
            t = t.mul_u64(binom(fO, BOp));
            t = t.mul_u64(binom(BOp, w.bWO));
            t = t.mul_u64(binom(Mp, w.SWp));
            t = t.mul_u64(binom(Mp - w.SWp, b.SBp));
            sum_mag.add_inplace(t);
        }
    }
    return s256(sgn_neg, sum_mag.mul_u64(abs_om));
}

static void run_unit_tests() {
    std::printf("=== RUNNING INTERNAL UNIT TESTS ===\n");
    // 1. u256 / s256 / u512 / s512 arithmetic
    {
        u256 a = u256::from_dec("985277214587862047462011545154379649487140090");
        u256 b = u256::from_dec("1215562875469655780634318851823800906663725238");
        u256 c = b;
        c.sub_inplace(a);
        c.add_inplace(a);
        HARD_CHECK(c == b, "u256 add/sub identity failed");
        u512 p = u512::mul_u256(a, u256(FACT[15]));
        p.div_exact_u64(FACT[15]);
        HARD_CHECK(p.to_u256_exact() == a, "u512 mul/div exact failed");
        std::printf("[PASS] u256 / s256 / u512 / s512 arithmetic\n");
    }

    // 2. Mode A 45-state DFA exhaustive 7^8 = 5,764,801 verification + reversal invariance!
    {
        int expected[9] = {1, 7, 9, 17, 28, 33, 41, 45, 7};
        for (int i = 0; i < 9; ++i) HARD_CHECK(G_DFA.layer_sizes[i] == expected[i], "DFA layer size mismatch");
        int roles[8], rev[8];
        u64 total = 0;
        for (int r0 = 0; r0 < 7; ++r0) {
            roles[0] = rev[7] = r0;
            for (int r1 = 0; r1 < 7; ++r1) {
                roles[1] = rev[6] = r1;
                for (int r2 = 0; r2 < 7; ++r2) {
                    roles[2] = rev[5] = r2;
                    for (int r3 = 0; r3 < 7; ++r3) {
                        roles[3] = rev[4] = r3;
                        for (int r4 = 0; r4 < 7; ++r4) {
                            roles[4] = rev[3] = r4;
                            for (int r5 = 0; r5 < 7; ++r5) {
                                roles[5] = rev[2] = r5;
                                for (int r6 = 0; r6 < 7; ++r6) {
                                    roles[6] = rev[1] = r6;
                                    for (int r7 = 0; r7 < 7; ++r7) {
                                        roles[7] = rev[0] = r7;
                                        int d1 = G_DFA.eval(roles);
                                        int d2 = mode_a_interval_dp(roles);
                                        int d3 = G_DFA.eval(rev);
                                        HARD_CHECK(d1 == d2 && d1 == d3, "Mode A DFA mismatch!");
                                        total++;
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        HARD_CHECK(total == 5764801ULL, "7^8 count mismatch");
        std::printf("[PASS] Mode A 45-state DFA verified exhaustively on all 7^8 = 5,764,801 strings + L-R reversal\n");
    }

    // 3. Stage 2 Factorized Contraction vs Direct Textbook Kernel across tough combinations!
    {
        struct TestCfg { int fwr, fbr, fp, sc, wp, bp, ko, kd, F, T; };
        TestCfg cfgs[] = {
            {0, 0, 0, 1, 6, 5, 0, 0, 51, 1},
            {0, 0, 0, 0, 5, 6, 0, 0, 51, 0},
            {0, 0, 0, 1, 7, 6, 0, 0, 49, 2},
            {2, 2, 0, 0, 6, 6, 0, 0, 46, 1},
            {1, 0, 1, 1, 5, 5, 0, 0, 47, 0},
            {0, 0, 0, 1, 5, 5, 2, 1, 45, 1},
            {0, 0, 0, 0, 6, 4, 1, 2, 44, 0},
        };
        int n_passed = 0;
        for (const auto& tc : cfgs) {
            // Test with positive sum over several cells ensuring non-negative total
            std::vector<QCell> cells;
            // Use (0,0,0, 0,0,0) with big weight + several (v, u) cells so total > 0!
            cells.push_back({4, 2, static_cast<uint8_t>(tc.F / 2), 0, 0, 0, 0, 0, 0, 1000000});
            cells.push_back({4, 2, static_cast<uint8_t>(tc.F / 2), 1, 1, 0, 0, 0, 0, 5});
            cells.push_back({5, 3, static_cast<uint8_t>(tc.F / 2 - 1), 0, 0, 1, 1, 1, 0, 7});
            cells.push_back({3, 1, static_cast<uint8_t>(tc.F / 2 + 1), 1, 0, 2, 0, 2, 1, 3});
            cells.push_back({4, 5, static_cast<uint8_t>(tc.F / 2), 0, 2, 1, 2, 0, 2, 2});

            ContractResult fast = contract_2king_slice(
                tc.fwr, tc.fbr, tc.fp, tc.sc, tc.wp, tc.bp, tc.ko, tc.kd, tc.F, tc.T, true, cells);

            s256 ref_no_ma, ref_with_ma;
            for (const auto& c : cells) {
                s256 k0 = direct_kernel_2king_cell(tc.fwr, tc.fbr, tc.fp, tc.sc, tc.wp, tc.bp, tc.ko, tc.kd, tc.F, tc.T,
                                                   c.opp, c.minK, false, c.F_C, c.v1, c.v2, c.v3, c.u1, c.u2, c.u3);
                s256 k1 = direct_kernel_2king_cell(tc.fwr, tc.fbr, tc.fp, tc.sc, tc.wp, tc.bp, tc.ko, tc.kd, tc.F, tc.T,
                                                   c.opp, c.minK, true, c.F_C, c.v1, c.v2, c.v3, c.u1, c.u2, c.u3);
                u256 q_u = u256::from_u128(c.cnt);
                // multiply k0, k1 by c.cnt (small u64)
                u64 q64 = static_cast<u64>(c.cnt);
                (void)q_u;
                ref_no_ma.add_signed(k0.neg, k0.mag.mul_u64(q64));
                ref_with_ma.add_signed(k1.neg, k1.mag.mul_u64(q64));
            }
            HARD_CHECK(fast.no_ma == ref_no_ma.require_nonneg(), "Stage 2 fast != direct (no_ma)!");
            HARD_CHECK(fast.with_ma == ref_with_ma.require_nonneg(), "Stage 2 fast != direct (with_ma)!");
            n_passed++;
        }
        std::printf("[PASS] Stage 2 Factorized Contraction matched direct textbook kernel on %d/%d configs (no_ma & with_ma)\n",
                    n_passed, n_passed);
    }

    // 4. Dual y-side equivalence check (put_y_on_W == true vs false MUST give identical digit-for-digit results!)
    {
        struct DualCase { const char* sk; const char* sK; int wc; int bc; bool ma; };
        DualCase dcs[] = {
            {"a1", "h8", 0, 0, true},
            {"a1", "a3", 0, 0, false},
            {"a1", "b3", 0, 0, false},
            {"e8", "e1", 3, 3, true},
        };
        for (const auto& dc : dcs) {
            TwoKingGeom g = make_twoking_geom(dc.wc, dc.bc, 0, EpBranch{}, parse_sq(dc.sk), parse_sq(dc.sK), false);
            QAccumulator accW, accZ;
            int L_end = dc.ma ? 7 : 1;
            for (int side = 0; side < 2; ++side) {
                TileYConfig cfg = build_y_config(g, true, false, true, side);
                VecSlabMap p_full;
                p_full.reset(L_end * cfg.N_pts, 512);
                const int B_TILE = dc.ma ? 4 : 16;
                std::vector<PolyFileOpt> fopts[8];
                for (int f = 0; f < 8; ++f) fopts[f] = build_poly_file_opts(g, cfg, f, 0ULL, true, dc.ma);
                VecSlabMap t_cur, t_nxt;
                for (int p0 = 0; p0 < cfg.N_pts; p0 += B_TILE) {
                    int tlen = std::min(B_TILE, cfg.N_pts - p0);
                    t_cur.reset(tlen, 64);
                    i128* v0 = t_cur.get_or_insert(pack_dp_key(0, 0, 0, 0, 0, 0, 0, 0, 0));
                    for (int t = 0; t < tlen; ++t) v0[t] = 1;
                    for (int step = 0; step < 8; ++step) {
                        int L_nxt = dc.ma ? G_DFA.layer_sizes[step + 1] : 1;
                        t_nxt.reset(L_nxt * tlen, std::max<size_t>(64, t_cur.size() * 2));
                        auto eopts = eval_opts_on_tile(fopts[step], cfg, p0, tlen);
                        advance_tiled_step(t_cur, eopts, step, dc.ma, 8, tlen, t_nxt);
                        std::swap(t_cur, t_nxt);
                    }
                    for (size_t i = 0; i < t_cur.size(); ++i) {
                        i128* dst = p_full.get_or_insert(t_cur.keys[i]);
                        const i128* src = &t_cur.vals[i * L_end * tlen];
                        for (int dfa = 0; dfa < L_end; ++dfa)
                            for (int t = 0; t < tlen; ++t)
                                dst[dfa * cfg.N_pts + p0 + t] = src[dfa * tlen + t];
                    }
                }
                interpolate_and_accumulate(g, cfg, true, dc.ma, 0, 0, p_full, side == 1 ? accW : accZ);
            }
            // Strictly stronger & 100x faster: verify EVERY QCell in EVERY QBucket matches identically!
            HARD_CHECK(accW.buckets.size() == accZ.buckets.size(), "W-on-y vs Z-on-y bucket count mismatch!");
            for (const auto& kv : accW.buckets) {
                auto it = accZ.buckets.find(kv.first);
                HARD_CHECK(it != accZ.buckets.end(), "W-on-y bucket missing in Z-on-y!");
                const FlatU128Map& mW = kv.second;
                const FlatU128Map& mZ = it->second;
                HARD_CHECK(mW.size() == mZ.size(), "W-on-y vs Z-on-y cell count mismatch!");
                for (size_t i = 0; i < mW.ht_keys.size(); ++i) {
                    if (mW.ht_keys[i] == FlatU128Map::EMPTY) continue;
                    u64 ck = mW.ht_keys[i];
                    size_t p = VecSlabMap::hash64(ck) & mZ.mask;
                    while (mZ.ht_keys[p] != FlatU128Map::EMPTY && mZ.ht_keys[p] != ck) p = (p + 1) & mZ.mask;
                    HARD_CHECK(mZ.ht_keys[p] == ck && mZ.ht_vals[p] == mW.ht_vals[i],
                               "W-on-y vs Z-on-y QCell value mismatch!");
                }
            }
        }
        std::printf("[PASS] Dual y-side equivalence (every QCell identical: W-on-y == Z-on-y on (a1,h8), (a1,a3), (a1,b3), (e8,e1) KQkq)\n");
    }

    // 5. Exact SpilledPFull vs In-RAM p_full equivalence on (a1, a3) (N_pts = 48)!
    {
        TwoKingGeom g = make_twoking_geom(0, 0, 0, EpBranch{}, parse_sq("a1"), parse_sq("a3"), false);
        TileYConfig cfg = build_y_config(g, true, false, true);
        HARD_CHECK(cfg.N_pts > 24, "Expected N_pts > 24 on (a1, a3) for SpilledPFull test");
        QAccumulator acc_spill, acc_ram;
        run_nonray_pair_stage1(g, true, false, acc_spill);  // uses SpilledPFull (N_pts=48 > 24)
        // Build direct in-RAM p_full reference
        VecSlabMap p_ram;
        p_ram.reset(cfg.N_pts, 512);
        std::vector<PolyFileOpt> fopts[8];
        for (int f = 0; f < 8; ++f) fopts[f] = build_poly_file_opts(g, cfg, f, 0ULL, true, false);
        VecSlabMap tc, tn;
        for (int p0 = 0; p0 < cfg.N_pts; p0 += 16) {
            int tlen = std::min(16, cfg.N_pts - p0);
            tc.reset(tlen, 64);
            i128* v0 = tc.get_or_insert(pack_dp_key(0, 0, 0, 0, 0, 0, 0, 0, 0));
            for (int t = 0; t < tlen; ++t) v0[t] = 1;
            for (int step = 0; step < 8; ++step) {
                tn.reset(tlen, std::max<size_t>(64, tc.size() * 2));
                auto eopts = eval_opts_on_tile(fopts[step], cfg, p0, tlen);
                advance_tiled_step(tc, eopts, step, false, 8, tlen, tn);
                std::swap(tc, tn);
            }
            for (size_t i = 0; i < tc.size(); ++i) {
                i128* dst = p_ram.get_or_insert(tc.keys[i]);
                for (int t = 0; t < tlen; ++t) dst[p0 + t] = tc.vals[i * tlen + t];
            }
        }
        interpolate_and_accumulate(g, cfg, true, false, 0, 0, p_ram, acc_ram);
        HARD_CHECK(acc_spill.buckets.size() == acc_ram.buckets.size(), "Spill vs RAM bucket mismatch!");
        for (const auto& kv : acc_ram.buckets) {
            auto it = acc_spill.buckets.find(kv.first);
            HARD_CHECK(it != acc_spill.buckets.end() && it->second.size() == kv.second.size(), "Spill vs RAM cell count mismatch!");
            const FlatU128Map& mR = kv.second;
            const FlatU128Map& mS = it->second;
            for (size_t i = 0; i < mR.ht_keys.size(); ++i) {
                if (mR.ht_keys[i] == FlatU128Map::EMPTY) continue;
                u64 ck = mR.ht_keys[i];
                size_t p = VecSlabMap::hash64(ck) & mS.mask;
                while (mS.ht_keys[p] != FlatU128Map::EMPTY && mS.ht_keys[p] != ck) p = (p + 1) & mS.mask;
                HARD_CHECK(mS.ht_keys[p] == ck && mS.ht_vals[p] == mR.ht_vals[i], "Spill vs RAM QCell mismatch!");
            }
        }
        std::printf("[PASS] SpilledPFull 81-way streaming matched in-RAM p_full cell-for-cell on (a1, a3) (N_pts=%d)\n", cfg.N_pts);
    }

    // 6. Exact 044 Reference Gate on (KQ, kq, noEP) with --b2 off!
    {
        TwoKingGeom g = make_twoking_geom(3, 3, 0, EpBranch{}, parse_sq("e8"), parse_sq("e1"), false);
        QAccumulator acc;
        run_nonray_pair_stage1(g, false, true, acc);
        ContractResult r = contract_accumulator(2, 2, 0, g.same_col, true, acc);
        u256 ref_r0 = u256::from_dec("1387006328684210102126864885058332213");
        u256 ref_r0a = u256::from_dec("1164485097529899639359085925839848977");
        HARD_CHECK(r.no_ma == ref_r0, "(KQ,kq,noEP) --b2 off R_0 mismatch vs 044!");
        HARD_CHECK(r.with_ma == ref_r0a, "(KQ,kq,noEP) --b2 off R_0A mismatch vs 044!");
        std::printf("[PASS] Milestone 2 mini-gate: (KQ,kq,noEP) --b2 off matched 044 R_0 & R_0A digit-for-digit!\n");
    }
    std::printf("=== ALL INTERNAL UNIT TESTS PASSED ===\n");
}

// ==============================================================================
// Section 12: Drivers (Subcase, All-32, Pair, Single-sk, Canonical, Bench, Shard)
// ==============================================================================

static std::vector<std::pair<int, int>> get_canonical_case000_pairs() {
    std::vector<std::pair<int, int>> out;
    out.reserve(1806);
    for (int fk = 0; fk < 4; ++fk) {
        for (int rk = 0; rk < 8; ++rk) {
            int sk = sq_of(fk, rk);
            for (int fK = 0; fK < 8; ++fK) {
                for (int rK = 0; rK < 8; ++rK) {
                    if (std::max(std::abs(fK - fk), std::abs(rK - rk)) >= 2) {
                        out.push_back({sk, sq_of(fK, rK)});
                    }
                }
            }
        }
    }
    HARD_CHECK(out.size() == 1806, "canonical case000 pair count != 1806");
    return out;
}

static ContractResult eval_nonray_subcase(int wc, int bc, int fixp, bool b2_on, bool ma_on, bool verbose) {
    auto t0 = std::chrono::steady_clock::now();
    int fixwr = (wc == 3) ? 2 : (wc > 0 ? 1 : 0);
    int fixbr = (bc == 3) ? 2 : (bc > 0 ? 1 : 0);

    // Case 000 uses L-R symmetry (1,806 canonical pairs * 2); (-,-,EP) uses L-R symmetry on bf in 0..3 (* 2);
    // All 30 castling subcases evaluate every valid pair directly (weight 1)!
    QAccumulator acc_sc[2];  // indexed by same_col in {0, 1}
    ContractResult raw_tot;
    double wall_s2 = 0.0;
    static constexpr size_t ACC_FLUSH_CELLS = 15000000;
    auto make_flush = [&](int sc) {
        return [&, sc](QAccumulator& wb_acc) {
            if (!b2_on || wb_acc.total_cells() < ACC_FLUSH_CELLS) return;
            auto ts0 = std::chrono::steady_clock::now();
            ContractResult r = contract_accumulator(fixwr, fixbr, fixp, sc, ma_on, wb_acc);
            raw_tot.no_ma.add_inplace(r.no_ma);
            raw_tot.with_ma.add_inplace(r.with_ma);
            wb_acc.clear();
            wall_s2 += std::chrono::duration<double>(std::chrono::steady_clock::now() - ts0).count();
        };
    };
    u64 mult = 1;
    int n_pairs_eval = 0;

    if (wc == 0 && bc == 0 && fixp == 0) {
        mult = 2;
        auto pairs = get_canonical_case000_pairs();
        for (const auto& [sk, sK] : pairs) {
            TwoKingGeom g = make_twoking_geom(0, 0, 0, EpBranch{}, sk, sK, false);
            HARD_CHECK(g.valid, "canonical pair invalid");
            run_nonray_pair_stage1(g, b2_on, ma_on, acc_sc[g.same_col], make_flush(g.same_col));
            n_pairs_eval++;
        }
    } else if (wc == 0 && bc == 0 && fixp == 1) {
        // L-R symmetry maps union (Branch L U Branch R) of bf in {0..3} to {7..4} (`SPEC_R3.md` Section 4.5)
        mult = 2;
        auto all_eps = get_all_ep_branches();
        for (const auto& ep : all_eps) {
            if (ep.bf > 3) continue;
            for (int sk = 0; sk < 64; ++sk) {
                for (int sK = 0; sK < 64; ++sK) {
                    TwoKingGeom g = make_twoking_geom(0, 0, 1, ep, sk, sK, false);
                    if (!g.valid) continue;
                    run_nonray_pair_stage1(g, b2_on, ma_on, acc_sc[g.same_col], make_flush(g.same_col));
                    n_pairs_eval++;
                }
            }
        }
    } else {
        mult = 1;
        std::vector<EpBranch> eps = (fixp == 1) ? get_all_ep_branches() : std::vector<EpBranch>{EpBranch{}};
        for (const auto& ep : eps) {
            int sk_lo = (bc != 0) ? sq_of(4, 7) : 0;
            int sk_hi = (bc != 0) ? sq_of(4, 7) : 63;
            int sK_lo = (wc != 0) ? sq_of(4, 0) : 0;
            int sK_hi = (wc != 0) ? sq_of(4, 0) : 63;
            for (int sk = sk_lo; sk <= sk_hi; ++sk) {
                for (int sK = sK_lo; sK <= sK_hi; ++sK) {
                    TwoKingGeom g = make_twoking_geom(wc, bc, fixp, ep, sk, sK, false);
                    if (!g.valid) continue;
                    run_nonray_pair_stage1(g, b2_on, ma_on, acc_sc[g.same_col], make_flush(g.same_col));
                    n_pairs_eval++;
                }
            }
        }
    }

    auto ts_end = std::chrono::steady_clock::now();
    for (int sc = 0; sc < 2; ++sc) {
        if (acc_sc[sc].buckets.empty()) continue;
        ContractResult r = contract_accumulator(fixwr, fixbr, fixp, sc, ma_on, acc_sc[sc]);
        raw_tot.no_ma.add_inplace(r.no_ma);
        raw_tot.with_ma.add_inplace(r.with_ma);
        acc_sc[sc].clear();
    }
    auto t2 = std::chrono::steady_clock::now();
    wall_s2 += std::chrono::duration<double>(t2 - ts_end).count();
    ContractResult tot;
    tot.no_ma = raw_tot.no_ma.mul_u64(mult);
    tot.with_ma = raw_tot.with_ma.mul_u64(mult);
    double dt_tot = std::chrono::duration<double>(t2 - t0).count();
    double dt1 = dt_tot - wall_s2;
    double dt2 = wall_s2;
    if (verbose) {
        std::printf("SUBCASE (%-2s,%-2s,%s) b2=%d ma=%d pairs=%d mult=%llu | no_ma=%s | with_ma=%s | s1=%.3fs s2=%.3fs\n",
                    WC_NAMES[wc], BC_NAMES[bc], fixp ? "EP" : "noEP", b2_on ? 1 : 0, ma_on ? 1 : 0,
                    n_pairs_eval, static_cast<unsigned long long>(mult),
                    tot.no_ma.to_str().c_str(), tot.with_ma.to_str().c_str(), dt1, dt2);
        std::fflush(stdout);
    }
    return tot;
}

static void eval_single_pair_cmd(int wc, int bc, int fixp, int ep_bf, char ep_branch_c,
                                 int sk, int sK, bool ray_on, bool b2_on, bool ma_on)
{
    EpBranch ep;
    if (fixp == 1) {
        bool found = false;
        for (const auto& cand : get_all_ep_branches()) {
            if (cand.bf == ep_bf && (ep_branch_c == '-' || cand.branch == ep_branch_c)) {
                ep = cand;
                found = true;
                break;
            }
        }
        HARD_CHECK(found, "EP branch not found");
    }
    auto t0 = std::chrono::steady_clock::now();
    double c0 = proc_cpu_sec();
    G_S2PROF.reset();
    TwoKingGeom g = make_twoking_geom(wc, bc, fixp, ep, sk, sK, ray_on);
    HARD_CHECK(g.valid, "Requested (sk, sK) pair is invalid for subcase!");
    QAccumulator acc;
    double wall_s2 = 0.0, cpu_s2 = 0.0;
    if (ray_on) {
        Ray8Result res;
        auto on_wb = [&](QAccumulator& wb_acc) {
            if (wb_acc.buckets.empty()) return;
            auto ts0 = std::chrono::steady_clock::now();
            double cs0 = proc_cpu_sec();
            for (const auto& kv : wb_acc.buckets) {
                const QBucketKey& bk = kv.first;
                const FlatU128Map& fm = kv.second;
                int k_ord = bk.ko + bk.kd;
                std::vector<QCell> cells;
                cells.reserve(fm.size());
                for (size_t i = 0; i < fm.ht_keys.size(); ++i)
                    if (fm.ht_keys[i] != FlatU128Map::EMPTY && fm.ht_vals[i] != 0)
                        cells.push_back(QAccumulator::unpack_cell(fm.ht_keys[i], fm.ht_vals[i]));
                if (cells.empty()) continue;
                ContractResult sub = contract_2king_slice(0, 0, 0, g.same_col, bk.wp, bk.bp, bk.ko, bk.kd, bk.F, bk.T, ma_on, cells);
                res.S_no_ma[k_ord].add_inplace(sub.no_ma);
                res.S_with_ma[k_ord].add_inplace(sub.with_ma);
            }
            wb_acc.clear();
            wall_s2 += std::chrono::duration<double>(std::chrono::steady_clock::now() - ts0).count();
            cpu_s2 += proc_cpu_sec() - cs0;
        };
        run_8ray_pair_stage1(g, b2_on, ma_on, acc, on_wb);
        res.r1_val = alt_sum_9(res.S_no_ma);
        res.r2_val = ma_on ? alt_sum_9(res.S_with_ma) : res.r1_val;
        double wall_tot = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        double cpu_tot = proc_cpu_sec() - c0;
        std::printf("PAIR_8RAY (%s,%s) b2=%d ma=%d k_fix=%d | R1=%s | R2=%s | wall s1=%.3fs s2=%.3fs tot=%.3fs | cpu s1=%.3fs s2=%.3fs tot=%.3fs\n",
                    SQ_NAMES[sk], SQ_NAMES[sK], b2_on ? 1 : 0, ma_on ? 1 : 0, g.k_fix,
                    res.r1_val.to_str().c_str(), res.r2_val.to_str().c_str(),
                    wall_tot - wall_s2, wall_s2, wall_tot, cpu_tot - cpu_s2, cpu_s2, cpu_tot);
        G_S2PROF.print("8ray");
        for (int k = 0; k <= 8; ++k) {
            if (!res.S_no_ma[k].is_zero() || !res.S_with_ma[k].is_zero()) {
                std::printf("  S_%d: no_ma=%s with_ma=%s\n", k,
                            res.S_no_ma[k].to_str().c_str(), res.S_with_ma[k].to_str().c_str());
            }
        }
    } else {
        ContractResult res;
        auto on_wb = [&](QAccumulator& wb_acc) {
            if (wb_acc.buckets.empty()) return;
            auto ts0 = std::chrono::steady_clock::now();
            double cs0 = proc_cpu_sec();
            ContractResult sub = contract_accumulator(g.fixwr, g.fixbr, fixp, g.same_col, ma_on, wb_acc);
            res.no_ma.add_inplace(sub.no_ma);
            res.with_ma.add_inplace(sub.with_ma);
            wb_acc.clear();
            wall_s2 += std::chrono::duration<double>(std::chrono::steady_clock::now() - ts0).count();
            cpu_s2 += proc_cpu_sec() - cs0;
        };
        run_nonray_pair_stage1(g, b2_on, ma_on, acc, on_wb);
        double wall_tot = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        double cpu_tot = proc_cpu_sec() - c0;
        std::printf("PAIR_NONRAY (%s,%s) (%s,%s,%s%s) b2=%d ma=%d k_fix=%d | R0=%s | R0A=%s | wall s1=%.3fs s2=%.3fs tot=%.3fs | cpu s1=%.3fs s2=%.3fs tot=%.3fs\n",
                    SQ_NAMES[sk], SQ_NAMES[sK], WC_NAMES[wc], BC_NAMES[bc],
                    fixp ? "EP" : "noEP",
                    fixp ? (std::string(":") + std::to_string(ep.bf) + ep.branch).c_str() : "",
                    b2_on ? 1 : 0, ma_on ? 1 : 0, g.k_fix,
                    res.no_ma.to_str().c_str(), res.with_ma.to_str().c_str(),
                    wall_tot - wall_s2, wall_s2, wall_tot, cpu_tot - cpu_s2, cpu_s2, cpu_tot);
        G_S2PROF.print("nonray");
    }
    std::fflush(stdout);
}

static void eval_sk_family_cmd(int sk, bool ray_on, bool b2_on, bool ma_on) {
    auto t0 = std::chrono::steady_clock::now();
    int fk = file_of(sk), rk = rank0_of(sk);
    QAccumulator acc_sc[2];
    u256 r0_tot, r0a_tot;
    u256 S0[9], S1[9];
    double wall_s2 = 0.0;
    static constexpr size_t ACC_FLUSH_CELLS = 15000000;
    auto make_flush = [&](int sc) {
        return [&, sc](QAccumulator& wb_acc) {
            if (!b2_on || wb_acc.total_cells() < ACC_FLUSH_CELLS) return;
            auto ts0 = std::chrono::steady_clock::now();
            if (ray_on) {
                contract_8ray_into_S(sc, ma_on, wb_acc, S0, S1);
            } else {
                ContractResult r = contract_accumulator(0, 0, 0, sc, ma_on, wb_acc);
                r0_tot.add_inplace(r.no_ma);
                r0a_tot.add_inplace(r.with_ma);
            }
            wb_acc.clear();
            wall_s2 += std::chrono::duration<double>(std::chrono::steady_clock::now() - ts0).count();
        };
    };
    int n_valid = 0;
    for (int sK = 0; sK < 64; ++sK) {
        if (std::max(std::abs(file_of(sK) - fk), std::abs(rank0_of(sK) - rk)) < 2) continue;
        TwoKingGeom g = make_twoking_geom(0, 0, 0, EpBranch{}, sk, sK, ray_on);
        HARD_CHECK(g.valid, "sk family pair invalid");
        if (ray_on) run_8ray_pair_stage1(g, b2_on, ma_on, acc_sc[g.same_col], make_flush(g.same_col));
        else run_nonray_pair_stage1(g, b2_on, ma_on, acc_sc[g.same_col], make_flush(g.same_col));
        n_valid++;
    }
    auto ts_end = std::chrono::steady_clock::now();
    if (ray_on) {
        for (int sc = 0; sc < 2; ++sc) {
            if (!acc_sc[sc].buckets.empty()) {
                contract_8ray_into_S(sc, ma_on, acc_sc[sc], S0, S1);
                acc_sc[sc].clear();
            }
        }
        u256 r1_tot = alt_sum_9(S0);
        u256 r2_tot = ma_on ? alt_sum_9(S1) : r1_tot;
        auto t2 = std::chrono::steady_clock::now();
        wall_s2 += std::chrono::duration<double>(t2 - ts_end).count();
        double dt_tot = std::chrono::duration<double>(t2 - t0).count();
        std::printf("SK_FAMILY_8RAY sk=%s n_sK=%d b2=%d ma=%d | R0=%s | R0A=%s | R1=%s | R2=%s | s1=%.3fs s2=%.3fs\n",
                    SQ_NAMES[sk], n_valid, b2_on ? 1 : 0, ma_on ? 1 : 0,
                    S0[0].to_str().c_str(), S1[0].to_str().c_str(),
                    r1_tot.to_str().c_str(), r2_tot.to_str().c_str(),
                    dt_tot - wall_s2, wall_s2);
    } else {
        for (int sc = 0; sc < 2; ++sc) {
            if (!acc_sc[sc].buckets.empty()) {
                ContractResult r = contract_accumulator(0, 0, 0, sc, ma_on, acc_sc[sc]);
                r0_tot.add_inplace(r.no_ma);
                r0a_tot.add_inplace(r.with_ma);
                acc_sc[sc].clear();
            }
        }
        auto t2 = std::chrono::steady_clock::now();
        wall_s2 += std::chrono::duration<double>(t2 - ts_end).count();
        double dt_tot = std::chrono::duration<double>(t2 - t0).count();
        std::printf("SK_FAMILY_NONRAY sk=%s n_sK=%d b2=%d ma=%d | R0=%s | R0A=%s | s1=%.3fs s2=%.3fs\n",
                    SQ_NAMES[sk], n_valid, b2_on ? 1 : 0, ma_on ? 1 : 0,
                    r0_tot.to_str().c_str(), r0a_tot.to_str().c_str(),
                    dt_tot - wall_s2, wall_s2);
    }
    std::fflush(stdout);
}

static void run_bench_cmd() {
    std::printf("=== BENCHMARK: 8 CANONICAL CASE 000 PAIRS (1 THREAD, EXACT 256-BIT) ===\n");
    const char* pairs[8][2] = {
        {"a1", "h8"}, {"a1", "a3"}, {"a1", "b3"}, {"d4", "d6"},
        {"d4", "e6"}, {"d4", "h8"}, {"d4", "d1"}, {"a7", "h2"}
    };
    double sum_r0b = 0, sum_r0ab = 0, sum_r1b = 0, sum_r3 = 0;
    for (int i = 0; i < 8; ++i) {
        int sk = parse_sq(pairs[i][0]), sK = parse_sq(pairs[i][1]);
        TwoKingGeom g0 = make_twoking_geom(0, 0, 0, EpBranch{}, sk, sK, false);
        TileYConfig cfg0 = build_y_config(g0, true, false, true);
        std::printf("\n--- Pair %d: (%s, %s) same_col=%d y_on=%s N_pts=%d ---\n",
                    i + 1, pairs[i][0], pairs[i][1], g0.same_col, cfg0.put_y_on_W ? "W" : "Z", cfg0.N_pts);

        // 1. Non-ray R_0B (ma=0)
        {
            auto t0 = std::chrono::steady_clock::now();
            QAccumulator acc;
            run_nonray_pair_stage1(g0, true, false, acc);
            auto t1 = std::chrono::steady_clock::now();
            ContractResult r = contract_accumulator(0, 0, 0, g0.same_col, false, acc);
            auto t2 = std::chrono::steady_clock::now();
            double d1 = std::chrono::duration<double>(t1 - t0).count();
            double d2 = std::chrono::duration<double>(t2 - t1).count();
            sum_r0b += d1 + d2;
            std::printf("  R_0B : %s  (s1=%.3fs s2=%.3fs tot=%.3fs)\n", r.no_ma.to_str().c_str(), d1, d2, d1 + d2);
        }
        // 2. Non-ray R_0AB (ma=1)
        {
            auto t0 = std::chrono::steady_clock::now();
            QAccumulator acc;
            run_nonray_pair_stage1(g0, true, true, acc);
            auto t1 = std::chrono::steady_clock::now();
            ContractResult r = contract_accumulator(0, 0, 0, g0.same_col, true, acc);
            auto t2 = std::chrono::steady_clock::now();
            double d1 = std::chrono::duration<double>(t1 - t0).count();
            double d2 = std::chrono::duration<double>(t2 - t1).count();
            sum_r0ab += d1 + d2;
            std::printf("  R_0AB: %s  (s1=%.3fs s2=%.3fs tot=%.3fs) [check R_0B=%s]\n",
                        r.with_ma.to_str().c_str(), d1, d2, d1 + d2, r.no_ma.to_str().c_str());
        }
        // 3. 8-Ray R_1B (ma=0)
        TwoKingGeom g1 = make_twoking_geom(0, 0, 0, EpBranch{}, sk, sK, true);
        {
            auto t0 = std::chrono::steady_clock::now();
            QAccumulator acc;
            run_8ray_pair_stage1(g1, true, false, acc);
            auto t1 = std::chrono::steady_clock::now();
            Ray8Result r = contract_8ray_accumulator(g1.same_col, false, acc);
            auto t2 = std::chrono::steady_clock::now();
            double d1 = std::chrono::duration<double>(t1 - t0).count();
            double d2 = std::chrono::duration<double>(t2 - t1).count();
            sum_r1b += d1 + d2;
            std::printf("  R_1B : %s  (s1=%.3fs s2=%.3fs tot=%.3fs)\n", r.r1_val.to_str().c_str(), d1, d2, d1 + d2);
        }
        // 4. 8-Ray R_3 (ma=1)
        {
            auto t0 = std::chrono::steady_clock::now();
            QAccumulator acc;
            run_8ray_pair_stage1(g1, true, true, acc);
            auto t1 = std::chrono::steady_clock::now();
            Ray8Result r = contract_8ray_accumulator(g1.same_col, true, acc);
            auto t2 = std::chrono::steady_clock::now();
            double d1 = std::chrono::duration<double>(t1 - t0).count();
            double d2 = std::chrono::duration<double>(t2 - t1).count();
            sum_r3 += d1 + d2;
            std::printf("  R_3  : %s  (s1=%.3fs s2=%.3fs tot=%.3fs) [check R_1B=%s]\n",
                        r.r2_val.to_str().c_str(), d1, d2, d1 + d2, r.r1_val.to_str().c_str());
        }
        std::fflush(stdout);
    }
    std::printf("\n=== 8-PAIR BENCHMARK SUMMARY ===\n");
    std::printf("  8-pair mean R_0B : %.3fs -> naive 1806-pair est: %.1fs (1T) / %.1fs (12T)\n",
                sum_r0b / 8.0, sum_r0b / 8.0 * 1806.0, sum_r0b / 8.0 * 1806.0 / 12.0);
    std::printf("  8-pair mean R_0AB: %.3fs -> naive 1806-pair est: %.1fs (1T) / %.1fs (12T)\n",
                sum_r0ab / 8.0, sum_r0ab / 8.0 * 1806.0, sum_r0ab / 8.0 * 1806.0 / 12.0);
    std::printf("  8-pair mean R_1B : %.3fs -> naive 1806-pair est: %.1fs (1T) / %.1fs (12T)\n",
                sum_r1b / 8.0, sum_r1b / 8.0 * 1806.0, sum_r1b / 8.0 * 1806.0 / 12.0);
    std::printf("  8-pair mean R_3  : %.3fs -> naive 1806-pair est: %.1fs (1T) / %.1fs (12T)\n",
                sum_r3 / 8.0, sum_r3 / 8.0 * 1806.0, sum_r3 / 8.0 * 1806.0 / 12.0);
    std::fflush(stdout);
}

static void run_all32_nonray_cmd(bool b2_on, bool ma_on) {
    auto t0 = std::chrono::steady_clock::now();
    u256 c000_0, c000_a, oth_0, oth_a;
    u256 case18_0[3][3][2], case18_a[3][3][2];

    for (int wc = 0; wc < 4; ++wc) {
        int fwr = (wc == 3) ? 2 : (wc > 0 ? 1 : 0);
        for (int bc = 0; bc < 4; ++bc) {
            int fbr = (bc == 3) ? 2 : (bc > 0 ? 1 : 0);
            for (int fp = 0; fp < 2; ++fp) {
                ContractResult r = eval_nonray_subcase(wc, bc, fp, b2_on, ma_on, true);
                case18_0[fwr][fbr][fp].add_inplace(r.no_ma);
                case18_a[fwr][fbr][fp].add_inplace(r.with_ma);
                if (wc == 0 && bc == 0 && fp == 0) {
                    c000_0 = r.no_ma;
                    c000_a = r.with_ma;
                } else {
                    oth_0.add_inplace(r.no_ma);
                    oth_a.add_inplace(r.with_ma);
                }
            }
        }
    }
    u256 wtm_0 = c000_0; wtm_0.add_inplace(oth_0);
    u256 wtm_a = c000_a; wtm_a.add_inplace(oth_a);
    u256 tot_0 = wtm_0.mul_u64(2);
    u256 tot_a = wtm_a.mul_u64(2);

    std::printf("\n=== 18 AGGREGATED CASES (WTM, b2=%d, ma=%d) ===\n", b2_on ? 1 : 0, ma_on ? 1 : 0);
    for (int fwr = 0; fwr <= 2; ++fwr)
        for (int fbr = 0; fbr <= 2; ++fbr)
            for (int fp = 0; fp <= 1; ++fp)
                std::printf("CASE %d%d%d | no_ma=%s | with_ma=%s\n", fwr, fbr, fp,
                            case18_0[fwr][fbr][fp].to_str().c_str(), case18_a[fwr][fbr][fp].to_str().c_str());

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("\n=== ALL-32 NON-RAY TOTALS (b2=%d, ma=%d, elapsed=%.3fs) ===\n", b2_on ? 1 : 0, ma_on ? 1 : 0, dt);
    std::printf("CASE000_WTM_NO_MA   = %s\n", c000_0.to_str().c_str());
    std::printf("CASE000_WTM_WITH_MA = %s\n", c000_a.to_str().c_str());
    std::printf("OTHER31_WTM_NO_MA   = %s\n", oth_0.to_str().c_str());
    std::printf("OTHER31_WTM_WITH_MA = %s\n", oth_a.to_str().c_str());
    std::printf("ALL32_WTM_NO_MA     = %s\n", wtm_0.to_str().c_str());
    std::printf("ALL32_WTM_WITH_MA   = %s\n", wtm_a.to_str().c_str());
    std::printf("ALL32_2X_NO_MA      = %s\n", tot_0.to_str().c_str());
    std::printf("ALL32_2X_WITH_MA    = %s\n", tot_a.to_str().c_str());
    std::fflush(stdout);
}

static void write_atomic_json(const std::string& out_path, const std::string& payload) {
    if (out_path.empty()) return;
    std::string tmp_path = out_path + ".tmp";
    std::ofstream ofs(tmp_path, std::ios::binary | std::ios::trunc);
    HARD_CHECK(ofs.good(), "failed to open shard tmp file");
    ofs << payload;
    ofs.close();
    HARD_CHECK(ofs.good(), "failed to write shard tmp file");
    std::remove(out_path.c_str());
    HARD_CHECK(std::rename(tmp_path.c_str(), out_path.c_str()) == 0, "atomic rename shard file failed");
}

static void run_shard_cmd(int shard_id, int total_shards, bool ray_on, bool b2_on, bool ma_on, const std::string& out_path) {
    HARD_CHECK(shard_id >= 0 && shard_id < total_shards && total_shards >= 1, "bad shard args");
    auto pairs = get_canonical_case000_pairs();
    auto t0 = std::chrono::steady_clock::now();
    double c0 = proc_cpu_sec();

    QAccumulator acc_sc[2];
    u256 no_ma_raw, with_ma_raw;
    u256 S_no_ma[9], S_with_ma[9];
    double wall_s2 = 0.0;
    static constexpr size_t ACC_FLUSH_CELLS = 15000000;
    auto make_flush = [&](int sc) {
        return [&, sc](QAccumulator& wb_acc) {
            if (!b2_on || wb_acc.total_cells() < ACC_FLUSH_CELLS) return;
            auto ts0 = std::chrono::steady_clock::now();
            if (ray_on) {
                contract_8ray_into_S(sc, ma_on, wb_acc, S_no_ma, S_with_ma);
            } else {
                ContractResult r = contract_accumulator(0, 0, 0, sc, ma_on, wb_acc);
                no_ma_raw.add_inplace(r.no_ma);
                with_ma_raw.add_inplace(r.with_ma);
            }
            wb_acc.clear();
            wall_s2 += std::chrono::duration<double>(std::chrono::steady_clock::now() - ts0).count();
        };
    };

    int n_done = 0;
    for (int i = shard_id; i < static_cast<int>(pairs.size()); i += total_shards) {
        auto [sk, sK] = pairs[i];
        TwoKingGeom g = make_twoking_geom(0, 0, 0, EpBranch{}, sk, sK, ray_on);
        HARD_CHECK(g.valid, "shard pair invalid");
        if (ray_on) run_8ray_pair_stage1(g, b2_on, ma_on, acc_sc[g.same_col], make_flush(g.same_col));
        else run_nonray_pair_stage1(g, b2_on, ma_on, acc_sc[g.same_col], make_flush(g.same_col));
        n_done++;
    }

    auto ts_end = std::chrono::steady_clock::now();
    if (ray_on) {
        for (int sc = 0; sc < 2; ++sc) {
            if (!acc_sc[sc].buckets.empty()) {
                contract_8ray_into_S(sc, ma_on, acc_sc[sc], S_no_ma, S_with_ma);
                acc_sc[sc].clear();
            }
        }
        no_ma_raw = alt_sum_9(S_no_ma);
        with_ma_raw = ma_on ? alt_sum_9(S_with_ma) : no_ma_raw;
    } else {
        for (int sc = 0; sc < 2; ++sc) {
            if (!acc_sc[sc].buckets.empty()) {
                ContractResult r = contract_accumulator(0, 0, 0, sc, ma_on, acc_sc[sc]);
                no_ma_raw.add_inplace(r.no_ma);
                with_ma_raw.add_inplace(r.with_ma);
                acc_sc[sc].clear();
            }
        }
    }
    auto t2 = std::chrono::steady_clock::now();
    wall_s2 += std::chrono::duration<double>(t2 - ts_end).count();
    double dt_tot = std::chrono::duration<double>(t2 - t0).count();
    double dt1 = dt_tot - wall_s2;
    double dt2 = wall_s2;
    double cpu = proc_cpu_sec() - c0;

    std::ostringstream oss;
    oss << "{\n"
        << "  \"unit_kind\": \"case000_shard\",\n"
        << "  \"wc\": \"-\",\n"
        << "  \"bc\": \"-\",\n"
        << "  \"fixp\": 0,\n"
        << "  \"shard_id\": " << shard_id << ",\n"
        << "  \"total_shards\": " << total_shards << ",\n"
        << "  \"symmetry_weight\": 2,\n"
        << "  \"ray_on\": " << (ray_on ? "true" : "false") << ",\n"
        << "  \"b2_on\": " << (b2_on ? "true" : "false") << ",\n"
        << "  \"ma_on\": " << (ma_on ? "true" : "false") << ",\n"
        << "  \"n_eval_pairs\": " << n_done << ",\n"
        << "  \"wtm_raw_no_ma\": \"" << no_ma_raw.to_str() << "\",\n"
        << "  \"wtm_raw_with_ma\": \"" << with_ma_raw.to_str() << "\",\n"
        << "  \"wtm_weighted_no_ma\": \"" << no_ma_raw.mul_u64(2).to_str() << "\",\n"
        << "  \"wtm_weighted_with_ma\": \"" << with_ma_raw.mul_u64(2).to_str() << "\",\n";
    if (ray_on) {
        oss << "  \"S_raw_no_ma\": [";
        for (int k = 0; k <= 8; ++k) oss << (k ? ", " : "") << "\"" << S_no_ma[k].to_str() << "\"";
        oss << "],\n  \"S_raw_with_ma\": [";
        for (int k = 0; k <= 8; ++k) oss << (k ? ", " : "") << "\"" << S_with_ma[k].to_str() << "\"";
        oss << "],\n";
    }
    oss << "  \"stage1_wall_sec\": " << std::fixed << std::setprecision(3) << dt1 << ",\n"
        << "  \"stage2_wall_sec\": " << std::fixed << std::setprecision(3) << dt2 << ",\n"
        << "  \"cpu_sec\": " << std::fixed << std::setprecision(3) << cpu << "\n"
        << "}\n";

    std::string payload = oss.str();
    write_atomic_json(out_path, payload);
    std::printf("%s", payload.c_str());
    std::fflush(stdout);
}

static void run_subcase_shard_cmd(int wc, int bc, int fixp, int shard_id, int total_shards,
                                  bool b2_on, bool ma_on, const std::string& out_path)
{
    HARD_CHECK(!(wc == 0 && bc == 0 && fixp == 0), "use --shard for case 000");
    HARD_CHECK(shard_id >= 0 && shard_id < total_shards && total_shards >= 1, "bad subcase-shard args");
    auto t0 = std::chrono::steady_clock::now();
    double c0 = proc_cpu_sec();
    int fixwr = (wc == 3) ? 2 : (wc > 0 ? 1 : 0);
    int fixbr = (bc == 3) ? 2 : (bc > 0 ? 1 : 0);
    u64 mult = (wc == 0 && bc == 0 && fixp == 1) ? 2ULL : 1ULL;

    std::vector<EpBranch> eps = (fixp == 1) ? get_all_ep_branches() : std::vector<EpBranch>{EpBranch{}};
    if (mult == 2ULL) {
        std::vector<EpBranch> half;
        for (const auto& ep : eps) if (ep.bf <= 3) half.push_back(ep);
        eps = std::move(half);
    }

    int sk_lo = (bc != 0) ? sq_of(4, 7) : 0;
    int sk_hi = (bc != 0) ? sq_of(4, 7) : 63;
    int sK_lo = (wc != 0) ? sq_of(4, 0) : 0;
    int sK_hi = (wc != 0) ? sq_of(4, 0) : 63;

    QAccumulator acc_sc[2];
    ContractResult raw;
    double wall_s2 = 0.0;
    static constexpr size_t ACC_FLUSH_CELLS = 15000000;
    auto make_flush = [&](int sc) {
        return [&, sc](QAccumulator& wb_acc) {
            if (!b2_on || wb_acc.total_cells() < ACC_FLUSH_CELLS) return;
            auto ts0 = std::chrono::steady_clock::now();
            ContractResult r = contract_accumulator(fixwr, fixbr, fixp, sc, ma_on, wb_acc);
            raw.no_ma.add_inplace(r.no_ma);
            raw.with_ma.add_inplace(r.with_ma);
            wb_acc.clear();
            wall_s2 += std::chrono::duration<double>(std::chrono::steady_clock::now() - ts0).count();
        };
    };

    int valid_idx = 0;
    int n_done = 0;
    for (const auto& ep : eps) {
        for (int sk = sk_lo; sk <= sk_hi; ++sk) {
            for (int sK = sK_lo; sK <= sK_hi; ++sK) {
                TwoKingGeom g = make_twoking_geom(wc, bc, fixp, ep, sk, sK, false);
                if (!g.valid) continue;
                if (valid_idx % total_shards == shard_id) {
                    run_nonray_pair_stage1(g, b2_on, ma_on, acc_sc[g.same_col], make_flush(g.same_col));
                    n_done++;
                }
                valid_idx++;
            }
        }
    }

    auto ts_end = std::chrono::steady_clock::now();
    for (int sc = 0; sc < 2; ++sc) {
        if (acc_sc[sc].buckets.empty()) continue;
        ContractResult r = contract_accumulator(fixwr, fixbr, fixp, sc, ma_on, acc_sc[sc]);
        raw.no_ma.add_inplace(r.no_ma);
        raw.with_ma.add_inplace(r.with_ma);
        acc_sc[sc].clear();
    }
    auto t2 = std::chrono::steady_clock::now();
    wall_s2 += std::chrono::duration<double>(t2 - ts_end).count();
    double dt_tot = std::chrono::duration<double>(t2 - t0).count();
    double dt1 = dt_tot - wall_s2;
    double dt2 = wall_s2;
    double cpu = proc_cpu_sec() - c0;

    std::ostringstream oss;
    oss << "{\n"
        << "  \"unit_kind\": \"subcase_shard\",\n"
        << "  \"wc\": \"" << WC_NAMES[wc] << "\",\n"
        << "  \"bc\": \"" << BC_NAMES[bc] << "\",\n"
        << "  \"fixp\": " << fixp << ",\n"
        << "  \"shard_id\": " << shard_id << ",\n"
        << "  \"total_shards\": " << total_shards << ",\n"
        << "  \"symmetry_weight\": " << mult << ",\n"
        << "  \"ray_on\": false,\n"
        << "  \"b2_on\": " << (b2_on ? "true" : "false") << ",\n"
        << "  \"ma_on\": " << (ma_on ? "true" : "false") << ",\n"
        << "  \"n_eval_pairs\": " << n_done << ",\n"
        << "  \"wtm_raw_no_ma\": \"" << raw.no_ma.to_str() << "\",\n"
        << "  \"wtm_raw_with_ma\": \"" << raw.with_ma.to_str() << "\",\n"
        << "  \"wtm_weighted_no_ma\": \"" << raw.no_ma.mul_u64(mult).to_str() << "\",\n"
        << "  \"wtm_weighted_with_ma\": \"" << raw.with_ma.mul_u64(mult).to_str() << "\",\n"
        << "  \"stage1_wall_sec\": " << std::fixed << std::setprecision(3) << dt1 << ",\n"
        << "  \"stage2_wall_sec\": " << std::fixed << std::setprecision(3) << dt2 << ",\n"
        << "  \"cpu_sec\": " << std::fixed << std::setprecision(3) << cpu << "\n"
        << "}\n";

    std::string payload = oss.str();
    write_atomic_json(out_path, payload);
    std::printf("%s", payload.c_str());
    std::fflush(stdout);
}

int main(int argc, char** argv) {
    init_comb();
    init_vandermonde();
    G_DFA.build();

    if (argc < 2) {
        std::fprintf(stderr, "Usage: twoking_counter [--test-unit | --bench | --pair sk sK ... | --sk sq ... | --subcase wc bc fp ... | --nonray-all32 ... | --shard id total ...]\n");
        return 1;
    }

    std::string mode = argv[1];
    bool ray_on = false;
    bool b2_on = true;
    bool ma_on = true;
    int wc = 0, bc = 0, fixp = 0, ep_bf = -1;
    char ep_br = '-';
    std::string out_path;

    auto parse_flags = [&](int start_i) {
        for (int i = start_i; i < argc; ++i) {
            std::string a = argv[i];
            if (a == "--ray" && i + 1 < argc) { ray_on = (std::string(argv[++i]) == "on"); }
            else if (a == "--b2" && i + 1 < argc) { b2_on = (std::string(argv[++i]) == "on"); }
            else if (a == "--ma" && i + 1 < argc) { ma_on = (std::string(argv[++i]) == "on"); }
            else if (a == "--wc" && i + 1 < argc) { wc = parse_wc(argv[++i]); }
            else if (a == "--bc" && i + 1 < argc) { bc = parse_bc(argv[++i]); }
            else if (a == "--ep" && i + 1 < argc) { ep_bf = std::atoi(argv[++i]); fixp = (ep_bf >= 0) ? 1 : 0; }
            else if (a == "--branch" && i + 1 < argc) { ep_br = argv[++i][0]; }
            else if (a == "--out" && i + 1 < argc) { out_path = argv[++i]; }
            else if (a == "--profile") { G_S2PROF.enabled = true; }
            else {
                std::fprintf(stderr, "Unknown flag: %s\n", a.c_str());
                std::exit(1);
            }
        }
    };

    if (mode == "--test-unit") {
        run_unit_tests();
    } else if (mode == "--bench") {
        run_bench_cmd();
    } else if (mode == "--pair") {
        HARD_CHECK(argc >= 4, "--pair needs sk sK");
        int sk = parse_sq(argv[2]);
        int sK = parse_sq(argv[3]);
        parse_flags(4);
        eval_single_pair_cmd(wc, bc, fixp, ep_bf, ep_br, sk, sK, ray_on, b2_on, ma_on);
    } else if (mode == "--sk") {
        HARD_CHECK(argc >= 3, "--sk needs sq");
        int sk = parse_sq(argv[2]);
        parse_flags(3);
        eval_sk_family_cmd(sk, ray_on, b2_on, ma_on);
    } else if (mode == "--subcase") {
        HARD_CHECK(argc >= 5, "--subcase needs wc bc fixp");
        int swc = parse_wc(argv[2]);
        int sbc = parse_bc(argv[3]);
        int sfp = std::atoi(argv[4]);
        parse_flags(5);
        eval_nonray_subcase(swc, sbc, sfp, b2_on, ma_on, true);
    } else if (mode == "--nonray-all32") {
        parse_flags(2);
        run_all32_nonray_cmd(b2_on, ma_on);
    } else if (mode == "--shard") {
        HARD_CHECK(argc >= 4, "--shard needs id total");
        int sid = std::atoi(argv[2]);
        int stot = std::atoi(argv[3]);
        parse_flags(4);
        run_shard_cmd(sid, stot, ray_on, b2_on, ma_on, out_path);
    } else if (mode == "--subcase-shard") {
        HARD_CHECK(argc >= 7, "--subcase-shard needs wc bc fixp id total");
        int swc = parse_wc(argv[2]);
        int sbc = parse_bc(argv[3]);
        int sfp = std::atoi(argv[4]);
        int sid = std::atoi(argv[5]);
        int stot = std::atoi(argv[6]);
        parse_flags(7);
        run_subcase_shard_cmd(swc, sbc, sfp, sid, stot, b2_on, ma_on, out_path);
    } else {
        std::fprintf(stderr, "Unknown mode: %s\n", mode.c_str());
        return 1;
    }
    return 0;
}
