#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <numeric>
#include <random>
#include <sstream>
#include <string>
#include <unordered_set>
#include <vector>
#include <x86intrin.h>

namespace {

// ============================================================================
// Exact 192-bit unsigned integer (3 x uint64_t, little-endian)
// ============================================================================
struct u192 {
    uint64_t w[3];
    static inline u192 zero() { return {{0, 0, 0}}; }
    static inline u192 one() { return {{1, 0, 0}}; }
    inline bool is_zero() const { return (w[0] | w[1] | w[2]) == 0; }
    inline bool operator==(const u192& o) const {
        return w[0] == o.w[0] && w[1] == o.w[1] && w[2] == o.w[2];
    }
    inline bool operator!=(const u192& o) const { return !(*this == o); }
    inline bool operator<(const u192& o) const {
        if (w[2] != o.w[2]) return w[2] < o.w[2];
        if (w[1] != o.w[1]) return w[1] < o.w[1];
        return w[0] < o.w[0];
    }
};

inline void add_to(u192& dst, const u192& src) {
    unsigned char c = _addcarry_u64(0, dst.w[0], src.w[0], &dst.w[0]);
    c = _addcarry_u64(c, dst.w[1], src.w[1], &dst.w[1]);
    _addcarry_u64(c, dst.w[2], src.w[2], &dst.w[2]);
}

inline void sub_from(u192& dst, const u192& src) {
    unsigned char b = _subborrow_u64(0, dst.w[0], src.w[0], &dst.w[0]);
    b = _subborrow_u64(b, dst.w[1], src.w[1], &dst.w[1]);
    _subborrow_u64(b, dst.w[2], src.w[2], &dst.w[2]);
}

inline u192 mul_u64(const u192& a, uint64_t m) {
    u192 res = u192::zero();
    __uint128_t p0 = (__uint128_t)a.w[0] * m;
    res.w[0] = (uint64_t)p0;
    __uint128_t p1 = (__uint128_t)a.w[1] * m + (uint64_t)(p0 >> 64);
    res.w[1] = (uint64_t)p1;
    __uint128_t p2 = (__uint128_t)a.w[2] * m + (uint64_t)(p1 >> 64);
    res.w[2] = (uint64_t)p2;
    return res;
}

std::string to_dec(u192 v) {
    if (v.is_zero()) return "0";
    std::vector<uint64_t> chunks;
    constexpr uint64_t BASE = 1000000000000000000ULL; // 10^18
    while (!v.is_zero()) {
        __uint128_t rem = 0;
        for (int i = 2; i >= 0; --i) {
            __uint128_t cur = (rem << 64) | v.w[i];
            v.w[i] = (uint64_t)(cur / BASE);
            rem = cur % BASE;
        }
        chunks.push_back((uint64_t)rem);
    }
    std::ostringstream oss;
    oss << chunks.back();
    for (int i = (int)chunks.size() - 2; i >= 0; --i) {
        char buf[32];
        std::snprintf(buf, sizeof(buf), "%018llu", (unsigned long long)chunks[i]);
        oss << buf;
    }
    return oss.str();
}

// Uniform random u192 in [0, limit - 1] via 192-bit rejection sampling
u192 rand_u192(std::mt19937_64& rng, const u192& limit) {
    int top_word = 2;
    while (top_word > 0 && limit.w[top_word] == 0) --top_word;
    uint64_t top_val = limit.w[top_word];
    uint64_t mask = top_val;
    mask |= mask >> 1;
    mask |= mask >> 2;
    mask |= mask >> 4;
    mask |= mask >> 8;
    mask |= mask >> 16;
    mask |= mask >> 32;
    while (true) {
        u192 r = u192::zero();
        for (int i = 0; i < top_word; ++i) r.w[i] = rng();
        r.w[top_word] = rng() & mask;
        if (r < limit) return r;
    }
}

// ============================================================================
// Chess Geometry & 411 r45-Preserving Orbits (Design 1B)
// ============================================================================
static constexpr int ORIG[5] = {1, 2, 1, 1, 2};
inline int sq_r(int sq) { return sq >> 3; }
inline int sq_f(int sq) { return sq & 7; }
inline int is_light(int sq) { return ((sq >> 3) + (sq & 7)) & 1; }

bool attacks_pt(int pt, int u, int v) {
    if (u == v) return false;
    int dr = std::abs(sq_r(u) - sq_r(v));
    int df = std::abs(sq_f(u) - sq_f(v));
    switch (pt) {
        case 0: return dr == 0 || df == 0 || dr == df;
        case 1: return dr == 0 || df == 0;
        case 2:
        case 3: return dr == df;
        case 4: return (dr == 1 && df == 2) || (dr == 2 && df == 1);
    }
    return false;
}

static const int DIRS[8][2] = {
    {-1,0},{1,0},{0,-1},{0,1},{-1,-1},{-1,1},{1,-1},{1,1}
};
static const int KNIGHT_DIRS[8][2] = {
    {-2,-1},{-2,1},{-1,-2},{-1,2},{1,-2},{1,2},{2,-1},{2,1}
};

uint64_t get_allowed_mask(int sw, int sb, int pt, bool own_is_w) {
    int k_opp = own_is_w ? sb : sw;
    uint64_t m = 0;
    for (int sq = 0; sq < 64; ++sq) {
        if (sq == sw || sq == sb) continue;
        if (pt == 2 && !is_light(sq)) continue;
        if (pt == 3 && is_light(sq)) continue;
        if (!attacks_pt(pt, sq, k_opp)) m |= (1ULL << sq);
    }
    return m;
}

bool is_connected_pt(int sw, int sb, int pt, bool own_is_w) {
    uint64_t allowed = get_allowed_mask(sw, sb, pt, own_is_w);
    if (!allowed) return false;
    int start = __builtin_ctzll(allowed);
    uint64_t vis = (1ULL << start);
    int q[64], head = 0, tail = 0;
    q[tail++] = start;
    while (head < tail) {
        int u = q[head++];
        int r = sq_r(u), f = sq_f(u);
        if (pt == 4) {
            for (int d = 0; d < 8; ++d) {
                int nr = r + KNIGHT_DIRS[d][0], nf = f + KNIGHT_DIRS[d][1];
                if (nr >= 0 && nr < 8 && nf >= 0 && nf < 8) {
                    int v = nr * 8 + nf;
                    uint64_t bit = 1ULL << v;
                    if ((allowed & bit) && !(vis & bit)) {
                        vis |= bit;
                        q[tail++] = v;
                    }
                }
            }
        } else {
            int d_start = (pt == 2 || pt == 3) ? 4 : 0;
            int d_end = (pt == 1) ? 4 : 8;
            for (int d = d_start; d < d_end; ++d) {
                int nr = r + DIRS[d][0], nf = f + DIRS[d][1];
                while (nr >= 0 && nr < 8 && nf >= 0 && nf < 8) {
                    int v = nr * 8 + nf;
                    if (v == sw || v == sb) break;
                    uint64_t bit = 1ULL << v;
                    if ((allowed & bit) && !(vis & bit)) {
                        vis |= bit;
                        q[tail++] = v;
                    }
                    nr += DIRS[d][0];
                    nf += DIRS[d][1];
                }
            }
        }
    }
    return vis == allowed;
}

int r45_sym_transform(int sq, int sym) {
    int r = sq_r(sq), f = sq_f(sq);
    switch (sym) {
        case 0: return r * 8 + f;
        case 1: return r * 8 + (7 - f);
        case 2: return (7 - r) * 8 + f;
        case 3: return (7 - r) * 8 + (7 - f);
    }
    return sq;
}

struct Orbit {
    int rep_sw, rep_sb;
    int size;
    std::vector<std::pair<int, int>> members;
};

std::vector<Orbit> build_r45_orbits() {
    std::map<std::pair<int, int>, Orbit> mp;
    for (int sw = 0; sw < 64; ++sw) {
        if (sq_r(sw) == 3 || sq_r(sw) == 4) continue;
        for (int sb = 0; sb < 64; ++sb) {
            if (sq_r(sb) == 3 || sq_r(sb) == 4) continue;
            if (std::max(std::abs(sq_r(sw) - sq_r(sb)), std::abs(sq_f(sw) - sq_f(sb))) < 2)
                continue;
            bool ok = true;
            for (int pt = 0; pt < 5 && ok; ++pt) {
                if (!is_connected_pt(sw, sb, pt, true) || !is_connected_pt(sw, sb, pt, false))
                    ok = false;
            }
            if (!ok) continue;
            std::pair<int, int> can = {99, 99};
            for (int s = 0; s < 4; ++s) {
                can = std::min(can, {r45_sym_transform(sw, s), r45_sym_transform(sb, s)});
            }
            auto& o = mp[can];
            if (o.members.empty()) {
                o.rep_sw = can.first;
                o.rep_sb = can.second;
                o.size = 0;
            }
            o.members.push_back({sw, sb});
            o.size++;
        }
    }
    std::vector<Orbit> res;
    for (auto& kv : mp) res.push_back(std::move(kv.second));
    return res;
}

inline bool king_diag_forbidden(int sq, int sw, int sb) {
    if (sq == sw || sq == sb) return true;
    int r = sq_r(sq), f = sq_f(sq);
    if (std::abs(r - sq_r(sw)) == 1 && std::abs(f - sq_f(sw)) == 1) return true;
    if (std::abs(r - sq_r(sb)) == 1 && std::abs(f - sq_f(sb)) == 1) return true;
    return false;
}

void compute_sq_masks(int sw, int sb, int w_mask[64], int b_mask[64]) {
    for (int sq = 0; sq < 64; ++sq) {
        w_mask[sq] = 0;
        b_mask[sq] = 0;
        if (sq == sw || sq == sb) continue;
        int light = is_light(sq);
        for (int pt = 0; pt < 5; ++pt) {
            if (pt == 2 && !light) continue;
            if (pt == 3 && light) continue;
            if (!attacks_pt(pt, sq, sb)) w_mask[sq] |= (1 << pt);
            if (!attacks_pt(pt, sq, sw)) b_mask[sq] |= (1 << pt);
        }
    }
}

// ============================================================================
// 1. Exact Raw DP (F_{no_diag} \cap {r45 empty}, N <= 26)
// ============================================================================
u192 compute_raw_orbit(int sw, int sb, const int w_mask[64], const int b_mask[64]) {
    int w_tot[64];
    for (int sq = 0; sq < 64; ++sq) {
        w_tot[sq] = __builtin_popcount((unsigned)w_mask[sq]) + __builtin_popcount((unsigned)b_mask[sq]);
    }
    std::array<u192, 27> dp;
    for (int k = 0; k < 27; ++k) dp[k] = u192::zero();
    dp[0] = u192::one();

    int halves[2][3] = {{0, 1, 2}, {5, 6, 7}};
    for (int hi = 0; hi < 2; ++hi) {
        std::array<std::array<u192, 27>, 8> buf, nbuf;
        for (int m = 0; m < 8; ++m)
            for (int k = 0; k < 27; ++k)
                buf[m][k] = u192::zero();
        buf[0] = dp;

        for (int f = 0; f < 8; ++f) {
            for (int m = 0; m < 8; ++m)
                for (int k = 0; k < 27; ++k)
                    nbuf[m][k] = u192::zero();

            int sqs[3];
            bool ok_sq[3];
            for (int ri = 0; ri < 3; ++ri) {
                sqs[ri] = halves[hi][ri] * 8 + f;
                ok_sq[ri] = !king_diag_forbidden(sqs[ri], sw, sb);
            }
            for (int pm = 0; pm < 8; ++pm) {
                bool any_nz = false;
                for (int k = 0; k < 27; ++k) if (!buf[pm][k].is_zero()) { any_nz = true; break; }
                if (!any_nz) continue;

                for (int cm = 0; cm < 8; ++cm) {
                    bool bad = false;
                    uint64_t prod = 1;
                    int cnt = 0;
                    for (int ri = 0; ri < 3; ++ri) {
                        if ((cm >> ri) & 1) {
                            if (!ok_sq[ri]) { bad = true; break; }
                            if (ri > 0 && ((pm >> (ri - 1)) & 1)) { bad = true; break; }
                            if (ri < 2 && ((pm >> (ri + 1)) & 1)) { bad = true; break; }
                            prod *= (uint64_t)w_tot[sqs[ri]];
                            cnt++;
                        }
                    }
                    if (bad || prod == 0) continue;
                    if (prod == 1) {
                        for (int k = 0; k + cnt < 27; ++k) {
                            if (!buf[pm][k].is_zero()) add_to(nbuf[cm][k + cnt], buf[pm][k]);
                        }
                    } else {
                        for (int k = 0; k + cnt < 27; ++k) {
                            if (!buf[pm][k].is_zero()) add_to(nbuf[cm][k + cnt], mul_u64(buf[pm][k], prod));
                        }
                    }
                }
            }
            buf = nbuf;
        }
        for (int k = 0; k < 27; ++k) {
            dp[k] = u192::zero();
            for (int m = 0; m < 8; ++m) add_to(dp[k], buf[m][k]);
        }
    }
    u192 tot = u192::zero();
    for (int k = 0; k < 27; ++k) add_to(tot, dp[k]);
    return tot;
}

// ============================================================================
// 2. Exact Sigma_ok^A DP (Light 72x72x81 -> Dark 144x144x81)
// ============================================================================
struct LightMeta {
    int s_l[72];
    bool can_prom[72];
    int pw_max[72];
    int to_36[72];
    struct Pred { int src; int dp; };
    std::vector<Pred> preds[72][5];
    // For forward sampling transitions:
    int next_cl[72][5]; // -1 if forbidden (bl == 3 and pt == 2)
    int inc_pw[72][5];

    LightMeta() {
        for (int q = 0; q < 2; ++q)
          for (int r = 0; r < 3; ++r)
            for (int n = 0; n < 3; ++n)
              for (int bl = 0; bl < 4; ++bl) {
                int cl = ((q * 3 + r) * 3 + n) * 4 + bl;
                s_l[cl] = q + r + n + (bl >= 1 ? 1 : 0);
                can_prom[cl] = (q == 1 || r == 2 || n == 2 || bl >= 1);
                pw_max[cl] = can_prom[cl] ? std::min(8, 15 - s_l[cl]) : 0;
                to_36[cl] = ((q * 3 + r) * 3 + n) * 2 + (bl >= 1 ? 1 : 0);

                int c[5] = {q, r, bl, 0, n};
                int strides[5] = {36, 12, 1, 0, 4};
                for (int pt = 0; pt < 5; ++pt) {
                    if (pt == 3) {
                        next_cl[cl][pt] = -1;
                        inc_pw[cl][pt] = 0;
                    } else if (pt == 2) {
                        if (bl >= 3) {
                            next_cl[cl][pt] = -1;
                            inc_pw[cl][pt] = 0;
                        } else {
                            next_cl[cl][pt] = cl + 1;
                            inc_pw[cl][pt] = (bl >= 1) ? 1 : 0;
                        }
                    } else {
                        if (c[pt] < ORIG[pt]) {
                            next_cl[cl][pt] = cl + strides[pt];
                            inc_pw[cl][pt] = 0;
                        } else {
                            next_cl[cl][pt] = cl;
                            inc_pw[cl][pt] = 1;
                        }
                    }
                }
              }
        for (int cl = 0; cl < 72; ++cl) {
            for (int pt = 0; pt < 5; ++pt) {
                int dst = next_cl[cl][pt];
                if (dst >= 0) preds[dst][pt].push_back({cl, inc_pw[cl][pt]});
            }
        }
    }
};

struct DarkMeta {
    int s_d[144];
    bool can_prom[144];
    int pw_max[144];
    int from_36[36]; // (q,r,n,bl_bit) -> cd with bd=0
    struct Pred { int src; int dp; };
    std::vector<Pred> preds[144][5];
    int next_cd[144][5]; // -1 if forbidden (bd == 3 and pt == 3, or pt == 2)
    int inc_pw[144][5];
    int to_36[144];
    int bd_of[144];

    DarkMeta() {
        for (int q = 0; q < 2; ++q)
          for (int r = 0; r < 3; ++r)
            for (int n = 0; n < 3; ++n)
              for (int blb = 0; blb < 2; ++blb)
                for (int bd = 0; bd < 4; ++bd) {
                    int cd = (((q * 3 + r) * 3 + n) * 2 + blb) * 4 + bd;
                    int c36 = ((q * 3 + r) * 3 + n) * 2 + blb;
                    if (bd == 0) from_36[c36] = cd;
                    to_36[cd] = c36;
                    bd_of[cd] = bd;
                    s_d[cd] = q + r + n + blb + (bd >= 1 ? 1 : 0);
                    can_prom[cd] = (q == 1 || r == 2 || n == 2 || blb == 1 || bd >= 1);
                    pw_max[cd] = can_prom[cd] ? std::min(8, 15 - s_d[cd]) : 0;

                    int c[5] = {q, r, blb, bd, n};
                    int strides[5] = {72, 24, 0, 1, 8};
                    for (int pt = 0; pt < 5; ++pt) {
                        if (pt == 2) {
                            next_cd[cd][pt] = -1;
                            inc_pw[cd][pt] = 0;
                        } else if (pt == 3) {
                            if (bd >= 3) {
                                next_cd[cd][pt] = -1;
                                inc_pw[cd][pt] = 0;
                            } else {
                                next_cd[cd][pt] = cd + 1;
                                inc_pw[cd][pt] = (bd >= 1) ? 1 : 0;
                            }
                        } else {
                            if (c[pt] < ORIG[pt]) {
                                next_cd[cd][pt] = cd + strides[pt];
                                inc_pw[cd][pt] = 0;
                            } else {
                                next_cd[cd][pt] = cd;
                                inc_pw[cd][pt] = 1;
                            }
                        }
                    }
                }
        for (int cd = 0; cd < 144; ++cd) {
            for (int pt = 0; pt < 5; ++pt) {
                int dst = next_cd[cd][pt];
                if (dst >= 0) preds[dst][pt].push_back({cd, inc_pw[cd][pt]});
            }
        }
    }
};

static LightMeta g_lm;
static DarkMeta g_dm;

struct LightDP {
    std::vector<u192> data;
    LightDP() : data(72 * 72 * 81, u192::zero()) {}
    inline void clear_zero() { std::memset(data.data(), 0, data.size() * sizeof(u192)); }
    inline void init_one() { clear_zero(); data[0] = u192::one(); }
    inline u192* block(int cw, int cb) { return &data[(cw * 72 + cb) * 81]; }
    inline const u192* block(int cw, int cb) const { return &data[(cw * 72 + cb) * 81]; }
    void add_inplace(const LightDP& o) {
        for (size_t i = 0; i < data.size(); ++i) {
            if (!o.data[i].is_zero()) add_to(data[i], o.data[i]);
        }
    }
    void sub_inplace(const LightDP& o) {
        for (size_t i = 0; i < data.size(); ++i) {
            if (!o.data[i].is_zero()) sub_from(data[i], o.data[i]);
        }
    }
};

struct DarkDP {
    std::vector<u192> data;
    DarkDP() : data(144 * 144 * 81, u192::zero()) {}
    inline void clear_zero() { std::memset(data.data(), 0, data.size() * sizeof(u192)); }
    inline u192* block(int cw, int cb) { return &data[(cw * 144 + cb) * 81]; }
    inline const u192* block(int cw, int cb) const { return &data[(cw * 144 + cb) * 81]; }
    void add_inplace(const DarkDP& o) {
        for (size_t i = 0; i < data.size(); ++i) {
            if (!o.data[i].is_zero()) add_to(data[i], o.data[i]);
        }
    }
    void sub_inplace(const DarkDP& o) {
        for (size_t i = 0; i < data.size(); ++i) {
            if (!o.data[i].is_zero()) sub_from(data[i], o.data[i]);
        }
    }
};

void apply_light_inplace(LightDP& dp, int wm, int bm, bool keep_self) {
    if (wm == 0 && bm == 0) {
        if (!keep_self) dp.clear_zero();
        return;
    }
    for (int cw = 71; cw >= 0; --cw) {
        int sw = g_lm.s_l[cw];
        int pw_max = g_lm.pw_max[cw];
        for (int cb = 71; cb >= 0; --cb) {
            int sb = g_lm.s_l[cb];
            if (sw + sb > 26) continue;
            int max_p_sum = std::min(12, 26 - sw - sb);
            int pb_cap = g_lm.pw_max[cb];
            u192* dst = dp.block(cw, cb);

            const u192* s00[16]; int n00 = 0;
            const u192* s10[16]; int n10 = 0;
            const u192* s01[16]; int n01 = 0;
            for (int pt = 0; pt < 5; ++pt) {
                if (!(wm & (1 << pt))) continue;
                for (const auto& pr : g_lm.preds[cw][pt]) {
                    const u192* p = dp.block(pr.src, cb);
                    if (pr.dp == 0) s00[n00++] = p;
                    else s10[n10++] = p;
                }
            }
            for (int pt = 0; pt < 5; ++pt) {
                if (!(bm & (1 << pt))) continue;
                for (const auto& pr : g_lm.preds[cb][pt]) {
                    const u192* p = dp.block(cw, pr.src);
                    if (pr.dp == 0) s00[n00++] = p;
                    else s01[n01++] = p;
                }
            }
            int pw_hi = std::min(pw_max, max_p_sum);
            if (!keep_self) {
                for (int pw = pw_hi; pw >= 0; --pw) {
                    int pb_hi = std::min(pb_cap, max_p_sum - pw);
                    for (int pb = pb_hi; pb >= 0; --pb) {
                        u192 acc = u192::zero();
                        for (int i = 0; i < n00; ++i) add_to(acc, s00[i][pw * 9 + pb]);
                        if (pw > 0) for (int i = 0; i < n10; ++i) add_to(acc, s10[i][(pw - 1) * 9 + pb]);
                        if (pb > 0) for (int i = 0; i < n01; ++i) add_to(acc, s01[i][pw * 9 + (pb - 1)]);
                        dst[pw * 9 + pb] = acc;
                    }
                }
            } else {
                for (int pw = pw_hi; pw >= 0; --pw) {
                    int pb_hi = std::min(pb_cap, max_p_sum - pw);
                    for (int pb = pb_hi; pb >= 1; --pb) {
                        u192 acc = dst[pw * 9 + pb];
                        for (int i = 0; i < n00; ++i) add_to(acc, s00[i][pw * 9 + pb]);
                        if (pw > 0) for (int i = 0; i < n10; ++i) add_to(acc, s10[i][(pw - 1) * 9 + pb]);
                        for (int i = 0; i < n01; ++i) add_to(acc, s01[i][pw * 9 + (pb - 1)]);
                        dst[pw * 9 + pb] = acc;
                    }
                    u192 acc0 = dst[pw * 9];
                    for (int i = 0; i < n00; ++i) add_to(acc0, s00[i][pw * 9]);
                    if (pw > 0) for (int i = 0; i < n10; ++i) add_to(acc0, s10[i][(pw - 1) * 9]);
                    dst[pw * 9] = acc0;
                }
            }
        }
    }
}

void apply_dark_inplace(DarkDP& dp, int wm, int bm, bool keep_self) {
    if (wm == 0 && bm == 0) {
        if (!keep_self) dp.clear_zero();
        return;
    }
    static uint8_t nz[144 * 144];
    for (int cw = 0; cw < 144; ++cw) {
        int sw = g_dm.s_d[cw];
        int pw_max = g_dm.pw_max[cw];
        for (int cb = 0; cb < 144; ++cb) {
            int sb = g_dm.s_d[cb];
            if (sw + sb > 26) { nz[cw * 144 + cb] = 0; continue; }
            int max_p_sum = std::min(12, 26 - sw - sb);
            int pw_hi = std::min(pw_max, max_p_sum);
            int pb_cap = g_dm.pw_max[cb];
            const u192* b = dp.block(cw, cb);
            uint64_t or_v = 0;
            for (int pw = 0; pw <= pw_hi; ++pw) {
                int pb_hi = std::min(pb_cap, max_p_sum - pw);
                for (int pb = 0; pb <= pb_hi; ++pb) {
                    const u192& v = b[pw * 9 + pb];
                    or_v |= v.w[0] | v.w[1] | v.w[2];
                }
            }
            nz[cw * 144 + cb] = (or_v != 0) ? 1 : 0;
        }
    }
    for (int cw = 143; cw >= 0; --cw) {
        int sw = g_dm.s_d[cw];
        int pw_max = g_dm.pw_max[cw];
        for (int cb = 143; cb >= 0; --cb) {
            int sb = g_dm.s_d[cb];
            if (sw + sb > 26) continue;
            int max_p_sum = std::min(12, 26 - sw - sb);
            int pb_cap = g_dm.pw_max[cb];
            u192* dst = dp.block(cw, cb);

            const u192* s00[16]; int n00 = 0;
            const u192* s10[16]; int n10 = 0;
            const u192* s01[16]; int n01 = 0;
            for (int pt = 0; pt < 5; ++pt) {
                if (!(wm & (1 << pt))) continue;
                for (const auto& pr : g_dm.preds[cw][pt]) {
                    if (!nz[pr.src * 144 + cb]) continue;
                    const u192* p = dp.block(pr.src, cb);
                    if (pr.dp == 0) s00[n00++] = p;
                    else s10[n10++] = p;
                }
            }
            for (int pt = 0; pt < 5; ++pt) {
                if (!(bm & (1 << pt))) continue;
                for (const auto& pr : g_dm.preds[cb][pt]) {
                    if (!nz[cw * 144 + pr.src]) continue;
                    const u192* p = dp.block(cw, pr.src);
                    if (pr.dp == 0) s00[n00++] = p;
                    else s01[n01++] = p;
                }
            }
            if (n00 + n10 + n01 == 0) {
                if (!keep_self && nz[cw * 144 + cb]) {
                    int pw_hi = std::min(pw_max, max_p_sum);
                    for (int pw = pw_hi; pw >= 0; --pw) {
                        int pb_hi = std::min(pb_cap, max_p_sum - pw);
                        for (int pb = pb_hi; pb >= 0; --pb) dst[pw * 9 + pb] = u192::zero();
                    }
                }
                continue;
            }
            int pw_hi = std::min(pw_max, max_p_sum);
            if (!keep_self) {
                for (int pw = pw_hi; pw >= 0; --pw) {
                    int pb_hi = std::min(pb_cap, max_p_sum - pw);
                    for (int pb = pb_hi; pb >= 0; --pb) {
                        u192 acc = u192::zero();
                        for (int i = 0; i < n00; ++i) add_to(acc, s00[i][pw * 9 + pb]);
                        if (pw > 0) for (int i = 0; i < n10; ++i) add_to(acc, s10[i][(pw - 1) * 9 + pb]);
                        if (pb > 0) for (int i = 0; i < n01; ++i) add_to(acc, s01[i][pw * 9 + (pb - 1)]);
                        dst[pw * 9 + pb] = acc;
                    }
                }
            } else {
                for (int pw = pw_hi; pw >= 0; --pw) {
                    int pb_hi = std::min(pb_cap, max_p_sum - pw);
                    for (int pb = pb_hi; pb >= 1; --pb) {
                        u192 acc = dst[pw * 9 + pb];
                        for (int i = 0; i < n00; ++i) add_to(acc, s00[i][pw * 9 + pb]);
                        if (pw > 0) for (int i = 0; i < n10; ++i) add_to(acc, s10[i][(pw - 1) * 9 + pb]);
                        for (int i = 0; i < n01; ++i) add_to(acc, s01[i][pw * 9 + (pb - 1)]);
                        dst[pw * 9 + pb] = acc;
                    }
                    u192 acc0 = dst[pw * 9];
                    for (int i = 0; i < n00; ++i) add_to(acc0, s00[i][pw * 9]);
                    if (pw > 0) for (int i = 0; i < n10; ++i) add_to(acc0, s10[i][(pw - 1) * 9]);
                    dst[pw * 9] = acc0;
                }
            }
        }
    }
}

struct ColSpec {
    std::vector<int> sqs; // 0, 1, or 2 valid squares in this half-column
};

void build_color_cols(int sw, int sb, int want_light, std::vector<ColSpec>& cols) {
    cols.clear();
    int halves[2][3] = {{0, 1, 2}, {5, 6, 7}};
    for (int hi = 0; hi < 2; ++hi) {
        for (int f = 0; f < 8; ++f) {
            ColSpec cs;
            for (int ri = 0; ri < 3; ++ri) {
                int sq = halves[hi][ri] * 8 + f;
                if (is_light(sq) != want_light) continue;
                if (!king_diag_forbidden(sq, sw, sb)) cs.sqs.push_back(sq);
            }
            cols.push_back(std::move(cs));
        }
    }
}

struct SigmaOkSummary {
    u192 total;       // exact |U_{trackA, Sigma_ok}| (1x)
    u192 kk;          // exact nw==0 && nb==0 (1x)
    u192 small_bmove; // exact (nw==0 != nb==0) || nw==1 || nb==1 (1x)
};

SigmaOkSummary run_sigma_ok_orbit(
    int sw, int sb,
    const int w_mask[64], const int b_mask[64],
    std::vector<LightDP>* out_l_buf0 = nullptr,
    std::vector<LightDP>* out_l_buf1 = nullptr,
    LightDP* out_l_final = nullptr,
    std::vector<DarkDP>* out_d_buf0 = nullptr,
    std::vector<DarkDP>* out_d_buf1 = nullptr,
    DarkDP* out_d_final = nullptr)
{
    std::vector<ColSpec> l_cols, d_cols;
    build_color_cols(sw, sb, 1, l_cols);
    build_color_cols(sw, sb, 0, d_cols);

    // 1. Light DP (16 columns: 0..7 = top24, 8..15 = bot24)
    LightDP l0, l1, l_tmp;
    l0.init_one();
    l1.clear_zero();
    for (int ci = 0; ci < 16; ++ci) {
        if (ci == 8) {
            l0.add_inplace(l1);
            l1.clear_zero();
        }
        if (out_l_buf0) (*out_l_buf0)[ci] = l0;
        if (out_l_buf1) (*out_l_buf1)[ci] = l1;

        const auto& sqs = l_cols[ci].sqs;
        if (sqs.empty()) {
            l0.add_inplace(l1);
            l1.clear_zero();
        } else if (sqs.size() == 1) {
            l_tmp = l0;
            int sq0 = sqs[0];
            apply_light_inplace(l_tmp, w_mask[sq0], b_mask[sq0], false);
            l0.add_inplace(l1);
            l1 = std::move(l_tmp);
        } else {
            l_tmp = l0;
            apply_light_inplace(l_tmp, w_mask[sqs[0]], b_mask[sqs[0]], true);
            apply_light_inplace(l_tmp, w_mask[sqs[1]], b_mask[sqs[1]], true);
            l_tmp.sub_inplace(l0);
            l0.add_inplace(l1);
            l1 = std::move(l_tmp);
        }
    }
    l0.add_inplace(l1); // l0 is now final LightDP
    if (out_l_final) *out_l_final = l0;

    // 2. Seed DarkDP from l0 (collapsing bl 0..3 -> bl_bit 0..1)
    DarkDP d0, d1, d_tmp;
    d0.clear_zero();
    d1.clear_zero();
    for (int cwl = 0; cwl < 72; ++cwl) {
        int c36w = g_lm.to_36[cwl];
        int cdw = g_dm.from_36[c36w];
        int sw0 = g_lm.s_l[cwl];
        int pw_max = g_lm.pw_max[cwl];
        for (int cbl = 0; cbl < 72; ++cbl) {
            int sb0 = g_lm.s_l[cbl];
            if (sw0 + sb0 > 26) continue;
            int c36b = g_lm.to_36[cbl];
            int cdb = g_dm.from_36[c36b];
            const u192* src = l0.block(cwl, cbl);
            u192* dst = d0.block(cdw, cdb);
            int max_p = std::min(12, 26 - sw0 - sb0);
            int pw_hi = std::min(pw_max, max_p);
            int pb_cap = g_lm.pw_max[cbl];
            for (int pw = 0; pw <= pw_hi; ++pw) {
                int pb_hi = std::min(pb_cap, max_p - pw);
                for (int pb = 0; pb <= pb_hi; ++pb) {
                    if (!src[pw * 9 + pb].is_zero()) add_to(dst[pw * 9 + pb], src[pw * 9 + pb]);
                }
            }
        }
    }

    // 3. Dark DP (16 columns)
    for (int ci = 0; ci < 16; ++ci) {
        if (ci == 8) {
            d0.add_inplace(d1);
            d1.clear_zero();
        }
        if (out_d_buf0) (*out_d_buf0)[ci] = d0;
        if (out_d_buf1) (*out_d_buf1)[ci] = d1;

        const auto& sqs = d_cols[ci].sqs;
        if (sqs.empty()) {
            d0.add_inplace(d1);
            d1.clear_zero();
        } else if (sqs.size() == 1) {
            d_tmp = d0;
            int sq0 = sqs[0];
            apply_dark_inplace(d_tmp, w_mask[sq0], b_mask[sq0], false);
            d0.add_inplace(d1);
            d1 = std::move(d_tmp);
        } else {
            d_tmp = d0;
            apply_dark_inplace(d_tmp, w_mask[sqs[0]], b_mask[sqs[0]], true);
            apply_dark_inplace(d_tmp, w_mask[sqs[1]], b_mask[sqs[1]], true);
            d_tmp.sub_inplace(d0);
            d0.add_inplace(d1);
            d1 = std::move(d_tmp);
        }
    }
    d0.add_inplace(d1);
    if (out_d_final) *out_d_final = d0;

    SigmaOkSummary sum;
    sum.total = u192::zero();
    sum.kk = u192::zero();
    sum.small_bmove = u192::zero();
    for (int cw = 0; cw < 144; ++cw) {
        int sw0 = g_dm.s_d[cw];
        int pw_max = g_dm.pw_max[cw];
        for (int cb = 0; cb < 144; ++cb) {
            int sb0 = g_dm.s_d[cb];
            if (sw0 + sb0 > 26) continue;
            int max_p = std::min(12, 26 - sw0 - sb0);
            int pw_hi = std::min(pw_max, max_p);
            int pb_cap = g_dm.pw_max[cb];
            const u192* blk = d0.block(cw, cb);
            for (int pw = 0; pw <= pw_hi; ++pw) {
                int nw = sw0 + pw;
                int pb_hi = std::min(pb_cap, max_p - pw);
                for (int pb = 0; pb <= pb_hi; ++pb) {
                    const u192& v = blk[pw * 9 + pb];
                    if (v.is_zero()) continue;
                    int nb = sb0 + pb;
                    add_to(sum.total, v);
                    if (nw == 0 && nb == 0) {
                        add_to(sum.kk, v);
                    } else if ((nw == 0) != (nb == 0) || nw == 1 || nb == 1) {
                        add_to(sum.small_bmove, v);
                    }
                }
            }
        }
    }
    return sum;
}

// ============================================================================
// 3. Exact Quarter-Board DP for U_{B,move}^A(d_W <= 4) & U_{B,move}^A(d_B <= 4)
//    over F_{no_diag} \cap {r45 empty} \cap {2<=nw<=15, 2<=nb<=15, nw+nb<=26}
// ============================================================================
struct BMoveCounts {
    u192 dw4;
    u192 db4;
};

BMoveCounts compute_bmove_d4_orbit(int sw, int sb, const int w_mask[64], const int b_mask[64]) {
    uint64_t aw[5], ab[5];
    for (int pt = 0; pt < 5; ++pt) {
        aw[pt] = get_allowed_mask(sw, sb, pt, true);
        ab[pt] = get_allowed_mask(sw, sb, pt, false);
    }
    int cw_cnt[64], cb_cnt[64];
    for (int u = 0; u < 64; ++u) {
        cw_cnt[u] = __builtin_popcount((unsigned)w_mask[u]);
        cb_cnt[u] = __builtin_popcount((unsigned)b_mask[u]);
    }
    // 1-step neighbor mask within each 2x4 block
    uint64_t nb1[2][5][64];
    for (int is_w = 0; is_w < 2; ++is_w) {
        const uint64_t* am = is_w ? aw : ab;
        for (int pt = 0; pt < 5; ++pt) {
            for (int u = 0; u < 64; ++u) {
                nb1[is_w][pt][u] = 0;
                if (!(am[pt] & (1ULL << u))) continue;
                int r = sq_r(u), f = sq_f(u);
                int br = r >> 1, bc = f >> 2;
                if (pt == 4) {
                    for (int d = 0; d < 8; ++d) {
                        int nr = r + KNIGHT_DIRS[d][0], nf = f + KNIGHT_DIRS[d][1];
                        if (nr >= 0 && nr < 8 && nf >= 0 && nf < 8 && (nr >> 1) == br && (nf >> 2) == bc) {
                            int v = nr * 8 + nf;
                            if (am[pt] & (1ULL << v)) nb1[is_w][pt][u] |= (1ULL << v);
                        }
                    }
                } else {
                    int ds = (pt == 2 || pt == 3) ? 4 : 0;
                    int de = (pt == 1) ? 4 : 8;
                    for (int d = ds; d < de; ++d) {
                        int nr = r + DIRS[d][0], nf = f + DIRS[d][1];
                        if (nr >= 0 && nr < 8 && nf >= 0 && nf < 8 && (nr >> 1) == br && (nf >> 2) == bc) {
                            int v = nr * 8 + nf;
                            if (am[pt] & (1ULL << v)) nb1[is_w][pt][u] |= (1ULL << v);
                        }
                    }
                }
            }
        }
    }

    uint64_t king_m = (1ULL << sw) | (1ULL << sb);

    // Block poly: d in 0..4, nw in 0..8, nb in 0..8 -> flattened [5][9][9]
    // Notice in a quarter-board, max squares occupied is <= 8!
    // Even smaller: inside a single 2x4 block, max occupied <= 6, in r=2/5 half-block <= 4!
    struct Poly5 {
        u192 v[5][13][13]; // d in 0..4, nw in 0..12, nb in 0..12
        void zero() { std::memset(v, 0, sizeof(v)); }
    };

    // Map block squares to local 0..7 bit indices so target mask is uint8_t (0..255)!
    auto eval_quarter = [&](const int rows3[3], int f_start, bool target_w, Poly5 out_by_lr[8][8]) {
        for (int l = 0; l < 8; ++l)
            for (int r = 0; r < 8; ++r)
                out_by_lr[l][r].zero();

        int sqs[4][3];
        bool forb[4][3];
        for (int df = 0; df < 4; ++df) {
            for (int ri = 0; ri < 3; ++ri) {
                int sq = rows3[ri] * 8 + (f_start + df);
                sqs[df][ri] = sq;
                forb[df][ri] = king_diag_forbidden(sq, sw, sb);
            }
        }

        // Two blocks in this quarter:
        // Block A: rows 0,1 (for top24) or rows 6,7 (for bot24) -> 8 squares
        // Block B: row 2 + empty row 3 (for top24) or row 5 + empty row 4 (for bot24) -> 8 squares
        int blkA[8], blkB[8];
        if (rows3[0] == 0) {
            for (int r = 0; r < 2; ++r)
                for (int df = 0; df < 4; ++df) blkA[r * 4 + df] = r * 8 + (f_start + df);
            for (int df = 0; df < 4; ++df) {
                blkB[df] = 2 * 8 + (f_start + df);
                blkB[4 + df] = 3 * 8 + (f_start + df);
            }
        } else {
            for (int r = 0; r < 2; ++r)
                for (int df = 0; df < 4; ++df) blkA[r * 4 + df] = (6 + r) * 8 + (f_start + df);
            for (int df = 0; df < 4; ++df) {
                blkB[df] = 5 * 8 + (f_start + df);
                blkB[4 + df] = 4 * 8 + (f_start + df);
            }
        }
        int sq_to_locA[64], sq_to_locB[64];
        std::memset(sq_to_locA, -1, sizeof(sq_to_locA));
        std::memset(sq_to_locB, -1, sizeof(sq_to_locB));
        for (int i = 0; i < 8; ++i) {
            sq_to_locA[blkA[i]] = i;
            sq_to_locB[blkB[i]] = i;
        }

        const uint64_t* am_t = target_w ? aw : ab;

        auto eval_block = [&](const int blk[8], const int sq_to_loc[64], int n_check,
                              uint64_t occ64, uint64_t emp64, uint64_t out_cnt[5][9][9], int& max_nw, int& max_nb) {
            // Count occupied squares in blk[0..n_check-1]
            int occ_sqs[8], n_occ = 0;
            for (int i = 0; i < n_check; ++i) {
                int sq = blk[i];
                if ((occ64 & (1ULL << sq)) && sq != sw && sq != sb) occ_sqs[n_occ++] = sq;
            }
            // Local DP over (h_mask 0..255 with popcount <= 4) x (n_t 0..n_occ):
            // Wait: n_o = n_occ - n_t!
            // Since n_occ <= 6, n_t <= 6!
            // Store map/array of active (h_mask, n_t) -> uint64_t count!
            // Even faster: for fixed n_occ <= 6, keep flat array [256 * 7] or vector of active states!
            static uint64_t dp[2][256][7];
            std::vector<std::pair<int, int>> active[2];
            int cur = 0;
            dp[0][0][0] = 1;
            active[0].push_back({0, 0});

            for (int oi = 0; oi < n_occ; ++oi) {
                int sq = occ_sqs[oi];
                int c_other = target_w ? cb_cnt[sq] : cw_cnt[sq];
                // Group target_w piece options by 8-bit local hit mask
                uint8_t h_vals[5];
                int h_mult[5];
                int nh = 0;
                for (int pt = 0; pt < 5; ++pt) {
                    if (!(am_t[pt] & (1ULL << sq))) continue;
                    uint64_t hit64 = nb1[target_w ? 1 : 0][pt][sq] & emp64;
                    uint8_t h8 = 0;
                    while (hit64) {
                        int v = __builtin_ctzll(hit64);
                        hit64 &= hit64 - 1;
                        int loc = sq_to_loc[v];
                        if (loc >= 0) h8 |= (uint8_t)(1 << loc);
                    }
                    int found = -1;
                    for (int k = 0; k < nh; ++k) if (h_vals[k] == h8) { found = k; break; }
                    if (found >= 0) h_mult[found]++;
                    else { h_vals[nh] = h8; h_mult[nh] = 1; nh++; }
                }
                int nxt = cur ^ 1;
                active[nxt].clear();
                for (const auto& st : active[cur]) {
                    int hm = st.first, nt = st.second;
                    uint64_t val = dp[cur][hm][nt];
                    dp[cur][hm][nt] = 0;
                    if (val == 0) continue;
                    if (c_other > 0) {
                        if (dp[nxt][hm][nt] == 0) active[nxt].push_back({hm, nt});
                        dp[nxt][hm][nt] += val * (uint64_t)c_other;
                    }
                    for (int k = 0; k < nh; ++k) {
                        int nhm = hm | h_vals[k];
                        if (__builtin_popcount((unsigned)nhm) <= 4) {
                            if (dp[nxt][nhm][nt + 1] == 0) active[nxt].push_back({nhm, nt + 1});
                            dp[nxt][nhm][nt + 1] += val * (uint64_t)h_mult[k];
                        }
                    }
                }
                cur = nxt;
            }
            max_nw = 0; max_nb = 0;
            for (int d = 0; d < 5; ++d)
                for (int i = 0; i <= n_occ; ++i)
                    for (int j = 0; j <= n_occ; ++j)
                        out_cnt[d][i][j] = 0;

            for (const auto& st : active[cur]) {
                int hm = st.first, nt = st.second;
                uint64_t val = dp[cur][hm][nt];
                dp[cur][hm][nt] = 0;
                if (val == 0) continue;
                int d = __builtin_popcount((unsigned)hm);
                int nw = target_w ? nt : (n_occ - nt);
                int nb = target_w ? (n_occ - nt) : nt;
                out_cnt[d][nw][nb] += val;
                if (nw > max_nw) max_nw = nw;
                if (nb > max_nb) max_nb = nb;
            }
        };

        for (int m0 = 0; m0 < 8; ++m0) {
            if ((m0 & 1) && forb[0][0]) continue;
            if ((m0 & 2) && forb[0][1]) continue;
            if ((m0 & 4) && forb[0][2]) continue;
            for (int m1 = 0; m1 < 8; ++m1) {
                if ((m1 & 1) && forb[1][0]) continue;
                if ((m1 & 2) && forb[1][1]) continue;
                if ((m1 & 4) && forb[1][2]) continue;
                if ((m0 & ((m1 << 1) | (m1 >> 1))) & 7) continue;
                for (int m2 = 0; m2 < 8; ++m2) {
                    if ((m2 & 1) && forb[2][0]) continue;
                    if ((m2 & 2) && forb[2][1]) continue;
                    if ((m2 & 4) && forb[2][2]) continue;
                    if ((m1 & ((m2 << 1) | (m2 >> 1))) & 7) continue;
                    for (int m3 = 0; m3 < 8; ++m3) {
                        if ((m3 & 1) && forb[3][0]) continue;
                        if ((m3 & 2) && forb[3][1]) continue;
                        if ((m3 & 4) && forb[3][2]) continue;
                        if ((m2 & ((m3 << 1) | (m3 >> 1))) & 7) continue;

                        int ms[4] = {m0, m1, m2, m3};
                        uint64_t occ64 = king_m;
                        for (int df = 0; df < 4; ++df)
                            for (int ri = 0; ri < 3; ++ri)
                                if ((ms[df] >> ri) & 1) occ64 |= (1ULL << sqs[df][ri]);
                        uint64_t emp64 = ~occ64;

                        uint64_t pA[5][9][9], pB[5][9][9];
                        int max_nwA, max_nbA, max_nwB, max_nbB;
                        eval_block(blkA, sq_to_locA, 8, occ64, emp64, pA, max_nwA, max_nbA);
                        eval_block(blkB, sq_to_locB, 4, occ64, emp64, pB, max_nwB, max_nbB);

                        Poly5& dst = out_by_lr[m0][m3];
                        for (int d1 = 0; d1 < 5; ++d1) {
                            for (int nw1 = 0; nw1 <= max_nwA; ++nw1) {
                                for (int nb1 = 0; nb1 <= max_nbA; ++nb1) {
                                    uint64_t v1 = pA[d1][nw1][nb1];
                                    if (!v1) continue;
                                    for (int d2 = 0; d1 + d2 < 5; ++d2) {
                                        for (int nw2 = 0; nw2 <= max_nwB; ++nw2) {
                                            for (int nb2 = 0; nb2 <= max_nbB; ++nb2) {
                                                uint64_t v2 = pB[d2][nw2][nb2];
                                                if (!v2) continue;
                                                u192 prod = {{v1 * v2, 0, 0}}; // <= 5^12 ~ 2.4e8 << 2^64!
                                                add_to(dst.v[d1 + d2][nw1 + nw2][nb1 + nb2], prod);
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
    };

    struct HalfPoly {
        u192 v[5][16][16];
        void zero() { std::memset(v, 0, sizeof(v)); }
    };

    auto eval_half = [&](const int rows3[3], bool target_w, HalfPoly& out) {
        out.zero();
        static Poly5 L[8][8], R[8][8];
        eval_quarter(rows3, 0, target_w, L);
        eval_quarter(rows3, 4, target_w, R);

        // Sum over m0 of L and m3 of R first -> Lsum[m3], Rsum[m0]!
        static Poly5 Lsum[8], Rsum[8];
        for (int m = 0; m < 8; ++m) { Lsum[m].zero(); Rsum[m].zero(); }
        for (int m0 = 0; m0 < 8; ++m0)
            for (int m3 = 0; m3 < 8; ++m3)
                for (int d = 0; d < 5; ++d)
                    for (int nw = 0; nw < 13; ++nw)
                        for (int nb = 0; nb < 13; ++nb) {
                            if (!L[m0][m3].v[d][nw][nb].is_zero())
                                add_to(Lsum[m3].v[d][nw][nb], L[m0][m3].v[d][nw][nb]);
                            if (!R[m0][m3].v[d][nw][nb].is_zero())
                                add_to(Rsum[m0].v[d][nw][nb], R[m0][m3].v[d][nw][nb]);
                        }

        for (int m3 = 0; m3 < 8; ++m3) {
            for (int m0r = 0; m0r < 8; ++m0r) {
                if ((m3 & ((m0r << 1) | (m0r >> 1))) & 7) continue;
                for (int d1 = 0; d1 < 5; ++d1)
                    for (int nw1 = 0; nw1 < 13; ++nw1)
                        for (int nb1 = 0; nb1 < 13; ++nb1) {
                            const u192& v1 = Lsum[m3].v[d1][nw1][nb1];
                            if (v1.is_zero()) continue;
                            for (int d2 = 0; d1 + d2 < 5; ++d2)
                                for (int nw2 = 0; nw2 < 13 && nw1 + nw2 <= 15; ++nw2)
                                    for (int nb2 = 0; nb2 < 13 && nb1 + nb2 <= 15 && (nw1 + nw2 + nb1 + nb2 <= 26); ++nb2) {
                                        const u192& v2 = Rsum[m0r].v[d2][nw2][nb2];
                                        if (v2.is_zero()) continue;
                                        // Both v1, v2 <= 10^15 -> wait: multiply full u192!
                                        // Since v1, v2 can exceed 64 bits? In 1 quarter, max is ~10^12 (< 2^40)!
                                        // Use mul_u64 since v2.w[1] == 0 && v2.w[2] == 0!
                                        // Wait: check if v2 fits in uint64_t! Max 12-sq quarter <= 10^13 < 2^44!
                                        add_to(out.v[d1 + d2][nw1 + nw2][nb1 + nb2], mul_u64(v1, v2.w[0]));
                                    }
                        }
            }
        }
    };

    auto mul_u192 = [](const u192& a, const u192& b) -> u192 {
        // Product of two u192 values fitting inside 192 bits
        u192 r = u192::zero();
        for (int i = 0; i < 3; ++i) {
            if (a.w[i] == 0) continue;
            uint64_t carry = 0;
            for (int j = 0; i + j < 3; ++j) {
                __uint128_t cur = (__uint128_t)a.w[i] * b.w[j] + r.w[i + j] + carry;
                r.w[i + j] = (uint64_t)cur;
                carry = (uint64_t)(cur >> 64);
            }
        }
        return r;
    };

    int top_rows[3] = {0, 1, 2};
    int bot_rows[3] = {5, 6, 7};
    BMoveCounts res;
    res.dw4 = u192::zero();
    res.db4 = u192::zero();

    for (int side = 0; side < 2; ++side) {
        bool target_w = (side == 0);
        static HalfPoly T, B;
        eval_half(top_rows, target_w, T);
        eval_half(bot_rows, target_w, B);
        u192 tot = u192::zero();
        for (int d1 = 0; d1 < 5; ++d1)
            for (int nw1 = 0; nw1 < 16; ++nw1)
                for (int nb1 = 0; nb1 < 16; ++nb1) {
                    const u192& v1 = T.v[d1][nw1][nb1];
                    if (v1.is_zero()) continue;
                    for (int d2 = 0; d1 + d2 < 5; ++d2)
                        for (int nw2 = std::max(0, 2 - nw1); nw1 + nw2 <= 15; ++nw2)
                            for (int nb2 = std::max(0, 2 - nb1); nb1 + nb2 <= 15 && (nw1 + nw2 + nb1 + nb2 <= 26); ++nb2) {
                                const u192& v2 = B.v[d2][nw2][nb2];
                                if (v2.is_zero()) continue;
                                add_to(tot, mul_u192(v1, v2));
                            }
                }
        if (target_w) res.dw4 = tot;
        else res.db4 = tot;
    }
    return res;
}

// ============================================================================
// 4. Exact Uniform Sampling from U_{trackA, Sigma_ok}
// ============================================================================
struct PlacedPiece { int sq; int is_w; int pt; };

std::vector<PlacedPiece> sample_one_orbit(
    int sw, int sb, const int w_mask[64], const int b_mask[64], std::mt19937_64& rng)
{
    std::vector<LightDP> l_b0(16), l_b1(16);
    std::vector<DarkDP> d_b0(16), d_b1(16);
    LightDP l_fin;
    DarkDP d_fin;
    SigmaOkSummary sum = run_sigma_ok_orbit(sw, sb, w_mask, b_mask, &l_b0, &l_b1, &l_fin, &d_b0, &d_b1, &d_fin);

    // 1) Pick terminal Dark state (cw, cb, pw, pb) uniformly in [0, sum.total - 1]
    u192 r = rand_u192(rng, sum.total);
    u192 acc = u192::zero();
    int cur_cw = -1, cur_cb = -1, cur_pw = -1, cur_pb = -1;
    for (int cw = 0; cw < 144 && cur_cw < 0; ++cw) {
        int sw0 = g_dm.s_d[cw], pw_max = g_dm.pw_max[cw];
        for (int cb = 0; cb < 144 && cur_cw < 0; ++cb) {
            int sb0 = g_dm.s_d[cb];
            if (sw0 + sb0 > 26) continue;
            int max_p = std::min(12, 26 - sw0 - sb0);
            int pw_hi = std::min(pw_max, max_p), pb_cap = g_dm.pw_max[cb];
            const u192* blk = d_fin.block(cw, cb);
            for (int pw = 0; pw <= pw_hi && cur_cw < 0; ++pw) {
                int pb_hi = std::min(pb_cap, max_p - pw);
                for (int pb = 0; pb <= pb_hi; ++pb) {
                    const u192& v = blk[pw * 9 + pb];
                    if (v.is_zero()) continue;
                    add_to(acc, v);
                    if (r < acc) {
                        cur_cw = cw; cur_cb = cb; cur_pw = pw; cur_pb = pb;
                        break;
                    }
                }
            }
        }
    }

    std::vector<PlacedPiece> pieces;
    std::vector<ColSpec> d_cols, l_cols;
    build_color_cols(sw, sb, 0, d_cols);
    build_color_cols(sw, sb, 1, l_cols);

    // 2) Backward sample Dark columns 15..0
    auto sample_dark_backward = [&]() {
        bool must_empty = false;
        for (int ci = 15; ci >= 0; --ci) {
            if (ci == 7) must_empty = false; // bot24 and top24 are independent!
            const auto& sqs = d_cols[ci].sqs;
            if (must_empty || sqs.empty()) {
                // This column is empty; next (ci-1) can be either empty or occupied (must_empty = false)
                must_empty = false;
                continue;
            }
            u192 v_empty = d_b0[ci].block(cur_cw, cur_cb)[cur_pw * 9 + cur_pb];
            add_to(v_empty, d_b1[ci].block(cur_cw, cur_cb)[cur_pw * 9 + cur_pb]);

            // Enumerate all non-empty assignments to sqs in col ci from d_b0[ci] -> (cur_cw, cur_cb, cur_pw, cur_pb)!
            struct Cand {
                int pcw, pcb, ppw, ppb;
                int opt0, opt1; // -1=empty, 0..4=W pt, 5..9=B pt
                u192 weight;
            };
            std::vector<Cand> cands;
            u192 v_occ = u192::zero();

            auto add_cand = [&](int pcw, int pcb, int ppw, int ppb, int o0, int o1) {
                const u192& w = d_b0[ci].block(pcw, pcb)[ppw * 9 + ppb];
                if (!w.is_zero()) {
                    cands.push_back({pcw, pcb, ppw, ppb, o0, o1, w});
                    add_to(v_occ, w);
                }
            };

            if (sqs.size() == 1) {
                int sq0 = sqs[0];
                for (int pt = 0; pt < 5; ++pt) {
                    if (w_mask[sq0] & (1 << pt)) {
                        for (const auto& pr : g_dm.preds[cur_cw][pt]) {
                            int ppw = cur_pw - pr.dp;
                            if (ppw >= 0 && ppw <= g_dm.pw_max[pr.src])
                                add_cand(pr.src, cur_cb, ppw, cur_pb, pt, -1);
                        }
                    }
                    if (b_mask[sq0] & (1 << pt)) {
                        for (const auto& pr : g_dm.preds[cur_cb][pt]) {
                            int ppb = cur_pb - pr.dp;
                            if (ppb >= 0 && ppb <= g_dm.pw_max[pr.src])
                                add_cand(cur_cw, pr.src, cur_pw, ppb, 5 + pt, -1);
                        }
                    }
                }
            } else {
                int sq0 = sqs[0], sq1 = sqs[1];
                // Step 1 backwards from (cur) via sq1 (possibly empty or occupied) -> mid -> sq0 -> prev!
                // Wait: opt0 == empty (-1) and opt1 != empty:
                for (int pt1 = 0; pt1 < 5; ++pt1) {
                    if (w_mask[sq1] & (1 << pt1)) {
                        for (const auto& pr : g_dm.preds[cur_cw][pt1]) {
                            int ppw = cur_pw - pr.dp;
                            if (ppw >= 0 && ppw <= g_dm.pw_max[pr.src])
                                add_cand(pr.src, cur_cb, ppw, cur_pb, -1, pt1);
                        }
                    }
                    if (b_mask[sq1] & (1 << pt1)) {
                        for (const auto& pr : g_dm.preds[cur_cb][pt1]) {
                            int ppb = cur_pb - pr.dp;
                            if (ppb >= 0 && ppb <= g_dm.pw_max[pr.src])
                                add_cand(cur_cw, pr.src, cur_pw, ppb, -1, 5 + pt1);
                        }
                    }
                }
                // opt0 != empty, opt1 == empty or opt1 != empty:
                // First undo sq1 (either empty = cur, or occupied = mid)
                struct Mid { int cw, cb, pw, pb, o1; };
                std::vector<Mid> mids;
                mids.push_back({cur_cw, cur_cb, cur_pw, cur_pb, -1});
                for (int pt1 = 0; pt1 < 5; ++pt1) {
                    if (w_mask[sq1] & (1 << pt1)) {
                        for (const auto& pr : g_dm.preds[cur_cw][pt1]) {
                            int ppw = cur_pw - pr.dp;
                            if (ppw >= 0 && ppw <= g_dm.pw_max[pr.src])
                                mids.push_back({pr.src, cur_cb, ppw, cur_pb, pt1});
                        }
                    }
                    if (b_mask[sq1] & (1 << pt1)) {
                        for (const auto& pr : g_dm.preds[cur_cb][pt1]) {
                            int ppb = cur_pb - pr.dp;
                            if (ppb >= 0 && ppb <= g_dm.pw_max[pr.src])
                                mids.push_back({cur_cw, pr.src, cur_pw, ppb, 5 + pt1});
                        }
                    }
                }
                for (const auto& m : mids) {
                    for (int pt0 = 0; pt0 < 5; ++pt0) {
                        if (w_mask[sq0] & (1 << pt0)) {
                            for (const auto& pr : g_dm.preds[m.cw][pt0]) {
                                int ppw = m.pw - pr.dp;
                                if (ppw >= 0 && ppw <= g_dm.pw_max[pr.src])
                                    add_cand(pr.src, m.cb, ppw, m.pb, pt0, m.o1);
                            }
                        }
                        if (b_mask[sq0] & (1 << pt0)) {
                            for (const auto& pr : g_dm.preds[m.cb][pt0]) {
                                int ppb = m.pb - pr.dp;
                                if (ppb >= 0 && ppb <= g_dm.pw_max[pr.src])
                                    add_cand(m.cw, pr.src, m.pw, ppb, 5 + pt0, m.o1);
                            }
                        }
                    }
                }
            }

            u192 v_tot = v_empty;
            add_to(v_tot, v_occ);
            u192 rv = rand_u192(rng, v_tot);
            if (rv < v_empty) {
                must_empty = false;
            } else {
                sub_from(rv, v_empty);
                u192 ac = u192::zero();
                for (const auto& c : cands) {
                    add_to(ac, c.weight);
                    if (rv < ac) {
                        if (c.opt0 >= 0) pieces.push_back({sqs[0], c.opt0 < 5 ? 1 : 0, c.opt0 % 5});
                        if (c.opt1 >= 0) pieces.push_back({sqs[1], c.opt1 < 5 ? 1 : 0, c.opt1 % 5});
                        cur_cw = c.pcw; cur_cb = c.pcb; cur_pw = c.ppw; cur_pb = c.ppb;
                        must_empty = true;
                        break;
                    }
                }
            }
        }
    };
    sample_dark_backward();

    // 3) Map Dark start state (cur_cw, cur_cb, cur_pw, cur_pb) -> Light terminal state (cur_cwl, cur_cbl)
    int c36w = g_dm.to_36[cur_cw], c36b = g_dm.to_36[cur_cb];
    std::vector<std::tuple<int, int, u192>> l_cands;
    u192 l_tot = u192::zero();
    for (int cwl = 0; cwl < 72; ++cwl) {
        if (g_lm.to_36[cwl] != c36w) continue;
        for (int cbl = 0; cbl < 72; ++cbl) {
            if (g_lm.to_36[cbl] != c36b) continue;
            const u192& v = l_fin.block(cwl, cbl)[cur_pw * 9 + cur_pb];
            if (!v.is_zero()) {
                l_cands.push_back({cwl, cbl, v});
                add_to(l_tot, v);
            }
        }
    }
    u192 rl = rand_u192(rng, l_tot);
    u192 acl = u192::zero();
    for (const auto& t : l_cands) {
        add_to(acl, std::get<2>(t));
        if (rl < acl) {
            cur_cw = std::get<0>(t);
            cur_cb = std::get<1>(t);
            break;
        }
    }

    // 4) Backward sample Light columns 15..0
    auto sample_light_backward = [&]() {
        bool must_empty = false;
        for (int ci = 15; ci >= 0; --ci) {
            if (ci == 7) must_empty = false;
            const auto& sqs = l_cols[ci].sqs;
            if (must_empty || sqs.empty()) {
                must_empty = false;
                continue;
            }
            u192 v_empty = l_b0[ci].block(cur_cw, cur_cb)[cur_pw * 9 + cur_pb];
            add_to(v_empty, l_b1[ci].block(cur_cw, cur_cb)[cur_pw * 9 + cur_pb]);

            struct Cand {
                int pcw, pcb, ppw, ppb;
                int opt0, opt1;
                u192 weight;
            };
            std::vector<Cand> cands;
            u192 v_occ = u192::zero();
            auto add_cand = [&](int pcw, int pcb, int ppw, int ppb, int o0, int o1) {
                const u192& w = l_b0[ci].block(pcw, pcb)[ppw * 9 + ppb];
                if (!w.is_zero()) {
                    cands.push_back({pcw, pcb, ppw, ppb, o0, o1, w});
                    add_to(v_occ, w);
                }
            };

            if (sqs.size() == 1) {
                int sq0 = sqs[0];
                for (int pt = 0; pt < 5; ++pt) {
                    if (w_mask[sq0] & (1 << pt)) {
                        for (const auto& pr : g_lm.preds[cur_cw][pt]) {
                            int ppw = cur_pw - pr.dp;
                            if (ppw >= 0 && ppw <= g_lm.pw_max[pr.src])
                                add_cand(pr.src, cur_cb, ppw, cur_pb, pt, -1);
                        }
                    }
                    if (b_mask[sq0] & (1 << pt)) {
                        for (const auto& pr : g_lm.preds[cur_cb][pt]) {
                            int ppb = cur_pb - pr.dp;
                            if (ppb >= 0 && ppb <= g_lm.pw_max[pr.src])
                                add_cand(cur_cw, pr.src, cur_pw, ppb, 5 + pt, -1);
                        }
                    }
                }
            } else {
                int sq0 = sqs[0], sq1 = sqs[1];
                for (int pt1 = 0; pt1 < 5; ++pt1) {
                    if (w_mask[sq1] & (1 << pt1)) {
                        for (const auto& pr : g_lm.preds[cur_cw][pt1]) {
                            int ppw = cur_pw - pr.dp;
                            if (ppw >= 0 && ppw <= g_lm.pw_max[pr.src])
                                add_cand(pr.src, cur_cb, ppw, cur_pb, -1, pt1);
                        }
                    }
                    if (b_mask[sq1] & (1 << pt1)) {
                        for (const auto& pr : g_lm.preds[cur_cb][pt1]) {
                            int ppb = cur_pb - pr.dp;
                            if (ppb >= 0 && ppb <= g_lm.pw_max[pr.src])
                                add_cand(cur_cw, pr.src, cur_pw, ppb, -1, 5 + pt1);
                        }
                    }
                }
                struct Mid { int cw, cb, pw, pb, o1; };
                std::vector<Mid> mids;
                mids.push_back({cur_cw, cur_cb, cur_pw, cur_pb, -1});
                for (int pt1 = 0; pt1 < 5; ++pt1) {
                    if (w_mask[sq1] & (1 << pt1)) {
                        for (const auto& pr : g_lm.preds[cur_cw][pt1]) {
                            int ppw = cur_pw - pr.dp;
                            if (ppw >= 0 && ppw <= g_lm.pw_max[pr.src])
                                mids.push_back({pr.src, cur_cb, ppw, cur_pb, pt1});
                        }
                    }
                    if (b_mask[sq1] & (1 << pt1)) {
                        for (const auto& pr : g_lm.preds[cur_cb][pt1]) {
                            int ppb = cur_pb - pr.dp;
                            if (ppb >= 0 && ppb <= g_lm.pw_max[pr.src])
                                mids.push_back({cur_cw, pr.src, cur_pw, ppb, 5 + pt1});
                        }
                    }
                }
                for (const auto& m : mids) {
                    for (int pt0 = 0; pt0 < 5; ++pt0) {
                        if (w_mask[sq0] & (1 << pt0)) {
                            for (const auto& pr : g_lm.preds[m.cw][pt0]) {
                                int ppw = m.pw - pr.dp;
                                if (ppw >= 0 && ppw <= g_lm.pw_max[pr.src])
                                    add_cand(pr.src, m.cb, ppw, m.pb, pt0, m.o1);
                            }
                        }
                        if (b_mask[sq0] & (1 << pt0)) {
                            for (const auto& pr : g_lm.preds[m.cb][pt0]) {
                                int ppb = m.pb - pr.dp;
                                if (ppb >= 0 && ppb <= g_lm.pw_max[pr.src])
                                    add_cand(m.cw, pr.src, m.pw, ppb, 5 + pt0, m.o1);
                            }
                        }
                    }
                }
            }

            u192 v_tot = v_empty;
            add_to(v_tot, v_occ);
            u192 rv = rand_u192(rng, v_tot);
            if (rv < v_empty) {
                must_empty = false;
            } else {
                sub_from(rv, v_empty);
                u192 ac = u192::zero();
                for (const auto& c : cands) {
                    add_to(ac, c.weight);
                    if (rv < ac) {
                        if (c.opt0 >= 0) pieces.push_back({sqs[0], c.opt0 < 5 ? 1 : 0, c.opt0 % 5});
                        if (c.opt1 >= 0) pieces.push_back({sqs[1], c.opt1 < 5 ? 1 : 0, c.opt1 % 5});
                        cur_cw = c.pcw; cur_cb = c.pcb; cur_pw = c.ppw; cur_pb = c.ppb;
                        must_empty = true;
                        break;
                    }
                }
            }
        }
    };
    sample_light_backward();

    return pieces;
}

// ============================================================================
// 5. Exhaustive ALL-k (k >= 0) Half-Board Trap DFS (exact port of Python DFS)
// ============================================================================
struct TrapChoice {
    uint64_t ch_S;
    uint64_t ch_E;
    int pc;
    int ppt;
    bool operator==(const TrapChoice& o) const {
        return ch_S == o.ch_S && ch_E == o.ch_E && pc == o.pc && ppt == o.ppt;
    }
};

struct TrapAssign {
    int v;
    int src_c;
    int src_pt;
    int mode; // 0=any, 1=S_only, 2=E_only
};

struct TrapUE {
    int sq;
    int ec;
    int ept;
};

struct TrapReq {
    bool valid = false;
    uint64_t fo = 0;
    std::vector<std::pair<uint64_t, uint64_t>> chs;
};

struct TrapMemoKey {
    uint64_t S, E;
    uint64_t ce[10];
    std::vector<TrapChoice> pnd;
    bool operator==(const TrapMemoKey& o) const {
        if (S != o.S || E != o.E) return false;
        for (int i = 0; i < 10; ++i) if (ce[i] != o.ce[i]) return false;
        return pnd == o.pnd;
    }
};

struct TrapMemoHash {
    size_t operator()(const TrapMemoKey& k) const {
        uint64_t h = k.S * 0x9e3779b97f4a7c15ULL ^ (k.E * 0xbf58476d1ce4e5b9ULL);
        for (int i = 0; i < 10; ++i) h ^= k.ce[i] * (0x94d049bb133111ebULL + i * 1315423911ULL);
        for (const auto& c : k.pnd) {
            h ^= (c.ch_S * 1000003ULL) ^ (c.ch_E * 2654435761ULL) ^ (uint64_t)(c.pc * 17 + c.ppt);
            h = (h << 13) | (h >> 51);
        }
        return (size_t)h;
    }
};

bool half_board_has_all_k_trap_cpp(int sw, int sb, int r0, int r1, int r2) {
    uint64_t half_mask = 0;
    int hrows[3] = {r0, r1, r2};
    for (int ri = 0; ri < 3; ++ri)
        for (int f = 0; f < 8; ++f)
            half_mask |= 1ULL << (hrows[ri] * 8 + f);
    uint64_t half_nonking = half_mask & ~((1ULL << sw) | (1ULL << sb));

    uint64_t aw[5] = {}, ab[5] = {};
    for (int pt = 0; pt < 5; ++pt) {
        for (int sq = 0; sq < 64; ++sq) {
            if (sq == sw || sq == sb) continue;
            if (pt == 2 && !is_light(sq)) continue;
            if (pt == 3 && is_light(sq)) continue;
            if (!attacks_pt(pt, sq, sb)) aw[pt] |= 1ULL << sq;
            if (!attacks_pt(pt, sq, sw)) ab[pt] |= 1ULL << sq;
        }
    }

    uint64_t king_diag_forb = (1ULL << sw) | (1ULL << sb);
    for (int sq = 0; sq < 64; ++sq) {
        if (king_diag_forbidden(sq, sw, sb)) king_diag_forb |= 1ULL << sq;
    }

    uint64_t diag_nbr[64] = {};
    for (int sq = 0; sq < 64; ++sq) {
        int r = sq_r(sq), f = sq_f(sq);
        uint64_t m = 0;
        for (int d = 4; d < 8; ++d) {
            int nr = r + DIRS[d][0], nf = f + DIRS[d][1];
            if (nr >= 0 && nr < 8 && nf >= 0 && nf < 8) m |= 1ULL << (nr * 8 + nf);
        }
        diag_nbr[sq] = m;
    }

    TrapReq req_cpt[64][2][5];
    std::vector<std::pair<int, int>> valid_cpt[64];
    for (int u = 0; u < 64; ++u) {
        if (!((half_nonking >> u) & 1)) continue;
        int r = sq_r(u), f = sq_f(u);
        for (int c = 0; c <= 1; ++c) {
            for (int pt = 0; pt < 5; ++pt) {
                uint64_t am = c ? aw[pt] : ab[pt];
                if (!((am >> u) & 1)) continue;
                if (pt == 4) {
                    uint64_t fo = 0;
                    for (int d = 0; d < 8; ++d) {
                        int nr = r + KNIGHT_DIRS[d][0], nf = f + KNIGHT_DIRS[d][1];
                        if (nr >= 0 && nr < 8 && nf >= 0 && nf < 8) {
                            int v = nr * 8 + nf;
                            if ((am >> v) & 1) fo |= 1ULL << v;
                        }
                    }
                    if (fo & ~half_nonking) continue;
                    req_cpt[u][c][pt].valid = true;
                    req_cpt[u][c][pt].fo = fo;
                    valid_cpt[u].push_back({c, pt});
                } else {
                    int d0 = (pt == 2 || pt == 3) ? 4 : 0;
                    int d1 = (pt == 1) ? 4 : 8;
                    uint64_t fo = 0;
                    std::vector<std::pair<uint64_t, uint64_t>> chs;
                    bool bad = false;
                    for (int d = d0; d < d1; ++d) {
                        int nr = r + DIRS[d][0], nf = f + DIRS[d][1];
                        uint64_t pref = 0;
                        bool hit = false;
                        int hit_v = -1;
                        while (nr >= 0 && nr < 8 && nf >= 0 && nf < 8) {
                            int v = nr * 8 + nf;
                            if (v == sw || v == sb) break;
                            pref |= 1ULL << v;
                            if ((am >> v) & 1) {
                                hit = true;
                                hit_v = v;
                                break;
                            }
                            nr += DIRS[d][0];
                            nf += DIRS[d][1];
                        }
                        if (hit) {
                            if (__builtin_popcountll(pref) == 1) {
                                if (pref & ~half_nonking) { bad = true; break; }
                                fo |= pref;
                            } else {
                                uint64_t chS = pref & half_nonking;
                                uint64_t chE = (1ULL << hit_v) & half_nonking;
                                if (chS == 0 && chE == 0) { bad = true; break; }
                                chs.push_back({chS, chE});
                            }
                        }
                    }
                    if (bad) continue;
                    std::vector<std::pair<uint64_t, uint64_t>> fchs;
                    for (const auto& ch : chs) {
                        if (!((ch.first & fo) || (ch.second & fo))) fchs.push_back(ch);
                    }
                    std::sort(fchs.begin(), fchs.end());
                    fchs.erase(std::unique(fchs.begin(), fchs.end()), fchs.end());
                    req_cpt[u][c][pt].valid = true;
                    req_cpt[u][c][pt].fo = fo;
                    req_cpt[u][c][pt].chs = std::move(fchs);
                    valid_cpt[u].push_back({c, pt});
                }
            }
        }
    }

    for (int u0 = 0; u0 < 64; ++u0) {
        if (!(((half_nonking & ~king_diag_forb) >> u0) & 1)) continue;
        if (valid_cpt[u0].empty()) continue;
        uint64_t below = ((1ULL << u0) - 1ULL) & half_nonking;
        for (const auto& opt0 : valid_cpt[u0]) {
            int c0 = opt0.first, pt0 = opt0.second;
            const TrapReq& rq0 = req_cpt[u0][c0][pt0];
            uint64_t forb0 = below | king_diag_forb | diag_nbr[u0];

            std::unordered_set<TrapMemoKey, TrapMemoHash> memo_fail;

            auto dfs = [&](auto& self, uint64_t S, uint64_t E, uint64_t forb_S,
                           std::vector<TrapAssign> assign_q, std::vector<TrapUE> ueq,
                           std::vector<TrapChoice> pnd, std::array<uint64_t, 10> ce) -> bool {
                uint64_t T = S | E;
                std::vector<TrapChoice> npnd;
                npnd.reserve(pnd.size());
                for (const auto& ch : pnd) {
                    if (!((ch.ch_S & S) || (ch.ch_E & T))) npnd.push_back(ch);
                }
                if (ueq.empty() && assign_q.empty()) {
                    TrapMemoKey mk{S, E, {}, npnd};
                    for (int i = 0; i < 10; ++i) mk.ce[i] = ce[i];
                    if (memo_fail.count(mk)) return false;
                }
                if (!ueq.empty()) {
                    TrapUE ue = ueq.front();
                    ueq.erase(ueq.begin());
                    const TrapReq& rq = req_cpt[ue.sq][ue.ec][ue.ept];
                    if (!rq.valid) return false;
                    uint64_t add = rq.fo & ~T;
                    uint64_t tmp = add;
                    while (tmp) {
                        int v = __builtin_ctzll(tmp);
                        tmp &= tmp - 1;
                        assign_q.push_back({v, ue.ec, ue.ept, 0});
                    }
                    int cpt_idx = (ue.ec ? 0 : 5) + ue.ept;
                    uint64_t am_e = ue.ec ? aw[ue.ept] : ab[ue.ept];
                    uint64_t todo_e = (rq.fo & E) & ~ce[cpt_idx] & am_e;
                    while (todo_e) {
                        int e2 = __builtin_ctzll(todo_e);
                        todo_e &= todo_e - 1;
                        ce[cpt_idx] |= 1ULL << e2;
                        ueq.push_back({e2, ue.ec, ue.ept});
                    }
                    for (const auto& ch : rq.chs) npnd.push_back({ch.first, ch.second, ue.ec, ue.ept});
                    return self(self, S, E, forb_S, std::move(assign_q), std::move(ueq), std::move(npnd), ce);
                }
                if (!assign_q.empty()) {
                    TrapAssign a = assign_q.front();
                    assign_q.erase(assign_q.begin());
                    uint64_t bb = 1ULL << a.v;
                    if ((T >> a.v) & 1) {
                        if (a.mode == 1 && !((S >> a.v) & 1)) return false;
                        if (a.mode == 2 && !((E >> a.v) & 1)) return false;
                        if ((E >> a.v) & 1) {
                            int cpt_idx = (a.src_c ? 0 : 5) + a.src_pt;
                            uint64_t am_s = a.src_c ? aw[a.src_pt] : ab[a.src_pt];
                            if ((am_s & bb) && !(ce[cpt_idx] & bb)) {
                                ce[cpt_idx] |= bb;
                                ueq.push_back({a.v, a.src_c, a.src_pt});
                            }
                        }
                        return self(self, S, E, forb_S, std::move(assign_q), std::move(ueq), std::move(npnd), ce);
                    }
                    if (a.mode != 1) {
                        auto nce = ce;
                        auto nueq = ueq;
                        int cpt_idx = (a.src_c ? 0 : 5) + a.src_pt;
                        uint64_t am_s = a.src_c ? aw[a.src_pt] : ab[a.src_pt];
                        if ((am_s & bb) && !(nce[cpt_idx] & bb)) {
                            nce[cpt_idx] |= bb;
                            nueq.push_back({a.v, a.src_c, a.src_pt});
                        }
                        if (self(self, S, E | bb, forb_S, assign_q, std::move(nueq), npnd, nce))
                            return true;
                    }
                    if (a.mode != 2 && !(forb_S & bb)) {
                        uint64_t nS = S | bb;
                        uint64_t nforb = forb_S | diag_nbr[a.v];
                        if (!(nS & nforb)) {
                            for (const auto& vopt : valid_cpt[a.v]) {
                                const TrapReq& vrq = req_cpt[a.v][vopt.first][vopt.second];
                                auto n_ass2 = assign_q;
                                uint64_t tmp = vrq.fo & ~(nS | E);
                                while (tmp) {
                                    int b2 = __builtin_ctzll(tmp);
                                    tmp &= tmp - 1;
                                    n_ass2.push_back({b2, vopt.first, vopt.second, 0});
                                }
                                auto nce2 = ce;
                                auto nueq2 = ueq;
                                int v_idx = (vopt.first ? 0 : 5) + vopt.second;
                                uint64_t am_v = vopt.first ? aw[vopt.second] : ab[vopt.second];
                                uint64_t todo_e = (vrq.fo & E) & ~nce2[v_idx] & am_v;
                                while (todo_e) {
                                    int e2 = __builtin_ctzll(todo_e);
                                    todo_e &= todo_e - 1;
                                    nce2[v_idx] |= 1ULL << e2;
                                    nueq2.push_back({e2, vopt.first, vopt.second});
                                }
                                auto npnd2 = npnd;
                                for (const auto& ch : vrq.chs) npnd2.push_back({ch.first, ch.second, vopt.first, vopt.second});
                                if (self(self, nS, E, nforb, std::move(n_ass2), std::move(nueq2), std::move(npnd2), nce2))
                                    return true;
                            }
                        }
                    }
                    return false;
                }
                if (!npnd.empty()) {
                    size_t best_i = 0;
                    int best_sz = 999;
                    for (size_t i = 0; i < npnd.size(); ++i) {
                        int sz = __builtin_popcountll(npnd[i].ch_S) + __builtin_popcountll(npnd[i].ch_E);
                        if (sz < best_sz) { best_sz = sz; best_i = i; }
                    }
                    TrapChoice ch = npnd[best_i];
                    uint64_t tmp = ch.ch_S;
                    while (tmp) {
                        int v = __builtin_ctzll(tmp);
                        tmp &= tmp - 1;
                        if (self(self, S, E, forb_S, {{v, ch.pc, ch.ppt, 1}}, ueq, npnd, ce))
                            return true;
                    }
                    if (ch.ch_E) {
                        int v = __builtin_ctzll(ch.ch_E);
                        if (self(self, S, E, forb_S, {{v, ch.pc, ch.ppt, 2}}, ueq, npnd, ce))
                            return true;
                    }
                    TrapMemoKey mk{S, E, {}, npnd};
                    for (int i = 0; i < 10; ++i) mk.ce[i] = ce[i];
                    memo_fail.insert(std::move(mk));
                    return false;
                }
                return true;
            };

            std::vector<TrapAssign> ass0;
            uint64_t tmp0 = rq0.fo & ~(1ULL << u0);
            while (tmp0) {
                int v = __builtin_ctzll(tmp0);
                tmp0 &= tmp0 - 1;
                ass0.push_back({v, c0, pt0, 0});
            }
            std::vector<TrapChoice> pnd0;
            for (const auto& ch : rq0.chs) pnd0.push_back({ch.first, ch.second, c0, pt0});
            std::array<uint64_t, 10> ce0{};
            if (dfs(dfs, 1ULL << u0, 0ULL, forb0, std::move(ass0), {}, std::move(pnd0), ce0))
                return true;
        }
    }
    return false;
}

} // namespace

int main(int argc, char** argv) {
#ifdef _WIN32
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
#endif
    std::string mode = "--count";
    std::string out_path;
    std::string weights_path = "D:\\tools\\builds\\041-lower-bound\\trackA_orbit_weights.txt";
    int n_samples = 250;
    uint64_t seed = 42041;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--count" || a == "--sample-trackA" || a == "--check-traps") mode = a;
        else if (a == "--out" && i + 1 < argc) out_path = argv[++i];
        else if (a == "--weights" && i + 1 < argc) weights_path = argv[++i];
        else if (a == "--n" && i + 1 < argc) n_samples = std::atoi(argv[++i]);
        else if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
    }

    auto t0 = std::chrono::steady_clock::now();
    std::vector<Orbit> orbits = build_r45_orbits();
    int total_pairs = 0;
    for (const auto& o : orbits) total_pairs += o.size;

    // 5 canonical sample orbits for Python cross-check
    std::vector<std::pair<int, int>> sample_keys = {
        {0, 63}, {3, 59}, {18, 45}, {0, 2}, {0, 19}
    };

    if (mode == "--count") {
        u192 raw_1x = u192::zero();
        u192 sigma_ok_1x = u192::zero();
        u192 kk_1x = u192::zero();
        u192 small_bmove_1x = u192::zero();
        u192 dw4_1x = u192::zero();
        u192 db4_1x = u192::zero();

        struct SampleOrbitRes {
            int sw, sb, size;
            u192 raw, sigma_ok, small_bmove, dw4, db4;
        };
        std::vector<SampleOrbitRes> sample_res;

        std::vector<u192> orb_weights(orbits.size());
        for (size_t oi = 0; oi < orbits.size(); ++oi) {
            const auto& o = orbits[oi];
            int w_mask[64], b_mask[64];
            compute_sq_masks(o.rep_sw, o.rep_sb, w_mask, b_mask);

            u192 r = compute_raw_orbit(o.rep_sw, o.rep_sb, w_mask, b_mask);
            SigmaOkSummary s = run_sigma_ok_orbit(o.rep_sw, o.rep_sb, w_mask, b_mask);
            BMoveCounts bm = compute_bmove_d4_orbit(o.rep_sw, o.rep_sb, w_mask, b_mask);

            orb_weights[oi] = mul_u64(s.total, (uint64_t)o.size);
            add_to(raw_1x, mul_u64(r, (uint64_t)o.size));
            add_to(sigma_ok_1x, mul_u64(s.total, (uint64_t)o.size));
            add_to(kk_1x, mul_u64(s.kk, (uint64_t)o.size));
            add_to(small_bmove_1x, mul_u64(s.small_bmove, (uint64_t)o.size));
            add_to(dw4_1x, mul_u64(bm.dw4, (uint64_t)o.size));
            add_to(db4_1x, mul_u64(bm.db4, (uint64_t)o.size));

            for (const auto& sk : sample_keys) {
                if (sk.first == o.rep_sw && sk.second == o.rep_sb) {
                    sample_res.push_back({o.rep_sw, o.rep_sb, o.size, r, s.total, s.small_bmove, bm.dw4, bm.db4});
                }
            }

            if ((oi + 1) % 50 == 0 || oi + 1 == orbits.size()) {
                double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
                std::cerr << "[count_trackA] " << (oi + 1) << "/" << orbits.size()
                          << " orbits (" << el << "s)\n";
            }
        }

        u192 raw_2x = mul_u64(raw_1x, 2);
        u192 sigma_ok_2x = mul_u64(sigma_ok_1x, 2);
        u192 kk_2x = mul_u64(kk_1x, 2);
        u192 bmove_ub_1x = small_bmove_1x;
        add_to(bmove_ub_1x, dw4_1x);
        add_to(bmove_ub_1x, db4_1x);
        u192 bmove_ub_2x = mul_u64(bmove_ub_1x, 2);
        u192 net_1x = sigma_ok_1x;
        sub_from(net_1x, bmove_ub_1x);
        u192 net_2x = mul_u64(net_1x, 2);

        double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::ostringstream js;
        js << "{\n";
        js << "  \"orbits\": " << orbits.size() << ",\n";
        js << "  \"pairs\": " << total_pairs << ",\n";
        js << "  \"elapsed_sec\": " << el << ",\n";
        js << "  \"raw_1x\": \"" << to_dec(raw_1x) << "\",\n";
        js << "  \"raw_2x\": \"" << to_dec(raw_2x) << "\",\n";
        js << "  \"sigma_ok_1x\": \"" << to_dec(sigma_ok_1x) << "\",\n";
        js << "  \"sigma_ok_2x\": \"" << to_dec(sigma_ok_2x) << "\",\n";
        js << "  \"kk_1x\": \"" << to_dec(kk_1x) << "\",\n";
        js << "  \"kk_2x\": \"" << to_dec(kk_2x) << "\",\n";
        js << "  \"bmove_small_1x\": \"" << to_dec(small_bmove_1x) << "\",\n";
        js << "  \"bmove_dw4_1x\": \"" << to_dec(dw4_1x) << "\",\n";
        js << "  \"bmove_db4_1x\": \"" << to_dec(db4_1x) << "\",\n";
        js << "  \"bmove_ub_1x\": \"" << to_dec(bmove_ub_1x) << "\",\n";
        js << "  \"bmove_ub_2x\": \"" << to_dec(bmove_ub_2x) << "\",\n";
        js << "  \"net_proven_1x\": \"" << to_dec(net_1x) << "\",\n";
        js << "  \"net_proven_2x\": \"" << to_dec(net_2x) << "\",\n";
        js << "  \"sample_orbits\": [\n";
        for (size_t i = 0; i < sample_res.size(); ++i) {
            const auto& sr = sample_res[i];
            js << "    {\"sw\": " << sr.sw << ", \"sb\": " << sr.sb << ", \"size\": " << sr.size
               << ", \"raw_1x\": \"" << to_dec(sr.raw) << "\""
               << ", \"sigma_ok_1x\": \"" << to_dec(sr.sigma_ok) << "\""
               << ", \"bmove_small_1x\": \"" << to_dec(sr.small_bmove) << "\""
               << ", \"bmove_dw4_1x\": \"" << to_dec(sr.dw4) << "\""
               << ", \"bmove_db4_1x\": \"" << to_dec(sr.db4) << "\"}";
            if (i + 1 < sample_res.size()) js << ",";
            js << "\n";
        }
        js << "  ]\n";
        js << "}\n";

        if (!weights_path.empty()) {
            std::ofstream wofs(weights_path);
            for (const auto& ow : orb_weights) {
                wofs << ow.w[0] << " " << ow.w[1] << " " << ow.w[2] << "\n";
            }
        }
        if (!out_path.empty()) {
            std::ofstream ofs(out_path);
            ofs << js.str();
        } else {
            std::cout << js.str();
        }
    } else if (mode == "--sample-trackA") {
        // Load orbit weights from --weights if present, else compute
        std::vector<u192> orb_weights(orbits.size());
        u192 tot_weight = u192::zero();
        bool loaded_w = false;
        if (!weights_path.empty()) {
            std::ifstream wifs(weights_path);
            if (wifs.good()) {
                size_t cnt = 0;
                uint64_t a0, a1, a2;
                while (cnt < orbits.size() && (wifs >> a0 >> a1 >> a2)) {
                    orb_weights[cnt] = {{a0, a1, a2}};
                    add_to(tot_weight, orb_weights[cnt]);
                    cnt++;
                }
                if (cnt == orbits.size()) loaded_w = true;
            }
        }
        if (!loaded_w) {
            tot_weight = u192::zero();
            for (size_t oi = 0; oi < orbits.size(); ++oi) {
                const auto& o = orbits[oi];
                int w_mask[64], b_mask[64];
                compute_sq_masks(o.rep_sw, o.rep_sb, w_mask, b_mask);
                SigmaOkSummary s = run_sigma_ok_orbit(o.rep_sw, o.rep_sb, w_mask, b_mask);
                orb_weights[oi] = mul_u64(s.total, (uint64_t)o.size);
                add_to(tot_weight, orb_weights[oi]);
            }
        }
        std::mt19937_64 rng(seed);
        // Pick orbit indices first and group by orbit so we only run snapshot DP once per chosen orbit!
        std::map<size_t, std::vector<int>> by_orb;
        for (int i = 0; i < n_samples; ++i) {
            u192 r = rand_u192(rng, tot_weight);
            u192 acc = u192::zero();
            size_t chosen = orbits.size() - 1;
            for (size_t oi = 0; oi < orbits.size(); ++oi) {
                add_to(acc, orb_weights[oi]);
                if (r < acc) { chosen = oi; break; }
            }
            by_orb[chosen].push_back(i);
        }

        std::vector<std::string> lines(n_samples);
        for (const auto& kv : by_orb) {
            size_t oi = kv.first;
            const auto& o = orbits[oi];
            int w_mask[64], b_mask[64];
            compute_sq_masks(o.rep_sw, o.rep_sb, w_mask, b_mask);
            for (int idx : kv.second) {
                auto pcs = sample_one_orbit(o.rep_sw, o.rep_sb, w_mask, b_mask, rng);
                // Uniformly transform to a member of the r45-preserving orbit
                int sym = (int)(rng() % 4);
                int tsw = r45_sym_transform(o.rep_sw, sym);
                int tsb = r45_sym_transform(o.rep_sb, sym);
                bool flip_col = (sym == 1 || sym == 2); // flip_f or flip_r flips light<->dark
                std::string stm = (rng() & 1) ? "w" : "b";
                std::ostringstream oss;
                oss << "{\"sw\": " << tsw << ", \"sb\": " << tsb << ", \"stm\": \"" << stm << "\", \"pieces\": [";
                for (size_t pi = 0; pi < pcs.size(); ++pi) {
                    int nsq = r45_sym_transform(pcs[pi].sq, sym);
                    int npt = pcs[pi].pt;
                    if (flip_col) {
                        if (npt == 2) npt = 3;
                        else if (npt == 3) npt = 2;
                    }
                    oss << "[" << nsq << ", " << pcs[pi].is_w << ", " << npt << "]";
                    if (pi + 1 < pcs.size()) oss << ", ";
                }
                oss << "]}";
                lines[idx] = oss.str();
            }
        }
        std::ofstream ofs(out_path);
        for (const auto& l : lines) ofs << l << "\n";
    } else if (mode == "--check-traps") {
        int top24_traps = 0, bot24_traps = 0;
        for (size_t oi = 0; oi < orbits.size(); ++oi) {
            const auto& o = orbits[oi];
            if (half_board_has_all_k_trap_cpp(o.rep_sw, o.rep_sb, 0, 1, 2)) top24_traps++;
            if (half_board_has_all_k_trap_cpp(o.rep_sw, o.rep_sb, 5, 6, 7)) bot24_traps++;
        }
        double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::ostringstream js;
        js << "{\"orbits\": " << orbits.size()
           << ", \"top24_traps\": " << top24_traps
           << ", \"bot24_traps\": " << bot24_traps
           << ", \"elapsed_sec\": " << el << "}\n";
        if (!out_path.empty()) {
            std::ofstream ofs(out_path);
            ofs << js.str();
        } else {
            std::cout << js.str();
        }
    }
    return 0;
}
