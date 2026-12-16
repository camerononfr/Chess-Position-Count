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
#include <utility>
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
    inline bool operator>=(const u192& o) const { return !(*this < o); }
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
    constexpr uint64_t BASE = 1000000000000000000ULL;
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

u192 rand_u192_lt(std::mt19937_64& rng, const u192& bound) {
    int top_word = (bound.w[2] != 0) ? 2 : (bound.w[1] != 0 ? 1 : 0);
    uint64_t top_val = bound.w[top_word];
    int lz = __builtin_clzll(top_val);
    uint64_t top_mask = (~0ULL) >> lz;
    while (true) {
        u192 r = u192::zero();
        for (int i = 0; i < top_word; ++i) r.w[i] = rng();
        r.w[top_word] = rng() & top_mask;
        if (r < bound) return r;
    }
}

// ============================================================================
// Chess Geometry & Connected King Pairs (Design 1B)
// ============================================================================
static constexpr int ORIG[5] = {1, 2, 1, 1, 2};
static constexpr int CW_STRIDE[5] = {36, 12, 6, 3, 1};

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

int d4_transform(int sq, int sym) {
    int r = sq_r(sq), f = sq_f(sq);
    switch (sym) {
        case 0: return r * 8 + f;
        case 1: return r * 8 + (7 - f);
        case 2: return (7 - r) * 8 + f;
        case 3: return (7 - r) * 8 + (7 - f);
        case 4: return f * 8 + r;
        case 5: return f * 8 + (7 - r);
        case 6: return (7 - f) * 8 + r;
        case 7: return (7 - f) * 8 + (7 - r);
    }
    return sq;
}

inline bool d4_flips_color(int sym) {
    return sym == 1 || sym == 2 || sym == 5 || sym == 6;
}

struct Orbit {
    int rep_sw, rep_sb;
    int size;
    std::vector<std::pair<int, int>> members;
};

struct KingOrbits {
    std::vector<Orbit> d4_orbits;
    std::vector<Orbit> d4z2_orbits;
};

KingOrbits build_orbits() {
    KingOrbits res;
    std::map<std::pair<int, int>, Orbit> d4_map, d4z2_map;
    for (int sw = 0; sw < 64; ++sw) {
        for (int sb = 0; sb < 64; ++sb) {
            if (std::max(std::abs(sq_r(sw) - sq_r(sb)), std::abs(sq_f(sw) - sq_f(sb))) < 2)
                continue;
            bool ok = true;
            for (int pt = 0; pt < 5 && ok; ++pt) {
                if (!is_connected_pt(sw, sb, pt, true) || !is_connected_pt(sw, sb, pt, false))
                    ok = false;
            }
            if (!ok) continue;

            std::pair<int, int> c_d4 = {99, 99};
            std::pair<int, int> c_d4z2 = {99, 99};
            for (int s = 0; s < 8; ++s) {
                int tw = d4_transform(sw, s), tb = d4_transform(sb, s);
                c_d4 = std::min(c_d4, {tw, tb});
                c_d4z2 = std::min(c_d4z2, {tw, tb});
                c_d4z2 = std::min(c_d4z2, {tb, tw});
            }
            auto add_to_map = [&](std::map<std::pair<int, int>, Orbit>& mp, std::pair<int, int> key) {
                auto& o = mp[key];
                if (o.members.empty()) {
                    o.rep_sw = key.first;
                    o.rep_sb = key.second;
                    o.size = 0;
                }
                o.members.push_back({sw, sb});
                o.size++;
            };
            add_to_map(d4_map, c_d4);
            add_to_map(d4z2_map, c_d4z2);
        }
    }
    for (auto& kv : d4_map) res.d4_orbits.push_back(std::move(kv.second));
    for (auto& kv : d4z2_map) res.d4z2_orbits.push_back(std::move(kv.second));
    return res;
}

// ============================================================================
// Main DP Tables & Pruned State Transitions
// ============================================================================
struct MainDPMeta {
    int cw_s[72];
    bool cw_can_prom[72];
    int cw_pw_max[72];
    int next_cw[72][5];
    int inc_pw[72][5];

    struct Pred { int c_src; int dp; };
    std::vector<Pred> cw_preds[72][5];
    std::vector<int> sub_c[72]; // all c' <= c componentwise, sorted ascending

    MainDPMeta() {
        int comp[72][5];
        for (int cw = 0; cw < 72; ++cw) {
            int v = cw;
            int n = v % 3; v /= 3;
            int bd = v % 2; v /= 2;
            int bl = v % 2; v /= 2;
            int r = v % 3; v /= 3;
            int q = v;
            int c[5] = {q, r, bl, bd, n};
            for (int pt = 0; pt < 5; ++pt) comp[cw][pt] = c[pt];
            cw_s[cw] = q + r + bl + bd + n;
            cw_can_prom[cw] = (q == 1 || r == 2 || bl == 1 || bd == 1 || n == 2);
            cw_pw_max[cw] = cw_can_prom[cw] ? std::min(8, 15 - cw_s[cw]) : 0;

            for (int pt = 0; pt < 5; ++pt) {
                if (c[pt] < ORIG[pt]) {
                    next_cw[cw][pt] = cw + CW_STRIDE[pt];
                    inc_pw[cw][pt] = 0;
                } else {
                    next_cw[cw][pt] = cw;
                    inc_pw[cw][pt] = 1;
                }
            }
        }
        for (int cw = 0; cw < 72; ++cw) {
            for (int c2 = 0; c2 <= cw; ++c2) {
                bool ok = true;
                for (int pt = 0; pt < 5; ++pt) if (comp[c2][pt] > comp[cw][pt]) { ok = false; break; }
                if (ok) sub_c[cw].push_back(c2);
            }
            for (int pt = 0; pt < 5; ++pt) {
                int dst = next_cw[cw][pt];
                cw_preds[dst][pt].push_back({cw, inc_pw[cw][pt]});
            }
        }
    }
};

static MainDPMeta g_meta;

struct MainDP {
    std::vector<u192> data;
    MainDP() : data(5184 * 81, u192::zero()) {}
    inline void clear_zero() {
        std::memset(data.data(), 0, data.size() * sizeof(u192));
        data[0] = u192::one();
    }
    inline u192* block(int cw, int cb) { return &data[(cw * 72 + cb) * 81]; }
    inline const u192* block(int cw, int cb) const { return &data[(cw * 72 + cb) * 81]; }
};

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

void apply_square(MainDP& dp, int wm, int bm, bool keep_self = true, int cur_max_s = 26) {
    if (wm == 0 && bm == 0) {
        if (!keep_self) std::memset(dp.data.data(), 0, dp.data.size() * sizeof(u192));
        return;
    }
    int cap_s = std::min(26, cur_max_s);
    for (int cw = 71; cw >= 0; --cw) {
        int sw = g_meta.cw_s[cw];
        if (sw > cap_s) continue;
        int pw_max = g_meta.cw_pw_max[cw];
        for (int cb = 71; cb >= 0; --cb) {
            int sb = g_meta.cw_s[cb];
            if (sw + sb > cap_s) continue;
            int max_p_sum = std::min(cap_s - sw - sb, (38 - sw - sb) / 2);
            int pb_cap = g_meta.cw_pw_max[cb];
            u192* dst = dp.block(cw, cb);

            const u192* s00[16]; int n00 = 0;
            const u192* s10[16]; int n10 = 0;
            const u192* s01[16]; int n01 = 0;
            for (int pt = 0; pt < 5; ++pt) {
                if (!(wm & (1 << pt))) continue;
                for (const auto& pr : g_meta.cw_preds[cw][pt]) {
                    const u192* p = dp.block(pr.c_src, cb);
                    if (pr.dp == 0) s00[n00++] = p;
                    else s10[n10++] = p;
                }
            }
            for (int pt = 0; pt < 5; ++pt) {
                if (!(bm & (1 << pt))) continue;
                for (const auto& pr : g_meta.cw_preds[cb][pt]) {
                    const u192* p = dp.block(cw, pr.c_src);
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

void unapply_square(MainDP& dp, int wm, int bm, int cur_max_s = 26) {
    if (wm == 0 && bm == 0) return;
    int cap_s = std::min(26, cur_max_s);
    for (int cw = 0; cw < 72; ++cw) {
        int sw = g_meta.cw_s[cw];
        if (sw > cap_s) continue;
        int pw_max = g_meta.cw_pw_max[cw];
        for (int cb = 0; cb < 72; ++cb) {
            int sb = g_meta.cw_s[cb];
            if (sw + sb > cap_s) continue;
            int max_p_sum = std::min(cap_s - sw - sb, (38 - sw - sb) / 2);
            int pb_cap = g_meta.cw_pw_max[cb];
            u192* dst = dp.block(cw, cb);

            const u192* s00[16]; int n00 = 0;
            const u192* s10[16]; int n10 = 0;
            const u192* s01[16]; int n01 = 0;
            for (int pt = 0; pt < 5; ++pt) {
                if (!(wm & (1 << pt))) continue;
                for (const auto& pr : g_meta.cw_preds[cw][pt]) {
                    const u192* p = dp.block(pr.c_src, cb);
                    if (pr.dp == 0) s00[n00++] = p;
                    else s10[n10++] = p;
                }
            }
            for (int pt = 0; pt < 5; ++pt) {
                if (!(bm & (1 << pt))) continue;
                for (const auto& pr : g_meta.cw_preds[cb][pt]) {
                    const u192* p = dp.block(cw, pr.c_src);
                    if (pr.dp == 0) s00[n00++] = p;
                    else s01[n01++] = p;
                }
            }
            if (n00 + n10 + n01 == 0) continue;

            int pw_hi = std::min(pw_max, max_p_sum);
            for (int pw = 0; pw <= pw_hi; ++pw) {
                int pb_hi = std::min(pb_cap, max_p_sum - pw);
                {
                    u192& cell0 = dst[pw * 9];
                    for (int i = 0; i < n00; ++i) sub_from(cell0, s00[i][pw * 9]);
                    if (pw > 0) for (int i = 0; i < n10; ++i) sub_from(cell0, s10[i][(pw - 1) * 9]);
                }
                for (int pb = 1; pb <= pb_hi; ++pb) {
                    u192& cell = dst[pw * 9 + pb];
                    for (int i = 0; i < n00; ++i) sub_from(cell, s00[i][pw * 9 + pb]);
                    if (pw > 0) for (int i = 0; i < n10; ++i) sub_from(cell, s10[i][(pw - 1) * 9 + pb]);
                    for (int i = 0; i < n01; ++i) sub_from(cell, s01[i][pw * 9 + (pb - 1)]);
                }
            }
        }
    }
}

void unapply_square_bounded(MainDP& dp, int wm, int bm, int cur_max_s, int cw_cap, int cb_cap, int pw_cap, int pb_cap) {
    if (wm == 0 && bm == 0) return;
    int cap_s = std::min(26, cur_max_s);
    for (int cw : g_meta.sub_c[cw_cap]) {
        int sw = g_meta.cw_s[cw];
        if (sw > cap_s) continue;
        int pw_max = std::min(pw_cap, g_meta.cw_pw_max[cw]);
        for (int cb : g_meta.sub_c[cb_cap]) {
            int sb = g_meta.cw_s[cb];
            if (sw + sb > cap_s) continue;
            int max_p_sum = std::min(cap_s - sw - sb, (38 - sw - sb) / 2);
            int pb_max = std::min(pb_cap, g_meta.cw_pw_max[cb]);
            u192* dst = dp.block(cw, cb);

            const u192* s00[16]; int n00 = 0;
            const u192* s10[16]; int n10 = 0;
            const u192* s01[16]; int n01 = 0;
            for (int pt = 0; pt < 5; ++pt) {
                if (!(wm & (1 << pt))) continue;
                for (const auto& pr : g_meta.cw_preds[cw][pt]) {
                    const u192* p = dp.block(pr.c_src, cb);
                    if (pr.dp == 0) s00[n00++] = p;
                    else s10[n10++] = p;
                }
            }
            for (int pt = 0; pt < 5; ++pt) {
                if (!(bm & (1 << pt))) continue;
                for (const auto& pr : g_meta.cw_preds[cb][pt]) {
                    const u192* p = dp.block(cw, pr.c_src);
                    if (pr.dp == 0) s00[n00++] = p;
                    else s01[n01++] = p;
                }
            }
            if (n00 + n10 + n01 == 0) continue;

            int pw_hi = std::min(pw_max, max_p_sum);
            for (int pw = 0; pw <= pw_hi; ++pw) {
                int pb_hi = std::min(pb_max, max_p_sum - pw);
                {
                    u192& cell0 = dst[pw * 9];
                    for (int i = 0; i < n00; ++i) sub_from(cell0, s00[i][pw * 9]);
                    if (pw > 0) for (int i = 0; i < n10; ++i) sub_from(cell0, s10[i][(pw - 1) * 9]);
                }
                for (int pb = 1; pb <= pb_hi; ++pb) {
                    u192& cell = dst[pw * 9 + pb];
                    for (int i = 0; i < n00; ++i) sub_from(cell, s00[i][pw * 9 + pb]);
                    if (pw > 0) for (int i = 0; i < n10; ++i) sub_from(cell, s10[i][(pw - 1) * 9 + pb]);
                    for (int i = 0; i < n01; ++i) sub_from(cell, s01[i][pw * 9 + (pb - 1)]);
                }
            }
        }
    }
}

u192 total_main_dp(const MainDP& dp) {
    u192 tot = u192::zero();
    for (int cw = 0; cw < 72; ++cw) {
        int sw = g_meta.cw_s[cw];
        int pw_max = std::min(g_meta.cw_pw_max[cw], 15 - sw);
        if (pw_max < 0) continue;
        for (int cb = 0; cb < 72; ++cb) {
            int sb = g_meta.cw_s[cb];
            if (sw + sb > 26) continue;
            int max_p_sum = std::min(26 - sw - sb, (38 - sw - sb) / 2);
            int pb_cap = std::min(g_meta.cw_pw_max[cb], 15 - sb);
            if (pb_cap < 0) continue;
            const u192* blk = dp.block(cw, cb);
            for (int pw = 0; pw <= std::min(pw_max, max_p_sum); ++pw) {
                int pb_hi = std::min(pb_cap, max_p_sum - pw);
                for (int pb = 0; pb <= pb_hi; ++pb) {
                    add_to(tot, blk[pw * 9 + pb]);
                }
            }
        }
    }
    return tot;
}

u192 total_main_dp_shifted_w(const MainDP& dp, int pt_chk) {
    u192 tot = u192::zero();
    for (int cw0 = 0; cw0 < 72; ++cw0) {
        int cw = g_meta.next_cw[cw0][pt_chk];
        int dpw = g_meta.inc_pw[cw0][pt_chk];
        int sw = g_meta.cw_s[cw];
        int sw0 = g_meta.cw_s[cw0];
        for (int cb = 0; cb < 72; ++cb) {
            int sb = g_meta.cw_s[cb];
            if (sw0 + sb > 25) continue;
            int max_p_sum0 = std::min(25 - sw0 - sb, (38 - sw0 - sb) / 2);
            const u192* blk = dp.block(cw0, cb);
            for (int pw0 = 0; pw0 <= std::min(g_meta.cw_pw_max[cw0], max_p_sum0); ++pw0) {
                int pw = pw0 + dpw;
                int nw = sw + pw;
                if (nw > 15 || pw > 8) continue;
                int pb_hi = std::min(g_meta.cw_pw_max[cb], max_p_sum0 - pw0);
                for (int pb = 0; pb <= pb_hi; ++pb) {
                    int nb = sb + pb;
                    int S = nw + nb;
                    if (S > 26 || S + pw + pb > 38) continue;
                    add_to(tot, blk[pw0 * 9 + pb]);
                }
            }
        }
    }
    return tot;
}

// ============================================================================
// Backward Checkpointed Sampling on MainDP
// ============================================================================
struct Piece {
    int sq;
    int is_w;
    int pt;
};

struct PredChoice {
    int kind; // 0 = empty, 1 = W, 2 = B
    int pt;
    int c_src;
    int dp;
    u192 w;
};

std::vector<Piece> backward_sample_unapply(
    const MainDP& dp_final,
    uint64_t skip_mask,
    const int w_mask[64], const int b_mask[64],
    int cw, int cb, int pw, int pb,
    std::mt19937_64& rng)
{
    int sq_max_s[64];
    int cur_s = 0;
    for (int sq = 0; sq < 64; ++sq) {
        if (!((skip_mask >> sq) & 1ULL)) {
            cur_s++;
            sq_max_s[sq] = std::min(26, cur_s);
        } else {
            sq_max_s[sq] = 0;
        }
    }

    MainDP dp_cur = dp_final;
    std::vector<Piece> pieces;
    for (int sq = 63; sq >= 0; --sq) {
        if ((skip_mask >> sq) & 1ULL) continue;
        const u192 total_here = dp_cur.block(cw, cb)[pw * 9 + pb];
        unapply_square_bounded(dp_cur, w_mask[sq], b_mask[sq], sq_max_s[sq], cw, cb, pw, pb);

        PredChoice opts[64];
        int nopt = 0;
        const u192& w_emp = dp_cur.block(cw, cb)[pw * 9 + pb];
        if (!w_emp.is_zero()) {
            opts[nopt++] = {0, -1, cw, 0, w_emp};
        }
        int wm = w_mask[sq], bm = b_mask[sq];
        for (int pt = 0; pt < 5; ++pt) {
            if (!((wm >> pt) & 1)) continue;
            for (const auto& pr : g_meta.cw_preds[cw][pt]) {
                if (pw < pr.dp) continue;
                const u192& w_p = dp_cur.block(pr.c_src, cb)[(pw - pr.dp) * 9 + pb];
                if (!w_p.is_zero()) {
                    opts[nopt++] = {1, pt, pr.c_src, pr.dp, w_p};
                }
            }
        }
        for (int pt = 0; pt < 5; ++pt) {
            if (!((bm >> pt) & 1)) continue;
            for (const auto& pr : g_meta.cw_preds[cb][pt]) {
                if (pb < pr.dp) continue;
                const u192& w_p = dp_cur.block(cw, pr.c_src)[pw * 9 + (pb - pr.dp)];
                if (!w_p.is_zero()) {
                    opts[nopt++] = {2, pt, pr.c_src, pr.dp, w_p};
                }
            }
        }
        u192 u_draw = rand_u192_lt(rng, total_here);
        u192 acc = u192::zero();
        int chosen = nopt - 1;
        for (int i = 0; i < nopt; ++i) {
            add_to(acc, opts[i].w);
            if (u_draw < acc) {
                chosen = i;
                break;
            }
        }
        const auto& oc = opts[chosen];
        if (oc.kind == 1) {
            pieces.push_back({sq, 1, oc.pt});
            cw = oc.c_src;
            pw -= oc.dp;
        } else if (oc.kind == 2) {
            pieces.push_back({sq, 0, oc.pt});
            cb = oc.c_src;
            pb -= oc.dp;
        }
    }
    if (cw != 0 || cb != 0 || pw != 0 || pb != 0) {
        std::cerr << "INTERNAL ERROR: backward_sample_unapply ended at nonzero state!\n";
        std::exit(3);
    }
    std::reverse(pieces.begin(), pieces.end());
    return pieces;
}

std::tuple<int, int, int, int> sample_terminal_f2(const MainDP& dp, const u192& total, std::mt19937_64& rng) {
    u192 target = rand_u192_lt(rng, total);
    u192 acc = u192::zero();
    for (int cw = 0; cw < 72; ++cw) {
        int sw = g_meta.cw_s[cw];
        int pw_max = std::min(g_meta.cw_pw_max[cw], 15 - sw);
        if (pw_max < 0) continue;
        for (int cb = 0; cb < 72; ++cb) {
            int sb = g_meta.cw_s[cb];
            if (sw + sb > 26) continue;
            int max_p_sum = std::min(26 - sw - sb, (38 - sw - sb) / 2);
            int pb_cap = std::min(g_meta.cw_pw_max[cb], 15 - sb);
            if (pb_cap < 0) continue;
            const u192* blk = dp.block(cw, cb);
            for (int pw = 0; pw <= std::min(pw_max, max_p_sum); ++pw) {
                int pb_hi = std::min(pb_cap, max_p_sum - pw);
                for (int pb = 0; pb <= pb_hi; ++pb) {
                    const u192& v = blk[pw * 9 + pb];
                    if (v.is_zero()) continue;
                    add_to(acc, v);
                    if (target < acc) return {cw, cb, pw, pb};
                }
            }
        }
    }
    std::cerr << "INTERNAL ERROR: sample_terminal_f2 overflow!\n";
    std::exit(3);
}

std::tuple<int, int, int, int> sample_terminal_f2p(const MainDP& dp, int pt_chk, const u192& total, std::mt19937_64& rng) {
    u192 target = rand_u192_lt(rng, total);
    u192 acc = u192::zero();
    for (int cw0 = 0; cw0 < 72; ++cw0) {
        int cw = g_meta.next_cw[cw0][pt_chk];
        int dpw = g_meta.inc_pw[cw0][pt_chk];
        int sw = g_meta.cw_s[cw];
        int sw0 = g_meta.cw_s[cw0];
        for (int cb = 0; cb < 72; ++cb) {
            int sb = g_meta.cw_s[cb];
            if (sw0 + sb > 25) continue;
            int max_p_sum0 = std::min(25 - sw0 - sb, (38 - sw0 - sb) / 2);
            const u192* blk = dp.block(cw0, cb);
            for (int pw0 = 0; pw0 <= std::min(g_meta.cw_pw_max[cw0], max_p_sum0); ++pw0) {
                int pw = pw0 + dpw;
                int nw = sw + pw;
                if (nw > 15 || pw > 8) continue;
                int pb_hi = std::min(g_meta.cw_pw_max[cb], max_p_sum0 - pw0);
                for (int pb = 0; pb <= pb_hi; ++pb) {
                    int nb = sb + pb;
                    int S = nw + nb;
                    if (S > 26 || S + pw + pb > 38) continue;
                    const u192& v = blk[pw0 * 9 + pb];
                    if (v.is_zero()) continue;
                    add_to(acc, v);
                    if (target < acc) return {cw0, cb, pw0, pb};
                }
            }
        }
    }
    std::cerr << "INTERNAL ERROR: sample_terminal_f2p overflow!\n";
    std::exit(3);
}

// ============================================================================
// Tier 2+ Geometry
// ============================================================================
struct CheckCfg {
    int sq;
    int pt;
    std::vector<int> ray;
    std::vector<int> v1step;
};

std::vector<CheckCfg> build_cfgs_flat(int sw, int sb) {
    uint64_t aw_masks[5];
    for (int pt = 0; pt < 5; ++pt) aw_masks[pt] = get_allowed_mask(sw, sb, pt, true);
    int rb = sq_r(sb), fb = sq_f(sb);
    std::vector<CheckCfg> cfgs;
    for (int d = 0; d < 8; ++d) {
        int nr = rb + DIRS[d][0], nf = fb + DIRS[d][1];
        std::vector<int> prefix;
        while (nr >= 0 && nr < 8 && nf >= 0 && nf < 8) {
            int sq = nr * 8 + nf;
            if (sq == sw) break;
            for (int pt = 0; pt < 4; ++pt) {
                if (pt == 1 && d >= 4) continue;
                if ((pt == 2 || pt == 3) && d < 4) continue;
                if (pt == 2 && !is_light(sq)) continue;
                if (pt == 3 && is_light(sq)) continue;
                CheckCfg cfg;
                cfg.sq = sq;
                cfg.pt = pt;
                cfg.ray = prefix;
                int d_start = (pt == 2 || pt == 3) ? 4 : 0;
                int d_end = (pt == 1) ? 4 : 8;
                for (int dp = d_start; dp < d_end; ++dp) {
                    int pr = nr + DIRS[dp][0], pf = nf + DIRS[dp][1];
                    if (pr >= 0 && pr < 8 && pf >= 0 && pf < 8) {
                        int v = pr * 8 + pf;
                        if (v != sw && v != sb && (aw_masks[pt] & (1ULL << v))) {
                            cfg.v1step.push_back(v);
                        }
                    }
                }
                if (!cfg.v1step.empty()) cfgs.push_back(std::move(cfg));
            }
            prefix.push_back(sq);
            nr += DIRS[d][0];
            nf += DIRS[d][1];
        }
    }
    for (int d = 0; d < 8; ++d) {
        int nr = rb + KNIGHT_DIRS[d][0], nf = fb + KNIGHT_DIRS[d][1];
        if (nr < 0 || nr >= 8 || nf < 0 || nf >= 8) continue;
        int sq = nr * 8 + nf;
        if (sq == sw) continue;
        CheckCfg cfg;
        cfg.sq = sq;
        cfg.pt = 4;
        for (int dp = 0; dp < 8; ++dp) {
            int pr = nr + KNIGHT_DIRS[dp][0], pf = nf + KNIGHT_DIRS[dp][1];
            if (pr >= 0 && pr < 8 && pf >= 0 && pf < 8) {
                int v = pr * 8 + pf;
                if (aw_masks[4] & (1ULL << v)) cfg.v1step.push_back(v);
            }
        }
        if (!cfg.v1step.empty()) cfgs.push_back(std::move(cfg));
    }
    return cfgs;
}

// Fast 16x16 (nw, nb) DP for exact upper bound on U_plus_valid(oid, cfg)
struct NwNbDP {
    u192 d[16][16];
    void clear_zero() {
        std::memset(d, 0, sizeof(d));
        d[0][0] = u192::one();
    }
    void apply(int wc, int bc) {
        for (int nw = 15; nw >= 0; --nw) {
            for (int nb = 15; nb >= 0; --nb) {
                const u192& v = d[nw][nb];
                if (v.is_zero()) continue;
                if (wc && nw < 15) add_to(d[nw + 1][nb], mul_u64(v, (uint64_t)wc));
                if (bc && nb < 15) add_to(d[nw][nb + 1], mul_u64(v, (uint64_t)bc));
            }
        }
    }
    void apply_occ_only(int wc, int bc) {
        NwNbDP nxt;
        std::memset(nxt.d, 0, sizeof(nxt.d));
        for (int nw = 0; nw < 16; ++nw) {
            for (int nb = 0; nb < 16; ++nb) {
                const u192& v = d[nw][nb];
                if (v.is_zero()) continue;
                if (wc && nw < 15) add_to(nxt.d[nw + 1][nb], mul_u64(v, (uint64_t)wc));
                if (bc && nb < 15) add_to(nxt.d[nw][nb + 1], mul_u64(v, (uint64_t)bc));
            }
        }
        *this = nxt;
    }
    void unapply(int wc, int bc) {
        for (int nw = 0; nw < 16; ++nw) {
            for (int nb = 0; nb < 16; ++nb) {
                if (wc && nw > 0) sub_from(d[nw][nb], mul_u64(d[nw - 1][nb], (uint64_t)wc));
                if (bc && nb > 0) sub_from(d[nw][nb], mul_u64(d[nw][nb - 1], (uint64_t)bc));
            }
        }
    }
};

u192 compute_ub_cfg(const NwNbDP& dp_base, const int cw[64], const int cb[64], const CheckCfg& cfg) {
    NwNbDP dp = dp_base;
    dp.unapply(cw[cfg.sq], cb[cfg.sq]);
    for (int u : cfg.ray) dp.unapply(cw[u], cb[u]);
    NwNbDP dp_occ = dp;
    for (int v : cfg.v1step) dp_occ.unapply(cw[v], cb[v]);
    for (int v : cfg.v1step) dp_occ.apply_occ_only(cw[v], cb[v]);
    u192 tot = u192::zero();
    for (int nw = 0; nw <= 14; ++nw) {
        for (int nb = 0; nb <= 15 && nw + 1 + nb <= 26; ++nb) {
            u192 diff = dp.d[nw][nb];
            sub_from(diff, dp_occ.d[nw][nb]);
            add_to(tot, diff);
        }
    }
    return tot;
}

void write_sample_json(std::ostream& out, int sw, int sb, char stm, const std::vector<Piece>& pieces,
                       int sq_star = -1, int pt_star = -1) {
    out << "{\"sw\":" << sw << ",\"sb\":" << sb << ",\"stm\":\"" << stm << "\",\"pieces\":[";
    for (size_t i = 0; i < pieces.size(); ++i) {
        if (i) out << ",";
        out << "[" << pieces[i].sq << "," << pieces[i].is_w << "," << pieces[i].pt << "]";
    }
    out << "]";
    if (sq_star >= 0) {
        out << ",\"sq_star\":" << sq_star << ",\"pt_star\":" << pt_star;
    }
    out << "}\n";
}

// ============================================================================
// Self-test & Sampling Modes
// ============================================================================
int run_self_test(const KingOrbits& ko) {
    // Check U_relaxed on (1, 3) and total U_relaxed across 185 D4xZ2 orbits
    int w_mask[64], b_mask[64];
    compute_sq_masks(1, 3, w_mask, b_mask);
    MainDP dp;
    dp.clear_zero();
    int cur_s = 0;
    for (int sq = 0; sq < 64; ++sq) {
        if (sq == 1 || sq == 3) continue;
        cur_s = std::min(26, cur_s + 1);
        apply_square(dp, w_mask[sq], b_mask[sq], true, cur_s);
    }
    u192 t_13 = total_main_dp(dp);
    std::string dec_13 = to_dec(t_13);
    std::cout << "U_relaxed(1,3) = " << dec_13 << "\n";
    if (dec_13 != "74434415887815021425880987671879942628") {
        std::cerr << "MISMATCH on (1,3)!\n";
        return 1;
    }
    // Check backward_sample_unapply consistency on (1,3) with 10 draws
    std::mt19937_64 rng(42041);
    uint64_t skip = (1ULL << 1) | (1ULL << 3);
    for (int i = 0; i < 10; ++i) {
        auto [cw, cb, pw, pb] = sample_terminal_f2(dp, t_13, rng);
        auto pcs = backward_sample_unapply(dp, skip, w_mask, b_mask, cw, cb, pw, pb, rng);
        for (const auto& p : pcs) {
            int m = p.is_w ? w_mask[p.sq] : b_mask[p.sq];
            if (!((m >> p.pt) & 1)) {
                std::cerr << "Invalid piece mask at sq=" << p.sq << "\n";
                return 1;
            }
        }
    }
    std::cout << "Self-test PASSED (d4_orbits=" << ko.d4_orbits.size()
              << ", d4z2_orbits=" << ko.d4z2_orbits.size() << ")\n";
    return 0;
}

int run_sample_f2(const KingOrbits& ko, int n_samples, uint64_t seed, const std::string& out_path) {
    auto t0 = std::chrono::steady_clock::now();
    std::mt19937_64 rng(seed);
    size_t M = ko.d4z2_orbits.size();
    std::vector<u192> orb_u(M);
    u192 grand_tot = u192::zero();

    std::cerr << "[sample-f2] Computing exact U_relaxed across " << M << " D4xZ2 orbits...\n";
    for (size_t oi = 0; oi < M; ++oi) {
        const auto& orb = ko.d4z2_orbits[oi];
        int sw = orb.rep_sw, sb = orb.rep_sb;
        int w_mask[64], b_mask[64];
        compute_sq_masks(sw, sb, w_mask, b_mask);
        MainDP dp;
        dp.clear_zero();
        int cur_s = 0;
        for (int sq = 0; sq < 64; ++sq) {
            if (sq == sw || sq == sb) continue;
            cur_s = std::min(26, cur_s + 1);
            apply_square(dp, w_mask[sq], b_mask[sq], true, cur_s);
        }
        orb_u[oi] = total_main_dp(dp);
        add_to(grand_tot, mul_u64(orb_u[oi], (uint64_t)orb.size));
        if ((oi + 1) % 37 == 0 || oi + 1 == M) {
            std::cerr << "  " << (oi + 1) << "/" << M << " orbits done\n";
        }
    }
    std::string tot_dec = to_dec(grand_tot);
    if (tot_dec != "112272743255164933904857756911066253039860") {
        std::cerr << "ERROR: grand_tot mismatch: " << tot_dec << "\n";
        return 1;
    }

    std::vector<std::vector<int>> draws_by_orb(M);
    for (int i = 0; i < n_samples; ++i) {
        u192 u_draw = rand_u192_lt(rng, grand_tot);
        u192 acc = u192::zero();
        size_t chosen = M - 1;
        for (size_t oi = 0; oi < M; ++oi) {
            add_to(acc, mul_u64(orb_u[oi], (uint64_t)ko.d4z2_orbits[oi].size));
            if (u_draw < acc) { chosen = oi; break; }
        }
        draws_by_orb[chosen].push_back(i);
    }

    std::vector<std::string> out_lines(n_samples);
    int sampled_cnt = 0;
    for (size_t oi = 0; oi < M; ++oi) {
        if (draws_by_orb[oi].empty()) continue;
        const auto& orb = ko.d4z2_orbits[oi];
        int sw = orb.rep_sw, sb = orb.rep_sb;
        int w_mask[64], b_mask[64];
        compute_sq_masks(sw, sb, w_mask, b_mask);
        MainDP dp;
        dp.clear_zero();
        int cur_s = 0;
        for (int sq = 0; sq < 64; ++sq) {
            if (sq == sw || sq == sb) continue;
            cur_s = std::min(26, cur_s + 1);
            apply_square(dp, w_mask[sq], b_mask[sq], true, cur_s);
        }
        uint64_t skip = (1ULL << sw) | (1ULL << sb);
        for (int draw_idx : draws_by_orb[oi]) {
            auto [cw, cb, pw, pb] = sample_terminal_f2(dp, orb_u[oi], rng);
            auto pcs = backward_sample_unapply(dp, skip, w_mask, b_mask, cw, cb, pw, pb, rng);

            auto target = orb.members[rng() % orb.size];
            int found_s = -1;
            bool found_swap = false;
            for (int s = 0; s < 8 && found_s == -1; ++s) {
                int tw = d4_transform(sw, s), tb = d4_transform(sb, s);
                if (tw == target.first && tb == target.second) {
                    found_s = s; found_swap = false;
                } else if (tb == target.first && tw == target.second) {
                    found_s = s; found_swap = true;
                }
            }
            if (found_s == -1) {
                std::cerr << "ERROR: D4xZ2 transform not found!\n";
                return 3;
            }
            bool flip = d4_flips_color(found_s);
            for (auto& p : pcs) {
                p.sq = d4_transform(p.sq, found_s);
                if (found_swap) p.is_w = 1 - p.is_w;
                if (flip) {
                    if (p.pt == 2) p.pt = 3;
                    else if (p.pt == 3) p.pt = 2;
                }
            }
            char stm = (rng() & 1ULL) ? 'w' : 'b';
            std::ostringstream oss;
            write_sample_json(oss, target.first, target.second, stm, pcs);
            out_lines[draw_idx] = oss.str();
            sampled_cnt++;
            if (sampled_cnt % 100 == 0 || sampled_cnt == n_samples) {
                std::cerr << "  [sample-f2] backward sampled " << sampled_cnt << "/" << n_samples << "\n";
            }
        }
    }

    std::ofstream ofs(out_path, std::ios::binary);
    for (const auto& line : out_lines) ofs << line;
    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();
    std::cerr << "[sample-f2] Wrote " << n_samples << " samples to " << out_path << " in " << sec << "s\n";
    return 0;
}

int run_sample_f2p(const KingOrbits& ko, int n_samples, uint64_t seed, const std::string& out_path) {
    auto t0 = std::chrono::steady_clock::now();
    std::mt19937_64 rng(seed);
    size_t M = ko.d4_orbits.size();

    struct OrbGeom {
        std::vector<CheckCfg> cfgs;
        std::vector<u192> ub_cfg;
        u192 ub_orb_weighted; // orb.size * sum(ub_cfg)
    };
    std::vector<OrbGeom> og(M);
    u192 ub_grand = u192::zero();

    std::cerr << "[sample-f2p] Precomputing fast 16x16 UB(o, cfg) across " << M << " D4 orbits...\n";
    for (size_t oi = 0; oi < M; ++oi) {
        const auto& orb = ko.d4_orbits[oi];
        int sw = orb.rep_sw, sb = orb.rep_sb;
        og[oi].cfgs = build_cfgs_flat(sw, sb);
        int w_mask[64], b_mask[64];
        compute_sq_masks(sw, sb, w_mask, b_mask);
        int cw[64], cb[64];
        NwNbDP dp_base;
        dp_base.clear_zero();
        for (int sq = 0; sq < 64; ++sq) {
            cw[sq] = __builtin_popcount((unsigned)w_mask[sq]);
            cb[sq] = __builtin_popcount((unsigned)b_mask[sq]);
            if (sq != sw && sq != sb) dp_base.apply(cw[sq], cb[sq]);
        }
        u192 sum_cfg = u192::zero();
        og[oi].ub_cfg.resize(og[oi].cfgs.size());
        for (size_t ci = 0; ci < og[oi].cfgs.size(); ++ci) {
            og[oi].ub_cfg[ci] = compute_ub_cfg(dp_base, cw, cb, og[oi].cfgs[ci]);
            add_to(sum_cfg, og[oi].ub_cfg[ci]);
        }
        og[oi].ub_orb_weighted = mul_u64(sum_cfg, (uint64_t)orb.size);
        add_to(ub_grand, og[oi].ub_orb_weighted);
    }

    // Generate proposals in batches, sort by (oid, cfg_idx) so each hit orbit runs MainDP once!
    struct Prop {
        int prop_id;
        size_t oid;
        size_t cfg_idx;
        u192 r_accept;
        bool accepted = false;
    };

    std::vector<std::string> results;
    int batch_num = 0;
    uint64_t total_props = 0;
    while ((int)results.size() < n_samples) {
        int rem = n_samples - (int)results.size();
        int batch_sz = std::max(400, (int)(rem * 4.5) + 150);
        batch_num++;
        std::cerr << "[sample-f2p] Batch " << batch_num << ": generating " << batch_sz
                  << " proposals (have " << results.size() << "/" << n_samples << ")...\n";

        std::vector<Prop> props(batch_sz);
        for (int i = 0; i < batch_sz; ++i) {
            u192 u = rand_u192_lt(rng, ub_grand);
            u192 acc = u192::zero();
            size_t oid = M - 1;
            for (size_t j = 0; j < M; ++j) {
                add_to(acc, og[j].ub_orb_weighted);
                if (u < acc) { oid = j; break; }
            }
            // Pick cfg_idx proportional to ub_cfg[ci]
            u192 sum_o = u192::zero();
            for (const auto& v : og[oid].ub_cfg) add_to(sum_o, v);
            u192 uc = rand_u192_lt(rng, sum_o);
            u192 ac = u192::zero();
            size_t ci = og[oid].cfgs.size() - 1;
            for (size_t k = 0; k < og[oid].cfgs.size(); ++k) {
                add_to(ac, og[oid].ub_cfg[k]);
                if (uc < ac) { ci = k; break; }
            }
            u192 r_acc = rand_u192_lt(rng, og[oid].ub_cfg[ci]);
            props[i] = {i, oid, ci, r_acc, false};
        }
        total_props += batch_sz;

        // Sort proposal indices by (oid, cfg_idx)
        std::vector<int> order(batch_sz);
        std::iota(order.begin(), order.end(), 0);
        std::sort(order.begin(), order.end(), [&](int a, int b) {
            if (props[a].oid != props[b].oid) return props[a].oid < props[b].oid;
            return props[a].cfg_idx < props[b].cfg_idx;
        });

        // Process grouped by oid
        MainDP dp_full;
        std::vector<std::string> batch_lines(batch_sz);
        size_t pos = 0;
        while (pos < order.size()) {
            size_t oid = props[order[pos]].oid;
            const auto& orb = ko.d4_orbits[oid];
            int sw = orb.rep_sw, sb = orb.rep_sb;
            int w_mask[64], b_mask[64];
            compute_sq_masks(sw, sb, w_mask, b_mask);

            dp_full.clear_zero();
            int cur_s = 0;
            for (int sq = 0; sq < 64; ++sq) {
                if (sq == sw || sq == sb) continue;
                cur_s = std::min(26, cur_s + 1);
                apply_square(dp_full, w_mask[sq], b_mask[sq], true, cur_s);
            }

            while (pos < order.size() && props[order[pos]].oid == oid) {
                size_t ci = props[order[pos]].cfg_idx;
                const auto& cfg = og[oid].cfgs[ci];
                MainDP dp_rem = dp_full;
                unapply_square(dp_rem, w_mask[cfg.sq], b_mask[cfg.sq]);
                for (int u : cfg.ray) unapply_square(dp_rem, w_mask[u], b_mask[u]);
                u192 u_raw = total_main_dp_shifted_w(dp_rem, cfg.pt);

                MainDP dp_occ = dp_rem;
                for (int v : cfg.v1step) unapply_square(dp_occ, w_mask[v], b_mask[v]);
                for (int v : cfg.v1step) apply_square(dp_occ, w_mask[v], b_mask[v], false, 26);
                u192 u_occ = total_main_dp_shifted_w(dp_occ, cfg.pt);
                u192 u_valid = u_raw;
                sub_from(u_valid, u_occ);

                if (og[oid].ub_cfg[ci] < u_valid) {
                    std::cerr << "INTERNAL ERROR: UB < u_valid!\n";
                    return 3;
                }

                uint64_t skip_mask = (1ULL << sw) | (1ULL << sb) | (1ULL << cfg.sq);
                for (int u : cfg.ray) skip_mask |= (1ULL << u);

                while (pos < order.size() && props[order[pos]].oid == oid && props[order[pos]].cfg_idx == ci) {
                    int pid = order[pos];
                    if (props[pid].r_accept < u_valid) {
                        props[pid].accepted = true;
                        std::vector<Piece> pcs;
                        while (true) {
                            auto [cw0, cb, pw0, pb] = sample_terminal_f2p(dp_rem, cfg.pt, u_raw, rng);
                            pcs = backward_sample_unapply(dp_rem, skip_mask, w_mask, b_mask, cw0, cb, pw0, pb, rng);
                            bool has_empty_v1 = false;
                            for (int v : cfg.v1step) {
                                bool occ_v = false;
                                for (const auto& p : pcs) {
                                    if (p.sq == v) { occ_v = true; break; }
                                }
                                if (!occ_v) { has_empty_v1 = true; break; }
                            }
                            if (has_empty_v1) break;
                        }
                        pcs.push_back({cfg.sq, 1, cfg.pt});
                        auto target = orb.members[rng() % orb.size];
                        int found_s = -1;
                        for (int s = 0; s < 8; ++s) {
                            if (d4_transform(sw, s) == target.first && d4_transform(sb, s) == target.second) {
                                found_s = s;
                                break;
                            }
                        }
                        if (found_s == -1) {
                            std::cerr << "ERROR: D4 transform not found!\n";
                            return 3;
                        }
                        bool flip = d4_flips_color(found_s);
                        for (auto& p : pcs) {
                            p.sq = d4_transform(p.sq, found_s);
                            if (flip) {
                                if (p.pt == 2) p.pt = 3;
                                else if (p.pt == 3) p.pt = 2;
                            }
                        }
                        int sq_star_t = d4_transform(cfg.sq, found_s);
                        int pt_star_t = cfg.pt;
                        if (flip) {
                            if (pt_star_t == 2) pt_star_t = 3;
                            else if (pt_star_t == 3) pt_star_t = 2;
                        }
                        std::ostringstream oss;
                        write_sample_json(oss, target.first, target.second, 'b', pcs, sq_star_t, pt_star_t);
                        batch_lines[pid] = oss.str();
                    }
                    pos++;
                }
            }
        }

        // Collect in original proposal order
        for (int i = 0; i < batch_sz && (int)results.size() < n_samples; ++i) {
            if (props[i].accepted) results.push_back(std::move(batch_lines[i]));
        }
    }

    std::ofstream ofs(out_path, std::ios::binary);
    for (const auto& line : results) ofs << line;
    auto t1 = std::chrono::steady_clock::now();
    double sec = std::chrono::duration<double>(t1 - t0).count();
    std::cerr << "[sample-f2p] Wrote " << results.size() << " samples (" << total_props
              << " proposals) to " << out_path << " in " << sec << "s\n";
    return 0;
}

} // namespace

int main(int argc, char** argv) {
#ifdef _WIN32
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
#endif
    std::string mode;
    int n_samples = 350;
    uint64_t seed = 42041;
    std::string out_path = "samples.jsonl";
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--self-test") mode = "self-test";
        else if (a == "--sample-f2") mode = "f2";
        else if (a == "--sample-f2p") mode = "f2p";
        else if (a == "--n" && i + 1 < argc) n_samples = std::atoi(argv[++i]);
        else if (a == "--seed" && i + 1 < argc) seed = std::strtoull(argv[++i], nullptr, 10);
        else if (a == "--out" && i + 1 < argc) out_path = argv[++i];
    }
    KingOrbits ko = build_orbits();
    if (mode == "self-test") return run_self_test(ko);
    if (mode == "f2") return run_sample_f2(ko, n_samples, seed, out_path);
    if (mode == "f2p") return run_sample_f2p(ko, n_samples, seed, out_path);
    std::cerr << "Usage: sample_positions --self-test | --sample-f2 | --sample-f2p [--n N] [--seed S] [--out PATH]\n";
    return 2;
}
