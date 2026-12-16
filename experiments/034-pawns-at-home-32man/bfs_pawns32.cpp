// Exact Exhaustive Forward BFS for 32-Man "Pawns-at-Home" Chess Positions (D1)
//
// Starts from the standard initial position:
//   rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -
// and explores ALL legal FIDE non-capturing, non-pawn moves using genuine
// 64-square board representation and full-board attack/check/castling rules
// (making zero structural shortcuts in move generation; asserting structural
// invariants on every reached state).
//
// Build (GCC 16.2.0):
//   D:\tools\winlibs\mingw64\bin\g++.exe -O3 -std=c++20 -static -Wall -Wextra
//       bfs_pawns32.cpp -o D:\tools\builds\pawns32\bfs_pawns32.exe

#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <random>
#include <string>
#include <vector>

namespace {

// Piece codes
enum Piece : int8_t {
    EMPTY = 0,
    WP = 1, WN = 2, WB = 3, WR = 4, WQ = 5, WK = 6,
    BP = 7, BN = 8, BB = 9, BR = 10, BQ = 11, BK = 12
};

inline bool is_white_piece(int8_t p) { return p >= WP && p <= WK; }
inline bool is_black_piece(int8_t p) { return p >= BP && p <= BK; }
inline bool is_side_piece(int8_t p, int side) {
    return side == 0 ? is_white_piece(p) : is_black_piece(p);
}

// Castling mask bits
constexpr uint8_t CASTLE_K = 1; // wRh1 on h1 unmoved
constexpr uint8_t CASTLE_Q = 2; // wRa1 on a1 unmoved
constexpr uint8_t CASTLE_k = 4; // bRh8 on h8 unmoved
constexpr uint8_t CASTLE_q = 8; // bRa8 on a8 unmoved

// Precomputed attack tables
uint64_t KNIGHT_ATT[64];
uint64_t KING_ATT[64];
uint64_t PAWN_ATT_BY[2][64]; // squares from which side's pawn attacks sq

// State indexing tables
constexpr int NUM_ROOK_STATES = 81;
constexpr int NUM_W_PAIRS = 630; // C(36, 2)
constexpr int NUM_B_PAIRS = 561; // C(34, 2)
constexpr uint32_t NUM_STATES =
    uint32_t(NUM_ROOK_STATES) * NUM_W_PAIRS * NUM_B_PAIRS * 2u; // 57,255,660

uint8_t AVAIL_SQ[NUM_ROOK_STATES][36];
int8_t SQ_TO_SLOT[NUM_ROOK_STATES][64];
std::pair<uint8_t, uint8_t> PAIR36[NUM_W_PAIRS];
std::pair<uint8_t, uint8_t> PAIR34[NUM_B_PAIRS];

struct Board {
    int8_t sq[64];
    uint64_t bb[13]; // indexed by Piece (1..12)
    uint8_t stm;     // 0 = white, 1 = black
    uint8_t castle;  // 4-bit mask K=1, Q=2, k=4, q=8
};

struct Move {
    uint8_t from;
    uint8_t to;
    uint8_t is_castle; // 0 = normal, 1 = K-side, 2 = Q-side
};

inline int sq_rank(int s) { return s >> 3; }
inline int sq_file(int s) { return s & 7; }
inline int sq_color(int s) { return ((s >> 3) + (s & 7)) & 1; }

std::string sq_to_str(int s) {
    std::string out(2, ' ');
    out[0] = char('a' + (s & 7));
    out[1] = char('1' + (s >> 3));
    return out;
}

std::string castle_to_str(uint8_t c) {
    std::string s;
    if (c & CASTLE_K) s += 'K';
    if (c & CASTLE_Q) s += 'Q';
    if (c & CASTLE_k) s += 'k';
    if (c & CASTLE_q) s += 'q';
    return s.empty() ? "-" : s;
}

std::string board_to_fen4(const Board& b) {
    static const char PCHAR[14] = ".PNBRQKpnbrqk";
    std::string fen;
    fen.reserve(80);
    for (int r = 7; r >= 0; --r) {
        int empty = 0;
        for (int f = 0; f < 8; ++f) {
            int8_t p = b.sq[r * 8 + f];
            if (p == EMPTY) {
                ++empty;
            } else {
                if (empty) {
                    fen += char('0' + empty);
                    empty = 0;
                }
                fen += PCHAR[p];
            }
        }
        if (empty) fen += char('0' + empty);
        if (r > 0) fen += '/';
    }
    fen += (b.stm == 0) ? " w " : " b ";
    fen += castle_to_str(b.castle);
    fen += " -";
    return fen;
}

void init_tables() {
    static const int kdr[8] = {-2, -2, -1, -1, 1, 1, 2, 2};
    static const int kdf[8] = {-1, 1, -2, 2, -2, 2, -1, 1};
    for (int s = 0; s < 64; ++s) {
        int r = sq_rank(s), f = sq_file(s);
        uint64_t na = 0, ka = 0;
        for (int i = 0; i < 8; ++i) {
            int nr = r + kdr[i], nf = f + kdf[i];
            if (nr >= 0 && nr < 8 && nf >= 0 && nf < 8)
                na |= (1ULL << (nr * 8 + nf));
        }
        for (int dr = -1; dr <= 1; ++dr) {
            for (int df = -1; df <= 1; ++df) {
                if (dr == 0 && df == 0) continue;
                int nr = r + dr, nf = f + df;
                if (nr >= 0 && nr < 8 && nf >= 0 && nf < 8)
                    ka |= (1ULL << (nr * 8 + nf));
            }
        }
        KNIGHT_ATT[s] = na;
        KING_ATT[s] = ka;

        // Squares where a white pawn would attack s: rank-1, file +/- 1
        uint64_t wp = 0, bp = 0;
        if (r > 0) {
            if (f > 0) wp |= (1ULL << ((r - 1) * 8 + (f - 1)));
            if (f < 7) wp |= (1ULL << ((r - 1) * 8 + (f + 1)));
        }
        if (r < 7) {
            if (f > 0) bp |= (1ULL << ((r + 1) * 8 + (f - 1)));
            if (f < 7) bp |= (1ULL << ((r + 1) * 8 + (f + 1)));
        }
        PAWN_ATT_BY[0][s] = wp;
        PAWN_ATT_BY[1][s] = bp;
    }

    int idx = 0;
    for (int b = 1; b < 36; ++b) {
        for (int a = 0; a < b; ++a) {
            PAIR36[idx++] = {uint8_t(a), uint8_t(b)};
        }
    }
    idx = 0;
    for (int b = 1; b < 34; ++b) {
        for (int a = 0; a < b; ++a) {
            PAIR34[idx++] = {uint8_t(a), uint8_t(b)};
        }
    }

    for (int ri = 0; ri < NUM_ROOK_STATES; ++ri) {
        int t = ri;
        int r3 = t % 3; t /= 3;
        int r2 = t % 3; t /= 3;
        int r1 = t % 3; t /= 3;
        int r0 = t;
        for (int s = 0; s < 64; ++s) SQ_TO_SLOT[ri][s] = -1;
        for (int i = 0; i < 32; ++i) {
            uint8_t s = uint8_t(16 + i); // a3..h6
            AVAIL_SQ[ri][i] = s;
            SQ_TO_SLOT[ri][s] = int8_t(i);
        }
        uint8_t extras[4] = {
            uint8_t(r0 == 1 ? 0 : 1),   // a1 if wRa1 on b1, else b1
            uint8_t(r1 == 1 ? 7 : 6),   // h1 if wRh1 on g1, else g1
            uint8_t(r2 == 1 ? 56 : 57), // a8 if bRa8 on b8, else b8
            uint8_t(r3 == 1 ? 63 : 62)  // h8 if bRh8 on g8, else g8
        };
        for (int k = 0; k < 4; ++k) {
            AVAIL_SQ[ri][32 + k] = extras[k];
            SQ_TO_SLOT[ri][extras[k]] = int8_t(32 + k);
        }
    }
}

inline void place_piece(Board& b, int s, int8_t p) {
    b.sq[s] = p;
    b.bb[p] |= (1ULL << s);
}

Board make_start_board() {
    Board b{};
    std::memset(&b, 0, sizeof(b));
    place_piece(b, 0, WR); place_piece(b, 1, WN); place_piece(b, 2, WB); place_piece(b, 3, WQ);
    place_piece(b, 4, WK); place_piece(b, 5, WB); place_piece(b, 6, WN); place_piece(b, 7, WR);
    for (int f = 0; f < 8; ++f) place_piece(b, 8 + f, WP);
    for (int f = 0; f < 8; ++f) place_piece(b, 48 + f, BP);
    place_piece(b, 56, BR); place_piece(b, 57, BN); place_piece(b, 58, BB); place_piece(b, 59, BQ);
    place_piece(b, 60, BK); place_piece(b, 61, BB); place_piece(b, 62, BN); place_piece(b, 63, BR);
    b.stm = 0;
    b.castle = CASTLE_K | CASTLE_Q | CASTLE_k | CASTLE_q;
    return b;
}

// Genuine full-board FIDE square-attack test (all 6 piece types)
bool is_square_attacked(const Board& b, int target, int by_side) {
    const int pP = (by_side == 0) ? WP : BP;
    const int pN = (by_side == 0) ? WN : BN;
    const int pB = (by_side == 0) ? WB : BB;
    const int pR = (by_side == 0) ? WR : BR;
    const int pQ = (by_side == 0) ? WQ : BQ;
    const int pK = (by_side == 0) ? WK : BK;

    if (PAWN_ATT_BY[by_side][target] & b.bb[pP]) return true;
    if (KNIGHT_ATT[target] & b.bb[pN]) return true;
    if (KING_ATT[target] & b.bb[pK]) return true;

    const int tr = sq_rank(target), tf = sq_file(target);

    // 4 diagonal rays (B or Q)
    static const int ddr[4] = {-1, -1, 1, 1};
    static const int ddf[4] = {-1, 1, -1, 1};
    for (int d = 0; d < 4; ++d) {
        int r = tr + ddr[d], f = tf + ddf[d];
        while (r >= 0 && r < 8 && f >= 0 && f < 8) {
            int8_t p = b.sq[r * 8 + f];
            if (p != EMPTY) {
                if (p == pB || p == pQ) return true;
                break;
            }
            r += ddr[d];
            f += ddf[d];
        }
    }

    // 4 orthogonal rays (R or Q)
    static const int odr[4] = {-1, 1, 0, 0};
    static const int odf[4] = {0, 0, -1, 1};
    for (int d = 0; d < 4; ++d) {
        int r = tr + odr[d], f = tf + odf[d];
        while (r >= 0 && r < 8 && f >= 0 && f < 8) {
            int8_t p = b.sq[r * 8 + f];
            if (p != EMPTY) {
                if (p == pR || p == pQ) return true;
                break;
            }
            r += odr[d];
            f += odf[d];
        }
    }
    return false;
}

int count_attackers(const Board& b, int target, int by_side) {
    const int pP = (by_side == 0) ? WP : BP;
    const int pN = (by_side == 0) ? WN : BN;
    const int pB = (by_side == 0) ? WB : BB;
    const int pR = (by_side == 0) ? WR : BR;
    const int pQ = (by_side == 0) ? WQ : BQ;
    const int pK = (by_side == 0) ? WK : BK;

    int cnt = 0;
    cnt += __builtin_popcountll(PAWN_ATT_BY[by_side][target] & b.bb[pP]);
    cnt += __builtin_popcountll(KNIGHT_ATT[target] & b.bb[pN]);
    cnt += __builtin_popcountll(KING_ATT[target] & b.bb[pK]);

    const int tr = sq_rank(target), tf = sq_file(target);
    static const int ddr[4] = {-1, -1, 1, 1};
    static const int ddf[4] = {-1, 1, -1, 1};
    for (int d = 0; d < 4; ++d) {
        int r = tr + ddr[d], f = tf + ddf[d];
        while (r >= 0 && r < 8 && f >= 0 && f < 8) {
            int8_t p = b.sq[r * 8 + f];
            if (p != EMPTY) {
                if (p == pB || p == pQ) ++cnt;
                break;
            }
            r += ddr[d]; f += ddf[d];
        }
    }
    static const int odr[4] = {-1, 1, 0, 0};
    static const int odf[4] = {0, 0, -1, 1};
    for (int d = 0; d < 4; ++d) {
        int r = tr + odr[d], f = tf + odf[d];
        while (r >= 0 && r < 8 && f >= 0 && f < 8) {
            int8_t p = b.sq[r * 8 + f];
            if (p != EMPTY) {
                if (p == pR || p == pQ) ++cnt;
                break;
            }
            r += odr[d]; f += odf[d];
        }
    }
    return cnt;
}

// Apply a non-capturing move to a copy of Board (updating pieces, bitboards, castling, stm)
Board apply_move(const Board& b, const Move& m) {
    Board nb = b;
    int8_t p = nb.sq[m.from];
    nb.sq[m.from] = EMPTY;
    nb.sq[m.to] = p;
    nb.bb[p] ^= (1ULL << m.from) | (1ULL << m.to);

    if (m.is_castle == 1) {
        // K-side castle
        int rfrom = (b.stm == 0) ? 7 : 63;
        int rto = (b.stm == 0) ? 5 : 61;
        int8_t rp = nb.sq[rfrom];
        nb.sq[rfrom] = EMPTY;
        nb.sq[rto] = rp;
        nb.bb[rp] ^= (1ULL << rfrom) | (1ULL << rto);
    } else if (m.is_castle == 2) {
        // Q-side castle
        int rfrom = (b.stm == 0) ? 0 : 56;
        int rto = (b.stm == 0) ? 3 : 59;
        int8_t rp = nb.sq[rfrom];
        nb.sq[rfrom] = EMPTY;
        nb.sq[rto] = rp;
        nb.bb[rp] ^= (1ULL << rfrom) | (1ULL << rto);
    }

    // Standard FIDE castling-right updates
    auto touch = [&](uint8_t s) {
        if (s == 4) nb.castle &= uint8_t(~(CASTLE_K | CASTLE_Q));
        else if (s == 7) nb.castle &= uint8_t(~CASTLE_K);
        else if (s == 0) nb.castle &= uint8_t(~CASTLE_Q);
        else if (s == 60) nb.castle &= uint8_t(~(CASTLE_k | CASTLE_q));
        else if (s == 63) nb.castle &= uint8_t(~CASTLE_k);
        else if (s == 56) nb.castle &= uint8_t(~CASTLE_q);
    };
    touch(m.from);
    touch(m.to);

    nb.stm = uint8_t(b.stm ^ 1);
    return nb;
}

// Genuine full-board FIDE move generator for ALL legal non-capturing, non-pawn moves.
// Checks K (including castling), Q, R, B, N; excludes pawns (which always move off rank 2/7)
// and captures (which always reduce piece count below 32).
int gen_legal_moves_32_home(const Board& b, Move* out) {
    const int side = b.stm;
    const int opp = side ^ 1;
    const int pN = (side == 0) ? WN : BN;
    const int pB = (side == 0) ? WB : BB;
    const int pR = (side == 0) ? WR : BR;
    const int pQ = (side == 0) ? WQ : BQ;
    const int pK = (side == 0) ? WK : BK;

    uint64_t occ = 0;
    for (int p = WP; p <= BK; ++p) occ |= b.bb[p];

    Move pseudo[128];
    int np = 0;

    // Knights
    uint64_t knights = b.bb[pN];
    while (knights) {
        int from = __builtin_ctzll(knights);
        knights &= knights - 1;
        uint64_t targets = KNIGHT_ATT[from] & ~occ;
        while (targets) {
            int to = __builtin_ctzll(targets);
            targets &= targets - 1;
            pseudo[np++] = {uint8_t(from), uint8_t(to), 0};
        }
    }

    // Bishops & Queens (diagonal rays)
    static const int ddr[4] = {-1, -1, 1, 1};
    static const int ddf[4] = {-1, 1, -1, 1};
    uint64_t diag_pieces = b.bb[pB] | b.bb[pQ];
    while (diag_pieces) {
        int from = __builtin_ctzll(diag_pieces);
        diag_pieces &= diag_pieces - 1;
        int r0 = sq_rank(from), f0 = sq_file(from);
        for (int d = 0; d < 4; ++d) {
            int r = r0 + ddr[d], f = f0 + ddf[d];
            while (r >= 0 && r < 8 && f >= 0 && f < 8) {
                int to = r * 8 + f;
                if (b.sq[to] != EMPTY) break;
                pseudo[np++] = {uint8_t(from), uint8_t(to), 0};
                r += ddr[d]; f += ddf[d];
            }
        }
    }

    // Rooks & Queens (orthogonal rays)
    static const int odr[4] = {-1, 1, 0, 0};
    static const int odf[4] = {0, 0, -1, 1};
    uint64_t orth_pieces = b.bb[pR] | b.bb[pQ];
    while (orth_pieces) {
        int from = __builtin_ctzll(orth_pieces);
        orth_pieces &= orth_pieces - 1;
        int r0 = sq_rank(from), f0 = sq_file(from);
        for (int d = 0; d < 4; ++d) {
            int r = r0 + odr[d], f = f0 + odf[d];
            while (r >= 0 && r < 8 && f >= 0 && f < 8) {
                int to = r * 8 + f;
                if (b.sq[to] != EMPTY) break;
                pseudo[np++] = {uint8_t(from), uint8_t(to), 0};
                r += odr[d]; f += odf[d];
            }
        }
    }

    // King normal moves + full FIDE castling checks
    int ksq = __builtin_ctzll(b.bb[pK]);
    uint64_t ktargets = KING_ATT[ksq] & ~occ;
    while (ktargets) {
        int to = __builtin_ctzll(ktargets);
        ktargets &= ktargets - 1;
        pseudo[np++] = {uint8_t(ksq), uint8_t(to), 0};
    }
    if (side == 0 && ksq == 4) {
        if ((b.castle & CASTLE_K) && b.sq[5] == EMPTY && b.sq[6] == EMPTY && b.sq[7] == WR) {
            if (!is_square_attacked(b, 4, 1) && !is_square_attacked(b, 5, 1) && !is_square_attacked(b, 6, 1))
                pseudo[np++] = {4, 6, 1};
        }
        if ((b.castle & CASTLE_Q) && b.sq[1] == EMPTY && b.sq[2] == EMPTY && b.sq[3] == EMPTY && b.sq[0] == WR) {
            if (!is_square_attacked(b, 4, 1) && !is_square_attacked(b, 3, 1) && !is_square_attacked(b, 2, 1))
                pseudo[np++] = {4, 2, 2};
        }
    } else if (side == 1 && ksq == 60) {
        if ((b.castle & CASTLE_k) && b.sq[61] == EMPTY && b.sq[62] == EMPTY && b.sq[63] == BR) {
            if (!is_square_attacked(b, 60, 0) && !is_square_attacked(b, 61, 0) && !is_square_attacked(b, 62, 0))
                pseudo[np++] = {60, 62, 1};
        }
        if ((b.castle & CASTLE_q) && b.sq[57] == EMPTY && b.sq[58] == EMPTY && b.sq[59] == EMPTY && b.sq[56] == BR) {
            if (!is_square_attacked(b, 60, 0) && !is_square_attacked(b, 59, 0) && !is_square_attacked(b, 58, 0))
                pseudo[np++] = {60, 58, 2};
        }
    }

    // Filter to strictly legal moves (own king not in check after move)
    int nl = 0;
    for (int i = 0; i < np; ++i) {
        Board nb = apply_move(b, pseudo[i]);
        int nksq = __builtin_ctzll(nb.bb[pK]);
        if (!is_square_attacked(nb, nksq, opp)) {
            out[nl++] = pseudo[i];
        }
    }
    return nl;
}

// Strict encoding with structural invariant assertions
uint32_t encode_state(const Board& b) {
    // Assert 16 pawns at home & 8 frozen pieces
    if (b.bb[WP] != 0x000000000000FF00ULL || b.bb[BP] != 0x00FF000000000000ULL) {
        std::cerr << "FATAL: pawn invariant violated: " << board_to_fen4(b) << "\n";
        std::abort();
    }
    if (b.sq[2] != WB || b.sq[3] != WQ || b.sq[4] != WK || b.sq[5] != WB ||
        b.sq[58] != BB || b.sq[59] != BQ || b.sq[60] != BK || b.sq[61] != BB) {
        std::cerr << "FATAL: frozen-piece invariant violated: " << board_to_fen4(b) << "\n";
        std::abort();
    }

    // Decode 4 rooks + castling bits
    int r0 = -1, r1 = -1, r2 = -1, r3 = -1;
    if (b.sq[0] == WR) r0 = (b.castle & CASTLE_Q) ? 0 : 2;
    else if (b.sq[1] == WR && !(b.castle & CASTLE_Q)) r0 = 1;

    if (b.sq[7] == WR) r1 = (b.castle & CASTLE_K) ? 0 : 2;
    else if (b.sq[6] == WR && !(b.castle & CASTLE_K)) r1 = 1;

    if (b.sq[56] == BR) r2 = (b.castle & CASTLE_q) ? 0 : 2;
    else if (b.sq[57] == BR && !(b.castle & CASTLE_q)) r2 = 1;

    if (b.sq[63] == BR) r3 = (b.castle & CASTLE_k) ? 0 : 2;
    else if (b.sq[62] == BR && !(b.castle & CASTLE_k)) r3 = 1;

    if (r0 < 0 || r1 < 0 || r2 < 0 || r3 < 0 ||
        __builtin_popcountll(b.bb[WR]) != 2 || __builtin_popcountll(b.bb[BR]) != 2) {
        std::cerr << "FATAL: rook-castling invariant violated: " << board_to_fen4(b) << "\n";
        std::abort();
    }
    int ri = ((r0 * 3 + r1) * 3 + r2) * 3 + r3;

    if (__builtin_popcountll(b.bb[WN]) != 2 || __builtin_popcountll(b.bb[BN]) != 2) {
        std::cerr << "FATAL: knight count violated: " << board_to_fen4(b) << "\n";
        std::abort();
    }

    uint64_t wn = b.bb[WN];
    int ws1 = __builtin_ctzll(wn); wn &= wn - 1;
    int ws2 = __builtin_ctzll(wn);
    int w1 = SQ_TO_SLOT[ri][ws1];
    int w2 = SQ_TO_SLOT[ri][ws2];
    if (w1 < 0 || w2 < 0) {
        std::cerr << "FATAL: wN outside avail slots: " << board_to_fen4(b) << "\n";
        std::abort();
    }
    if (w1 > w2) std::swap(w1, w2);

    uint64_t bn = b.bb[BN];
    int bs1 = __builtin_ctzll(bn); bn &= bn - 1;
    int bs2 = __builtin_ctzll(bn);
    int b1 = SQ_TO_SLOT[ri][bs1];
    int b2 = SQ_TO_SLOT[ri][bs2];
    if (b1 < 0 || b2 < 0) {
        std::cerr << "FATAL: bN outside avail slots: " << board_to_fen4(b) << "\n";
        std::abort();
    }
    if (b1 > b2) std::swap(b1, b2);

    int b1p = b1 - (b1 > w1) - (b1 > w2);
    int b2p = b2 - (b2 > w1) - (b2 > w2);

    uint32_t w_pair = uint32_t(w2 * (w2 - 1) / 2 + w1);
    uint32_t b_pair = uint32_t(b2p * (b2p - 1) / 2 + b1p);
    return (((uint32_t(ri) * NUM_W_PAIRS + w_pair) * NUM_B_PAIRS + b_pair) * 2u) + b.stm;
}

Board decode_state(uint32_t id) {
    Board b{};
    std::memset(&b, 0, sizeof(b));
    b.stm = uint8_t(id & 1u);
    id >>= 1;
    uint32_t b_pair = id % NUM_B_PAIRS; id /= NUM_B_PAIRS;
    uint32_t w_pair = id % NUM_W_PAIRS; id /= NUM_W_PAIRS;
    int ri = int(id);

    int t = ri;
    int r3 = t % 3; t /= 3;
    int r2 = t % 3; t /= 3;
    int r1 = t % 3; t /= 3;
    int r0 = t;

    // 16 pawns + 8 frozen pieces
    for (int f = 0; f < 8; ++f) {
        place_piece(b, 8 + f, WP);
        place_piece(b, 48 + f, BP);
    }
    place_piece(b, 2, WB); place_piece(b, 3, WQ); place_piece(b, 4, WK); place_piece(b, 5, WB);
    place_piece(b, 58, BB); place_piece(b, 59, BQ); place_piece(b, 60, BK); place_piece(b, 61, BB);

    // 4 rooks + castling rights
    place_piece(b, (r0 == 1) ? 1 : 0, WR);
    place_piece(b, (r1 == 1) ? 6 : 7, WR);
    place_piece(b, (r2 == 1) ? 57 : 56, BR);
    place_piece(b, (r3 == 1) ? 62 : 63, BR);
    b.castle = 0;
    if (r1 == 0) b.castle |= CASTLE_K;
    if (r0 == 0) b.castle |= CASTLE_Q;
    if (r3 == 0) b.castle |= CASTLE_k;
    if (r2 == 0) b.castle |= CASTLE_q;

    // 4 knights
    auto [w1, w2] = PAIR36[w_pair];
    auto [b1p, b2p] = PAIR34[b_pair];
    auto unmap = [&](int bp) {
        int s = bp;
        if (s >= w1) ++s;
        if (s >= w2) ++s;
        return s;
    };
    int b1 = unmap(b1p);
    int b2 = unmap(b2p);

    place_piece(b, AVAIL_SQ[ri][w1], WN);
    place_piece(b, AVAIL_SQ[ri][w2], WN);
    place_piece(b, AVAIL_SQ[ri][b1], BN);
    place_piece(b, AVAIL_SQ[ri][b2], BN);
    return b;
}

// Compute bipartite parity invariant:
// At S_0: wRa1(0) + wRh1(1) + wNb1(1) + wNg1(0) = 0 mod 2 -> Phi_W(0) = 0
//         bRa8(1) + bRh8(0) + bNb8(0) + bNg8(1) = 0 mod 2 -> Phi_B(0) = 0
// Every White move flips Phi_W mod 2; every Black move flips Phi_B mod 2.
// So WTM (even ply) => Phi_W == Phi_B (mod 2); BTM (odd ply) => Phi_W != Phi_B (mod 2).
bool check_parity(const Board& b) {
    int phiW = 0, phiB = 0;
    uint64_t w = b.bb[WR] | b.bb[WN];
    while (w) { phiW ^= sq_color(__builtin_ctzll(w)); w &= w - 1; }
    uint64_t bk = b.bb[BR] | b.bb[BN];
    while (bk) { phiB ^= sq_color(__builtin_ctzll(bk)); bk &= bk - 1; }
    return ((phiW ^ phiB) == b.stm);
}

// Check if state b (with side-to-move = b.stm) has AT LEAST ONE legal 1-ply
// predecessor inside the 32-man pawns-at-home subspace (assuming b itself is valid).
// That is: can opponent (prev_side = b.stm ^ 1) have just made a legal move
// into b from a valid board (where b.stm's king was NOT in check, and castling
// rights are monotone consistent)?
bool has_1ply_predecessor(const Board& b) {
    const int prev_side = b.stm ^ 1;
    const int pN = (prev_side == 0) ? WN : BN;
    const int pK_other = (b.stm == 0) ? WK : BK;
    const int ksq_other = __builtin_ctzll(b.bb[pK_other]); // opponent of prev_side

    // If b has other king (i.e. b.stm's king) in check, ONLY the checking piece
    // could have moved last (since there are no discovered checks in this subset;
    // we verify cleanly by actually unmaking each candidate move and checking
    // that in the predecessor, b.stm's king is NOT attacked by prev_side!).
    // 1. Rook unmoves for prev_side:
    // A rook of prev_side could have just moved iff its castling right is 0 AND its partner square is EMPTY.
    if (prev_side == 0) {
        if (!(b.castle & CASTLE_Q)) {
            int rfrom = (b.sq[0] == WR) ? 1 : 0;
            int rto = (b.sq[0] == WR) ? 0 : 1;
            if (b.sq[rfrom] == EMPTY) {
                Board pb = b;
                pb.sq[rto] = EMPTY; pb.sq[rfrom] = WR;
                pb.bb[WR] ^= (1ULL << rfrom) | (1ULL << rto);
                pb.stm = 0;
                if (!is_square_attacked(pb, ksq_other, 0)) return true;
            }
        }
        if (!(b.castle & CASTLE_K)) {
            int rfrom = (b.sq[7] == WR) ? 6 : 7;
            int rto = (b.sq[7] == WR) ? 7 : 6;
            if (b.sq[rfrom] == EMPTY) {
                Board pb = b;
                pb.sq[rto] = EMPTY; pb.sq[rfrom] = WR;
                pb.bb[WR] ^= (1ULL << rfrom) | (1ULL << rto);
                pb.stm = 0;
                if (!is_square_attacked(pb, ksq_other, 0)) return true;
            }
        }
    } else {
        if (!(b.castle & CASTLE_q)) {
            int rfrom = (b.sq[56] == BR) ? 57 : 56;
            int rto = (b.sq[56] == BR) ? 56 : 57;
            if (b.sq[rfrom] == EMPTY) {
                Board pb = b;
                pb.sq[rto] = EMPTY; pb.sq[rfrom] = BR;
                pb.bb[BR] ^= (1ULL << rfrom) | (1ULL << rto);
                pb.stm = 1;
                if (!is_square_attacked(pb, ksq_other, 1)) return true;
            }
        }
        if (!(b.castle & CASTLE_k)) {
            int rfrom = (b.sq[63] == BR) ? 62 : 63;
            int rto = (b.sq[63] == BR) ? 63 : 62;
            if (b.sq[rfrom] == EMPTY) {
                Board pb = b;
                pb.sq[rto] = EMPTY; pb.sq[rfrom] = BR;
                pb.bb[BR] ^= (1ULL << rfrom) | (1ULL << rto);
                pb.stm = 1;
                if (!is_square_attacked(pb, ksq_other, 1)) return true;
            }
        }
    }

    // 2. Knight unmoves for prev_side:
    uint64_t occ = 0;
    for (int p = WP; p <= BK; ++p) occ |= b.bb[p];
    uint64_t knights = b.bb[pN];
    while (knights) {
        int cur = __builtin_ctzll(knights);
        knights &= knights - 1;
        uint64_t origs = KNIGHT_ATT[cur] & ~occ;
        while (origs) {
            int orig = __builtin_ctzll(origs);
            origs &= origs - 1;
            Board pb = b;
            pb.sq[cur] = EMPTY; pb.sq[orig] = int8_t(pN);
            pb.bb[pN] ^= (1ULL << cur) | (1ULL << orig);
            pb.stm = uint8_t(prev_side);
            // In predecessor, b.stm's king (the NTM king of predecessor) cannot be in check!
            if (!is_square_attacked(pb, ksq_other, prev_side)) return true;
        }
    }
    return false;
}

} // namespace

int main(int argc, char** argv) {
    // Rule 2: ALWAYS lower process priority on startup
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);

    int max_depth = -1;
    uint64_t verify_n = 0;
    uint64_t verify_seed = 20261206ULL;
    std::string verify_path;
    std::string subtable_path;
    std::string unreach_path;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--max-depth" && i + 1 < argc) {
            max_depth = std::stoi(argv[++i]);
        } else if (a == "--verify-dump" && i + 3 < argc) {
            verify_n = std::stoull(argv[++i]);
            verify_seed = std::stoull(argv[++i]);
            verify_path = argv[++i];
        } else if (a == "--subtable-tsv" && i + 1 < argc) {
            subtable_path = argv[++i];
        } else if (a == "--unreach-dump" && i + 1 < argc) {
            unreach_path = argv[++i];
        } else {
            std::cerr << "Unknown arg: " << a << "\n";
            return 2;
        }
    }

    auto t0 = std::chrono::steady_clock::now();
    init_tables();

    std::vector<uint8_t> dist(NUM_STATES, 255);
    std::vector<uint32_t> queue;
    queue.reserve(28000000);

    Board start = make_start_board();
    uint32_t start_id = encode_state(start);
    // Round-trip sanity check on start state
    if (board_to_fen4(decode_state(start_id)) != board_to_fen4(start)) {
        std::cerr << "FATAL: start decode round-trip mismatch\n";
        return 1;
    }

    dist[start_id] = 0;
    queue.push_back(start_id);

    size_t head = 0;
    uint64_t total_edges = 0;
    uint64_t check_leaf_moves = 0;
    Move moves[128];

    while (head < queue.size()) {
        uint32_t u = queue[head++];
        uint8_t d = dist[u];
        if (max_depth >= 0 && int(d) >= max_depth) continue;

        Board bu = decode_state(u);
        int nm = gen_legal_moves_32_home(bu, moves);

        // Verify check-leaf property dynamically: if STM king is in check, nm MUST be 0
        int own_k = (bu.stm == 0) ? 4 : 60;
        if (is_square_attacked(bu, own_k, bu.stm ^ 1)) {
            check_leaf_moves += uint64_t(nm);
            if (nm != 0) {
                std::cerr << "FATAL: in-check state had legal move staying in 32-man home: "
                          << board_to_fen4(bu) << "\n";
                return 1;
            }
        }

        total_edges += uint64_t(nm);
        for (int i = 0; i < nm; ++i) {
            Board bv = apply_move(bu, moves[i]);
            uint32_t v = encode_state(bv);
            if (dist[v] == 255) {
                if (d == 254) {
                    std::cerr << "FATAL: depth exceeded 254\n";
                    return 1;
                }
                dist[v] = uint8_t(d + 1);
                queue.push_back(v);
            }
        }
    }

    auto t_bfs = std::chrono::steady_clock::now();
    double bfs_sec = std::chrono::duration<double>(t_bfs - t0).count();

    std::cout << "=== BFS Complete ===\n";
    std::cout << "max_depth_limit: " << max_depth << "\n";
    std::cout << "visited_total: " << queue.size() << "\n";
    std::cout << "total_directed_edges: " << total_edges << "\n";
    std::cout << "check_leaf_non_zero_moves: " << check_leaf_moves << "\n";
    std::cout << "bfs_elapsed_sec: " << bfs_sec << "\n";

    // Depth histogram
    uint64_t depth_hist[255] = {};
    int max_d = 0;
    uint32_t max_d_sample = start_id;
    for (uint32_t id : queue) {
        uint8_t d = dist[id];
        depth_hist[d]++;
        if (int(d) > max_d) {
            max_d = int(d);
            max_d_sample = id;
        }
    }
    std::cout << "\n=== Depth Histogram ===\n";
    std::cout << "bfs_max_depth: " << max_d << "\n";
    std::cout << "max_depth_sample_fen: " << board_to_fen4(decode_state(max_d_sample)) << "\n";
    for (int d = 0; d <= max_d; ++d) {
        std::cout << "depth " << d << ": " << depth_hist[d] << "\n";
    }

    // If full BFS, scan all 57,255,660 states for full sub-tables & unreachable analysis
    if (max_depth < 0) {
        uint64_t vis_by_rook[81][2][3] = {};    // [rook_idx][stm][0=none,1=w_chk,2=b_chk]
        uint64_t cand_by_rook[81][2][3] = {};   // parity-valid, no NTM check, no dbl check
        uint64_t vis_by_castle[16][2][3] = {};
        uint64_t cand_by_castle[16][2][3] = {};
        uint64_t vis_stm[2] = {};
        uint64_t vis_chk[3] = {};
        uint64_t cand_total = 0;
        uint64_t parity_total = 0;
        uint64_t parity_stm[2] = {};
        uint64_t unreach_total = 0;
        uint64_t unreach_no_1ply = 0;
        uint64_t unreach_has_1ply = 0;
        uint64_t unreach_by_stm[2] = {};
        uint64_t unreach_by_chk[3] = {};

        std::ofstream uout;
        if (!unreach_path.empty()) {
            uout.open(unreach_path);
            uout << "state_id\trook_idx\tstm\tcastle\tchk\thas_1ply\tfen4\n";
        }

        for (uint32_t id = 0; id < NUM_STATES; ++id) {
            Board b = decode_state(id);
            bool vis = (dist[id] != 255);
            bool par = check_parity(b);
            int w_chk_cnt = count_attackers(b, 4, 1);
            int b_chk_cnt = count_attackers(b, 60, 0);

            if (par) {
                parity_total++;
                parity_stm[b.stm]++;
            }

            bool ntm_in_chk = (b.stm == 0) ? (b_chk_cnt > 0) : (w_chk_cnt > 0);
            bool stm_dbl_chk = (b.stm == 0) ? (w_chk_cnt >= 2) : (b_chk_cnt >= 2);
            bool is_cand = par && !ntm_in_chk && !stm_dbl_chk;

            if (vis && !is_cand) {
                std::cerr << "FATAL: visited state failed candidate invariants: "
                          << board_to_fen4(b) << " par=" << par
                          << " w_chk=" << w_chk_cnt << " b_chk=" << b_chk_cnt << "\n";
                return 1;
            }

            if (!is_cand) continue;

            int chk_code = 0;
            if (w_chk_cnt == 1) chk_code = 1;
            else if (b_chk_cnt == 1) chk_code = 2;

            int ri = int((id >> 1) / (NUM_W_PAIRS * NUM_B_PAIRS));
            cand_total++;
            cand_by_rook[ri][b.stm][chk_code]++;
            cand_by_castle[b.castle][b.stm][chk_code]++;

            if (vis) {
                vis_by_rook[ri][b.stm][chk_code]++;
                vis_by_castle[b.castle][b.stm][chk_code]++;
                vis_stm[b.stm]++;
                vis_chk[chk_code]++;
            } else {
                unreach_total++;
                unreach_by_stm[b.stm]++;
                unreach_by_chk[chk_code]++;
                bool h1 = has_1ply_predecessor(b);
                if (h1) unreach_has_1ply++;
                else unreach_no_1ply++;
                if (uout.is_open() && (unreach_total <= 50000 || h1)) {
                    uout << id << "\t" << ri << "\t" << int(b.stm) << "\t"
                         << castle_to_str(b.castle) << "\t" << chk_code << "\t"
                         << (h1 ? 1 : 0) << "\t" << board_to_fen4(b) << "\n";
                }
            }
        }

        std::cout << "\n=== Global Totals ===\n";
        std::cout << "raw_36sq_states: " << NUM_STATES << "\n";
        std::cout << "parity_valid_total: " << parity_total
                  << " (WTM=" << parity_stm[0] << ", BTM=" << parity_stm[1] << ")\n";
        std::cout << "candidate_total (parity + no NTM check + no dbl check): " << cand_total << "\n";
        std::cout << "reachable_total: " << (vis_stm[0] + vis_stm[1])
                  << " (WTM=" << vis_stm[0] << ", BTM=" << vis_stm[1] << ")\n";
        std::cout << "reachable_by_check: none=" << vis_chk[0]
                  << " w_in_check=" << vis_chk[1]
                  << " b_in_check=" << vis_chk[2] << "\n";
        std::cout << "unreachable_among_candidates: " << unreach_total
                  << " (no_1ply_pred=" << unreach_no_1ply
                  << ", has_1ply_pred=" << unreach_has_1ply << ")\n";
        std::cout << "unreachable_by_stm: WTM=" << unreach_by_stm[0]
                  << " BTM=" << unreach_by_stm[1] << "\n";
        std::cout << "unreachable_by_check: none=" << unreach_by_chk[0]
                  << " w_in_check=" << unreach_by_chk[1]
                  << " b_in_check=" << unreach_by_chk[2] << "\n";

        std::cout << "\n=== Breakdown by Castling Mask (16) ===\n";
        std::cout << "mask\tstr\tWTM_none\tWTM_wchk\tBTM_none\tBTM_bchk\treach_sum\tcand_sum\tunreach\n";
        for (int c = 0; c < 16; ++c) {
            uint64_t rsum = vis_by_castle[c][0][0] + vis_by_castle[c][0][1] +
                            vis_by_castle[c][1][0] + vis_by_castle[c][1][2];
            uint64_t csum = cand_by_castle[c][0][0] + cand_by_castle[c][0][1] +
                            cand_by_castle[c][1][0] + cand_by_castle[c][1][2];
            std::cout << c << "\t" << castle_to_str(uint8_t(c)) << "\t"
                      << vis_by_castle[c][0][0] << "\t" << vis_by_castle[c][0][1] << "\t"
                      << vis_by_castle[c][1][0] << "\t" << vis_by_castle[c][1][2] << "\t"
                      << rsum << "\t" << csum << "\t" << (csum - rsum) << "\n";
        }

        std::cout << "\n=== Breakdown by All 81 Rook States (r0,r1,r2,r3) ===\n";
        std::cout << "ri\tr0r1r2r3\tcastle\tWTM_none\tWTM_wchk\tBTM_none\tBTM_bchk\treach_sum\tunreach\n";
        std::ofstream sout;
        if (!subtable_path.empty()) {
            sout.open(subtable_path);
            sout << "ri\tr0\tr1\tr2\tr3\tcastle\tWTM_none\tWTM_wchk\tBTM_none\tBTM_bchk\tcand_WTM_none\tcand_WTM_wchk\tcand_BTM_none\tcand_BTM_bchk\n";
        }
        for (int ri = 0; ri < 81; ++ri) {
            int t = ri;
            int r3 = t % 3; t /= 3;
            int r2 = t % 3; t /= 3;
            int r1 = t % 3; t /= 3;
            int r0 = t;
            uint8_t cm = (r1 == 0 ? CASTLE_K : 0) | (r0 == 0 ? CASTLE_Q : 0) |
                         (r3 == 0 ? CASTLE_k : 0) | (r2 == 0 ? CASTLE_q : 0);
            uint64_t rsum = vis_by_rook[ri][0][0] + vis_by_rook[ri][0][1] +
                            vis_by_rook[ri][1][0] + vis_by_rook[ri][1][2];
            uint64_t csum = cand_by_rook[ri][0][0] + cand_by_rook[ri][0][1] +
                            cand_by_rook[ri][1][0] + cand_by_rook[ri][1][2];
            std::cout << ri << "\t" << r0 << r1 << r2 << r3 << "\t" << castle_to_str(cm) << "\t"
                      << vis_by_rook[ri][0][0] << "\t" << vis_by_rook[ri][0][1] << "\t"
                      << vis_by_rook[ri][1][0] << "\t" << vis_by_rook[ri][1][2] << "\t"
                      << rsum << "\t" << (csum - rsum) << "\n";
            if (sout.is_open()) {
                sout << ri << "\t" << r0 << "\t" << r1 << "\t" << r2 << "\t" << r3 << "\t"
                     << castle_to_str(cm) << "\t"
                     << vis_by_rook[ri][0][0] << "\t" << vis_by_rook[ri][0][1] << "\t"
                     << vis_by_rook[ri][1][0] << "\t" << vis_by_rook[ri][1][2] << "\t"
                     << cand_by_rook[ri][0][0] << "\t" << cand_by_rook[ri][0][1] << "\t"
                     << cand_by_rook[ri][1][0] << "\t" << cand_by_rook[ri][1][2] << "\n";
            }
        }
    }

    // Optional random sample dump for independent python-chess verification
    if (verify_n > 0 && !verify_path.empty()) {
        std::mt19937_64 rng(verify_seed);
        uint64_t n_vis = queue.size();
        uint64_t k = std::min(verify_n, n_vis);
        // Partial Fisher-Yates on indices [0..n_vis-1] (we can sample indices directly)
        std::vector<uint32_t> picked;
        picked.reserve(k);
        // Reservoir sampling over queue for O(n_vis) uniform sample without modifying queue
        for (uint64_t i = 0; i < k; ++i) picked.push_back(queue[i]);
        for (uint64_t i = k; i < n_vis; ++i) {
            uint64_t j = rng() % (i + 1);
            if (j < k) picked[j] = queue[i];
        }
        std::ofstream vout(verify_path);
        for (uint32_t id : picked) {
            Board b = decode_state(id);
            int nm = gen_legal_moves_32_home(b, moves);
            std::vector<std::pair<std::string, std::string>> pairs;
            pairs.reserve(nm);
            for (int i = 0; i < nm; ++i) {
                Board nb = apply_move(b, moves[i]);
                pairs.emplace_back(sq_to_str(moves[i].from) + sq_to_str(moves[i].to),
                                   board_to_fen4(nb));
            }
            std::sort(pairs.begin(), pairs.end());
            vout << board_to_fen4(b) << "\t";
            for (size_t i = 0; i < pairs.size(); ++i) {
                if (i) vout << '|';
                vout << pairs[i].first << '=' << pairs[i].second;
            }
            vout << "\n";
        }
        std::cout << "\nDumped " << k << " random visited states for python-chess verification to: "
                  << verify_path << "\n";
    }

    auto t_end = std::chrono::steady_clock::now();
    std::cout << "total_elapsed_sec: "
              << std::chrono::duration<double>(t_end - t0).count() << "\n";
    return 0;
}
