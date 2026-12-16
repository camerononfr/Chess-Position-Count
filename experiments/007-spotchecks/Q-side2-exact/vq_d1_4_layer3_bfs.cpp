// V-Q Clean-Room Mission B — Layer 3 (Independent Arch A BFS, Phi-only, 3,612 kk, NO L-R mirror)
// + Full Un-Reduced 5-Family Verification (KPvKP, KBPvK, KRRvK, KBNvK, KRvKP)
// + Layer 6 Stratified Move-Gen Exporter (100,000 random 4-man states).
//
// Built strictly from first principles without reading experiments/035-exact-4man-count/.
// Mandatory low priority: BELOW_NORMAL_PRIORITY_CLASS. Strictly <= 2 threads.

#include <windows.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <mutex>
#include <random>
#include <sstream>
#include <string>
#include <thread>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace {

constexpr uint64_t BB(int sq) { return 1ULL << sq; }
constexpr int VFLIP(int sq) { return sq ^ 56; } // r -> 7 - r
constexpr int HFLIP(int sq) { return sq ^ 7; }  // f -> 7 - f

// Piece types: 0=Q, 1=R, 2=B, 3=N, 4=P
enum PT : int { PT_Q = 0, PT_R = 1, PT_B = 2, PT_N = 3, PT_P = 4 };
constexpr char PT_UPPER[5] = {'Q', 'R', 'B', 'N', 'P'};
constexpr char PT_LOWER[5] = {'q', 'r', 'b', 'n', 'p'};

// Castling mask bits
constexpr uint8_t CR_WK = 1;
constexpr uint8_t CR_WQ = 2;
constexpr uint8_t CR_BK = 4;
constexpr uint8_t CR_BQ = 8;

// Precomputed O(1) bitboard attack tables
uint64_t KING_ATT[64];
uint64_t KNIGHT_ATT[64];
uint64_t PAWN_ATT_FROM[2][64]; // [attacker_color: 0=W,1=B][target_sq]: squares from which pawn attacks target_sq
// Rays: 0=E(+1), 1=N(+8), 2=NW(+7), 3=NE(+9) [positive -> ctzll]
//       4=W(-1), 5=S(-8), 6=SE(-7), 7=SW(-9) [negative -> 63 - clzll]
uint64_t RAY[8][64];

// All 3,612 non-adjacent (wk, bk) king pairs — NO L-R mirror reduction!
int16_t KK_ID[64][64];
uint8_t KK_WK[3612];
uint8_t KK_BK[3612];

// 14 ordered adjacent file pairs for KPvKP_EP: (pushed_file, cap_file)
uint8_t EP_PUSH_F[14];
uint8_t EP_CAP_F[14];
int8_t EP_PAIR_ID[8][8];

void init_tables() {
    const int nd[8][2] = {{-2,-1},{-2,1},{-1,-2},{-1,2},{1,-2},{1,2},{2,-1},{2,1}};
    const int rd[8][2] = {{1,0},{0,1},{-1,1},{1,1}, {-1,0},{0,-1},{1,-1},{-1,-1}};
    for (int sq = 0; sq < 64; ++sq) {
        int f = sq & 7, r = sq >> 3;
        uint64_t ka = 0, na = 0;
        for (int df = -1; df <= 1; ++df) {
            for (int dr = -1; dr <= 1; ++dr) {
                if (df == 0 && dr == 0) continue;
                int nf = f + df, nr = r + dr;
                if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) ka |= BB(nr * 8 + nf);
            }
        }
        KING_ATT[sq] = ka;
        for (auto &d : nd) {
            int nf = f + d[0], nr = r + d[1];
            if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) na |= BB(nr * 8 + nf);
        }
        KNIGHT_ATT[sq] = na;

        uint64_t wpa = 0, bpa = 0;
        if (r > 0) {
            if (f > 0) wpa |= BB((r - 1) * 8 + (f - 1));
            if (f < 7) wpa |= BB((r - 1) * 8 + (f + 1));
        }
        if (r < 7) {
            if (f > 0) bpa |= BB((r + 1) * 8 + (f - 1));
            if (f < 7) bpa |= BB((r + 1) * 8 + (f + 1));
        }
        PAWN_ATT_FROM[0][sq] = wpa;
        PAWN_ATT_FROM[1][sq] = bpa;

        for (int d = 0; d < 8; ++d) {
            uint64_t m = 0;
            int nf = f + rd[d][0], nr = r + rd[d][1];
            while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
                m |= BB(nr * 8 + nf);
                nf += rd[d][0];
                nr += rd[d][1];
            }
            RAY[d][sq] = m;
        }
    }

    int kid = 0;
    for (int wk = 0; wk < 64; ++wk) {
        for (int bk = 0; bk < 64; ++bk) {
            if (wk == bk || (KING_ATT[wk] & BB(bk))) {
                KK_ID[wk][bk] = -1;
            } else {
                KK_ID[wk][bk] = int16_t(kid);
                KK_WK[kid] = uint8_t(wk);
                KK_BK[kid] = uint8_t(bk);
                ++kid;
            }
        }
    }
    assert(kid == 3612);

    std::memset(EP_PAIR_ID, -1, sizeof(EP_PAIR_ID));
    int epid = 0;
    for (int bf = 0; bf < 8; ++bf) {
        for (int df : {-1, 1}) {
            int wf = bf + df;
            if (wf >= 0 && wf < 8) {
                EP_PUSH_F[epid] = uint8_t(bf);
                EP_CAP_F[epid] = uint8_t(wf);
                EP_PAIR_ID[bf][wf] = int8_t(epid);
                ++epid;
            }
        }
    }
    assert(epid == 14);
}

inline uint64_t rook_att(int sq, uint64_t occ) {
    uint64_t att = 0;
    uint64_t b;
    // Positive rays: 0 (+1), 1 (+8)
    b = RAY[0][sq] & occ; att |= RAY[0][sq] ^ (b ? RAY[0][__builtin_ctzll(b)] : 0ULL);
    b = RAY[1][sq] & occ; att |= RAY[1][sq] ^ (b ? RAY[1][__builtin_ctzll(b)] : 0ULL);
    // Negative rays: 4 (-1), 5 (-8)
    b = RAY[4][sq] & occ; att |= RAY[4][sq] ^ (b ? RAY[4][63 - __builtin_clzll(b)] : 0ULL);
    b = RAY[5][sq] & occ; att |= RAY[5][sq] ^ (b ? RAY[5][63 - __builtin_clzll(b)] : 0ULL);
    return att;
}

inline uint64_t bishop_att(int sq, uint64_t occ) {
    uint64_t att = 0;
    uint64_t b;
    // Positive rays: 2 (+7), 3 (+9)
    b = RAY[2][sq] & occ; att |= RAY[2][sq] ^ (b ? RAY[2][__builtin_ctzll(b)] : 0ULL);
    b = RAY[3][sq] & occ; att |= RAY[3][sq] ^ (b ? RAY[3][__builtin_ctzll(b)] : 0ULL);
    // Negative rays: 6 (-7), 7 (-9)
    b = RAY[6][sq] & occ; att |= RAY[6][sq] ^ (b ? RAY[6][63 - __builtin_clzll(b)] : 0ULL);
    b = RAY[7][sq] & occ; att |= RAY[7][sq] ^ (b ? RAY[7][63 - __builtin_clzll(b)] : 0ULL);
    return att;
}

inline uint64_t piece_att(int pt, int color, int sq, uint64_t occ) {
    switch (pt) {
        case PT_Q: return rook_att(sq, occ) | bishop_att(sq, occ);
        case PT_R: return rook_att(sq, occ);
        case PT_B: return bishop_att(sq, occ);
        case PT_N: return KNIGHT_ATT[sq];
        case PT_P: {
            // Squares attacked BY pawn of `color` at `sq`
            uint64_t a = 0;
            int f = sq & 7, r = sq >> 3;
            int nr = (color == 0) ? (r + 1) : (r - 1);
            if (nr >= 0 && nr < 8) {
                if (f > 0) a |= BB(nr * 8 + (f - 1));
                if (f < 7) a |= BB(nr * 8 + (f + 1));
            }
            return a;
        }
        default: return 0ULL;
    }
}

inline bool piece_attacks_sq(int pt, int color, int psq, int target, uint64_t occ) {
    switch (pt) {
        case PT_Q: return ((rook_att(psq, occ) | bishop_att(psq, occ)) & BB(target)) != 0;
        case PT_R: return (rook_att(psq, occ) & BB(target)) != 0;
        case PT_B: return (bishop_att(psq, occ) & BB(target)) != 0;
        case PT_N: return (KNIGHT_ATT[target] & BB(psq)) != 0;
        case PT_P: return (PAWN_ATT_FROM[color][target] & BB(psq)) != 0;
        default: return false;
    }
}

// Family descriptor for the 30 undirected 4-man families (canonical White-side orientation)
// Also supports inverted Black-side orientation for un-reduced 5-family verification!
struct FamDef {
    int id;
    std::string name;
    bool is_k2;   // true: K + p1 + p2 vs K; false: K + p1 vs K + p2
    int p1, p2;   // PT_Q..PT_P
    bool like;    // is_k2 && p1 == p2
    bool sym;     // !is_k2 && p1 == p2
    int level;    // number of pawns: 0, 1, 2
    uint32_t num_p;
};

std::vector<FamDef> FAMS;
int FAM_ID_K2[5][5];
int FAM_ID_K11[5][5];

void init_families() {
    FAMS.clear();
    std::memset(FAM_ID_K2, -1, sizeof(FAM_ID_K2));
    std::memset(FAM_ID_K11, -1, sizeof(FAM_ID_K11));
    int id = 0;
    for (int i = 0; i < 5; ++i) {
        for (int j = i; j < 5; ++j) {
            FamDef fd;
            fd.id = id;
            fd.name = std::string("K") + PT_UPPER[i] + PT_UPPER[j] + "vK";
            fd.is_k2 = true;
            fd.p1 = i; fd.p2 = j;
            fd.like = (i == j);
            fd.sym = false;
            fd.level = (i == PT_P) + (j == PT_P);
            if (fd.like && i == PT_P) fd.num_p = 1128;      // C(48,2)
            else if (fd.like) fd.num_p = 2016;              // C(64,2)
            else if (fd.level == 1) fd.num_p = 3072;        // 64 * 48 (p1 non-pawn, p2 pawn)
            else fd.num_p = 4096;                           // 64 * 64
            FAMS.push_back(fd);
            FAM_ID_K2[i][j] = FAM_ID_K2[j][i] = id;
            ++id;
        }
    }
    for (int i = 0; i < 5; ++i) {
        for (int j = i; j < 5; ++j) {
            FamDef fd;
            fd.id = id;
            fd.name = std::string("K") + PT_UPPER[i] + "vK" + PT_UPPER[j];
            fd.is_k2 = false;
            fd.p1 = i; fd.p2 = j;
            fd.like = false;
            fd.sym = (i == j);
            fd.level = (i == PT_P) + (j == PT_P);
            if (fd.level == 2) fd.num_p = 2304;             // 48 * 48
            else if (fd.level == 1) fd.num_p = 3072;        // 64 * 48 (p1 non-pawn, p2 pawn)
            else fd.num_p = 4096;
            FAMS.push_back(fd);
            FAM_ID_K11[i][j] = id;
            ++id;
        }
    }
    assert(FAMS.size() == 30);
}

// Flat index encode/decode within a family (Arch A: 3,612 kk, BOTH stm)
// Note: when inverted_dir == false (normal canonical White orientation):
//   - is_k2: White has (p1 at s1, p2 at s2). If like, s1 < s2.
//   - !is_k2: White has p1 at s1, Black has p2 at s2.
// When inverted_dir == true (for un-reduced Black-direction check of asymmetric families):
//   - is_k2: Black has (p1 at s1, p2 at s2).
//   - !is_k2: Black has p1 at s1, White has p2 at s2.
inline uint32_t encode_nc(const FamDef &fd, int wk, int bk, int s1, int s2, int stm) {
    int kk = KK_ID[wk][bk];
    assert(kk >= 0);
    uint32_t pid = 0;
    if (fd.like) {
        if (s1 > s2) std::swap(s1, s2);
        if (fd.p1 == PT_P) {
            int a = s1 - 8, b = s2 - 8;
            pid = uint32_t(b * (b - 1) / 2 + a);
        } else {
            pid = uint32_t(s2 * (s2 - 1) / 2 + s1);
        }
    } else if (fd.level == 2) {
        // KPvKP
        pid = uint32_t((s1 - 8) * 48 + (s2 - 8));
    } else if (fd.level == 1) {
        // p1 is non-pawn (0..63), p2 is pawn (8..55)
        assert(fd.p1 != PT_P && fd.p2 == PT_P);
        pid = uint32_t(s1 * 48 + (s2 - 8));
    } else {
        pid = uint32_t(s1 * 64 + s2);
    }
    return ((uint32_t(kk) * fd.num_p + pid) << 1) | uint32_t(stm);
}

// Triangular inverse lookup for C(64,2)=2016 and C(48,2)=1128
uint8_t TRI64_A[2016], TRI64_B[2016];
uint8_t TRI48_A[1128], TRI48_B[1128];

void init_tri() {
    int k = 0;
    for (int b = 1; b < 64; ++b)
        for (int a = 0; a < b; ++a) { TRI64_A[k] = uint8_t(a); TRI64_B[k] = uint8_t(b); ++k; }
    assert(k == 2016);
    k = 0;
    for (int b = 1; b < 48; ++b)
        for (int a = 0; a < b; ++a) { TRI48_A[k] = uint8_t(a + 8); TRI48_B[k] = uint8_t(b + 8); ++k; }
    assert(k == 1128);
}

inline void decode_nc(const FamDef &fd, uint32_t idx, int &wk, int &bk, int &s1, int &s2, int &stm) {
    stm = int(idx & 1u);
    uint32_t t = idx >> 1;
    uint32_t pid = t % fd.num_p;
    uint32_t kk = t / fd.num_p;
    wk = KK_WK[kk];
    bk = KK_BK[kk];
    if (fd.like) {
        if (fd.p1 == PT_P) { s1 = TRI48_A[pid]; s2 = TRI48_B[pid]; }
        else { s1 = TRI64_A[pid]; s2 = TRI64_B[pid]; }
    } else if (fd.level == 2) {
        s1 = int(pid / 48) + 8;
        s2 = int(pid % 48) + 8;
    } else if (fd.level == 1) {
        s1 = int(pid / 48);
        s2 = int(pid % 48) + 8;
    } else {
        s1 = int(pid >> 6);
        s2 = int(pid & 63);
    }
}

// KPvKP_EP flat encoding (ZERO symmetry reduction: 3,612 kk * 14 pairs * 2 stm = 101,136 slots)
// For stm=0 (WTM): bP pushed to (bf,4), wP at (wf,4), ep_sq=(bf,5)
// For stm=1 (BTM): wP pushed to (bf,3), bP at (wf,3), ep_sq=(bf,2)
constexpr uint32_t EP_SLOTS = 3612u * 14u * 2u;

inline uint32_t encode_ep(int wk, int bk, int pushed_f, int cap_f, int stm) {
    int kk = KK_ID[wk][bk];
    int ep_id = EP_PAIR_ID[pushed_f][cap_f];
    assert(kk >= 0 && ep_id >= 0);
    return ((uint32_t(kk) * 14u + uint32_t(ep_id)) << 1) | uint32_t(stm);
}

inline void decode_ep(uint32_t idx, int &wk, int &bk, int &wp, int &bp, int &ep_sq, int &stm) {
    stm = int(idx & 1u);
    uint32_t t = idx >> 1;
    uint32_t ep_id = t % 14u;
    uint32_t kk = t / 14u;
    wk = KK_WK[kk];
    bk = KK_BK[kk];
    int pf = EP_PUSH_F[ep_id];
    int cf = EP_CAP_F[ep_id];
    if (stm == 0) {
        bp = 4 * 8 + pf;
        wp = 4 * 8 + cf;
        ep_sq = 5 * 8 + pf;
    } else {
        wp = 3 * 8 + pf;
        bp = 3 * 8 + cf;
        ep_sq = 2 * 8 + pf;
    }
}

// Generic 4-man position struct for FEN parsing / formatting / castling / movegen
struct Pos4 {
    int wk = -1, bk = -1;
    int pt[2] = {-1, -1};
    int col[2] = {0, 0};
    int sq[2] = {-1, -1};
    int stm = 0; // 0=w, 1=b
    uint8_t cr = 0;
    int ep = -1; // -1 or 0..63
};

std::string sq_str(int sq) {
    std::string s(2, ' ');
    s[0] = char('a' + (sq & 7));
    s[1] = char('1' + (sq >> 3));
    return s;
}

std::string pos4_to_fen4(const Pos4 &p) {
    char grid[64];
    std::memset(grid, 0, 64);
    grid[p.wk] = 'K';
    grid[p.bk] = 'k';
    for (int i = 0; i < 2; ++i) {
        grid[p.sq[i]] = (p.col[i] == 0) ? PT_UPPER[p.pt[i]] : PT_LOWER[p.pt[i]];
    }
    std::string s;
    for (int r = 7; r >= 0; --r) {
        int emp = 0;
        for (int f = 0; f < 8; ++f) {
            char c = grid[r * 8 + f];
            if (!c) ++emp;
            else {
                if (emp) { s.push_back(char('0' + emp)); emp = 0; }
                s.push_back(c);
            }
        }
        if (emp) s.push_back(char('0' + emp));
        if (r > 0) s.push_back('/');
    }
    s.push_back(' ');
    s.push_back(p.stm == 0 ? 'w' : 'b');
    s.push_back(' ');
    std::string cs;
    if (p.cr & CR_WK) cs.push_back('K');
    if (p.cr & CR_WQ) cs.push_back('Q');
    if (p.cr & CR_BK) cs.push_back('k');
    if (p.cr & CR_BQ) cs.push_back('q');
    s += (cs.empty() ? "-" : cs);
    s.push_back(' ');
    s += (p.ep < 0 ? "-" : sq_str(p.ep));
    return s;
}

bool parse_fen4_pos4(const std::string &fen, Pos4 &out, int &n_men) {
    std::istringstream iss(fen);
    std::string placement, stm_s, cr_s, ep_s;
    if (!(iss >> placement >> stm_s >> cr_s >> ep_s)) return false;
    out = Pos4{};
    int r = 7, f = 0;
    int extras = 0;
    n_men = 0;
    for (char c : placement) {
        if (c == '/') { --r; f = 0; continue; }
        if (c >= '1' && c <= '8') { f += (c - '0'); continue; }
        int sq = r * 8 + f;
        ++f;
        ++n_men;
        if (c == 'K') out.wk = sq;
        else if (c == 'k') out.bk = sq;
        else {
            if (extras < 2) {
                int col = (c >= 'a' && c <= 'z') ? 1 : 0;
                char u = (col == 1) ? char(c - 'a' + 'A') : c;
                int pt = -1;
                if (u == 'Q') pt = PT_Q;
                else if (u == 'R') pt = PT_R;
                else if (u == 'B') pt = PT_B;
                else if (u == 'N') pt = PT_N;
                else if (u == 'P') pt = PT_P;
                else return false;
                out.pt[extras] = pt;
                out.col[extras] = col;
                out.sq[extras] = sq;
            }
            ++extras;
        }
    }
    if (out.wk < 0 || out.bk < 0) return false;
    out.stm = (stm_s == "w") ? 0 : 1;
    out.cr = 0;
    if (cr_s != "-") {
        for (char c : cr_s) {
            if (c == 'K') out.cr |= CR_WK;
            else if (c == 'Q') out.cr |= CR_WQ;
            else if (c == 'k') out.cr |= CR_BK;
            else if (c == 'q') out.cr |= CR_BQ;
        }
    }
    if (ep_s == "-") out.ep = -1;
    else out.ep = (ep_s[1] - '1') * 8 + (ep_s[0] - 'a');
    return true;
}

// Apply Phi (colour swap + vertical flip) to Pos4
Pos4 apply_phi(const Pos4 &p) {
    Pos4 q;
    q.wk = VFLIP(p.bk);
    q.bk = VFLIP(p.wk);
    for (int i = 0; i < 2; ++i) {
        q.pt[i] = p.pt[i];
        q.col[i] = p.col[i] ^ 1;
        q.sq[i] = VFLIP(p.sq[i]);
    }
    q.stm = p.stm ^ 1;
    q.cr = 0;
    if (p.cr & CR_WK) q.cr |= CR_BK;
    if (p.cr & CR_WQ) q.cr |= CR_BQ;
    if (p.cr & CR_BK) q.cr |= CR_WK;
    if (p.cr & CR_BQ) q.cr |= CR_WQ;
    q.ep = (p.ep < 0) ? -1 : VFLIP(p.ep);
    return q;
}

// Canonicalize a no-castling, no-EP Pos4 into Arch A (Phi-only, NO L-R mirror!)
// Returns (fam_id, flat_idx). Also works with allow_phi=false for un-reduced checks (returns inverted_dir).
struct NcTarget {
    int fam_id;
    uint32_t idx;
    bool inverted_dir; // true if Black held canonical side before Phi
};

NcTarget map_pos4_to_nc(const Pos4 &p_in, bool use_phi) {
    assert(p_in.cr == 0 && p_in.ep < 0);
    int c0 = p_in.col[0], c1 = p_in.col[1];
    if (c0 == c1) {
        // K+2 vs K
        bool is_black_side = (c0 == 1);
        Pos4 p = (is_black_side && use_phi) ? apply_phi(p_in) : p_in;
        int pt0 = p.pt[0], s0 = p.sq[0];
        int pt1 = p.pt[1], s1 = p.sq[1];
        if (pt0 > pt1 || (pt0 == pt1 && s0 > s1)) {
            std::swap(pt0, pt1);
            std::swap(s0, s1);
        }
        int fid = FAM_ID_K2[pt0][pt1];
        uint32_t idx = encode_nc(FAMS[fid], p.wk, p.bk, s0, s1, p.stm);
        return {fid, idx, is_black_side};
    } else {
        // K+1 vs K+1
        int w_i = (c0 == 0) ? 0 : 1;
        int b_i = w_i ^ 1;
        int wpt = p_in.pt[w_i], wsq = p_in.sq[w_i];
        int bpt = p_in.pt[b_i], bsq = p_in.sq[b_i];
        if (wpt <= bpt) {
            int fid = FAM_ID_K11[wpt][bpt];
            uint32_t idx = encode_nc(FAMS[fid], p_in.wk, p_in.bk, wsq, bsq, p_in.stm);
            return {fid, idx, false};
        } else {
            if (use_phi) {
                Pos4 q = apply_phi(p_in);
                int fid = FAM_ID_K11[bpt][wpt];
                // After phi, White has bpt at VFLIP(bsq), Black has wpt at VFLIP(wsq)
                uint32_t idx = encode_nc(FAMS[fid], q.wk, q.bk, VFLIP(bsq), VFLIP(wsq), q.stm);
                return {fid, idx, true};
            } else {
                int fid = FAM_ID_K11[bpt][wpt];
                // Inverted direction: Black holds p1 (=bpt), White holds p2 (=wpt)
                uint32_t idx = encode_nc(FAMS[fid], p_in.wk, p_in.bk, bsq, wsq, p_in.stm);
                return {fid, idx, true};
            }
        }
    }
}

// Check static legality of a no-castling 4-man board (given explicit pieces & colours)
inline bool is_static_valid_nc(int wk, int bk, int pt1, int col1, int s1, int pt2, int col2, int s2, int stm) {
    if (wk == bk || (KING_ATT[wk] & BB(bk))) return false;
    if (s1 == wk || s1 == bk || s2 == wk || s2 == bk || s1 == s2) return false;
    if (pt1 == PT_P && (s1 < 8 || s1 >= 56)) return false;
    if (pt2 == PT_P && (s2 < 8 || s2 >= 56)) return false;
    uint64_t occ = BB(wk) | BB(bk) | BB(s1) | BB(s2);
    if (stm == 0) {
        // Black king cannot be attacked by White pieces
        if (col1 == 0 && piece_attacks_sq(pt1, 0, s1, bk, occ)) return false;
        if (col2 == 0 && piece_attacks_sq(pt2, 0, s2, bk, occ)) return false;
    } else {
        // White king cannot be attacked by Black pieces
        if (col1 == 1 && piece_attacks_sq(pt1, 1, s1, wk, occ)) return false;
        if (col2 == 1 && piece_attacks_sq(pt2, 1, s2, wk, occ)) return false;
    }
    return true;
}

inline bool is_static_valid_ep(int wk, int bk, int wp, int bp, int ep_sq, int stm) {
    if (wk == bk || (KING_ATT[wk] & BB(bk))) return false;
    if (wk == wp || wk == bp || bk == wp || bk == bp || wp == bp) return false;
    int orig_sq = (stm == 0) ? (ep_sq + 8) : (ep_sq - 8);
    if (wk == ep_sq || bk == ep_sq || wk == orig_sq || bk == orig_sq) return false;
    // Non-mover king not attacked by mover's pawn (only possible piece of mover is its pawn)
    if (stm == 0) {
        if (PAWN_ATT_FROM[0][bk] & BB(wp)) return false;
    } else {
        if (PAWN_ATT_FROM[1][wk] & BB(bp)) return false;
    }
    return true;
}

// =========================================================================
// STAGE 1: FULL UN-REDUCED CASTLING BFS (ALL 15 MASKS, BOTH COLOURS)
// =========================================================================
// Represent any 4-man castling state uniquely as a 64-bit key:
// bits: [0..5] wk, [6..11] bk, [12..17] s0, [18..20] pt0, [21] col0,
//       [22..27] s1, [28..30] pt1, [31] col1, [32..35] cr, [36] stm
// Canonicalize (piece0, piece1) order by (col, pt, sq) so key is 100% bijective!
inline uint64_t pack_pos4_key(const Pos4 &p_in) {
    int i0 = 0, i1 = 1;
    auto tup = [&](int i) { return (p_in.col[i] << 10) | (p_in.pt[i] << 6) | p_in.sq[i]; };
    if (tup(i0) > tup(i1)) std::swap(i0, i1);
    uint64_t k = 0;
    k |= uint64_t(p_in.wk);
    k |= uint64_t(p_in.bk) << 6;
    k |= uint64_t(p_in.sq[i0]) << 12;
    k |= uint64_t(p_in.pt[i0]) << 18;
    k |= uint64_t(p_in.col[i0]) << 21;
    k |= uint64_t(p_in.sq[i1]) << 22;
    k |= uint64_t(p_in.pt[i1]) << 28;
    k |= uint64_t(p_in.col[i1]) << 31;
    k |= uint64_t(p_in.cr) << 32;
    k |= uint64_t(p_in.stm) << 36;
    return k;
}

inline Pos4 unpack_pos4_key(uint64_t k) {
    Pos4 p;
    p.wk = int(k & 63);
    p.bk = int((k >> 6) & 63);
    p.sq[0] = int((k >> 12) & 63);
    p.pt[0] = int((k >> 18) & 7);
    p.col[0] = int((k >> 21) & 1);
    p.sq[1] = int((k >> 22) & 63);
    p.pt[1] = int((k >> 28) & 7);
    p.col[1] = int((k >> 31) & 1);
    p.cr = uint8_t((k >> 32) & 15);
    p.stm = int((k >> 36) & 1);
    p.ep = -1;
    return p;
}

// 5-man castling state for KRR+Q vs K (KQ/kq) and KR+Q vs KY (K/Q/k/q):
// Fixed: owner K (e1/e8) + owner fixed R(s) (h1/a1/h8/a8), PLUS mobile owner Q + opp K + (optional 5th piece Y for KR+Q vs KY)
struct Pos5C {
    int wk, bk;
    int n_extra; // 3 non-king pieces total!
    int pt[3];
    int col[3];
    int sq[3];
    uint8_t cr;
    int stm;
};

bool parse_fen4_pos5c(const std::string &fen, Pos5C &out) {
    std::istringstream iss(fen);
    std::string placement, stm_s, cr_s, ep_s;
    if (!(iss >> placement >> stm_s >> cr_s >> ep_s)) return false;
    out = Pos5C{};
    out.wk = out.bk = -1;
    out.n_extra = 0;
    int r = 7, f = 0;
    for (char c : placement) {
        if (c == '/') { --r; f = 0; continue; }
        if (c >= '1' && c <= '8') { f += (c - '0'); continue; }
        int sq = r * 8 + f; ++f;
        if (c == 'K') out.wk = sq;
        else if (c == 'k') out.bk = sq;
        else {
            if (out.n_extra >= 3) return false;
            int col = (c >= 'a' && c <= 'z') ? 1 : 0;
            char u = (col == 1) ? char(c - 'a' + 'A') : c;
            int pt = (u=='Q')?PT_Q:(u=='R')?PT_R:(u=='B')?PT_B:(u=='N')?PT_N:(u=='P')?PT_P:-1;
            if (pt < 0) return false;
            out.pt[out.n_extra] = pt;
            out.col[out.n_extra] = col;
            out.sq[out.n_extra] = sq;
            ++out.n_extra;
        }
    }
    if (out.wk < 0 || out.bk < 0 || out.n_extra != 3) return false;
    out.stm = (stm_s == "w") ? 0 : 1;
    out.cr = 0;
    if (cr_s != "-") {
        for (char c : cr_s) {
            if (c == 'K') out.cr |= CR_WK;
            else if (c == 'Q') out.cr |= CR_WQ;
            else if (c == 'k') out.cr |= CR_BK;
            else if (c == 'q') out.cr |= CR_BQ;
        }
    }
    return true;
}

inline uint64_t pack_pos5c_key(const Pos5C &p) {
    // Sort the 3 extra pieces by (col, pt, sq)
    int idx[3] = {0, 1, 2};
    auto tup = [&](int i) { return (p.col[i] << 10) | (p.pt[i] << 6) | p.sq[i]; };
    if (tup(idx[0]) > tup(idx[1])) std::swap(idx[0], idx[1]);
    if (tup(idx[1]) > tup(idx[2])) std::swap(idx[1], idx[2]);
    if (tup(idx[0]) > tup(idx[1])) std::swap(idx[0], idx[1]);
    // Pack into 64 bits: wk(6) bk(6) p0(10) p1(10) p2(10) cr(4) stm(1) = 47 bits!
    // Wait: (col(1), pt(3), sq(6)) = 10 bits each! 6+6+30+4+1 = 47 bits! Fits cleanly in uint64_t!
    uint64_t k = uint64_t(p.wk) | (uint64_t(p.bk) << 6);
    for (int j = 0; j < 3; ++j) {
        int i = idx[j];
        uint64_t code = uint64_t((p.col[i] << 9) | (p.pt[i] << 6) | p.sq[i]);
        k |= code << (12 + 10 * j);
    }
    k |= uint64_t(p.cr) << 42;
    k |= uint64_t(p.stm) << 46;
    return k;
}

inline bool is_in_check_pos5c(const Pos5C &p, int color) {
    int ksq = (color == 0) ? p.wk : p.bk;
    int opp_k = (color == 0) ? p.bk : p.wk;
    if (KING_ATT[ksq] & BB(opp_k)) return true;
    uint64_t occ = BB(p.wk) | BB(p.bk) | BB(p.sq[0]) | BB(p.sq[1]) | BB(p.sq[2]);
    for (int i = 0; i < 3; ++i) {
        if (p.col[i] != color && piece_attacks_sq(p.pt[i], p.col[i], p.sq[i], ksq, occ))
            return true;
    }
    return false;
}

inline bool is_in_check_pos4(const Pos4 &p, int color) {
    int ksq = (color == 0) ? p.wk : p.bk;
    int opp_k = (color == 0) ? p.bk : p.wk;
    if (KING_ATT[ksq] & BB(opp_k)) return true;
    uint64_t occ = BB(p.wk) | BB(p.bk) | BB(p.sq[0]) | BB(p.sq[1]);
    for (int i = 0; i < 2; ++i) {
        if (p.col[i] != color && piece_attacks_sq(p.pt[i], p.col[i], p.sq[i], ksq, occ))
            return true;
    }
    return false;
}

inline bool sq_attacked_pos4(const Pos4 &p, int target, int att_col) {
    int att_k = (att_col == 0) ? p.wk : p.bk;
    if (KING_ATT[target] & BB(att_k)) return true;
    uint64_t occ = BB(p.wk) | BB(p.bk) | BB(p.sq[0]) | BB(p.sq[1]);
    for (int i = 0; i < 2; ++i) {
        if (p.col[i] == att_col && piece_attacks_sq(p.pt[i], att_col, p.sq[i], target, occ))
            return true;
    }
    return false;
}

// Run 5-man castling-preserving BFS from verified 5-man castling seeds!
// Rules: keep ALL castling rights of `seed.cr` intact (so owner K and castling R(s) do not move).
// Follow all quiet 5-man moves (including quiet promotions of Y=P!) staying in same cr,
// AND record every legal capture (including capture-promotions bP x wQ = {Q,R,B,N}!) that preserves `seed.cr`
// and lands in a 4-man castling state!
void run_5man_castling_bfs(
    const std::vector<Pos5C> &seeds5,
    std::unordered_set<uint64_t> &reached_4c
) {
    std::unordered_set<uint64_t> vis5;
    vis5.reserve(1 << 21);
    std::vector<Pos5C> q;
    q.reserve(1 << 20);

    for (const auto &s : seeds5) {
        uint64_t k = pack_pos5c_key(s);
        if (vis5.insert(k).second) q.push_back(s);
    }

    size_t head = 0;
    while (head < q.size()) {
        Pos5C cur = q[head++];
        int us = cur.stm;
        int them = us ^ 1;
        uint8_t cr = cur.cr;
        uint64_t occ = BB(cur.wk) | BB(cur.bk) | BB(cur.sq[0]) | BB(cur.sq[1]) | BB(cur.sq[2]);
        uint64_t own_occ = BB(us == 0 ? cur.wk : cur.bk);
        uint64_t opp_occ = BB(them == 0 ? cur.wk : cur.bk);
        for (int i = 0; i < 3; ++i) {
            if (cur.col[i] == us) own_occ |= BB(cur.sq[i]);
            else opp_occ |= BB(cur.sq[i]);
        }

        // Helper: test if moving piece from->to loses any bit of `cr`
        auto preserves_cr = [&](int from, int to) -> bool {
            if ((cr & CR_WK) && (from == 4 || from == 7 || to == 7)) return false;
            if ((cr & CR_WQ) && (from == 4 || from == 0 || to == 0)) return false;
            if ((cr & CR_BK) && (from == 60 || from == 63 || to == 63)) return false;
            if ((cr & CR_BQ) && (from == 60 || from == 56 || to == 56)) return false;
            return true;
        };

        auto emit_quiet5 = [&](const Pos5C &nxt) {
            if (!is_in_check_pos5c(nxt, us)) {
                uint64_t nk = pack_pos5c_key(nxt);
                if (vis5.insert(nk).second) q.push_back(nxt);
            }
        };

        auto emit_cap4 = [&](const Pos4 &nxt) {
            if (!is_in_check_pos4(nxt, us)) {
                reached_4c.insert(pack_pos4_key(nxt));
            }
        };

        // 1. King moves (only if king isn't locked by cr!)
        int ksq = (us == 0) ? cur.wk : cur.bk;
        int opp_k = (us == 0) ? cur.bk : cur.wk;
        bool k_locked = (us == 0) ? ((cr & (CR_WK | CR_WQ)) != 0) : ((cr & (CR_BK | CR_BQ)) != 0);
        if (!k_locked) {
            uint64_t dsts = KING_ATT[ksq] & ~own_occ & ~KING_ATT[opp_k] & ~BB(opp_k);
            while (dsts) {
                int to = __builtin_ctzll(dsts);
                dsts &= dsts - 1;
                if (!preserves_cr(ksq, to)) continue;
                if (opp_occ & BB(to)) {
                    // Capture into 4-man castling!
                    Pos4 n4;
                    n4.wk = (us == 0) ? to : cur.wk;
                    n4.bk = (us == 1) ? to : cur.bk;
                    int e = 0;
                    for (int i = 0; i < 3; ++i) {
                        if (cur.sq[i] == to) continue;
                        n4.pt[e] = cur.pt[i]; n4.col[e] = cur.col[i]; n4.sq[e] = cur.sq[i];
                        ++e;
                    }
                    assert(e == 2);
                    n4.cr = cr; n4.stm = them; n4.ep = -1;
                    emit_cap4(n4);
                } else {
                    Pos5C n5 = cur;
                    if (us == 0) n5.wk = to; else n5.bk = to;
                    n5.stm = them;
                    emit_quiet5(n5);
                }
            }
        }

        // 2. Extra pieces of `us`
        for (int i = 0; i < 3; ++i) {
            if (cur.col[i] != us) continue;
            int from = cur.sq[i];
            int pt = cur.pt[i];
            // Locked castling rook cannot move
            if (!preserves_cr(from, -1)) continue;

            if (pt == PT_P) {
                int dir = (us == 0) ? 8 : -8;
                int prom_r = (us == 0) ? 7 : 0;
                int home_r = (us == 0) ? 1 : 6;
                int to1 = from + dir;
                if (to1 >= 0 && to1 < 64 && !(occ & BB(to1)) && preserves_cr(from, to1)) {
                    if ((to1 >> 3) != prom_r) {
                        // Skip 5-man quiet promotions (pawnless castling families already have direct 4-man/5-man seeds);
                        // capture-promotions into 4-man castling (W6) are still emitted below!
                        Pos5C n5 = cur; n5.sq[i] = to1; n5.stm = them;
                        emit_quiet5(n5);
                        if ((from >> 3) == home_r) {
                            int to2 = to1 + dir;
                            if (!(occ & BB(to2)) && preserves_cr(from, to2)) {
                                Pos5C n5b = cur; n5b.sq[i] = to2; n5b.stm = them;
                                emit_quiet5(n5b);
                            }
                        }
                    }
                }
                // Pawn captures (including capture-promotions -> W6!)
                uint64_t caps = piece_att(PT_P, us, from, occ) & opp_occ & ~BB(opp_k);
                while (caps) {
                    int to = __builtin_ctzll(caps);
                    caps &= caps - 1;
                    if (!preserves_cr(from, to)) continue;
                    auto build_cap4 = [&](int new_pt) {
                        Pos4 n4;
                        n4.wk = cur.wk; n4.bk = cur.bk;
                        int e = 0;
                        for (int j = 0; j < 3; ++j) {
                            if (cur.sq[j] == to) continue;
                            if (j == i) { n4.pt[e] = new_pt; n4.col[e] = us; n4.sq[e] = to; }
                            else { n4.pt[e] = cur.pt[j]; n4.col[e] = cur.col[j]; n4.sq[e] = cur.sq[j]; }
                            ++e;
                        }
                        assert(e == 2);
                        n4.cr = cr; n4.stm = them; n4.ep = -1;
                        emit_cap4(n4);
                    };
                    if ((to >> 3) == prom_r) {
                        for (int pr : {PT_Q, PT_R, PT_B, PT_N}) build_cap4(pr);
                    } else {
                        build_cap4(PT_P);
                    }
                }
            } else {
                uint64_t dsts = piece_att(pt, us, from, occ) & ~own_occ & ~BB(opp_k);
                while (dsts) {
                    int to = __builtin_ctzll(dsts);
                    dsts &= dsts - 1;
                    if (!preserves_cr(from, to)) continue;
                    if (opp_occ & BB(to)) {
                        Pos4 n4;
                        n4.wk = cur.wk; n4.bk = cur.bk;
                        int e = 0;
                        for (int j = 0; j < 3; ++j) {
                            if (cur.sq[j] == to) continue;
                            if (j == i) { n4.pt[e] = pt; n4.col[e] = us; n4.sq[e] = to; }
                            else { n4.pt[e] = cur.pt[j]; n4.col[e] = cur.col[j]; n4.sq[e] = cur.sq[j]; }
                            ++e;
                        }
                        assert(e == 2);
                        n4.cr = cr; n4.stm = them; n4.ep = -1;
                        emit_cap4(n4);
                    } else {
                        Pos5C n5 = cur;
                        n5.sq[i] = to;
                        n5.stm = them;
                        emit_quiet5(n5);
                    }
                }
            }
        }
    }
    std::printf("[Stage 1] 5-man castling BFS visited %zu 5-man states -> seeded %zu 4-man castling states\n",
                vis5.size(), reached_4c.size());
}

// Run full un-reduced 4-man castling BFS across all 15 non-empty masks, emitting castling-loss landings into NC!
void run_4man_castling_bfs(
    std::unordered_set<uint64_t> &reached_4c,
    std::vector<Pos4> &nc_landings_from_castling
) {
    std::vector<uint64_t> q(reached_4c.begin(), reached_4c.end());
    size_t head = 0;

    auto push_next = [&](const Pos4 &nxt, int mover_us) {
        if (is_in_check_pos4(nxt, mover_us)) return;
        if (nxt.cr == 0) {
            nc_landings_from_castling.push_back(nxt);
        } else {
            uint64_t nk = pack_pos4_key(nxt);
            if (reached_4c.insert(nk).second) q.push_back(nk);
        }
    };

    while (head < q.size()) {
        Pos4 cur = unpack_pos4_key(q[head++]);
        int us = cur.stm;
        int them = us ^ 1;
        uint64_t occ = BB(cur.wk) | BB(cur.bk) | BB(cur.sq[0]) | BB(cur.sq[1]);
        int ksq = (us == 0) ? cur.wk : cur.bk;
        int opp_k = (us == 0) ? cur.bk : cur.wk;

        // 1. King quiet moves (non-capturing)
        uint64_t kdsts = KING_ATT[ksq] & ~occ & ~KING_ATT[opp_k];
        while (kdsts) {
            int to = __builtin_ctzll(kdsts);
            kdsts &= kdsts - 1;
            Pos4 nxt = cur;
            if (us == 0) { nxt.wk = to; nxt.cr &= uint8_t(~(CR_WK | CR_WQ)); }
            else { nxt.bk = to; nxt.cr &= uint8_t(~(CR_BK | CR_BQ)); }
            nxt.stm = them;
            push_next(nxt, us);
        }

        // 2. Castling moves O-O / O-O-O (checking transit occupancy AND attacks by BOTH opp_k and enemy piece!)
        if (us == 0) {
            if ((cur.cr & CR_WK) && !(occ & (BB(5) | BB(6))) &&
                !sq_attacked_pos4(cur, 4, 1) && !sq_attacked_pos4(cur, 5, 1) && !sq_attacked_pos4(cur, 6, 1)) {
                Pos4 nxt = cur;
                nxt.wk = 6;
                for (int i = 0; i < 2; ++i) if (nxt.col[i] == 0 && nxt.pt[i] == PT_R && nxt.sq[i] == 7) { nxt.sq[i] = 5; break; }
                nxt.cr &= uint8_t(~(CR_WK | CR_WQ));
                nxt.stm = 1;
                push_next(nxt, 0);
            }
            if ((cur.cr & CR_WQ) && !(occ & (BB(1) | BB(2) | BB(3))) &&
                !sq_attacked_pos4(cur, 4, 1) && !sq_attacked_pos4(cur, 3, 1) && !sq_attacked_pos4(cur, 2, 1)) {
                Pos4 nxt = cur;
                nxt.wk = 2;
                for (int i = 0; i < 2; ++i) if (nxt.col[i] == 0 && nxt.pt[i] == PT_R && nxt.sq[i] == 0) { nxt.sq[i] = 3; break; }
                nxt.cr &= uint8_t(~(CR_WK | CR_WQ));
                nxt.stm = 1;
                push_next(nxt, 0);
            }
        } else {
            if ((cur.cr & CR_BK) && !(occ & (BB(61) | BB(62))) &&
                !sq_attacked_pos4(cur, 60, 0) && !sq_attacked_pos4(cur, 61, 0) && !sq_attacked_pos4(cur, 62, 0)) {
                Pos4 nxt = cur;
                nxt.bk = 62;
                for (int i = 0; i < 2; ++i) if (nxt.col[i] == 1 && nxt.pt[i] == PT_R && nxt.sq[i] == 63) { nxt.sq[i] = 61; break; }
                nxt.cr &= uint8_t(~(CR_BK | CR_BQ));
                nxt.stm = 0;
                push_next(nxt, 1);
            }
            if ((cur.cr & CR_BQ) && !(occ & (BB(57) | BB(58) | BB(59))) &&
                !sq_attacked_pos4(cur, 60, 0) && !sq_attacked_pos4(cur, 59, 0) && !sq_attacked_pos4(cur, 58, 0)) {
                Pos4 nxt = cur;
                nxt.bk = 58;
                for (int i = 0; i < 2; ++i) if (nxt.col[i] == 1 && nxt.pt[i] == PT_R && nxt.sq[i] == 56) { nxt.sq[i] = 59; break; }
                nxt.cr &= uint8_t(~(CR_BK | CR_BQ));
                nxt.stm = 0;
                push_next(nxt, 1);
            }
        }

        // 3. Quiet moves of non-king pieces of `us` (including quiet promotions!)
        for (int i = 0; i < 2; ++i) {
            if (cur.col[i] != us) continue;
            int from = cur.sq[i];
            int pt = cur.pt[i];
            if (pt == PT_P) {
                int dir = (us == 0) ? 8 : -8;
                int prom_r = (us == 0) ? 7 : 0;
                int home_r = (us == 0) ? 1 : 6;
                int to1 = from + dir;
                if (to1 >= 0 && to1 < 64 && !(occ & BB(to1))) {
                    if ((to1 >> 3) == prom_r) {
                        for (int pr : {PT_Q, PT_R, PT_B, PT_N}) {
                            Pos4 nxt = cur; nxt.sq[i] = to1; nxt.pt[i] = pr; nxt.stm = them;
                            push_next(nxt, us);
                        }
                    } else {
                        Pos4 nxt = cur; nxt.sq[i] = to1; nxt.stm = them;
                        push_next(nxt, us);
                        if ((from >> 3) == home_r) {
                            int to2 = to1 + dir;
                            if (!(occ & BB(to2))) {
                                // Note: can a 4-man castling position ever have 2 pawns (EP)? NO! (1 rook + 2 kings => <= 1 pawn!)
                                Pos4 nxt2 = cur; nxt2.sq[i] = to2; nxt2.stm = them;
                                push_next(nxt2, us);
                            }
                        }
                    }
                }
            } else {
                uint64_t dsts = piece_att(pt, us, from, occ) & ~occ;
                while (dsts) {
                    int to = __builtin_ctzll(dsts);
                    dsts &= dsts - 1;
                    Pos4 nxt = cur;
                    nxt.sq[i] = to;
                    if (from == 7 && us == 0) nxt.cr &= uint8_t(~CR_WK);
                    if (from == 0 && us == 0) nxt.cr &= uint8_t(~CR_WQ);
                    if (from == 63 && us == 1) nxt.cr &= uint8_t(~CR_BK);
                    if (from == 56 && us == 1) nxt.cr &= uint8_t(~CR_BQ);
                    nxt.stm = them;
                    push_next(nxt, us);
                }
            }
        }
    }
}

// =========================================================================
// STAGE 2: CLEAN-ROOM NO-CASTLING + EP FORWARD BFS (ARCH A: 3,612 KK, NO L-R MIRROR)
// =========================================================================
struct FamResult {
    uint64_t static_wtm = 0, static_btm = 0;
    uint64_t reached_wtm = 0, reached_btm = 0;
    uint64_t unreached_wtm = 0, unreached_btm = 0;
    uint64_t reached_left_wk = 0, reached_right_wk = 0;
    uint64_t ep_static_wtm = 0, ep_static_btm = 0;
    uint64_t ep_reached_wtm = 0, ep_reached_btm = 0;
};

// Solve one no-castling family (in either normal canonical White direction or inverted Black direction!)
// If fid == KPvKP (29), runs the joint KPvKP + KPvKP_EP BFS!
// Emits quiet promotion landings into `prom_landings[target_fid]` (or `inv_prom_landings` when inverted_dir=true).
FamResult solve_nc_family(
    int fid,
    bool inverted_dir,
    const std::vector<uint32_t> &seeds,
    std::array<std::vector<uint32_t>, 30> &prom_landings,
    std::mutex &prom_mtx,
    const std::string &dump_unreached_dir,
    bool use_phi_for_proms
) {
    const FamDef &fd = FAMS[fid];
    uint32_t total_slots = 3612u * fd.num_p * 2u;
    std::vector<uint64_t> vis((total_slots + 63) / 64, 0ULL);
    auto is_vis = [&](uint32_t idx) -> bool { return (vis[idx >> 6] >> (idx & 63)) & 1ULL; };
    auto set_vis = [&](uint32_t idx) { vis[idx >> 6] |= (1ULL << (idx & 63)); };

    const bool is_kpvkp = (fid == FAM_ID_K11[PT_P][PT_P]);
    std::vector<uint64_t> vis_ep;
    if (is_kpvkp) vis_ep.assign((EP_SLOTS + 63) / 64, 0ULL);
    auto is_vis_ep = [&](uint32_t idx) -> bool { return (vis_ep[idx >> 6] >> (idx & 63)) & 1ULL; };
    auto set_vis_ep = [&](uint32_t idx) { vis_ep[idx >> 6] |= (1ULL << (idx & 63)); };

    // Piece colours in this family orientation
    const int c1 = inverted_dir ? 1 : 0;
    const int c2 = fd.is_k2 ? c1 : (c1 ^ 1);
    const int pt1 = fd.p1;
    const int pt2 = fd.p2;

    std::vector<uint32_t> q;
    q.reserve(1 << 20);
    std::vector<uint32_t> q_ep;
    if (is_kpvkp) q_ep.reserve(100000);

    for (uint32_t s : seeds) {
        if (!is_vis(s)) {
            set_vis(s);
            q.push_back(s);
        }
    }

    // Local promotion buffers to avoid mutex contention
    std::array<std::vector<uint32_t>, 30> local_proms;

    auto emit_prom_pos = [&](int wk, int bk, int npt1, int ncol1, int ns1, int npt2, int ncol2, int ns2, int nstm) {
        Pos4 np;
        np.wk = wk; np.bk = bk;
        np.pt[0] = npt1; np.col[0] = ncol1; np.sq[0] = ns1;
        np.pt[1] = npt2; np.col[1] = ncol2; np.sq[1] = ns2;
        np.stm = nstm; np.cr = 0; np.ep = -1;
        NcTarget t = map_pos4_to_nc(np, use_phi_for_proms);
        if (!use_phi_for_proms && !t.inverted_dir) return;
        local_proms[t.fam_id].push_back(t.idx);
        // When Arch A folds an asymmetric Level-1 source family (e.g. KQvKP) by Phi,
        // its omitted Phi-mirror (KPvKQ) also promotes into the Phi-image inside a colour-symmetric target (KQvKQ)!
        if (use_phi_for_proms && !fd.sym && FAMS[t.fam_id].sym) {
            Pos4 np_phi = apply_phi(np);
            NcTarget t2 = map_pos4_to_nc(np_phi, true);
            local_proms[t2.fam_id].push_back(t2.idx);
        }
    };

    size_t head = 0, head_ep = 0;
    while (head < q.size() || head_ep < q_ep.size()) {
        // Process normal queue
        while (head < q.size()) {
            uint32_t id = q[head++];
            int wk, bk, s1, s2, stm;
            decode_nc(fd, id, wk, bk, s1, s2, stm);

            uint64_t occ = BB(wk) | BB(bk) | BB(s1) | BB(s2);
            int us = stm;
            int them = stm ^ 1;
            int my_k = (us == 0) ? wk : bk;
            int opp_k = (us == 0) ? bk : wk;

            auto try_state = [&](int nwk, int nbk, int ns1, int ns2) {
                uint64_t nocc = BB(nwk) | BB(nbk) | BB(ns1) | BB(ns2);
                int check_k = (us == 0) ? nwk : nbk;
                if (c1 == them && piece_attacks_sq(pt1, them, ns1, check_k, nocc)) return;
                if (c2 == them && piece_attacks_sq(pt2, them, ns2, check_k, nocc)) return;
                uint32_t nid = encode_nc(fd, nwk, nbk, ns1, ns2, them);
                if (!is_vis(nid)) {
                    set_vis(nid);
                    q.push_back(nid);
                }
            };

            // 1. King quiet moves
            uint64_t kdsts = KING_ATT[my_k] & ~occ & ~KING_ATT[opp_k];
            while (kdsts) {
                int to = __builtin_ctzll(kdsts);
                kdsts &= kdsts - 1;
                if (us == 0) try_state(to, bk, s1, s2);
                else try_state(wk, to, s1, s2);
            }

            // 2. Piece 1 moves (if owned by us)
            if (c1 == us) {
                if (pt1 == PT_P) {
                    int dir = (us == 0) ? 8 : -8;
                    int prom_r = (us == 0) ? 7 : 0;
                    int home_r = (us == 0) ? 1 : 6;
                    int to1 = s1 + dir;
                    if (to1 >= 0 && to1 < 64 && !(occ & BB(to1))) {
                        if ((to1 >> 3) == prom_r) {
                            uint64_t nocc = BB(wk) | BB(bk) | BB(to1) | BB(s2);
                            bool safe = !(c2 == them && piece_attacks_sq(pt2, them, s2, my_k, nocc));
                            if (safe) {
                                for (int pr : {PT_Q, PT_R, PT_B, PT_N})
                                    emit_prom_pos(wk, bk, pr, c1, to1, pt2, c2, s2, them);
                            }
                        } else {
                            try_state(wk, bk, to1, s2);
                            if ((s1 >> 3) == home_r) {
                                int to2 = to1 + dir;
                                if (!(occ & BB(to2))) {
                                    // Mandatory D1 EP redirection in KPvKP!
                                    bool triggers_ep = false;
                                    if (is_kpvkp) {
                                        // c1 == 0 (wP) double-pushed from rank 2 (r=1) to rank 4 (r=3); check if bP (s2) is adjacent on rank 4
                                        int wf = to2 & 7;
                                        if ((s2 >> 3) == 3 && std::abs((s2 & 7) - wf) == 1) {
                                            triggers_ep = true;
                                            uint64_t nocc = BB(wk) | BB(bk) | BB(to2) | BB(s2);
                                            if (!piece_attacks_sq(PT_P, 1, s2, wk, nocc)) {
                                                uint32_t eid = encode_ep(wk, bk, wf, s2 & 7, 1);
                                                if (!is_vis_ep(eid)) {
                                                    set_vis_ep(eid);
                                                    q_ep.push_back(eid);
                                                }
                                            }
                                        }
                                    }
                                    if (!triggers_ep) try_state(wk, bk, to2, s2);
                                }
                            }
                        }
                    }
                } else {
                    uint64_t dsts = piece_att(pt1, c1, s1, occ) & ~occ;
                    while (dsts) {
                        int to = __builtin_ctzll(dsts);
                        dsts &= dsts - 1;
                        try_state(wk, bk, to, s2);
                    }
                }
            }

            // 3. Piece 2 moves (if owned by us)
            if (c2 == us) {
                if (pt2 == PT_P) {
                    int dir = (us == 0) ? 8 : -8;
                    int prom_r = (us == 0) ? 7 : 0;
                    int home_r = (us == 0) ? 1 : 6;
                    int to1 = s2 + dir;
                    if (to1 >= 0 && to1 < 64 && !(occ & BB(to1))) {
                        if ((to1 >> 3) == prom_r) {
                            uint64_t nocc = BB(wk) | BB(bk) | BB(s1) | BB(to1);
                            bool safe = !(c1 == them && piece_attacks_sq(pt1, them, s1, my_k, nocc));
                            if (safe) {
                                for (int pr : {PT_Q, PT_R, PT_B, PT_N})
                                    emit_prom_pos(wk, bk, pt1, c1, s1, pr, c2, to1, them);
                            }
                        } else {
                            try_state(wk, bk, s1, to1);
                            if ((s2 >> 3) == home_r) {
                                int to2 = to1 + dir;
                                if (!(occ & BB(to2))) {
                                    bool triggers_ep = false;
                                    if (is_kpvkp) {
                                        // c2 == 1 (bP) double-pushed from rank 7 (r=6) to rank 5 (r=4); check if wP (s1) is adjacent on rank 5
                                        int bf = to2 & 7;
                                        if ((s1 >> 3) == 4 && std::abs((s1 & 7) - bf) == 1) {
                                            triggers_ep = true;
                                            uint64_t nocc = BB(wk) | BB(bk) | BB(s1) | BB(to2);
                                            if (!piece_attacks_sq(PT_P, 0, s1, bk, nocc)) {
                                                uint32_t eid = encode_ep(wk, bk, bf, s1 & 7, 0);
                                                if (!is_vis_ep(eid)) {
                                                    set_vis_ep(eid);
                                                    q_ep.push_back(eid);
                                                }
                                            }
                                        }
                                    }
                                    if (!triggers_ep) try_state(wk, bk, s1, to2);
                                }
                            }
                        }
                    }
                } else {
                    uint64_t dsts = piece_att(pt2, c2, s2, occ) & ~occ;
                    while (dsts) {
                        int to = __builtin_ctzll(dsts);
                        dsts &= dsts - 1;
                        try_state(wk, bk, s1, to);
                    }
                }
            }
        }

        // Process KPvKP_EP queue: all legal non-EP quiet moves transition back to KPvKP_noEP!
        // (Note: can a pawn double-push from a KPvKP_EP state? NO! Both pawns are on rank 5 [WTM] or rank 4 [BTM]!)
        // (Can a pawn promote in 1 move from rank 5/4? NO! So all legal non-EP quiet moves land in KPvKP_noEP!)
        while (head_ep < q_ep.size()) {
            uint32_t eid = q_ep[head_ep++];
            int wk, bk, wp, bp, ep_sq, stm;
            decode_ep(eid, wk, bk, wp, bp, ep_sq, stm);
            uint64_t occ = BB(wk) | BB(bk) | BB(wp) | BB(bp);
            int us = stm;
            int them = stm ^ 1;
            int my_k = (us == 0) ? wk : bk;
            int opp_k = (us == 0) ? bk : wk;

            auto try_nc = [&](int nwk, int nbk, int nwp, int nbp) {
                uint64_t nocc = BB(nwk) | BB(nbk) | BB(nwp) | BB(nbp);
                if (us == 0) {
                    if (piece_attacks_sq(PT_P, 1, nbp, nwk, nocc)) return;
                } else {
                    if (piece_attacks_sq(PT_P, 0, nwp, nbk, nocc)) return;
                }
                uint32_t nid = encode_nc(fd, nwk, nbk, nwp, nbp, them);
                if (!is_vis(nid)) {
                    set_vis(nid);
                    q.push_back(nid);
                }
            };

            uint64_t kdsts = KING_ATT[my_k] & ~occ & ~KING_ATT[opp_k];
            while (kdsts) {
                int to = __builtin_ctzll(kdsts);
                kdsts &= kdsts - 1;
                if (us == 0) try_nc(to, bk, wp, bp);
                else try_nc(wk, to, wp, bp);
            }
            // Single pawn push of side to move (from rank 5 -> 6 for W, or rank 4 -> 3 for B)
            if (us == 0) {
                int to1 = wp + 8;
                if (!(occ & BB(to1))) try_nc(wk, bk, to1, bp);
            } else {
                int to1 = bp - 8;
                if (!(occ & BB(to1))) try_nc(wk, bk, wp, to1);
            }
        }
    }

    // Merge local promotion landings
    {
        std::lock_guard<std::mutex> lk(prom_mtx);
        for (int tf = 0; tf < 30; ++tf) {
            if (!local_proms[tf].empty()) {
                auto &dst = prom_landings[tf];
                dst.insert(dst.end(), local_proms[tf].begin(), local_proms[tf].end());
            }
        }
    }

    // Count exact static, reached, unreached, left_wk vs right_wk, and optionally dump unreached FENs!
    FamResult res;
    std::ofstream uf;
    if (!dump_unreached_dir.empty()) {
        std::string fn = dump_unreached_dir + "/" + fd.name + (inverted_dir ? "_inv" : "") + "_unreached.txt";
        uf.open(fn);
    }

    for (uint32_t idx = 0; idx < total_slots; ++idx) {
        int wk, bk, s1, s2, stm;
        decode_nc(fd, idx, wk, bk, s1, s2, stm);
        if (!is_static_valid_nc(wk, bk, pt1, c1, s1, pt2, c2, s2, stm)) {
            assert(!is_vis(idx) && "BFS reached a statically invalid state!");
            continue;
        }
        if (stm == 0) ++res.static_wtm; else ++res.static_btm;
        if (is_vis(idx)) {
            if (stm == 0) ++res.reached_wtm; else ++res.reached_btm;
            if ((wk & 7) < 4) ++res.reached_left_wk; else ++res.reached_right_wk;
        } else {
            if (stm == 0) ++res.unreached_wtm; else ++res.unreached_btm;
            if (uf.is_open()) {
                Pos4 up;
                up.wk = wk; up.bk = bk;
                up.pt[0] = pt1; up.col[0] = c1; up.sq[0] = s1;
                up.pt[1] = pt2; up.col[1] = c2; up.sq[1] = s2;
                up.stm = stm; up.cr = 0; up.ep = -1;
                uf << pos4_to_fen4(up) << '\n';
            }
        }
    }

    if (is_kpvkp) {
        std::ofstream uepf;
        if (!dump_unreached_dir.empty()) {
            uepf.open(dump_unreached_dir + "/KPvKP_EP_unreached.txt");
        }
        for (uint32_t eid = 0; eid < EP_SLOTS; ++eid) {
            int wk, bk, wp, bp, ep_sq, stm;
            decode_ep(eid, wk, bk, wp, bp, ep_sq, stm);
            if (!is_static_valid_ep(wk, bk, wp, bp, ep_sq, stm)) {
                assert(!is_vis_ep(eid) && "BFS reached statically invalid EP state!");
                continue;
            }
            if (stm == 0) ++res.ep_static_wtm; else ++res.ep_static_btm;
            if (is_vis_ep(eid)) {
                if (stm == 0) ++res.ep_reached_wtm; else ++res.ep_reached_btm;
            } else if (uepf.is_open()) {
                Pos4 up;
                up.wk = wk; up.bk = bk;
                up.pt[0] = PT_P; up.col[0] = 0; up.sq[0] = wp;
                up.pt[1] = PT_P; up.col[1] = 1; up.sq[1] = bp;
                up.stm = stm; up.cr = 0; up.ep = ep_sq;
                uepf << pos4_to_fen4(up) << '\n';
            }
        }
    }

    return res;
}

// =========================================================================
// LAYER 6: STRATIFIED RANDOM 4-MAN MOVE-GEN EXPORTER (100,000 STATES)
// =========================================================================
std::vector<std::string> gen_in_s4_moves_pos4(const Pos4 &cur) {
    std::vector<std::string> out;
    int us = cur.stm;
    int them = us ^ 1;
    uint64_t occ = BB(cur.wk) | BB(cur.bk) | BB(cur.sq[0]) | BB(cur.sq[1]);
    int my_k = (us == 0) ? cur.wk : cur.bk;
    int opp_k = (us == 0) ? cur.bk : cur.wk;

    auto add_if_legal = [&](const Pos4 &nxt, const std::string &uci) {
        if (!is_in_check_pos4(nxt, us)) {
            out.push_back(uci + "|" + pos4_to_fen4(nxt));
        }
    };

    // 1. King quiet moves
    uint64_t kdsts = KING_ATT[my_k] & ~occ & ~KING_ATT[opp_k];
    while (kdsts) {
        int to = __builtin_ctzll(kdsts);
        kdsts &= kdsts - 1;
        Pos4 nxt = cur;
        if (us == 0) { nxt.wk = to; nxt.cr &= uint8_t(~(CR_WK | CR_WQ)); }
        else { nxt.bk = to; nxt.cr &= uint8_t(~(CR_BK | CR_BQ)); }
        nxt.stm = them; nxt.ep = -1;
        add_if_legal(nxt, sq_str(my_k) + sq_str(to));
    }

    // 2. Castling
    if (cur.cr) {
        if (us == 0) {
            if ((cur.cr & CR_WK) && !(occ & (BB(5) | BB(6))) &&
                !sq_attacked_pos4(cur, 4, 1) && !sq_attacked_pos4(cur, 5, 1) && !sq_attacked_pos4(cur, 6, 1)) {
                Pos4 nxt = cur; nxt.wk = 6;
                for (int i = 0; i < 2; ++i) if (nxt.col[i] == 0 && nxt.pt[i] == PT_R && nxt.sq[i] == 7) { nxt.sq[i] = 5; break; }
                nxt.cr &= uint8_t(~(CR_WK | CR_WQ)); nxt.stm = 1; nxt.ep = -1;
                add_if_legal(nxt, "e1g1");
            }
            if ((cur.cr & CR_WQ) && !(occ & (BB(1) | BB(2) | BB(3))) &&
                !sq_attacked_pos4(cur, 4, 1) && !sq_attacked_pos4(cur, 3, 1) && !sq_attacked_pos4(cur, 2, 1)) {
                Pos4 nxt = cur; nxt.wk = 2;
                for (int i = 0; i < 2; ++i) if (nxt.col[i] == 0 && nxt.pt[i] == PT_R && nxt.sq[i] == 0) { nxt.sq[i] = 3; break; }
                nxt.cr &= uint8_t(~(CR_WK | CR_WQ)); nxt.stm = 1; nxt.ep = -1;
                add_if_legal(nxt, "e1c1");
            }
        } else {
            if ((cur.cr & CR_BK) && !(occ & (BB(61) | BB(62))) &&
                !sq_attacked_pos4(cur, 60, 0) && !sq_attacked_pos4(cur, 61, 0) && !sq_attacked_pos4(cur, 62, 0)) {
                Pos4 nxt = cur; nxt.bk = 62;
                for (int i = 0; i < 2; ++i) if (nxt.col[i] == 1 && nxt.pt[i] == PT_R && nxt.sq[i] == 63) { nxt.sq[i] = 61; break; }
                nxt.cr &= uint8_t(~(CR_BK | CR_BQ)); nxt.stm = 0; nxt.ep = -1;
                add_if_legal(nxt, "e8g8");
            }
            if ((cur.cr & CR_BQ) && !(occ & (BB(57) | BB(58) | BB(59))) &&
                !sq_attacked_pos4(cur, 60, 0) && !sq_attacked_pos4(cur, 59, 0) && !sq_attacked_pos4(cur, 58, 0)) {
                Pos4 nxt = cur; nxt.bk = 58;
                for (int i = 0; i < 2; ++i) if (nxt.col[i] == 1 && nxt.pt[i] == PT_R && nxt.sq[i] == 56) { nxt.sq[i] = 59; break; }
                nxt.cr &= uint8_t(~(CR_BK | CR_BQ)); nxt.stm = 0; nxt.ep = -1;
                add_if_legal(nxt, "e8c8");
            }
        }
    }

    // 3. Non-king quiet moves (incl. promotions & mandatory KPvKP EP setting!)
    for (int i = 0; i < 2; ++i) {
        if (cur.col[i] != us) continue;
        int from = cur.sq[i];
        int pt = cur.pt[i];
        if (pt == PT_P) {
            int dir = (us == 0) ? 8 : -8;
            int prom_r = (us == 0) ? 7 : 0;
            int home_r = (us == 0) ? 1 : 6;
            int to1 = from + dir;
            if (to1 >= 0 && to1 < 64 && !(occ & BB(to1))) {
                if ((to1 >> 3) == prom_r) {
                    static const char PC[4] = {'q', 'r', 'b', 'n'};
                    const int PTs[4] = {PT_Q, PT_R, PT_B, PT_N};
                    for (int k = 0; k < 4; ++k) {
                        Pos4 nxt = cur; nxt.sq[i] = to1; nxt.pt[i] = PTs[k]; nxt.stm = them; nxt.ep = -1;
                        add_if_legal(nxt, sq_str(from) + sq_str(to1) + PC[k]);
                    }
                } else {
                    Pos4 nxt = cur; nxt.sq[i] = to1; nxt.stm = them; nxt.ep = -1;
                    add_if_legal(nxt, sq_str(from) + sq_str(to1));
                    if ((from >> 3) == home_r) {
                        int to2 = to1 + dir;
                        if (!(occ & BB(to2))) {
                            Pos4 nxt2 = cur; nxt2.sq[i] = to2; nxt2.stm = them; nxt2.ep = -1;
                            int j = i ^ 1;
                            if (cur.col[j] == them && cur.pt[j] == PT_P &&
                                (cur.sq[j] >> 3) == (to2 >> 3) && std::abs((cur.sq[j] & 7) - (to2 & 7)) == 1) {
                                nxt2.ep = to1;
                            }
                            add_if_legal(nxt2, sq_str(from) + sq_str(to2));
                        }
                    }
                }
            }
        } else {
            uint64_t dsts = piece_att(pt, us, from, occ) & ~occ;
            while (dsts) {
                int to = __builtin_ctzll(dsts);
                dsts &= dsts - 1;
                Pos4 nxt = cur; nxt.sq[i] = to; nxt.stm = them; nxt.ep = -1;
                if (from == 7 && us == 0) nxt.cr &= uint8_t(~CR_WK);
                if (from == 0 && us == 0) nxt.cr &= uint8_t(~CR_WQ);
                if (from == 63 && us == 1) nxt.cr &= uint8_t(~CR_BK);
                if (from == 56 && us == 1) nxt.cr &= uint8_t(~CR_BQ);
                add_if_legal(nxt, sq_str(from) + sq_str(to));
            }
        }
    }

    std::sort(out.begin(), out.end());
    return out;
}

void export_stratified_movegen(const std::string &out_path, size_t n_total) {
    std::mt19937_64 rng(2026120666ULL);
    std::ofstream of(out_path);
    size_t written = 0;

    auto rand_int = [&](int lo, int hi) {
        return int(rng() % uint64_t(hi - lo + 1)) + lo;
    };

    // Strata:
    // 0: General random across all 30 families (35%)
    // 1: Promotion-ready pawns (rank 7 W / rank 2 B) (15%)
    // 2: KPvKP rank-5/4 pushes & double-push triggers (15%)
    // 3: KPvKP_EP states (5%)
    // 4: Doubled & swapped pawns (KPPvK / KPvKP same file) (10%)
    // 5: Castling states across all valid masks (10%)
    // 6: Single & double checks (10%)
    while (written < n_total) {
        int bucket = int(written % 20);
        Pos4 p;
        p.stm = rand_int(0, 1);
        p.cr = 0; p.ep = -1;

        if (bucket == 19) {
            // KPvKP_EP
            int kid = rand_int(0, 3611);
            int ep_id = rand_int(0, 13);
            int wp, bp, ep_sq;
            decode_ep(((uint32_t(kid) * 14u + uint32_t(ep_id)) << 1) | uint32_t(p.stm),
                      p.wk, p.bk, wp, bp, ep_sq, p.stm);
            if (!is_static_valid_ep(p.wk, p.bk, wp, bp, ep_sq, p.stm)) continue;
            p.pt[0] = PT_P; p.col[0] = 0; p.sq[0] = wp;
            p.pt[1] = PT_P; p.col[1] = 1; p.sq[1] = bp;
            p.ep = ep_sq;
        } else if (bucket == 17 || bucket == 18) {
            // Castling states (all 10 valid non-empty masks)
            static const uint8_t VALID_MASKS[10] = {1,2,4,8, 3,12, 5,6,9,10};
            uint8_t m = VALID_MASKS[rand_int(0, 9)];
            p.cr = m;
            p.wk = (m & 3) ? 4 : rand_int(0, 63);
            p.bk = (m & 12) ? 60 : rand_int(0, 63);
            if (p.wk == p.bk || (KING_ATT[p.wk] & BB(p.bk))) continue;
            int idx = 0;
            if (m & CR_WK) { p.pt[idx] = PT_R; p.col[idx] = 0; p.sq[idx] = 7; ++idx; }
            if (m & CR_WQ) { p.pt[idx] = PT_R; p.col[idx] = 0; p.sq[idx] = 0; ++idx; }
            if (m & CR_BK) { p.pt[idx] = PT_R; p.col[idx] = 1; p.sq[idx] = 63; ++idx; }
            if (m & CR_BQ) { p.pt[idx] = PT_R; p.col[idx] = 1; p.sq[idx] = 56; ++idx; }
            while (idx < 2) {
                p.pt[idx] = rand_int(0, 4);
                p.col[idx] = rand_int(0, 1);
                p.sq[idx] = (p.pt[idx] == PT_P) ? rand_int(8, 55) : rand_int(0, 63);
                ++idx;
            }
            if (!is_static_valid_nc(p.wk, p.bk, p.pt[0], p.col[0], p.sq[0], p.pt[1], p.col[1], p.sq[1], p.stm)) continue;
        } else {
            int kid = rand_int(0, 3611);
            p.wk = KK_WK[kid]; p.bk = KK_BK[kid];
            if (bucket >= 7 && bucket <= 9) {
                // Promotion-ready pawns
                p.col[0] = rand_int(0, 1);
                p.pt[0] = PT_P;
                p.sq[0] = (p.col[0] == 0) ? (6 * 8 + rand_int(0, 7)) : (1 * 8 + rand_int(0, 7));
                p.col[1] = rand_int(0, 1);
                p.pt[1] = rand_int(0, 4);
                p.sq[1] = (p.pt[1] == PT_P) ? rand_int(8, 55) : rand_int(0, 63);
            } else if (bucket >= 10 && bucket <= 12) {
                // KPvKP double-push / rank 5/4 focus
                p.col[0] = 0; p.pt[0] = PT_P;
                p.col[1] = 1; p.pt[1] = PT_P;
                int f = rand_int(0, 7);
                int adj = std::clamp(f + (rand_int(0, 1) ? 1 : -1), 0, 7);
                if (rand_int(0, 1) == 0) {
                    p.sq[0] = 1 * 8 + f; p.sq[1] = 3 * 8 + adj; p.stm = 0;
                } else {
                    p.sq[0] = 4 * 8 + adj; p.sq[1] = 6 * 8 + f; p.stm = 1;
                }
            } else if (bucket == 13 || bucket == 14) {
                // Doubled or swapped pawns on same file
                int f = rand_int(0, 7);
                int r1 = rand_int(1, 6), r2 = rand_int(1, 6);
                if (r1 == r2) continue;
                p.pt[0] = PT_P; p.pt[1] = PT_P;
                p.col[0] = 0; p.col[1] = rand_int(0, 1);
                p.sq[0] = r1 * 8 + f; p.sq[1] = r2 * 8 + f;
            } else if (bucket == 15 || bucket == 16) {
                // Single / double check bias (K+2 vs K with opponent to move)
                p.col[0] = p.col[1] = p.stm ^ 1;
                p.pt[0] = rand_int(0, 4);
                p.pt[1] = rand_int(0, 4);
                p.sq[0] = (p.pt[0] == PT_P) ? rand_int(8, 55) : rand_int(0, 63);
                p.sq[1] = (p.pt[1] == PT_P) ? rand_int(8, 55) : rand_int(0, 63);
                if (!is_static_valid_nc(p.wk, p.bk, p.pt[0], p.col[0], p.sq[0], p.pt[1], p.col[1], p.sq[1], p.stm)) continue;
                if (!is_in_check_pos4(p, p.stm)) continue;
            } else {
                // General across all 30 families
                int fid = rand_int(0, 29);
                const FamDef &fd = FAMS[fid];
                int inv = rand_int(0, 1);
                p.pt[0] = fd.p1; p.pt[1] = fd.p2;
                p.col[0] = inv; p.col[1] = fd.is_k2 ? inv : (inv ^ 1);
                p.sq[0] = (p.pt[0] == PT_P) ? rand_int(8, 55) : rand_int(0, 63);
                p.sq[1] = (p.pt[1] == PT_P) ? rand_int(8, 55) : rand_int(0, 63);
            }
            if (!is_static_valid_nc(p.wk, p.bk, p.pt[0], p.col[0], p.sq[0], p.pt[1], p.col[1], p.sq[1], p.stm)) continue;
        }

        auto moves = gen_in_s4_moves_pos4(p);
        of << pos4_to_fen4(p) << '\t';
        for (size_t i = 0; i < moves.size(); ++i) {
            if (i) of << ';';
            of << moves[i];
        }
        of << '\n';
        ++written;
    }
    std::printf("Exported %zu stratified 4-man states to %s\n", written, out_path.c_str());
}

} // namespace

int main(int argc, char **argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);

    init_tables();
    init_families();
    init_tri();

    std::string seeds_file;
    std::string json_out;
    std::string dump_unreached_dir;
    std::string export_movegen_path;
    size_t movegen_n = 100000;
    int threads = 1;
    bool run_unreduced_5 = false;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--seeds" && i + 1 < argc) seeds_file = argv[++i];
        else if (a == "--json-out" && i + 1 < argc) json_out = argv[++i];
        else if (a == "--dump-unreached" && i + 1 < argc) dump_unreached_dir = argv[++i];
        else if (a == "--export-movegen" && i + 1 < argc) export_movegen_path = argv[++i];
        else if (a == "--movegen-n" && i + 1 < argc) movegen_n = std::stoull(argv[++i]);
        else if (a == "--threads" && i + 1 < argc) threads = std::clamp(std::stoi(argv[++i]), 1, 2);
        else if (a == "--unreduced-5fam") run_unreduced_5 = true;
    }

    if (!export_movegen_path.empty()) {
        auto t0 = std::chrono::steady_clock::now();
        export_stratified_movegen(export_movegen_path, movegen_n);
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("Elapsed: %.2f s\n", dt);
        return 0;
    }

    if (seeds_file.empty()) {
        std::printf("Usage: vq_d1_4_layer3_bfs --seeds <verified_seeds.txt> [--threads 1|2] [--json-out <out.json>] [--dump-unreached <dir>] [--unreduced-5fam]\n");
        std::printf("   or: vq_d1_4_layer3_bfs --export-movegen <out.tsv> [--movegen-n 100000]\n");
        return 0;
    }

    auto t_start = std::chrono::steady_clock::now();

    // Load Layer-2 verified FENs (one 4-field FEN per line; supports 4-man NC, 4-man castling, 5-man castling seeds!)
    std::vector<Pos5C> seeds_5c;
    std::unordered_set<uint64_t> reached_4c;
    std::array<std::vector<uint32_t>, 30> nc_seeds_canon;
    // Also keep un-folded seeds by (fam_id, inverted_dir) for --unreduced-5fam!
    std::array<std::vector<uint32_t>, 30> nc_seeds_dir0, nc_seeds_dir1;

    std::ifstream sf(seeds_file);
    if (!sf) {
        std::fprintf(stderr, "ERROR: cannot open seeds file %s\n", seeds_file.c_str());
        return 1;
    }
    std::string line;
    size_t n_5c = 0, n_4c = 0, n_4nc = 0, n_4ep = 0;
    while (std::getline(sf, line)) {
        if (line.empty() || line[0] == '#') continue;
        // Take first 4 whitespace-separated tokens as 4-field FEN
        std::istringstream iss(line);
        std::string f1, f2, f3, f4;
        if (!(iss >> f1 >> f2 >> f3 >> f4)) continue;
        std::string fen4 = f1 + " " + f2 + " " + f3 + " " + f4;

        Pos4 p4;
        int n_men = 0;
        if (!parse_fen4_pos4(fen4, p4, n_men)) {
            std::fprintf(stderr, "ERROR: failed parsing seed FEN: %s\n", fen4.c_str());
            return 1;
        }
        if (n_men == 5) {
            Pos5C p5;
            assert(parse_fen4_pos5c(fen4, p5));
            assert(p5.cr != 0);
            seeds_5c.push_back(p5);
            ++n_5c;
        } else if (n_men == 4) {
            if (p4.cr != 0) {
                reached_4c.insert(pack_pos4_key(p4));
                ++n_4c;
            } else if (p4.ep >= 0) {
                // Rarely a GAP_src could be EP, though EP is uniquely determined by pre-push NC
                ++n_4ep;
            } else {
                NcTarget tc = map_pos4_to_nc(p4, true);
                nc_seeds_canon[tc.fam_id].push_back(tc.idx);
                NcTarget tu = map_pos4_to_nc(p4, false);
                if (!tu.inverted_dir) nc_seeds_dir0[tu.fam_id].push_back(tu.idx);
                else nc_seeds_dir1[tu.fam_id].push_back(tu.idx);
                ++n_4nc;
            }
        }
    }
    std::printf("Loaded verified seeds: 5-man castling=%zu, 4-man castling=%zu, 4-man NC=%zu, 4-man EP=%zu\n",
                n_5c, n_4c, n_4nc, n_4ep);

    // === STAGE 1: Full Un-Reduced Castling BFS ===
    run_5man_castling_bfs(seeds_5c, reached_4c);
    std::vector<Pos4> nc_from_c;
    run_4man_castling_bfs(reached_4c, nc_from_c);

    // Count castling reached by family and mask
    std::map<std::string, uint64_t> c_reached_by_fam;
    uint64_t c_reached_by_mask[16] = {};
    uint64_t c_reached_wtm = 0, c_reached_btm = 0;
    for (uint64_t k : reached_4c) {
        Pos4 p = unpack_pos4_key(k);
        c_reached_by_mask[p.cr]++;
        if (p.stm == 0) ++c_reached_wtm; else ++c_reached_btm;
        // Canonical NULP family name
        std::vector<int> wp, bp;
        for (int i = 0; i < 2; ++i) {
            if (p.col[i] == 0) wp.push_back(p.pt[i]); else bp.push_back(p.pt[i]);
        }
        std::sort(wp.begin(), wp.end());
        std::sort(bp.begin(), bp.end());
        std::string fn;
        if (wp.size() > bp.size()) fn = std::string("k") + PT_LOWER[wp[0]] + PT_LOWER[wp[1]] + "k";
        else if (bp.size() > wp.size()) fn = std::string("k") + PT_LOWER[bp[0]] + PT_LOWER[bp[1]] + "k";
        else if (wp[0] <= bp[0]) fn = std::string("k") + PT_LOWER[wp[0]] + "k" + PT_LOWER[bp[0]];
        else fn = std::string("k") + PT_LOWER[bp[0]] + "k" + PT_LOWER[wp[0]];
        c_reached_by_fam[fn]++;
    }

    // Feed castling-loss landings into Stage 2!
    for (const Pos4 &p : nc_from_c) {
        NcTarget tc = map_pos4_to_nc(p, true);
        nc_seeds_canon[tc.fam_id].push_back(tc.idx);
        NcTarget tu = map_pos4_to_nc(p, false);
        if (!tu.inverted_dir) nc_seeds_dir0[tu.fam_id].push_back(tu.idx);
        else nc_seeds_dir1[tu.fam_id].push_back(tu.idx);
    }
    std::printf("[Stage 1] 4-man castling reached = %zu (WTM=%llu, BTM=%llu); emitted %zu landings into NC\n",
                reached_4c.size(), (unsigned long long)c_reached_wtm, (unsigned long long)c_reached_btm, nc_from_c.size());

    // Dump reached & unreached castling FENs if requested
    if (!dump_unreached_dir.empty()) {
        std::ofstream cf(dump_unreached_dir + "/castling_reached_all.txt");
        for (uint64_t k : reached_4c) {
            cf << pos4_to_fen4(unpack_pos4_key(k)) << '\n';
        }
    }

    // === STAGE 2: Arch A (Phi-only, 3,612 kk, NO L-R mirror) DAG BFS ===
    std::array<FamResult, 30> results;
    std::mutex prom_mtx;

    for (int level = 2; level >= 0; --level) {
        std::vector<int> lvl_fams;
        for (const auto &fd : FAMS) if (fd.level == level) lvl_fams.push_back(fd.id);

        std::atomic<size_t> next_i{0};
        auto worker = [&]() {
            while (true) {
                size_t i = next_i.fetch_add(1);
                if (i >= lvl_fams.size()) break;
                int fid = lvl_fams[i];
                results[fid] = solve_nc_family(fid, false, nc_seeds_canon[fid], nc_seeds_canon, prom_mtx, dump_unreached_dir, true);
                const auto &fd = FAMS[fid];
                const auto &r = results[fid];
                std::printf("  [Arch A L%d] %-6s static=%10llu  reached=%10llu (W=%9llu B=%9llu)  unreach=%7llu  LR_diff=%lld\n",
                            level, fd.name.c_str(),
                            (unsigned long long)(r.static_wtm + r.static_btm),
                            (unsigned long long)(r.reached_wtm + r.reached_btm),
                            (unsigned long long)r.reached_wtm, (unsigned long long)r.reached_btm,
                            (unsigned long long)(r.unreached_wtm + r.unreached_btm),
                            (long long)(r.reached_right_wk) - (long long)(r.reached_left_wk));
                std::fflush(stdout);
                if (fd.sym) {
                    assert(r.reached_wtm == r.reached_btm && "Phi symmetry WTM==BTM failed on symmetric family!");
                }
            }
        };
        if (threads == 1 || lvl_fams.size() == 1) {
            worker();
        } else {
            std::thread t1(worker);
            worker();
            t1.join();
        }
    }

    // Reconstruct full D1(4) totals from Arch A
    uint64_t full_nc_static = 0, full_nc_reached = 0, full_nc_unreached = 0;
    uint64_t full_wtm_reached = c_reached_wtm, full_btm_reached = c_reached_btm;
    for (int fid = 0; fid < 30; ++fid) {
        const auto &fd = FAMS[fid];
        const auto &r = results[fid];
        uint64_t mult = fd.sym ? 1ULL : 2ULL;
        full_nc_static += mult * (r.static_wtm + r.static_btm);
        full_nc_reached += mult * (r.reached_wtm + r.reached_btm);
        full_nc_unreached += mult * (r.unreached_wtm + r.unreached_btm);
        if (fd.sym) {
            full_wtm_reached += r.reached_wtm;
            full_btm_reached += r.reached_btm;
        } else {
            // White dir + Phi-mirrored Black dir (swapping WTM/BTM!)
            full_wtm_reached += r.reached_wtm + r.reached_btm;
            full_btm_reached += r.reached_btm + r.reached_wtm;
        }
    }
    const auto &ep_res = results[FAM_ID_K11[PT_P][PT_P]];
    uint64_t full_ep_static = ep_res.ep_static_wtm + ep_res.ep_static_btm;
    uint64_t full_ep_reached = ep_res.ep_reached_wtm + ep_res.ep_reached_btm;
    uint64_t full_ep_unreached = full_ep_static - full_ep_reached;
    full_wtm_reached += ep_res.ep_reached_wtm;
    full_btm_reached += ep_res.ep_reached_btm;

    assert(full_nc_static == 1035174640ULL);
    assert(full_ep_static == 87572ULL);
    uint64_t d1_4_total = full_nc_reached + reached_4c.size() + full_ep_reached;

    std::printf("\n=== V-Q Layer 3 Arch A Summary ===\n");
    std::printf("NC static:       %llu (expected 1,035,174,640)\n", (unsigned long long)full_nc_static);
    std::printf("NC reached:      %llu | NC unreached: %llu\n", (unsigned long long)full_nc_reached, (unsigned long long)full_nc_unreached);
    std::printf("Castling reach:  %zu | Castling unreach: %llu (of 226,316)\n",
                reached_4c.size(), (unsigned long long)(226316ULL - reached_4c.size()));
    std::printf("EP static:       %llu | EP reached: %llu (W=%llu B=%llu) | EP unreach: %llu\n",
                (unsigned long long)full_ep_static, (unsigned long long)full_ep_reached,
                (unsigned long long)ep_res.ep_reached_wtm, (unsigned long long)ep_res.ep_reached_btm,
                (unsigned long long)full_ep_unreached);
    std::printf("TOTAL D1(4):     %llu (WTM=%llu, BTM=%llu)\n",
                (unsigned long long)d1_4_total, (unsigned long long)full_wtm_reached, (unsigned long long)full_btm_reached);
    std::printf("TOTAL D1(<=4):   %llu (= 7,224 + 3,888,250 + D1(4))\n",
                (unsigned long long)(7224ULL + 3888250ULL + d1_4_total));
    assert(full_wtm_reached == full_btm_reached);

    // === Optional Full Un-Reduced Verification on 5 Diverse Families ===
    // Families: KPvKP (already 100% un-reduced!), KBPvK, KRRvK, KBNvK, KRvKP
    // Here we explicitly run the INVERTED Black-canonical direction (NO Psi, NO Phi!)
    // for KvKPP -> {KvKRP, KvKBP, KvKNP} -> {KvKRR, KvKBN} and KPvKP -> KPvKR!
    bool unred_ok = true;
    if (run_unreduced_5) {
        std::printf("\n=== V-Q Layer 3 Full Un-Reduced (Zero-Symmetry) 5-Family Cross-Check ===\n");
        std::array<std::vector<uint32_t>, 30> inv_landings = nc_seeds_dir1;
        // 1. KvKPP (inverted KPPvK) -> emits inverted landings into KvK{Q,R,B,N}P
        int f_pp = FAM_ID_K2[PT_P][PT_P];
        auto r_pp_inv = solve_nc_family(f_pp, true, inv_landings[f_pp], inv_landings, prom_mtx, "", false);
        assert(r_pp_inv.reached_wtm == results[f_pp].reached_btm && r_pp_inv.reached_btm == results[f_pp].reached_wtm);

        // 2. KPvKP (already un-reduced!) emits Black-promotion landings into inv_landings[KRvKP] (i.e. KPvKR)!
        // Wait: re-collect KPvKP -> KPvKR landings cleanly via solve_nc_family(..., use_phi_for_proms=false)!
        // Better: KPvKP's Black pawn promoting to R lands in KPvKR (inverted KRvKP); let's pass KPvKP directly!
        int f_pvp = FAM_ID_K11[PT_P][PT_P];
        auto r_pvp_check = solve_nc_family(f_pvp, false, nc_seeds_dir0[f_pvp], inv_landings, prom_mtx, "", false);
        assert(r_pvp_check.reached_wtm == results[f_pvp].reached_wtm && r_pvp_check.reached_btm == results[f_pvp].reached_btm);
        std::printf("  [Unred] KPvKP: exact match (%llu reached, %llu EP)\n",
                    (unsigned long long)(r_pvp_check.reached_wtm + r_pvp_check.reached_btm),
                    (unsigned long long)(r_pvp_check.ep_reached_wtm + r_pvp_check.ep_reached_btm));

        // 3. Level 1 inverted ancestors: KvKRP, KvKBP, KvKNP, KPvKR
        int f_rp = FAM_ID_K2[PT_R][PT_P];
        int f_bp = FAM_ID_K2[PT_B][PT_P];
        int f_np = FAM_ID_K2[PT_N][PT_P];
        int f_rvp = FAM_ID_K11[PT_R][PT_P];
        for (int fid : {f_rp, f_bp, f_np, f_rvp}) {
            auto ri = solve_nc_family(fid, true, inv_landings[fid], inv_landings, prom_mtx, "", false);
            bool ok = (ri.reached_wtm == results[fid].reached_btm && ri.reached_btm == results[fid].reached_wtm);
            if (!ok) unred_ok = false;
            std::printf("  [Unred] %s (inv): WTM=%llu (ref BTM=%llu), BTM=%llu (ref WTM=%llu) -> %s\n",
                        FAMS[fid].name.c_str(),
                        (unsigned long long)ri.reached_wtm, (unsigned long long)results[fid].reached_btm,
                        (unsigned long long)ri.reached_btm, (unsigned long long)results[fid].reached_wtm,
                        ok ? "EXACT" : "MISMATCH");
            assert(ok);
        }

        // 4. Level 0 inverted targets: KvKRR, KvKBN
        int f_rr = FAM_ID_K2[PT_R][PT_R];
        int f_bn = FAM_ID_K2[PT_B][PT_N];
        for (int fid : {f_rr, f_bn}) {
            auto ri = solve_nc_family(fid, true, inv_landings[fid], inv_landings, prom_mtx, "", false);
            bool ok = (ri.reached_wtm == results[fid].reached_btm && ri.reached_btm == results[fid].reached_wtm);
            if (!ok) unred_ok = false;
            std::printf("  [Unred] %s (inv): WTM=%llu (ref BTM=%llu), BTM=%llu (ref WTM=%llu) -> %s\n",
                        FAMS[fid].name.c_str(),
                        (unsigned long long)ri.reached_wtm, (unsigned long long)results[fid].reached_btm,
                        (unsigned long long)ri.reached_btm, (unsigned long long)results[fid].reached_wtm,
                        ok ? "EXACT" : "MISMATCH");
            assert(ok);
        }
    }

    double elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_start).count();
    std::printf("Total elapsed: %.2f s\n", elapsed);

    if (!json_out.empty()) {
        std::ofstream jf(json_out);
        jf << "{\n";
        jf << "  \"elapsed_s\": " << elapsed << ",\n";
        jf << "  \"nc_static\": " << full_nc_static << ",\n";
        jf << "  \"nc_reached\": " << full_nc_reached << ",\n";
        jf << "  \"nc_unreached\": " << full_nc_unreached << ",\n";
        jf << "  \"castling_static\": 226316,\n";
        jf << "  \"castling_reached\": " << reached_4c.size() << ",\n";
        jf << "  \"castling_unreached\": " << (226316ULL - reached_4c.size()) << ",\n";
        jf << "  \"ep_static\": " << full_ep_static << ",\n";
        jf << "  \"ep_reached\": " << full_ep_reached << ",\n";
        jf << "  \"ep_unreached\": " << full_ep_unreached << ",\n";
        jf << "  \"d1_4\": " << d1_4_total << ",\n";
        jf << "  \"d1_le4\": " << (7224ULL + 3888250ULL + d1_4_total) << ",\n";
        jf << "  \"wtm_reached\": " << full_wtm_reached << ",\n";
        jf << "  \"btm_reached\": " << full_btm_reached << ",\n";
        jf << "  \"unreduced_5fam_ok\": " << (unred_ok ? "true" : "false") << ",\n";
        jf << "  \"castling_by_fam\": {\n";
        size_t ci = 0;
        for (const auto &kv : c_reached_by_fam) {
            jf << "    \"" << kv.first << "\": " << kv.second << (++ci < c_reached_by_fam.size() ? "," : "") << "\n";
        }
        jf << "  },\n";
        jf << "  \"families\": {\n";
        for (int fid = 0; fid < 30; ++fid) {
            const auto &fd = FAMS[fid];
            const auto &r = results[fid];
            uint64_t mult = fd.sym ? 1ULL : 2ULL;
            jf << "    \"" << fd.name << "\": {"
               << "\"dir\": " << mult
               << ", \"one_static_wtm\": " << r.static_wtm
               << ", \"one_static_btm\": " << r.static_btm
               << ", \"one_reached_wtm\": " << r.reached_wtm
               << ", \"one_reached_btm\": " << r.reached_btm
               << ", \"full_static\": " << (mult * (r.static_wtm + r.static_btm))
               << ", \"full_reached\": " << (mult * (r.reached_wtm + r.reached_btm))
               << ", \"full_unreached\": " << (mult * (r.unreached_wtm + r.unreached_btm))
               << ", \"left_wk\": " << r.reached_left_wk
               << ", \"right_wk\": " << r.reached_right_wk
               << "}" << (fid < 29 ? "," : "") << "\n";
        }
        jf << "  }\n}\n";
    }

    return 0;
}
