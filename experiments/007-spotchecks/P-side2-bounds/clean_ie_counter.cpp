/*
 * V-P (verifier-bounds) Clean-Room Exact Counter (clean_ie_counter.cpp)
 *
 * Completely independent implementation written from first principles BEFORE
 * reading experiments/033-local-bonf2-bound/.
 *
 * Architectural differences from notes/overlooked-ideas.md §2.2:
 *   1. Piece placement uses Signed Inclusion-Exclusion over forbidden zone
 *      violations (u1, u2, u3) in (Z1, Z2, Z3) rather than positive sequential
 *      placement (d2, d1, d3, t3, r3).
 *   2. Pawn DP is a direct 64-square coordinate-based per-file generating
 *      function with explicit square statuses (FREE, NO_PAWN, NO_WPAWN,
 *      FIXED_WP, FIXED_BP) and zero hardcoded epWxBw/epWxBb lookup tables.
 *   3. All 14 ordered adjacent EP placements (wf, bf) and all 64 king squares
 *      (unless --half-lr is requested) are evaluated explicitly from real
 *      coordinates (no parity-class shortcuts).
 *   4. Exact two's-complement SInt<4> (256-bit) and SInt<6> (384-bit) signed
 *      integers with strict runtime overflow assertions and exact divisibility
 *      checks by (16!)^2.
 *
 * Compute budget compliance:
 *   - Single-threaded (1 thread).
 *   - Calls SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)
 *     immediately on startup.
 */

#include <windows.h>
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>

using u64 = uint64_t;
using i64 = int64_t;
using u128 = unsigned __int128;
using i128 = __int128;

// ---------------------------------------------------------------------------
// Exact Signed Fixed-Width Integers SInt<N> (64*N bits, two's complement)
// with strict runtime overflow checking.
// ---------------------------------------------------------------------------
template <int N>
struct SInt {
    u64 d[N];

    SInt() { for (int i = 0; i < N; ++i) d[i] = 0; }
    static SInt from_i64(i64 v) {
        SInt r;
        r.d[0] = (u64)v;
        u64 fill = (v < 0) ? ~0ULL : 0ULL;
        for (int i = 1; i < N; ++i) r.d[i] = fill;
        return r;
    }
    static SInt from_u64(u64 v) {
        SInt r;
        r.d[0] = v;
        for (int i = 1; i < N; ++i) r.d[i] = 0;
        return r;
    }
    static SInt from_u128(u128 v) {
        static_assert(N >= 3);
        SInt r;
        r.d[0] = (u64)v;
        r.d[1] = (u64)(v >> 64);
        for (int i = 2; i < N; ++i) r.d[i] = 0;
        return r;
    }
    template <int M>
    static SInt widen(const SInt<M>& x) {
        static_assert(N >= M);
        SInt r;
        for (int i = 0; i < M; ++i) r.d[i] = x.d[i];
        u64 fill = x.is_neg() ? ~0ULL : 0ULL;
        for (int i = M; i < N; ++i) r.d[i] = fill;
        return r;
    }

    inline bool is_neg() const { return (d[N - 1] >> 63) != 0; }
    inline bool is_zero() const {
        u64 x = 0;
        for (int i = 0; i < N; ++i) x |= d[i];
        return x == 0;
    }

    SInt neg() const {
        // Check not MIN_VAL
        bool is_min = (d[N - 1] == (1ULL << 63));
        for (int i = 0; i < N - 1; ++i) is_min = is_min && (d[i] == 0);
        if (is_min) {
            std::cerr << "FATAL: SInt<" << N << ">::neg() overflow on MIN_VAL\n";
            std::abort();
        }
        SInt r;
        u128 carry = 1;
        for (int i = 0; i < N; ++i) {
            u128 v = (u128)(~d[i]) + carry;
            r.d[i] = (u64)v;
            carry = v >> 64;
        }
        return r;
    }

    inline void add_assign(const SInt& b) {
        bool an = is_neg();
        bool bn = b.is_neg();
        u128 carry = 0;
        for (int i = 0; i < N; ++i) {
            u128 v = (u128)d[i] + b.d[i] + carry;
            d[i] = (u64)v;
            carry = v >> 64;
        }
        if (an == bn && is_neg() != an) {
            std::cerr << "FATAL: SInt<" << N << "> add overflow!\n";
            std::abort();
        }
    }

    inline void sub_assign(const SInt& b) {
        bool an = is_neg();
        bool bn = b.is_neg();
        u128 borrow = 0;
        for (int i = 0; i < N; ++i) {
            u128 ai = d[i];
            u128 bi = (u128)b.d[i] + borrow;
            if (ai >= bi) {
                d[i] = (u64)(ai - bi);
                borrow = 0;
            } else {
                d[i] = (u64)((((u128)1 << 64) + ai) - bi);
                borrow = 1;
            }
        }
        if (an != bn && is_neg() != an) {
            std::cerr << "FATAL: SInt<" << N << "> sub overflow!\n";
            std::abort();
        }
    }

    static SInt mul_u64_mag(const SInt& mag, u64 m) {
        SInt r;
        u128 carry = 0;
        for (int i = 0; i < N; ++i) {
            u128 prod = (u128)mag.d[i] * m + carry;
            r.d[i] = (u64)prod;
            carry = prod >> 64;
        }
        if (carry != 0 || r.is_neg()) {
            std::cerr << "FATAL: SInt<" << N << "> mul_u64 overflow!\n";
            std::abort();
        }
        return r;
    }

    SInt mul_u64(u64 m) const {
        if (m == 0 || is_zero()) return SInt();
        if (!is_neg()) return mul_u64_mag(*this, m);
        return mul_u64_mag(this->neg(), m).neg();
    }

    SInt mul_i64(i64 m) const {
        if (m == 0 || is_zero()) return SInt();
        bool neg_res = is_neg() ^ (m < 0);
        SInt mag = is_neg() ? this->neg() : *this;
        u64 um = (m < 0) ? (u64)(-(i128)m) : (u64)m;
        SInt prod = mul_u64_mag(mag, um);
        return neg_res ? prod.neg() : prod;
    }

    SInt mul_u128(u128 m) const {
        if (m == 0 || is_zero()) return SInt();
        bool neg_res = is_neg();
        SInt mag = neg_res ? this->neg() : *this;
        u64 lo = (u64)m;
        u64 hi = (u64)(m >> 64);
        if (hi == 0) {
            SInt prod = mul_u64_mag(mag, lo);
            return neg_res ? prod.neg() : prod;
        }
        // Full magnitude product into N+2 limbs, verify top 2 limbs == 0 and MSB == 0
        u64 out[N + 2] = {};
        for (int i = 0; i < N; ++i) {
            if (mag.d[i] == 0) continue;
            u128 p0 = (u128)mag.d[i] * lo + out[i];
            out[i] = (u64)p0;
            u128 p1 = (u128)mag.d[i] * hi + (p0 >> 64) + out[i + 1];
            out[i + 1] = (u64)p1;
            u128 c = p1 >> 64;
            int k = i + 2;
            while (c != 0) {
                if (k >= N + 2) {
                    std::cerr << "FATAL: SInt<" << N << "> mul_u128 carry overflow!\n";
                    std::abort();
                }
                u128 s = (u128)out[k] + c;
                out[k] = (u64)s;
                c = s >> 64;
                ++k;
            }
        }
        if (out[N] != 0 || out[N + 1] != 0 || (out[N - 1] >> 63) != 0) {
            std::cerr << "FATAL: SInt<" << N << "> mul_u128 overflow!\n";
            std::abort();
        }
        SInt r;
        for (int i = 0; i < N; ++i) r.d[i] = out[i];
        return neg_res ? r.neg() : r;
    }

    // Exact non-negative division by u64 (asserts non-negative and remainder == 0)
    SInt div_exact_u64(u64 q) const {
        if (is_neg()) {
            std::cerr << "FATAL: SInt<" << N << "> div_exact_u64 on negative value: " << to_string() << "\n";
            std::abort();
        }
        SInt r;
        u128 rem = 0;
        for (int i = N - 1; i >= 0; --i) {
            u128 cur = (rem << 64) | d[i];
            r.d[i] = (u64)(cur / q);
            rem = cur % q;
        }
        if (rem != 0) {
            std::cerr << "FATAL: SInt<" << N << "> non-zero remainder " << (u64)rem << " on div_exact_u64(" << q << ")\n";
            std::abort();
        }
        return r;
    }

    std::string to_string() const {
        if (is_zero()) return "0";
        bool neg_v = is_neg();
        SInt tmp = neg_v ? this->neg() : *this;
        const u64 BASE = 1000000000000000000ULL; // 10^18
        std::vector<u64> chunks;
        while (!tmp.is_zero()) {
            u128 rem = 0;
            for (int i = N - 1; i >= 0; --i) {
                u128 cur = (rem << 64) | tmp.d[i];
                tmp.d[i] = (u64)(cur / BASE);
                rem = cur % BASE;
            }
            chunks.push_back((u64)rem);
        }
        std::ostringstream oss;
        if (neg_v) oss << '-';
        oss << chunks.back();
        for (int i = (int)chunks.size() - 2; i >= 0; --i) {
            char buf[32];
            std::snprintf(buf, sizeof(buf), "%018llu", (unsigned long long)chunks[i]);
            oss << buf;
        }
        return oss.str();
    }

    bool operator==(const SInt& o) const {
        for (int i = 0; i < N; ++i) if (d[i] != o.d[i]) return false;
        return true;
    }
};

using Int256 = SInt<4>;
using Int384 = SInt<6>;

static constexpr u64 F16 = 20922789888000ULL; // 16!

static u64 FACT[21];
static u64 COMB[33][33];
static u128 FP_U128[65][33]; // fp(n, k) fits in u128 for k <= 20? Wait: fp(63, 20) ~ 1e35 < 3.4e38 (u128!).
// For k > 20, we compute via Int256 directly!
static Int256 FP_I256[65][33];

static void init_comb() {
    FACT[0] = 1;
    for (int i = 1; i <= 20; ++i) FACT[i] = FACT[i - 1] * (u64)i;
    assert(FACT[16] == F16);
    for (int n = 0; n <= 32; ++n) {
        COMB[n][0] = 1;
        for (int k = 1; k <= n; ++k) {
            COMB[n][k] = COMB[n - 1][k - 1] + COMB[n - 1][k];
        }
    }
    for (int n = 0; n <= 64; ++n) {
        FP_I256[n][0] = Int256::from_u64(1);
        FP_U128[n][0] = 1;
        for (int k = 1; k <= 32; ++k) {
            if (k > n) {
                FP_I256[n][k] = Int256();
                FP_U128[n][k] = 0;
            } else {
                FP_I256[n][k] = FP_I256[n][k - 1].mul_u64((u64)(n - k + 1));
                if (k <= 20) {
                    FP_U128[n][k] = FP_U128[n][k - 1] * (u128)(n - k + 1);
                } else {
                    FP_U128[n][k] = 0; // unused above k=20
                }
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Chess coordinate & geometry helpers (f in 0..7 = a..h, r in 1..8)
// light(f, r) == 1 iff (f + r) % 2 == 0  (a1=(0,1) dark=0, h1=(7,1) light=1)
// ---------------------------------------------------------------------------
static inline int sq_light(int f, int r) { return ((f + r) & 1) == 0 ? 1 : 0; }
static inline int sq_id(int f, int r) { return (r - 1) * 8 + f; }
static inline std::string sq_name(int f, int r) {
    std::string s;
    s.push_back((char)('a' + f));
    s.push_back((char)('0' + r));
    return s;
}
static inline bool parse_sq(const std::string& s, int& f, int& r) {
    if (s.size() != 2) return false;
    f = s[0] - 'a';
    r = s[1] - '0';
    return (f >= 0 && f < 8 && r >= 1 && r <= 8);
}

enum Mode { MODE_BC = 0, MODE_ADJK = 1, MODE_LOCAL = 2 };
enum Variant { VAR_HEAD = 0, VAR_CPR = 1 };
enum PawnStatus { PS_FREE = 0, PS_NO_PAWN = 1, PS_NO_WPAWN = 2, PS_FIXED_WP = 3, PS_FIXED_BP = 4 };

static const int ORTH_DF[4] = {-1, 1, 0, 0};
static const int ORTH_DR[4] = {0, 0, -1, 1};
static const int DIAG_DF[4] = {-1, -1, 1, 1};
static const int DIAG_DR[4] = {-1, 1, -1, 1};
static const int RAY_DF[8]  = {-1, 1, 0, 0, -1, -1, 1, 1};
static const int RAY_DR[8]  = {0, 0, -1, 1, -1, 1, -1, 1};

static inline int zone_of(int f, int r, int fk, int rk) {
    int df = std::abs(f - fk);
    int dr = std::abs(r - rk);
    if (df + dr == 1) return 1;
    if (df == 1 && dr == 1) return 2;
    if ((df == 1 && dr == 2) || (df == 2 && dr == 1)) return 3;
    return 0;
}

// ---------------------------------------------------------------------------
// White & Black Army Tables for Signed Inclusion-Exclusion
// ---------------------------------------------------------------------------
struct WKey {
    uint8_t aW, b1, b2, oW;
};
struct WEntry {
    uint16_t id;
    u64 w_mag; // |w|; sign is always (-1)^(u1 + u2 + u3)
};

struct WhiteIETable {
    // Distinct (aW, b1, b2, oW) per wp (sorted by aW)
    std::vector<WKey> uniq_keys[9];
    // Indexed by [wp][uidx(u1, u2, u3)] -> (id in uniq_keys[wp], w_mag)
    std::vector<WEntry> buckets[9][225];
    int max_u1 = 0, max_u2 = 0, max_u3 = 0;

    static inline int uidx(int u1, int u2, int u3) { return (u1 * 5 + u2) * 9 + u3; }

    void build(int fixwr, int fixp, Mode mode, int fQ, int fR, int fBc) {
        for (int p = 0; p < 9; ++p) {
            uniq_keys[p].clear();
            for (int u = 0; u < 225; ++u) buckets[p][u].clear();
        }

        int urW = 2 - fixwr;
        int fixwk = (fixwr > 0) ? 1 : 0;
        int kW = 1 - fixwk;
        int np = 8 - fixp;

        if (mode == MODE_BC) { max_u1 = 0; max_u2 = 0; max_u3 = 0; }
        else if (mode == MODE_ADJK) { max_u1 = kW; max_u2 = kW; max_u3 = 0; }
        else { max_u1 = 4; max_u2 = 4; max_u3 = 8; }

        // Temporary maps per (wp, u_idx) keyed by packed (aW, b1, b2, oW)
        std::vector<std::unordered_map<uint32_t, i64>> maps(9 * 225);

        for (int q = fQ; q <= 1 + np; ++q) {
            int pq = std::max(q - 1, 0);
            for (int r = fR; r <= urW + np; ++r) {
                int pr = pq + std::max(r - urW, 0);
                if (pr > np) continue;
                for (int b1 = fBc; b1 <= 1 + np; ++b1) {
                    int pb1 = pr + std::max(b1 - 1, 0);
                    if (pb1 > np) continue;
                    for (int b2 = 0; b2 <= 1 + np; ++b2) {
                        int pb2 = pb1 + std::max(b2 - 1, 0);
                        if (pb2 > np) continue;
                        for (int n = 0; n <= 2 + np; ++n) {
                            int proms = pb2 + std::max(n - 2, 0);
                            if (proms > np) continue;

                            int pcs_full = kW + q + r + b1 + b2 + n;
                            int aW = proms + pcs_full;
                            int qU = q - fQ;
                            int rU = r - fR;
                            int b1U = b1 - fBc;
                            int b2U = b2;
                            int nU = n;
                            int sKQ = kW + qU;
                            int oW_base = sKQ + rU + nU;
                            int max_p = np - proms;

                            if (mode == MODE_BC) {
                                u64 denom = FACT[kW] * FACT[qU] * FACT[rU] * FACT[b1U] * FACT[b2U] * FACT[nU];
                                assert(F16 % denom == 0);
                                i64 w = (i64)(F16 / denom);
                                uint32_t key = ((uint32_t)aW << 18) | ((uint32_t)b1U << 12) | ((uint32_t)b2U << 6) | (uint32_t)oW_base;
                                for (int p = 0; p <= max_p; ++p) maps[p * 225 + 0][key] += w;
                            } else if (mode == MODE_ADJK) {
                                u64 denom = FACT[kW] * FACT[qU] * FACT[rU] * FACT[b1U] * FACT[b2U] * FACT[nU];
                                assert(F16 % denom == 0);
                                i64 w = (i64)(F16 / denom);
                                uint32_t key0 = ((uint32_t)aW << 18) | ((uint32_t)b1U << 12) | ((uint32_t)b2U << 6) | (uint32_t)oW_base;
                                for (int p = 0; p <= max_p; ++p) maps[p * 225 + uidx(0, 0, 0)][key0] += w;
                                if (kW == 1) {
                                    uint32_t key1 = ((uint32_t)aW << 18) | ((uint32_t)b1U << 12) | ((uint32_t)b2U << 6) | (uint32_t)(oW_base - 1);
                                    for (int p = 0; p <= max_p; ++p) {
                                        maps[p * 225 + uidx(1, 0, 0)][key1] -= w;
                                        maps[p * 225 + uidx(0, 1, 0)][key1] -= w;
                                    }
                                }
                            } else {
                                // Full 5-zone signed Inclusion-Exclusion
                                u64 kq_split = COMB[sKQ][kW];
                                int u1_hi = std::min(4, sKQ + rU);
                                int u2_hi = std::min(4, sKQ + b1U);
                                int u3_hi = std::min(8, nU);
                                for (int u1 = 0; u1 <= u1_hi; ++u1) {
                                    for (int u2 = 0; u2 <= u2_hi; ++u2) {
                                        for (int u3 = 0; u3 <= u3_hi; ++u3) {
                                            int sign = ((u1 + u2 + u3) & 1) ? -1 : 1;
                                            int n_rem = nU - u3;
                                            u64 fn_b2 = FACT[n_rem] * FACT[b2U];
                                            int uid = uidx(u1, u2, u3);
                                            int v1_lo = std::max(0, u1 - rU);
                                            int v1_hi = std::min(u1, sKQ);
                                            for (int v1_kq = v1_lo; v1_kq <= v1_hi; ++v1_kq) {
                                                int v1_r = u1 - v1_kq;
                                                int r_rem = rU - v1_r;
                                                u64 w1 = COMB[u1][v1_kq];
                                                int v2_lo = std::max(0, u2 - b1U);
                                                int v2_hi = std::min(u2, sKQ - v1_kq);
                                                for (int v2_kq = v2_lo; v2_kq <= v2_hi; ++v2_kq) {
                                                    int v2_b = u2 - v2_kq;
                                                    int b1_rem = b1U - v2_b;
                                                    int sKQ_rem = sKQ - v1_kq - v2_kq;
                                                    int oW_rem = sKQ_rem + r_rem + n_rem;
                                                    u64 denom = fn_b2 * FACT[sKQ_rem] * FACT[r_rem] * FACT[b1_rem];
                                                    assert(F16 % denom == 0);
                                                    u64 mag = (F16 / denom) * kq_split * w1 * COMB[u2][v2_kq];
                                                    i64 w = sign * (i64)mag;
                                                    uint32_t key = ((uint32_t)aW << 18) | ((uint32_t)b1_rem << 12) | ((uint32_t)b2U << 6) | (uint32_t)oW_rem;
                                                    for (int p = 0; p <= max_p; ++p) {
                                                        maps[p * 225 + uid][key] += w;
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
        }

        for (int p = 0; p <= np; ++p) {
            // Collect all distinct keys across all 225 u-buckets for this wp
            std::vector<uint32_t> all_k;
            for (int uid = 0; uid < 225; ++uid) {
                for (auto& kv : maps[p * 225 + uid]) {
                    if (kv.second != 0) all_k.push_back(kv.first);
                }
            }
            std::sort(all_k.begin(), all_k.end());
            all_k.erase(std::unique(all_k.begin(), all_k.end()), all_k.end());
            assert(all_k.size() < 65536);

            std::unordered_map<uint32_t, uint16_t> k2id;
            k2id.reserve(all_k.size() * 2 + 1);
            uniq_keys[p].reserve(all_k.size());
            for (size_t i = 0; i < all_k.size(); ++i) {
                uint32_t k = all_k[i];
                k2id[k] = (uint16_t)i;
                uniq_keys[p].push_back({
                    (uint8_t)((k >> 18) & 63),
                    (uint8_t)((k >> 12) & 63),
                    (uint8_t)((k >> 6) & 63),
                    (uint8_t)(k & 63)
                });
            }

            for (int uid = 0; uid < 225; ++uid) {
                int u3 = uid % 9;
                int tmp_u = uid / 9;
                int u2 = tmp_u % 5;
                int u1 = tmp_u / 5;
                bool expect_neg = (((u1 + u2 + u3) & 1) != 0);
                auto& mp = maps[p * 225 + uid];
                auto& vec = buckets[p][uid];
                vec.reserve(mp.size());
                for (auto& kv : mp) {
                    if (kv.second == 0) continue;
                    assert((kv.second < 0) == expect_neg);
                    u64 wmag = expect_neg ? (u64)(-kv.second) : (u64)kv.second;
                    vec.push_back({k2id[kv.first], wmag});
                }
                std::sort(vec.begin(), vec.end(), [](const WEntry& a, const WEntry& b) {
                    return a.id < b.id;
                });
            }
        }
    }
};

struct BEntry {
    uint8_t aB, pcsU, b1, b2, oB;
    u64 w; // F16 / (q! r! b1! b2! n!)
};

struct BlackTable {
    // Collapsed Black armies per bp in 0..8
    std::vector<BEntry> by_bp[9];
    // For a single bp, we build B_eq[aB][oW'][Rc][Ropp] and B_le[aB][oW'][Rc][Ropp]
    // aB in 0..25 (26), oW' in 0..16 (17), Rc in 0..32 (33), Ropp in 0..32 (33)
    static constexpr int MAX_AB = 26;
    static constexpr int MAX_OW = 17;
    static constexpr int MAX_R = 33;

    mutable bool bp_ready[9] = {};
    mutable std::vector<Int256> B_eq_cache[9];
    mutable std::vector<Int256> B_le_cache[9];

    void clear_cache() {
        for (int p = 0; p < 9; ++p) {
            bp_ready[p] = false;
            B_eq_cache[p].clear();
            B_le_cache[p].clear();
        }
    }

    void build(int fixbr, int fixp) {
        clear_cache();
        for (int p = 0; p < 9; ++p) by_bp[p].clear();
        int urB = 2 - fixbr;
        int fixbk = (fixbr > 0) ? 1 : 0;
        int kB_orig = 1 - fixbk;
        int np = 8 - fixp;

        std::unordered_map<uint64_t, u64> maps[9];
        for (int q = 0; q <= 1 + np; ++q) {
            int pq = std::max(q - 1, 0);
            for (int r = 0; r <= urB + np; ++r) {
                int pr = pq + std::max(r - urB, 0);
                if (pr > np) continue;
                for (int b1 = 0; b1 <= 1 + np; ++b1) {
                    int pb1 = pr + std::max(b1 - 1, 0);
                    if (pb1 > np) continue;
                    for (int b2 = 0; b2 <= 1 + np; ++b2) {
                        int pb2 = pb1 + std::max(b2 - 1, 0);
                        if (pb2 > np) continue;
                        for (int n = 0; n <= 2 + np; ++n) {
                            int proms = pb2 + std::max(n - 2, 0);
                            if (proms > np) continue;
                            int pcsU = q + r + b1 + b2 + n;
                            int aB = proms + kB_orig + pcsU;
                            int oB = q + r + n;
                            u64 denom = FACT[q] * FACT[r] * FACT[b1] * FACT[b2] * FACT[n];
                            assert(F16 % denom == 0);
                            u64 w = F16 / denom;
                            uint64_t key = ((uint64_t)aB << 24) | ((uint64_t)pcsU << 18) | ((uint64_t)b1 << 12) | ((uint64_t)b2 << 6) | (uint64_t)oB;
                            for (int p = 0; p <= np - proms; ++p) {
                                maps[p][key] += w;
                            }
                        }
                    }
                }
            }
        }
        for (int p = 0; p <= np; ++p) {
            by_bp[p].reserve(maps[p].size());
            for (auto& kv : maps[p]) {
                BEntry e;
                e.aB = (uint8_t)((kv.first >> 24) & 63);
                e.pcsU = (uint8_t)((kv.first >> 18) & 63);
                e.b1 = (uint8_t)((kv.first >> 12) & 63);
                e.b2 = (uint8_t)((kv.first >> 6) & 63);
                e.oB = (uint8_t)(kv.first & 63);
                e.w = kv.second;
                by_bp[p].push_back(e);
            }
        }
    }

    // Build B_eq and B_le for a given bp into flat vectors of size MAX_AB * MAX_OW * MAX_R * MAX_R
    static inline size_t idx4(int aB, int oW, int rc, int ro) {
        return (((size_t)aB * MAX_OW + oW) * MAX_R + rc) * MAX_R + ro;
    }

    void ensure_bp_tables(int bp) const {
        if (bp_ready[bp]) return;
        build_bp_tables(bp, B_eq_cache[bp], B_le_cache[bp]);
        bp_ready[bp] = true;
    }

    void build_bp_tables(int bp, std::vector<Int256>& B_eq, std::vector<Int256>& B_le) const {
        const size_t SZ = (size_t)MAX_AB * MAX_OW * MAX_R * MAX_R;
        B_eq.assign(SZ, Int256());
        B_le.assign(SZ, Int256());

        // First compute B_val[aB, pcsU][rc][ro] for the <= 64 distinct (aB, pcsU) pairs
        std::map<std::pair<int, int>, std::vector<BEntry>> grp;
        for (const auto& e : by_bp[bp]) {
            grp[{e.aB, e.pcsU}].push_back(e);
        }

        std::vector<Int256> bval(MAX_R * MAX_R);
        for (const auto& kv : grp) {
            int aB = kv.first.first;
            int pcsU = kv.first.second;
            std::fill(bval.begin(), bval.end(), Int256());
            for (int rc = 0; rc < MAX_R; ++rc) {
                for (int ro = 0; ro < MAX_R; ++ro) {
                    int rsum = rc + ro;
                    if (rsum < pcsU) continue;
                    Int256 acc;
                    for (const auto& e : kv.second) {
                        if (e.b1 > rc || e.b2 > ro) continue;
                        u128 fb = FP_U128[rc][e.b1] * FP_U128[ro][e.b2]; // b1<=9, b2<=9 -> <= 32^18? Wait: 32!/23! = 1.07e13, sq = 1.15e26 < 3.4e38 (u128!)
                        // Verify no u128 overflow: max fp(32, 9) = 10729097856000 (~1.07e13), product <= 1.15e26 << 3.4e38!
                        Int256 t = FP_I256[rsum - e.b1 - e.b2][e.oB];
                        t = t.mul_u128(fb);
                        t = t.mul_u64(e.w);
                        acc.add_assign(t);
                    }
                    bval[rc * MAX_R + ro] = acc;
                }
            }
            for (int rc = 0; rc < MAX_R; ++rc) {
                for (int ro = 0; ro < MAX_R; ++ro) {
                    const Int256& bv = bval[rc * MAX_R + ro];
                    if (bv.is_zero()) continue;
                    int rem = rc + ro - pcsU;
                    for (int oW = 0; oW < MAX_OW && oW <= rem; ++oW) {
                        // fp(rem, oW) for oW <= 16 fits in u128!
                        Int256 term = bv.mul_u128(FP_U128[rem][oW]);
                        B_eq[idx4(aB, oW, rc, ro)].add_assign(term);
                    }
                }
            }
        }

        // Prefix sums over aB -> B_le
        for (int oW = 0; oW < MAX_OW; ++oW) {
            for (int rc = 0; rc < MAX_R; ++rc) {
                for (int ro = 0; ro < MAX_R; ++ro) {
                    Int256 run;
                    for (int aB = 0; aB < MAX_AB; ++aB) {
                        run.add_assign(B_eq[idx4(aB, oW, rc, ro)]);
                        B_le[idx4(aB, oW, rc, ro)] = run;
                    }
                }
            }
        }
    }
};

// ---------------------------------------------------------------------------
// Coordinate-Based Per-File Pawn DP + Binomial Moment Transform
// ---------------------------------------------------------------------------
struct BoardConfig {
    int fk, rk;
    int fixwr, fixbr, fixp;
    int wf = -1, bf = -1; // valid when fixp == 1
    Mode mode = MODE_LOCAL;
    Variant variant = VAR_HEAD;
    std::vector<std::pair<int, int>> fixed_castle; // castling fixed squares EXCLUDING sk
    std::vector<std::pair<int, int>> extra_blocked; // ray forced-empty & fixed distant checker squares
};

// Key for aggregated moments M[wp][bp][opp] -> map of packed (u1, u2, u3, Xc, Xopp) -> u128
struct MomentKey {
    uint8_t u1, u2, u3, xc, xopp;
};

static inline uint32_t pack_mkey(int u1, int u2, int u3, int xc, int xopp) {
    return ((uint32_t)u1 << 20) | ((uint32_t)u2 << 16) | ((uint32_t)u3 << 12) | ((uint32_t)xc << 6) | (uint32_t)xopp;
}

using MomentGrid = std::array<std::array<std::array<std::unordered_map<uint32_t, u128>, 9>, 9>, 9>;

// Precomputed 4D DP for (n0, n1) unconstrained far files of parity 0 and 1
// where parity of file f relative to ck = (fk+rk)&1 is ((f ^ fk ^ rk) & 1).
// Indexed as NORMAL_FAR_DP[n0][n1][o][wp][bp][pc].
static u128 NORMAL_FAR_DP[5][5][9][9][9][17];
static bool NORMAL_FAR_READY = false;

static void init_normal_far_dp() {
    if (NORMAL_FAR_READY) return;
    // Build file states for an unconstrained file of parity p in {0, 1}
    // Here sq_light(f, r) == ck  iff  ((f + r) & 1) == ((fk + rk) & 1)  iff  ((r & 1) == p)
    struct FS4 { uint8_t o, w, b, pc; u64 cnt; };
    std::vector<FS4> fstates[2];
    for (int par = 0; par <= 1; ++par) {
        std::unordered_map<uint32_t, u64> mp;
        auto pack4 = [](int o, int w, int b, int pc) -> uint32_t {
            return (uint32_t)o | ((uint32_t)w << 2) | ((uint32_t)b << 6) | ((uint32_t)pc << 10);
        };
        std::vector<std::pair<int, int>> opts;
        opts.push_back({-1, -1});
        for (int i = 2; i <= 7; ++i)
            for (int j = i + 1; j <= 7; ++j)
                opts.push_back({i, j});
        for (auto [pi, pj] : opts) {
            int o = (pi == -1) ? 0 : 1;
            int dw = (pi == -1) ? 0 : 1;
            int db = (pi == -1) ? 0 : 1;
            int dpc = 0;
            if (pi != -1) {
                if ((pi & 1) == par) ++dpc;
                if ((pj & 1) == par) ++dpc;
            }
            std::vector<FS4> cur = {{(uint8_t)o, (uint8_t)dw, (uint8_t)db, (uint8_t)dpc, 1ULL}};
            for (int r = 2; r <= 7; ++r) {
                if (pi != -1 && r >= pi && r <= pj) continue;
                int ic = ((r & 1) == par) ? 1 : 0;
                std::vector<FS4> nxt;
                nxt.reserve(cur.size() * 3);
                for (const auto& s : cur) {
                    nxt.push_back(s);
                    nxt.push_back({s.o, s.w, (uint8_t)(s.b + 1), (uint8_t)(s.pc + ic), s.cnt});
                    nxt.push_back({s.o, (uint8_t)(s.w + 1), s.b, (uint8_t)(s.pc + ic), s.cnt});
                }
                cur.swap(nxt);
            }
            for (const auto& s : cur) mp[pack4(s.o, s.w, s.b, s.pc)] += s.cnt;
        }
        for (auto& kv : mp) {
            uint32_t k = kv.first;
            fstates[par].push_back({(uint8_t)(k & 3), (uint8_t)((k >> 2) & 15), (uint8_t)((k >> 6) & 15), (uint8_t)((k >> 10) & 15), kv.second});
        }
    }

    std::memset(NORMAL_FAR_DP, 0, sizeof(NORMAL_FAR_DP));
    NORMAL_FAR_DP[0][0][0][0][0][0] = 1;
    auto mul_one = [&](const u128 src[9][9][9][17], u128 dst[9][9][9][17], int par) {
        std::memset(dst, 0, sizeof(u128) * 9 * 9 * 9 * 17);
        for (int o = 0; o <= 8; ++o)
            for (int w = 0; w <= 8; ++w)
                for (int b = 0; b <= 8; ++b)
                    for (int pc = 0; pc <= w + b; ++pc) {
                        u128 v = src[o][w][b][pc];
                        if (!v) continue;
                        for (const auto& s : fstates[par]) {
                            int no = o + s.o, nw = w + s.w, nb = b + s.b;
                            if (no > 8 || nw > 8 || nb > 8) continue;
                            dst[no][nw][nb][pc + s.pc] += v * (u128)s.cnt;
                        }
                    }
    };
    for (int n0 = 0; n0 <= 4; ++n0) {
        if (n0 > 0) mul_one(NORMAL_FAR_DP[n0 - 1][0], NORMAL_FAR_DP[n0][0], 0);
        for (int n1 = 1; n1 <= 4; ++n1) {
            mul_one(NORMAL_FAR_DP[n0][n1 - 1], NORMAL_FAR_DP[n0][n1], 1);
        }
    }
    NORMAL_FAR_READY = true;
}

// Compute pawn DP and ADD its binomial moments (reindexed by Xc = Fc - u2, Xopp = Fopp - u1 - u3)
// into agg[wp][bp][opp][packed_mkey] (with optional integer multiplier `mult`).
static bool add_board_moments(
    const BoardConfig& cfg,
    int mult,
    MomentGrid& agg
) {
    init_normal_far_dp();
    int fk = cfg.fk, rk = cfg.rk;
    int ck = sq_light(fk, rk);
    int np = 8 - cfg.fixp;

    bool blocked[8][9] = {};
    blocked[fk][rk] = true;
    for (auto [f, r] : cfg.fixed_castle) {
        if (f == fk && r == rk) return false;
        blocked[f][r] = true;
    }
    if (cfg.fixp == 1) {
        int wf = cfg.wf, bf = cfg.bf;
        std::pair<int, int> ep_sqs[4] = {{wf, 5}, {bf, 5}, {bf, 6}, {bf, 7}};
        for (auto [f, r] : ep_sqs) {
            if (f == fk && r == rk) return false;
            blocked[f][r] = true;
        }
    }
    for (auto [f, r] : cfg.extra_blocked) {
        if (f == fk && r == rk) return false;
        blocked[f][r] = true;
    }

    // Compute Z1_0, Z2_0, Z3_0, Fc_0, F_0 directly from the 64 squares
    int Z1_0 = 0, Z2_0 = 0, Z3_0 = 0, Fc_0 = 0, F_0 = 0;
    for (int f = 0; f < 8; ++f) {
        for (int r = 1; r <= 8; ++r) {
            if (blocked[f][r]) continue;
            ++F_0;
            if (sq_light(f, r) == ck) ++Fc_0;
            int z = zone_of(f, r, fk, rk);
            if (z == 1) ++Z1_0;
            else if (z == 2) ++Z2_0;
            else if (z == 3) ++Z3_0;
        }
    }

    // Track zones only when needed by mode
    bool track_z1 = (cfg.mode != MODE_BC);
    bool track_z2 = (cfg.mode != MODE_BC);
    bool track_z3 = (cfg.mode == MODE_LOCAL);

    // Per-file pawn status on ranks 2..7
    // First multiply "far" files (|f - fk| > 2 or !track_z1 && !track_z2 && !track_z3) using 4-tuple (o, wp, bp, pc)
    struct FileState {
        uint8_t o, wp, bp, p1, p2, p3, pc;
        u64 cnt;
    };

    auto build_file_states = [&](int f, bool is_near) -> std::vector<FileState> {
        PawnStatus st[9];
        for (int r = 2; r <= 7; ++r) {
            if (cfg.fixp == 1 && f == cfg.wf && r == 5) st[r] = PS_FIXED_WP;
            else if (cfg.fixp == 1 && f == cfg.bf && r == 5) st[r] = PS_FIXED_BP;
            else if (blocked[f][r]) st[r] = PS_NO_PAWN;
            else if (cfg.mode == MODE_LOCAL && r == rk - 1 && std::abs(f - fk) == 1) st[r] = PS_NO_WPAWN;
            else st[r] = PS_FREE;
        }
        bool is_ep_file = (cfg.fixp == 1 && (f == cfg.wf || f == cfg.bf));

        // Enumerate options: (-1,-1) for no pair, or (i,j) with 2<=i<j<=7
        std::vector<std::pair<int, int>> opts;
        opts.push_back({-1, -1});
        for (int i = 2; i <= 7; ++i) {
            if (st[i] != PS_FREE && st[i] != PS_FIXED_WP) continue;
            for (int j = i + 1; j <= 7; ++j) {
                if (st[j] != PS_FREE && st[j] != PS_FIXED_BP && st[j] != PS_NO_WPAWN) continue;
                bool fixed_between = false;
                for (int x = i + 1; x < j; ++x) {
                    if (st[x] == PS_FIXED_WP || st[x] == PS_FIXED_BP) { fixed_between = true; break; }
                }
                if (fixed_between) continue;
                if (is_ep_file && cfg.variant == VAR_CPR) {
                    if (st[i] != PS_FIXED_WP && st[j] != PS_FIXED_BP) continue;
                }
                opts.push_back({i, j});
            }
        }

        // Accumulate into compact map keyed by (o, wp, bp, p1, p2, p3, pc)
        std::unordered_map<uint32_t, u64> mp;
        auto pack7 = [](int o, int w, int b, int p1, int p2, int p3, int pc) -> uint32_t {
            return (uint32_t)o | ((uint32_t)w << 2) | ((uint32_t)b << 6) | ((uint32_t)p1 << 10)
                 | ((uint32_t)p2 << 13) | ((uint32_t)p3 << 16) | ((uint32_t)pc << 20);
        };

        for (auto [pi, pj] : opts) {
            int o = (pi == -1) ? 0 : 1;
            int dw = 0, db = 0, dp1 = 0, dp2 = 0, dp3 = 0, dpc = 0;
            auto add_pawn = [&](int r, int is_w) {
                if (is_w) ++dw; else ++db;
                if (sq_light(f, r) == ck) ++dpc;
                if (is_near) {
                    int z = zone_of(f, r, fk, rk);
                    if (z == 1 && track_z1) ++dp1;
                    else if (z == 2 && track_z2) ++dp2;
                    else if (z == 3 && track_z3) ++dp3;
                }
            };
            if (pi != -1) {
                if (st[pi] == PS_FREE) add_pawn(pi, 1);
                if (st[pj] == PS_FREE || st[pj] == PS_NO_WPAWN) add_pawn(pj, 0);
            }

            std::vector<FileState> cur;
            cur.push_back({(uint8_t)o, (uint8_t)dw, (uint8_t)db, (uint8_t)dp1, (uint8_t)dp2, (uint8_t)dp3, (uint8_t)dpc, 1ULL});

            for (int r = 2; r <= 7; ++r) {
                if (pi != -1 && r >= pi && r <= pj) continue; // pair or sandwich
                if (st[r] == PS_NO_PAWN || st[r] == PS_FIXED_WP || st[r] == PS_FIXED_BP) continue;
                int ic = (sq_light(f, r) == ck) ? 1 : 0;
                int z1 = 0, z2 = 0, z3 = 0;
                if (is_near) {
                    int z = zone_of(f, r, fk, rk);
                    if (z == 1 && track_z1) z1 = 1;
                    else if (z == 2 && track_z2) z2 = 1;
                    else if (z == 3 && track_z3) z3 = 1;
                }
                std::vector<FileState> nxt;
                nxt.reserve(cur.size() * 3);
                for (const auto& s : cur) {
                    nxt.push_back(s); // empty
                    nxt.push_back({s.o, s.wp, (uint8_t)(s.bp + 1), (uint8_t)(s.p1 + z1), (uint8_t)(s.p2 + z2), (uint8_t)(s.p3 + z3), (uint8_t)(s.pc + ic), s.cnt});
                    if (st[r] == PS_FREE) {
                        nxt.push_back({s.o, (uint8_t)(s.wp + 1), s.bp, (uint8_t)(s.p1 + z1), (uint8_t)(s.p2 + z2), (uint8_t)(s.p3 + z3), (uint8_t)(s.pc + ic), s.cnt});
                    }
                }
                cur.swap(nxt);
            }
            for (const auto& s : cur) {
                mp[pack7(s.o, s.wp, s.bp, s.p1, s.p2, s.p3, s.pc)] += s.cnt;
            }
        }

        std::vector<FileState> out;
        out.reserve(mp.size());
        for (auto& kv : mp) {
            uint32_t k = kv.first;
            FileState s;
            s.o  = (uint8_t)(k & 3);
            s.wp = (uint8_t)((k >> 2) & 15);
            s.bp = (uint8_t)((k >> 6) & 15);
            s.p1 = (uint8_t)((k >> 10) & 7);
            s.p2 = (uint8_t)((k >> 13) & 7);
            s.p3 = (uint8_t)((k >> 16) & 15);
            s.pc = (uint8_t)((k >> 20) & 15);
            s.cnt = kv.second;
            out.push_back(s);
        }
        return out;
    };

    // Split files into:
    //  - unconstrained far files (all ranks 2..7 FREE, not EP, not near): O(1) lookup via NORMAL_FAR_DP!
    //  - constrained far files (e.g. EP or ray-blocked or sk-file in BC mode): multiply into far_dp
    //  - near files (|f - fk| <= 2 when tracking zones): multiply into 7D DP
    int n_free_far[2] = {0, 0};
    std::vector<int> special_far_files, near_files;
    int target_par_base = (fk + rk) & 1; // sq_light(f, r)==ck iff ((f+r)&1) == ((fk+rk)&1) iff (r&1) == ((f ^ fk ^ rk)&1)
    for (int f = 0; f < 8; ++f) {
        bool is_near_f = (track_z1 || track_z2 || track_z3) && (std::abs(f - fk) <= 2);
        if (is_near_f) {
            near_files.push_back(f);
        } else {
            bool unconstrained = !(cfg.fixp == 1 && (f == cfg.wf || f == cfg.bf));
            if (unconstrained) {
                for (int r = 2; r <= 7; ++r) {
                    if (blocked[f][r]) { unconstrained = false; break; }
                    if (cfg.mode == MODE_LOCAL && r == rk - 1 && std::abs(f - fk) == 1) { unconstrained = false; break; }
                }
            }
            if (unconstrained) {
                int par = (f & 1) ^ target_par_base;
                ++n_free_far[par];
            } else {
                special_far_files.push_back(f);
            }
        }
    }

    // 4D DP for far files initialized in O(1) from NORMAL_FAR_DP[n0][n1]
    static u128 far_dp[9][9][9][17];
    static u128 far_nxt[9][9][9][17];
    std::memcpy(far_dp, NORMAL_FAR_DP[n_free_far[0]][n_free_far[1]], sizeof(far_dp));
    // Clamp to np for wp, bp when fixp == 1
    int max_o = 0, max_w = 0, max_b = 0, max_pc = 0;
    for (int o = 0; o <= 8; ++o)
        for (int w = 0; w <= 8; ++w)
            for (int b = 0; b <= 8; ++b)
                for (int pc = 0; pc <= w + b; ++pc) {
                    if (w > np || b > np) { far_dp[o][w][b][pc] = 0; continue; }
                    if (far_dp[o][w][b][pc]) {
                        if (o > max_o) max_o = o;
                        if (w > max_w) max_w = w;
                        if (b > max_b) max_b = b;
                        if (pc > max_pc) max_pc = pc;
                    }
                }

    for (int f : special_far_files) {
        auto fs = build_file_states(f, false);
        std::memset(far_nxt, 0, sizeof(far_nxt));
        int no_hi = 0, nw_hi = 0, nb_hi = 0, npc_hi = 0;
        for (int o = 0; o <= max_o; ++o)
            for (int w = 0; w <= max_w; ++w)
                for (int b = 0; b <= max_b; ++b)
                    for (int pc = 0; pc <= std::min(max_pc, w + b); ++pc) {
                        u128 v = far_dp[o][w][b][pc];
                        if (v == 0) continue;
                        for (const auto& s : fs) {
                            int no = o + s.o;
                            int nw = w + s.wp;
                            int nb = b + s.bp;
                            if (no > 8 || nw > np || nb > np) continue;
                            int npc = pc + s.pc;
                            far_nxt[no][nw][nb][npc] += v * (u128)s.cnt;
                            if (no > no_hi) no_hi = no;
                            if (nw > nw_hi) nw_hi = nw;
                            if (nb > nb_hi) nb_hi = nb;
                            if (npc > npc_hi) npc_hi = npc;
                        }
                    }
        std::memcpy(far_dp, far_nxt, sizeof(far_dp));
        max_o = no_hi; max_w = nw_hi; max_b = nb_hi; max_pc = npc_hi;
    }

    // Order near_files by smallest zone fanout first: fk (Z1 only), fk+-2 (Z3 only), fk+-1 (Z1+Z2+Z3)
    std::sort(near_files.begin(), near_files.end(), [&](int a, int b) {
        auto prio = [&](int f) {
            int d = std::abs(f - fk);
            if (d == 0) return 0;
            if (d == 2) return 1;
            return 2;
        };
        int pa = prio(a), pb = prio(b);
        return (pa != pb) ? (pa < pb) : (a < b);
    });

    // Zero-malloc sparse-indexed static buffers for the 7D near-file DP:
    // Flat dense values in static bufA/bufB (only touched indices are ever read/cleared!)
    int S1 = track_z1 ? (Z1_0 + 1) : 1;
    int S2 = track_z2 ? (Z2_0 + 1) : 1;
    int S3 = track_z3 ? (Z3_0 + 1) : 1;
    int STRIDE_P3 = 17;
    int STRIDE_P2 = S3 * 17;
    int STRIDE_P1 = S2 * STRIDE_P2;
    int INNER_SZ = S1 * STRIDE_P1;
    assert(INNER_SZ <= 3825);

    static constexpr int MAX_SLOTS = 729;
    static constexpr int MAX_INNER = 3825;
    static u128 bufA[MAX_SLOTS][MAX_INNER]; // always kept zeroed outside active indices!
    static u128 bufB[MAX_SLOTS][MAX_INNER];
    static std::vector<int> nzA[MAX_SLOTS], nzB[MAX_SLOTS];
    static std::vector<int> slotsA, slotsB;

    auto slot = [](int o, int w, int b) { return (o * 9 + w) * 9 + b; };

    // Initialize bufA from far_dp
    slotsA.clear();
    for (int o = 0; o <= max_o; ++o) {
        for (int w = 0; w <= max_w; ++w) {
            if (o > w + cfg.fixp) continue;
            for (int b = 0; b <= max_b; ++b) {
                if (o > b + cfg.fixp) continue;
                int sl = slot(o, w, b);
                auto& nzv = nzA[sl];
                nzv.clear();
                int pc_hi = std::min(max_pc, w + b);
                for (int pc = 0; pc <= pc_hi; ++pc) {
                    u128 v = far_dp[o][w][b][pc];
                    if (v) {
                        bufA[sl][pc] = v;
                        nzv.push_back(pc);
                    }
                }
                if (!nzv.empty()) slotsA.push_back(sl);
            }
        }
    }

    bool cur_is_A = true;
    for (int f : near_files) {
        auto fs = build_file_states(f, true);
        u128 (*cur_buf)[MAX_INNER] = cur_is_A ? bufA : bufB;
        u128 (*nxt_buf)[MAX_INNER] = cur_is_A ? bufB : bufA;
        std::vector<int>* cur_nz = cur_is_A ? nzA : nzB;
        std::vector<int>* nxt_nz = cur_is_A ? nzB : nzA;
        std::vector<int>& cur_slots = cur_is_A ? slotsA : slotsB;
        std::vector<int>& nxt_slots = cur_is_A ? slotsB : slotsA;

        nxt_slots.clear();
        for (int sl : cur_slots) {
            int b = sl % 9;
            int tmp = sl / 9;
            int w = tmp % 9;
            int o = tmp / 9;
            const auto& nzv = cur_nz[sl];
            u128* src_row = cur_buf[sl];

            for (const auto& s : fs) {
                int no = o + s.o;
                int nw = w + s.wp;
                int nb = b + s.bp;
                if (no > 8 || nw > np || nb > np) continue;
                int nsl = slot(no, nw, nb);
                auto& dnz = nxt_nz[nsl];
                if (dnz.empty()) nxt_slots.push_back(nsl);
                u128* dst_row = nxt_buf[nsl];
                int off = s.p1 * STRIDE_P1 + s.p2 * STRIDE_P2 + s.p3 * STRIDE_P3 + s.pc;
                u128 sc = s.cnt;
                for (int idx : nzv) {
                    int nidx = idx + off;
                    if (dst_row[nidx] == 0) dnz.push_back(nidx);
                    dst_row[nidx] += src_row[idx] * sc;
                }
            }
            // Clear cur_buf[sl] immediately so buf stays clean!
            for (int idx : nzv) src_row[idx] = 0;
            cur_nz[sl].clear();
        }
        cur_slots.clear();
        cur_is_A = !cur_is_A;
    }

    // Read final DP from cur_buf, transform to binomial moments, and zero out cur_buf!
    u128 (*fin_buf)[MAX_INNER] = cur_is_A ? bufA : bufB;
    std::vector<int>* fin_nz = cur_is_A ? nzA : nzB;
    std::vector<int>& fin_slots = cur_is_A ? slotsA : slotsB;

    int max_u1 = (cfg.mode == MODE_BC) ? 0 : (cfg.mode == MODE_ADJK ? 1 : Z1_0);
    int max_u2 = (cfg.mode == MODE_BC) ? 0 : (cfg.mode == MODE_ADJK ? 1 : Z2_0);
    int max_u3 = (cfg.mode == MODE_LOCAL) ? Z3_0 : 0;

    for (int sl : fin_slots) {
        int bp = sl % 9;
        int tmp = sl / 9;
        int wp = tmp % 9;
        int o = tmp / 9;
        int F = F_0 - wp - bp;
        auto& out_mp = agg[wp][bp][o];
        const auto& nzv = fin_nz[sl];
        u128* row = fin_buf[sl];

        // Bucket nonzero entries by pc
        u128 A_by_pc[17][5][5][9] = {};
        bool has_pc[17] = {};
        int pc_lo = 17, pc_hi = -1;

        for (int idx : nzv) {
            u128 v = row[idx];
            row[idx] = 0; // clean buffer immediately!
            if (v == 0) continue;
            int pc = idx % 17;
            int t = idx / 17;
            int p3 = t % S3;
            t /= S3;
            int p2 = t % S2;
            int p1 = t / S2;
            if (pc > Fc_0) continue;
            int z1 = track_z1 ? (Z1_0 - p1) : 0;
            int z2 = track_z2 ? (Z2_0 - p2) : 0;
            int z3 = track_z3 ? (Z3_0 - p3) : 0;
            A_by_pc[pc][z1][z2][z3] += v;
            has_pc[pc] = true;
            if (pc < pc_lo) pc_lo = pc;
            if (pc > pc_hi) pc_hi = pc;
        }
        fin_nz[sl].clear();

        for (int pc = pc_lo; pc <= pc_hi; ++pc) {
            if (!has_pc[pc]) continue;
            int Fc = Fc_0 - pc;
            int Fopp = F - Fc;
            if (Fopp < 0) continue;
            auto& A = A_by_pc[pc];

            if (cfg.mode == MODE_BC) {
                u128 v = A[0][0][0] * (u128)mult;
                if (v) out_mp[pack_mkey(0, 0, 0, Fc, Fopp)] += v;
                continue;
            }
            if (cfg.mode == MODE_ADJK) {
                u128 m00 = 0, m10 = 0, m01 = 0;
                for (int z1 = 0; z1 <= Z1_0; ++z1)
                    for (int z2 = 0; z2 <= Z2_0; ++z2) {
                        u128 v = A[z1][z2][0];
                        if (!v) continue;
                        m00 += v;
                        if (z1 > 0) m10 += v * (u128)z1;
                        if (z2 > 0) m01 += v * (u128)z2;
                    }
                if (m00) out_mp[pack_mkey(0, 0, 0, Fc, Fopp)] += m00 * (u128)mult;
                if (m10 && Fopp >= 1) out_mp[pack_mkey(1, 0, 0, Fc, Fopp - 1)] += m10 * (u128)mult;
                if (m01 && Fc >= 1) out_mp[pack_mkey(0, 1, 0, Fc - 1, Fopp)] += m01 * (u128)mult;
                continue;
            }

            // Full 3D separable binomial transform: (z1, z2, z3) -> (u1, u2, u3)
            u128 B1[5][5][9] = {};
            for (int u1 = 0; u1 <= max_u1; ++u1)
                for (int z1 = u1; z1 <= Z1_0; ++z1) {
                    u64 c1 = COMB[z1][u1];
                    for (int z2 = 0; z2 <= Z2_0; ++z2)
                        for (int z3 = 0; z3 <= Z3_0; ++z3)
                            if (A[z1][z2][z3]) B1[u1][z2][z3] += A[z1][z2][z3] * (u128)c1;
                }
            u128 B2[5][5][9] = {};
            for (int u1 = 0; u1 <= max_u1; ++u1)
                for (int u2 = 0; u2 <= max_u2; ++u2)
                    for (int z2 = u2; z2 <= Z2_0; ++z2) {
                        u64 c2 = COMB[z2][u2];
                        for (int z3 = 0; z3 <= Z3_0; ++z3)
                            if (B1[u1][z2][z3]) B2[u1][u2][z3] += B1[u1][z2][z3] * (u128)c2;
                    }
            for (int u1 = 0; u1 <= max_u1; ++u1)
                for (int u2 = 0; u2 <= max_u2; ++u2) {
                    int Xc = Fc - u2;
                    if (Xc < 0) continue;
                    for (int u3 = 0; u3 <= max_u3; ++u3) {
                        int Xopp = Fopp - u1 - u3;
                        if (Xopp < 0) continue;
                        u128 mval = 0;
                        for (int z3 = u3; z3 <= Z3_0; ++z3)
                            if (B2[u1][u2][z3]) mval += B2[u1][u2][z3] * (u128)COMB[z3][u3];
                        if (mval) {
                            out_mp[pack_mkey(u1, u2, u3, Xc, Xopp)] += mval * (u128)mult;
                        }
                    }
                }
        }
    }
    fin_slots.clear();
    return true;
}

// Unsigned 5-limb (V = bval * fp <= 2^310) * u64 accumulate into unsigned 6-limb acc[6]
static inline void mul_u256_u128_to_u320(u64 out[5], const Int256& bval, u128 fb) {
    u64 lo = (u64)fb;
    u64 hi = (u64)(fb >> 64);
    if (hi == 0) {
        if (lo == 1) {
            for (int i = 0; i < 4; ++i) out[i] = bval.d[i];
            out[4] = 0;
            return;
        }
        u128 c = 0;
        for (int i = 0; i < 4; ++i) {
            u128 p = (u128)bval.d[i] * lo + c;
            out[i] = (u64)p;
            c = p >> 64;
        }
        out[4] = (u64)c;
    } else {
        u64 prod[6] = {};
        for (int i = 0; i < 4; ++i) {
            if (bval.d[i] == 0) continue;
            u128 p0 = (u128)bval.d[i] * lo + prod[i];
            prod[i] = (u64)p0;
            u128 p1 = (u128)bval.d[i] * hi + (p0 >> 64) + prod[i + 1];
            prod[i + 1] = (u64)p1;
            u128 pc = p1 >> 64;
            int k = i + 2;
            while (pc != 0) {
                if (k >= 6) { std::cerr << "FATAL: mul_u256_u128 carry overflow!\n"; std::abort(); }
                u128 s = (u128)prod[k] + pc;
                prod[k] = (u64)s;
                pc = s >> 64;
                ++k;
            }
        }
        if (prod[5] != 0) { std::cerr << "FATAL: mul_u256_u128 prod[5]!=0!\n"; std::abort(); }
        for (int i = 0; i < 5; ++i) out[i] = prod[i];
    }
}

static inline void acc_mul_u320_u64(u64 acc[6], const u64 v[5], u64 w_mag) {
    u128 mc = 0, ac = 0;
    for (int i = 0; i < 5; ++i) {
        u128 p = (u128)v[i] * w_mag + mc;
        mc = p >> 64;
        u128 s = (u128)acc[i] + (u64)p + ac;
        acc[i] = (u64)s;
        ac = s >> 64;
    }
    u128 s5 = (u128)acc[5] + mc + ac;
    acc[5] = (u64)s5;
    if ((s5 >> 64) != 0 || (acc[5] >> 63) != 0) {
        std::cerr << "FATAL: acc_mul_u320_u64 overflow!\n"; std::abort();
    }
}

// ---------------------------------------------------------------------------
// Exact Contraction of Aggregated Moments M_list[0..S-1] against WhiteIE + Black
// Uses L1-cached V[id] per distinct (Xc, Xopp) so Btab DRAM lookups and fp u128
// multiplies run ONCE per distinct (aW, b1, b2, oW) rather than per (u1, u2, u3).
// ---------------------------------------------------------------------------
static std::vector<Int384> contract_batch(
    int fixwr, int fixbr, int fixp,
    const WhiteIETable& W,
    const BlackTable& B,
    const std::vector<MomentGrid>& M_list
) {
    int S = (int)M_list.size();
    std::vector<Int384> totals(S);

    int np = 8 - fixp;
    int fixwk = (fixwr > 0) ? 1 : 0;
    int fixbk = (fixbr > 0) ? 1 : 0;
    int C0 = 32 - 2 * fixp - fixwk - fixbk - fixwr - fixbr;

    // Reusable L1-cached V buffers (max uniq_keys <= 6000)
    std::vector<std::array<u64, 5>> V_buf(6000);
    std::vector<uint8_t> V_nz(6000);

    for (int bp = 0; bp <= np; ++bp) {
        bool any_bp = false;
        for (int s = 0; s < S && !any_bp; ++s)
            for (int wp = 0; wp <= np && !any_bp; ++wp)
                for (int opp = 0; opp <= 8 && !any_bp; ++opp)
                    if (!M_list[s][wp][bp][opp].empty()) any_bp = true;
        if (!any_bp) continue;

        B.ensure_bp_tables(bp);
        const std::vector<Int256>& B_eq = B.B_eq_cache[bp];
        const std::vector<Int256>& B_le = B.B_le_cache[bp];

        for (int wp = 0; wp <= np; ++wp) {
            int Kw = np + C0 - wp - 2 * bp;
            int Kb = np + C0 - 2 * wp - bp;
            int Kmin = std::min(Kw, Kb);
            if (Kmin < 0) continue;

            const auto& ukeys = W.uniq_keys[wp];
            int N_uniq = (int)ukeys.size();
            if (N_uniq == 0) continue;
            if ((int)V_buf.size() < N_uniq) {
                V_buf.resize(N_uniq);
                V_nz.resize(N_uniq);
            }

            for (int opp = 0; opp <= 8; ++opp) {
                bool is_eq = (opp > 0);
                int a_target = is_eq ? (Kw - fixp - wp + opp) : std::min(Kmin, Kw - fixp - wp);
                if (is_eq && a_target > Kmin) continue;
                if (a_target < 0) continue;

                // Group active keys by (Xc, Xopp) (packed in bottom 12 bits: (Xc << 6) | Xopp)
                // For each active (Xc, Xopp), list unique (u1, u2, u3) -> key_id
                std::unordered_map<uint32_t, int> key_to_id;
                std::unordered_map<uint16_t, std::vector<std::pair<int, int>>> by_x; // xpair -> [(uid, key_id)]
                int n_keys = 0;
                for (int s = 0; s < S; ++s) {
                    const auto& mp = M_list[s][wp][bp][opp];
                    for (const auto& kv : mp) {
                        if (kv.second == 0) continue;
                        if (key_to_id.find(kv.first) == key_to_id.end()) {
                            int kid = n_keys++;
                            key_to_id[kv.first] = kid;
                            uint32_t pk = kv.first;
                            int u1 = (pk >> 20) & 15;
                            int u2 = (pk >> 16) & 15;
                            int u3 = (pk >> 12) & 15;
                            uint16_t xpair = (uint16_t)(pk & 4095);
                            by_x[xpair].push_back({WhiteIETable::uidx(u1, u2, u3), kid});
                        }
                    }
                }
                if (n_keys == 0) continue;

                // Determine id cutoff where ukeys[id].aW <= a_target (ukeys is sorted by aW!)
                int id_end = 0;
                while (id_end < N_uniq && ukeys[id_end].aW <= a_target) ++id_end;
                if (id_end == 0) continue;

                std::vector<Int384> K_vals(n_keys);
                const std::vector<Int256>& Btab = is_eq ? B_eq : B_le;

                for (const auto& xkv : by_x) {
                    int Xc = (xkv.first >> 6) & 63;
                    int Xopp = xkv.first & 63;

                    // Compute V_buf[0..id_end-1] ONCE for this (Xc, Xopp)!
                    bool any_v = false;
                    for (int id = 0; id < id_end; ++id) {
                        const WKey& wk = ukeys[id];
                        if (wk.b1 > Xc || wk.b2 > Xopp) { V_nz[id] = 0; continue; }
                        int aB_idx = a_target - wk.aW;
                        if (aB_idx >= BlackTable::MAX_AB) {
                            if (is_eq) { V_nz[id] = 0; continue; }
                            aB_idx = BlackTable::MAX_AB - 1;
                        }
                        const Int256& bval = Btab[BlackTable::idx4(aB_idx, wk.oW, Xc - wk.b1, Xopp - wk.b2)];
                        if (bval.is_zero()) { V_nz[id] = 0; continue; }
                        u128 f_b = FP_U128[Xc][wk.b1] * FP_U128[Xopp][wk.b2];
                        mul_u256_u128_to_u320(V_buf[id].data(), bval, f_b);
                        V_nz[id] = 1;
                        any_v = true;
                    }
                    if (!any_v) continue;

                    // Evaluate K_vals[kid] for every active u-bucket at this (Xc, Xopp) from L1-cached V_buf!
                    for (auto [uid, kid] : xkv.second) {
                        const auto& wvec = W.buckets[wp][uid];
                        if (wvec.empty()) continue;
                        u64 acc[6] = {};
                        for (const auto& we : wvec) {
                            if (we.id >= id_end) break; // sorted by id -> sorted by aW!
                            if (!V_nz[we.id]) continue;
                            acc_mul_u320_u64(acc, V_buf[we.id].data(), we.w_mag);
                        }
                        Int384 kval;
                        for (int i = 0; i < 6; ++i) kval.d[i] = acc[i];
                        int u3 = uid % 9;
                        int tmp_u = uid / 9;
                        int u2 = tmp_u % 5;
                        int u1 = tmp_u / 5;
                        bool expect_neg = (((u1 + u2 + u3) & 1) != 0);
                        K_vals[kid] = expect_neg ? kval.neg() : kval;
                    }
                }

                // Dot product into each target s
                for (int s = 0; s < S; ++s) {
                    const auto& mp = M_list[s][wp][bp][opp];
                    for (const auto& kv : mp) {
                        if (kv.second == 0) continue;
                        const Int384& kval = K_vals[key_to_id[kv.first]];
                        if (kval.is_zero()) continue;
                        totals[s].add_assign(kval.mul_u128(kv.second));
                    }
                }
            }
        }
    }

    for (int s = 0; s < S; ++s) {
        totals[s] = totals[s].div_exact_u64(F16).div_exact_u64(F16);
    }
    return totals;
}

// ---------------------------------------------------------------------------
// Castling / EP Configuration Helpers
// ---------------------------------------------------------------------------
struct CastlingSpec {
    std::string name;
    int fixwr, fixbr;
    bool wK, wQ, bK, bQ;
    std::vector<std::pair<int, int>> fixed_w; // fixed white pieces (e1, h1, a1)
    std::vector<std::pair<int, int>> fixed_b_rooks; // fixed black rooks (h8, a8)
};

static std::vector<CastlingSpec> all_castling_specs() {
    std::vector<CastlingSpec> out;
    for (int wK = 0; wK <= 1; ++wK)
        for (int wQ = 0; wQ <= 1; ++wQ)
            for (int bK = 0; bK <= 1; ++bK)
                for (int bQ = 0; bQ <= 1; ++bQ) {
                    CastlingSpec cs;
                    cs.wK = wK; cs.wQ = wQ; cs.bK = bK; cs.bQ = bQ;
                    cs.fixwr = wK + wQ;
                    cs.fixbr = bK + bQ;
                    std::string wn = (wK ? "K" : "") + std::string(wQ ? "Q" : "");
                    if (wn.empty()) wn = "-";
                    std::string bn = (bK ? "k" : "") + std::string(bQ ? "q" : "");
                    if (bn.empty()) bn = "-";
                    cs.name = wn + "_" + bn;
                    if (cs.fixwr > 0) cs.fixed_w.push_back({4, 1});
                    if (wK) cs.fixed_w.push_back({7, 1});
                    if (wQ) cs.fixed_w.push_back({0, 1});
                    if (bK) cs.fixed_b_rooks.push_back({7, 8});
                    if (bQ) cs.fixed_b_rooks.push_back({0, 8});
                    out.push_back(cs);
                }
    return out;
}

// Check if sk is locally attacked by fixed White castling or EP pieces
static bool sk_valid_for_fixed(const CastlingSpec& cs, int fixp, int wf, int bf, int fk, int rk, Mode mode) {
    // Black castling forces sk = e8 = (4, 8)
    if (cs.fixbr > 0 && !(fk == 4 && rk == 8)) return false;
    // sk cannot collide with any other fixed square
    for (auto [f, r] : cs.fixed_w) if (f == fk && r == rk) return false;
    for (auto [f, r] : cs.fixed_b_rooks) if (f == fk && r == rk) return false;
    if (fixp == 1) {
        if ((fk == wf && rk == 5) || (fk == bf && rk == 5) || (fk == bf && rk == 6) || (fk == bf && rk == 7))
            return false;
    }
    if (mode == MODE_ADJK || mode == MODE_LOCAL) {
        // Fixed White King on e1 = (4, 1) forbids adjacent sk
        if (cs.fixwr > 0 && std::max(std::abs(fk - 4), std::abs(rk - 1)) == 1) return false;
    }
    if (mode == MODE_LOCAL) {
        // Fixed White Rook on h1 = (7, 1) locally attacks g1, h2
        if (cs.wK && std::abs(fk - 7) + std::abs(rk - 1) == 1) return false;
        // Fixed White Rook on a1 = (0, 1) locally attacks b1, a2
        if (cs.wQ && std::abs(fk - 0) + std::abs(rk - 1) == 1) return false;
        // Fixed White EP pawn on (wf, 5) locally attacks (wf-1, 6) and (wf+1, 6)
        if (fixp == 1 && rk == 6 && std::abs(fk - wf) == 1) return false;
    }
    return true;
}

// ---------------------------------------------------------------------------
// Self-test for SInt arithmetic
// ---------------------------------------------------------------------------
static void run_self_test() {
    Int384 a = Int384::from_i64(-123456789012345LL);
    Int384 b = Int384::from_i64(987654321098765LL);
    a.add_assign(b);
    assert(a.to_string() == "864197532086420");
    Int384 c = Int384::from_u64(F16).mul_u64(F16);
    assert(c.to_string() == "437763136707094879187107840000" || c.div_exact_u64(F16).to_string() == "20922789888000");
    assert(c.div_exact_u64(F16).div_exact_u64(F16).to_string() == "1");
    Int384 neg_c = c.neg();
    neg_c.add_assign(c);
    assert(neg_c.is_zero());
    // u128 mul test
    u128 big = ((u128)1000000000000000000ULL) * 1000000000000000000ULL; // 10^36
    Int384 d = Int384::from_u64(1000000000000000000ULL).mul_u128(big);
    assert(d.to_string() == "1000000000000000000000000000000000000000000000000000000");
    Int384 e = d.mul_i64(-7);
    assert(e.to_string() == "-7000000000000000000000000000000000000000000000000000000");
    std::cout << "SInt<4>/SInt<6> self-test PASS!\n";
}

// ---------------------------------------------------------------------------
// Task 1 runner: all 32 (wc, bc, ep) cases for mode in {bc, adjk, local}
// ---------------------------------------------------------------------------
static void run_task1(Mode mode, Variant var, bool per_sk_000, const std::string& only_case) {
    auto t0 = std::chrono::steady_clock::now();
    auto specs = all_castling_specs();

    // Lazy-cached WhiteIE and BlackTable by (fixr, fixp)
    WhiteIETable W_cache[3][2];
    bool W_ready[3][2] = {};
    BlackTable B_cache[3][2];
    bool B_ready[3][2] = {};
    auto get_W = [&](int fr, int fp) -> const WhiteIETable& {
        if (!W_ready[fr][fp]) { W_cache[fr][fp].build(fr, fp, mode, 0, 0, 0); W_ready[fr][fp] = true; }
        return W_cache[fr][fp];
    };
    auto get_B = [&](int fr, int fp) -> const BlackTable& {
        if (!B_ready[fr][fp]) { B_cache[fr][fp].build(fr, fp); B_ready[fr][fp] = true; }
        return B_cache[fr][fp];
    };

    auto elapsed = [&]() {
        return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    };

    const char* mname = (mode == MODE_BC ? "bc" : (mode == MODE_ADJK ? "adjk" : "local"));
    const char* vname = (var == VAR_HEAD ? "head" : "cpr");
    std::cout << "=== V-P Clean-Room IE Counter: mode=" << mname << " variant=" << vname << " ===\n";

    // Optionally print per-s_k for case 000 (-_- noEP) for ALL 64 squares (explicit L-R verification!)
    bool have_000 = false;
    Int384 val_000;
    if (per_sk_000) {
        std::vector<MomentGrid> M_list(64);
        for (int r = 1; r <= 8; ++r) {
            for (int f = 0; f < 8; ++f) {
                BoardConfig cfg;
                cfg.fk = f; cfg.rk = r;
                cfg.fixwr = 0; cfg.fixbr = 0; cfg.fixp = 0;
                cfg.mode = mode; cfg.variant = var;
                add_board_moments(cfg, 1, M_list[sq_id(f, r)]);
            }
        }
        auto res = contract_batch(0, 0, 0, get_W(0, 0), get_B(0, 0), M_list);
        Int384 sum64;
        std::cout << "--- Per-s_k breakdown for case 000 (-_- noEP, all 64 squares) ---\n";
        for (int r = 1; r <= 8; ++r) {
            for (int f = 0; f < 8; ++f) {
                int id = sq_id(f, r);
                sum64.add_assign(res[id]);
                int id_lr = sq_id(7 - f, r);
                assert(res[id] == res[id_lr]);
                if (f < 4) {
                    std::cout << "  sk=" << sq_name(f, r) << " (=" << sq_name(7 - f, r) << "): " << res[id].to_string() << "\n";
                }
            }
        }
        std::cout << "  CASE_000_SUM64=" << sum64.to_string() << " [" << elapsed() << "s]\n" << std::flush;
        have_000 = true;
        val_000 = sum64;
    }

    Int384 grand_wtm;
    std::map<std::tuple<int, int, int>, Int384> by_18;
    std::map<std::pair<std::string, int>, Int384> by_32;

    for (int fixp = 0; fixp <= 1; ++fixp) {
        for (int fbr = 0; fbr <= 2; ++fbr) {
            for (int fwr = 0; fwr <= 2; ++fwr) {
                std::vector<const CastlingSpec*> group;
                for (const auto& cs : specs) {
                    if (cs.fixwr != fwr || cs.fixbr != fbr) continue;
                    std::string tag = cs.name + (fixp ? "_EP" : "_noEP");
                    if (!only_case.empty() && only_case != tag && only_case != cs.name) continue;
                    group.push_back(&cs);
                }
                if (group.empty()) continue;

                if (fwr == 0 && fbr == 0 && fixp == 0 && have_000) {
                    assert(group.size() == 1);
                    by_32[{group[0]->name, 0}] = val_000;
                    by_18[{0, 0, 0}].add_assign(val_000);
                    grand_wtm.add_assign(val_000);
                    continue;
                }

                std::vector<MomentGrid> M_list(group.size());
                for (size_t gi = 0; gi < group.size(); ++gi) {
                    const auto& cs = *group[gi];
                    std::vector<std::pair<int, int>> castle_sqs = cs.fixed_w;
                    for (auto sq : cs.fixed_b_rooks) castle_sqs.push_back(sq);

                    std::vector<std::pair<int, int>> ep_pairs;
                    if (fixp == 0) {
                        ep_pairs.push_back({-1, -1});
                    } else {
                        for (int wf = 0; wf < 8; ++wf) {
                            if (wf - 1 >= 0) ep_pairs.push_back({wf, wf - 1});
                            if (wf + 1 < 8) ep_pairs.push_back({wf, wf + 1});
                        }
                        assert(ep_pairs.size() == 14);
                    }

                    for (auto [wf, bf] : ep_pairs) {
                        for (int rk = 1; rk <= 8; ++rk) {
                            for (int fk = 0; fk < 8; ++fk) {
                                if (!sk_valid_for_fixed(cs, fixp, wf, bf, fk, rk, mode)) continue;
                                BoardConfig cfg;
                                cfg.fk = fk; cfg.rk = rk;
                                cfg.fixwr = fwr; cfg.fixbr = fbr; cfg.fixp = fixp;
                                cfg.wf = wf; cfg.bf = bf;
                                cfg.mode = mode; cfg.variant = var;
                                cfg.fixed_castle = castle_sqs;
                                add_board_moments(cfg, 1, M_list[gi]);
                            }
                        }
                    }
                }

                auto res = contract_batch(fwr, fbr, fixp, get_W(fwr, fixp), get_B(fbr, fixp), M_list);
                for (size_t gi = 0; gi < group.size(); ++gi) {
                    const auto& cs = *group[gi];
                    by_32[{cs.name, fixp}] = res[gi];
                    by_18[{fwr, fbr, fixp}].add_assign(res[gi]);
                    grand_wtm.add_assign(res[gi]);
                }
            }
            // Free B cache for (fbr, fixp) once done with all fwr
            if (B_ready[fbr][fixp]) B_cache[fbr][fixp].clear_cache();
        }
    }

    std::cout << "--- Per-(wc, bc) 32-case WTM breakdown ---\n";
    for (const auto& cs : specs) {
        bool has0 = by_32.count({cs.name, 0}) > 0;
        bool has1 = by_32.count({cs.name, 1}) > 0;
        if (!has0 && !has1) continue;
        std::cout << "  " << cs.name;
        if (has0) std::cout << "  noEP=" << by_32[{cs.name, 0}].to_string();
        if (has1) std::cout << "  EP=" << by_32[{cs.name, 1}].to_string();
        std::cout << "\n";
    }
    if (only_case.empty()) {
        std::cout << "--- Collapsed 18-(fixwr, fixbr, ep) WTM breakdown ---\n";
        for (int fwr = 0; fwr <= 2; ++fwr)
            for (int fbr = 0; fbr <= 2; ++fbr)
                for (int ep = 0; ep <= 1; ++ep)
                    std::cout << "  fixwr=" << fwr << " fixbr=" << fbr << " ep=" << ep
                              << "  " << by_18[{fwr, fbr, ep}].to_string() << "\n";
        Int384 grand_tot = grand_wtm.mul_u64(2);
        std::cout << "WTM_TOTAL=" << grand_wtm.to_string() << "\n";
        std::cout << "GRAND_TOTAL=" << grand_tot.to_string() << "  [" << elapsed() << "s]\n";
    } else {
        std::cout << "SUBSET_WTM=" << grand_wtm.to_string() << "  [" << elapsed() << "s]\n";
    }
}

// ---------------------------------------------------------------------------
// Task 2 runner: Bonferroni-2 distant-ray exclusion (U, S1, S2, U-S1+S2)
// Supports case 000 (-_- noEP) on arbitrary square list or all 32 L-R squares,
// AND also supports castling/EP slices with exact fixed-piece-on-ray handling!
// ---------------------------------------------------------------------------
static void run_bonf2_000(const std::vector<std::pair<int, int>>& sqs, bool full32) {
    auto t0 = std::chrono::steady_clock::now();
    auto elapsed = [&]() {
        return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    };

    std::vector<std::pair<int, int>> targets;
    if (full32) {
        for (int r = 1; r <= 8; ++r)
            for (int f = 0; f < 4; ++f)
                targets.push_back({f, r});
    } else {
        targets = sqs;
    }
    int S = (int)targets.size();
    std::cout << "=== V-P Clean-Room IE Bonferroni-2 (case 000, " << S << " squares) ===\n" << std::flush;

    BlackTable B;
    B.build(0, 0);

    // 10 checker variants: 0=(0,0,0)[U], 1..3=S1(Q,R,Bc), 4..9=S2(QQ,RR,BcBc,QR,QBc,RBc)
    struct ChkVar { const char* name; int fq, fr, fb; int kind; }; // kind: 0=U, 1=S1, 2=S2
    const ChkVar VARS[10] = {
        {"U",   0, 0, 0, 0},
        {"Q",   1, 0, 0, 1},
        {"R",   0, 1, 0, 1},
        {"Bc",  0, 0, 1, 1},
        {"QQ",  2, 0, 0, 2},
        {"RR",  0, 2, 0, 2},
        {"BB",  0, 0, 2, 2},
        {"QR",  1, 1, 0, 2},
        {"QBc", 1, 0, 1, 2},
        {"RBc", 0, 1, 1, 2},
    };

    std::vector<Int384> U_res(S), S1_res(S), S2_res(S);

    // Compute pawn DP ONCE per (si, ray) and ONCE per (si, ray1, ray2) into 6 ray-class grids:
    //   0: U (no rays)
    //   1: 1 orth ray  -> feeds Q(x1), R(x1)
    //   2: 1 diag ray  -> feeds Q(x1), Bc(x1)
    //   3: 2 orth rays -> feeds QQ(x1), RR(x1), QR(x2)
    //   4: orth + diag -> feeds QQ(x1), QR(x1), QBc(x1), RBc(x1)
    //   5: 2 diag rays -> feeds QQ(x1), BB(x1), QBc(x2)
    std::vector<MomentGrid> M_cls[6];
    for (int c = 0; c < 6; ++c) M_cls[c].resize(S);

    for (int si = 0; si < S; ++si) {
        int fk = targets[si].first, rk = targets[si].second;
        BoardConfig base;
        base.fk = fk; base.rk = rk;
        base.fixwr = 0; base.fixbr = 0; base.fixp = 0;
        base.mode = MODE_LOCAL; base.variant = VAR_HEAD;
        add_board_moments(base, 1, M_cls[0][si]);

        // Precompute ray square lists for each of the 8 rays
        std::vector<std::vector<std::pair<int, int>>> rays[8];
        for (int ridx = 0; ridx < 8; ++ridx) {
            std::vector<std::pair<int, int>> sqs_r;
            for (int d = 1; ; ++d) {
                int nf = fk + RAY_DF[ridx] * d, nr = rk + RAY_DR[ridx] * d;
                if (nf < 0 || nf >= 8 || nr < 1 || nr > 8) break;
                sqs_r.push_back({nf, nr});
                if (d >= 2) rays[ridx].push_back(sqs_r);
            }
        }
        // 1-ray
        for (int ridx = 0; ridx < 8; ++ridx) {
            int cls = (ridx < 4) ? 1 : 2;
            for (const auto& rsqs : rays[ridx]) {
                BoardConfig cfg = base;
                cfg.extra_blocked = rsqs;
                add_board_moments(cfg, 1, M_cls[cls][si]);
            }
        }
        // 2-ray (r1 < r2)
        for (int r1 = 0; r1 < 8; ++r1) {
            int o1 = (r1 < 4) ? 1 : 0;
            for (int r2 = r1 + 1; r2 < 8; ++r2) {
                int o2 = (r2 < 4) ? 1 : 0;
                int cls = (o1 && o2) ? 3 : ((!o1 && !o2) ? 5 : 4);
                for (const auto& s1 : rays[r1]) {
                    for (const auto& s2 : rays[r2]) {
                        BoardConfig cfg = base;
                        cfg.extra_blocked = s1;
                        cfg.extra_blocked.insert(cfg.extra_blocked.end(), s2.begin(), s2.end());
                        add_board_moments(cfg, 1, M_cls[cls][si]);
                    }
                }
            }
        }
    }
    std::cerr << "  [all pawn DPs for " << S << " squares built once in " << elapsed() << "s]\n" << std::flush;

    auto add_grid = [](MomentGrid& dst, const MomentGrid& src, int mult) {
        if (mult == 0) return;
        for (int wp = 0; wp <= 8; ++wp)
            for (int bp = 0; bp <= 8; ++bp)
                for (int o = 0; o <= 8; ++o)
                    for (const auto& kv : src[wp][bp][o])
                        if (kv.second) dst[wp][bp][o][kv.first] += kv.second * (u128)mult;
    };

    // Multiplicity weights from the 6 ray-classes into each of the 10 variants:
    //   0:U, 1:Q, 2:R, 3:Bc, 4:QQ, 5:RR, 6:BB, 7:QR, 8:QBc, 9:RBc
    const int W_CLS[10][6] = {
        {1, 0, 0, 0, 0, 0}, // U
        {0, 1, 1, 0, 0, 0}, // Q  (1-orth + 1-diag)
        {0, 1, 0, 0, 0, 0}, // R  (1-orth)
        {0, 0, 1, 0, 0, 0}, // Bc (1-diag)
        {0, 0, 0, 1, 1, 1}, // QQ (oo + od + dd)
        {0, 0, 0, 1, 0, 0}, // RR (oo)
        {0, 0, 0, 0, 0, 1}, // BB (dd)
        {0, 0, 0, 2, 1, 0}, // QR (2*oo + 1*od)
        {0, 0, 0, 0, 1, 2}, // QBc(1*od + 2*dd)
        {0, 0, 0, 0, 1, 0}, // RBc(1*od)
    };

    for (int vi = 0; vi < 10; ++vi) {
        WhiteIETable W;
        W.build(0, 0, MODE_LOCAL, VARS[vi].fq, VARS[vi].fr, VARS[vi].fb);

        std::vector<MomentGrid> M_list(S);
        for (int si = 0; si < S; ++si) {
            for (int c = 0; c < 6; ++c) {
                if (W_CLS[vi][c]) add_grid(M_list[si], M_cls[c][si], W_CLS[vi][c]);
            }
        }

        auto res = contract_batch(0, 0, 0, W, B, M_list);
        for (int si = 0; si < S; ++si) {
            if (VARS[vi].kind == 0) U_res[si].add_assign(res[si]);
            else if (VARS[vi].kind == 1) S1_res[si].add_assign(res[si]);
            else S2_res[si].add_assign(res[si]);
        }
        std::cerr << "  [variant " << VARS[vi].name << " done at " << elapsed() << "s]\n" << std::flush;
    }

    Int384 tot_U, tot_S1, tot_S2, tot_B2;
    for (int si = 0; si < S; ++si) {
        Int384 b2 = U_res[si];
        b2.sub_assign(S1_res[si]);
        b2.add_assign(S2_res[si]);
        std::cout << "  sk=" << sq_name(targets[si].first, targets[si].second)
                  << "  U=" << U_res[si].to_string()
                  << "  S1=" << S1_res[si].to_string()
                  << "  S2=" << S2_res[si].to_string()
                  << "  Bonf2=" << b2.to_string() << "\n";
        tot_U.add_assign(U_res[si]);
        tot_S1.add_assign(S1_res[si]);
        tot_S2.add_assign(S2_res[si]);
        tot_B2.add_assign(b2);
    }
    if (full32) {
        // Double 32 L-R squares -> 64 WTM squares; double again -> WTM+BTM
        Int384 wtm_U = tot_U.mul_u64(2);
        Int384 wtm_S1 = tot_S1.mul_u64(2);
        Int384 wtm_S2 = tot_S2.mul_u64(2);
        Int384 wtm_B2 = tot_B2.mul_u64(2);
        std::cout << "CASE000_WTM_U="     << wtm_U.to_string() << "\n";
        std::cout << "CASE000_WTM_S1="    << wtm_S1.to_string() << "\n";
        std::cout << "CASE000_WTM_S2="    << wtm_S2.to_string() << "\n";
        std::cout << "CASE000_WTM_BONF2=" << wtm_B2.to_string() << "\n";
        std::cout << "CASE000_BOTH_U="     << wtm_U.mul_u64(2).to_string() << "\n";
        std::cout << "CASE000_BOTH_S1="    << wtm_S1.mul_u64(2).to_string() << "\n";
        std::cout << "CASE000_BOTH_S2="    << wtm_S2.mul_u64(2).to_string() << "\n";
        std::cout << "CASE000_BOTH_BONF2=" << wtm_B2.mul_u64(2).to_string() << "\n";
    }
    std::cout << "DONE in " << elapsed() << "s\n";
}

// ---------------------------------------------------------------------------
// General Bonferroni-2 runner for ANY castling/EP slice (or all 32 cases!)
// Handles fixed castling rooks giving distant checks, fixed pieces blocking rays,
// and fixed EP empty squares (bf,6),(bf,7) passed through by rays.
// ---------------------------------------------------------------------------
static void run_bonf2_cases(Variant var, const std::string& only_case) {
    auto t0 = std::chrono::steady_clock::now();
    auto elapsed = [&]() {
        return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    };
    auto specs = all_castling_specs();
    const char* vname = (var == VAR_HEAD ? "head" : "cpr");
    std::cout << "=== V-P Clean-Room IE Bonferroni-2 (general cases, variant=" << vname << ") ===\n" << std::flush;

    struct ChkVar { const char* name; int fq, fr, fb; };
    const ChkVar VARS[10] = {
        {"000", 0, 0, 0}, {"Q", 1, 0, 0}, {"R", 0, 1, 0}, {"Bc", 0, 0, 1},
        {"QQ", 2, 0, 0}, {"RR", 0, 2, 0}, {"BB", 0, 0, 2},
        {"QR", 1, 1, 0}, {"QBc", 1, 0, 1}, {"RBc", 0, 1, 1},
    };
    auto find_vi = [&](int fq, int fr, int fb) -> int {
        for (int i = 0; i < 10; ++i)
            if (VARS[i].fq == fq && VARS[i].fr == fr && VARS[i].fb == fb) return i;
        assert(false);
        return -1;
    };

    Int384 grand_U, grand_S1, grand_S2, grand_B2;
    for (int fixp = 0; fixp <= 1; ++fixp) {
        for (int fbr = 0; fbr <= 2; ++fbr) {
            BlackTable B;
            bool B_built = false;
            for (int fwr = 0; fwr <= 2; ++fwr) {
                std::vector<const CastlingSpec*> group;
                for (const auto& cs : specs) {
                    if (cs.fixwr != fwr || cs.fixbr != fbr) continue;
                    std::string tag = cs.name + (fixp ? "_EP" : "_noEP");
                    if (!only_case.empty() && only_case != tag && only_case != cs.name) continue;
                    group.push_back(&cs);
                }
                if (group.empty()) continue;
                if (!B_built) { B.build(fbr, fixp); B_built = true; }

                int G = (int)group.size();
                // For each group member gi and each of 3 accumulators (0=U, 1=S1, 2=S2) and 10 variants
                // Wait: contract variant by variant!
                std::vector<Int384> gU(G), gS1(G), gS2(G);

                // Pre-collect per-gi, per-variant (M_U[gi], M_S1[gi], M_S2[gi]) -> 3*G grids per variant
                // To save RAM, compute one variant vi at a time (or build 30 grids per gi? No, only 3*G per vi!)
                // Actually: build ray events per (gi, ep_pair, sk) once, then fill M[vi][kind][gi]
                std::vector<MomentGrid> M_U(G);
                std::vector<std::vector<MomentGrid>> M_S1(10, std::vector<MomentGrid>(G));
                std::vector<std::vector<MomentGrid>> M_S2(10, std::vector<MomentGrid>(G));

                for (int gi = 0; gi < G; ++gi) {
                    const auto& cs = *group[gi];
                    std::vector<std::pair<int, int>> castle_sqs = cs.fixed_w;
                    for (auto sq : cs.fixed_b_rooks) castle_sqs.push_back(sq);

                    std::vector<std::pair<int, int>> ep_pairs;
                    if (fixp == 0) ep_pairs.push_back({-1, -1});
                    else {
                        for (int wf = 0; wf < 8; ++wf) {
                            if (wf - 1 >= 0) ep_pairs.push_back({wf, wf - 1});
                            if (wf + 1 < 8) ep_pairs.push_back({wf, wf + 1});
                        }
                    }

                    for (auto [wf, bf] : ep_pairs) {
                        // Map fixed squares to piece char ('.' = fixed empty, 'K','R','r','P','p' = fixed piece)
                        char fixed_map[8][9] = {};
                        if (cs.fixwr > 0) fixed_map[4][1] = 'K';
                        if (cs.wK) fixed_map[7][1] = 'R';
                        if (cs.wQ) fixed_map[0][1] = 'R';
                        if (cs.bK) fixed_map[7][8] = 'r';
                        if (cs.bQ) fixed_map[0][8] = 'r';
                        if (fixp == 1) {
                            fixed_map[wf][5] = 'P';
                            fixed_map[bf][5] = 'p';
                            fixed_map[bf][6] = '.';
                            fixed_map[bf][7] = '.';
                        }

                        for (int rk = 1; rk <= 8; ++rk) {
                            for (int fk = 0; fk < 8; ++fk) {
                                if (!sk_valid_for_fixed(cs, fixp, wf, bf, fk, rk, MODE_LOCAL)) continue;
                                BoardConfig base_cfg;
                                base_cfg.fk = fk; base_cfg.rk = rk;
                                base_cfg.fixwr = fwr; base_cfg.fixbr = fbr; base_cfg.fixp = fixp;
                                base_cfg.wf = wf; base_cfg.bf = bf;
                                base_cfg.mode = MODE_LOCAL; base_cfg.variant = var;
                                base_cfg.fixed_castle = castle_sqs;
                                add_board_moments(base_cfg, 1, M_U[gi]);

                                struct RayEv {
                                    std::vector<std::pair<int, int>> blk;
                                    int fq, fr, fb;
                                };
                                std::vector<RayEv> rev[8];
                                for (int ridx = 0; ridx < 8; ++ridx) {
                                    bool is_orth = (ridx < 4);
                                    std::vector<std::pair<int, int>> inter;
                                    for (int d = 1; ; ++d) {
                                        int nf = fk + RAY_DF[ridx] * d, nr = rk + RAY_DR[ridx] * d;
                                        if (nf < 0 || nf >= 8 || nr < 1 || nr > 8) break;
                                        char fch = fixed_map[nf][nr];
                                        if (fch == '.') {
                                            // Fixed empty EP transit square: ray passes through, cannot hold checker
                                            continue;
                                        } else if (fch != 0) {
                                            // Fixed piece blocks ray; check if fixed White Rook gives distant check!
                                            if (d >= 2 && is_orth && fch == 'R') {
                                                rev[ridx].push_back({inter, 0, 0, 0});
                                            }
                                            break;
                                        } else {
                                            if (d >= 2) {
                                                auto blk = inter;
                                                blk.push_back({nf, nr});
                                                rev[ridx].push_back({blk, 1, 0, 0});
                                                if (is_orth) rev[ridx].push_back({blk, 0, 1, 0});
                                                else rev[ridx].push_back({blk, 0, 0, 1});
                                            }
                                            inter.push_back({nf, nr});
                                        }
                                    }
                                }

                                // S1
                                for (int ridx = 0; ridx < 8; ++ridx) {
                                    for (const auto& ev : rev[ridx]) {
                                        int vi = find_vi(ev.fq, ev.fr, ev.fb);
                                        BoardConfig cfg = base_cfg;
                                        cfg.extra_blocked = ev.blk;
                                        add_board_moments(cfg, 1, M_S1[vi][gi]);
                                    }
                                }
                                // S2
                                for (int r1 = 0; r1 < 8; ++r1) {
                                    for (int r2 = r1 + 1; r2 < 8; ++r2) {
                                        for (const auto& e1 : rev[r1]) {
                                            for (const auto& e2 : rev[r2]) {
                                                int vi = find_vi(e1.fq + e2.fq, e1.fr + e2.fr, e1.fb + e2.fb);
                                                BoardConfig cfg = base_cfg;
                                                cfg.extra_blocked = e1.blk;
                                                cfg.extra_blocked.insert(cfg.extra_blocked.end(), e2.blk.begin(), e2.blk.end());
                                                add_board_moments(cfg, 1, M_S2[vi][gi]);
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // Contract each variant vi
                for (int vi = 0; vi < 10; ++vi) {
                    bool need_u = (vi == 0);
                    bool need_s1 = false, need_s2 = false;
                    for (int gi = 0; gi < G; ++gi) {
                        for (int wp = 0; wp <= 8 && !need_s1; ++wp)
                            for (int bp = 0; bp <= 8 && !need_s1; ++bp)
                                for (int o = 0; o <= 8 && !need_s1; ++o)
                                    if (!M_S1[vi][gi][wp][bp][o].empty()) need_s1 = true;
                        for (int wp = 0; wp <= 8 && !need_s2; ++wp)
                            for (int bp = 0; bp <= 8 && !need_s2; ++bp)
                                for (int o = 0; o <= 8 && !need_s2; ++o)
                                    if (!M_S2[vi][gi][wp][bp][o].empty()) need_s2 = true;
                    }
                    if (!need_u && !need_s1 && !need_s2) continue;

                    WhiteIETable W;
                    W.build(fwr, fixp, MODE_LOCAL, VARS[vi].fq, VARS[vi].fr, VARS[vi].fb);
                    std::vector<MomentGrid> batch;
                    std::vector<std::pair<int, int>> map_back; // (kind: 0=U,1=S1,2=S2, gi)
                    if (need_u) {
                        for (int gi = 0; gi < G; ++gi) { batch.push_back(std::move(M_U[gi])); map_back.push_back({0, gi}); }
                    }
                    if (need_s1) {
                        for (int gi = 0; gi < G; ++gi) { batch.push_back(std::move(M_S1[vi][gi])); map_back.push_back({1, gi}); }
                    }
                    if (need_s2) {
                        for (int gi = 0; gi < G; ++gi) { batch.push_back(std::move(M_S2[vi][gi])); map_back.push_back({2, gi}); }
                    }
                    auto res = contract_batch(fwr, fbr, fixp, W, B, batch);
                    for (size_t k = 0; k < res.size(); ++k) {
                        int kind = map_back[k].first, gi = map_back[k].second;
                        if (kind == 0) gU[gi].add_assign(res[k]);
                        else if (kind == 1) gS1[gi].add_assign(res[k]);
                        else gS2[gi].add_assign(res[k]);
                    }
                }

                for (int gi = 0; gi < G; ++gi) {
                    Int384 b2 = gU[gi];
                    b2.sub_assign(gS1[gi]);
                    b2.add_assign(gS2[gi]);
                    std::string tag = group[gi]->name + (fixp ? "_EP" : "_noEP");
                    std::cout << "  " << tag
                              << "  U=" << gU[gi].to_string()
                              << "  S1=" << gS1[gi].to_string()
                              << "  S2=" << gS2[gi].to_string()
                              << "  Bonf2=" << b2.to_string()
                              << "  [" << elapsed() << "s]\n" << std::flush;
                    grand_U.add_assign(gU[gi]);
                    grand_S1.add_assign(gS1[gi]);
                    grand_S2.add_assign(gS2[gi]);
                    grand_B2.add_assign(b2);
                }
            }
            if (B_built) B.clear_cache();
        }
    }
    std::cout << "WTM_U=" << grand_U.to_string() << "\n"
              << "WTM_S1=" << grand_S1.to_string() << "\n"
              << "WTM_S2=" << grand_S2.to_string() << "\n"
              << "WTM_BONF2=" << grand_B2.to_string() << "\n"
              << "BOTH_U=" << grand_U.mul_u64(2).to_string() << "\n"
              << "BOTH_S1=" << grand_S1.mul_u64(2).to_string() << "\n"
              << "BOTH_S2=" << grand_S2.mul_u64(2).to_string() << "\n"
              << "BOTH_BONF2=" << grand_B2.mul_u64(2).to_string() << "  [" << elapsed() << "s]\n";
}

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    init_comb();

    std::string mode_s = "bc";
    std::string var_s = "head";
    std::string only_case = "";
    std::string sq_s = "";
    bool per_sk_000 = false;
    bool full32 = false;
    bool self_test = false;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--self-test") self_test = true;
        else if (a == "--mode" && i + 1 < argc) mode_s = argv[++i];
        else if (a == "--variant" && i + 1 < argc) var_s = argv[++i];
        else if (a == "--case" && i + 1 < argc) only_case = argv[++i];
        else if (a == "--sq" && i + 1 < argc) sq_s = argv[++i];
        else if (a == "--per-sk") per_sk_000 = true;
        else if (a == "--full32") full32 = true;
        else {
            std::cerr << "Unknown arg: " << a << "\n";
            return 1;
        }
    }

    if (self_test) {
        run_self_test();
        return 0;
    }

    Variant var = (var_s == "cpr") ? VAR_CPR : VAR_HEAD;

    if (mode_s == "bonf2") {
        std::vector<std::pair<int, int>> sqs;
        if (!sq_s.empty()) {
            std::stringstream ss(sq_s);
            std::string tok;
            while (std::getline(ss, tok, ',')) {
                int f, r;
                assert(parse_sq(tok, f, r));
                sqs.push_back({f, r});
            }
        }
        run_bonf2_000(sqs, full32);
        return 0;
    }
    if (mode_s == "bonf2-case") {
        run_bonf2_cases(var, only_case);
        return 0;
    }

    Mode mode = MODE_BC;
    if (mode_s == "adjk") mode = MODE_ADJK;
    else if (mode_s == "local") mode = MODE_LOCAL;
    else if (mode_s != "bc") {
        std::cerr << "Unknown mode: " << mode_s << "\n";
        return 1;
    }
    run_task1(mode, var, per_sk_000, only_case);
    return 0;
}
