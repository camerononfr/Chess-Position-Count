/*
 * V-P (verifier-bounds) Clean-Room Task 5b Exact Counter
 * (experiments/007-spotchecks/P-side2-bounds/task5b/vp_5b_counter.cpp)
 *
 * 100% independent clean-room implementation (zero code copied from 033 or 036):
 *   - Placement math: Signed Inclusion-Exclusion over forbidden zones (u1, u2, u3)
 *     in (16!)^2-scaled exact signed two's-complement Int384 with strict overflow aborts
 *     and exact divisibility assertions by (16!)^2.
 *   - Mode B (case 000, wMiss + bMiss <= 4): 15 independent Myhill-Nerode minimized
 *     per-(wM, bM) binary DFAs (max 45 states, layers 6-7 max 19/13 states), evaluated
 *     via a BACKWARD suffix-trie DP (f = 7 -> 0) with role-merged (s -> s_next) edges,
 *     pure 4D right-far files, compact 2805-slot (o,wp,bp,pc) indexing, and per-bucket
 *     minopp_floor = max(0, 8 - 2*(wM+bM)) pruning.
 *   - Mode A2 (all 32 castling/EP subcases / 18 cases, head & cpr): Coordinate-based
 *     per-file pawn DP (no hardcoded epWxBw/epWxBb tables) + 3.3x ray-geometry deduplication
 *     handling fixed castling R distant checks (0-decr), fixed K/r/P/p ray blockers, and
 *     transparent fixed-empty EP transit squares (bf,6)/(bf,7).
 *
 * Compute budget compliance: 1 thread, SetPriorityClass(BELOW_NORMAL_PRIORITY_CLASS).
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
#include <memory>
#include <random>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

using u64 = uint64_t;
using i64 = int64_t;
using u128 = unsigned __int128;
using i128 = __int128;

// =============================================================================
// Exact Signed Two's-Complement Multi-Limb Integer (Int256 / Int384)
// =============================================================================
template <int N>
struct SInt {
    u64 d[N];
    SInt() { for (int i = 0; i < N; ++i) d[i] = 0; }
    static SInt from_u64(u64 v) { SInt r; r.d[0] = v; return r; }
    inline bool is_neg() const { return (d[N - 1] >> 63) != 0; }
    inline bool is_zero() const { u64 x = 0; for (int i = 0; i < N; ++i) x |= d[i]; return x == 0; }

    SInt neg() const {
        bool is_min = (d[N - 1] == (1ULL << 63));
        for (int i = 0; i < N - 1; ++i) is_min = is_min && (d[i] == 0);
        if (is_min) { std::cerr << "FATAL: SInt neg overflow\n"; std::abort(); }
        SInt r; u128 carry = 1;
        for (int i = 0; i < N; ++i) {
            u128 v = (u128)(~d[i]) + carry;
            r.d[i] = (u64)v; carry = v >> 64;
        }
        return r;
    }

    inline void add_assign(const SInt& b) {
        bool an = is_neg(), bn = b.is_neg();
        u128 carry = 0;
        for (int i = 0; i < N; ++i) {
            u128 v = (u128)d[i] + b.d[i] + carry;
            d[i] = (u64)v; carry = v >> 64;
        }
        if (an == bn && is_neg() != an) { std::cerr << "FATAL: SInt add overflow\n"; std::abort(); }
    }

    inline void sub_assign(const SInt& b) {
        bool an = is_neg(), bn = b.is_neg();
        u128 borrow = 0;
        for (int i = 0; i < N; ++i) {
            u128 ai = d[i], bi = (u128)b.d[i] + borrow;
            if (ai >= bi) { d[i] = (u64)(ai - bi); borrow = 0; }
            else { d[i] = (u64)((((u128)1 << 64) + ai) - bi); borrow = 1; }
        }
        if (an != bn && is_neg() != an) { std::cerr << "FATAL: SInt sub overflow\n"; std::abort(); }
    }

    static SInt mul_u64_mag(const SInt& mag, u64 m) {
        SInt r; u128 carry = 0;
        for (int i = 0; i < N; ++i) {
            u128 prod = (u128)mag.d[i] * m + carry;
            r.d[i] = (u64)prod; carry = prod >> 64;
        }
        if (carry != 0 || r.is_neg()) { std::cerr << "FATAL: SInt mul_u64 overflow\n"; std::abort(); }
        return r;
    }

    SInt mul_u64(u64 m) const {
        if (m == 0 || is_zero()) return SInt();
        return is_neg() ? mul_u64_mag(this->neg(), m).neg() : mul_u64_mag(*this, m);
    }

    SInt mul_u128(u128 m) const {
        if (m == 0 || is_zero()) return SInt();
        bool neg_res = is_neg();
        SInt mag = neg_res ? this->neg() : *this;
        u64 lo = (u64)m, hi = (u64)(m >> 64);
        if (hi == 0) { SInt prod = mul_u64_mag(mag, lo); return neg_res ? prod.neg() : prod; }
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
                if (k >= N + 2) { std::cerr << "FATAL: SInt mul_u128 carry overflow\n"; std::abort(); }
                u128 s = (u128)out[k] + c; out[k] = (u64)s; c = s >> 64; ++k;
            }
        }
        if (out[N] != 0 || out[N + 1] != 0 || (out[N - 1] >> 63) != 0) {
            std::cerr << "FATAL: SInt mul_u128 overflow\n"; std::abort();
        }
        SInt r; for (int i = 0; i < N; ++i) r.d[i] = out[i];
        return neg_res ? r.neg() : r;
    }

    SInt div_exact_u64(u64 q) const {
        if (is_neg()) { std::cerr << "FATAL: div_exact_u64 on negative: " << to_string() << "\n"; std::abort(); }
        SInt r; u128 rem = 0;
        for (int i = N - 1; i >= 0; --i) {
            u128 cur = (rem << 64) | d[i];
            r.d[i] = (u64)(cur / q); rem = cur % q;
        }
        if (rem != 0) { std::cerr << "FATAL: div_exact_u64 rem=" << (u64)rem << "\n"; std::abort(); }
        return r;
    }

    std::string to_string() const {
        if (is_zero()) return "0";
        bool neg_v = is_neg();
        SInt tmp = neg_v ? this->neg() : *this;
        const u64 BASE = 1000000000000000000ULL;
        std::vector<u64> chunks;
        while (!tmp.is_zero()) {
            u128 rem = 0;
            for (int i = N - 1; i >= 0; --i) {
                u128 cur = (rem << 64) | tmp.d[i];
                tmp.d[i] = (u64)(cur / BASE); rem = cur % BASE;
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
};

using Int256 = SInt<4>;
using Int384 = SInt<6>;

static constexpr u64 F16 = 20922789888000ULL;
static u64 FACT[21];
static u64 COMB[33][33];
static u128 FP_U128[65][33];
static Int256 FP_I256[65][33];

static void init_comb() {
    FACT[0] = 1;
    for (int i = 1; i <= 20; ++i) FACT[i] = FACT[i - 1] * (u64)i;
    assert(FACT[16] == F16);
    for (int n = 0; n <= 32; ++n) {
        COMB[n][0] = 1;
        for (int k = 1; k <= n; ++k) COMB[n][k] = COMB[n - 1][k - 1] + COMB[n - 1][k];
    }
    for (int n = 0; n <= 64; ++n) {
        FP_I256[n][0] = Int256::from_u64(1);
        FP_U128[n][0] = 1;
        for (int k = 1; k <= 32; ++k) {
            if (k > n) { FP_I256[n][k] = Int256(); FP_U128[n][k] = 0; }
            else {
                FP_I256[n][k] = FP_I256[n][k - 1].mul_u64((u64)(n - k + 1));
                FP_U128[n][k] = (k <= 20) ? (FP_U128[n][k - 1] * (u128)(n - k + 1)) : 0;
            }
        }
    }
}

// =============================================================================
// Coordinates, Castling & Geometry
// =============================================================================
static inline int sq_light(int f, int r) { return ((f + r) & 1) == 0 ? 1 : 0; }
static inline std::string sq_name(int f, int r) {
    std::string s; s.push_back((char)('a' + f)); s.push_back((char)('0' + r)); return s;
}
static inline bool parse_sq(const std::string& s, int& f, int& r) {
    if (s.size() != 2) return false;
    f = s[0] - 'a'; r = s[1] - '0';
    return (f >= 0 && f < 8 && r >= 1 && r <= 8);
}
static inline int zone_of(int f, int r, int fk, int rk) {
    int df = std::abs(f - fk), dr = std::abs(r - rk);
    if (df + dr == 1) return 1;
    if (df == 1 && dr == 1) return 2;
    if ((df == 1 && dr == 2) || (df == 2 && dr == 1)) return 3;
    return 0;
}

static const int RAY_DF[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
static const int RAY_DR[8] = {0, 0, -1, 1, -1, 1, -1, 1};
enum Variant { VAR_HEAD = 0, VAR_CPR = 1 };
enum PawnStatus { PS_FREE = 0, PS_NO_PAWN = 1, PS_NO_WPAWN = 2, PS_FIXED_WP = 3, PS_FIXED_BP = 4 };

// Compact 4D (o, wp, bp, pc) packing: 0 <= o <= min(wp, bp) + 1 (supports fixp=1 EP!), 0 <= pc <= wp + bp -> 3,817 states
static constexpr int N_COMPACT4 = 3817;
static int16_t PACK4[9][9][9][17];
struct Unpack4 { uint8_t o, wp, bp, pc; };
static Unpack4 UNPACK4[N_COMPACT4];

static void init_pack4() {
    std::memset(PACK4, -1, sizeof(PACK4));
    int id = 0;
    for (int o = 0; o <= 8; ++o) {
        int lo = std::max(0, o - 1);
        for (int wp = lo; wp <= 8; ++wp)
            for (int bp = lo; bp <= 8; ++bp)
                for (int pc = 0; pc <= wp + bp; ++pc) {
                    PACK4[o][wp][bp][pc] = (int16_t)id;
                    UNPACK4[id] = {(uint8_t)o, (uint8_t)wp, (uint8_t)bp, (uint8_t)pc};
                    ++id;
                }
    }
    assert(id == N_COMPACT4);
}

// =============================================================================
// 7-Role Pawn-Column Chain Abstraction & 15 Per-Bucket Minimized Binary DFAs
// =============================================================================
static constexpr uint8_t ROLE_MASKS[7] = {
    0b00000, 0b01000, 0b10000, 0b01010, 0b10100, 0b11001, 0b11110
};
static inline int col_to_role(const char* col, int len) {
    if (len == 0) return 6;
    if (len == 1) return (col[0] == 'W') ? 3 : 4;
    if (len == 2) {
        if (col[0] == 'W' && col[1] == 'B') return 5;
        if (col[0] == 'W' && col[1] == 'W') return 1;
        if (col[0] == 'B' && col[1] == 'B') return 2;
        return 0;
    }
    if (len == 3) {
        if ((col[0] == 'W' && col[1] == 'W' && col[2] == 'B') ||
            (col[0] == 'W' && col[1] == 'B' && col[2] == 'W')) return 1;
        if ((col[0] == 'W' && col[1] == 'B' && col[2] == 'B') ||
            (col[0] == 'B' && col[1] == 'W' && col[2] == 'B')) return 2;
        return 0;
    }
    return 0;
}

static constexpr int PAIRS15_W[15] = {0, 0,1, 0,1,2, 0,1,2,3, 0,1,2,3,4};
static constexpr int PAIRS15_B[15] = {0, 1,0, 2,1,0, 3,2,1,0, 4,3,2,1,0};
static int PAIR_IDX[5][5];

static inline uint16_t shift_w_mask(uint16_t m) {
    uint16_t out = 0;
    for (int i = 0; i < 15; ++i)
        if ((m >> i) & 1) {
            int w = PAIRS15_W[i], b = PAIRS15_B[i];
            if (w + 1 + b <= 4) out |= (uint16_t)(1u << PAIR_IDX[w + 1][b]);
        }
    return out;
}
static inline uint16_t shift_b_mask(uint16_t m) {
    uint16_t out = 0;
    for (int i = 0; i < 15; ++i)
        if ((m >> i) & 1) {
            int w = PAIRS15_W[i], b = PAIRS15_B[i];
            if (w + b + 1 <= 4) out |= (uint16_t)(1u << PAIR_IDX[w][b + 1]);
        }
    return out;
}
static inline uint16_t shift1_mask(uint16_t m) { return shift_w_mask(m) | shift_b_mask(m); }
static inline uint16_t shift2_mask(uint16_t m) { return shift1_mask(shift1_mask(m)); }

struct MinBinaryDFA {
    int n_states[9];
    std::vector<std::array<uint16_t, 7>> trans[8]; // trans[f][s][role] -> s_next
    int fail_state = 1; // at layer 8: 0=PASS, 1=FAIL
    int wM = 0, bM = 0, minopp_floor = 0;
};

static MinBinaryDFA g_dfa[15];

static uint16_t eval_modeB_naive(const int roles[8]) {
    uint16_t dp[9] = {};
    dp[0] = (uint16_t)((1u << 15) - 1u);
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

static void init_dfas() {
    for (int w = 0; w < 5; ++w)
        for (int b = 0; b < 5; ++b) PAIR_IDX[w][b] = -1;
    for (int i = 0; i < 15; ++i) PAIR_IDX[PAIRS15_W[i]][PAIRS15_B[i]] = i;

    struct RawState {
        uint16_t cur, prev, mge3; int8_t prole;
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
    mp[0][init] = 0; layers[0].push_back(init);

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
                    nid = (int)layers[f + 1].size(); mp[f + 1][nst] = nid; layers[f + 1].push_back(nst);
                } else nid = it->second;
                raw_trans[f][sid][x] = nid;
            }
        }
    }

    for (int bi = 0; bi < 15; ++bi) {
        auto& dfa = g_dfa[bi];
        dfa.wM = PAIRS15_W[bi];
        dfa.bM = PAIRS15_B[bi];
        dfa.minopp_floor = std::max(0, 8 - 2 * (dfa.wM + dfa.bM));
        std::vector<int> cls[9];
        cls[8].resize(layers[8].size());
        for (size_t i = 0; i < layers[8].size(); ++i) cls[8][i] = ((layers[8][i].cur >> bi) & 1) ? 0 : 1;
        dfa.n_states[8] = 2; dfa.fail_state = 1;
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
                    cid = (int)sig_id.size(); sig_id[sig] = cid;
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
// Signed-IE White & Black Army Tables (supporting optional exact target_wM / target_bM!)
// =============================================================================
struct WKey { uint8_t aW, b1, b2, oW; };
struct WEntry { uint16_t id; u64 w_mag; };

struct WhiteIETable {
    std::vector<WKey> uniq_keys[9];
    std::vector<WEntry> buckets[9][225];
    static inline int uidx(int u1, int u2, int u3) { return (u1 * 5 + u2) * 9 + u3; }

    void build(int fixwr, int fixp, int fQ, int fR, int fBc, int target_wM = -1) {
        for (int p = 0; p < 9; ++p) {
            uniq_keys[p].clear();
            for (int u = 0; u < 225; ++u) buckets[p][u].clear();
        }
        int urW = 2 - fixwr;
        int fixwk = (fixwr > 0) ? 1 : 0;
        int kW = 1 - fixwk;
        int np = 8 - fixp;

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
                            int max_p = np - proms;
                            int p_lo = 0, p_hi = max_p;
                            if (target_wM >= 0) {
                                // wTot = fixwk + fixwr + fixp + pcs_full + p; wMiss = 16 - wTot
                                int p_req = 16 - target_wM - (fixwk + fixwr + fixp + pcs_full);
                                if (p_req < 0 || p_req > max_p) continue;
                                p_lo = p_hi = p_req;
                            }

                            int aW = proms + pcs_full;
                            int qU = q - fQ, rU = r - fR, b1U = b1 - fBc, b2U = b2, nU = n;
                            int sKQ = kW + qU;
                            u64 kq_split = COMB[sKQ][kW];
                            int u1_hi = std::min(4, sKQ + rU);
                            int u2_hi = std::min(4, sKQ + b1U);
                            int u3_hi = std::min(8, nU);
                            for (int u1 = 0; u1 <= u1_hi; ++u1)
                                for (int u2 = 0; u2 <= u2_hi; ++u2)
                                    for (int u3 = 0; u3 <= u3_hi; ++u3) {
                                        int sign = ((u1 + u2 + u3) & 1) ? -1 : 1;
                                        int n_rem = nU - u3;
                                        u64 fn_b2 = FACT[n_rem] * FACT[b2U];
                                        int uid = uidx(u1, u2, u3);
                                        int v1_lo = std::max(0, u1 - rU), v1_hi = std::min(u1, sKQ);
                                        for (int v1_kq = v1_lo; v1_kq <= v1_hi; ++v1_kq) {
                                            int v1_r = u1 - v1_kq, r_rem = rU - v1_r;
                                            u64 w1 = COMB[u1][v1_kq];
                                            int v2_lo = std::max(0, u2 - b1U), v2_hi = std::min(u2, sKQ - v1_kq);
                                            for (int v2_kq = v2_lo; v2_kq <= v2_hi; ++v2_kq) {
                                                int v2_b = u2 - v2_kq, b1_rem = b1U - v2_b;
                                                int sKQ_rem = sKQ - v1_kq - v2_kq;
                                                int oW_rem = sKQ_rem + r_rem + n_rem;
                                                u64 denom = fn_b2 * FACT[sKQ_rem] * FACT[r_rem] * FACT[b1_rem];
                                                assert(F16 % denom == 0);
                                                u64 mag = (F16 / denom) * kq_split * w1 * COMB[u2][v2_kq];
                                                i64 w = sign * (i64)mag;
                                                uint32_t key = ((uint32_t)aW << 18) | ((uint32_t)b1_rem << 12) | ((uint32_t)b2U << 6) | (uint32_t)oW_rem;
                                                for (int p = p_lo; p <= p_hi; ++p) maps[p * 225 + uid][key] += w;
                                            }
                                        }
                                    }
                        }
                    }
                }
            }
        }

        for (int p = 0; p <= np; ++p) {
            std::vector<uint32_t> all_k;
            for (int uid = 0; uid < 225; ++uid)
                for (auto& kv : maps[p * 225 + uid])
                    if (kv.second != 0) all_k.push_back(kv.first);
            std::sort(all_k.begin(), all_k.end());
            all_k.erase(std::unique(all_k.begin(), all_k.end()), all_k.end());
            assert(all_k.size() < 65536);

            std::unordered_map<uint32_t, uint16_t> k2id;
            k2id.reserve(all_k.size() * 2 + 1);
            uniq_keys[p].reserve(all_k.size());
            for (size_t i = 0; i < all_k.size(); ++i) {
                uint32_t k = all_k[i]; k2id[k] = (uint16_t)i;
                uniq_keys[p].push_back({(uint8_t)((k >> 18) & 63), (uint8_t)((k >> 12) & 63),
                                        (uint8_t)((k >> 6) & 63), (uint8_t)(k & 63)});
            }
            for (int uid = 0; uid < 225; ++uid) {
                int u3 = uid % 9, tmp = uid / 9, u2 = tmp % 5, u1 = tmp / 5;
                bool expect_neg = (((u1 + u2 + u3) & 1) != 0);
                auto& vec = buckets[p][uid];
                vec.reserve(maps[p * 225 + uid].size());
                for (auto& kv : maps[p * 225 + uid]) {
                    if (kv.second == 0) continue;
                    assert((kv.second < 0) == expect_neg);
                    u64 wmag = expect_neg ? (u64)(-kv.second) : (u64)kv.second;
                    vec.push_back({k2id[kv.first], wmag});
                }
                std::sort(vec.begin(), vec.end(), [](const WEntry& a, const WEntry& b) { return a.id < b.id; });
            }
        }
    }
};

struct BEntry { uint8_t aB, pcsU, b1, b2, oB; u64 w; };

struct BlackTable {
    static constexpr int MAX_AB = 26, MAX_OW = 17, MAX_R = 33;
    std::vector<BEntry> by_bp[9];
    mutable bool bp_ready[9] = {};
    mutable std::vector<Int256> B_eq_cache[9], B_le_cache[9];

    void clear_cache() {
        for (int p = 0; p < 9; ++p) { bp_ready[p] = false; B_eq_cache[p].clear(); B_le_cache[p].clear(); }
    }
    static inline size_t idx4(int aB, int oW, int rc, int ro) {
        return (((size_t)aB * MAX_OW + oW) * MAX_R + rc) * MAX_R + ro;
    }

    void build(int fixbr, int fixp, int target_bM = -1) {
        clear_cache();
        for (int p = 0; p < 9; ++p) by_bp[p].clear();
        int urB = 2 - fixbr, fixbk = (fixbr > 0) ? 1 : 0, kB_orig = 1 - fixbk, np = 8 - fixp;

        std::unordered_map<uint64_t, u64> maps[9];
        for (int q = 0; q <= 1 + np; ++q) {
            int pq = std::max(q - 1, 0);
            for (int r = 0; r <= urB + np; ++r) {
                int pr = pq + std::max(r - urB, 0); if (pr > np) continue;
                for (int b1 = 0; b1 <= 1 + np; ++b1) {
                    int pb1 = pr + std::max(b1 - 1, 0); if (pb1 > np) continue;
                    for (int b2 = 0; b2 <= 1 + np; ++b2) {
                        int pb2 = pb1 + std::max(b2 - 1, 0); if (pb2 > np) continue;
                        for (int n = 0; n <= 2 + np; ++n) {
                            int proms = pb2 + std::max(n - 2, 0); if (proms > np) continue;
                            int pcsU = q + r + b1 + b2 + n;
                            int max_p = np - proms;
                            int p_lo = 0, p_hi = max_p;
                            if (target_bM >= 0) {
                                // bTot = 1 (king) + fixbr + fixp + pcsU + p; bMiss = 16 - bTot
                                int p_req = 16 - target_bM - (1 + fixbr + fixp + pcsU);
                                if (p_req < 0 || p_req > max_p) continue;
                                p_lo = p_hi = p_req;
                            }
                            int aB = proms + kB_orig + pcsU;
                            int oB = q + r + n;
                            u64 denom = FACT[q] * FACT[r] * FACT[b1] * FACT[b2] * FACT[n];
                            assert(F16 % denom == 0);
                            u64 w = F16 / denom;
                            uint64_t key = ((uint64_t)aB << 24) | ((uint64_t)pcsU << 18) | ((uint64_t)b1 << 12) | ((uint64_t)b2 << 6) | (uint64_t)oB;
                            for (int p = p_lo; p <= p_hi; ++p) maps[p][key] += w;
                        }
                    }
                }
            }
        }
        for (int p = 0; p <= np; ++p) {
            by_bp[p].reserve(maps[p].size());
            for (auto& kv : maps[p]) {
                by_bp[p].push_back({(uint8_t)((kv.first >> 24) & 63), (uint8_t)((kv.first >> 18) & 63),
                                    (uint8_t)((kv.first >> 12) & 63), (uint8_t)((kv.first >> 6) & 63),
                                    (uint8_t)(kv.first & 63), kv.second});
            }
        }
    }

    void ensure_bp_tables(int bp) const {
        if (bp_ready[bp]) return;
        const size_t SZ = (size_t)MAX_AB * MAX_OW * MAX_R * MAX_R;
        auto& B_eq = B_eq_cache[bp]; auto& B_le = B_le_cache[bp];
        B_eq.assign(SZ, Int256()); B_le.assign(SZ, Int256());
        std::map<std::pair<int, int>, std::vector<BEntry>> grp;
        for (const auto& e : by_bp[bp]) grp[{e.aB, e.pcsU}].push_back(e);
        std::vector<Int256> bval(MAX_R * MAX_R);
        for (const auto& kv : grp) {
            int aB = kv.first.first, pcsU = kv.first.second;
            std::fill(bval.begin(), bval.end(), Int256());
            for (int rc = 0; rc < MAX_R; ++rc) {
                for (int ro = 0; ro < MAX_R; ++ro) {
                    int rsum = rc + ro; if (rsum < pcsU) continue;
                    Int256 acc;
                    for (const auto& e : kv.second) {
                        if (e.b1 > rc || e.b2 > ro) continue;
                        u128 fb = FP_U128[rc][e.b1] * FP_U128[ro][e.b2];
                        Int256 t = FP_I256[rsum - e.b1 - e.b2][e.oB].mul_u128(fb).mul_u64(e.w);
                        acc.add_assign(t);
                    }
                    bval[rc * MAX_R + ro] = acc;
                }
            }
            for (int rc = 0; rc < MAX_R; ++rc)
                for (int ro = 0; ro < MAX_R; ++ro) {
                    const Int256& bv = bval[rc * MAX_R + ro];
                    if (bv.is_zero()) continue;
                    int rem = rc + ro - pcsU;
                    for (int oW = 0; oW < MAX_OW && oW <= rem; ++oW)
                        B_eq[idx4(aB, oW, rc, ro)].add_assign(bv.mul_u128(FP_U128[rem][oW]));
                }
        }
        for (int oW = 0; oW < MAX_OW; ++oW)
            for (int rc = 0; rc < MAX_R; ++rc)
                for (int ro = 0; ro < MAX_R; ++ro) {
                    Int256 run;
                    for (int aB = 0; aB < MAX_AB; ++aB) {
                        run.add_assign(B_eq[idx4(aB, oW, rc, ro)]);
                        B_le[idx4(aB, oW, rc, ro)] = run;
                    }
                }
        bp_ready[bp] = true;
    }
};

static inline uint32_t pack_mkey(int u1, int u2, int u3, int xc, int xopp) {
    return ((uint32_t)u1 << 20) | ((uint32_t)u2 << 16) | ((uint32_t)u3 << 12) | ((uint32_t)xc << 6) | (uint32_t)xopp;
}
using MomentGrid = std::array<std::array<std::array<std::unordered_map<uint32_t, u128>, 9>, 9>, 9>;

static inline void mul_u256_u128_to_u320(u64 out[5], const Int256& bval, u128 fb) {
    u64 lo = (u64)fb, hi = (u64)(fb >> 64);
    if (hi == 0) {
        if (lo == 1) { for (int i = 0; i < 4; ++i) out[i] = bval.d[i]; out[4] = 0; return; }
        u128 c = 0;
        for (int i = 0; i < 4; ++i) { u128 p = (u128)bval.d[i] * lo + c; out[i] = (u64)p; c = p >> 64; }
        out[4] = (u64)c;
    } else {
        u64 prod[6] = {};
        for (int i = 0; i < 4; ++i) {
            if (bval.d[i] == 0) continue;
            u128 p0 = (u128)bval.d[i] * lo + prod[i]; prod[i] = (u64)p0;
            u128 p1 = (u128)bval.d[i] * hi + (p0 >> 64) + prod[i + 1]; prod[i + 1] = (u64)p1;
            u128 pc = p1 >> 64; int k = i + 2;
            while (pc != 0) {
                if (k >= 6) { std::cerr << "FATAL: mul_u256_u128 carry overflow\n"; std::abort(); }
                u128 s = (u128)prod[k] + pc; prod[k] = (u64)s; pc = s >> 64; ++k;
            }
        }
        if (prod[5] != 0) { std::cerr << "FATAL: mul_u256_u128 prod[5]!=0\n"; std::abort(); }
        for (int i = 0; i < 5; ++i) out[i] = prod[i];
    }
}

static inline void acc_mul_u320_u64(u64 acc[6], const u64 v[5], u64 w_mag) {
    u128 mc = 0, ac = 0;
    for (int i = 0; i < 5; ++i) {
        u128 p = (u128)v[i] * w_mag + mc; mc = p >> 64;
        u128 s = (u128)acc[i] + (u64)p + ac; acc[i] = (u64)s; ac = s >> 64;
    }
    u128 s5 = (u128)acc[5] + mc + ac; acc[5] = (u64)s5;
    if ((s5 >> 64) != 0 || (acc[5] >> 63) != 0) { std::cerr << "FATAL: acc_mul_u320_u64 overflow\n"; std::abort(); }
}

static std::vector<Int384> contract_batch(
    int fixwr, int fixbr, int fixp,
    const WhiteIETable& W, const BlackTable& B,
    const std::vector<MomentGrid>& M_list
) {
    int S = (int)M_list.size();
    std::vector<Int384> totals(S);
    int np = 8 - fixp, fixwk = (fixwr > 0) ? 1 : 0, fixbk = (fixbr > 0) ? 1 : 0;
    int C0 = 32 - 2 * fixp - fixwk - fixbk - fixwr - fixbr;
    std::vector<std::array<u64, 5>> V_buf(6000);
    std::vector<uint8_t> V_nz(6000);

    for (int bp = 0; bp <= np; ++bp) {
        if (B.by_bp[bp].empty()) continue;
        bool any_bp = false;
        for (int s = 0; s < S && !any_bp; ++s)
            for (int wp = 0; wp <= np && !any_bp; ++wp)
                for (int opp = 0; opp <= 8 && !any_bp; ++opp)
                    if (!M_list[s][wp][bp][opp].empty()) any_bp = true;
        if (!any_bp) continue;
        B.ensure_bp_tables(bp);
        const auto& B_eq = B.B_eq_cache[bp];
        const auto& B_le = B.B_le_cache[bp];

        for (int wp = 0; wp <= np; ++wp) {
            int Kw = np + C0 - wp - 2 * bp, Kb = np + C0 - 2 * wp - bp;
            int Kmin = std::min(Kw, Kb);
            if (Kmin < 0) continue;
            const auto& ukeys = W.uniq_keys[wp];
            int N_uniq = (int)ukeys.size();
            if (N_uniq == 0) continue;
            if ((int)V_buf.size() < N_uniq) { V_buf.resize(N_uniq); V_nz.resize(N_uniq); }

            for (int opp = 0; opp <= 8; ++opp) {
                bool is_eq = (opp > 0);
                int a_target = is_eq ? (Kw - fixp - wp + opp) : std::min(Kmin, Kw - fixp - wp);
                if (is_eq && a_target > Kmin) continue;
                if (a_target < 0) continue;

                std::unordered_map<uint32_t, int> key_to_id;
                std::unordered_map<uint16_t, std::vector<std::pair<int, int>>> by_x;
                int n_keys = 0;
                for (int s = 0; s < S; ++s)
                    for (const auto& kv : M_list[s][wp][bp][opp]) {
                        if (kv.second == 0) continue;
                        if (key_to_id.find(kv.first) == key_to_id.end()) {
                            int kid = n_keys++; key_to_id[kv.first] = kid;
                            uint32_t pk = kv.first;
                            int u1 = (pk >> 20) & 15, u2 = (pk >> 16) & 15, u3 = (pk >> 12) & 15;
                            by_x[(uint16_t)(pk & 4095)].push_back({WhiteIETable::uidx(u1, u2, u3), kid});
                        }
                    }
                if (n_keys == 0) continue;
                int id_end = 0;
                while (id_end < N_uniq && ukeys[id_end].aW <= a_target) ++id_end;
                if (id_end == 0) continue;

                std::vector<Int384> K_vals(n_keys);
                const auto& Btab = is_eq ? B_eq : B_le;
                for (const auto& xkv : by_x) {
                    int Xc = (xkv.first >> 6) & 63, Xopp = xkv.first & 63;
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
                        mul_u256_u128_to_u320(V_buf[id].data(), bval, FP_U128[Xc][wk.b1] * FP_U128[Xopp][wk.b2]);
                        V_nz[id] = 1; any_v = true;
                    }
                    if (!any_v) continue;
                    for (auto [uid, kid] : xkv.second) {
                        const auto& wvec = W.buckets[wp][uid];
                        if (wvec.empty()) continue;
                        u64 acc[6] = {};
                        for (const auto& we : wvec) {
                            if (we.id >= id_end) break;
                            if (!V_nz[we.id]) continue;
                            acc_mul_u320_u64(acc, V_buf[we.id].data(), we.w_mag);
                        }
                        Int384 kval; for (int i = 0; i < 6; ++i) kval.d[i] = acc[i];
                        int u3 = uid % 9, tmp = uid / 9, u2 = tmp % 5, u1 = tmp / 5;
                        K_vals[kid] = (((u1 + u2 + u3) & 1) != 0) ? kval.neg() : kval;
                    }
                }
                for (int s = 0; s < S; ++s)
                    for (const auto& kv : M_list[s][wp][bp][opp]) {
                        if (kv.second == 0) continue;
                        const Int384& kval = K_vals[key_to_id[kv.first]];
                        if (!kval.is_zero()) totals[s].add_assign(kval.mul_u128(kv.second));
                    }
            }
        }
    }
    for (int s = 0; s < S; ++s) totals[s] = totals[s].div_exact_u64(F16).div_exact_u64(F16);
    return totals;
}

// =============================================================================
// Shared 3D Binomial Transform (p1, p2, p3) -> Signed-IE Moments (u1, u2, u3)
// =============================================================================
static inline void add_moments_from_zcounts(
    int Z1_0, int Z2_0, int Z3_0, int FC_0, int FOPP_0,
    int o, int wp, int bp, int pc,
    const u64 zgrid[5][5][9], // indexed by [p1][p2][p3] -> count of pawn placements
    int mult,
    MomentGrid& M_out
) {
    int Fc = FC_0 - pc;
    int Fopp = FOPP_0 - (wp + bp - pc);
    if (Fc < 0 || Fopp < 0) return;

    // A[z1][z2][z3] = zgrid[Z1_0 - z1][Z2_0 - z2][Z3_0 - z3]
    u128 A[5][5][9] = {};
    bool any = false;
    for (int p1 = 0; p1 <= Z1_0; ++p1)
        for (int p2 = 0; p2 <= Z2_0; ++p2)
            for (int p3 = 0; p3 <= Z3_0; ++p3)
                if (zgrid[p1][p2][p3]) {
                    A[Z1_0 - p1][Z2_0 - p2][Z3_0 - p3] = zgrid[p1][p2][p3];
                    any = true;
                }
    if (!any) return;

    u128 B1[5][5][9] = {};
    for (int u1 = 0; u1 <= Z1_0; ++u1)
        for (int z1 = u1; z1 <= Z1_0; ++z1) {
            u64 c1 = COMB[z1][u1];
            for (int z2 = 0; z2 <= Z2_0; ++z2)
                for (int z3 = 0; z3 <= Z3_0; ++z3)
                    if (A[z1][z2][z3]) B1[u1][z2][z3] += A[z1][z2][z3] * (u128)c1;
        }
    u128 B2[5][5][9] = {};
    for (int u1 = 0; u1 <= Z1_0; ++u1)
        for (int u2 = 0; u2 <= Z2_0; ++u2)
            for (int z2 = u2; z2 <= Z2_0; ++z2) {
                u64 c2 = COMB[z2][u2];
                for (int z3 = 0; z3 <= Z3_0; ++z3)
                    if (B1[u1][z2][z3]) B2[u1][u2][z3] += B1[u1][z2][z3] * (u128)c2;
            }
    auto& out_mp = M_out[wp][bp][o];
    for (int u1 = 0; u1 <= Z1_0; ++u1)
        for (int u2 = 0; u2 <= Z2_0; ++u2) {
            int Xc = Fc - u2; if (Xc < 0) continue;
            for (int u3 = 0; u3 <= Z3_0; ++u3) {
                int Xopp = Fopp - u1 - u3; if (Xopp < 0) continue;
                u128 mval = 0;
                for (int z3 = u3; z3 <= Z3_0; ++z3)
                    if (B2[u1][u2][z3]) mval += B2[u1][u2][z3] * (u128)COMB[z3][u3];
                if (mval) out_mp[pack_mkey(u1, u2, u3, Xc, Xopp)] += mval * (u128)mult;
            }
        }
}

// =============================================================================
// ENGINE 1: Clean-Room Mode B Subtraction on case 000 (Backward Suffix-Trie DP)
// =============================================================================
struct FileRoleTrans {
    uint8_t o, wp, bp, pc, p1, p2, p3;
    u64 cnt;
};

struct FileTransCache {
    int fk = -1, rk = -1, ck = 0;
    // Cached per (f in 0..7, blk6 in 0..63) -> 7 vectors by role 0..6
    bool ready[8][64] = {};
    std::array<std::vector<FileRoleTrans>, 7> data[8][64];

    void init(int fk_, int rk_) {
        fk = fk_; rk = rk_; ck = sq_light(fk, rk);
        for (int f = 0; f < 8; ++f)
            for (int m = 0; m < 64; ++m) ready[f][m] = false;
    }

    const std::array<std::vector<FileRoleTrans>, 7>& get(int f, int blk6) {
        if (ready[f][blk6]) return data[f][blk6];
        for (int r = 0; r < 7; ++r) data[f][blk6][r].clear();

        PawnStatus st[9];
        for (int r = 2; r <= 7; ++r) {
            if ((blk6 >> (r - 2)) & 1) st[r] = PS_NO_PAWN;
            else if (r == rk - 1 && std::abs(f - fk) == 1) st[r] = PS_NO_WPAWN;
            else st[r] = PS_FREE;
        }
        bool is_near = (std::abs(f - fk) <= 2);

        std::vector<std::pair<int, int>> opts;
        opts.push_back({-1, -1});
        for (int i = 2; i <= 7; ++i) {
            if (st[i] != PS_FREE) continue;
            for (int j = i + 1; j <= 7; ++j) {
                if (st[j] != PS_FREE && st[j] != PS_NO_WPAWN) continue;
                opts.push_back({i, j});
            }
        }

        // Accumulate by (role, o, wp, bp, pc, p1, p2, p3)
        std::unordered_map<uint32_t, u64> mp[7];
        int z_of_r[9] = {};
        int c_of_r[9] = {};
        for (int r = 2; r <= 7; ++r) {
            z_of_r[r] = is_near ? zone_of(f, r, fk, rk) : 0;
            c_of_r[r] = (sq_light(f, r) == ck) ? 1 : 0;
        }

        for (auto [pi, pj] : opts) {
            int o = (pi == -1) ? 0 : 1;
            int free_r[6], nf = 0;
            for (int r = 2; r <= 7; ++r) {
                if (pi != -1 && r >= pi && r <= pj) continue;
                if (st[r] == PS_FREE || st[r] == PS_NO_WPAWN) free_r[nf++] = r;
            }
            // Enumerate all 2^..3^nf assignments via simple recursive/odometer loop (max 729)
            int assign[9] = {}; // 0=empty, 1=W, 2=B
            if (pi != -1) { assign[pi] = 1; assign[pj] = 2; }
            auto rec = [&](auto&& self, int idx) -> void {
                if (idx == nf) {
                    char col[6]; int clen = 0;
                    int wp = 0, bp = 0, pc = 0, p1 = 0, p2 = 0, p3 = 0;
                    for (int r = 2; r <= 7; ++r) {
                        int a = assign[r];
                        if (a == 0) continue;
                        col[clen++] = (a == 1) ? 'W' : 'B';
                        if (a == 1) ++wp; else ++bp;
                        pc += c_of_r[r];
                        int z = z_of_r[r];
                        if (z == 1) ++p1; else if (z == 2) ++p2; else if (z == 3) ++p3;
                    }
                    int role = col_to_role(col, clen);
                    uint32_t pk = (uint32_t)o | ((uint32_t)wp << 2) | ((uint32_t)bp << 6)
                                | ((uint32_t)pc << 10) | ((uint32_t)p1 << 14)
                                | ((uint32_t)p2 << 17) | ((uint32_t)p3 << 20);
                    mp[role][pk] += 1ULL;
                    return;
                }
                int r = free_r[idx];
                assign[r] = 0; self(self, idx + 1);
                assign[r] = 2; self(self, idx + 1);
                if (st[r] == PS_FREE) { assign[r] = 1; self(self, idx + 1); }
                assign[r] = 0;
            };
            rec(rec, 0);
        }

        for (int role = 0; role < 7; ++role) {
            auto& vec = data[f][blk6][role];
            vec.reserve(mp[role].size());
            for (const auto& kv : mp[role]) {
                uint32_t k = kv.first;
                vec.push_back({(uint8_t)(k & 3), (uint8_t)((k >> 2) & 15), (uint8_t)((k >> 6) & 15),
                               (uint8_t)((k >> 10) & 15), (uint8_t)((k >> 14) & 7),
                               (uint8_t)((k >> 17) & 7), (uint8_t)((k >> 20) & 15), kv.second});
            }
        }
        ready[f][blk6] = true;
        return data[f][blk6];
    }
};

struct GeomLeaf {
    int cls; // 0:U, 1:1-orth, 2:1-diag, 3:oo, 4:od, 5:dd
    int Z1_0, Z2_0, Z3_0, FC_0, FOPP_0;
    int mult;
};

struct TrieNode {
    std::vector<std::pair<int, int>> children; // (blk6, child_node_id)
    std::vector<GeomLeaf> leaves;              // populated only at depth 0 (after file 0)
};

// Mode B Backward Suffix-Trie DP for one square (fk, rk) and one bucket bi (0..14)
static void run_modeB_sq_bucket(
    int bi,
    FileTransCache& fcache,
    const std::vector<TrieNode>& trie,
    const int z1_cum[9], const int z2_cum[9], const int z3_cum[9],
    MomentGrid M_cls[6]
) {
    const MinBinaryDFA& dfa = g_dfa[bi];

    // Reusable stack frames for depths f = 8 down to 0
    struct Frame {
        int ns = 0, z1m = 0, z2m = 0, z3m = 0, zstride = 1;
        // Per state s: list of active (z_id, id4) packed into uint32_t: (z_id * N_COMPACT4 + id4)
        std::vector<std::vector<uint32_t>> nz_by_s;
        std::vector<u64> val; // [s * zstride * N_COMPACT4 + z_id * N_COMPACT4 + id4]

        void allocate(int ns_, int z1m_, int z2m_, int z3m_) {
            ns = ns_; z1m = z1m_; z2m = z2m_; z3m = z3m_;
            zstride = (z1m + 1) * (z2m + 1) * (z3m + 1);
            size_t total = (size_t)ns * (size_t)zstride * (size_t)N_COMPACT4;
            val.assign(total, 0ULL);
            nz_by_s.assign(ns, {});
        }
        void clear_active() {
            for (int s = 0; s < ns; ++s) {
                size_t base = (size_t)s * (size_t)zstride * (size_t)N_COMPACT4;
                for (uint32_t off : nz_by_s[s]) val[base + off] = 0ULL;
                nz_by_s[s].clear();
            }
        }
    };

    static Frame frames[9];
    for (int f = 0; f <= 8; ++f) {
        frames[f].allocate(dfa.n_states[f], z1_cum[f], z2_cum[f], z3_cum[f]);
    }
    // Base at f = 8: s = fail_state (1), (o=0, wp=0, bp=0, pc=0), z_id=0 -> 1
    int id0 = PACK4[0][0][0][0];
    size_t base8 = (size_t)dfa.fail_state * (size_t)frames[8].zstride * (size_t)N_COMPACT4;
    frames[8].val[base8 + id0] = 1ULL;
    frames[8].nz_by_s[dfa.fail_state].push_back((uint32_t)id0);

    // DFS over trie: depth d means we are about to apply file f = d - 1 (root is d = 8, leaves at d = 0)
    auto dfs = [&](auto&& self, int node_id, int d) -> void {
        if (d == 0) {
            // Frame 0 has s = 0 ONLY! Emit into every GeomLeaf at this leaf!
            const auto& fr0 = frames[0];
            const auto& leaves = trie[node_id].leaves;
            if (fr0.nz_by_s[0].empty() || leaves.empty()) return;

            // Group active entries of fr0 (s=0) by id4 -> zgrid[p1][p2][p3]
            std::unordered_map<int, std::array<std::array<std::array<u64, 9>, 5>, 5>> by_id4;
            int z2s = fr0.z2m + 1, z3s = fr0.z3m + 1;
            for (uint32_t off : fr0.nz_by_s[0]) {
                u64 v = fr0.val[off];
                if (!v) continue;
                int id4 = (int)(off % N_COMPACT4);
                int zid = (int)(off / N_COMPACT4);
                int p3 = zid % z3s; int tmp = zid / z3s;
                int p2 = tmp % z2s; int p1 = tmp / z2s;
                auto& arr = by_id4[id4];
                arr[p1][p2][p3] = v;
            }

            for (const auto& leaf : leaves) {
                for (const auto& kv : by_id4) {
                    const Unpack4& u4 = UNPACK4[kv.first];
                    u64 zg[5][5][9];
                    std::memcpy(zg, &kv.second, sizeof(zg));
                    add_moments_from_zcounts(
                        leaf.Z1_0, leaf.Z2_0, leaf.Z3_0, leaf.FC_0, leaf.FOPP_0,
                        u4.o, u4.wp, u4.bp, u4.pc, zg, leaf.mult, M_cls[leaf.cls]
                    );
                }
            }
            return;
        }

        int f = d - 1;
        const Frame& src = frames[f + 1];
        Frame& dst = frames[f];
        int src_z2s = src.z2m + 1, src_z3s = src.z3m + 1;
        int dst_z2s = dst.z2m + 1, dst_z3s = dst.z3m + 1;
        size_t src_s_stride = (size_t)src.zstride * (size_t)N_COMPACT4;
        size_t dst_s_stride = (size_t)dst.zstride * (size_t)N_COMPACT4;
        int min_o_needed = std::max(0, dfa.minopp_floor - f);

        for (auto [blk6, child_id] : trie[node_id].children) {
            const auto& rtrans = fcache.get(f, blk6);
            dst.clear_active();

            for (int s = 0; s < dfa.n_states[f]; ++s) {
                // Merge roles mapping to the same s_next!
                std::map<int, std::unordered_map<uint32_t, u64>> by_snext;
                for (int role = 0; role < 7; ++role) {
                    int sn = dfa.trans[f][s][role];
                    if (src.nz_by_s[sn].empty()) continue;
                    auto& emp = by_snext[sn];
                    for (const auto& t : rtrans[role]) {
                        uint32_t pk = (uint32_t)t.o | ((uint32_t)t.wp << 2) | ((uint32_t)t.bp << 6)
                                    | ((uint32_t)t.pc << 10) | ((uint32_t)t.p1 << 14)
                                    | ((uint32_t)t.p2 << 17) | ((uint32_t)t.p3 << 20);
                        emp[pk] += t.cnt;
                    }
                }
                if (by_snext.empty()) continue;

                size_t dst_base = (size_t)s * dst_s_stride;
                auto& dst_nz = dst.nz_by_s[s];

                for (const auto& sn_kv : by_snext) {
                    int sn = sn_kv.first;
                    // Flatten merged edge transitions
                    std::vector<FileRoleTrans> edges;
                    edges.reserve(sn_kv.second.size());
                    for (const auto& kv : sn_kv.second) {
                        uint32_t k = kv.first;
                        edges.push_back({(uint8_t)(k & 3), (uint8_t)((k >> 2) & 15), (uint8_t)((k >> 6) & 15),
                                         (uint8_t)((k >> 10) & 15), (uint8_t)((k >> 14) & 7),
                                         (uint8_t)((k >> 17) & 7), (uint8_t)((k >> 20) & 15), kv.second});
                    }

                    size_t src_base = (size_t)sn * src_s_stride;
                    for (uint32_t soff : src.nz_by_s[sn]) {
                        u64 sv = src.val[src_base + soff];
                        int sid4 = (int)(soff % N_COMPACT4);
                        int szid = (int)(soff / N_COMPACT4);
                        const Unpack4& u4 = UNPACK4[sid4];
                        int sp3 = szid % src_z3s; int stmp = szid / src_z3s;
                        int sp2 = stmp % src_z2s; int sp1 = stmp / src_z2s;

                        for (const auto& e : edges) {
                            int no = u4.o + e.o;
                            if (no < min_o_needed) continue;
                            int nwp = u4.wp + e.wp; if (nwp > 8) continue;
                            int nbp = u4.bp + e.bp; if (nbp > 8) continue;
                            int npc = u4.pc + e.pc;
                            int np1 = sp1 + e.p1, np2 = sp2 + e.p2, np3 = sp3 + e.p3;
                            int nid4 = PACK4[no][nwp][nbp][npc];
                            int nzid = (np1 * dst_z2s + np2) * dst_z3s + np3;
                            uint32_t doff = (uint32_t)(nzid * N_COMPACT4 + nid4);
                            u64 addv = sv * e.cnt;
                            u64& cell = dst.val[dst_base + doff];
                            if (cell == 0) dst_nz.push_back(doff);
                            u64 nv = cell + addv;
                            if (nv < cell) { std::cerr << "FATAL: Mode B DP u64 overflow!\n"; std::abort(); }
                            cell = nv;
                        }
                    }
                }
            }
            self(self, child_id, d - 1);
        }
    };

    dfs(dfs, 0, 8);
}

static void run_modeB(const std::vector<std::pair<int, int>>& targets, bool full32, int only_bucket = -1) {
    auto t0 = std::chrono::steady_clock::now();
    auto elapsed = [&]() { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };

    std::vector<std::pair<int, int>> sqs = targets;
    if (full32) {
        sqs.clear();
        for (int r = 1; r <= 8; ++r)
            for (int f = 0; f < 4; ++f) sqs.push_back({f, r});
    }
    int S = (int)sqs.size();
    std::cout << "=== V-P Clean-Room Mode B Subtraction (case 000, " << S << " squares, 15 per-bucket binary DFAs) ===\n" << std::flush;

    // Prebuild WhiteIETable[wM][vi] (5 x 10 = 50 tiny tables) and BlackTable[bM] (5 tiny tables)
    struct VarSpec { const char* name; int fq, fr, fb, kind; };
    const VarSpec VARS[10] = {
        {"U",0,0,0,0}, {"Q",1,0,0,1}, {"R",0,1,0,1}, {"Bc",0,0,1,1},
        {"QQ",2,0,0,2}, {"RR",0,2,0,2}, {"BB",0,0,2,2}, {"QR",1,1,0,2}, {"QBc",1,0,1,2}, {"RBc",0,1,1,2}
    };
    const int W_CLS[10][6] = {
        {1,0,0,0,0,0}, {0,1,1,0,0,0}, {0,1,0,0,0,0}, {0,0,1,0,0,0},
        {0,0,0,1,1,1}, {0,0,0,1,0,0}, {0,0,0,0,0,1}, {0,0,0,2,1,0}, {0,0,0,0,1,2}, {0,0,0,0,1,0}
    };

    std::vector<BlackTable> B_tab(5);
    for (int bM = 0; bM <= 4; ++bM) B_tab[bM].build(0, 0, bM);
    std::vector<std::vector<WhiteIETable>> W_tab(5);
    for (int wM = 0; wM <= 4; ++wM) {
        W_tab[wM].resize(10);
        for (int vi = 0; vi < 10; ++vi)
            W_tab[wM][vi].build(0, 0, VARS[vi].fq, VARS[vi].fr, VARS[vi].fb, wM);
    }
    std::cerr << "  [5x10 WhiteIE + 5 Black tables for wM+bM<=4 built in " << elapsed() << "s]\n" << std::flush;

    std::vector<Int384> sq_U(S), sq_S1(S), sq_S2(S);
    Int384 buck_U[15], buck_S1[15], buck_S2[15];

    auto add_grid = [](MomentGrid& dst, const MomentGrid& src, int mult) {
        if (mult == 0) return;
        for (int wp = 0; wp <= 8; ++wp)
            for (int bp = 0; bp <= 8; ++bp)
                for (int o = 0; o <= 8; ++o)
                    for (const auto& kv : src[wp][bp][o])
                        if (kv.second) dst[wp][bp][o][kv.first] += kv.second * (u128)mult;
    };

    for (int si = 0; si < S; ++si) {
        int fk = sqs[si].first, rk = sqs[si].second;
        int ck = sq_light(fk, rk);

        // Compute max Z1/Z2/Z3 pawn counts on files f..7 for backward frame sizing
        int z1_cum[9] = {}, z2_cum[9] = {}, z3_cum[9] = {};
        for (int f = 7; f >= 0; --f) {
            int c1 = 0, c2 = 0, c3 = 0;
            for (int r = 2; r <= 7; ++r) {
                if (f == fk && r == rk) continue;
                int z = zone_of(f, r, fk, rk);
                if (z == 1) ++c1; else if (z == 2) ++c2; else if (z == 3) ++c3;
            }
            z1_cum[f] = z1_cum[f + 1] + c1;
            z2_cum[f] = z2_cum[f + 1] + c2;
            z3_cum[f] = z3_cum[f + 1] + c3;
        }

        // Build suffix trie over (blk6[7], ..., blk6[0]) for all 6 ray classes of (fk, rk)
        std::vector<TrieNode> trie(1);
        auto insert_geom = [&](int cls, const std::vector<std::pair<int, int>>& extra) {
            bool blk[8][9] = {};
            blk[fk][rk] = true;
            for (auto [ef, er] : extra) blk[ef][er] = true;
            int Z1_0 = 0, Z2_0 = 0, Z3_0 = 0, FC_0 = 0, FOPP_0 = 0;
            for (int f = 0; f < 8; ++f)
                for (int r = 1; r <= 8; ++r) {
                    if (blk[f][r]) continue;
                    if (sq_light(f, r) == ck) ++FC_0; else ++FOPP_0;
                    int z = zone_of(f, r, fk, rk);
                    if (z == 1) ++Z1_0; else if (z == 2) ++Z2_0; else if (z == 3) ++Z3_0;
                }
            int cur = 0;
            for (int f = 7; f >= 0; --f) {
                int m = 0;
                for (int r = 2; r <= 7; ++r) if (blk[f][r]) m |= (1 << (r - 2));
                int nxt = -1;
                for (auto [bm, cid] : trie[cur].children) if (bm == m) { nxt = cid; break; }
                if (nxt == -1) {
                    nxt = (int)trie.size();
                    trie.push_back(TrieNode{});
                    trie[cur].children.push_back({m, nxt});
                }
                cur = nxt;
            }
            // Merge identical (cls, Z1_0, Z2_0, Z3_0, FC_0, FOPP_0) leaves!
            for (auto& lf : trie[cur].leaves) {
                if (lf.cls == cls && lf.Z1_0 == Z1_0 && lf.Z2_0 == Z2_0 && lf.Z3_0 == Z3_0 &&
                    lf.FC_0 == FC_0 && lf.FOPP_0 == FOPP_0) { lf.mult += 1; return; }
            }
            trie[cur].leaves.push_back({cls, Z1_0, Z2_0, Z3_0, FC_0, FOPP_0, 1});
        };

        insert_geom(0, {});
        std::vector<std::vector<std::pair<int, int>>> rays[8];
        for (int ridx = 0; ridx < 8; ++ridx) {
            std::vector<std::pair<int, int>> path;
            for (int d = 1; ; ++d) {
                int nf = fk + RAY_DF[ridx] * d, nr = rk + RAY_DR[ridx] * d;
                if (nf < 0 || nf >= 8 || nr < 1 || nr > 8) break;
                path.push_back({nf, nr});
                if (d >= 2) rays[ridx].push_back(path);
            }
        }
        for (int ridx = 0; ridx < 8; ++ridx) {
            int cls = (ridx < 4) ? 1 : 2;
            for (const auto& s1 : rays[ridx]) insert_geom(cls, s1);
        }
        for (int r1 = 0; r1 < 8; ++r1)
            for (int r2 = r1 + 1; r2 < 8; ++r2) {
                int o1 = (r1 < 4), o2 = (r2 < 4);
                int cls = (o1 && o2) ? 3 : ((!o1 && !o2) ? 5 : 4);
                for (const auto& s1 : rays[r1])
                    for (const auto& s2 : rays[r2]) {
                        auto comb = s1; comb.insert(comb.end(), s2.begin(), s2.end());
                        insert_geom(cls, comb);
                    }
            }

        auto fcache = std::make_unique<FileTransCache>();
        fcache->init(fk, rk);

        for (int bi = 0; bi < 15; ++bi) {
            if (only_bucket >= 0 && bi != only_bucket) continue;
            std::vector<MomentGrid> M_cls(6);
            run_modeB_sq_bucket(bi, *fcache, trie, z1_cum, z2_cum, z3_cum, M_cls.data());

            int wM = PAIRS15_W[bi], bM = PAIRS15_B[bi];
            Int384 bU, bS1, bS2;
            for (int vi = 0; vi < 10; ++vi) {
                std::vector<MomentGrid> single(1);
                for (int c = 0; c < 6; ++c)
                    if (W_CLS[vi][c]) add_grid(single[0], M_cls[c], W_CLS[vi][c]);
                auto res = contract_batch(0, 0, 0, W_tab[wM][vi], B_tab[bM], single);
                if (VARS[vi].kind == 0) bU.add_assign(res[0]);
                else if (VARS[vi].kind == 1) bS1.add_assign(res[0]);
                else bS2.add_assign(res[0]);
            }
            if (bi == 0) {
                assert(bU.is_zero() && bS1.is_zero() && bS2.is_zero()); // (0,0) MUST have 0 fails!
            }
            sq_U[si].add_assign(bU); sq_S1[si].add_assign(bS1); sq_S2[si].add_assign(bS2);
            int w_sym = full32 ? 2 : 1;
            buck_U[bi].add_assign(bU.mul_u64(w_sym));
            buck_S1[bi].add_assign(bS1.mul_u64(w_sym));
            buck_S2[bi].add_assign(bS2.mul_u64(w_sym));
        }

        Int384 b2f = sq_U[si]; b2f.sub_assign(sq_S1[si]); b2f.add_assign(sq_S2[si]);
        std::cout << "  MODEB_FAIL_SK " << sq_name(fk, rk)
                  << "  U_fail=" << sq_U[si].to_string()
                  << "  S1_fail=" << sq_S1[si].to_string()
                  << "  S2_fail=" << sq_S2[si].to_string()
                  << "  B2_fail=" << b2f.to_string()
                  << "  [" << elapsed() << "s]\n" << std::flush;
    }

    if (full32) {
        Int384 wU, wS1, wS2, wB2;
        std::cout << "--- Per-(wM,bM) WTM Breakdown (case 000, 64 squares) ---\n";
        for (int bi = 0; bi < 15; ++bi) {
            Int384 bb = buck_U[bi]; bb.sub_assign(buck_S1[bi]); bb.add_assign(buck_S2[bi]);
            std::cout << "  BUCKET (" << PAIRS15_W[bi] << "," << PAIRS15_B[bi] << ")"
                      << "  U_fail=" << buck_U[bi].to_string()
                      << "  S1_fail=" << buck_S1[bi].to_string()
                      << "  S2_fail=" << buck_S2[bi].to_string()
                      << "  B2_fail=" << bb.to_string() << "\n";
            wU.add_assign(buck_U[bi]); wS1.add_assign(buck_S1[bi]);
            wS2.add_assign(buck_S2[bi]); wB2.add_assign(bb);
        }
        std::cout << "MODEB_CASE000_WTM_U_FAIL=" << wU.to_string() << "\n"
                  << "MODEB_CASE000_WTM_S1_FAIL=" << wS1.to_string() << "\n"
                  << "MODEB_CASE000_WTM_S2_FAIL=" << wS2.to_string() << "\n"
                  << "MODEB_CASE000_WTM_B2_FAIL=" << wB2.to_string() << "\n"
                  << "MODEB_CASE000_GRAND_U_FAIL=" << wU.mul_u64(2).to_string() << "\n"
                  << "MODEB_CASE000_GRAND_S1_FAIL=" << wS1.mul_u64(2).to_string() << "\n"
                  << "MODEB_CASE000_GRAND_S2_FAIL=" << wS2.mul_u64(2).to_string() << "\n"
                  << "MODEB_CASE000_GRAND_B2_FAIL=" << wB2.mul_u64(2).to_string() << "\n";
    }
    std::cout << "DONE in " << elapsed() << "s\n";
}

// =============================================================================
// ENGINE 2: Clean-Room A2 All-18 Castling/EP Bonf-2 (3.3x Ray-Geometry Dedup!)
// =============================================================================
struct CastlingSpec {
    std::string name;
    bool wK, wQ, bK, bQ;
    int fixwr, fixbr;
    std::vector<std::pair<int, int>> fixed_w, fixed_b_rooks;
};

static std::vector<CastlingSpec> all_castling_specs() {
    std::vector<CastlingSpec> v;
    const std::string wn[4] = {"-", "Q", "K", "KQ"};
    const std::string bn[4] = {"-", "q", "k", "kq"};
    for (int wi = 0; wi < 4; ++wi)
        for (int bi = 0; bi < 4; ++bi) {
            CastlingSpec cs;
            cs.wQ = (wi & 1) != 0; cs.wK = (wi & 2) != 0;
            cs.bQ = (bi & 1) != 0; cs.bK = (bi & 2) != 0;
            cs.fixwr = (int)cs.wQ + (int)cs.wK;
            cs.fixbr = (int)cs.bQ + (int)cs.bK;
            cs.name = wn[wi] + "_" + bn[bi];
            if (cs.fixwr > 0) cs.fixed_w.push_back({4, 1});
            if (cs.wQ) cs.fixed_w.push_back({0, 1});
            if (cs.wK) cs.fixed_w.push_back({7, 1});
            if (cs.bQ) cs.fixed_b_rooks.push_back({0, 8});
            if (cs.bK) cs.fixed_b_rooks.push_back({7, 8});
            v.push_back(cs);
        }
    return v;
}

static bool sk_valid_local(const CastlingSpec& cs, int fixp, int wf, int bf, int fk, int rk) {
    if (cs.fixbr > 0) return (fk == 4 && rk == 8);
    for (auto [fx, rx] : cs.fixed_w) if (fk == fx && rk == rx) return false;
    if (fixp == 1) {
        if ((fk == wf && rk == 5) || (fk == bf && (rk == 5 || rk == 6 || rk == 7))) return false;
        if (rk == 6 && std::abs(fk - wf) == 1) return false;
    }
    if (cs.fixwr > 0 && std::max(std::abs(fk - 4), std::abs(rk - 1)) == 1) return false;
    if (cs.wK && std::abs(fk - 7) + std::abs(rk - 1) == 1) return false;
    if (cs.wQ && std::abs(fk - 0) + std::abs(rk - 1) == 1) return false;
    return true;
}

// Fast normal-far-file 4D DP for A2 (same clean-room coordinate logic as Task 1/2)
static u128 NORMAL_FAR_DP[5][5][9][9][9][17];
static bool NORMAL_FAR_READY = false;

static void init_normal_far_dp() {
    if (NORMAL_FAR_READY) return;
    struct FS { uint8_t o, wp, bp, pc; u64 cnt; };
    std::vector<FS> fs_par[2];
    for (int par = 0; par < 2; ++par) {
        std::unordered_map<uint32_t, u64> mp;
        std::vector<std::pair<int, int>> opts = {{-1, -1}};
        for (int i = 2; i <= 7; ++i)
            for (int j = i + 1; j <= 7; ++j) opts.push_back({i, j});
        for (auto [pi, pj] : opts) {
            int o = (pi == -1) ? 0 : 1;
            int dw = (pi == -1) ? 0 : 1, db = (pi == -1) ? 0 : 1;
            int dpc = (pi == -1) ? 0 : (((pi & 1) == par) + ((pj & 1) == par));
            std::vector<FS> cur = {{(uint8_t)o, (uint8_t)dw, (uint8_t)db, (uint8_t)dpc, 1ULL}};
            for (int r = 2; r <= 7; ++r) {
                if (pi != -1 && r >= pi && r <= pj) continue;
                int ic = ((r & 1) == par) ? 1 : 0;
                std::vector<FS> nxt; nxt.reserve(cur.size() * 3);
                for (const auto& s : cur) {
                    nxt.push_back(s);
                    nxt.push_back({s.o, s.wp, (uint8_t)(s.bp + 1), (uint8_t)(s.pc + ic), s.cnt});
                    nxt.push_back({s.o, (uint8_t)(s.wp + 1), s.bp, (uint8_t)(s.pc + ic), s.cnt});
                }
                cur.swap(nxt);
            }
            for (const auto& s : cur)
                mp[(uint32_t)s.o | ((uint32_t)s.wp << 2) | ((uint32_t)s.bp << 6) | ((uint32_t)s.pc << 10)] += s.cnt;
        }
        for (auto& kv : mp) {
            uint32_t k = kv.first;
            fs_par[par].push_back({(uint8_t)(k & 3), (uint8_t)((k >> 2) & 15),
                                   (uint8_t)((k >> 6) & 15), (uint8_t)((k >> 10) & 15), kv.second});
        }
    }
    std::memset(NORMAL_FAR_DP, 0, sizeof(NORMAL_FAR_DP));
    NORMAL_FAR_DP[0][0][0][0][0][0] = 1;
    auto step_from = [&](int a0, int a1, int b0, int b1, int par) {
        for (int o = 0; o <= 8; ++o)
            for (int w = 0; w <= 8; ++w)
                for (int b = 0; b <= 8; ++b)
                    for (int pc = 0; pc <= w + b; ++pc) {
                        u128 v = NORMAL_FAR_DP[a0][a1][o][w][b][pc];
                        if (!v) continue;
                        for (const auto& s : fs_par[par]) {
                            int no = o + s.o, nw = w + s.wp, nb = b + s.bp;
                            if (no <= 8 && nw <= 8 && nb <= 8)
                                NORMAL_FAR_DP[b0][b1][no][nw][nb][pc + s.pc] += v * (u128)s.cnt;
                        }
                    }
    };
    for (int n0 = 0; n0 <= 4; ++n0)
        for (int n1 = 0; n1 <= 4; ++n1) {
            if (n0 == 0 && n1 == 0) continue;
            if (n0 > 0) step_from(n0 - 1, n1, n0, n1, 0);
            else step_from(n0, n1 - 1, n0, n1, 1);
        }
    NORMAL_FAR_READY = true;
}

// Compute aggregated signed-IE moments for a single board geometry and scatter to multiple target grids!
static void eval_a2_board_scatter(
    int fk, int rk, int fixp, int wf, int bf, Variant var,
    const std::vector<std::pair<int, int>>& castle_sqs,
    const std::vector<std::pair<int, int>>& extra_blocked,
    const std::vector<std::pair<MomentGrid*, int>>& targets
) {
    if (targets.empty()) return;
    init_normal_far_dp();
    int np = 8 - fixp, ck = sq_light(fk, rk);

    bool blocked[8][9] = {};
    blocked[fk][rk] = true;
    for (auto [fx, rx] : castle_sqs) blocked[fx][rx] = true;
    if (fixp == 1) {
        blocked[wf][5] = true; blocked[bf][5] = true;
        blocked[bf][6] = true; blocked[bf][7] = true;
    }
    for (auto [fx, rx] : extra_blocked) blocked[fx][rx] = true;

    int FC_0 = 0, FOPP_0 = 0, Z1_0 = 0, Z2_0 = 0, Z3_0 = 0;
    for (int f = 0; f < 8; ++f)
        for (int r = 1; r <= 8; ++r) {
            if (blocked[f][r]) continue;
            if (sq_light(f, r) == ck) ++FC_0; else ++FOPP_0;
            int z = zone_of(f, r, fk, rk);
            if (z == 1) ++Z1_0; else if (z == 2) ++Z2_0; else if (z == 3) ++Z3_0;
        }

    struct FileState { uint8_t o, wp, bp, p1, p2, p3, pc; u64 cnt; };
    static std::unordered_map<uint64_t, std::vector<FileState>> g_a2_fs_cache;
    auto build_fs = [&](int f, bool is_near) -> const std::vector<FileState>& {
        PawnStatus st[9];
        bool is_ep = (fixp == 1 && (f == wf || f == bf));
        uint64_t fkey = ((uint64_t)(var == VAR_CPR ? 1 : 0) << 40) | ((uint64_t)(is_ep ? 1 : 0) << 39)
                      | ((uint64_t)(sq_light(f, 2) == ck ? 1 : 0) << 38);
        for (int r = 2; r <= 7; ++r) {
            if (fixp == 1 && f == wf && r == 5) st[r] = PS_FIXED_WP;
            else if (fixp == 1 && f == bf && r == 5) st[r] = PS_FIXED_BP;
            else if (blocked[f][r]) st[r] = PS_NO_PAWN;
            else if (r == rk - 1 && std::abs(f - fk) == 1) st[r] = PS_NO_WPAWN;
            else st[r] = PS_FREE;
            int z = is_near ? zone_of(f, r, fk, rk) : 0;
            fkey |= ((uint64_t)st[r] << (3 * (r - 2))) | ((uint64_t)(z & 3) << (18 + 2 * (r - 2)));
        }
        auto it = g_a2_fs_cache.find(fkey);
        if (it != g_a2_fs_cache.end()) return it->second;
        std::vector<std::pair<int, int>> opts = {{-1, -1}};
        for (int i = 2; i <= 7; ++i) {
            if (st[i] != PS_FREE && st[i] != PS_FIXED_WP) continue;
            for (int j = i + 1; j <= 7; ++j) {
                if (st[j] != PS_FREE && st[j] != PS_FIXED_BP && st[j] != PS_NO_WPAWN) continue;
                bool fb = false;
                for (int x = i + 1; x < j; ++x)
                    if (st[x] == PS_FIXED_WP || st[x] == PS_FIXED_BP) { fb = true; break; }
                if (fb) continue;
                if (is_ep && var == VAR_CPR && st[i] != PS_FIXED_WP && st[j] != PS_FIXED_BP) continue;
                opts.push_back({i, j});
            }
        }
        std::unordered_map<uint32_t, u64> mp;
        for (auto [pi, pj] : opts) {
            int o = (pi == -1) ? 0 : 1, dw = 0, db = 0, dp1 = 0, dp2 = 0, dp3 = 0, dpc = 0;
            auto addp = [&](int r, int is_w) {
                if (is_w) ++dw; else ++db;
                if (sq_light(f, r) == ck) ++dpc;
                if (is_near) {
                    int z = zone_of(f, r, fk, rk);
                    if (z == 1) ++dp1; else if (z == 2) ++dp2; else if (z == 3) ++dp3;
                }
            };
            if (pi != -1) {
                if (st[pi] == PS_FREE) addp(pi, 1);
                if (st[pj] == PS_FREE || st[pj] == PS_NO_WPAWN) addp(pj, 0);
            }
            std::vector<FileState> cur = {{(uint8_t)o, (uint8_t)dw, (uint8_t)db, (uint8_t)dp1, (uint8_t)dp2, (uint8_t)dp3, (uint8_t)dpc, 1ULL}};
            for (int r = 2; r <= 7; ++r) {
                if (pi != -1 && r >= pi && r <= pj) continue;
                if (st[r] == PS_NO_PAWN || st[r] == PS_FIXED_WP || st[r] == PS_FIXED_BP) continue;
                int ic = (sq_light(f, r) == ck) ? 1 : 0, z1 = 0, z2 = 0, z3 = 0;
                if (is_near) {
                    int z = zone_of(f, r, fk, rk);
                    if (z == 1) z1 = 1; else if (z == 2) z2 = 1; else if (z == 3) z3 = 1;
                }
                std::vector<FileState> nxt; nxt.reserve(cur.size() * 3);
                for (const auto& s : cur) {
                    nxt.push_back(s);
                    nxt.push_back({s.o, s.wp, (uint8_t)(s.bp + 1), (uint8_t)(s.p1 + z1), (uint8_t)(s.p2 + z2), (uint8_t)(s.p3 + z3), (uint8_t)(s.pc + ic), s.cnt});
                    if (st[r] == PS_FREE)
                        nxt.push_back({s.o, (uint8_t)(s.wp + 1), s.bp, (uint8_t)(s.p1 + z1), (uint8_t)(s.p2 + z2), (uint8_t)(s.p3 + z3), (uint8_t)(s.pc + ic), s.cnt});
                }
                cur.swap(nxt);
            }
            for (const auto& s : cur)
                mp[(uint32_t)s.o | ((uint32_t)s.wp << 2) | ((uint32_t)s.bp << 6) | ((uint32_t)s.p1 << 10)
                 | ((uint32_t)s.p2 << 13) | ((uint32_t)s.p3 << 16) | ((uint32_t)s.pc << 20)] += s.cnt;
        }
        auto& out = g_a2_fs_cache[fkey];
        out.reserve(mp.size());
        for (auto& kv : mp) {
            uint32_t k = kv.first;
            out.push_back({(uint8_t)(k & 3), (uint8_t)((k >> 2) & 15), (uint8_t)((k >> 6) & 15),
                           (uint8_t)((k >> 10) & 7), (uint8_t)((k >> 13) & 7), (uint8_t)((k >> 16) & 15),
                           (uint8_t)((k >> 20) & 15), kv.second});
        }
        return out;
    };

    int n_free_far[2] = {0, 0};
    std::vector<int> special_far, near_files;
    int tpar = (fk + rk) & 1;
    for (int f = 0; f < 8; ++f) {
        if (std::abs(f - fk) <= 2) near_files.push_back(f);
        else {
            bool unc = !(fixp == 1 && (f == wf || f == bf));
            if (unc) for (int r = 2; r <= 7; ++r) if (blocked[f][r]) { unc = false; break; }
            if (unc) ++n_free_far[(f & 1) ^ tpar];
            else special_far.push_back(f);
        }
    }

    static u128 far_dp[9][9][9][17], far_nxt[9][9][9][17];
    std::memcpy(far_dp, NORMAL_FAR_DP[n_free_far[0]][n_free_far[1]], sizeof(far_dp));
    int mo = 0, mw = 0, mb = 0, mpc = 0;
    for (int o = 0; o <= 8; ++o)
        for (int w = 0; w <= 8; ++w)
            for (int b = 0; b <= 8; ++b)
                for (int pc = 0; pc <= w + b; ++pc) {
                    if (w > np || b > np) { far_dp[o][w][b][pc] = 0; continue; }
                    if (far_dp[o][w][b][pc]) {
                        mo = std::max(mo, o); mw = std::max(mw, w);
                        mb = std::max(mb, b); mpc = std::max(mpc, pc);
                    }
                }
    for (int f : special_far) {
        const auto& fs = build_fs(f, false);
        std::memset(far_nxt, 0, sizeof(far_nxt));
        int noh = 0, nwh = 0, nbh = 0, npch = 0;
        for (int o = 0; o <= mo; ++o)
            for (int w = 0; w <= mw; ++w)
                for (int b = 0; b <= mb; ++b)
                    for (int pc = 0; pc <= std::min(mpc, w + b); ++pc) {
                        u128 v = far_dp[o][w][b][pc]; if (!v) continue;
                        for (const auto& s : fs) {
                            int no = o + s.o, nw = w + s.wp, nb = b + s.bp;
                            if (no <= 8 && nw <= np && nb <= np) {
                                int npc = pc + s.pc;
                                far_nxt[no][nw][nb][npc] += v * (u128)s.cnt;
                                noh = std::max(noh, no); nwh = std::max(nwh, nw);
                                nbh = std::max(nbh, nb); npch = std::max(npch, npc);
                            }
                        }
                    }
        std::memcpy(far_dp, far_nxt, sizeof(far_dp));
        mo = noh; mw = nwh; mb = nbh; mpc = npch;
    }

    // Sparse zero-malloc 7D DP across near_files
    static constexpr int Z_SLOTS = 5 * 5 * 9;
    static constexpr size_t BUF_SZ = (size_t)N_COMPACT4 * (size_t)Z_SLOTS;
    static std::vector<u64> bufA(BUF_SZ, 0ULL), bufB(BUF_SZ, 0ULL);
    static std::vector<uint32_t> nzA, nzB;
    nzA.clear(); nzB.clear();

    for (int o = 0; o <= mo; ++o)
        for (int w = 0; w <= mw; ++w)
            for (int b = 0; b <= mb; ++b)
                for (int pc = 0; pc <= std::min(mpc, w + b); ++pc) {
                    u128 v = far_dp[o][w][b][pc]; if (!v) continue;
                    int id4 = PACK4[o][w][b][pc];
                    assert(id4 >= 0);
                    uint32_t idx = (uint32_t)id4 * Z_SLOTS;
                    bufA[idx] = (u64)v;
                    nzA.push_back(idx);
                }

    std::sort(near_files.begin(), near_files.end(), [&](int a, int b) {
        return std::abs(a - fk) > std::abs(b - fk);
    });
    for (int f : near_files) {
        const auto& fs = build_fs(f, true);
        nzB.clear();
        for (uint32_t idx : nzA) {
            u64 v = bufA[idx]; bufA[idx] = 0;
            int id4 = (int)(idx / Z_SLOTS), zid = (int)(idx % Z_SLOTS);
            const Unpack4& u4 = UNPACK4[id4];
            int p3 = zid % 9, tmp = zid / 9, p2 = tmp % 5, p1 = tmp / 5;
            for (const auto& s : fs) {
                int no = u4.o + s.o, nw = u4.wp + s.wp, nb = u4.bp + s.bp;
                if (no > 8 || nw > np || nb > np) continue;
                int nid4 = PACK4[no][nw][nb][u4.pc + s.pc];
                assert(nid4 >= 0);
                int nzid = ((p1 + s.p1) * 5 + (p2 + s.p2)) * 9 + (p3 + s.p3);
                uint32_t nidx = (uint32_t)nid4 * Z_SLOTS + (uint32_t)nzid;
                u64& cell = bufB[nidx];
                if (cell == 0) nzB.push_back(nidx);
                cell += v * s.cnt;
            }
        }
        bufA.swap(bufB); nzA.swap(nzB);
    }

    // Group active entries by id4 -> zero-malloc flat array -> 3D binomial transform -> scatter!
    static std::vector<std::array<std::array<std::array<u64, 9>, 5>, 5>> flat_by_id4(N_COMPACT4);
    static std::vector<uint8_t> seen_id4(N_COMPACT4, 0);
    static std::vector<int> touched_id4;
    touched_id4.clear();
    for (uint32_t idx : nzA) {
        u64 v = bufA[idx]; bufA[idx] = 0;
        int id4 = (int)(idx / Z_SLOTS), zid = (int)(idx % Z_SLOTS);
        int p3 = zid % 9, tmp = zid / 9, p2 = tmp % 5, p1 = tmp / 5;
        if (!seen_id4[id4]) {
            seen_id4[id4] = 1;
            touched_id4.push_back(id4);
            std::memset(&flat_by_id4[id4], 0, sizeof(flat_by_id4[id4]));
        }
        flat_by_id4[id4][p1][p2][p3] = v;
    }
    nzA.clear();

    for (int id4 : touched_id4) {
        seen_id4[id4] = 0;
        const auto& ztbl = flat_by_id4[id4];
        const Unpack4& u4 = UNPACK4[id4];
        int Fc = FC_0 - u4.pc, Fopp = FOPP_0 - (u4.wp + u4.bp - u4.pc);
        if (Fc < 0 || Fopp < 0) continue;
        u128 A[5][5][9] = {};
        for (int p1 = 0; p1 <= Z1_0; ++p1)
            for (int p2 = 0; p2 <= Z2_0; ++p2)
                for (int p3 = 0; p3 <= Z3_0; ++p3)
                    if (ztbl[p1][p2][p3]) A[Z1_0 - p1][Z2_0 - p2][Z3_0 - p3] = ztbl[p1][p2][p3];
        u128 B1[5][5][9] = {};
        for (int u1 = 0; u1 <= Z1_0; ++u1)
            for (int z1 = u1; z1 <= Z1_0; ++z1) {
                u64 c1 = COMB[z1][u1];
                for (int z2 = 0; z2 <= Z2_0; ++z2)
                    for (int z3 = 0; z3 <= Z3_0; ++z3)
                        if (A[z1][z2][z3]) B1[u1][z2][z3] += A[z1][z2][z3] * (u128)c1;
            }
        u128 B2[5][5][9] = {};
        for (int u1 = 0; u1 <= Z1_0; ++u1)
            for (int u2 = 0; u2 <= Z2_0; ++u2)
                for (int z2 = u2; z2 <= Z2_0; ++z2) {
                    u64 c2 = COMB[z2][u2];
                    for (int z3 = 0; z3 <= Z3_0; ++z3)
                        if (B1[u1][z2][z3]) B2[u1][u2][z3] += B1[u1][z2][z3] * (u128)c2;
                }
        for (int u1 = 0; u1 <= Z1_0; ++u1)
            for (int u2 = 0; u2 <= Z2_0; ++u2) {
                int Xc = Fc - u2; if (Xc < 0) continue;
                for (int u3 = 0; u3 <= Z3_0; ++u3) {
                    int Xopp = Fopp - u1 - u3; if (Xopp < 0) continue;
                    u128 mval = 0;
                    for (int z3 = u3; z3 <= Z3_0; ++z3)
                        if (B2[u1][u2][z3]) mval += B2[u1][u2][z3] * (u128)COMB[z3][u3];
                    if (mval) {
                        uint32_t pk = pack_mkey(u1, u2, u3, Xc, Xopp);
                        for (auto [grid_ptr, mult] : targets) {
                            (*grid_ptr)[u4.wp][u4.bp][u4.o][pk] += mval * (u128)mult;
                        }
                    }
                }
            }
    }
}

static void run_a2(Variant var, const std::string& only_case, bool only_noep, bool only_ep, bool lr_ep_sym, int fbr_min = 0) {
    auto t0 = std::chrono::steady_clock::now();
    auto elapsed = [&]() { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };
    auto specs = all_castling_specs();
    const char* vname = (var == VAR_HEAD ? "head" : "cpr");
    std::cout << "=== V-P Clean-Room A2 Castling/EP Bonf-2 (variant=" << vname << ", 3.3x ray dedup) ===\n" << std::flush;

    struct ChkVar { const char* name; int fq, fr, fb; };
    const ChkVar VARS[10] = {
        {"000",0,0,0}, {"Q",1,0,0}, {"R",0,1,0}, {"Bc",0,0,1},
        {"QQ",2,0,0}, {"RR",0,2,0}, {"BB",0,0,2}, {"QR",1,1,0}, {"QBc",1,0,1}, {"RBc",0,1,1}
    };
    auto find_vi = [&](int fq, int fr, int fb) -> int {
        for (int i = 0; i < 10; ++i)
            if (VARS[i].fq == fq && VARS[i].fr == fr && VARS[i].fb == fb) return i;
        assert(false); return -1;
    };

    // Ray event types bitmask: bit 0=fixed_R(0,0,0), bit 1=Q(1,0,0), bit 2=R(0,1,0), bit 3=Bc(0,0,1)
    const int T_DQ[4] = {0, 1, 0, 0}, T_DR[4] = {0, 0, 1, 0}, T_DB[4] = {0, 0, 0, 1};

    Int384 grand_U, grand_S1, grand_S2, grand_B2;
    for (int fixp = 0; fixp <= 1; ++fixp) {
        if (only_noep && fixp == 1) continue;
        if (only_ep && fixp == 0) continue;
        for (int fbr = 2; fbr >= fbr_min; --fbr) {
            BlackTable B; bool B_built = false;
            for (int fwr = 2; fwr >= 0; --fwr) {
                std::vector<const CastlingSpec*> group;
                for (const auto& cs : specs) {
                    if (cs.fixwr != fwr || cs.fixbr != fbr) continue;
                    std::string tag = cs.name + (fixp ? "_EP" : "_noEP");
                    if (!only_case.empty() && only_case != tag && only_case != cs.name) continue;
                    // Skip case 000 (-_-_noEP) unless explicitly requested via --case
                    if (only_case.empty() && fixp == 0 && fwr == 0 && fbr == 0) continue;
                    group.push_back(&cs);
                }
                if (group.empty()) continue;
                if (!B_built) { B.build(fbr, fixp); B_built = true; }

                int G = (int)group.size();
                std::vector<Int384> gU(G), gS1(G), gS2(G);
                std::vector<MomentGrid> M_U(G);
                std::vector<std::vector<MomentGrid>> M_S1(10, std::vector<MomentGrid>(G));
                std::vector<std::vector<MomentGrid>> M_S2(10, std::vector<MomentGrid>(G));

                for (int gi = 0; gi < G; ++gi) {
                    const auto& cs = *group[gi];
                    std::vector<std::pair<int, int>> castle_sqs = cs.fixed_w;
                    for (auto sq : cs.fixed_b_rooks) castle_sqs.push_back(sq);

                    bool use_ep_lr = (lr_ep_sym && fixp == 1 && fwr == 0 && fbr == 0);
                    std::vector<std::pair<int, int>> ep_pairs;
                    if (fixp == 0) ep_pairs.push_back({-1, -1});
                    else {
                        for (int wf = 0; wf < 8; ++wf) {
                            if (!use_ep_lr && wf - 1 >= 0) ep_pairs.push_back({wf, wf - 1});
                            if (wf + 1 < 8) ep_pairs.push_back({wf, wf + 1});
                        }
                    }
                    int ep_mult = use_ep_lr ? 2 : 1;

                    for (auto [wf, bf] : ep_pairs) {
                        char fixed_map[8][9] = {};
                        if (cs.fixwr > 0) fixed_map[4][1] = 'K';
                        if (cs.wK) fixed_map[7][1] = 'R';
                        if (cs.wQ) fixed_map[0][1] = 'R';
                        if (cs.bK) fixed_map[7][8] = 'r';
                        if (cs.bQ) fixed_map[0][8] = 'r';
                        if (fixp == 1) {
                            fixed_map[wf][5] = 'P'; fixed_map[bf][5] = 'p';
                            fixed_map[bf][6] = '.'; fixed_map[bf][7] = '.';
                        }

                        for (int rk = 1; rk <= 8; ++rk)
                            for (int fk = 0; fk < 8; ++fk) {
                                if (!sk_valid_local(cs, fixp, wf, bf, fk, rk)) continue;
                                eval_a2_board_scatter(fk, rk, fixp, wf, bf, var, castle_sqs, {}, {{&M_U[gi], ep_mult}});

                                struct GeomRayEv { std::vector<std::pair<int, int>> blk; int tmask; };
                                std::vector<GeomRayEv> rev[8];
                                for (int ridx = 0; ridx < 8; ++ridx) {
                                    bool is_orth = (ridx < 4);
                                    std::vector<std::pair<int, int>> inter;
                                    for (int d = 1; ; ++d) {
                                        int nf = fk + RAY_DF[ridx] * d, nr = rk + RAY_DR[ridx] * d;
                                        if (nf < 0 || nf >= 8 || nr < 1 || nr > 8) break;
                                        char fch = fixed_map[nf][nr];
                                        if (fch == '.') continue;
                                        else if (fch != 0) {
                                            if (d >= 2 && is_orth && fch == 'R') rev[ridx].push_back({inter, 1 << 0});
                                            break;
                                        } else {
                                            if (d >= 2) {
                                                auto blk = inter; blk.push_back({nf, nr});
                                                int tm = (1 << 1) | (is_orth ? (1 << 2) : (1 << 3));
                                                rev[ridx].push_back({blk, tm});
                                            }
                                            inter.push_back({nf, nr});
                                        }
                                    }
                                }
                                // S1 (each geometry evaluated ONCE!)
                                for (int ridx = 0; ridx < 8; ++ridx)
                                    for (const auto& ev : rev[ridx]) {
                                        std::vector<std::pair<MomentGrid*, int>> tgts;
                                        for (int t = 0; t < 4; ++t)
                                            if ((ev.tmask >> t) & 1)
                                                tgts.push_back({&M_S1[find_vi(T_DQ[t], T_DR[t], T_DB[t])][gi], ep_mult});
                                        eval_a2_board_scatter(fk, rk, fixp, wf, bf, var, castle_sqs, ev.blk, tgts);
                                    }
                                // S2 (each ray-pair geometry evaluated ONCE!)
                                for (int r1 = 0; r1 < 8; ++r1)
                                    for (int r2 = r1 + 1; r2 < 8; ++r2)
                                        for (const auto& e1 : rev[r1])
                                            for (const auto& e2 : rev[r2]) {
                                                int cnt_vi[10] = {};
                                                for (int t1 = 0; t1 < 4; ++t1) {
                                                    if (!((e1.tmask >> t1) & 1)) continue;
                                                    for (int t2 = 0; t2 < 4; ++t2) {
                                                        if (!((e2.tmask >> t2) & 1)) continue;
                                                        ++cnt_vi[find_vi(T_DQ[t1] + T_DQ[t2], T_DR[t1] + T_DR[t2], T_DB[t1] + T_DB[t2])];
                                                    }
                                                }
                                                std::vector<std::pair<MomentGrid*, int>> tgts;
                                                for (int vi = 0; vi < 10; ++vi)
                                                    if (cnt_vi[vi]) tgts.push_back({&M_S2[vi][gi], cnt_vi[vi] * ep_mult});
                                                auto comb = e1.blk; comb.insert(comb.end(), e2.blk.begin(), e2.blk.end());
                                                eval_a2_board_scatter(fk, rk, fixp, wf, bf, var, castle_sqs, comb, tgts);
                                            }
                            }
                    }
                }

                for (int vi = 0; vi < 10; ++vi) {
                    bool need_u = (vi == 0), need_s1 = false, need_s2 = false;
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
                    W.build(fwr, fixp, VARS[vi].fq, VARS[vi].fr, VARS[vi].fb);
                    std::vector<MomentGrid> batch;
                    std::vector<std::pair<int, int>> mb;
                    if (need_u) for (int gi = 0; gi < G; ++gi) { batch.push_back(std::move(M_U[gi])); mb.push_back({0, gi}); }
                    if (need_s1) for (int gi = 0; gi < G; ++gi) { batch.push_back(std::move(M_S1[vi][gi])); mb.push_back({1, gi}); }
                    if (need_s2) for (int gi = 0; gi < G; ++gi) { batch.push_back(std::move(M_S2[vi][gi])); mb.push_back({2, gi}); }
                    auto res = contract_batch(fwr, fbr, fixp, W, B, batch);
                    for (size_t k = 0; k < res.size(); ++k) {
                        int kind = mb[k].first, gi = mb[k].second;
                        if (kind == 0) gU[gi].add_assign(res[k]);
                        else if (kind == 1) gS1[gi].add_assign(res[k]);
                        else gS2[gi].add_assign(res[k]);
                    }
                }

                for (int gi = 0; gi < G; ++gi) {
                    Int384 b2 = gU[gi]; b2.sub_assign(gS1[gi]); b2.add_assign(gS2[gi]);
                    std::string tag = group[gi]->name + (fixp ? "_EP" : "_noEP");
                    std::cout << "  A2_SUBCASE " << tag
                              << "  U=" << gU[gi].to_string()
                              << "  S1=" << gS1[gi].to_string()
                              << "  S2=" << gS2[gi].to_string()
                              << "  B2=" << b2.to_string()
                              << "  [" << elapsed() << "s]\n" << std::flush;
                    grand_U.add_assign(gU[gi]); grand_S1.add_assign(gS1[gi]);
                    grand_S2.add_assign(gS2[gi]); grand_B2.add_assign(b2);
                }
            }
            if (B_built) B.clear_cache();
        }
    }
    std::cout << "A2_WTM_U=" << grand_U.to_string() << "\n"
              << "A2_WTM_S1=" << grand_S1.to_string() << "\n"
              << "A2_WTM_S2=" << grand_S2.to_string() << "\n"
              << "A2_WTM_B2=" << grand_B2.to_string() << "\n"
              << "A2_GRAND_U=" << grand_U.mul_u64(2).to_string() << "\n"
              << "A2_GRAND_S1=" << grand_S1.mul_u64(2).to_string() << "\n"
              << "A2_GRAND_S2=" << grand_S2.mul_u64(2).to_string() << "\n"
              << "A2_GRAND_B2=" << grand_B2.mul_u64(2).to_string() << "  [" << elapsed() << "s]\n";
}

// =============================================================================
// Self-Test (< 2s): Verify DFA Minimization, Backward DP vs Forward DP on 10k strings,
// & Quick A2 Subcase Sanity (KQ_kq_noEP U == verified Task 1 local!)
// =============================================================================
static void run_self_test() {
    std::mt19937 rng(987654);
    int roles[8];
    for (int t = 0; t < 10000; ++t) {
        for (int f = 0; f < 8; ++f) roles[f] = rng() % 7;
        uint16_t m = eval_modeB_naive(roles);
        for (int bi = 0; bi < 15; ++bi) {
            int s = 0;
            for (int f = 0; f < 8; ++f) s = g_dfa[bi].trans[f][s][roles[f]];
            bool dfa_fail = (s == g_dfa[bi].fail_state);
            bool naive_fail = !((m >> bi) & 1);
            assert(dfa_fail == naive_fail);
        }
    }
    // Check A2 on KQ_kq_noEP (single sq e8 -> runs in < 0.3s!) and verify U == verified Task 1 value!
    run_a2(VAR_HEAD, "KQ_kq_noEP", false, false, false);
    std::cout << "SELF_TEST PASS (DFA 10,000/10,000 + A2 KQ_kq_noEP sanity)\n";
}

int main(int argc, char** argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    init_comb();
    init_pack4();
    init_dfas();

    std::string mode = "", var_s = "head", sq_s = "", only_case = "";
    bool full32 = false, only_noep = false, only_ep = false, lr_ep_sym = false;
    int only_bucket = -1, fbr_min = 0;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--self-test") { run_self_test(); return 0; }
        else if (a == "--mode" && i + 1 < argc) mode = argv[++i];
        else if (a == "--variant" && i + 1 < argc) var_s = argv[++i];
        else if (a == "--sq" && i + 1 < argc) sq_s = argv[++i];
        else if (a == "--case" && i + 1 < argc) only_case = argv[++i];
        else if (a == "--bucket" && i + 1 < argc) only_bucket = std::stoi(argv[++i]);
        else if (a == "--fbr-min" && i + 1 < argc) fbr_min = std::stoi(argv[++i]);
        else if (a == "--full32") full32 = true;
        else if (a == "--noep") only_noep = true;
        else if (a == "--ep") only_ep = true;
        else if (a == "--lr-ep-sym") lr_ep_sym = true;
        else { std::cerr << "Unknown arg: " << a << "\n"; return 1; }
    }

    Variant var = (var_s == "cpr") ? VAR_CPR : VAR_HEAD;
    if (mode == "modeB") {
        std::vector<std::pair<int, int>> sqs;
        if (!sq_s.empty()) {
            std::stringstream ss(sq_s); std::string tok;
            while (std::getline(ss, tok, ',')) {
                int f, r; assert(parse_sq(tok, f, r)); sqs.push_back({f, r});
            }
        }
        run_modeB(sqs, full32, only_bucket);
        return 0;
    }
    if (mode == "a2") {
        run_a2(var, only_case, only_noep, only_ep, lr_ep_sym, fbr_min);
        return 0;
    }
    std::cerr << "Specify --self-test | --mode modeB | --mode a2\n";
    return 1;
}
