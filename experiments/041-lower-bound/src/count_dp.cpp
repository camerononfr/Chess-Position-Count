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
#include <iostream>
#include <map>
#include <numeric>
#include <random>
#include <set>
#include <sstream>
#include <string>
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

std::string to_hex(const u192& v) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "0x%llx_%016llx_%016llx",
                  (unsigned long long)v.w[2],
                  (unsigned long long)v.w[1],
                  (unsigned long long)v.w[0]);
    return std::string(buf);
}

// ============================================================================
// Chess Geometry & Connected King Pairs (Design 1B)
// ============================================================================
// Piece types: 0=Q, 1=R, 2=BL, 3=BD, 4=N
static constexpr int ORIG[5] = {1, 2, 1, 1, 2};
static constexpr int CW_STRIDE[5] = {36, 12, 6, 3, 1}; // 2*3*2*2*3 = 72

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

struct Orbit {
    int rep_sw, rep_sb;
    int size;
    int r18_count;
    int r12_78_count;
    std::vector<std::pair<int, int>> members;
};

struct KingOrbits {
    std::vector<std::pair<int, int>> conn_pairs;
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
            res.conn_pairs.push_back({sw, sb});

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
                    o.r18_count = 0;
                    o.r12_78_count = 0;
                }
                o.members.push_back({sw, sb});
                o.size++;
                if (sq_r(sw) == 0 && sq_r(sb) == 7) o.r18_count++;
                if (sq_r(sw) <= 1 && sq_r(sb) >= 6) o.r12_78_count++;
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
// Main DP Tables & State Transitions (373,320 active states inside 5184 x 81)
// ============================================================================
struct MainDPMeta {
    int cw_s[72];
    bool cw_can_prom[72];
    int cw_pw_max[72];
    int next_cw[72][5];
    int inc_pw[72][5];

    struct Pred { int c_src; int dp; };
    std::vector<Pred> cw_preds[72][5]; // predecessors of cw when adding pt

    int active_states_count = 0;

    MainDPMeta() {
        for (int cw = 0; cw < 72; ++cw) {
            int v = cw;
            int n = v % 3; v /= 3;
            int bd = v % 2; v /= 2;
            int bl = v % 2; v /= 2;
            int r = v % 3; v /= 3;
            int q = v;
            int c[5] = {q, r, bl, bd, n};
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
            for (int pt = 0; pt < 5; ++pt) {
                int dst = next_cw[cw][pt];
                cw_preds[dst][pt].push_back({cw, inc_pw[cw][pt]});
            }
        }
        for (int cw = 0; cw < 72; ++cw) {
            for (int cb = 0; cb < 72; ++cb) {
                int sw = cw_s[cw], sb = cw_s[cb];
                if (sw + sb > 26) continue;
                int max_p_sum = std::min(26 - sw - sb, (38 - sw - sb) / 2);
                for (int pw = 0; pw <= cw_pw_max[cw]; ++pw) {
                    int pb_hi = std::min(cw_pw_max[cb], max_p_sum - pw);
                    if (pb_hi >= 0) active_states_count += (pb_hi + 1);
                }
            }
        }
    }
};

static MainDPMeta g_meta;

// Flat DP buffer: 5184 * 81 u192s = 419,904 * 24 = 10,077,696 bytes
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

void apply_square(MainDP& dp, int wm, int bm, bool keep_self = true) {
    if (wm == 0 && bm == 0) {
        if (!keep_self) std::memset(dp.data.data(), 0, dp.data.size() * sizeof(u192));
        return;
    }
    // Reverse lexicographic order: cw 71..0, cb 71..0, pw pw_max..0, pb pb_max..0
    // Strictly in-place because every source (cw', cb', pw', pb') < (cw, cb, pw, pb).
    for (int cw = 71; cw >= 0; --cw) {
        int sw = g_meta.cw_s[cw];
        int pw_max = g_meta.cw_pw_max[cw];
        for (int cb = 71; cb >= 0; --cb) {
            int sb = g_meta.cw_s[cb];
            if (sw + sb > 26) continue;
            int max_p_sum = std::min(26 - sw - sb, (38 - sw - sb) / 2);
            int pb_cap = g_meta.cw_pw_max[cb];
            u192* dst = dp.block(cw, cb);

            // Cache source pointers split by (dp_w, dp_b) to avoid inner-loop branches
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
                    // pb == 0
                    u192 acc0 = dst[pw * 9];
                    for (int i = 0; i < n00; ++i) add_to(acc0, s00[i][pw * 9]);
                    if (pw > 0) for (int i = 0; i < n10; ++i) add_to(acc0, s10[i][(pw - 1) * 9]);
                    dst[pw * 9] = acc0;
                }
            }
        }
    }
}

void unapply_square(MainDP& dp, int wm, int bm) {
    if (wm == 0 && bm == 0) return;
    // Forward lexicographic order: cw 0..71, cb 0..71, pw 0..pw_max, pb 0..pb_max
    for (int cw = 0; cw < 72; ++cw) {
        int sw = g_meta.cw_s[cw];
        int pw_max = g_meta.cw_pw_max[cw];
        for (int cb = 0; cb < 72; ++cb) {
            int sb = g_meta.cw_s[cb];
            if (sw + sb > 26) continue;
            int max_p_sum = std::min(26 - sw - sb, (38 - sw - sb) / 2);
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
                // pb == 0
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

struct OrbitCounts {
    u192 total;
    u192 by_c[5]; // c=4, c=5, c=6, c=7, c>=8
    u192 c5p_pw13p; // c >= 5 and pw + pb >= 13
    u192 c5p_pw14p; // c >= 5 and pw + pb >= 14
};

OrbitCounts summarize_main_dp(const MainDP& dp, int nw_max = 15, int nb_max = 15, int S_max = 26) {
    OrbitCounts res;
    res.total = u192::zero();
    for (int i = 0; i < 5; ++i) res.by_c[i] = u192::zero();
    res.c5p_pw13p = u192::zero();
    res.c5p_pw14p = u192::zero();

    for (int cw = 0; cw < 72; ++cw) {
        int sw = g_meta.cw_s[cw];
        int pw_max = std::min(g_meta.cw_pw_max[cw], nw_max - sw);
        if (pw_max < 0) continue;
        for (int cb = 0; cb < 72; ++cb) {
            int sb = g_meta.cw_s[cb];
            if (sw + sb > S_max) continue;
            int max_p_sum = std::min(S_max - sw - sb, (38 - sw - sb) / 2);
            int pb_cap = std::min(g_meta.cw_pw_max[cb], nb_max - sb);
            if (pb_cap < 0) continue;
            const u192* blk = dp.block(cw, cb);
            for (int pw = 0; pw <= std::min(pw_max, max_p_sum); ++pw) {
                int pb_hi = std::min(pb_cap, max_p_sum - pw);
                for (int pb = 0; pb <= pb_hi; ++pb) {
                    const u192& v = blk[pw * 9 + pb];
                    if (v.is_zero()) continue;
                    add_to(res.total, v);
                    int S = sw + pw + sb + pb;
                    int c = 30 - S;
                    int ci = (c <= 4) ? 0 : (c >= 8 ? 4 : c - 4);
                    add_to(res.by_c[ci], v);
                    if (c >= 5) {
                        if (pw + pb >= 13) add_to(res.c5p_pw13p, v);
                        if (pw + pb >= 14) add_to(res.c5p_pw14p, v);
                    }
                }
            }
        }
    }
    return res;
}

OrbitCounts summarize_main_dp_shifted_w(const MainDP& dp, int pt_chk) {
    OrbitCounts res;
    res.total = u192::zero();
    for (int i = 0; i < 5; ++i) res.by_c[i] = u192::zero();
    res.c5p_pw13p = u192::zero();
    res.c5p_pw14p = u192::zero();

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
                    add_to(res.total, v);
                    int c = 30 - S;
                    int ci = (c <= 4) ? 0 : (c >= 8 ? 4 : c - 4);
                    add_to(res.by_c[ci], v);
                    if (c >= 5) {
                        if (pw + pb >= 13) add_to(res.c5p_pw13p, v);
                        if (pw + pb >= 14) add_to(res.c5p_pw14p, v);
                    }
                }
            }
        }
    }
    return res;
}

// ============================================================================
// Exact Bishop-Tail DP (for U_parity_bad on Main DP, ZERO Q/R/N relaxation!)
// ============================================================================
// Replaces one of {wBL, wBD, bBL, bBD} cap bit (2 states) with exact count 0..5+
// So the active side has 36 * 6 = 216 states, other side has 72 states => 15,552 blocks.
// We unapply ONLY the ~18 squares allowing that bishop type, expand, and re-apply those ~18 squares.

struct TailCounts {
    // 4-bishop union bound sums (must also add c5p_pw13p or c5p_pw14p 1x from main DP)
    u192 c4_max3;     // c==4 & pB >= 3
    u192 c4_tight;    // c==4 & ((nw in {11,15} & pB>=3) || (nw in {12,13,14} & pB>=4))
    u192 c58_max3_a;  // c in 5..8 & pw+pb<=12 & pB>=3
    u192 c58_max3_all;// c in 5..8 & pB>=3 (unconditional)
    u192 c58_tail_b;  // c in 5..8 & pw+pb<=13 & (pB>=4 || ((pw<=4||pb<=4||pw==8||pb==8) & pB>=3))
    u192 c9p_max3_a;  // c >= 9 & pw+pb<=12 & pB>=3
    u192 c9p_tail_b;  // c >= 9 & pw+pb<=13 & (pB>=4 || ((pw<=4||pb<=4||pw==8||pb==8) & pB>=3))

    void add(const TailCounts& o) {
        add_to(c4_max3, o.c4_max3);
        add_to(c4_tight, o.c4_tight);
        add_to(c58_max3_a, o.c58_max3_a);
        add_to(c58_max3_all, o.c58_max3_all);
        add_to(c58_tail_b, o.c58_tail_b);
        add_to(c9p_max3_a, o.c9p_max3_a);
        add_to(c9p_tail_b, o.c9p_tail_b);
    }
};

struct BishopTailMeta {
    // Active side: (cQ, cR, cB_other, cN) in 0..35, plus b_cnt in 0..5
    // Map (c_rest 0..35, b_cnt 0..5) -> idx 0..215
    int s_rest[36];
    int can_prom_rest[36];
    int next_rest[36][5]; // for pt != target_b_type (note pt=target uses b_cnt)
    int inc_p_rest[36][5];
    int to_cw[36][2]; // maps (c_rest, b_has1) -> cw 0..71

    struct Pred { int cr_src; int b_src; int dp; };
    // For target (cr 0..35, b 0..5) and pt 0..4:
    std::vector<Pred> preds[36][6][5];

    BishopTailMeta(int b_pt_idx) {
        // b_pt_idx is 2 (BL) or 3 (BD)
        for (int q = 0; q < 2; ++q)
          for (int r = 0; r < 3; ++r)
            for (int bo = 0; bo < 2; ++bo)
              for (int n = 0; n < 3; ++n) {
                int cr = ((q * 3 + r) * 2 + bo) * 3 + n;
                s_rest[cr] = q + r + bo + n;
                can_prom_rest[cr] = (q == 1 || r == 2 || bo == 1 || n == 2);
                int bl0 = (b_pt_idx == 2) ? 0 : bo;
                int bd0 = (b_pt_idx == 3) ? 0 : bo;
                int bl1 = (b_pt_idx == 2) ? 1 : bo;
                int bd1 = (b_pt_idx == 3) ? 1 : bo;
                to_cw[cr][0] = (((q * 3 + r) * 2 + bl0) * 2 + bd0) * 3 + n;
                to_cw[cr][1] = (((q * 3 + r) * 2 + bl1) * 2 + bd1) * 3 + n;

                int c_arr[5] = {q, r, bl0, bd0, n};
                int strides[5] = {18, 6, (b_pt_idx == 2 ? 0 : 3), (b_pt_idx == 3 ? 0 : 3), 1};
                for (int pt = 0; pt < 5; ++pt) {
                    if (pt == b_pt_idx) {
                        next_rest[cr][pt] = cr;
                        inc_p_rest[cr][pt] = 0; // handled via b_cnt
                    } else if (c_arr[pt] < ORIG[pt]) {
                        next_rest[cr][pt] = cr + strides[pt];
                        inc_p_rest[cr][pt] = 0;
                    } else {
                        next_rest[cr][pt] = cr;
                        inc_p_rest[cr][pt] = 1;
                    }
                }
            }
        for (int cr = 0; cr < 36; ++cr) {
            for (int b = 0; b < 6; ++b) {
                for (int pt = 0; pt < 5; ++pt) {
                    if (pt == b_pt_idx) {
                        int nb = std::min(5, b + 1);
                        int dp = (b >= 1) ? 1 : 0;
                        preds[cr][nb][pt].push_back({cr, b, dp});
                    } else {
                        int ncr = next_rest[cr][pt];
                        int dp = inc_p_rest[cr][pt];
                        preds[ncr][b][pt].push_back({cr, b, dp});
                    }
                }
            }
        }
    }
};

static BishopTailMeta g_bt_bl(2), g_bt_bd(3);

TailCounts compute_exact_bishop_tail_1side(
    const MainDP& dp_full,
    const int w_mask[64], const int b_mask[64],
    bool target_is_w, int b_pt_idx)
{
    const BishopTailMeta& bm = (b_pt_idx == 2) ? g_bt_bl : g_bt_bd;
    // 1. Copy dp_full and unapply all squares allowing target bishop
    MainDP dp = dp_full;
    std::vector<int> b_sqs;
    for (int sq = 0; sq < 64; ++sq) {
        int m = target_is_w ? w_mask[sq] : b_mask[sq];
        if (m & (1 << b_pt_idx)) {
            b_sqs.push_back(sq);
            unapply_square(dp, w_mask[sq], b_mask[sq]);
        }
    }

    // 2. Expand into 216 x 72 x 81 buffer (1,259,712 u192s = 30.2 MB)
    std::vector<u192> tdp(216 * 72 * 81, u192::zero());
    auto blk_t = [&](int cr, int b, int co) -> u192* {
        return &tdp[((cr * 6 + b) * 72 + co) * 81];
    };
    for (int cr = 0; cr < 36; ++cr) {
        int cw0 = bm.to_cw[cr][0];
        for (int co = 0; co < 72; ++co) {
            const u192* src = target_is_w ? dp.block(cw0, co) : dp.block(co, cw0);
            u192* dst = blk_t(cr, 0, co);
            std::memcpy(dst, src, 81 * sizeof(u192));
        }
    }

    // 3. Re-apply squares in b_sqs in-place (reverse lexicographic: cr 35..0, b b_max..0, co 71..0, pw..0, pb..0)
    int b_cap_step = 0;
    for (int sq : b_sqs) {
        b_cap_step = std::min(5, b_cap_step + 1);
        int wm_a = target_is_w ? w_mask[sq] : b_mask[sq];
        int bm_o = target_is_w ? b_mask[sq] : w_mask[sq];
        for (int cr = 35; cr >= 0; --cr) {
            for (int b = b_cap_step; b >= 0; --b) {
                int sa = bm.s_rest[cr] + (b >= 1 ? 1 : 0);
                bool can_pa = bm.can_prom_rest[cr] || (b >= 1);
                int pa_max = can_pa ? std::min(8, 15 - sa) : 0;
                for (int co = 71; co >= 0; --co) {
                    int so = g_meta.cw_s[co];
                    if (sa + so > 26) continue;
                    int max_p_sum = std::min(26 - sa - so, (38 - sa - so) / 2);
                    int po_cap = g_meta.cw_pw_max[co];
                    u192* dst = blk_t(cr, b, co);

                    const u192* s00[16]; int n00 = 0;
                    const u192* s10[16]; int n10 = 0;
                    const u192* s01[16]; int n01 = 0;
                    for (int pt = 0; pt < 5; ++pt) {
                        if (!(wm_a & (1 << pt))) continue;
                        for (const auto& pr : bm.preds[cr][b][pt]) {
                            const u192* p = blk_t(pr.cr_src, pr.b_src, co);
                            if (pr.dp == 0) s00[n00++] = p;
                            else s10[n10++] = p;
                        }
                    }
                    for (int pt = 0; pt < 5; ++pt) {
                        if (!(bm_o & (1 << pt))) continue;
                        for (const auto& pr : g_meta.cw_preds[co][pt]) {
                            const u192* p = blk_t(cr, b, pr.c_src);
                            if (pr.dp == 0) s00[n00++] = p;
                            else s01[n01++] = p;
                        }
                    }
                    int pa_hi = std::min(pa_max, max_p_sum);
                    for (int pa = pa_hi; pa >= 0; --pa) {
                        int po_hi = std::min(po_cap, max_p_sum - pa);
                        for (int po = po_hi; po >= 1; --po) {
                            u192 acc = dst[pa * 9 + po];
                            for (int i = 0; i < n00; ++i) add_to(acc, s00[i][pa * 9 + po]);
                            if (pa > 0) for (int i = 0; i < n10; ++i) add_to(acc, s10[i][(pa - 1) * 9 + po]);
                            for (int i = 0; i < n01; ++i) add_to(acc, s01[i][pa * 9 + (po - 1)]);
                            dst[pa * 9 + po] = acc;
                        }
                        u192 acc0 = dst[pa * 9];
                        for (int i = 0; i < n00; ++i) add_to(acc0, s00[i][pa * 9]);
                        if (pa > 0) for (int i = 0; i < n10; ++i) add_to(acc0, s10[i][(pa - 1) * 9]);
                        dst[pa * 9] = acc0;
                    }
                }
            }
        }
    }

    // 4. Summarize tail counts (b >= 4 => pB >= 3, b == 5 => pB >= 4)
    TailCounts tc;
    std::memset(&tc, 0, sizeof(tc));
    for (int cr = 0; cr < 36; ++cr) {
        for (int b = 4; b <= 5; ++b) {
            int sa = bm.s_rest[cr] + 1;
            int pa_max = std::min(8, 15 - sa);
            for (int co = 0; co < 72; ++co) {
                int so = g_meta.cw_s[co];
                if (sa + so > 26) continue;
                int max_p_sum = std::min(26 - sa - so, (38 - sa - so) / 2);
                int po_cap = g_meta.cw_pw_max[co];
                const u192* blk = blk_t(cr, b, co);
                for (int pa = 0; pa <= std::min(pa_max, max_p_sum); ++pa) {
                    int po_hi = std::min(po_cap, max_p_sum - pa);
                    for (int po = 0; po <= po_hi; ++po) {
                        const u192& v = blk[pa * 9 + po];
                        if (v.is_zero()) continue;
                        int nw = target_is_w ? (sa + pa) : (so + po);
                        int nb = target_is_w ? (so + po) : (sa + pa);
                        int pw = target_is_w ? pa : po;
                        int pb = target_is_w ? po : pa;
                        int S = nw + nb;
                        int c = 30 - S;
                        if (c == 4) {
                            add_to(tc.c4_max3, v);
                            if ((nw == 11 || nw == 15) || b == 5) {
                                add_to(tc.c4_tight, v);
                            }
                        } else if (c <= 8) {
                            add_to(tc.c58_max3_all, v);
                            if (pw + pb <= 12) add_to(tc.c58_max3_a, v);
                            if (pw + pb <= 13 && (b == 5 || pw <= 4 || pb <= 4 || pw == 8 || pb == 8)) {
                                add_to(tc.c58_tail_b, v);
                            }
                        } else {
                            if (pw + pb <= 12) add_to(tc.c9p_max3_a, v);
                            if (pw + pb <= 13 && (b == 5 || pw <= 4 || pb <= 4 || pw == 8 || pb == 8)) {
                                add_to(tc.c9p_tail_b, v);
                            }
                        }
                    }
                }
            }
        }
    }
    return tc;
}

// ============================================================================
// Relaxed Q>=1, R>=2, N>=2 Bishop-Tail DP (for Tier 2+ U_{+, parity_bad})
// ============================================================================
// Side states: (q in 0..1, r in 0..2, n in 0..2) => 18 states!
// Wait: we ALSO need to know pw_min, which depends on BL>=1 and BD>=1?
// Careful! If we relax BL>=1 and BD>=1 (treating BL, BD as 0 original count!),
// then s_w_relaxed <= s_w_true, so pw_relaxed = nw - s_w_relaxed >= pw_true!
// Wait: if pw_relaxed >= pw_true, then 2(nw+nb) - (s_w+s_b) <= 38 STILL holds for ALL true states
// (actually s_w_relaxed <= s_w_true => 2(nw+nb)-(s_w_relaxed+s_b_relaxed) >= 2(nw+nb)-(s_w+s_b) ->
// wait: NO! If s_w_relaxed < s_w_true, then 2(nw+nb)-(s_w_relaxed+s_b_relaxed) could EXCEED 38 on a true state!).
// THEREFORE: to be a 100% SOUND UPPER BOUND when relaxing BL>=1, BD>=1, we MUST compute pw_max using s_w_upper = q+r+n+2!
// OR even simpler: enforce ONLY (q>=1, r>=2, n>=2) by computing the EXACT count for ALL (nw, nb)
// with q_cap, r_cap, n_cap + b_cap, and bounding pw+pb <= 38 - (nw+nb)!
// Wait: at c=4 (nw+nb=26), pw+pb <= 12 automatically! At c>=5, pw+pb <= 38-(nw+nb) is 100% sound
// (if nw+nb=25, pw+pb<=13; if nw+nb=24, pw+pb<=14)!
// Let's check: in (q in 0..1, r in 0..2, n in 0..2, b_cnt in 0..5, nw in 0..15, nb in 0..15),
// we track (c_qrn_w, c_qrn_b, b_cnt, nw, nb) directly!
// 18 * 18 * 6 = 1,944 blocks (x 256 (nw, nb) slots? No, nw + nb <= 26, and nw <= 15, nb <= 15)!
// Wait: let's check how fast 1,944 * 256 (~350k states) is AND keep pw >= 0:
// At (nw, nb), c = 30 - (nw + nb). Notice we STILL track exact s_qrn_w = q + r + n (0..5),
// and since s_w <= s_qrn_w + 2 (because at most 1 BL + 1 BD original!), we have:
//   pw_true = nw - s_w >= max(0, nw - s_qrn_w - 2)
//   pw_true <= min(8, nw - s_qrn_w)
// So we prune a state ONLY if nw - (s_qrn_w + 2) > 8 (i.e. nw > s_qrn_w + 10) OR
// 2*(nw + nb) - (s_qrn_w + s_qrn_b + 4) > 38 (i.e. 2*(nw+nb) - (s_qrn_w + s_qrn_b) > 42)!
// AND for b_cnt (which IS exact for that 1 bishop type!), s_w <= s_qrn_w + (b_cnt >= 1 ? 1 : 0) + 1!
// Let's verify: EVERY valid state in Sigma_relaxed satisfies these relaxed bounds, so this is a
// 100% SOUND mathematical upper bound on Tier 2+ bishop-tail counts!

struct QRNMeta {
    // 18 states: (q 0..1, r 0..2, n 0..2) -> idx = (q*3 + r)*3 + n
    int s_qrn[18];
    int next_qrn[18][5];
    struct Pred { int src; int b_src; };
    // For target (qrn 0..17, b 0..5) and pt 0..4 (for active side with b_cnt):
    std::vector<Pred> preds_b[18][6][5];
    // For passive side (no b_cnt, just qrn 0..17):
    std::vector<int> preds_o[18][5];

    QRNMeta(int b_pt_idx) {
        int strides[5] = {9, 3, 0, 0, 1};
        int lims[5] = {1, 2, 0, 0, 2};
        for (int q = 0; q < 2; ++q)
          for (int r = 0; r < 3; ++r)
            for (int n = 0; n < 3; ++n) {
                int idx = (q * 3 + r) * 3 + n;
                s_qrn[idx] = q + r + n;
                int c[5] = {q, r, 0, 0, n};
                for (int pt = 0; pt < 5; ++pt) {
                    if (c[pt] < lims[pt]) next_qrn[idx][pt] = idx + strides[pt];
                    else next_qrn[idx][pt] = idx;
                }
            }
        for (int idx = 0; idx < 18; ++idx) {
            for (int pt = 0; pt < 5; ++pt) {
                preds_o[next_qrn[idx][pt]][pt].push_back(idx);
            }
            for (int b = 0; b < 6; ++b) {
                for (int pt = 0; pt < 5; ++pt) {
                    if (pt == b_pt_idx) {
                        int nb = std::min(5, b + 1);
                        preds_b[idx][nb][pt].push_back({idx, b});
                    } else {
                        preds_b[next_qrn[idx][pt]][b][pt].push_back({idx, b});
                    }
                }
            }
        }
    }
};

static QRNMeta g_qrn_bl(2), g_qrn_bd(3);

// Flat QRN DP: 18 * 6 * 18 * 256 = 497,664 u192s (11.9 MB)
struct QRNDP {
    std::vector<u192> data;
    QRNDP() : data(18 * 6 * 18 * 256, u192::zero()) {}
    inline void clear_zero() {
        std::memset(data.data(), 0, data.size() * sizeof(u192));
        data[0] = u192::one();
    }
    inline u192* block(int qa, int b, int qo) {
        return &data[((qa * 6 + b) * 18 + qo) * 256];
    }
    inline const u192* block(int qa, int b, int qo) const {
        return &data[((qa * 6 + b) * 18 + qo) * 256];
    }
};

void apply_qrn_square(QRNDP& dp, const QRNMeta& qm, int wm_a, int bm_o) {
    if (wm_a == 0 && bm_o == 0) return;
    for (int qa = 17; qa >= 0; --qa) {
        for (int b = 5; b >= 0; --b) {
            int sa_lo = qm.s_qrn[qa] + (b >= 1 ? 1 : 0);
            int nw_hi = std::min(15, qm.s_qrn[qa] + (b >= 1 ? 1 : 0) + 1 + 8);
            for (int qo = 17; qo >= 0; --qo) {
                int so_lo = qm.s_qrn[qo];
                if (sa_lo + so_lo > 26) continue;
                int nb_hi = std::min(15, so_lo + 2 + 8);
                u192* dst = dp.block(qa, b, qo);
                struct Src { const u192* ptr; };
                Src srcs[32];
                int nsrc = 0;
                for (int pt = 0; pt < 5; ++pt) {
                    if (!(wm_a & (1 << pt))) continue;
                    for (const auto& pr : qm.preds_b[qa][b][pt]) {
                        srcs[nsrc++] = {dp.block(pr.src, pr.b_src, qo)};
                    }
                }
                for (int pt = 0; pt < 5; ++pt) {
                    if (!(bm_o & (1 << pt))) continue;
                    for (int src_qo : qm.preds_o[qo][pt]) {
                        srcs[nsrc++] = {dp.block(qa, b, src_qo)};
                    }
                }
                if (nsrc == 0) continue;
                // Wait: in QRN, EVERY transition increases nw+nb by +1, either (nw-1, nb) or (nw, nb-1)!
                // Separate W sources from B sources:
                int nw_src = 0;
                const u192* w_srcs[10];
                int nb_src = 0;
                const u192* b_srcs[10];
                for (int pt = 0; pt < 5; ++pt) {
                    if (!(wm_a & (1 << pt))) continue;
                    for (const auto& pr : qm.preds_b[qa][b][pt]) {
                        w_srcs[nw_src++] = dp.block(pr.src, pr.b_src, qo);
                    }
                }
                for (int pt = 0; pt < 5; ++pt) {
                    if (!(bm_o & (1 << pt))) continue;
                    for (int src_qo : qm.preds_o[qo][pt]) {
                        b_srcs[nb_src++] = dp.block(qa, b, src_qo);
                    }
                }
                for (int na = nw_hi; na >= sa_lo; --na) {
                    int no_hi = std::min(nb_hi, 26 - na);
                    u192* drow = &dst[na * 16];
                    if (na > 0) {
                        for (int no = no_hi; no >= std::max(1, so_lo); --no) {
                            u192 acc = drow[no];
                            for (int i = 0; i < nw_src; ++i) add_to(acc, w_srcs[i][(na - 1) * 16 + no]);
                            for (int i = 0; i < nb_src; ++i) add_to(acc, b_srcs[i][na * 16 + (no - 1)]);
                            drow[no] = acc;
                        }
                        if (so_lo == 0) {
                            u192 acc = drow[0];
                            for (int i = 0; i < nw_src; ++i) add_to(acc, w_srcs[i][(na - 1) * 16]);
                            drow[0] = acc;
                        }
                    } else {
                        for (int no = no_hi; no >= std::max(1, so_lo); --no) {
                            u192 acc = drow[no];
                            for (int i = 0; i < nb_src; ++i) add_to(acc, b_srcs[i][no - 1]);
                            drow[no] = acc;
                        }
                    }
                }
            }
        }
    }
}

void unapply_qrn_square(QRNDP& dp, const QRNMeta& qm, int wm_a, int bm_o) {
    if (wm_a == 0 && bm_o == 0) return;
    for (int qa = 0; qa < 18; ++qa) {
        for (int b = 0; b < 6; ++b) {
            int sa_lo = qm.s_qrn[qa] + (b >= 1 ? 1 : 0);
            int nw_hi = std::min(15, qm.s_qrn[qa] + (b >= 1 ? 1 : 0) + 1 + 8);
            for (int qo = 0; qo < 18; ++qo) {
                int so_lo = qm.s_qrn[qo];
                if (sa_lo + so_lo > 26) continue;
                int nb_hi = std::min(15, so_lo + 2 + 8);
                u192* dst = dp.block(qa, b, qo);
                int nw_src = 0;
                const u192* w_srcs[10];
                int nb_src = 0;
                const u192* b_srcs[10];
                for (int pt = 0; pt < 5; ++pt) {
                    if (!(wm_a & (1 << pt))) continue;
                    for (const auto& pr : qm.preds_b[qa][b][pt]) {
                        w_srcs[nw_src++] = dp.block(pr.src, pr.b_src, qo);
                    }
                }
                for (int pt = 0; pt < 5; ++pt) {
                    if (!(bm_o & (1 << pt))) continue;
                    for (int src_qo : qm.preds_o[qo][pt]) {
                        b_srcs[nb_src++] = dp.block(qa, b, src_qo);
                    }
                }
                if (nw_src == 0 && nb_src == 0) continue;
                for (int na = sa_lo; na <= nw_hi; ++na) {
                    int no_hi = std::min(nb_hi, 26 - na);
                    u192* drow = &dst[na * 16];
                    if (na > 0) {
                        if (so_lo == 0) {
                            u192& c0 = drow[0];
                            for (int i = 0; i < nw_src; ++i) sub_from(c0, w_srcs[i][(na - 1) * 16]);
                        }
                        for (int no = std::max(1, so_lo); no <= no_hi; ++no) {
                            u192& cell = drow[no];
                            for (int i = 0; i < nw_src; ++i) sub_from(cell, w_srcs[i][(na - 1) * 16 + no]);
                            for (int i = 0; i < nb_src; ++i) sub_from(cell, b_srcs[i][na * 16 + (no - 1)]);
                        }
                    } else {
                        for (int no = std::max(1, so_lo); no <= no_hi; ++no) {
                            u192& cell = drow[no];
                            for (int i = 0; i < nb_src; ++i) sub_from(cell, b_srcs[i][no - 1]);
                        }
                    }
                }
            }
        }
    }
}

void add_qrn_shifted_w(
    const QRNDP& dp, const QRNMeta& qm,
    bool target_is_w, int b_pt_idx, int pt_chk,
    TailCounts& tc)
{
    int b0_min = (target_is_w && pt_chk == b_pt_idx) ? 3 : 4;
    for (int qa0 = 0; qa0 < 18; ++qa0) {
        int qa = (target_is_w) ? qm.next_qrn[qa0][pt_chk] : qa0;
        int sa_base = qm.s_qrn[qa0];
        for (int b0 = b0_min; b0 < 6; ++b0) {
            int b = (target_is_w && pt_chk == b_pt_idx) ? std::min(5, b0 + 1) : b0;
            int sa_lo0 = sa_base + 1; // b0 >= 3 => b >= 1
            int na0_hi = std::min(target_is_w ? 14 : 15, sa_lo0 + 9);
            for (int qo0 = 0; qo0 < 18; ++qo0) {
                int qo = (!target_is_w) ? qm.next_qrn[qo0][pt_chk] : qo0;
                int so_lo0 = qm.s_qrn[qo0];
                if (sa_lo0 + so_lo0 > 25) continue;
                const u192* blk = dp.block(qa0, b0, qo0);
                int no0_hi_cap = std::min(target_is_w ? 15 : 14, so_lo0 + 10);
                for (int na0 = sa_lo0; na0 <= na0_hi; ++na0) {
                    int na = target_is_w ? (na0 + 1) : na0;
                    int no0_hi = std::min(no0_hi_cap, 25 - na0);
                    for (int no0 = so_lo0; no0 <= no0_hi; ++no0) {
                        const u192& v = blk[na0 * 16 + no0];
                        if (v.is_zero()) continue;
                        int no = target_is_w ? no0 : (no0 + 1);
                        int nw = target_is_w ? na : no;
                        int nb = target_is_w ? no : na;
                        int S = nw + nb;
                        int c = 30 - S;
                        int s_a_max = qm.s_qrn[qa] + 2;
                        int s_o_max = qm.s_qrn[qo] + 2;
                        int sw_max = target_is_w ? s_a_max : s_o_max;
                        int sb_max = target_is_w ? s_o_max : s_a_max;
                        int pw_min_possible = std::max(0, nw - sw_max);
                        int pb_min_possible = std::max(0, nb - sb_max);
                        int pw_max_possible = std::min(8, nw - (target_is_w ? (qm.s_qrn[qa] + 1) : qm.s_qrn[qo]));
                        int pb_max_possible = std::min(8, nb - (target_is_w ? qm.s_qrn[qo] : (qm.s_qrn[qa] + 1)));
                        if (pw_min_possible > 8 || pb_min_possible > 8) continue;
                        if (S + pw_min_possible + pb_min_possible > 38) continue;

                        if (c == 4) {
                            if (qm.s_qrn[qa] != 5 || qm.s_qrn[qo] != 5) continue;
                            add_to(tc.c4_max3, v);
                            if ((nw == 11 || nw == 15) || b == 5) {
                                add_to(tc.c4_tight, v);
                            }
                        } else if (c <= 8) {
                            add_to(tc.c58_max3_all, v);
                            if (pw_min_possible + pb_min_possible <= 12) add_to(tc.c58_max3_a, v);
                            if (pw_min_possible + pb_min_possible <= 13) {
                                bool ext_p = (pw_min_possible <= 4 || pb_min_possible <= 4 ||
                                              pw_max_possible == 8 || pb_max_possible == 8);
                                if (b == 5 || ext_p) add_to(tc.c58_tail_b, v);
                            }
                        } else {
                            if (pw_min_possible + pb_min_possible <= 12) add_to(tc.c9p_max3_a, v);
                            if (pw_min_possible + pb_min_possible <= 13) {
                                bool ext_p = (pw_min_possible <= 4 || pb_min_possible <= 4 ||
                                              pw_max_possible == 8 || pb_max_possible == 8);
                                if (b == 5 || ext_p) add_to(tc.c9p_tail_b, v);
                            }
                        }
                    }
                }
            }
        }
    }
}

// ============================================================================
// Tier 2+ Geometry: Check Configs & Ray Trees from sb
// ============================================================================
struct CheckCfg {
    int sq;
    int pt;
    std::vector<int> ray;    // strictly between sq and sb
    std::vector<int> v1step; // 1-step predecessors in A_W(pt; sb)
};

// Group slider check configs by ray from sb for incremental unapply
struct RayChain {
    std::vector<int> ray_sqs; // outward from sb: u_1, u_2, ...
    // At index k (0-based), sq* = ray_sqs[k], R U {sq*} = ray_sqs[0..k]
    std::vector<std::pair<int, std::vector<CheckCfg>>> steps; // (sq*, cfgs at sq*)
};

struct Tier2PlusGeometry {
    std::vector<RayChain> slider_chains;
    std::vector<CheckCfg> knight_cfgs;
    int total_raw_cfgs = 0;
    int total_v1_cfgs = 0;
};

Tier2PlusGeometry build_tier2plus_geom(int sw, int sb) {
    Tier2PlusGeometry g;
    uint64_t aw_masks[5];
    for (int pt = 0; pt < 5; ++pt) aw_masks[pt] = get_allowed_mask(sw, sb, pt, true);

    int rb = sq_r(sb), fb = sq_f(sb);
    // 8 slider ray directions from sb
    for (int d = 0; d < 8; ++d) {
        RayChain rc;
        int nr = rb + DIRS[d][0], nf = fb + DIRS[d][1];
        std::vector<int> prefix;
        while (nr >= 0 && nr < 8 && nf >= 0 && nf < 8) {
            int sq = nr * 8 + nf;
            if (sq == sw) break;
            rc.ray_sqs.push_back(sq);
            std::vector<CheckCfg> cfgs_here;
            // Which slider types pt in {0:Q, 1:R, 2:BL, 3:BD} attack sb from sq?
            for (int pt = 0; pt < 4; ++pt) {
                if (pt == 1 && d >= 4) continue;
                if ((pt == 2 || pt == 3) && d < 4) continue;
                if (pt == 2 && !is_light(sq)) continue;
                if (pt == 3 && is_light(sq)) continue;
                // Compute v1step in A_W(pt; sb) and check multi-step existence
                CheckCfg cfg;
                cfg.sq = sq;
                cfg.pt = pt;
                cfg.ray = prefix;
                bool has_any_pred = false;
                int d_start = (pt == 2 || pt == 3) ? 4 : 0;
                int d_end = (pt == 1) ? 4 : 8;
                for (int dp = d_start; dp < d_end; ++dp) {
                    int pr = nr + DIRS[dp][0], pf = nf + DIRS[dp][1];
                    int dist = 0;
                    while (pr >= 0 && pr < 8 && pf >= 0 && pf < 8) {
                        int v = pr * 8 + pf;
                        if (v == sw || v == sb) break;
                        if (aw_masks[pt] & (1ULL << v)) {
                            if (dist == 0) cfg.v1step.push_back(v);
                            has_any_pred = true;
                            break;
                        }
                        dist++;
                        pr += DIRS[dp][0];
                        pf += DIRS[dp][1];
                    }
                }
                if (has_any_pred) g.total_raw_cfgs++;
                if (!cfg.v1step.empty()) {
                    g.total_v1_cfgs++;
                    cfgs_here.push_back(std::move(cfg));
                }
            }
            if (!cfgs_here.empty()) {
                rc.steps.push_back({sq, std::move(cfgs_here)});
            }
            prefix.push_back(sq);
            nr += DIRS[d][0];
            nf += DIRS[d][1];
        }
        if (!rc.steps.empty()) g.slider_chains.push_back(std::move(rc));
    }

    // Knight checks on sb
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
        if (!cfg.v1step.empty()) {
            g.total_raw_cfgs++;
            g.total_v1_cfgs++;
            g.knight_cfgs.push_back(std::move(cfg));
        }
    }
    return g;
}

OrbitCounts compute_tier2plus_orbit(
    const MainDP& dp_full,
    const int w_mask[64], const int b_mask[64],
    const Tier2PlusGeometry& geom,
    OrbitCounts* out_raw_empty_ray = nullptr)
{
    OrbitCounts valid_tot, raw_tot;
    std::memset(&valid_tot, 0, sizeof(valid_tot));
    std::memset(&raw_tot, 0, sizeof(raw_tot));

    auto add_oc = [](OrbitCounts& dst, const OrbitCounts& s) {
        add_to(dst.total, s.total);
        for (int i = 0; i < 5; ++i) add_to(dst.by_c[i], s.by_c[i]);
        add_to(dst.c5p_pw13p, s.c5p_pw13p);
        add_to(dst.c5p_pw14p, s.c5p_pw14p);
    };
    auto sub_oc = [](OrbitCounts& dst, const OrbitCounts& s) {
        sub_from(dst.total, s.total);
        for (int i = 0; i < 5; ++i) sub_from(dst.by_c[i], s.by_c[i]);
        sub_from(dst.c5p_pw13p, s.c5p_pw13p);
        sub_from(dst.c5p_pw14p, s.c5p_pw14p);
    };

    auto eval_chain_step = [&](const MainDP& dp_rem, const std::vector<CheckCfg>& cfgs_here) {
        if (cfgs_here.size() == 1) {
            const auto& cfg = cfgs_here[0];
            OrbitCounts c_all = summarize_main_dp_shifted_w(dp_rem, cfg.pt);
            add_oc(raw_tot, c_all);
            MainDP dp_occ = dp_rem;
            for (int v : cfg.v1step) unapply_square(dp_occ, w_mask[v], b_mask[v]);
            for (int v : cfg.v1step) apply_square(dp_occ, w_mask[v], b_mask[v], false);
            OrbitCounts c_occ = summarize_main_dp_shifted_w(dp_occ, cfg.pt);
            sub_oc(c_all, c_occ);
            add_oc(valid_tot, c_all);
            return;
        }
        // Multiple pt* on the same sq* (e.g. R & Q, or B & Q):
        // Sort by v1step.size() ascending; R/B's v1step is always a subset of Q's v1step!
        std::vector<size_t> order(cfgs_here.size());
        std::iota(order.begin(), order.end(), 0);
        std::sort(order.begin(), order.end(), [&](size_t a, size_t b) {
            return cfgs_here[a].v1step.size() < cfgs_here[b].v1step.size();
        });
        // Check if each next v1step is a superset of the previous (almost always true for R/B -> Q)
        MainDP dp_occ = dp_rem;
        std::vector<int> cur_v1;
        for (size_t idx : order) {
            const auto& cfg = cfgs_here[idx];
            OrbitCounts c_all = summarize_main_dp_shifted_w(dp_rem, cfg.pt);
            add_oc(raw_tot, c_all);
            bool is_superset = true;
            for (int v : cur_v1) {
                if (std::find(cfg.v1step.begin(), cfg.v1step.end(), v) == cfg.v1step.end()) {
                    is_superset = false; break;
                }
            }
            if (!is_superset) {
                dp_occ = dp_rem;
                cur_v1.clear();
            }
            for (int v : cfg.v1step) {
                if (std::find(cur_v1.begin(), cur_v1.end(), v) == cur_v1.end()) {
                    unapply_square(dp_occ, w_mask[v], b_mask[v]);
                    apply_square(dp_occ, w_mask[v], b_mask[v], false);
                    cur_v1.push_back(v);
                }
            }
            OrbitCounts c_occ = summarize_main_dp_shifted_w(dp_occ, cfg.pt);
            sub_oc(c_all, c_occ);
            add_oc(valid_tot, c_all);
        }
    };

    // Slider chains
    for (const auto& rc : geom.slider_chains) {
        MainDP dp_chain = dp_full;
        size_t step_idx = 0;
        for (int u : rc.ray_sqs) {
            unapply_square(dp_chain, w_mask[u], b_mask[u]);
            if (step_idx < rc.steps.size() && rc.steps[step_idx].first == u) {
                eval_chain_step(dp_chain, rc.steps[step_idx].second);
                step_idx++;
            }
            if (step_idx >= rc.steps.size()) break;
        }
    }

    // Knight checks
    for (const auto& cfg : geom.knight_cfgs) {
        MainDP dp_k = dp_full;
        unapply_square(dp_k, w_mask[cfg.sq], b_mask[cfg.sq]);
        eval_chain_step(dp_k, {cfg});
    }

    if (out_raw_empty_ray) *out_raw_empty_ray = raw_tot;
    return valid_tot;
}

TailCounts compute_tier2plus_qrn_tail(
    int sw, int sb,
    const int w_mask[64], const int b_mask[64],
    const Tier2PlusGeometry& geom)
{
    TailCounts tc;
    std::memset(&tc, 0, sizeof(tc));

    for (int side = 0; side < 2; ++side) {
        bool target_is_w = (side == 0);
        for (int b_pt : {2, 3}) {
            const QRNMeta& qm = (b_pt == 2) ? g_qrn_bl : g_qrn_bd;
            QRNDP dp_full;
            dp_full.clear_zero();
            for (int sq = 0; sq < 64; ++sq) {
                if (sq == sw || sq == sb) continue;
                int wa = target_is_w ? w_mask[sq] : b_mask[sq];
                int bo = target_is_w ? b_mask[sq] : w_mask[sq];
                apply_qrn_square(dp_full, qm, wa, bo);
            }

            // Slider chains
            for (const auto& rc : geom.slider_chains) {
                QRNDP dp_chain = dp_full;
                size_t step_idx = 0;
                for (int u : rc.ray_sqs) {
                    int wa = target_is_w ? w_mask[u] : b_mask[u];
                    int bo = target_is_w ? b_mask[u] : w_mask[u];
                    unapply_qrn_square(dp_chain, qm, wa, bo);
                    if (step_idx < rc.steps.size() && rc.steps[step_idx].first == u) {
                        for (const auto& cfg : rc.steps[step_idx].second) {
                            add_qrn_shifted_w(dp_chain, qm, target_is_w, b_pt, cfg.pt, tc);
                        }
                        step_idx++;
                    }
                    if (step_idx >= rc.steps.size()) break;
                }
            }
            // Knight checks
            for (const auto& cfg : geom.knight_cfgs) {
                QRNDP dp_k = dp_full;
                int wa = target_is_w ? w_mask[cfg.sq] : b_mask[cfg.sq];
                int bo = target_is_w ? b_mask[cfg.sq] : w_mask[cfg.sq];
                unapply_qrn_square(dp_k, qm, wa, bo);
                add_qrn_shifted_w(dp_k, qm, target_is_w, b_pt, cfg.pt, tc);
            }
        }
    }
    return tc;
}

// ============================================================================
// Validation Subroutines
// ============================================================================
int run_small_test() {
    // 1. 6-square subset of (sw=0, sb=63) with nw<=3, nb<=3, S<=4 AND full Sigma_relaxed
    // Specifically check 6 squares: {9, 10, 18, 27, 36, 45} (a mix of light/dark/masks)
    int w_mask[64], b_mask[64];
    compute_sq_masks(0, 63, w_mask, b_mask);
    int sqs6[6] = {9, 10, 11, 17, 19, 25}; // arbitrary 6 non-king squares
    MainDP dp6;
    dp6.clear_zero();
    for (int i = 0; i < 6; ++i) apply_square(dp6, w_mask[sqs6[i]], b_mask[sqs6[i]]);
    OrbitCounts oc6_small = summarize_main_dp(dp6, 3, 3, 4);
    OrbitCounts oc6_full = summarize_main_dp(dp6);

    // 2. Also test the exact 6-square (nw<=3, nb<=3, S<=4) where each square has
    //    (w_mask = {Q,R,BL,BD,N} filtered by light/dark, b_mask = same) -> Wait: on 4x4 with sw=0, sb=15:
    // Let's also run an 8-square subset:
    int sqs8[8] = {9, 10, 11, 17, 19, 25, 28, 36};
    MainDP dp8;
    dp8.clear_zero();
    for (int i = 0; i < 8; ++i) apply_square(dp8, w_mask[sqs8[i]], b_mask[sqs8[i]]);
    OrbitCounts oc8_small = summarize_main_dp(dp8, 3, 3, 4);

    std::cout << "{\n"
              << "  \"active_states\": " << g_meta.active_states_count << ",\n"
              << "  \"sqs6_small_nw3_nb3_S4\": \"" << to_dec(oc6_small.total) << "\",\n"
              << "  \"sqs6_full_sigma\": \"" << to_dec(oc6_full.total) << "\",\n"
              << "  \"sqs8_small_nw3_nb3_S4\": \"" << to_dec(oc8_small.total) << "\"\n"
              << "}\n";
    return 0;
}

int run_validate_unapply(const KingOrbits& ko) {
    std::mt19937 rng(42041);
    int diffs_rt = 0;
    int diffs_ray = 0;
    int tests = 12;
    for (int t = 0; t < tests; ++t) {
        int oid = rng() % ko.d4_orbits.size();
        int sw = ko.d4_orbits[oid].rep_sw;
        int sb = ko.d4_orbits[oid].rep_sb;
        int w_mask[64], b_mask[64];
        compute_sq_masks(sw, sb, w_mask, b_mask);
        MainDP dp;
        dp.clear_zero();
        for (int sq = 0; sq < 64; ++sq) {
            if (sq == sw || sq == sb) continue;
            apply_square(dp, w_mask[sq], b_mask[sq]);
        }
        MainDP dp_orig = dp;
        int test_sq = rng() % 64;
        while (test_sq == sw || test_sq == sb) test_sq = rng() % 64;
        // Round-trip: apply then unapply
        apply_square(dp, w_mask[test_sq], b_mask[test_sq]);
        unapply_square(dp, w_mask[test_sq], b_mask[test_sq]);
        for (size_t i = 0; i < dp.data.size(); ++i) {
            if (dp.data[i] != dp_orig.data[i]) diffs_rt++;
        }
        // Ray-removal check: unapply a 3-square subset vs forward DP skipping those 3 squares
        std::vector<int> skip;
        for (int k = 0; k < 3; ++k) {
            int s = rng() % 64;
            while (s == sw || s == sb || std::find(skip.begin(), skip.end(), s) != skip.end()) s = rng() % 64;
            skip.push_back(s);
        }
        MainDP dp_un = dp_orig;
        for (int s : skip) unapply_square(dp_un, w_mask[s], b_mask[s]);

        MainDP dp_fwd;
        dp_fwd.clear_zero();
        for (int sq = 0; sq < 64; ++sq) {
            if (sq == sw || sq == sb) continue;
            if (std::find(skip.begin(), skip.end(), sq) != skip.end()) continue;
            apply_square(dp_fwd, w_mask[sq], b_mask[sq]);
        }
        for (size_t i = 0; i < dp_un.data.size(); ++i) {
            if (dp_un.data[i] != dp_fwd.data[i]) diffs_ray++;
        }
    }
    std::cout << "{\"roundtrip_tests\": " << tests
              << ", \"roundtrip_bit_diffs\": " << diffs_rt
              << ", \"ray_fwd_bit_diffs\": " << diffs_ray << "}\n";
    return (diffs_rt == 0 && diffs_ray == 0) ? 0 : 1;
}

int run_validate_orbits(const KingOrbits& ko) {
    int sum_d4 = 0;
    for (const auto& o : ko.d4_orbits) sum_d4 += o.size;
    int sum_d4z2 = 0;
    for (const auto& o : ko.d4z2_orbits) sum_d4z2 += o.size;

    std::mt19937 rng(42041);
    std::vector<int> idx_z2(ko.d4z2_orbits.size());
    std::iota(idx_z2.begin(), idx_z2.end(), 0);
    std::shuffle(idx_z2.begin(), idx_z2.end(), rng);

    int d4z2_mismatches = 0;
    int d4z2_members_checked = 0;
    for (int t = 0; t < 10; ++t) {
        const auto& orb = ko.d4z2_orbits[idx_z2[t]];
        u192 ref_tot = u192::zero();
        bool first = true;
        for (auto pr : orb.members) {
            int w_mask[64], b_mask[64];
            compute_sq_masks(pr.first, pr.second, w_mask, b_mask);
            MainDP dp;
            dp.clear_zero();
            for (int sq = 0; sq < 64; ++sq) {
                if (sq == pr.first || sq == pr.second) continue;
                apply_square(dp, w_mask[sq], b_mask[sq]);
            }
            OrbitCounts oc = summarize_main_dp(dp);
            if (first) { ref_tot = oc.total; first = false; }
            else if (oc.total != ref_tot) d4z2_mismatches++;
            d4z2_members_checked++;
        }
    }

    std::vector<int> idx_d4(ko.d4_orbits.size());
    std::iota(idx_d4.begin(), idx_d4.end(), 0);
    std::shuffle(idx_d4.begin(), idx_d4.end(), rng);
    int d4_mismatches = 0;
    int d4_members_checked = 0;
    for (int t = 0; t < 10; ++t) {
        const auto& orb = ko.d4_orbits[idx_d4[t]];
        u192 ref_t2p = u192::zero();
        bool first = true;
        for (auto pr : orb.members) {
            int w_mask[64], b_mask[64];
            compute_sq_masks(pr.first, pr.second, w_mask, b_mask);
            MainDP dp;
            dp.clear_zero();
            for (int sq = 0; sq < 64; ++sq) {
                if (sq == pr.first || sq == pr.second) continue;
                apply_square(dp, w_mask[sq], b_mask[sq]);
            }
            auto geom = build_tier2plus_geom(pr.first, pr.second);
            auto oc = compute_tier2plus_orbit(dp, w_mask, b_mask, geom);
            if (first) { ref_t2p = oc.total; first = false; }
            else if (oc.total != ref_t2p) d4_mismatches++;
            d4_members_checked++;
        }
    }

    std::cout << "{\"conn_pairs\": " << ko.conn_pairs.size()
              << ", \"d4_orbits\": " << ko.d4_orbits.size()
              << ", \"sum_d4\": " << sum_d4
              << ", \"d4z2_orbits\": " << ko.d4z2_orbits.size()
              << ", \"sum_d4z2\": " << sum_d4z2
              << ", \"d4z2_members_checked\": " << d4z2_members_checked
              << ", \"d4z2_mismatches\": " << d4z2_mismatches
              << ", \"d4_members_checked\": " << d4_members_checked
              << ", \"d4_mismatches\": " << d4_mismatches
              << "}\n";
    return (sum_d4 == 2684 && sum_d4z2 == 2684 && d4z2_mismatches == 0 && d4_mismatches == 0) ? 0 : 1;
}

int run_bench() {
    // Worst-case 18-profile orbit (sw=1, sb=3)
    int sw = 1, sb = 3;
    int w_mask[64], b_mask[64];
    compute_sq_masks(sw, sb, w_mask, b_mask);
    auto t0 = std::chrono::steady_clock::now();
    MainDP dp;
    dp.clear_zero();
    for (int sq = 0; sq < 64; ++sq) {
        if (sq == sw || sq == sb) continue;
        apply_square(dp, w_mask[sq], b_mask[sq]);
    }
    auto t1 = std::chrono::steady_clock::now();
    OrbitCounts oc = summarize_main_dp(dp);

    MainDP dp2 = dp;
    auto t2 = std::chrono::steady_clock::now();
    unapply_square(dp2, w_mask[10], b_mask[10]);
    auto t3 = std::chrono::steady_clock::now();

    auto t4 = std::chrono::steady_clock::now();
    TailCounts tc = compute_exact_bishop_tail_1side(dp, w_mask, b_mask, true, 2);
    auto t5 = std::chrono::steady_clock::now();

    auto geom = build_tier2plus_geom(sw, sb);
    auto t6 = std::chrono::steady_clock::now();
    OrbitCounts oc_raw;
    OrbitCounts oc_t2p = compute_tier2plus_orbit(dp, w_mask, b_mask, geom, &oc_raw);
    auto t7 = std::chrono::steady_clock::now();

    auto t8 = std::chrono::steady_clock::now();
    TailCounts tc_qrn = compute_tier2plus_qrn_tail(sw, sb, w_mask, b_mask, geom);
    auto t9 = std::chrono::steady_clock::now();

    auto ms = [](auto a, auto b) {
        return std::chrono::duration<double, std::milli>(b - a).count();
    };
    std::cout << "{\n"
              << "  \"orbit\": \"(1,3)\",\n"
              << "  \"main_dp_ms\": " << ms(t0, t1) << ",\n"
              << "  \"unapply_1sq_ms\": " << ms(t2, t3) << ",\n"
              << "  \"bishop_tail_1type_ms\": " << ms(t4, t5) << ",\n"
              << "  \"tier2plus_orbit_ms\": " << ms(t6, t7) << ",\n"
              << "  \"tier2plus_qrn_4types_ms\": " << ms(t8, t9) << ",\n"
              << "  \"U_relaxed_1_3\": \"" << to_dec(oc.total) << "\",\n"
              << "  \"U_relaxed_1_3_hex\": \"" << to_hex(oc.total) << "\",\n"
              << "  \"U_t2p_valid_1_3\": \"" << to_dec(oc_t2p.total) << "\",\n"
              << "  \"U_t2p_raw_1_3\": \"" << to_dec(oc_raw.total) << "\",\n"
              << "  \"c4_max3_wbl_1_3\": \"" << to_dec(tc.c4_max3) << "\",\n"
              << "  \"c4_tight_wbl_1_3\": \"" << to_dec(tc.c4_tight) << "\",\n"
              << "  \"t2p_qrn_c4_tight_1_3\": \"" << to_dec(tc_qrn.c4_tight) << "\"\n"
              << "}\n";
    return 0;
}

int run_all(const KingOrbits& ko) {
    auto t_start = std::chrono::steady_clock::now();

    auto add_oc_scaled = [](OrbitCounts& dst, const OrbitCounts& s, uint64_t scale) {
        add_to(dst.total, mul_u64(s.total, scale));
        for (int i = 0; i < 5; ++i) add_to(dst.by_c[i], mul_u64(s.by_c[i], scale));
        add_to(dst.c5p_pw13p, mul_u64(s.c5p_pw13p, scale));
        add_to(dst.c5p_pw14p, mul_u64(s.c5p_pw14p, scale));
    };

    // Index D4xZ2 orbits by their canonical (rep_sw, rep_sb)
    std::map<std::pair<int, int>, size_t> d4z2_lookup;
    for (size_t i = 0; i < ko.d4z2_orbits.size(); ++i) {
        d4z2_lookup[{ko.d4z2_orbits[i].rep_sw, ko.d4z2_orbits[i].rep_sb}] = i;
    }

    OrbitCounts t2_all, t2_r18, t2_r12_78;
    std::memset(&t2_all, 0, sizeof(t2_all));
    std::memset(&t2_r18, 0, sizeof(t2_r18));
    std::memset(&t2_r12_78, 0, sizeof(t2_r12_78));

    TailCounts t2_tail_all;
    std::memset(&t2_tail_all, 0, sizeof(t2_tail_all));

    OrbitCounts t2p_valid_all, t2p_raw_all, t2p_r18, t2p_r12_78;
    std::memset(&t2p_valid_all, 0, sizeof(t2p_valid_all));
    std::memset(&t2p_raw_all, 0, sizeof(t2p_raw_all));
    std::memset(&t2p_r18, 0, sizeof(t2p_r18));
    std::memset(&t2p_r12_78, 0, sizeof(t2p_r12_78));

    TailCounts t2p_tail_all;
    std::memset(&t2p_tail_all, 0, sizeof(t2p_tail_all));

    struct KeyOrb { int sw, sb; std::string name; u192 u_rel; u192 u_t2p; };
    std::vector<KeyOrb> key_orbs = {{0, 63, "a1_h8", u192::zero(), u192::zero()},
                                    {4, 60, "e1_e8", u192::zero(), u192::zero()},
                                    {1, 3,  "b1_d1", u192::zero(), u192::zero()}};

    uint64_t total_v1_cfgs = 0, total_raw_cfgs = 0;
    size_t z2_seen = 0;

    std::cerr << "[RunAll] Processing 342 D4 orbits (sharing 185 D4xZ2 Tier 2 + exact bishop-tail + Tier 2+ + QRN tail)...\n";
    for (size_t oi = 0; oi < ko.d4_orbits.size(); ++oi) {
        const auto& orb = ko.d4_orbits[oi];
        int sw = orb.rep_sw, sb = orb.rep_sb;
        int w_mask[64], b_mask[64];
        compute_sq_masks(sw, sb, w_mask, b_mask);
        MainDP dp;
        dp.clear_zero();
        for (int sq = 0; sq < 64; ++sq) {
            if (sq == sw || sq == sb) continue;
            apply_square(dp, w_mask[sq], b_mask[sq]);
        }

        // If this D4 rep is also a D4xZ2 rep, compute Tier 2 + exact 4-way bishop tail
        auto it_z2 = d4z2_lookup.find({sw, sb});
        if (it_z2 != d4z2_lookup.end()) {
            z2_seen++;
            const auto& z2orb = ko.d4z2_orbits[it_z2->second];
            OrbitCounts oc = summarize_main_dp(dp);
            add_oc_scaled(t2_all, oc, (uint64_t)z2orb.size);
            if (z2orb.r18_count > 0) add_oc_scaled(t2_r18, oc, (uint64_t)z2orb.r18_count);
            if (z2orb.r12_78_count > 0) add_oc_scaled(t2_r12_78, oc, (uint64_t)z2orb.r12_78_count);
            for (auto& ko_item : key_orbs) {
                for (auto m : z2orb.members) {
                    if (m.first == ko_item.sw && m.second == ko_item.sb) ko_item.u_rel = oc.total;
                }
            }
            TailCounts orb_tc;
            std::memset(&orb_tc, 0, sizeof(orb_tc));
            for (int side = 0; side < 2; ++side) {
                for (int b_pt : {2, 3}) {
                    TailCounts tc1 = compute_exact_bishop_tail_1side(dp, w_mask, b_mask, side == 0, b_pt);
                    orb_tc.add(tc1);
                }
            }
            add_to(t2_tail_all.c4_max3, mul_u64(orb_tc.c4_max3, (uint64_t)z2orb.size));
            add_to(t2_tail_all.c4_tight, mul_u64(orb_tc.c4_tight, (uint64_t)z2orb.size));
            add_to(t2_tail_all.c58_max3_a, mul_u64(orb_tc.c58_max3_a, (uint64_t)z2orb.size));
            add_to(t2_tail_all.c58_max3_all, mul_u64(orb_tc.c58_max3_all, (uint64_t)z2orb.size));
            add_to(t2_tail_all.c58_tail_b, mul_u64(orb_tc.c58_tail_b, (uint64_t)z2orb.size));
            add_to(t2_tail_all.c9p_max3_a, mul_u64(orb_tc.c9p_max3_a, (uint64_t)z2orb.size));
            add_to(t2_tail_all.c9p_tail_b, mul_u64(orb_tc.c9p_tail_b, (uint64_t)z2orb.size));
        }

        // Tier 2+ for this D4 orbit
        auto geom = build_tier2plus_geom(sw, sb);
        total_v1_cfgs += geom.total_v1_cfgs;
        total_raw_cfgs += geom.total_raw_cfgs;

        OrbitCounts oc_raw;
        OrbitCounts oc_val = compute_tier2plus_orbit(dp, w_mask, b_mask, geom, &oc_raw);

        add_oc_scaled(t2p_valid_all, oc_val, 2ULL * (uint64_t)orb.size);
        add_oc_scaled(t2p_raw_all, oc_raw, 2ULL * (uint64_t)orb.size);
        if (orb.r18_count > 0) add_oc_scaled(t2p_r18, oc_val, 2ULL * (uint64_t)orb.r18_count);
        if (orb.r12_78_count > 0) add_oc_scaled(t2p_r12_78, oc_val, 2ULL * (uint64_t)orb.r12_78_count);

        for (auto& ko_item : key_orbs) {
            for (auto m : orb.members) {
                if (m.first == ko_item.sw && m.second == ko_item.sb) {
                    ko_item.u_t2p = oc_val.total;
                }
            }
        }

        TailCounts tc_qrn = compute_tier2plus_qrn_tail(sw, sb, w_mask, b_mask, geom);
        uint64_t sc = 2ULL * (uint64_t)orb.size;
        add_to(t2p_tail_all.c4_max3, mul_u64(tc_qrn.c4_max3, sc));
        add_to(t2p_tail_all.c4_tight, mul_u64(tc_qrn.c4_tight, sc));
        add_to(t2p_tail_all.c58_max3_a, mul_u64(tc_qrn.c58_max3_a, sc));
        add_to(t2p_tail_all.c58_max3_all, mul_u64(tc_qrn.c58_max3_all, sc));
        add_to(t2p_tail_all.c58_tail_b, mul_u64(tc_qrn.c58_tail_b, sc));
        add_to(t2p_tail_all.c9p_max3_a, mul_u64(tc_qrn.c9p_max3_a, sc));
        add_to(t2p_tail_all.c9p_tail_b, mul_u64(tc_qrn.c9p_tail_b, sc));

        if ((oi + 1) % 38 == 0 || oi + 1 == ko.d4_orbits.size()) {
            std::cerr << "  [RunAll] " << (oi + 1) << " / " << ko.d4_orbits.size()
                      << " D4 orbits done (D4xZ2=" << z2_seen << ")\n";
        }
    }
    if (z2_seen != ko.d4z2_orbits.size()) {
        std::cerr << "ERROR: z2_seen=" << z2_seen << " != " << ko.d4z2_orbits.size() << "\n";
        return 1;
    }

    auto t_end = std::chrono::steady_clock::now();
    double elapsed_s = std::chrono::duration<double>(t_end - t_start).count();

    auto assemble_tail_a = [&](const TailCounts& tc, const OrbitCounts& oc) {
        u192 t = tc.c4_max3;
        add_to(t, tc.c58_max3_a);
        add_to(t, tc.c9p_max3_a);
        add_to(t, oc.c5p_pw13p);
        return t;
    };
    auto assemble_tail_b = [&](const TailCounts& tc, const OrbitCounts& oc) {
        u192 t = tc.c4_tight;
        add_to(t, tc.c58_tail_b);
        add_to(t, tc.c9p_tail_b);
        add_to(t, oc.c5p_pw14p);
        return t;
    };

    u192 t2_bad_a_boards = assemble_tail_a(t2_tail_all, t2_all);
    u192 t2_bad_b_boards = assemble_tail_b(t2_tail_all, t2_all);
    u192 t2_c48_max3_boards = t2_tail_all.c4_max3;
    add_to(t2_c48_max3_boards, t2_tail_all.c58_max3_all);

    u192 t2p_bad_a_pos = assemble_tail_a(t2p_tail_all, t2p_valid_all);
    u192 t2p_bad_b_pos = assemble_tail_b(t2p_tail_all, t2p_valid_all);
    u192 t2p_c48_max3_pos = t2p_tail_all.c4_max3;
    add_to(t2p_c48_max3_pos, t2p_tail_all.c58_max3_all);

    std::cout << "{\n"
              << "  \"elapsed_seconds\": " << elapsed_s << ",\n"
              << "  \"tier2_placements\": {\n"
              << "    \"U_relaxed\": \"" << to_dec(t2_all.total) << "\",\n"
              << "    \"by_c\": {\"c4\": \"" << to_dec(t2_all.by_c[0]) << "\", \"c5\": \"" << to_dec(t2_all.by_c[1])
              << "\", \"c6\": \"" << to_dec(t2_all.by_c[2]) << "\", \"c7\": \"" << to_dec(t2_all.by_c[3])
              << "\", \"c8p\": \"" << to_dec(t2_all.by_c[4]) << "\"},\n"
              << "    \"rank_1_vs_8\": \"" << to_dec(t2_r18.total) << "\",\n"
              << "    \"ranks_1_2_vs_7_8\": \"" << to_dec(t2_r12_78.total) << "\",\n"
              << "    \"c5p_pw13p\": \"" << to_dec(t2_all.c5p_pw13p) << "\",\n"
              << "    \"c5p_pw14p\": \"" << to_dec(t2_all.c5p_pw14p) << "\",\n"
              << "    \"U_parity_bad_a\": \"" << to_dec(t2_bad_a_boards) << "\",\n"
              << "    \"U_parity_bad_b\": \"" << to_dec(t2_bad_b_boards) << "\",\n"
              << "    \"U_c48_max_pB_ge_3\": \"" << to_dec(t2_c48_max3_boards) << "\",\n"
              << "    \"tail_components\": {\n"
              << "      \"c4_max3\": \"" << to_dec(t2_tail_all.c4_max3) << "\",\n"
              << "      \"c4_tight\": \"" << to_dec(t2_tail_all.c4_tight) << "\",\n"
              << "      \"c58_max3_a\": \"" << to_dec(t2_tail_all.c58_max3_a) << "\",\n"
              << "      \"c58_max3_all\": \"" << to_dec(t2_tail_all.c58_max3_all) << "\",\n"
              << "      \"c58_tail_b\": \"" << to_dec(t2_tail_all.c58_tail_b) << "\",\n"
              << "      \"c9p_max3_a\": \"" << to_dec(t2_tail_all.c9p_max3_a) << "\",\n"
              << "      \"c9p_tail_b\": \"" << to_dec(t2_tail_all.c9p_tail_b) << "\"\n"
              << "    }\n"
              << "  },\n"
              << "  \"tier2_positions_2x\": {\n"
              << "    \"U_relaxed\": \"" << to_dec(mul_u64(t2_all.total, 2)) << "\",\n"
              << "    \"U_parity_bad_a\": \"" << to_dec(mul_u64(t2_bad_a_boards, 2)) << "\",\n"
              << "    \"U_parity_bad_b\": \"" << to_dec(mul_u64(t2_bad_b_boards, 2)) << "\",\n"
              << "    \"U_c48_max_pB_ge_3\": \"" << to_dec(mul_u64(t2_c48_max3_boards, 2)) << "\",\n"
              << "    \"rank_1_vs_8\": \"" << to_dec(mul_u64(t2_r18.total, 2)) << "\",\n"
              << "    \"ranks_1_2_vs_7_8\": \"" << to_dec(mul_u64(t2_r12_78.total, 2)) << "\"\n"
              << "  },\n"
              << "  \"tier2plus_positions\": {\n"
              << "    \"total_raw_cfgs_across_342\": " << total_raw_cfgs << ",\n"
              << "    \"total_v1_cfgs_across_342\": " << total_v1_cfgs << ",\n"
              << "    \"U_plus_valid\": \"" << to_dec(t2p_valid_all.total) << "\",\n"
              << "    \"U_plus_raw_empty_ray\": \"" << to_dec(t2p_raw_all.total) << "\",\n"
              << "    \"by_c\": {\"c4\": \"" << to_dec(t2p_valid_all.by_c[0]) << "\", \"c5\": \"" << to_dec(t2p_valid_all.by_c[1])
              << "\", \"c6\": \"" << to_dec(t2p_valid_all.by_c[2]) << "\", \"c7\": \"" << to_dec(t2p_valid_all.by_c[3])
              << "\", \"c8p\": \"" << to_dec(t2p_valid_all.by_c[4]) << "\"},\n"
              << "    \"rank_1_vs_8\": \"" << to_dec(t2p_r18.total) << "\",\n"
              << "    \"ranks_1_2_vs_7_8\": \"" << to_dec(t2p_r12_78.total) << "\",\n"
              << "    \"c5p_pw13p\": \"" << to_dec(t2p_valid_all.c5p_pw13p) << "\",\n"
              << "    \"c5p_pw14p\": \"" << to_dec(t2p_valid_all.c5p_pw14p) << "\",\n"
              << "    \"U_plus_parity_bad_a\": \"" << to_dec(t2p_bad_a_pos) << "\",\n"
              << "    \"U_plus_parity_bad_b\": \"" << to_dec(t2p_bad_b_pos) << "\",\n"
              << "    \"U_plus_c48_max_pB_ge_3\": \"" << to_dec(t2p_c48_max3_pos) << "\"\n"
              << "  },\n"
              << "  \"key_orbits\": {\n";
    for (size_t i = 0; i < key_orbs.size(); ++i) {
        std::cout << "    \"" << key_orbs[i].name << "\": {\"U_relaxed_1x\": \"" << to_dec(key_orbs[i].u_rel)
                  << "\", \"U_t2p_valid_stm_b\": \"" << to_dec(key_orbs[i].u_t2p) << "\"}"
                  << (i + 1 < key_orbs.size() ? "," : "") << "\n";
    }
    std::cout << "  }\n}\n";
    return 0;
}

} // namespace

int main(int argc, char** argv) {
#ifdef _WIN32
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
#endif
    std::string mode = (argc >= 2) ? argv[1] : "--bench";
    if (mode == "--test-small") {
        return run_small_test();
    }
    KingOrbits ko = build_orbits();
    if (mode == "--bench") {
        return run_bench();
    } else if (mode == "--validate-unapply") {
        return run_validate_unapply(ko);
    } else if (mode == "--validate-orbits") {
        return run_validate_orbits(ko);
    } else if (mode == "--run-all") {
        return run_all(ko);
    }
    std::cerr << "Unknown mode: " << mode << "\n";
    return 2;
}
