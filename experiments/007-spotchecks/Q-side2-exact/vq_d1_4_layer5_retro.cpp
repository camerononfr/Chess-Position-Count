// V-Q Clean-Room Mission B — Layer 5a & 6b: Zero-Filter Brute-Force 1-Ply Retrograde Auditor (C++)
// Built strictly from first principles without reading experiments/035-exact-4man-count/.
//
// Zero-filter design:
//   - For any 4-man target position x, tries EVERY empty square 0..63 as origin of EVERY piece of mover (!stm),
//     ALL 5 capture piece types {Q, R, B, N, P} + quiet, ALL promotions {Q, R, B, N}, ALL 5-man EP un-captures
//     (with full static pre-push check on z), and ALL un-castling moves (over all compatible predecessor cr masks).
//   - Validates every candidate predecessor y by checking:
//       (1) pure static legality of y (distinct squares, non-adjacent kings, no backrank pawns, non-mover not in check)
//       (2) Theorem C1 (optional flag --no-c1 to test pure static vs C1)
//       (3) General Castling STM Theorem on y (if y has cr)
//       (4) Forward legal move execution y --(mv)--> x' produces EXACT 4-field FEN equality (including mandatory D1 EP!)
//
// Modes:
//   --self-test                   Run comprehensive positive & negative controls on ALL FIDE move types + W1..W7 (< 0.1 s)
//   --audit-unreach <fen_file>    Verify 100% of positions have 0 valid 1-ply predecessors
//   --audit-positive <fen_file>   Verify 100% of positions have >= 1 valid 1-ply predecessor (e.g. GAP_src, Layer 6b)
//   --audit-transitions <tsv>     Layer 6b: given (y_fen \t mv_uci \t x_fen), verify retro accepts y->x (finds >=1 pred matching y)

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
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

namespace {

constexpr uint64_t BB(int sq) { return 1ULL << sq; }
enum PT : int { PT_P = 0, PT_N = 1, PT_B = 2, PT_R = 3, PT_Q = 4, PT_K = 5 };
constexpr uint8_t CR_WK = 1, CR_WQ = 2, CR_BK = 4, CR_BQ = 8;

uint64_t KING_ATT[64];
uint64_t KNIGHT_ATT[64];
uint64_t PAWN_ATT_FROM[2][64];
uint64_t RAY[8][64];

void init_tables() {
    const int nd[8][2] = {{-2,-1},{-2,1},{-1,-2},{-1,2},{1,-2},{1,2},{2,-1},{2,1}};
    const int rd[8][2] = {{1,0},{0,1},{-1,1},{1,1}, {-1,0},{0,-1},{1,-1},{-1,-1}};
    for (int sq = 0; sq < 64; ++sq) {
        int f = sq & 7, r = sq >> 3;
        uint64_t ka = 0, na = 0;
        for (int df = -1; df <= 1; ++df)
            for (int dr = -1; dr <= 1; ++dr) {
                if (!df && !dr) continue;
                int nf = f + df, nr = r + dr;
                if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) ka |= BB(nr * 8 + nf);
            }
        KING_ATT[sq] = ka;
        for (auto &d : nd) {
            int nf = f + d[0], nr = r + d[1];
            if (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) na |= BB(nr * 8 + nf);
        }
        KNIGHT_ATT[sq] = na;
        uint64_t wp = 0, bp = 0;
        if (r > 0) { if (f > 0) wp |= BB((r-1)*8+(f-1)); if (f < 7) wp |= BB((r-1)*8+(f+1)); }
        if (r < 7) { if (f > 0) bp |= BB((r+1)*8+(f-1)); if (f < 7) bp |= BB((r+1)*8+(f+1)); }
        PAWN_ATT_FROM[0][sq] = wp;
        PAWN_ATT_FROM[1][sq] = bp;
        for (int d = 0; d < 8; ++d) {
            uint64_t m = 0;
            int nf = f + rd[d][0], nr = r + rd[d][1];
            while (nf >= 0 && nf < 8 && nr >= 0 && nr < 8) {
                m |= BB(nr * 8 + nf);
                nf += rd[d][0]; nr += rd[d][1];
            }
            RAY[d][sq] = m;
        }
    }
}

inline uint64_t rook_att(int sq, uint64_t occ) {
    uint64_t att = 0, b;
    b = RAY[0][sq] & occ; att |= RAY[0][sq] ^ (b ? RAY[0][__builtin_ctzll(b)] : 0ULL);
    b = RAY[1][sq] & occ; att |= RAY[1][sq] ^ (b ? RAY[1][__builtin_ctzll(b)] : 0ULL);
    b = RAY[4][sq] & occ; att |= RAY[4][sq] ^ (b ? RAY[4][63 - __builtin_clzll(b)] : 0ULL);
    b = RAY[5][sq] & occ; att |= RAY[5][sq] ^ (b ? RAY[5][63 - __builtin_clzll(b)] : 0ULL);
    return att;
}

inline uint64_t bishop_att(int sq, uint64_t occ) {
    uint64_t att = 0, b;
    b = RAY[2][sq] & occ; att |= RAY[2][sq] ^ (b ? RAY[2][__builtin_ctzll(b)] : 0ULL);
    b = RAY[3][sq] & occ; att |= RAY[3][sq] ^ (b ? RAY[3][__builtin_ctzll(b)] : 0ULL);
    b = RAY[6][sq] & occ; att |= RAY[6][sq] ^ (b ? RAY[6][63 - __builtin_clzll(b)] : 0ULL);
    b = RAY[7][sq] & occ; att |= RAY[7][sq] ^ (b ? RAY[7][63 - __builtin_clzll(b)] : 0ULL);
    return att;
}

struct Board {
    uint64_t bb[2][6]{};
    uint64_t occ[2]{};
    uint64_t all = 0;
    int stm = 0; // 0=w, 1=b
    uint8_t cr = 0;
    int ep = -1; // -1 or 0..63

    void clear() {
        std::memset(bb, 0, sizeof(bb));
        occ[0] = occ[1] = all = 0;
        stm = 0; cr = 0; ep = -1;
    }

    void put(int c, int pt, int sq) {
        uint64_t m = BB(sq);
        bb[c][pt] |= m; occ[c] |= m; all |= m;
    }

    void remove(int c, int pt, int sq) {
        uint64_t m = BB(sq);
        bb[c][pt] &= ~m; occ[c] &= ~m; all &= ~m;
    }

    bool sq_attacked_by(int sq, int att_c) const {
        if (PAWN_ATT_FROM[att_c][sq] & bb[att_c][PT_P]) return true;
        if (KNIGHT_ATT[sq] & bb[att_c][PT_N]) return true;
        if (KING_ATT[sq] & bb[att_c][PT_K]) return true;
        if ((bb[att_c][PT_R] | bb[att_c][PT_Q]) & rook_att(sq, all)) return true;
        if ((bb[att_c][PT_B] | bb[att_c][PT_Q]) & bishop_att(sq, all)) return true;
        return false;
    }

    bool in_check(int c) const {
        int ksq = __builtin_ctzll(bb[c][PT_K]);
        return sq_attacked_by(ksq, c ^ 1);
    }

    // Pure static validity (no overlapping pieces, 1 king each, non-adj kings, no rank 1/8 pawns,
    // castling rights match K+R on home squares, non-mover king not in check)
    bool pure_static_valid() const {
        if ((occ[0] & occ[1]) != 0) return false;
        if (__builtin_popcountll(bb[0][PT_K]) != 1 || __builtin_popcountll(bb[1][PT_K]) != 1) return false;
        int wk = __builtin_ctzll(bb[0][PT_K]), bk = __builtin_ctzll(bb[1][PT_K]);
        if (KING_ATT[wk] & BB(bk)) return false;
        if ((bb[0][PT_P] | bb[1][PT_P]) & 0xFF000000000000FFULL) return false;
        if ((cr & CR_WK) && (wk != 4 || !(bb[0][PT_R] & BB(7)))) return false;
        if ((cr & CR_WQ) && (wk != 4 || !(bb[0][PT_R] & BB(0)))) return false;
        if ((cr & CR_BK) && (bk != 60 || !(bb[1][PT_R] & BB(63)))) return false;
        if ((cr & CR_BQ) && (bk != 60 || !(bb[1][PT_R] & BB(56)))) return false;
        // Side NOT to move cannot be in check
        if (in_check(stm ^ 1)) return false;
        return true;
    }

    // Theorem C1: corner bishop blocked by own unmoved home pawn
    bool is_c1() const {
        if ((bb[0][PT_B] & BB(0)) && (bb[0][PT_P] & BB(9))) return true;   // wBa1 + wPb2
        if ((bb[0][PT_B] & BB(7)) && (bb[0][PT_P] & BB(14))) return true;  // wBh1 + wPg2
        if ((bb[1][PT_B] & BB(56)) && (bb[1][PT_P] & BB(49))) return true; // bBa8 + bPb7
        if ((bb[1][PT_B] & BB(63)) && (bb[1][PT_P] & BB(54))) return true; // bBh8 + bPg7
        return false;
    }

    // General Castling STM Theorem: if side S holds cr and ALL pieces of S are necessarily unmoved
    // (K on e1/e8, fixed cr rook(s), pawns on home rank 2/7), then S cannot have just moved => stm must == S
    bool violates_castling_stm() const {
        if (cr & (CR_WK | CR_WQ)) {
            uint64_t unm_mask = BB(4);
            if (cr & CR_WK) unm_mask |= BB(7);
            if (cr & CR_WQ) unm_mask |= BB(0);
            uint64_t mobile = occ[0] & ~(unm_mask | (bb[0][PT_P] & 0x000000000000FF00ULL));
            if (mobile == 0 && stm == 1) return true;
        }
        if (cr & (CR_BK | CR_BQ)) {
            uint64_t unm_mask = BB(60);
            if (cr & CR_BK) unm_mask |= BB(63);
            if (cr & CR_BQ) unm_mask |= BB(56);
            uint64_t mobile = occ[1] & ~(unm_mask | (bb[1][PT_P] & 0x00FF000000000000ULL));
            if (mobile == 0 && stm == 0) return true;
        }
        return false;
    }

    bool equals_d1(const Board &o) const {
        if (stm != o.stm || cr != o.cr || ep != o.ep) return false;
        for (int c = 0; c < 2; ++c)
            for (int pt = 0; pt < 6; ++pt)
                if (bb[c][pt] != o.bb[c][pt]) return false;
        return true;
    }

    // Strict D1 EP check: is there at least one strictly legal EP capture onto ep_sq?
    bool has_strict_legal_ep(int ep_sq) const {
        int us = stm;
        int them = us ^ 1;
        int ef = ep_sq & 7;
        int pawn_r = (us == 0) ? 4 : 3;
        int cap_sq = pawn_r * 8 + ef;
        if (!(bb[them][PT_P] & BB(cap_sq))) return false;
        for (int df : {-1, 1}) {
            int wf = ef + df;
            if (wf < 0 || wf >= 8) continue;
            int from = pawn_r * 8 + wf;
            if (!(bb[us][PT_P] & BB(from))) continue;
            Board tmp = *this;
            tmp.remove(us, PT_P, from);
            tmp.remove(them, PT_P, cap_sq);
            tmp.put(us, PT_P, ep_sq);
            if (!tmp.in_check(us)) return true;
        }
        return false;
    }

    std::string to_fen4() const {
        static const char PC[2][6] = {{'P','N','B','R','Q','K'}, {'p','n','b','r','q','k'}};
        std::string s;
        for (int r = 7; r >= 0; --r) {
            int emp = 0;
            for (int f = 0; f < 8; ++f) {
                int sq = r * 8 + f;
                uint64_t m = BB(sq);
                char ch = 0;
                for (int c = 0; c < 2 && !ch; ++c) {
                    if (!(occ[c] & m)) continue;
                    for (int pt = 0; pt < 6; ++pt)
                        if (bb[c][pt] & m) { ch = PC[c][pt]; break; }
                }
                if (!ch) ++emp;
                else {
                    if (emp) { s.push_back(char('0' + emp)); emp = 0; }
                    s.push_back(ch);
                }
            }
            if (emp) s.push_back(char('0' + emp));
            if (r > 0) s.push_back('/');
        }
        s += (stm == 0 ? " w " : " b ");
        std::string cs;
        if (cr & CR_WK) cs += 'K';
        if (cr & CR_WQ) cs += 'Q';
        if (cr & CR_BK) cs += 'k';
        if (cr & CR_BQ) cs += 'q';
        s += (cs.empty() ? "-" : cs);
        s += ' ';
        if (ep < 0) s += '-';
        else { s += char('a' + (ep & 7)); s += char('1' + (ep >> 3)); }
        return s;
    }
};

bool parse_fen4(const std::string &fen, Board &b) {
    b.clear();
    std::istringstream iss(fen);
    std::string pl, st, cr, ep;
    if (!(iss >> pl >> st >> cr >> ep)) return false;
    int r = 7, f = 0;
    for (char c : pl) {
        if (c == '/') { --r; f = 0; continue; }
        if (c >= '1' && c <= '8') { f += (c - '0'); continue; }
        int sq = r * 8 + f; ++f;
        int col = (c >= 'a' && c <= 'z') ? 1 : 0;
        char u = col ? char(c - 'a' + 'A') : c;
        int pt = (u=='P')?PT_P:(u=='N')?PT_N:(u=='B')?PT_B:(u=='R')?PT_R:(u=='Q')?PT_Q:(u=='K')?PT_K:-1;
        if (pt < 0) return false;
        b.put(col, pt, sq);
    }
    b.stm = (st == "w") ? 0 : 1;
    if (cr != "-") {
        for (char c : cr) {
            if (c == 'K') b.cr |= CR_WK;
            else if (c == 'Q') b.cr |= CR_WQ;
            else if (c == 'k') b.cr |= CR_BK;
            else if (c == 'q') b.cr |= CR_BQ;
        }
    }
    if (ep != "-") b.ep = (ep[1] - '1') * 8 + (ep[0] - 'a');
    return true;
}

// Check if moving piece `pt` of `us` from->to (with optional capture on `to`, optional promotion `prom_pt`)
// is pseudo-legally valid on board `y` (BEFORE checking king safety and D1 EP fixup!)
bool is_pseudo_legal_normal(const Board &y, int us, int pt, int from, int to, bool is_cap, int prom_pt) {
    if (pt == PT_K) {
        return prom_pt < 0 && ((KING_ATT[from] & BB(to)) != 0);
    }
    if (pt == PT_N) {
        return prom_pt < 0 && ((KNIGHT_ATT[from] & BB(to)) != 0);
    }
    if (pt == PT_R) {
        return prom_pt < 0 && ((rook_att(from, y.all) & BB(to)) != 0);
    }
    if (pt == PT_B) {
        return prom_pt < 0 && ((bishop_att(from, y.all) & BB(to)) != 0);
    }
    if (pt == PT_Q) {
        return prom_pt < 0 && (((rook_att(from, y.all) | bishop_att(from, y.all)) & BB(to)) != 0);
    }
    if (pt == PT_P) {
        int fr = from >> 3, ff = from & 7;
        int tr = to >> 3, tf = to & 7;
        int dir = (us == 0) ? 1 : -1;
        int prom_r = (us == 0) ? 7 : 0;
        int home_r = (us == 0) ? 1 : 6;
        if ((tr == prom_r) != (prom_pt >= 0)) return false;
        if (is_cap) {
            return (tr == fr + dir) && (std::abs(tf - ff) == 1);
        } else {
            if (tf != ff) return false;
            if (tr == fr + dir) return true;
            if (fr == home_r && tr == fr + 2 * dir && prom_pt < 0) {
                int mid = (fr + dir) * 8 + ff;
                return (y.all & BB(mid)) == 0;
            }
            return false;
        }
    }
    return false;
}

// Execute a normal move on `y` and compute exact D1 resulting board `res` (with strict legal EP!)
bool apply_normal_move(const Board &y, int us, int pt, int from, int to, int cap_pt, int prom_pt, Board &res) {
    int them = us ^ 1;
    res = y;
    res.remove(us, pt, from);
    if (cap_pt >= 0) res.remove(them, cap_pt, to);
    res.put(us, (prom_pt >= 0 ? prom_pt : pt), to);
    // Castling right loss on from or to
    if (from == 4 || to == 4) res.cr &= uint8_t(~(CR_WK | CR_WQ));
    if (from == 7 || to == 7) res.cr &= uint8_t(~CR_WK);
    if (from == 0 || to == 0) res.cr &= uint8_t(~CR_WQ);
    if (from == 60 || to == 60) res.cr &= uint8_t(~(CR_BK | CR_BQ));
    if (from == 63 || to == 63) res.cr &= uint8_t(~CR_BK);
    if (from == 56 || to == 56) res.cr &= uint8_t(~CR_BQ);
    res.stm = them;
    res.ep = -1;
    if (res.in_check(us)) return false;
    // Strict D1 EP check on double pawn push
    if (pt == PT_P && std::abs((to >> 3) - (from >> 3)) == 2) {
        int ep_sq = (from + to) / 2;
        if (res.has_strict_legal_ep(ep_sq)) res.ep = ep_sq;
    }
    return true;
}

// Enumerate all valid superset castling masks on predecessor `y` compatible with `target_cr`
void get_superset_cr_masks(const Board &y, uint8_t target_cr, std::vector<uint8_t> &masks) {
    masks.clear();
    uint8_t elig = 0;
    int wk = __builtin_ctzll(y.bb[0][PT_K]);
    int bk = __builtin_ctzll(y.bb[1][PT_K]);
    if (wk == 4) {
        if (y.bb[0][PT_R] & BB(7)) elig |= CR_WK;
        if (y.bb[0][PT_R] & BB(0)) elig |= CR_WQ;
    }
    if (bk == 60) {
        if (y.bb[1][PT_R] & BB(63)) elig |= CR_BK;
        if (y.bb[1][PT_R] & BB(56)) elig |= CR_BQ;
    }
    if ((elig & target_cr) != target_cr) return;
    uint8_t extra = elig & uint8_t(~target_cr);
    uint8_t bits[4];
    int nb = 0;
    for (uint8_t b : {CR_WK, CR_WQ, CR_BK, CR_BQ}) if (extra & b) bits[nb++] = b;
    for (int sub = 0; sub < (1 << nb); ++sub) {
        uint8_t m = target_cr;
        for (int i = 0; i < nb; ++i) if ((sub >> i) & 1) m |= bits[i];
        masks.push_back(m);
    }
}

// ZERO-FILTER 1-ply predecessor search!
// Returns count of valid 1-ply predecessors (stops at 1 if stop_on_first=true).
// If `want_pred` != nullptr, returns 1 iff a valid predecessor matches `*want_pred` (ignoring y.ep if !check_y_ep).
int zero_filter_retro1(
    const Board &target,
    bool use_c1,
    bool use_castling_stm,
    bool stop_on_first,
    const Board *want_pred = nullptr
) {
    int mover = target.stm ^ 1;
    int victim = target.stm;
    int found = 0;
    std::vector<uint8_t> cr_masks;
    cr_masks.reserve(16);

    auto accept_pred = [&](const Board &y) -> bool {
        if (!y.pure_static_valid()) return false;
        if (use_c1 && y.is_c1()) return false;
        if (use_castling_stm && y.violates_castling_stm()) return false;
        if (want_pred) {
            // Check exact board + stm + cr match (ep checked if want_pred->ep >= 0)
            if (y.stm != want_pred->stm || y.cr != want_pred->cr) return false;
            if (want_pred->ep >= 0 && y.ep != want_pred->ep) return false;
            for (int c = 0; c < 2; ++c)
                for (int pt = 0; pt < 6; ++pt)
                    if (y.bb[c][pt] != want_pred->bb[c][pt]) return false;
        }
        return true;
    };

    // 1. Normal moves (quiet, capture, quiet promotion, capture promotion)
    // ZERO FILTER: loop over EVERY piece of `mover` on `target` AND EVERY empty square `from` in 0..63!
    uint64_t mover_bb = target.occ[mover];
    uint64_t empty_bb = ~target.all;
    int prom_r = (mover == 0) ? 7 : 0;

    while (mover_bb) {
        int to = __builtin_ctzll(mover_bb);
        mover_bb &= mover_bb - 1;
        int cur_pt = -1;
        for (int pt = 0; pt < 6; ++pt) if (target.bb[mover][pt] & BB(to)) { cur_pt = pt; break; }
        assert(cur_pt >= 0);

        // Candidate original piece types before move: cur_pt, plus PT_P if on prom_r and cur_pt in N..Q
        int orig_pts[2] = {cur_pt, -1};
        int n_orig = 1;
        if ((to >> 3) == prom_r && cur_pt >= PT_N && cur_pt <= PT_Q) {
            orig_pts[n_orig++] = PT_P;
        }

        // Candidate captured piece types on `to`: -1 (quiet), P (if not rank 1/8), N, B, R, Q
        int cap_pts[6];
        int n_cap = 0;
        cap_pts[n_cap++] = -1;
        if ((to >> 3) >= 1 && (to >> 3) <= 6) cap_pts[n_cap++] = PT_P;
        cap_pts[n_cap++] = PT_N;
        cap_pts[n_cap++] = PT_B;
        cap_pts[n_cap++] = PT_R;
        cap_pts[n_cap++] = PT_Q;

        for (int oi = 0; oi < n_orig; ++oi) {
            int orig_pt = orig_pts[oi];
            int prom_pt = (orig_pt == PT_P && cur_pt != PT_P) ? cur_pt : -1;

            uint64_t emp = empty_bb;
            while (emp) {
                int from = __builtin_ctzll(emp);
                emp &= emp - 1;
                if (orig_pt == PT_P && ((from >> 3) == 0 || (from >> 3) == 7)) continue;

                // Check geometry once for quiet (to empty) and once for capture (to occupied) —
                // mathematically identical to looping all 6 cap_pts since y.all is identical for all 5 capture types!
                Board y_base = target;
                y_base.stm = mover;
                y_base.ep = -1;
                y_base.remove(mover, cur_pt, to);
                y_base.put(mover, orig_pt, from);
                bool ok_quiet = is_pseudo_legal_normal(y_base, mover, orig_pt, from, to, false, prom_pt);
                Board y_occ_cap = y_base;
                y_occ_cap.put(victim, PT_N, to); // dummy victim piece just to populate y.all at `to`
                bool ok_cap = is_pseudo_legal_normal(y_occ_cap, mover, orig_pt, from, to, true, prom_pt);
                if (!ok_quiet && !ok_cap) continue;

                for (int ci = 0; ci < n_cap; ++ci) {
                    int cap_pt = cap_pts[ci];
                    if (cap_pt < 0 && !ok_quiet) continue;
                    if (cap_pt >= 0 && !ok_cap) continue;
                    Board y = y_base;
                    if (cap_pt >= 0) y.put(victim, cap_pt, to);

                    get_superset_cr_masks(y, target.cr, cr_masks);
                    for (uint8_t m : cr_masks) {
                        y.cr = m;
                        if (!accept_pred(y)) continue;
                        Board after;
                        if (apply_normal_move(y, mover, orig_pt, from, to, cap_pt, prom_pt, after) &&
                            after.equals_d1(target)) {
                            ++found;
                            if (stop_on_first) return found;
                        }
                    }
                }
            }
        }
    }

    // 2. En Passant un-capture (only if target.ep == -1)
    if (target.ep < 0) {
        int ep_to_r = (mover == 0) ? 5 : 2;
        int ep_from_r = (mover == 0) ? 4 : 3;
        int ep_orig_r = (mover == 0) ? 6 : 1;
        uint64_t mp = target.bb[mover][PT_P];
        while (mp) {
            int to = __builtin_ctzll(mp);
            mp &= mp - 1;
            if ((to >> 3) != ep_to_r) continue;
            int ef = to & 7;
            int cap_sq = ep_from_r * 8 + ef;
            int orig_sq = ep_orig_r * 8 + ef;
            if ((target.all & BB(cap_sq)) || (target.all & BB(orig_sq))) continue;
            for (int df : {-1, 1}) {
                int wf = ef + df;
                if (wf < 0 || wf >= 8) continue;
                int from = ep_from_r * 8 + wf;
                if (target.all & BB(from)) continue;
                Board y = target;
                y.stm = mover;
                y.remove(mover, PT_P, to);
                y.put(mover, PT_P, from);
                y.put(victim, PT_P, cap_sq);
                y.ep = to;
                get_superset_cr_masks(y, target.cr, cr_masks);
                for (uint8_t m : cr_masks) {
                    y.cr = m;
                    if (!accept_pred(y)) continue;
                    // Check unique pre-push board z (victim's pawn back on orig_sq, stm = victim)
                    Board z = y;
                    z.stm = victim;
                    z.ep = -1;
                    z.remove(victim, PT_P, cap_sq);
                    z.put(victim, PT_P, orig_sq);
                    if (!z.pure_static_valid()) continue;
                    if (use_c1 && z.is_c1()) continue;
                    if (use_castling_stm && z.violates_castling_stm()) continue;
                    // Apply EP capture y -> after
                    Board after = y;
                    after.remove(mover, PT_P, from);
                    after.remove(victim, PT_P, cap_sq);
                    after.put(mover, PT_P, to);
                    after.stm = victim;
                    after.ep = -1;
                    if (!after.in_check(mover) && after.equals_d1(target)) {
                        ++found;
                        if (stop_on_first) return found;
                    }
                }
            }
        }
    }

    // 3. Un-castling (only if target.ep == -1 and mover holds NO castling rights in target)
    if (target.ep < 0) {
        struct CSpec { int k_to, r_to, k_from, r_from, mid_b; uint8_t need_bit, clr_bits; };
        CSpec specs[2];
        if (mover == 0) {
            specs[0] = {6, 5, 4, 7, -1, CR_WK, uint8_t(CR_WK | CR_WQ)};
            specs[1] = {2, 3, 4, 0,  1, CR_WQ, uint8_t(CR_WK | CR_WQ)};
        } else {
            specs[0] = {62, 61, 60, 63, -1, CR_BK, uint8_t(CR_BK | CR_BQ)};
            specs[1] = {58, 59, 60, 56, 57, CR_BQ, uint8_t(CR_BK | CR_BQ)};
        }
        for (const auto &sp : specs) {
            if (target.cr & sp.clr_bits) continue;
            if (!(target.bb[mover][PT_K] & BB(sp.k_to))) continue;
            if (!(target.bb[mover][PT_R] & BB(sp.r_to))) continue;
            if ((target.all & BB(sp.k_from)) || (target.all & BB(sp.r_from))) continue;
            if (sp.mid_b >= 0 && (target.all & BB(sp.mid_b))) continue;
            Board y = target;
            y.stm = mover;
            y.ep = -1;
            y.remove(mover, PT_K, sp.k_to);
            y.remove(mover, PT_R, sp.r_to);
            y.put(mover, PT_K, sp.k_from);
            y.put(mover, PT_R, sp.r_from);
            // Transit squares k_from, r_to, k_to must NOT be attacked by victim in y!
            if (y.sq_attacked_by(sp.k_from, victim) || y.sq_attacked_by(sp.r_to, victim) || y.sq_attacked_by(sp.k_to, victim))
                continue;
            get_superset_cr_masks(y, target.cr, cr_masks);
            for (uint8_t m : cr_masks) {
                if (!(m & sp.need_bit)) continue;
                y.cr = m;
                if (!accept_pred(y)) continue;
                ++found;
                if (stop_on_first) return found;
            }
        }
    }

    return found;
}

void run_self_test() {
    std::printf("=== V-Q Layer 5 C++ Zero-Filter Retro Self-Test ===\n");
    struct TestCase { const char *name; const char *fen; bool expect_ge1; bool use_c1; };
    std::vector<TestCase> tests = {
        // Negative controls (MUST have 0 valid 1-ply preds)
        {"3-man home pawn check",     "8/8/8/8/8/3k4/2P5/4K3 b - -", false, true},
        {"3-man corner bishop",       "8/8/8/8/8/8/6k1/K6B b - -", false, true},
        {"3-man corner rook",         "8/8/8/8/8/8/K7/R1k5 b - -", false, true},
        {"W1a C1-descendant b2-b3+",  "8/8/8/8/3k4/1P6/8/B3K3 b - -", false, true},
        {"W1b C1-descendant b2-b4+",  "8/8/8/8/1P1k4/8/8/B3K3 b - -", false, true},
        {"W1c C1-descendant b2xa3+",  "8/8/8/8/3k4/P7/8/B3K3 b - -", false, true},
        {"W3 castling KRRvK K b",     "8/8/8/7k/8/8/8/R3K2R b K -", false, true},
        {"W4 castling KRvKB K w",     "8/8/1k6/b7/8/8/8/4K2R w K -", false, true},
        {"KRvKR 2-bit Kk w",          "4k2r/8/8/8/8/8/8/4K2R w Kk -", false, true},
        {"KPvKP EP illegal pre-push", "8/8/8/8/3pP3/5k2/8/K7 b - e3", false, true},
        {"KBBvK impossible dbl chk",  "8/8/1B3B2/8/3k4/8/8/K7 b - -", false, true},
        // Positive controls (MUST have >= 1 valid 1-ply pred!)
        {"Quiet king move",           "8/8/8/8/4k3/8/8/4K2Q b - -", true, true},
        {"W2 2-ply KB (has 5 1-ply)", "8/8/8/8/8/1k6/bP6/K7 b - -", true, true},
        {"W5 KRRvK prom dbl check",   "2Rk4/8/8/8/8/8/8/3R1K2 b - -", true, true},
        {"W6 KRvKR K w cap-prom",     "8/8/8/8/8/8/6k1/4K1rR w K -", true, true},
        {"W7 KRPvK K b 5-man disc",   "8/8/8/8/8/6Pk/8/4K2R b K -", true, true},
        {"5-man EP only pred",        "8/8/3P4/3k4/8/8/8/4K2R b - -", true, true},
        {"O-O landing pred",          "5k2/8/8/8/8/8/8/5RK1 b - -", true, true},
        {"KPvKP valid EP pred",       "8/8/8/3pP3/8/8/6k1/K7 w - d6", true, true},
        {"W1a WITHOUT C1 (has pred)", "8/8/8/8/3k4/1P6/8/B3K3 b - -", true, false},
        {"W1c WITHOUT C1 (5 preds)",  "8/8/8/8/3k4/P7/8/B3K3 b - -", true, false},
    };
    for (const auto &tc : tests) {
        Board b;
        assert(parse_fen4(tc.fen, b));
        int cnt = zero_filter_retro1(b, tc.use_c1, true, false);
        bool ok = tc.expect_ge1 ? (cnt >= 1) : (cnt == 0);
        std::printf("  [%-4s] %-28s -> preds=%3d  (%s)\n", ok ? "PASS" : "FAIL", tc.name, cnt, tc.fen);
        std::fflush(stdout);
        assert(ok);
    }
    // Explicit exact (y -> x) want_pred positive controls for EVERY FIDE move type!
    struct PairCase { const char *name; const char *y_fen; const char *x_fen; int exp; };
    std::vector<PairCase> pairs = {
        {"exact O-O",           "5k2/8/8/8/8/8/8/4K2R w K -",    "5k2/8/8/8/8/8/8/5RK1 b - -",    1},
        {"exact O-O-O",         "3k4/8/8/8/8/8/8/R3K3 w Q -",    "3k4/8/8/8/8/8/8/2KR4 b - -",    1},
        {"exact o-o",           "4k2r/8/8/8/8/8/8/5K2 b k -",    "5rk1/8/8/8/8/8/8/5K2 w - -",    1},
        {"exact o-o-o",         "r3k3/8/8/8/8/8/8/3K4 b q -",    "2kr4/8/8/8/8/8/8/3K4 w - -",    1},
        {"exact W 5-man EP",    "7k/8/8/3pP3/8/8/8/K5R1 w - d6",  "7k/8/3P4/8/8/8/8/K5R1 b - -",    1},
        {"exact B 5-man EP",    "7k/8/8/8/3pP3/8/8/K5R1 b - e3",  "7k/8/8/8/8/4p3/8/K5R1 w - -",    1},
        {"exact cap Q",         "7k/8/8/3q4/8/3R4/8/K7 w - -",   "7k/8/8/3R4/8/8/8/K7 b - -",     1},
        {"exact cap R",         "7k/8/8/3r4/8/3R4/8/K7 w - -",   "7k/8/8/3R4/8/8/8/K7 b - -",     1},
        {"exact cap B",         "7k/8/8/3b4/8/3R4/8/K7 w - -",   "7k/8/8/3R4/8/8/8/K7 b - -",     1},
        {"exact cap N",         "7k/8/8/3n4/8/3R4/8/K7 w - -",   "7k/8/8/3R4/8/8/8/K7 b - -",     1},
        {"exact cap P",         "7k/8/8/3p4/8/3R4/8/K7 w - -",   "7k/8/8/3R4/8/8/8/K7 b - -",     1},
        {"exact quiet prom",    "7k/3P4/8/8/8/8/8/K5R1 w - -",    "3Q3k/8/8/8/8/8/8/K5R1 b - -",    1},
        {"exact cap prom (W5)", "2nk4/3P4/8/8/8/8/8/3R1K2 w - -","2Rk4/8/8/8/8/8/8/3R1K2 b - -",  1},
        {"exact W6 cap-prom",   "8/8/8/8/8/8/6kp/4K1NR b K -",   "8/8/8/8/8/8/6k1/4K1rR w K -",   1},
        {"exact W7 5-man disc", "8/8/8/8/8/6nk/7P/4K2R w K -",   "8/8/8/8/8/6Pk/8/4K2R b K -",    1},
        {"KPvKP dbl-push noEP", "8/3p4/8/4P3/8/8/6k1/K7 b - -",  "8/8/8/3pP3/8/8/6k1/K7 w - -",   0},
        {"KPvKP dbl-push EP",   "8/3p4/8/4P3/8/8/6k1/K7 b - -",  "8/8/8/3pP3/8/8/6k1/K7 w - d6",  1},
    };
    for (const auto &pc : pairs) {
        Board y, x;
        assert(parse_fen4(pc.y_fen, y) && parse_fen4(pc.x_fen, x));
        int cnt = zero_filter_retro1(x, true, true, false, &y);
        bool ok = (cnt == pc.exp);
        std::printf("  [%-4s] %-24s -> match=%d (exp %d)\n", ok ? "PASS" : "FAIL", pc.name, cnt, pc.exp);
        std::fflush(stdout);
        assert(ok);
    }
    std::printf("ALL SELF-TESTS PASSED!\n");
}

} // namespace

int main(int argc, char **argv) {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    init_tables();

    std::string mode, path;
    int threads = 1;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--self-test") mode = "self-test";
        else if (a == "--audit-unreach" && i + 1 < argc) { mode = "unreach"; path = argv[++i]; }
        else if (a == "--audit-positive" && i + 1 < argc) { mode = "positive"; path = argv[++i]; }
        else if (a == "--audit-transitions" && i + 1 < argc) { mode = "transitions"; path = argv[++i]; }
        else if (a == "--threads" && i + 1 < argc) { threads = std::clamp(std::stoi(argv[++i]), 1, 2); }
    }

    if (mode.empty() || mode == "self-test") {
        run_self_test();
        return 0;
    }

    auto t0 = std::chrono::steady_clock::now();
    std::ifstream fh(path);
    if (!fh) {
        std::fprintf(stderr, "ERROR: cannot open %s\n", path.c_str());
        return 1;
    }

    std::vector<std::string> lines;
    std::string line;
    while (std::getline(fh, line)) {
        if (!line.empty() && line[0] != '#') lines.push_back(std::move(line));
    }

    std::atomic<size_t> next_i{0};
    std::atomic<uint64_t> failures{0};
    std::mutex print_mtx;

    auto worker = [&]() {
        bool expect_zero = (mode == "unreach");
        while (true) {
            size_t start = next_i.fetch_add(4096);
            if (start >= lines.size()) break;
            size_t end = std::min(start + 4096, lines.size());
            for (size_t idx = start; idx < end; ++idx) {
                const std::string &ln = lines[idx];
                if (mode == "unreach" || mode == "positive") {
                    Board b;
                    if (!parse_fen4(ln, b)) {
                        std::lock_guard<std::mutex> lk(print_mtx);
                        std::fprintf(stderr, "PARSE ERROR: %s\n", ln.c_str());
                        failures.fetch_add(1);
                        continue;
                    }
                    int cnt = zero_filter_retro1(b, true, true, true);
                    bool ok = expect_zero ? (cnt == 0) : (cnt >= 1);
                    if (!ok) {
                        uint64_t f = failures.fetch_add(1) + 1;
                        if (f <= 20) {
                            std::lock_guard<std::mutex> lk(print_mtx);
                            std::printf("FAILURE #%llu (%s): cnt=%d fen=%s\n",
                                        (unsigned long long)f, mode.c_str(), cnt, ln.c_str());
                        }
                    }
                } else if (mode == "transitions") {
                    size_t t1 = ln.find('\t');
                    size_t t2 = ln.find('\t', t1 + 1);
                    assert(t1 != std::string::npos && t2 != std::string::npos);
                    Board y, x;
                    assert(parse_fen4(ln.substr(0, t1), y) && parse_fen4(ln.substr(t2 + 1), x));
                    int cnt = zero_filter_retro1(x, false, false, true, &y);
                    if (cnt < 1) {
                        uint64_t f = failures.fetch_add(1) + 1;
                        if (f <= 20) {
                            std::lock_guard<std::mutex> lk(print_mtx);
                            std::printf("RETRO MISS #%llu: %s\n", (unsigned long long)f, ln.c_str());
                        }
                    }
                }
            }
        }
    };

    if (threads == 1) {
        worker();
    } else {
        std::thread th(worker);
        worker();
        th.join();
    }

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    uint64_t tot = lines.size(), fail = failures.load();
    std::printf("=== V-Q Layer 5/6 C++ Retro Audit (%s, threads=%d) ===\n", mode.c_str(), threads);
    std::printf("File: %s\n", path.c_str());
    std::printf("Checked: %llu | Failures: %llu | Elapsed: %.2f s\n",
                (unsigned long long)tot, (unsigned long long)fail, dt);
    return (fail == 0 && tot > 0) ? 0 : 2;
}
