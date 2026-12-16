#pragma once
// Experiment 035: Shared bitboard, Arch A-LR indexing, SmallBoard move-gen,
// and exact general k-man retrograde engine for exact D1(4).
//
// Coordinate convention: sq = r * 8 + f, f in 0..7 (a..h), r in 0..7 (rank 1..8).
// Piece types: 0=Q, 1=R, 2=B, 3=N, 4=P, 5=K.
// Colours: 0=White, 1=Black.
// Castling bits: 1=K (w h1), 2=Q (w a1), 4=k (b h8), 8=q (b a8).

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>

namespace d14 {

static inline void set_low_priority() {
#ifdef _WIN32
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
#endif
}

// Piece types
constexpr int PT_Q = 0;
constexpr int PT_R = 1;
constexpr int PT_B = 2;
constexpr int PT_N = 3;
constexpr int PT_P = 4;
constexpr int PT_K = 5;

constexpr char PT_CHAR[6] = {'Q', 'R', 'B', 'N', 'P', 'K'};

// Castling mask bits
constexpr uint8_t CR_WK = 1;
constexpr uint8_t CR_WQ = 2;
constexpr uint8_t CR_BK = 4;
constexpr uint8_t CR_BQ = 8;

constexpr int SQ_A1 = 0, SQ_B1 = 1, SQ_C1 = 2, SQ_D1 = 3, SQ_E1 = 4, SQ_F1 = 5, SQ_G1 = 6, SQ_H1 = 7;
constexpr int SQ_A2 = 8, SQ_B2 = 9, SQ_G2 = 14, SQ_H2 = 15;
constexpr int SQ_A7 = 48, SQ_B7 = 49, SQ_G7 = 54, SQ_H7 = 55;
constexpr int SQ_A8 = 56, SQ_B8 = 57, SQ_C8 = 58, SQ_D8 = 59, SQ_E8 = 60, SQ_F8 = 61, SQ_G8 = 62, SQ_H8 = 63;

static inline constexpr int sq_of(int f, int r) { return (r << 3) | f; }
static inline constexpr int file_of(int sq) { return sq & 7; }
static inline constexpr int rank_of(int sq) { return sq >> 3; }
static inline constexpr int psi_sq(int sq) { return sq ^ 7; }   // L-R mirror: f -> 7-f
static inline constexpr int phi_sq(int sq) { return sq ^ 56; }  // V-flip: r -> 7-r
static inline constexpr uint8_t phi_cr(uint8_t cr) {
    return uint8_t(((cr & 3) << 2) | ((cr >> 2) & 3));
}
static inline constexpr bool king_adj(int a, int b) {
    int df = (a & 7) - (b & 7);
    int dr = (a >> 3) - (b >> 3);
    return (df >= -1 && df <= 1 && dr >= -1 && dr <= 1);
}
static inline constexpr int sq_color(int sq) { return ((sq & 7) + (sq >> 3)) & 1; } // 0=dark, 1=light

// Precomputed attack & ray tables
struct Tables {
    uint64_t king_atk[64]{};
    uint64_t knight_atk[64]{};
    uint64_t wpawn_atk[64]{};
    uint64_t bpawn_atk[64]{};
    uint64_t wpawn_from[64]{};
    uint64_t bpawn_from[64]{};
    uint64_t between[64][64]{};
    uint8_t line_type[64][64]{}; // 0=none, 1=orth, 2=diag
    // Directions:
    // 0: E (+1,0), 1: N (0,+1), 2: W (-1,0), 3: S (0,-1)  [orthogonal: 0..3]
    // 4: NE (+1,+1), 5: NW (-1,+1), 6: SW (-1,-1), 7: SE (+1,-1) [diagonal: 4..7]
    // Positive delta dirs: 0 (+1), 1 (+8), 4 (+9), 5 (+7)
    // Negative delta dirs: 2 (-1), 3 (-8), 6 (-9), 7 (-7)
    uint64_t ray_mask[64][8]{};

    // Arch A (Phi-only) king-pair tables (all 3,612 non-adjacent (wk, bk) pairs — NO Psi folding!)
    int16_t kk_to_id[64][64]{};
    uint8_t id_to_wk[3612]{};
    uint8_t id_to_bk[3612]{};

    // Triangular index tables
    int16_t tri64[64][64]{};       // s1 < s2 -> 0..2015
    uint8_t tri64_s1[2016]{};
    uint8_t tri64_s2[2016]{};
    int16_t tri48[48][48]{};       // p1 < p2 -> 0..1127
    uint8_t tri48_p1[1128]{};
    uint8_t tri48_p2[1128]{};

    // 14 ordered adjacent (bp_file, wp_file) pairs for KPvKP_EP
    uint8_t ep_bp_file[14]{};
    uint8_t ep_wp_file[14]{};
    int8_t ep_pair_id[8][8]{};     // [bp_file][wp_file] -> 0..13 or -1

    // Knight distance for A* heuristic
    uint8_t knight_dist[64][64]{};

    bool initialized = false;

    void init() {
        if (initialized) return;
        initialized = true;

        static constexpr int DIRS[8][2] = {
            {1, 0}, {0, 1}, {-1, 0}, {0, -1},
            {1, 1}, {-1, 1}, {-1, -1}, {1, -1}
        };
        static constexpr int KDX[8] = {-2, -2, -1, -1, 1, 1, 2, 2};
        static constexpr int KDY[8] = {-1, 1, -2, 2, -2, 2, -1, 1};

        for (int s = 0; s < 64; ++s) {
            int f = file_of(s), r = rank_of(s);
            for (int df = -1; df <= 1; ++df) {
                for (int dr = -1; dr <= 1; ++dr) {
                    if (df == 0 && dr == 0) continue;
                    int nf = f + df, nr = r + dr;
                    if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8)
                        king_atk[s] |= 1ULL << sq_of(nf, nr);
                }
            }
            for (int k = 0; k < 8; ++k) {
                int nf = f + KDX[k], nr = r + KDY[k];
                if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8)
                    knight_atk[s] |= 1ULL << sq_of(nf, nr);
            }
            if (r < 7) {
                if (f > 0) wpawn_atk[s] |= 1ULL << sq_of(f - 1, r + 1);
                if (f < 7) wpawn_atk[s] |= 1ULL << sq_of(f + 1, r + 1);
                if (f > 0) bpawn_from[s] |= 1ULL << sq_of(f - 1, r + 1);
                if (f < 7) bpawn_from[s] |= 1ULL << sq_of(f + 1, r + 1);
            }
            if (r > 0) {
                if (f > 0) bpawn_atk[s] |= 1ULL << sq_of(f - 1, r - 1);
                if (f < 7) bpawn_atk[s] |= 1ULL << sq_of(f + 1, r - 1);
                if (f > 0) wpawn_from[s] |= 1ULL << sq_of(f - 1, r - 1);
                if (f < 7) wpawn_from[s] |= 1ULL << sq_of(f + 1, r - 1);
            }
            for (int d = 0; d < 8; ++d) {
                uint64_t m = 0;
                int nf = f + DIRS[d][0], nr = r + DIRS[d][1];
                while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
                    m |= 1ULL << sq_of(nf, nr);
                    nf += DIRS[d][0];
                    nr += DIRS[d][1];
                }
                ray_mask[s][d] = m;
            }
            for (int t = 0; t < 64; ++t) {
                if (s == t) continue;
                int tf = file_of(t), tr = rank_of(t);
                int dx = tf - f, dy = tr - r;
                if (dx == 0 || dy == 0) line_type[s][t] = 1;
                else if (std::abs(dx) == std::abs(dy)) line_type[s][t] = 2;
                else continue;
                int sx = (dx > 0) - (dx < 0);
                int sy = (dy > 0) - (dy < 0);
                int x = f + sx, y = r + sy;
                uint64_t m = 0;
                while (x != tf || y != tr) {
                    m |= 1ULL << sq_of(x, y);
                    x += sx;
                    y += sy;
                }
                between[s][t] = m;
            }
        }

        // Arch A king pairs (all 3,612 non-adjacent (wk, bk) pairs, NO Psi folding!)
        std::memset(kk_to_id, -1, sizeof(kk_to_id));
        int kk_cnt = 0;
        for (int wk = 0; wk < 64; ++wk) {
            for (int bk = 0; bk < 64; ++bk) {
                if (wk == bk || king_adj(wk, bk)) continue;
                kk_to_id[wk][bk] = int16_t(kk_cnt);
                id_to_wk[kk_cnt] = uint8_t(wk);
                id_to_bk[kk_cnt] = uint8_t(bk);
                kk_cnt++;
            }
        }
        assert(kk_cnt == 3612);

        // Triangular 64
        std::memset(tri64, -1, sizeof(tri64));
        for (int s2 = 1; s2 < 64; ++s2) {
            for (int s1 = 0; s1 < s2; ++s1) {
                int idx = s2 * (s2 - 1) / 2 + s1;
                tri64[s1][s2] = int16_t(idx);
                tri64_s1[idx] = uint8_t(s1);
                tri64_s2[idx] = uint8_t(s2);
            }
        }

        // Triangular 48
        std::memset(tri48, -1, sizeof(tri48));
        for (int p2 = 1; p2 < 48; ++p2) {
            for (int p1 = 0; p1 < p2; ++p1) {
                int idx = p2 * (p2 - 1) / 2 + p1;
                tri48[p1][p2] = int16_t(idx);
                tri48_p1[idx] = uint8_t(p1);
                tri48_p2[idx] = uint8_t(p2);
            }
        }

        // EP pairs
        std::memset(ep_pair_id, -1, sizeof(ep_pair_id));
        int ep_cnt = 0;
        for (int bf = 0; bf < 8; ++bf) {
            for (int df : {-1, 1}) {
                int wf = bf + df;
                if (wf >= 0 && wf < 8) {
                    ep_bp_file[ep_cnt] = uint8_t(bf);
                    ep_wp_file[ep_cnt] = uint8_t(wf);
                    ep_pair_id[bf][wf] = int8_t(ep_cnt);
                    ep_cnt++;
                }
            }
        }
        assert(ep_cnt == 14);

        // Knight distance BFS
        for (int s = 0; s < 64; ++s) {
            for (int t = 0; t < 64; ++t) knight_dist[s][t] = 99;
            knight_dist[s][s] = 0;
            uint8_t q[64];
            int qh = 0, qt = 0;
            q[qt++] = uint8_t(s);
            while (qh < qt) {
                int u = q[qh++];
                uint64_t m = knight_atk[u];
                while (m) {
                    int v = std::countr_zero(m);
                    m &= m - 1;
                    if (knight_dist[s][v] == 99) {
                        knight_dist[s][v] = knight_dist[s][u] + 1;
                        q[qt++] = uint8_t(v);
                    }
                }
            }
        }
    }

    inline uint64_t rook_attacks(int sq, uint64_t occ) const {
        uint64_t atk = 0, r, b;
        // East (+1), North (+8) -> countr_zero
        r = ray_mask[sq][0]; b = r & occ;
        atk |= b ? (r ^ ray_mask[std::countr_zero(b)][0]) : r;
        r = ray_mask[sq][1]; b = r & occ;
        atk |= b ? (r ^ ray_mask[std::countr_zero(b)][1]) : r;
        // West (-1), South (-8) -> 63 - countl_zero
        r = ray_mask[sq][2]; b = r & occ;
        atk |= b ? (r ^ ray_mask[63 - std::countl_zero(b)][2]) : r;
        r = ray_mask[sq][3]; b = r & occ;
        atk |= b ? (r ^ ray_mask[63 - std::countl_zero(b)][3]) : r;
        return atk;
    }

    inline uint64_t bishop_attacks(int sq, uint64_t occ) const {
        uint64_t atk = 0, r, b;
        // NE (+9), NW (+7) -> countr_zero
        r = ray_mask[sq][4]; b = r & occ;
        atk |= b ? (r ^ ray_mask[std::countr_zero(b)][4]) : r;
        r = ray_mask[sq][5]; b = r & occ;
        atk |= b ? (r ^ ray_mask[std::countr_zero(b)][5]) : r;
        // SW (-9), SE (-7) -> 63 - countl_zero
        r = ray_mask[sq][6]; b = r & occ;
        atk |= b ? (r ^ ray_mask[63 - std::countl_zero(b)][6]) : r;
        r = ray_mask[sq][7]; b = r & occ;
        atk |= b ? (r ^ ray_mask[63 - std::countl_zero(b)][7]) : r;
        return atk;
    }

    inline uint64_t queen_attacks(int sq, uint64_t occ) const {
        return rook_attacks(sq, occ) | bishop_attacks(sq, occ);
    }

    inline uint64_t piece_attacks_bb(int pt, int col, int sq, uint64_t occ) const {
        switch (pt) {
            case PT_Q: return queen_attacks(sq, occ);
            case PT_R: return rook_attacks(sq, occ);
            case PT_B: return bishop_attacks(sq, occ);
            case PT_N: return knight_atk[sq];
            case PT_P: return col == 0 ? wpawn_atk[sq] : bpawn_atk[sq];
            case PT_K: return king_atk[sq];
            default: return 0;
        }
    }

    inline bool piece_attacks_sq(int pt, int col, int from, int target, uint64_t occ) const {
        if (from == target) return false;
        switch (pt) {
            case PT_N: return (knight_atk[from] >> target) & 1ULL;
            case PT_P: return ((col == 0 ? wpawn_atk[from] : bpawn_atk[from]) >> target) & 1ULL;
            case PT_K: return (king_atk[from] >> target) & 1ULL;
            case PT_R: return line_type[from][target] == 1 && (between[from][target] & occ) == 0;
            case PT_B: return line_type[from][target] == 2 && (between[from][target] & occ) == 0;
            case PT_Q: return line_type[from][target] != 0 && (between[from][target] & occ) == 0;
            default: return false;
        }
    }
};

inline Tables TBL;

// ============================================================================
// 30 Canonical Undirected No-Castling Families (Arch A-LR)
// Ordered strictly in DAG level order: Level 2 (0..1) -> Level 1 (2..9) -> Level 0 (10..29)
// ============================================================================
enum FamKind : uint8_t {
    FK_K2_LIKE_PAWN = 0,     // KPPvK: 1128 pairs, 2 stm
    FK_K11_SYM_PAWN = 1,     // KPvKP: 2304 pairs, 1 stm (stm=0)
    FK_K2_1PAWN = 2,         // K{Q,R,B,N}PvK: 3072 pairs (s1*48 + (p-8)), 2 stm
    FK_K11_1PAWN = 3,        // K{Q,R,B,N}vKP: 3072 pairs (s1*48 + (p-8)), 2 stm
    FK_K2_LIKE_NP = 4,       // K{QQ,RR,BB,NN}vK: 2016 pairs (tri64), 2 stm
    FK_K2_DIST_NP = 5,       // K{QR,QB,QN,RB,RN,BN}vK: 4096 pairs, 2 stm
    FK_K11_SYM_NP = 6,       // K{Q,R,B,N}vK{Q,R,B,N}: 4096 pairs, 1 stm (stm=0)
    FK_K11_ASYM_NP = 7       // K{A}vK{B} (A<B): 4096 pairs, 2 stm
};

struct FamSpec {
    const char *name;
    uint8_t id;
    uint8_t level;       // 2, 1, or 0 (pawn count)
    FamKind kind;
    bool is_k2;          // true: K+A+B vs K (both White); false: K+A vs K+B (A White, B Black)
    bool is_sym;         // true: colour-symmetric (1 stm stored)
    uint8_t pt1;         // piece 1 type (for 1-pawn families, pt1 is non-pawn, pt2 is PT_P)
    uint8_t pt2;         // piece 2 type
    uint32_t n_pairs;
    uint32_t n_stm;      // 1 or 2
    uint32_t n_slots;    // 3612 * n_pairs * n_stm
};

static constexpr FamSpec FAMILIES[30] = {
    // Level 2 (2 pawns)
    {"KPPvK",  0, 2, FK_K2_LIKE_PAWN, true,  false, PT_P, PT_P, 1128, 2, 3612u * 1128u * 2u},
    {"KPvKP",  1, 2, FK_K11_SYM_PAWN, false, true,  PT_P, PT_P, 2304, 1, 3612u * 2304u * 1u},
    // Level 1 (1 pawn)
    {"KQPvK",  2, 1, FK_K2_1PAWN,     true,  false, PT_Q, PT_P, 3072, 2, 3612u * 3072u * 2u},
    {"KRPvK",  3, 1, FK_K2_1PAWN,     true,  false, PT_R, PT_P, 3072, 2, 3612u * 3072u * 2u},
    {"KBPvK",  4, 1, FK_K2_1PAWN,     true,  false, PT_B, PT_P, 3072, 2, 3612u * 3072u * 2u},
    {"KNPvK",  5, 1, FK_K2_1PAWN,     true,  false, PT_N, PT_P, 3072, 2, 3612u * 3072u * 2u},
    {"KQvKP",  6, 1, FK_K11_1PAWN,    false, false, PT_Q, PT_P, 3072, 2, 3612u * 3072u * 2u},
    {"KRvKP",  7, 1, FK_K11_1PAWN,    false, false, PT_R, PT_P, 3072, 2, 3612u * 3072u * 2u},
    {"KBvKP",  8, 1, FK_K11_1PAWN,    false, false, PT_B, PT_P, 3072, 2, 3612u * 3072u * 2u},
    {"KNvKP",  9, 1, FK_K11_1PAWN,    false, false, PT_N, PT_P, 3072, 2, 3612u * 3072u * 2u},
    // Level 0 (0 pawns): K+2 vs K like-pair
    {"KQQvK", 10, 0, FK_K2_LIKE_NP,   true,  false, PT_Q, PT_Q, 2016, 2, 3612u * 2016u * 2u},
    {"KRRvK", 11, 0, FK_K2_LIKE_NP,   true,  false, PT_R, PT_R, 2016, 2, 3612u * 2016u * 2u},
    {"KBBvK", 12, 0, FK_K2_LIKE_NP,   true,  false, PT_B, PT_B, 2016, 2, 3612u * 2016u * 2u},
    {"KNNvK", 13, 0, FK_K2_LIKE_NP,   true,  false, PT_N, PT_N, 2016, 2, 3612u * 2016u * 2u},
    // Level 0: K+2 vs K distinct
    {"KQRvK", 14, 0, FK_K2_DIST_NP,   true,  false, PT_Q, PT_R, 4096, 2, 3612u * 4096u * 2u},
    {"KQBvK", 15, 0, FK_K2_DIST_NP,   true,  false, PT_Q, PT_B, 4096, 2, 3612u * 4096u * 2u},
    {"KQNvK", 16, 0, FK_K2_DIST_NP,   true,  false, PT_Q, PT_N, 4096, 2, 3612u * 4096u * 2u},
    {"KRBvK", 17, 0, FK_K2_DIST_NP,   true,  false, PT_R, PT_B, 4096, 2, 3612u * 4096u * 2u},
    {"KRNvK", 18, 0, FK_K2_DIST_NP,   true,  false, PT_R, PT_N, 4096, 2, 3612u * 4096u * 2u},
    {"KBNvK", 19, 0, FK_K2_DIST_NP,   true,  false, PT_B, PT_N, 4096, 2, 3612u * 4096u * 2u},
    // Level 0: K+1 vs K+1 symmetric
    {"KQvKQ", 20, 0, FK_K11_SYM_NP,   false, true,  PT_Q, PT_Q, 4096, 1, 3612u * 4096u * 1u},
    {"KRvKR", 21, 0, FK_K11_SYM_NP,   false, true,  PT_R, PT_R, 4096, 1, 3612u * 4096u * 1u},
    {"KBvKB", 22, 0, FK_K11_SYM_NP,   false, true,  PT_B, PT_B, 4096, 1, 3612u * 4096u * 1u},
    {"KNvKN", 23, 0, FK_K11_SYM_NP,   false, true,  PT_N, PT_N, 4096, 1, 3612u * 4096u * 1u},
    // Level 0: K+1 vs K+1 asymmetric (pt1 < pt2)
    {"KQvKR", 24, 0, FK_K11_ASYM_NP,  false, false, PT_Q, PT_R, 4096, 2, 3612u * 4096u * 2u},
    {"KQvKB", 25, 0, FK_K11_ASYM_NP,  false, false, PT_Q, PT_B, 4096, 2, 3612u * 4096u * 2u},
    {"KQvKN", 26, 0, FK_K11_ASYM_NP,  false, false, PT_Q, PT_N, 4096, 2, 3612u * 4096u * 2u},
    {"KRvKB", 27, 0, FK_K11_ASYM_NP,  false, false, PT_R, PT_B, 4096, 2, 3612u * 4096u * 2u},
    {"KRvKN", 28, 0, FK_K11_ASYM_NP,  false, false, PT_R, PT_N, 4096, 2, 3612u * 4096u * 2u},
    {"KBvKN", 29, 0, FK_K11_ASYM_NP,  false, false, PT_B, PT_N, 4096, 2, 3612u * 4096u * 2u},
};

// Lookup tables: [pt1][pt2] -> fam_id (for pt1 <= pt2)
static inline int fam_id_k2(int pt1, int pt2) {
    if (pt1 > pt2) std::swap(pt1, pt2);
    static constexpr int MAP[5][5] = {
        {10, 14, 15, 16,  2},
        {-1, 11, 17, 18,  3},
        {-1, -1, 12, 19,  4},
        {-1, -1, -1, 13,  5},
        {-1, -1, -1, -1,  0}
    };
    return MAP[pt1][pt2];
}

static inline int fam_id_k11(int pt1, int pt2) {
    if (pt1 > pt2) std::swap(pt1, pt2);
    static constexpr int MAP[5][5] = {
        {20, 24, 25, 26,  6},
        {-1, 21, 27, 28,  7},
        {-1, -1, 22, 29,  8},
        {-1, -1, -1, 23,  9},
        {-1, -1, -1, -1,  1}
    };
    return MAP[pt1][pt2];
}

// State flags stored in 1-byte/slot arrays (shared between solve4 and verifier dumps)
constexpr uint8_t FL_STATIC  = 1 << 0;
constexpr uint8_t FL_PASS1   = 1 << 1;
constexpr uint8_t FL_PASS2   = 1 << 2; // Final REACHED
constexpr uint8_t FL_U_C1    = 1 << 3;
constexpr uint8_t FL_U_1     = 1 << 4;
constexpr uint8_t FL_U_2PLUS = 1 << 5;
constexpr uint8_t FL_GAP_SRC = 1 << 6;

// Encode a general 4-man no-castling, no-EP position into canonical (fam, slot) in Arch A-LR.
// Note: does NOT check static legality beyond valid squares/non-adj kings; caller verifies FL_STATIC!
static inline bool encode_nc_canon(
    int wk, int bk, int pt1, int col1, int s1, int pt2, int col2, int s2, int stm,
    int &out_fam, uint32_t &out_slot)
{
    bool do_phi = false;
    if (col1 == col2) {
        if (col1 == 1) do_phi = true;
    } else {
        if (col1 == 1) { std::swap(pt1, pt2); std::swap(col1, col2); std::swap(s1, s2); }
        // Now piece 1 is White, piece 2 is Black
        if (pt1 > pt2) do_phi = true;
        else if (pt1 == pt2 && stm == 1) do_phi = true;
    }
    if (do_phi) {
        std::swap(wk, bk);
        wk = phi_sq(wk); bk = phi_sq(bk);
        s1 = phi_sq(s1); s2 = phi_sq(s2);
        col1 ^= 1; col2 ^= 1;
        stm ^= 1;
        if (col1 != col2 && col1 == 1) {
            std::swap(pt1, pt2); std::swap(col1, col2); std::swap(s1, s2);
        }
    }
    // Arch A (Phi-only): NO Psi left-right folding (castling O-O+ / O-O-O+ breaks Psi in 40 NC positions!)
    int kk_id = TBL.kk_to_id[wk][bk];
    if (kk_id < 0) return false;

    if (col1 == col2) {
        if (pt1 > pt2 || (pt1 == pt2 && s1 > s2)) {
            std::swap(pt1, pt2); std::swap(s1, s2);
        }
        out_fam = fam_id_k2(pt1, pt2);
    } else {
        out_fam = fam_id_k11(pt1, pt2);
    }
    const FamSpec &fs = FAMILIES[out_fam];
    uint32_t p_id = 0;
    switch (fs.kind) {
        case FK_K2_LIKE_PAWN:
            if (s1 < 8 || s1 >= 56 || s2 < 8 || s2 >= 56 || s1 == s2) return false;
            p_id = uint32_t(TBL.tri48[s1 - 8][s2 - 8]);
            break;
        case FK_K11_SYM_PAWN:
            if (s1 < 8 || s1 >= 56 || s2 < 8 || s2 >= 56) return false;
            p_id = uint32_t((s1 - 8) * 48 + (s2 - 8));
            break;
        case FK_K2_1PAWN:
        case FK_K11_1PAWN:
            if (s2 < 8 || s2 >= 56) return false;
            p_id = uint32_t(s1 * 48 + (s2 - 8));
            break;
        case FK_K2_LIKE_NP:
            if (s1 == s2) return false;
            p_id = uint32_t(TBL.tri64[s1][s2]);
            break;
        case FK_K2_DIST_NP:
        case FK_K11_SYM_NP:
        case FK_K11_ASYM_NP:
            p_id = uint32_t(s1 * 64 + s2);
            break;
    }
    out_slot = (uint32_t(kk_id) * fs.n_pairs + p_id) * fs.n_stm + (fs.is_sym ? 0u : uint32_t(stm));
    return true;
}

static inline void decode_nc_canon(
    int fam, uint32_t slot,
    int &wk, int &bk, int &s1, int &s2, int &stm)
{
    const FamSpec &fs = FAMILIES[fam];
    if (fs.is_sym) {
        stm = 0;
    } else {
        stm = int(slot & 1u);
        slot >>= 1;
    }
    uint32_t p_id = slot % fs.n_pairs;
    uint32_t kk_id = slot / fs.n_pairs;
    wk = TBL.id_to_wk[kk_id];
    bk = TBL.id_to_bk[kk_id];
    s1 = 0; s2 = 0;
    switch (fs.kind) {
        case FK_K2_LIKE_PAWN:
            s1 = TBL.tri48_p1[p_id] + 8;
            s2 = TBL.tri48_p2[p_id] + 8;
            break;
        case FK_K11_SYM_PAWN:
            s1 = int(p_id / 48) + 8;
            s2 = int(p_id % 48) + 8;
            break;
        case FK_K2_1PAWN:
        case FK_K11_1PAWN:
            s1 = int(p_id / 48);
            s2 = int(p_id % 48) + 8;
            break;
        case FK_K2_LIKE_NP:
            s1 = TBL.tri64_s1[p_id];
            s2 = TBL.tri64_s2[p_id];
            break;
        case FK_K2_DIST_NP:
        case FK_K11_SYM_NP:
        case FK_K11_ASYM_NP:
            s1 = int(p_id >> 6);
            s2 = int(p_id & 63);
            break;
    }
}

// Canonical KPvKP_EP encoding (stm=0, wk files a..d, wP on (wf,4), bP on (bf,4), ep=(bf,5))
static inline bool encode_ep_canon(int wk, int bk, int wp, int bp, int ep_sq, int stm, uint32_t &out_slot) {
    if (stm == 1) {
        std::swap(wk, bk);
        wk = phi_sq(wk); bk = phi_sq(bk);
        int nwp = phi_sq(bp);
        int nbp = phi_sq(wp);
        wp = nwp; bp = nbp;
        ep_sq = phi_sq(ep_sq);
        stm = 0;
    }
    // Arch A (Phi-only): NO Psi left-right folding
    int kk_id = TBL.kk_to_id[wk][bk];
    if (kk_id < 0) return false;
    if (rank_of(wp) != 4 || rank_of(bp) != 4 || rank_of(ep_sq) != 5 || file_of(ep_sq) != file_of(bp))
        return false;
    int pid = TBL.ep_pair_id[file_of(bp)][file_of(wp)];
    if (pid < 0) return false;
    out_slot = uint32_t(kk_id * 14 + pid);
    return true;
}

static inline void decode_ep_canon(uint32_t slot, int &wk, int &bk, int &wp, int &bp, int &ep_sq) {
    int pid = int(slot % 14);
    int kk_id = int(slot / 14);
    wk = TBL.id_to_wk[kk_id];
    bk = TBL.id_to_bk[kk_id];
    int bf = TBL.ep_bp_file[pid];
    int wf = TBL.ep_wp_file[pid];
    wp = sq_of(wf, 4);
    bp = sq_of(bf, 4);
    ep_sq = sq_of(bf, 5);
}

// ============================================================================
// General k-man SmallBoard (2 <= k <= 8) for exact static checks,
// FEN I/O, symmetry transforms, Theorem C1, Castling STM, and depth-d retro!
// ============================================================================
struct SmallBoard {
    uint8_t wk = 0, bk = 0;
    uint8_t stm = 0;       // 0=W, 1=B
    uint8_t cr = 0;        // bitmask K=1, Q=2, k=4, q=8
    int8_t ep_sq = -1;     // -1 if none, else 0..63
    uint8_t n_other = 0;   // number of non-king pieces (<= 8)
    uint8_t sq[8]{};
    uint8_t pt[8]{};       // 0..4 (Q,R,B,N,P)
    uint8_t col[8]{};      // 0=W, 1=B

    inline uint64_t occ() const {
        uint64_t o = (1ULL << wk) | (1ULL << bk);
        for (int i = 0; i < n_other; ++i) o |= (1ULL << sq[i]);
        return o;
    }

    inline int piece_idx_at(int s) const {
        for (int i = 0; i < n_other; ++i)
            if (sq[i] == s) return i;
        return -1;
    }

    inline bool is_occupied(int s) const {
        if (s == wk || s == bk) return true;
        return piece_idx_at(s) >= 0;
    }

    // Check if square `target` is attacked by colour `by_col` (including king!)
    inline bool is_attacked_by(int target, int by_col, uint64_t o) const {
        int ksq = (by_col == 0) ? wk : bk;
        if ((TBL.king_atk[ksq] >> target) & 1ULL) return true;
        for (int i = 0; i < n_other; ++i) {
            if (col[i] == by_col) {
                if (TBL.piece_attacks_sq(pt[i], col[i], sq[i], target, o)) return true;
            }
        }
        return false;
    }

    // Check if colour `k_col`'s king is attacked by opponent (excluding opponent king since kings non-adj)
    inline bool king_in_check(int k_col, uint64_t o) const {
        int ksq = (k_col == 0) ? wk : bk;
        int opp = k_col ^ 1;
        for (int i = 0; i < n_other; ++i) {
            if (col[i] == opp) {
                if (TBL.piece_attacks_sq(pt[i], opp, sq[i], ksq, o)) return true;
            }
        }
        return false;
    }

    // Check if castling rook squares match cr
    inline bool castling_squares_ok() const {
        if (cr & (CR_WK | CR_WQ)) {
            if (wk != SQ_E1) return false;
            if (cr & CR_WK) {
                int idx = piece_idx_at(SQ_H1);
                if (idx < 0 || col[idx] != 0 || pt[idx] != PT_R) return false;
            }
            if (cr & CR_WQ) {
                int idx = piece_idx_at(SQ_A1);
                if (idx < 0 || col[idx] != 0 || pt[idx] != PT_R) return false;
            }
        }
        if (cr & (CR_BK | CR_BQ)) {
            if (bk != SQ_E8) return false;
            if (cr & CR_BK) {
                int idx = piece_idx_at(SQ_H8);
                if (idx < 0 || col[idx] != 1 || pt[idx] != PT_R) return false;
            }
            if (cr & CR_BQ) {
                int idx = piece_idx_at(SQ_A8);
                if (idx < 0 || col[idx] != 1 || pt[idx] != PT_R) return false;
            }
        }
        return true;
    }

    // Check if this board has a strictly legal EP capture onto `cand_ep` for `stm`
    // Assumes `cand_ep` is empty, pushed enemy pawn is on `cap_sq`, and `stm` is to move.
    inline bool has_strict_ep_capture(int cand_ep) const {
        int ef = file_of(cand_ep);
        int cap_r = (stm == 0) ? 4 : 3;
        int cap_sq = sq_of(ef, cap_r);
        int cap_idx = piece_idx_at(cap_sq);
        if (cap_idx < 0 || col[cap_idx] != (stm ^ 1) || pt[cap_idx] != PT_P) return false;
        int my_k = (stm == 0) ? wk : bk;
        uint64_t o_base = occ() ^ (1ULL << cap_sq);
        for (int df : {-1, 1}) {
            int pf = ef + df;
            if (pf < 0 || pf > 7) continue;
            int from_sq = sq_of(pf, cap_r);
            int p_idx = piece_idx_at(from_sq);
            if (p_idx < 0 || col[p_idx] != stm || pt[p_idx] != PT_P) continue;
            // Simulate EP capture: remove cap_idx, move p_idx from from_sq -> cand_ep
            uint64_t o_after = (o_base ^ (1ULL << from_sq)) | (1ULL << cand_ep);
            bool chk = false;
            int opp = stm ^ 1;
            for (int i = 0; i < n_other; ++i) {
                if (i == cap_idx || col[i] != opp) continue;
                if (TBL.piece_attacks_sq(pt[i], opp, sq[i], my_k, o_after)) {
                    chk = true;
                    break;
                }
            }
            if (!chk) return true;
        }
        return false;
    }

    // Full static validity under D1 (excluding EP strictness unless check_ep=true)
    inline bool is_static_valid(bool check_ep = true) const {
        if (wk >= 64 || bk >= 64 || wk == bk || king_adj(wk, bk)) return false;
        uint64_t o = (1ULL << wk) | (1ULL << bk);
        for (int i = 0; i < n_other; ++i) {
            if (sq[i] >= 64) return false;
            uint64_t bit = 1ULL << sq[i];
            if (o & bit) return false;
            o |= bit;
            if (pt[i] == PT_P && (rank_of(sq[i]) == 0 || rank_of(sq[i]) == 7)) return false;
        }
        if (cr && !castling_squares_ok()) return false;
        // Side NOT to move must not be in check
        if (king_in_check(stm ^ 1, o)) return false;
        if (check_ep && ep_sq >= 0) {
            int ef = file_of(ep_sq), er = rank_of(ep_sq);
            if (stm == 0 && er != 5) return false;
            if (stm == 1 && er != 2) return false;
            int orig_sq = sq_of(ef, stm == 0 ? 6 : 1);
            if ((o >> ep_sq) & 1ULL) return false;
            if ((o >> orig_sq) & 1ULL) return false;
            if (!has_strict_ep_capture(ep_sq)) return false;
        }
        return true;
    }

    // Theorem C1: corner bishop blocked by unmoved home pawn (holds at ALL piece counts!)
    inline bool is_c1_unreachable() const {
        bool wBa1 = false, wPb2 = false, wBh1 = false, wPg2 = false;
        bool bBa8 = false, bPb7 = false, bBh8 = false, bPg7 = false;
        for (int i = 0; i < n_other; ++i) {
            if (col[i] == 0) {
                if (pt[i] == PT_B) {
                    if (sq[i] == SQ_A1) wBa1 = true;
                    else if (sq[i] == SQ_H1) wBh1 = true;
                } else if (pt[i] == PT_P) {
                    if (sq[i] == SQ_B2) wPb2 = true;
                    else if (sq[i] == SQ_G2) wPg2 = true;
                }
            } else {
                if (pt[i] == PT_B) {
                    if (sq[i] == SQ_A8) bBa8 = true;
                    else if (sq[i] == SQ_H8) bBh8 = true;
                } else if (pt[i] == PT_P) {
                    if (sq[i] == SQ_B7) bPb7 = true;
                    else if (sq[i] == SQ_G7) bPg7 = true;
                }
            }
        }
        return (wBa1 && wPb2) || (wBh1 && wPg2) || (bBa8 && bPb7) || (bBh8 && bPg7);
    }

    // General Castling STM Theorem (PROVEN, holds at ALL piece counts!):
    // If side `last = stm ^ 1` holds >= 1 castling right and EVERY piece of `last` on the board
    // is unmoved by necessity (K on e1/e8, castling-right R on home corner, P on home rank 2/7),
    // then `last` could NOT have made the last move -> PROVEN UNREACHABLE!
    inline bool violates_castling_stm() const {
        int last = stm ^ 1;
        uint8_t my_cr = (last == 0) ? (cr & (CR_WK | CR_WQ)) : (cr & (CR_BK | CR_BQ));
        if (!my_cr) return false;
        int home_p_rank = (last == 0) ? 1 : 6;
        int kr_sq = (last == 0) ? SQ_H1 : SQ_H8;
        int qr_sq = (last == 0) ? SQ_A1 : SQ_A8;
        uint8_t k_bit = (last == 0) ? CR_WK : CR_BK;
        uint8_t q_bit = (last == 0) ? CR_WQ : CR_BQ;
        for (int i = 0; i < n_other; ++i) {
            if (col[i] != last) continue;
            if (pt[i] == PT_R) {
                if ((my_cr & k_bit) && sq[i] == kr_sq) continue;
                if ((my_cr & q_bit) && sq[i] == qr_sq) continue;
                return false; // mobile rook!
            }
            if (pt[i] == PT_P && rank_of(sq[i]) == home_p_rank) continue;
            return false; // mobile piece or moved pawn!
        }
        return true; // ALL pieces of `last` are necessarily unmoved!
    }

    // Apply Psi (L-R mirror; only valid when cr == 0)
    inline SmallBoard apply_psi() const {
        SmallBoard r = *this;
        r.wk = uint8_t(psi_sq(wk));
        r.bk = uint8_t(psi_sq(bk));
        if (r.ep_sq >= 0) r.ep_sq = int8_t(psi_sq(ep_sq));
        for (int i = 0; i < r.n_other; ++i) r.sq[i] = uint8_t(psi_sq(sq[i]));
        return r;
    }

    // Apply Phi (colour swap + V-flip)
    inline SmallBoard apply_phi() const {
        SmallBoard r = *this;
        r.wk = uint8_t(phi_sq(bk));
        r.bk = uint8_t(phi_sq(wk));
        r.stm = stm ^ 1;
        r.cr = phi_cr(cr);
        if (r.ep_sq >= 0) r.ep_sq = int8_t(phi_sq(ep_sq));
        for (int i = 0; i < r.n_other; ++i) {
            r.sq[i] = uint8_t(phi_sq(sq[i]));
            r.col[i] ^= 1;
        }
        return r;
    }

    // 4-field FEN (standard D1 format: "<board> <stm> <cr> <ep>")
    std::string to_fen4() const {
        char brd[64];
        std::memset(brd, '.', 64);
        brd[wk] = 'K';
        brd[bk] = 'k';
        for (int i = 0; i < n_other; ++i) {
            char c = PT_CHAR[pt[i]];
            if (col[i] == 1) c = char(c - 'A' + 'a');
            brd[sq[i]] = c;
        }
        std::string out;
        out.reserve(50);
        for (int r = 7; r >= 0; --r) {
            int emp = 0;
            for (int f = 0; f < 8; ++f) {
                char c = brd[sq_of(f, r)];
                if (c == '.') emp++;
                else {
                    if (emp) { out.push_back(char('0' + emp)); emp = 0; }
                    out.push_back(c);
                }
            }
            if (emp) out.push_back(char('0' + emp));
            if (r > 0) out.push_back('/');
        }
        out += (stm == 0 ? " w " : " b ");
        if (cr == 0) out.push_back('-');
        else {
            if (cr & CR_WK) out.push_back('K');
            if (cr & CR_WQ) out.push_back('Q');
            if (cr & CR_BK) out.push_back('k');
            if (cr & CR_BQ) out.push_back('q');
        }
        out.push_back(' ');
        if (ep_sq < 0) out.push_back('-');
        else {
            out.push_back(char('a' + file_of(ep_sq)));
            out.push_back(char('1' + rank_of(ep_sq)));
        }
        return out;
    }

    static bool from_fen(const std::string &fen, SmallBoard &out) {
        out = SmallBoard{};
        int r = 7, f = 0;
        size_t i = 0;
        bool has_wk = false, has_bk = false;
        while (i < fen.size() && fen[i] != ' ') {
            char c = fen[i++];
            if (c == '/') { r--; f = 0; continue; }
            if (c >= '1' && c <= '8') { f += (c - '0'); continue; }
            if (r < 0 || f > 7) return false;
            int s = sq_of(f++, r);
            if (c == 'K') { out.wk = uint8_t(s); has_wk = true; }
            else if (c == 'k') { out.bk = uint8_t(s); has_bk = true; }
            else {
                if (out.n_other >= 8) return false;
                uint8_t cl = (c >= 'a') ? 1 : 0;
                char uc = (cl ? char(c - 'a' + 'A') : c);
                uint8_t p = 255;
                if (uc == 'Q') p = PT_Q;
                else if (uc == 'R') p = PT_R;
                else if (uc == 'B') p = PT_B;
                else if (uc == 'N') p = PT_N;
                else if (uc == 'P') p = PT_P;
                else return false;
                out.sq[out.n_other] = uint8_t(s);
                out.pt[out.n_other] = p;
                out.col[out.n_other] = cl;
                out.n_other++;
            }
        }
        if (!has_wk || !has_bk) return false;
        while (i < fen.size() && fen[i] == ' ') i++;
        if (i >= fen.size()) return false;
        out.stm = (fen[i] == 'b') ? 1 : 0;
        while (i < fen.size() && fen[i] != ' ') i++;
        while (i < fen.size() && fen[i] == ' ') i++;
        out.cr = 0;
        if (i < fen.size() && fen[i] != '-') {
            while (i < fen.size() && fen[i] != ' ') {
                char c = fen[i++];
                if (c == 'K') out.cr |= CR_WK;
                else if (c == 'Q') out.cr |= CR_WQ;
                else if (c == 'k') out.cr |= CR_BK;
                else if (c == 'q') out.cr |= CR_BQ;
            }
        } else {
            while (i < fen.size() && fen[i] != ' ') i++;
        }
        while (i < fen.size() && fen[i] == ' ') i++;
        out.ep_sq = -1;
        if (i + 1 < fen.size() && fen[i] != '-') {
            int ef = fen[i] - 'a', er = fen[i + 1] - '1';
            if (ef >= 0 && ef < 8 && er >= 0 && er < 8)
                out.ep_sq = int8_t(sq_of(ef, er));
        }
        return true;
    }
};

static inline std::string sq_to_str(int sq) {
    std::string s(2, ' ');
    s[0] = char('a' + file_of(sq));
    s[1] = char('1' + rank_of(sq));
    return s;
}

struct RetroMove {
    uint8_t from;
    uint8_t to;
    int8_t prom;     // -1 if none, else 0..3 (Q,R,B,N)
    uint8_t kind;    // 1=quiet_K, 2=cap_K, 3=quiet_P/pc, 4=cap_P/pc, 5=ep_cap, 6=prom_q, 7=prom_cap, 8=castle, 9=ep_double_push
    int8_t cap_pt;   // -1 if none, else 0..4

    std::string to_uci() const {
        std::string u = sq_to_str(from) + sq_to_str(to);
        if (prom >= 0) {
            static constexpr char PL[4] = {'q', 'r', 'b', 'n'};
            u.push_back(PL[prom]);
        }
        return u;
    }
};

// ============================================================================
// Exact Complete 1-Ply Retrograde Predecessor Enumerator for ANY SmallBoard x
// Calls `cb(const SmallBoard &y, const RetroMove &mv)`.
// If `cb` returns `true`, stops immediately and returns `true`!
// Applies Theorem C1 and Castling STM pruning on every candidate y (and pre-push z for EP).
// Capture piece order: N, B, R, Q, P (fastest & cleanest first).
// ============================================================================
template <typename Callback>
static bool enumerate_1ply_preds(const SmallBoard &x, Callback &&cb) {
    const int mover = x.stm ^ 1;
    const int opp = x.stm;
    const uint64_t occ_x = x.occ();

    // Case 1: x HAS an en passant right -> UNIQUE predecessor is the double pawn push!
    if (x.ep_sq >= 0) {
        int ef = file_of(x.ep_sq);
        int dest_r = (mover == 0) ? 3 : 4;
        int orig_r = (mover == 0) ? 1 : 6;
        int dest_sq = sq_of(ef, dest_r);
        int orig_sq = sq_of(ef, orig_r);
        int pidx = x.piece_idx_at(dest_sq);
        if (pidx < 0 || x.col[pidx] != mover || x.pt[pidx] != PT_P) return false;
        if ((occ_x >> x.ep_sq) & 1ULL) return false;
        if ((occ_x >> orig_sq) & 1ULL) return false;
        SmallBoard y = x;
        y.stm = uint8_t(mover);
        y.ep_sq = -1;
        y.sq[pidx] = uint8_t(orig_sq);
        uint64_t occ_y = (occ_x ^ (1ULL << dest_sq)) | (1ULL << orig_sq);
        if (y.king_in_check(opp, occ_y)) return false;
        if (y.is_c1_unreachable() || y.violates_castling_stm()) return false;
        RetroMove rm{uint8_t(orig_sq), uint8_t(dest_sq), -1, 9, -1};
        return cb(y, rm);
    }

    // Case 2: x has NO en passant right.
    const uint8_t mover_cr_mask = (mover == 0) ? (CR_WK | CR_WQ) : (CR_BK | CR_BQ);
    const bool mover_has_cr = (x.cr & mover_cr_mask) != 0;
    const int mover_k = (mover == 0) ? x.wk : x.bk;
    const int opp_k   = (mover == 0) ? x.bk : x.wk;

    static constexpr int CAP_ORDER[5] = {PT_N, PT_B, PT_R, PT_Q, PT_P};

    auto try_y = [&](SmallBoard &y, const RetroMove &rm) -> bool {
        uint64_t occ_y = y.occ();
        if (y.king_in_check(opp, occ_y)) return false;
        if (y.is_c1_unreachable() || y.violates_castling_stm()) return false;
        return cb(y, rm);
    };

    // 1. Mover's KING un-moves (only if mover holds NO castling rights in x!)
    if (!mover_has_cr) {
        uint64_t km = TBL.king_atk[mover_k] & ~occ_x & ~TBL.king_atk[opp_k];
        while (km) {
            int k_prev = std::countr_zero(km);
            km &= km - 1;
            // 1a. Quiet king move
            SmallBoard y = x;
            y.stm = uint8_t(mover);
            if (mover == 0) y.wk = uint8_t(k_prev); else y.bk = uint8_t(k_prev);
            if (try_y(y, RetroMove{uint8_t(k_prev), uint8_t(mover_k), -1, 1, -1})) return true;

            // 1b. King capture (if room for an extra piece)
            if (x.n_other < 8) {
                int mr = rank_of(mover_k);
                for (int ci = 0; ci < 5; ++ci) {
                    int cpt = CAP_ORDER[ci];
                    if (cpt == PT_P && (mr == 0 || mr == 7)) continue;
                    SmallBoard yc = y;
                    yc.sq[yc.n_other] = uint8_t(mover_k);
                    yc.pt[yc.n_other] = uint8_t(cpt);
                    yc.col[yc.n_other] = uint8_t(opp);
                    yc.n_other++;
                    if (try_y(yc, RetroMove{uint8_t(k_prev), uint8_t(mover_k), -1, 2, int8_t(cpt)})) return true;
                }
            }
        }

        // 2. Un-castling by mover (O-O and O-O-O)
        int hr = (mover == 0) ? 0 : 7;
        // O-O: king on g, rook on f
        if (mover_k == sq_of(6, hr)) {
            int r_idx = x.piece_idx_at(sq_of(5, hr));
            int e_sq = sq_of(4, hr), f_sq = sq_of(5, hr), g_sq = sq_of(6, hr), h_sq = sq_of(7, hr);
            if (r_idx >= 0 && x.col[r_idx] == mover && x.pt[r_idx] == PT_R &&
                !((occ_x >> e_sq) & 1ULL) && !((occ_x >> h_sq) & 1ULL) && !king_adj(e_sq, opp_k)) {
                SmallBoard y = x;
                y.stm = uint8_t(mover);
                if (mover == 0) y.wk = uint8_t(e_sq); else y.bk = uint8_t(e_sq);
                y.sq[r_idx] = uint8_t(h_sq);
                y.cr |= (mover == 0) ? CR_WK : CR_BK;
                uint64_t occ_y = y.occ();
                if (!y.king_in_check(opp, occ_y) &&
                    !y.is_attacked_by(e_sq, opp, occ_y) &&
                    !y.is_attacked_by(f_sq, opp, occ_y) &&
                    !y.is_attacked_by(g_sq, opp, occ_y) &&
                    !y.is_c1_unreachable() && !y.violates_castling_stm()) {
                    if (cb(y, RetroMove{uint8_t(e_sq), uint8_t(g_sq), -1, 8, -1})) return true;
                }
            }
        }
        // O-O-O: king on c, rook on d
        if (mover_k == sq_of(2, hr)) {
            int r_idx = x.piece_idx_at(sq_of(3, hr));
            int a_sq = sq_of(0, hr), b_sq = sq_of(1, hr), c_sq = sq_of(2, hr), d_sq = sq_of(3, hr), e_sq = sq_of(4, hr);
            if (r_idx >= 0 && x.col[r_idx] == mover && x.pt[r_idx] == PT_R &&
                !((occ_x >> a_sq) & 1ULL) && !((occ_x >> b_sq) & 1ULL) && !((occ_x >> e_sq) & 1ULL) && !king_adj(e_sq, opp_k)) {
                SmallBoard y = x;
                y.stm = uint8_t(mover);
                if (mover == 0) y.wk = uint8_t(e_sq); else y.bk = uint8_t(e_sq);
                y.sq[r_idx] = uint8_t(a_sq);
                y.cr |= (mover == 0) ? CR_WQ : CR_BQ;
                uint64_t occ_y = y.occ();
                if (!y.king_in_check(opp, occ_y) &&
                    !y.is_attacked_by(e_sq, opp, occ_y) &&
                    !y.is_attacked_by(d_sq, opp, occ_y) &&
                    !y.is_attacked_by(c_sq, opp, occ_y) &&
                    !y.is_c1_unreachable() && !y.violates_castling_stm()) {
                    if (cb(y, RetroMove{uint8_t(e_sq), uint8_t(c_sq), -1, 8, -1})) return true;
                }
            }
        }
    }

    // 3. Mover's non-king pieces un-moves
    int kr_sq = (mover == 0) ? SQ_H1 : SQ_H8;
    int qr_sq = (mover == 0) ? SQ_A1 : SQ_A8;
    uint8_t k_bit = (mover == 0) ? CR_WK : CR_BK;
    uint8_t q_bit = (mover == 0) ? CR_WQ : CR_BQ;

    for (int i = 0; i < x.n_other; ++i) {
        if (x.col[i] != mover) continue;
        int xs = x.sq[i];
        int p = x.pt[i];
        // Skip unmoved castling rook!
        if (p == PT_R) {
            if ((x.cr & k_bit) && xs == kr_sq) continue;
            if ((x.cr & q_bit) && xs == qr_sq) continue;
        }
        int xf = file_of(xs), xr = rank_of(xs);

        if (p == PT_P) {
            int dir = (mover == 0) ? 1 : -1;
            int pr = xr - dir;
            if (pr >= 1 && pr <= 6) {
                int prev1 = sq_of(xf, pr);
                // 3a. Single quiet push
                if (!((occ_x >> prev1) & 1ULL)) {
                    SmallBoard y = x;
                    y.stm = uint8_t(mover);
                    y.sq[i] = uint8_t(prev1);
                    if (try_y(y, RetroMove{uint8_t(prev1), uint8_t(xs), -1, 3, -1})) return true;

                    // 3b. Double quiet push (rank 2->4 for W, rank 7->5 for B)
                    if ((mover == 0 && xr == 3) || (mover == 1 && xr == 4)) {
                        int prev2 = sq_of(xf, pr - dir);
                        if (!((occ_x >> prev2) & 1ULL)) {
                            // CRITICAL D1 CHECK: If double-push created a strictly legal EP capture in x,
                            // then x MUST have had ep_sq = prev1, contradicting x.ep_sq == -1!
                            if (!x.has_strict_ep_capture(prev1)) {
                                SmallBoard y2 = x;
                                y2.stm = uint8_t(mover);
                                y2.sq[i] = uint8_t(prev2);
                                if (try_y(y2, RetroMove{uint8_t(prev2), uint8_t(xs), -1, 3, -1})) return true;
                            }
                        }
                    }
                }
                // 3c. Diagonal pawn capture
                if (x.n_other < 8) {
                    for (int df : {-1, 1}) {
                        int pf = xf + df;
                        if (pf < 0 || pf > 7) continue;
                        int prevc = sq_of(pf, pr);
                        if ((occ_x >> prevc) & 1ULL) continue;
                        for (int ci = 0; ci < 5; ++ci) {
                            int cpt = CAP_ORDER[ci];
                            SmallBoard yc = x;
                            yc.stm = uint8_t(mover);
                            yc.sq[i] = uint8_t(prevc);
                            yc.sq[yc.n_other] = uint8_t(xs);
                            yc.pt[yc.n_other] = uint8_t(cpt);
                            yc.col[yc.n_other] = uint8_t(opp);
                            yc.n_other++;
                            if (try_y(yc, RetroMove{uint8_t(prevc), uint8_t(xs), -1, 4, int8_t(cpt)})) return true;
                        }
                    }
                    // 3d. En passant capture (W lands rank 6 [r=5], B lands rank 3 [r=2])
                    if ((mover == 0 && xr == 5) || (mover == 1 && xr == 2)) {
                        int cap_sq = sq_of(xf, pr);
                        int orig_sq = sq_of(xf, xr + dir);
                        if (!((occ_x >> cap_sq) & 1ULL) && !((occ_x >> orig_sq) & 1ULL)) {
                            for (int df : {-1, 1}) {
                                int pf = xf + df;
                                if (pf < 0 || pf > 7) continue;
                                int prevc = sq_of(pf, pr);
                                if ((occ_x >> prevc) & 1ULL) continue;
                                SmallBoard yep = x;
                                yep.stm = uint8_t(mover);
                                yep.ep_sq = int8_t(xs);
                                yep.sq[i] = uint8_t(prevc);
                                int ep_cap_i = int(yep.n_other);
                                if (ep_cap_i >= 8) continue;
                                yep.sq[ep_cap_i] = uint8_t(cap_sq);
                                yep.pt[ep_cap_i] = PT_P;
                                yep.col[ep_cap_i] = uint8_t(opp);
                                yep.n_other = uint8_t(ep_cap_i + 1);
                                uint64_t occ_yep = yep.occ();
                                if (yep.king_in_check(opp, occ_yep)) continue;
                                if (yep.is_c1_unreachable() || yep.violates_castling_stm()) continue;
                                // Pre-push check: unique predecessor z of yep must be statically legal + non-C1 + non-STM!
                                SmallBoard z = yep;
                                z.stm = uint8_t(opp);
                                z.ep_sq = -1;
                                z.sq[ep_cap_i] = uint8_t(orig_sq);
                                uint64_t occ_z = z.occ();
                                if (z.king_in_check(mover, occ_z)) continue;
                                if (z.is_c1_unreachable() || z.violates_castling_stm()) continue;
                                if (cb(yep, RetroMove{uint8_t(prevc), uint8_t(xs), -1, 5, PT_P})) return true;
                            }
                        }
                    }
                }
            }
        } else {
            // Non-pawn piece (Q, R, B, N): generate all empty origin squares reachable in reverse
            uint64_t origs = TBL.piece_attacks_bb(p, mover, xs, occ_x) & ~occ_x;
            // First try quiet moves (fast path for 4-man!), then captures
            uint64_t qm = origs;
            while (qm) {
                int prev = std::countr_zero(qm);
                qm &= qm - 1;
                SmallBoard y = x;
                y.stm = uint8_t(mover);
                y.sq[i] = uint8_t(prev);
                if (try_y(y, RetroMove{uint8_t(prev), uint8_t(xs), -1, 3, -1})) return true;
            }
            if (x.n_other < 8) {
                uint64_t cm = origs;
                while (cm) {
                    int prev = std::countr_zero(cm);
                    cm &= cm - 1;
                    for (int ci = 0; ci < 5; ++ci) {
                        int cpt = CAP_ORDER[ci];
                        if (cpt == PT_P && (xr == 0 || xr == 7)) continue;
                        SmallBoard yc = x;
                        yc.stm = uint8_t(mover);
                        yc.sq[i] = uint8_t(prev);
                        yc.sq[yc.n_other] = uint8_t(xs);
                        yc.pt[yc.n_other] = uint8_t(cpt);
                        yc.col[yc.n_other] = uint8_t(opp);
                        yc.n_other++;
                        if (try_y(yc, RetroMove{uint8_t(prev), uint8_t(xs), -1, 4, int8_t(cpt)})) return true;
                    }
                }
            }

            // Quiet & capture promotions onto promotion rank (r=7 for W, r=0 for B)
            int prom_r = (mover == 0) ? 7 : 0;
            if (xr == prom_r) {
                int pr = (mover == 0) ? 6 : 1;
                int prev_q = sq_of(xf, pr);
                if (!((occ_x >> prev_q) & 1ULL)) {
                    SmallBoard y = x;
                    y.stm = uint8_t(mover);
                    y.sq[i] = uint8_t(prev_q);
                    y.pt[i] = PT_P;
                    if (try_y(y, RetroMove{uint8_t(prev_q), uint8_t(xs), int8_t(p), 6, -1})) return true;
                }
                if (x.n_other < 8) {
                    for (int df : {-1, 1}) {
                        int pf = xf + df;
                        if (pf < 0 || pf > 7) continue;
                        int prev_c = sq_of(pf, pr);
                        if ((occ_x >> prev_c) & 1ULL) continue;
                        for (int ci = 0; ci < 4; ++ci) { // Q,R,B,N only (no P on rank 0/7)
                            int cpt = CAP_ORDER[ci];
                            SmallBoard yc = x;
                            yc.stm = uint8_t(mover);
                            yc.sq[i] = uint8_t(prev_c);
                            yc.pt[i] = PT_P;
                            yc.sq[yc.n_other] = uint8_t(xs);
                            yc.pt[yc.n_other] = uint8_t(cpt);
                            yc.col[yc.n_other] = uint8_t(opp);
                            yc.n_other++;
                            if (try_y(yc, RetroMove{uint8_t(prev_c), uint8_t(xs), int8_t(p), 7, int8_t(cpt)})) return true;
                        }
                    }
                }
            }
        }
    }
    return false;
}

// Recursive exact depth-d retro check (returns true iff there exists a valid d-ply backward chain)
static bool has_retro_depth(const SmallBoard &x, int depth) {
    if (depth <= 0) return true;
    return enumerate_1ply_preds(x, [&](const SmallBoard &y, const RetroMove &) -> bool {
        if (depth == 1) return true;
        return has_retro_depth(y, depth - 1);
    });
}

// Build SmallBoard from canonical NC (fam, slot)
static inline SmallBoard nc_to_board(int fam, uint32_t slot) {
    int wk = 0, bk = 0, s1 = 0, s2 = 0, stm = 0;
    decode_nc_canon(fam, slot, wk, bk, s1, s2, stm);
    const FamSpec &fs = FAMILIES[fam];
    SmallBoard b;
    b.wk = uint8_t(wk);
    b.bk = uint8_t(bk);
    b.stm = uint8_t(stm);
    b.cr = 0;
    b.ep_sq = -1;
    b.n_other = 2;
    b.sq[0] = uint8_t(s1);
    b.pt[0] = fs.pt1;
    b.col[0] = 0;
    b.sq[1] = uint8_t(s2);
    b.pt[1] = fs.pt2;
    b.col[1] = fs.is_k2 ? 0 : 1;
    return b;
}

static inline SmallBoard ep_to_board(uint32_t slot) {
    int wk, bk, wp, bp, ep_sq;
    decode_ep_canon(slot, wk, bk, wp, bp, ep_sq);
    SmallBoard b;
    b.wk = uint8_t(wk);
    b.bk = uint8_t(bk);
    b.stm = 0;
    b.cr = 0;
    b.ep_sq = int8_t(ep_sq);
    b.n_other = 2;
    b.sq[0] = uint8_t(wp); b.pt[0] = PT_P; b.col[0] = 0;
    b.sq[1] = uint8_t(bp); b.pt[1] = PT_P; b.col[1] = 1;
    return b;
}

} // namespace d14
