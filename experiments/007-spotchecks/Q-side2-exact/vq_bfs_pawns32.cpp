// V-Q Clean-Room Independent C++ Forward BFS for 32-Man Pawns-at-Home (Task 4)
// Built strictly from first principles without reading experiments/034-pawns-at-home-32man/.
// Uses genuine 64-square bitboard FIDE move generation (all non-pawn pieces + castling + full attack checks)
// combined with an independent compact bijective bitset ID over the 81 rook states x C(36,2) x C(34,2) x 2.

#include <windows.h>
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <vector>

namespace {

// Square convention: sq = 8*r + f, r in 0..7 (rank 1..8), f in 0..7 (a..h).
constexpr uint64_t BB(int sq) { return 1ULL << sq; }

// Piece codes
enum Piece : int8_t {
    EMPTY = 0,
    WP = 1, WN = 2, WB = 3, WR = 4, WQ = 5, WK = 6,
    BP = -1, BN = -2, BB_P = -3, BR = -4, BQ = -5, BK = -6
};

// Castling mask bits
constexpr uint8_t CR_WK = 1;
constexpr uint8_t CR_WQ = 2;
constexpr uint8_t CR_BK = 4;
constexpr uint8_t CR_BQ = 8;

// Precomputed attack tables
uint64_t KNIGHT_ATT[64];
uint64_t KING_ATT[64];
uint64_t PAWN_ATT_BY[2][64]; // [attacker_color][target_sq]: squares from which attacker pawn attacks target_sq

// Sliding rays
constexpr int ROOK_DIRS[4][2] = {{1,0},{-1,0},{0,1},{0,-1}};
constexpr int BISHOP_DIRS[4][2] = {{1,1},{1,-1},{-1,1},{-1,-1}};

void init_tables() {
    const int nd[8][2] = {{-2,-1},{-2,1},{-1,-2},{-1,2},{1,-2},{1,2},{2,-1},{2,1}};
    for (int sq = 0; sq < 64; ++sq) {
        int f = sq & 7, r = sq >> 3;
        uint64_t na = 0, ka = 0;
        for (auto &d : nd) {
            int nf = f + d[0], nr = r + d[1];
            if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) na |= BB(nr * 8 + nf);
        }
        KNIGHT_ATT[sq] = na;
        for (int df = -1; df <= 1; ++df) {
            for (int dr = -1; dr <= 1; ++dr) {
                if (df == 0 && dr == 0) continue;
                int nf = f + df, nr = r + dr;
                if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) ka |= BB(nr * 8 + nf);
            }
        }
        KING_ATT[sq] = ka;

        // White pawn attacks sq=(f,r) from (f+-1, r-1)
        uint64_t wpa = 0;
        if (r > 0) {
            if (f > 0) wpa |= BB((r - 1) * 8 + (f - 1));
            if (f < 7) wpa |= BB((r - 1) * 8 + (f + 1));
        }
        PAWN_ATT_BY[0][sq] = wpa;
        // Black pawn attacks sq=(f,r) from (f+-1, r+1)
        uint64_t bpa = 0;
        if (r < 7) {
            if (f > 0) bpa |= BB((r + 1) * 8 + (f - 1));
            if (f < 7) bpa |= BB((r + 1) * 8 + (f + 1));
        }
        PAWN_ATT_BY[1][sq] = bpa;
    }
}

struct Board {
    // Bitboards: [color][ptype: 0=P,1=N,2=B,3=R,4=Q,5=K]
    uint64_t bb[2][6]{};
    uint64_t occ[2]{};
    uint64_t all_occ = 0;
    uint8_t cr = 0;
    uint8_t stm = 0; // 0=White, 1=Black

    void clear() {
        std::memset(bb, 0, sizeof(bb));
        occ[0] = occ[1] = all_occ = 0;
        cr = 0;
        stm = 0;
    }

    void put(int color, int pt, int sq) {
        uint64_t m = BB(sq);
        bb[color][pt] |= m;
        occ[color] |= m;
        all_occ |= m;
    }

    bool is_attacked_by(int sq, int att_color) const {
        if (PAWN_ATT_BY[att_color][sq] & bb[att_color][0]) return true;
        if (KNIGHT_ATT[sq] & bb[att_color][1]) return true;
        if (KING_ATT[sq] & bb[att_color][5]) return true;
        uint64_t rq = bb[att_color][3] | bb[att_color][4];
        uint64_t bq = bb[att_color][2] | bb[att_color][4];
        int f = sq & 7, r = sq >> 3;
        if (rq) {
            for (auto &d : ROOK_DIRS) {
                int nf = f + d[0], nr = r + d[1];
                while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
                    uint64_t m = BB(nr * 8 + nf);
                    if (all_occ & m) {
                        if (rq & m) return true;
                        break;
                    }
                    nf += d[0]; nr += d[1];
                }
            }
        }
        if (bq) {
            for (auto &d : BISHOP_DIRS) {
                int nf = f + d[0], nr = r + d[1];
                while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
                    uint64_t m = BB(nr * 8 + nf);
                    if (all_occ & m) {
                        if (bq & m) return true;
                        break;
                    }
                    nf += d[0]; nr += d[1];
                }
            }
        }
        return false;
    }

    bool in_check(int color) const {
        int ksq = __builtin_ctzll(bb[color][5]);
        return is_attacked_by(ksq, color ^ 1);
    }

    std::string to_fen4() const {
        static const char PC[2][6] = {
            {'P','N','B','R','Q','K'},
            {'p','n','b','r','q','k'}
        };
        std::string s;
        for (int r = 7; r >= 0; --r) {
            int empty = 0;
            for (int f = 0; f < 8; ++f) {
                int sq = r * 8 + f;
                uint64_t m = BB(sq);
                char ch = 0;
                for (int c = 0; c < 2 && !ch; ++c) {
                    if (!(occ[c] & m)) continue;
                    for (int pt = 0; pt < 6; ++pt) {
                        if (bb[c][pt] & m) { ch = PC[c][pt]; break; }
                    }
                }
                if (!ch) {
                    ++empty;
                } else {
                    if (empty) { s.push_back(char('0' + empty)); empty = 0; }
                    s.push_back(ch);
                }
            }
            if (empty) s.push_back(char('0' + empty));
            if (r > 0) s.push_back('/');
        }
        s.push_back(' ');
        s.push_back(stm == 0 ? 'w' : 'b');
        s.push_back(' ');
        std::string crs;
        if (cr & CR_WK) crs.push_back('K');
        if (cr & CR_WQ) crs.push_back('Q');
        if (cr & CR_BK) crs.push_back('k');
        if (cr & CR_BQ) crs.push_back('q');
        s += (crs.empty() ? "-" : crs);
        s += " -";
        return s;
    }
};

std::string sq_to_str(int sq) {
    std::string s(2, ' ');
    s[0] = char('a' + (sq & 7));
    s[1] = char('1' + (sq >> 3));
    return s;
}

// Compact bijective encoder/decoder over the 81 rook states x C(36,2) x C(34,2) x 2
// Total IDs = 81 * 630 * 561 * 2 = 57,255,660
constexpr uint32_t NUM_ROOK_STATES = 81;
constexpr uint32_t NUM_W_PAIRS = 630;
constexpr uint32_t NUM_B_PAIRS = 561;
constexpr uint32_t TOTAL_SLOTS = NUM_ROOK_STATES * NUM_W_PAIRS * NUM_B_PAIRS * 2u;

uint8_t AVAIL_SQ[81][36];
int8_t SQ_TO_POS[81][64];
uint8_t PAIR_TO_IJ_36[630][2];
uint8_t PAIR_TO_IJ_34[561][2];

constexpr uint64_t FROZEN_WP = 0x000000000000FF00ULL; // a2..h2
constexpr uint64_t FROZEN_BP = 0x00FF000000000000ULL; // a7..h7
constexpr uint64_t FROZEN_WB = BB(2) | BB(5);         // c1, f1
constexpr uint64_t FROZEN_WQ = BB(3);                 // d1
constexpr uint64_t FROZEN_WK = BB(4);                 // e1
constexpr uint64_t FROZEN_BB = BB(58) | BB(61);       // c8, f8
constexpr uint64_t FROZEN_BQ = BB(59);                // d8
constexpr uint64_t FROZEN_BK = BB(60);                // e8

void init_encoding() {
    for (int rk = 0; rk < 81; ++rk) {
        int r0 = rk % 3;
        int r1 = (rk / 3) % 3;
        int r2 = (rk / 9) % 3;
        int r3 = (rk / 27) % 3;
        int free0 = (r0 < 2) ? 1 : 0;   // b1 or a1
        int free1 = (r1 < 2) ? 6 : 7;   // g1 or h1
        int free2 = (r2 < 2) ? 57 : 56; // b8 or a8
        int free3 = (r3 < 2) ? 62 : 63; // g8 or h8

        std::vector<uint8_t> av;
        av.reserve(36);
        av.push_back(uint8_t(free0));
        av.push_back(uint8_t(free1));
        for (int sq = 16; sq < 48; ++sq) av.push_back(uint8_t(sq));
        av.push_back(uint8_t(free2));
        av.push_back(uint8_t(free3));
        std::sort(av.begin(), av.end());
        assert(av.size() == 36);
        std::memset(SQ_TO_POS[rk], -1, 64);
        for (int i = 0; i < 36; ++i) {
            AVAIL_SQ[rk][i] = av[i];
            SQ_TO_POS[rk][av[i]] = int8_t(i);
        }
    }
    int idx = 0;
    for (int j = 1; j < 36; ++j) {
        for (int i = 0; i < j; ++i) {
            assert(idx == j * (j - 1) / 2 + i);
            PAIR_TO_IJ_36[idx][0] = uint8_t(i);
            PAIR_TO_IJ_36[idx][1] = uint8_t(j);
            ++idx;
        }
    }
    assert(idx == 630);
    idx = 0;
    for (int j = 1; j < 34; ++j) {
        for (int i = 0; i < j; ++i) {
            assert(idx == j * (j - 1) / 2 + i);
            PAIR_TO_IJ_34[idx][0] = uint8_t(i);
            PAIR_TO_IJ_34[idx][1] = uint8_t(j);
            ++idx;
        }
    }
    assert(idx == 561);
}

inline uint32_t encode_board(const Board &b) {
    // Dynamically assert structural invariants on every generated board!
    assert(b.bb[0][0] == FROZEN_WP && b.bb[1][0] == FROZEN_BP);
    assert(b.bb[0][2] == FROZEN_WB && b.bb[0][4] == FROZEN_WQ && b.bb[0][5] == FROZEN_WK);
    assert(b.bb[1][2] == FROZEN_BB && b.bb[1][4] == FROZEN_BQ && b.bb[1][5] == FROZEN_BK);
    assert(__builtin_popcountll(b.bb[0][3]) == 2 && __builtin_popcountll(b.bb[1][3]) == 2);
    assert(__builtin_popcountll(b.bb[0][1]) == 2 && __builtin_popcountll(b.bb[1][1]) == 2);
    assert(__builtin_popcountll(b.all_occ) == 32);

    uint64_t wr = b.bb[0][3], br = b.bb[1][3];
    int r0 = (wr & BB(0)) ? ((b.cr & CR_WQ) ? 0 : 1) : ((wr & BB(1)) ? 2 : -1);
    int r1 = (wr & BB(7)) ? ((b.cr & CR_WK) ? 0 : 1) : ((wr & BB(6)) ? 2 : -1);
    int r2 = (br & BB(56)) ? ((b.cr & CR_BQ) ? 0 : 1) : ((br & BB(57)) ? 2 : -1);
    int r3 = (br & BB(63)) ? ((b.cr & CR_BK) ? 0 : 1) : ((br & BB(62)) ? 2 : -1);
    assert(r0 >= 0 && r1 >= 0 && r2 >= 0 && r3 >= 0);
    // Ensure cr has no bit when rook isn't on home square
    if (r0 == 2) assert(!(b.cr & CR_WQ));
    if (r1 == 2) assert(!(b.cr & CR_WK));
    if (r2 == 2) assert(!(b.cr & CR_BQ));
    if (r3 == 2) assert(!(b.cr & CR_BK));

    uint32_t rk = uint32_t(r0 + 3 * r1 + 9 * r2 + 27 * r3);

    uint64_t wn = b.bb[0][1];
    int ws1 = __builtin_ctzll(wn);
    int ws2 = __builtin_ctzll(wn & (wn - 1));
    int wp1 = SQ_TO_POS[rk][ws1];
    int wp2 = SQ_TO_POS[rk][ws2];
    assert(wp1 >= 0 && wp2 >= 0 && wp1 < wp2);
    uint32_t w_idx = uint32_t(wp2 * (wp2 - 1) / 2 + wp1);

    uint64_t bn = b.bb[1][1];
    int bs1 = __builtin_ctzll(bn);
    int bs2 = __builtin_ctzll(bn & (bn - 1));
    int bp1 = SQ_TO_POS[rk][bs1];
    int bp2 = SQ_TO_POS[rk][bs2];
    assert(bp1 >= 0 && bp2 >= 0 && bp1 < bp2);
    int bp1a = bp1 - (bp1 > wp1) - (bp1 > wp2);
    int bp2a = bp2 - (bp2 > wp1) - (bp2 > wp2);
    assert(bp1a >= 0 && bp2a >= 0 && bp1a < bp2a && bp2a < 34);
    uint32_t b_idx = uint32_t(bp2a * (bp2a - 1) / 2 + bp1a);

    return (((rk * NUM_W_PAIRS + w_idx) * NUM_B_PAIRS + b_idx) * 2u) + uint32_t(b.stm);
}

inline void decode_board(uint32_t id, Board &b) {
    b.clear();
    b.stm = uint8_t(id & 1u);
    uint32_t t = id >> 1;
    uint32_t b_idx = t % NUM_B_PAIRS; t /= NUM_B_PAIRS;
    uint32_t w_idx = t % NUM_W_PAIRS; t /= NUM_W_PAIRS;
    uint32_t rk = t;

    int r0 = rk % 3;
    int r1 = (rk / 3) % 3;
    int r2 = (rk / 9) % 3;
    int r3 = (rk / 27) % 3;

    b.bb[0][0] = FROZEN_WP;
    b.bb[1][0] = FROZEN_BP;
    b.bb[0][2] = FROZEN_WB; b.bb[0][4] = FROZEN_WQ; b.bb[0][5] = FROZEN_WK;
    b.bb[1][2] = FROZEN_BB; b.bb[1][4] = FROZEN_BQ; b.bb[1][5] = FROZEN_BK;

    int wra = (r0 < 2) ? 0 : 1;
    int wrh = (r1 < 2) ? 7 : 6;
    int bra = (r2 < 2) ? 56 : 57;
    int brh = (r3 < 2) ? 63 : 62;
    b.bb[0][3] = BB(wra) | BB(wrh);
    b.bb[1][3] = BB(bra) | BB(brh);

    if (r0 == 0) b.cr |= CR_WQ;
    if (r1 == 0) b.cr |= CR_WK;
    if (r2 == 0) b.cr |= CR_BQ;
    if (r3 == 0) b.cr |= CR_BK;

    int wp1 = PAIR_TO_IJ_36[w_idx][0];
    int wp2 = PAIR_TO_IJ_36[w_idx][1];
    b.bb[0][1] = BB(AVAIL_SQ[rk][wp1]) | BB(AVAIL_SQ[rk][wp2]);

    int ba1 = PAIR_TO_IJ_34[b_idx][0];
    int ba2 = PAIR_TO_IJ_34[b_idx][1];
    // Inverse mapping from 0..33 skipping wp1 < wp2
    int bp1 = ba1 + (ba1 >= wp1);
    if (bp1 >= wp2) ++bp1;
    int bp2 = ba2 + (ba2 >= wp1);
    if (bp2 >= wp2) ++bp2;
    b.bb[1][1] = BB(AVAIL_SQ[rk][bp1]) | BB(AVAIL_SQ[rk][bp2]);

    b.occ[0] = b.bb[0][0] | b.bb[0][1] | b.bb[0][2] | b.bb[0][3] | b.bb[0][4] | b.bb[0][5];
    b.occ[1] = b.bb[1][0] | b.bb[1][1] | b.bb[1][2] | b.bb[1][3] | b.bb[1][4] | b.bb[1][5];
    b.all_occ = b.occ[0] | b.occ[1];
}

// Genuine full-board FIDE move generator for non-capturing, non-pawn moves
// Generates moves for ALL non-pawn pieces (N, B, R, Q, K + castling), verifies king safety via full is_attacked_by.
struct GenMove {
    uint32_t next_id;
    uint8_t from;
    uint8_t to;
};

int gen_legal_moves(const Board &b, GenMove out[64]) {
    int count = 0;
    int us = b.stm;
    int them = us ^ 1;

    auto try_move = [&](int pt, int from, int to) {
        Board nb = b;
        uint64_t mf = BB(from), mt = BB(to);
        nb.bb[us][pt] ^= (mf | mt);
        nb.occ[us] ^= (mf | mt);
        nb.all_occ ^= (mf | mt);
        // Update castling rights on king/rook origin square
        if (from == 4) nb.cr &= uint8_t(~(CR_WK | CR_WQ));
        else if (from == 0) nb.cr &= uint8_t(~CR_WQ);
        else if (from == 7) nb.cr &= uint8_t(~CR_WK);
        else if (from == 60) nb.cr &= uint8_t(~(CR_BK | CR_BQ));
        else if (from == 56) nb.cr &= uint8_t(~CR_BQ);
        else if (from == 63) nb.cr &= uint8_t(~CR_BK);

        if (!nb.in_check(us)) {
            nb.stm = uint8_t(them);
            out[count++] = GenMove{encode_board(nb), uint8_t(from), uint8_t(to)};
        }
    };

    // 1. Knights (pt = 1)
    uint64_t pcs = b.bb[us][1];
    while (pcs) {
        int from = __builtin_ctzll(pcs);
        pcs &= pcs - 1;
        uint64_t dsts = KNIGHT_ATT[from] & ~b.all_occ;
        while (dsts) {
            int to = __builtin_ctzll(dsts);
            dsts &= dsts - 1;
            try_move(1, from, to);
        }
    }

    // 2. Bishops (pt = 2)
    pcs = b.bb[us][2];
    while (pcs) {
        int from = __builtin_ctzll(pcs);
        pcs &= pcs - 1;
        int f = from & 7, r = from >> 3;
        for (auto &d : BISHOP_DIRS) {
            int nf = f + d[0], nr = r + d[1];
            while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
                int to = nr * 8 + nf;
                if (b.all_occ & BB(to)) break;
                try_move(2, from, to);
                nf += d[0]; nr += d[1];
            }
        }
    }

    // 3. Rooks (pt = 3)
    pcs = b.bb[us][3];
    while (pcs) {
        int from = __builtin_ctzll(pcs);
        pcs &= pcs - 1;
        int f = from & 7, r = from >> 3;
        for (auto &d : ROOK_DIRS) {
            int nf = f + d[0], nr = r + d[1];
            while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
                int to = nr * 8 + nf;
                if (b.all_occ & BB(to)) break;
                try_move(3, from, to);
                nf += d[0]; nr += d[1];
            }
        }
    }

    // 4. Queens (pt = 4)
    pcs = b.bb[us][4];
    while (pcs) {
        int from = __builtin_ctzll(pcs);
        pcs &= pcs - 1;
        int f = from & 7, r = from >> 3;
        for (auto &d : ROOK_DIRS) {
            int nf = f + d[0], nr = r + d[1];
            while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
                int to = nr * 8 + nf;
                if (b.all_occ & BB(to)) break;
                try_move(4, from, to);
                nf += d[0]; nr += d[1];
            }
        }
        for (auto &d : BISHOP_DIRS) {
            int nf = f + d[0], nr = r + d[1];
            while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
                int to = nr * 8 + nf;
                if (b.all_occ & BB(to)) break;
                try_move(4, from, to);
                nf += d[0]; nr += d[1];
            }
        }
    }

    // 5. King (pt = 5) + Castling check
    int ksq = __builtin_ctzll(b.bb[us][5]);
    uint64_t kdsts = KING_ATT[ksq] & ~b.all_occ;
    while (kdsts) {
        int to = __builtin_ctzll(kdsts);
        kdsts &= kdsts - 1;
        try_move(5, ksq, to);
    }
    // Castling (will never trigger when Bf1/Bc1/Qd1 block, checked genuinely anyway)
    if (us == 0) {
        if ((b.cr & CR_WK) && !(b.all_occ & (BB(5) | BB(6))) &&
            !b.is_attacked_by(4, 1) && !b.is_attacked_by(5, 1) && !b.is_attacked_by(6, 1)) {
            assert(false && "Impossible O-O with frozen Bf1!");
        }
        if ((b.cr & CR_WQ) && !(b.all_occ & (BB(1) | BB(2) | BB(3))) &&
            !b.is_attacked_by(4, 1) && !b.is_attacked_by(3, 1) && !b.is_attacked_by(2, 1)) {
            assert(false && "Impossible O-O-O with frozen Bc1/Qd1!");
        }
    } else {
        if ((b.cr & CR_BK) && !(b.all_occ & (BB(61) | BB(62))) &&
            !b.is_attacked_by(60, 0) && !b.is_attacked_by(61, 0) && !b.is_attacked_by(62, 0)) {
            assert(false && "Impossible o-o with frozen bf8!");
        }
        if ((b.cr & CR_BQ) && !(b.all_occ & (BB(57) | BB(58) | BB(59))) &&
            !b.is_attacked_by(60, 0) && !b.is_attacked_by(59, 0) && !b.is_attacked_by(58, 0)) {
            assert(false && "Impossible o-o-o with frozen bc8/qd8!");
        }
    }

    return count;
}

std::string cr_str(uint8_t cr) {
    std::string s;
    if (cr & CR_WK) s.push_back('K');
    if (cr & CR_WQ) s.push_back('Q');
    if (cr & CR_BK) s.push_back('k');
    if (cr & CR_BQ) s.push_back('q');
    return s.empty() ? "-" : s;
}

} // namespace

int main(int argc, char **argv) {
    // Mandatory low priority
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);

    int max_depth = -1; // -1 = full BFS
    std::string sample_out_path;
    std::string json_out_path;
    size_t sample_k = 50000;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--max-depth" && i + 1 < argc) max_depth = std::stoi(argv[++i]);
        else if (a == "--sample-out" && i + 1 < argc) sample_out_path = argv[++i];
        else if (a == "--json-out" && i + 1 < argc) json_out_path = argv[++i];
        else if (a == "--sample-k" && i + 1 < argc) sample_k = std::stoull(argv[++i]);
    }

    auto t0 = std::chrono::steady_clock::now();
    init_tables();
    init_encoding();

    // Build initial position S_0
    Board s0;
    s0.clear();
    for (int f = 0; f < 8; ++f) { s0.put(0, 0, 8 + f); s0.put(1, 0, 48 + f); }
    s0.put(0, 3, 0); s0.put(0, 1, 1); s0.put(0, 2, 2); s0.put(0, 4, 3);
    s0.put(0, 5, 4); s0.put(0, 2, 5); s0.put(0, 1, 6); s0.put(0, 3, 7);
    s0.put(1, 3, 56); s0.put(1, 1, 57); s0.put(1, 2, 58); s0.put(1, 4, 59);
    s0.put(1, 5, 60); s0.put(1, 2, 61); s0.put(1, 1, 62); s0.put(1, 3, 63);
    s0.cr = CR_WK | CR_WQ | CR_BK | CR_BQ;
    s0.stm = 0;

    uint32_t s0_id = encode_board(s0);
    {
        Board chk;
        decode_board(s0_id, chk);
        assert(chk.to_fen4() == "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -");
    }

    std::vector<uint64_t> visited((TOTAL_SLOTS + 63) / 64, 0ULL);
    auto is_vis = [&](uint32_t id) -> bool { return (visited[id >> 6] >> (id & 63)) & 1ULL; };
    auto set_vis = [&](uint32_t id) { visited[id >> 6] |= (1ULL << (id & 63)); };

    std::vector<uint32_t> cur_frontier, next_frontier;
    cur_frontier.reserve(1 << 20);
    next_frontier.reserve(1 << 20);

    set_vis(s0_id);
    cur_frontier.push_back(s0_id);

    uint64_t grand_total = 0;
    uint64_t by_stm[2] = {0, 0};
    uint64_t by_cr[16] = {};
    uint64_t by_cr_stm[16][2] = {};
    uint64_t chk_none_wtm = 0, chk_none_btm = 0, chk_w = 0, chk_b = 0;
    uint64_t rook_tot[81] = {}, rook_wtm[81] = {}, rook_btm[81] = {}, rook_wchk[81] = {}, rook_bchk[81] = {};
    uint64_t total_edges = 0;
    uint64_t check_leaf_with_outgoing = 0;
    std::vector<uint64_t> depth_hist;

    // Reservoir sampler for 50k random visited states
    std::vector<uint32_t> reservoir;
    if (!sample_out_path.empty()) reservoir.reserve(sample_k);
    std::mt19937_64 rng(2026120601ULL);

    int depth = 0;
    while (!cur_frontier.empty()) {
        depth_hist.push_back(cur_frontier.size());
        next_frontier.clear();
        bool expand = (max_depth < 0 || depth < max_depth);

        for (uint32_t id : cur_frontier) {
            Board b;
            decode_board(id, b);

            ++grand_total;
            by_stm[b.stm]++;
            by_cr[b.cr]++;
            by_cr_stm[b.cr][b.stm]++;

            uint32_t rk = (id >> 1) / (NUM_W_PAIRS * NUM_B_PAIRS);
            rook_tot[rk]++;
            if (b.stm == 0) rook_wtm[rk]++; else rook_btm[rk]++;

            bool w_in_chk = b.in_check(0);
            bool b_in_chk = b.in_check(1);
            assert(!(w_in_chk && b_in_chk));
            if (b.stm == 0) {
                assert(!b_in_chk);
                if (w_in_chk) { ++chk_w; ++rook_wchk[rk]; }
                else ++chk_none_wtm;
            } else {
                assert(!w_in_chk);
                if (b_in_chk) { ++chk_b; ++rook_bchk[rk]; }
                else ++chk_none_btm;
            }

            // Reservoir sampling over all visited states
            if (!sample_out_path.empty()) {
                if (reservoir.size() < sample_k) {
                    reservoir.push_back(id);
                } else {
                    std::uniform_int_distribution<uint64_t> dist(0, grand_total - 1);
                    uint64_t j = dist(rng);
                    if (j < sample_k) reservoir[j] = id;
                }
            }

            if (expand) {
                GenMove moves[64];
                int nm = gen_legal_moves(b, moves);
                total_edges += uint64_t(nm);
                if ((w_in_chk || b_in_chk) && nm > 0) ++check_leaf_with_outgoing;
                for (int i = 0; i < nm; ++i) {
                    uint32_t nid = moves[i].next_id;
                    if (!is_vis(nid)) {
                        set_vis(nid);
                        next_frontier.push_back(nid);
                    }
                }
            }
        }
        cur_frontier.swap(next_frontier);
        ++depth;
    }

    auto t1 = std::chrono::steady_clock::now();
    double elapsed = std::chrono::duration<double>(t1 - t0).count();

    std::printf("=== V-Q Clean-Room C++ BFS: 32-Man Pawns-at-Home ===\n");
    std::printf("max_depth=%d  reached_max_ply=%zu  elapsed=%.3f s\n",
                max_depth, depth_hist.size() - 1, elapsed);
    std::printf("Grand Total:              %llu\n", (unsigned long long)grand_total);
    std::printf("  WTM:                    %llu\n", (unsigned long long)by_stm[0]);
    std::printf("  BTM:                    %llu\n", (unsigned long long)by_stm[1]);
    std::printf("  Check breakdown:\n");
    std::printf("    none (WTM):           %llu\n", (unsigned long long)chk_none_wtm);
    std::printf("    none (BTM):           %llu\n", (unsigned long long)chk_none_btm);
    std::printf("    none (total):         %llu\n", (unsigned long long)(chk_none_wtm + chk_none_btm));
    std::printf("    w_in_check (WTM):     %llu\n", (unsigned long long)chk_w);
    std::printf("    b_in_check (BTM):     %llu\n", (unsigned long long)chk_b);
    std::printf("  Total directed edges:   %llu\n", (unsigned long long)total_edges);
    std::printf("  Check leaves w/ moves:  %llu\n", (unsigned long long)check_leaf_with_outgoing);
    std::printf("\nBy 16 castling masks:\n");
    for (int m = 0; m < 16; ++m) {
        std::printf("  mask=%2d (%4s): total=%10llu  WTM=%10llu  BTM=%10llu\n",
                    m, cr_str(uint8_t(m)).c_str(),
                    (unsigned long long)by_cr[m],
                    (unsigned long long)by_cr_stm[m][0],
                    (unsigned long long)by_cr_stm[m][1]);
    }
    std::printf("\nDepth histogram (%zu plies):\n", depth_hist.size());
    for (size_t d = 0; d < depth_hist.size(); ++d) {
        std::printf("  ply %2zu: %10llu\n", d, (unsigned long long)depth_hist[d]);
    }

    if (!sample_out_path.empty()) {
        std::ofstream sf(sample_out_path);
        for (uint32_t id : reservoir) {
            Board b;
            decode_board(id, b);
            GenMove moves[64];
            int nm = gen_legal_moves(b, moves);
            std::vector<std::string> ucis;
            ucis.reserve(nm);
            for (int i = 0; i < nm; ++i) {
                ucis.push_back(sq_to_str(moves[i].from) + sq_to_str(moves[i].to));
            }
            std::sort(ucis.begin(), ucis.end());
            sf << b.to_fen4() << '\t';
            for (size_t i = 0; i < ucis.size(); ++i) {
                if (i) sf << ' ';
                sf << ucis[i];
            }
            sf << '\n';
        }
        std::printf("\nWrote %zu sampled states to %s\n", reservoir.size(), sample_out_path.c_str());
    }

    if (!json_out_path.empty()) {
        std::ofstream jf(json_out_path);
        jf << "{\n";
        jf << "  \"max_depth_arg\": " << max_depth << ",\n";
        jf << "  \"max_ply\": " << (depth_hist.size() - 1) << ",\n";
        jf << "  \"elapsed_s\": " << elapsed << ",\n";
        jf << "  \"grand_total\": " << grand_total << ",\n";
        jf << "  \"wtm\": " << by_stm[0] << ",\n";
        jf << "  \"btm\": " << by_stm[1] << ",\n";
        jf << "  \"total_edges\": " << total_edges << ",\n";
        jf << "  \"check_leaves_with_outgoing\": " << check_leaf_with_outgoing << ",\n";
        jf << "  \"check_breakdown\": {\n";
        jf << "    \"none_wtm\": " << chk_none_wtm << ",\n";
        jf << "    \"none_btm\": " << chk_none_btm << ",\n";
        jf << "    \"w_in_check\": " << chk_w << ",\n";
        jf << "    \"b_in_check\": " << chk_b << "\n";
        jf << "  },\n";
        jf << "  \"by_cr\": {\n";
        for (int m = 0; m < 16; ++m) {
            jf << "    \"" << cr_str(uint8_t(m)) << "\": {\"total\": " << by_cr[m]
               << ", \"wtm\": " << by_cr_stm[m][0]
               << ", \"btm\": " << by_cr_stm[m][1] << "}" << (m < 15 ? "," : "") << "\n";
        }
        jf << "  },\n";
        jf << "  \"by_rook\": {\n";
        for (int rk = 0; rk < 81; ++rk) {
            int r0 = rk % 3, r1 = (rk / 3) % 3, r2 = (rk / 9) % 3, r3 = (rk / 27) % 3;
            uint8_t cr = (r1 == 0 ? CR_WK : 0) | (r0 == 0 ? CR_WQ : 0) |
                         (r3 == 0 ? CR_BK : 0) | (r2 == 0 ? CR_BQ : 0);
            jf << "    \"" << r0 << r1 << r2 << r3 << "\": {\"total\": " << rook_tot[rk]
               << ", \"wtm\": " << rook_wtm[rk]
               << ", \"btm\": " << rook_btm[rk]
               << ", \"w_in_check\": " << rook_wchk[rk]
               << ", \"b_in_check\": " << rook_bchk[rk]
               << ", \"cr\": \"" << cr_str(cr) << "\"}" << (rk < 80 ? "," : "") << "\n";
        }
        jf << "  },\n";
        jf << "  \"depth_hist\": [";
        for (size_t d = 0; d < depth_hist.size(); ++d) {
            if (d) jf << ", ";
            jf << depth_hist[d];
        }
        jf << "]\n}\n";
        std::printf("Wrote JSON summary to %s\n", json_out_path.c_str());
    }

    return 0;
}
