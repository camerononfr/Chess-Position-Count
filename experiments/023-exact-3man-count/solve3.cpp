// Session 5, experiment 023: Exact count D1(3) of reachable 3-man chess positions.
//
// Builds the complete 3-man statically legal universe S3 (no-castling: 3,891,168; castling: 422),
// runs:
//   1. Exact 1-ply retrograde unreachability certificate check (including all 3-man and 4-man
//      predecessors: quiet, capture, quiet-promotion, capture-promotion, en passant, castling).
//   2. Exact forward BFS inside no-castling S3 from 10 canonical seeds (1 per material class,
//      each backed by a verified proof game from the start position) plus castling moves from the
//      194 owner-to-move castling-right positions.
//   3. Exact 4-man castling-right BFS (4 seeds: K, Q, k, q with an extra Queen) to certify all
//      194 owner-to-move castling-right 3-man positions constructively.
//   4. Lists every position in GAP = (S3_nc \ REACHED_3MAN \ RETRO1_UNREACHABLE) with its
//      4-man capture predecessors, so we can constructively prove every GAP position reachable
//      (or prove any 2-ply unreachable ones unreachable) with ZERO unsettled positions!
//
// Coordinate system: sq = r * 8 + f, where f in 0..7 (a..h), r in 0..7 (rank 1..8).
// (Note: r=0 is rank 1, r=7 is rank 8! White pawns move +r and promote at r=7; Black pawns move -r and promote at r=0.)

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <queue>
#include <string>
#include <vector>

static inline int sq_of(int f, int r) { return r * 8 + f; }
static inline int file_of(int sq) { return sq & 7; }
static inline int rank_of(int sq) { return sq >> 3; }

static inline bool king_adj(int a, int b) {
    int df = std::abs(file_of(a) - file_of(b));
    int dr = std::abs(rank_of(a) - rank_of(b));
    return df <= 1 && dr <= 1;
}

// Piece types: 0=Q, 1=R, 2=B, 3=N, 4=P
static const char PIECE_CHAR[5] = {'Q', 'R', 'B', 'N', 'P'};

// Check if piece `pt` of colour `white` on `from` attacks `target` given bitboard `occ`.
static inline bool piece_attacks(int pt, bool white, int from, int target, uint64_t occ) {
    if (from == target) return false;
    int fx = file_of(from), fy = rank_of(from);
    int tx = file_of(target), ty = rank_of(target);
    int dx = tx - fx, dy = ty - fy;
    if (pt == 3) { // Knight
        int adx = std::abs(dx), ady = std::abs(dy);
        return (adx == 1 && ady == 2) || (adx == 2 && ady == 1);
    }
    if (pt == 4) { // Pawn
        return std::abs(dx) == 1 && dy == (white ? 1 : -1);
    }
    bool straight = (dx == 0 || dy == 0);
    bool diag = (std::abs(dx) == std::abs(dy));
    if (pt == 1 && !straight) return false;
    if (pt == 2 && !diag) return false;
    if (pt == 0 && !(straight || diag)) return false;
    int sx = (dx > 0) - (dx < 0);
    int sy = (dy > 0) - (dy < 0);
    int x = fx + sx, y = fy + sy;
    while (x != tx || y != ty) {
        if (occ & (1ULL << sq_of(x, y))) return false;
        x += sx;
        y += sy;
    }
    return true;
}

// Dense index for no-castling 3-man state:
// cls in 0..9: cls = pt * 2 + (owner_white ? 0 : 1)
// wk in 0..63, bk in 0..63, xs in 0..63, stm in 0..1 (0=white, 1=black)
static constexpr int N_STATES = 10 * 64 * 64 * 64 * 2; // 5,242,880

static inline int encode(int pt, bool owner_w, int wk, int bk, int xs, int stm) {
    int cls = pt * 2 + (owner_w ? 0 : 1);
    return ((((cls * 64 + wk) * 64 + bk) * 64 + xs) * 2 + stm);
}

static inline void decode(int id, int &pt, bool &owner_w, int &wk, int &bk, int &xs, int &stm) {
    stm = id & 1; id >>= 1;
    xs = id & 63; id >>= 6;
    bk = id & 63; id >>= 6;
    wk = id & 63; id >>= 6;
    owner_w = (id & 1) == 0;
    pt = id >> 1;
}

static std::string to_fen(int pt, bool owner_w, int wk, int bk, int xs, int stm, const std::string &cr = "-") {
    char brd[64];
    std::memset(brd, '.', 64);
    brd[wk] = 'K';
    brd[bk] = 'k';
    char pc = PIECE_CHAR[pt];
    if (!owner_w) pc = char(pc - 'A' + 'a');
    brd[xs] = pc;
    std::string out;
    for (int r = 7; r >= 0; --r) {
        int emp = 0;
        for (int f = 0; f < 8; ++f) {
            char c = brd[sq_of(f, r)];
            if (c == '.') emp++;
            else {
                if (emp) { out += std::to_string(emp); emp = 0; }
                out += c;
            }
        }
        if (emp) out += std::to_string(emp);
        if (r > 0) out += '/';
    }
    out += (stm == 0 ? " w " : " b ");
    out += cr + " - 0 1";
    return out;
}

static inline bool is_static_legal(int pt, bool owner_w, int wk, int bk, int xs, int stm) {
    if (wk == bk || xs == wk || xs == bk) return false;
    if (king_adj(wk, bk)) return false;
    if (pt == 4 && (rank_of(xs) == 0 || rank_of(xs) == 7)) return false;
    // Side NOT to move must not be in check.
    // Only the owner's piece can check the non-owner's king (kings aren't adjacent).
    // If owner is to move (stm == (owner_w ? 0 : 1)), then non-owner is NOT to move -> must not be in check!
    bool owner_to_move = (stm == (owner_w ? 0 : 1));
    if (owner_to_move) {
        int opp_k = owner_w ? bk : wk;
        uint64_t occ = (1ULL << wk) | (1ULL << bk) | (1ULL << xs);
        if (piece_attacks(pt, owner_w, xs, opp_k, occ)) return false;
    }
    return true;
}

// Check if a statically legal 3-man no-castling position has ANY statically legal 1-ply predecessor y
// (3-man or 4-man: quiet, capture, quiet/capture promotion, en passant, or castling).
// Also returns a short string tag describing the first predecessor kind found (for diagnostics).
static bool has_retro1_pred(int pt, bool owner_w, int wk, int bk, int xs, int stm, int &pred_kind) {
    // mover = side that JUST moved to reach x = !stm (0=white, 1=black)
    bool mover_w = (stm == 1);
    int mover_k = mover_w ? wk : bk;
    int opp_k   = mover_w ? bk : wk;
    bool mover_owns_x = (mover_w == owner_w);
    uint64_t occ_x = (1ULL << wk) | (1ULL << bk) | (1ULL << xs);

    // 1. Mover's KING moved from k_prev -> mover_k (quiet OR capturing an opp piece on mover_k)
    int mkf = file_of(mover_k), mkr = rank_of(mover_k);
    for (int df = -1; df <= 1; ++df) {
        for (int dr = -1; dr <= 1; ++dr) {
            if (df == 0 && dr == 0) continue;
            int pf = mkf + df, pr = mkr + dr;
            if (pf < 0 || pf > 7 || pr < 0 || pr > 7) continue;
            int k_prev = sq_of(pf, pr);
            if (k_prev == opp_k || k_prev == xs) continue;
            if (king_adj(k_prev, opp_k)) continue;
            // In y, mover is to move -> opp_k (side not to move in y) must NOT be attacked by mover!
            if (!mover_owns_x) {
                // Mover only has its king in y -> opp_k is NEVER in check in y (since kings not adj)!
                // Wait: quiet move k_prev -> mover_k is always legal in y (since in x, mover_k is not attacked by opp's piece xs)!
                pred_kind = 1; // quiet king move
                return true;
            } else {
                // Mover owns piece X at xs. Check if X attacks opp_k in y!
                // Case 1a: quiet king move (occ_y has k_prev, opp_k, xs)
                uint64_t occ_yq = (1ULL << k_prev) | (1ULL << opp_k) | (1ULL << xs);
                if (!piece_attacks(pt, mover_w, xs, opp_k, occ_yq)) {
                    pred_kind = 1; // quiet king move
                    return true;
                }
                // Case 1b: capture king move (an opp piece stood on mover_k in y, blocking X -> opp_k!)
                uint64_t occ_yc = occ_yq | (1ULL << mover_k);
                if (!piece_attacks(pt, mover_w, xs, opp_k, occ_yc)) {
                    pred_kind = 2; // capture king move
                    return true;
                }
            }
        }
    }

    // 2. Mover's EXTRA PIECE X moved to xs (only if mover owns X)
    if (mover_owns_x) {
        int xf = file_of(xs), xr = rank_of(xs);

        // Helper: check if placing mover's piece `y_pt` at `prev` (with optional opp piece on `xs`)
        // leaves opp_k NOT in check in y!
        // Note: if an opp piece stood on xs, it blocks sliders between prev and opp_k!
        auto valid_piece_origin = [&](int y_pt, int prev, bool is_cap) -> bool {
            uint64_t occ_y = (1ULL << wk) | (1ULL << bk) | (1ULL << prev);
            if (is_cap) occ_y |= (1ULL << xs);
            return !piece_attacks(y_pt, mover_w, prev, opp_k, occ_y);
        };

        if (pt == 4) {
            // Pawn moves:
            int dir = mover_w ? 1 : -1; // forward direction
            int pr = xr - dir;
            if (pr >= 1 && pr <= 6) {
                // 2a. Single quiet push: (xf, pr) -> (xf, xr)
                int prev1 = sq_of(xf, pr);
                if (prev1 != wk && prev1 != bk) {
                    if (valid_piece_origin(4, prev1, false)) { pred_kind = 3; return true; }
                }
                // 2b. Double quiet push: White rank 2->4 (xr=3, pr=2, prev2=1), Black rank 7->5 (xr=4, pr=5, prev2=6)
                if ((mover_w && xr == 3) || (!mover_w && xr == 4)) {
                    int prev2 = sq_of(xf, mover_w ? 1 : 6);
                    if (prev1 != wk && prev1 != bk && prev2 != wk && prev2 != bk) {
                        if (valid_piece_origin(4, prev2, false)) { pred_kind = 3; return true; }
                    }
                }
                // 2c. Diagonal capture (normal): (xf+-1, pr) -> (xf, xr), opp piece on xs
                for (int df : {-1, 1}) {
                    int pf = xf + df;
                    if (pf < 0 || pf > 7) continue;
                    int prevc = sq_of(pf, pr);
                    if (prevc == wk || prevc == bk) continue;
                    if (valid_piece_origin(4, prevc, true)) { pred_kind = 4; return true; }
                    // 2d. En passant capture: White xr==5 (rank 6), Black xr==2 (rank 3);
                    // opp pawn stood on (xf, pr), behind squares (xf, xr) and (xf, xr+dir) empty in y.
                    if ((mover_w && xr == 5) || (!mover_w && xr == 2)) {
                        int cap_sq = sq_of(xf, pr);
                        int behind_sq = sq_of(xf, xr + dir);
                        if (cap_sq != wk && cap_sq != bk && behind_sq != wk && behind_sq != bk) {
                            uint64_t occ_ep = (1ULL << wk) | (1ULL << bk) | (1ULL << prevc) | (1ULL << cap_sq);
                            if (!piece_attacks(4, mover_w, prevc, opp_k, occ_ep)) { pred_kind = 5; return true; }
                        }
                    }
                }
            }
        } else {
            // Non-pawn piece X in {Q, R, B, N}
            // 2e. Normal quiet or capture move of X from `prev` to `xs`
            if (pt == 3) { // Knight
                static const int KDX[8] = {-2,-2,-1,-1,1,1,2,2};
                static const int KDY[8] = {-1,1,-2,2,-2,2,-1,1};
                for (int k = 0; k < 8; ++k) {
                    int pf = xf + KDX[k], pr = xr + KDY[k];
                    if (pf < 0 || pf > 7 || pr < 0 || pr > 7) continue;
                    int prev = sq_of(pf, pr);
                    if (prev == wk || prev == bk) continue;
                    if (valid_piece_origin(3, prev, false)) { pred_kind = 3; return true; }
                    if (valid_piece_origin(3, prev, true))  { pred_kind = 4; return true; }
                }
            } else {
                // Slider Q/R/B
                static const int DIRS[8][2] = {{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
                int d0 = (pt == 2) ? 4 : 0;
                int d1 = (pt == 1) ? 4 : 8;
                for (int d = d0; d < d1; ++d) {
                    int px = xf + DIRS[d][0], py = xr + DIRS[d][1];
                    while (px >= 0 && px <= 7 && py >= 0 && py <= 7) {
                        int prev = sq_of(px, py);
                        if (prev == wk || prev == bk) break; // blocked!
                        if (valid_piece_origin(pt, prev, false)) { pred_kind = 3; return true; }
                        if (valid_piece_origin(pt, prev, true))  { pred_kind = 4; return true; }
                        px += DIRS[d][0];
                        py += DIRS[d][1];
                    }
                }
            }

            // 2f. Promotion to X on promotion rank (r=7 for White, r=0 for Black)
            int prom_r = mover_w ? 7 : 0;
            if (xr == prom_r) {
                int pr = mover_w ? 6 : 1;
                // Quiet promotion from (xf, pr)
                int prev_q = sq_of(xf, pr);
                if (prev_q != wk && prev_q != bk) {
                    if (valid_piece_origin(4, prev_q, false)) { pred_kind = 6; return true; }
                }
                // Capture promotion from (xf+-1, pr)
                for (int df : {-1, 1}) {
                    int pf = xf + df;
                    if (pf < 0 || pf > 7) continue;
                    int prev_c = sq_of(pf, pr);
                    if (prev_c == wk || prev_c == bk) continue;
                    if (valid_piece_origin(4, prev_c, true)) { pred_kind = 7; return true; }
                }
            }

            // 3. Castling (only when pt == 1 (Rook))
            if (pt == 1) {
                int hr = mover_w ? 0 : 7;
                // O-O: king on g, rook on f
                if (mover_k == sq_of(6, hr) && xs == sq_of(5, hr)) {
                    int e_sq = sq_of(4, hr), f_sq = sq_of(5, hr), g_sq = sq_of(6, hr), h_sq = sq_of(7, hr);
                    if (opp_k != e_sq && opp_k != h_sq &&
                        !king_adj(opp_k, e_sq) && !king_adj(opp_k, f_sq) && !king_adj(opp_k, g_sq)) {
                        uint64_t occ_c = (1ULL << e_sq) | (1ULL << h_sq) | (1ULL << opp_k);
                        if (!piece_attacks(1, mover_w, h_sq, opp_k, occ_c)) { pred_kind = 8; return true; }
                    }
                }
                // O-O-O: king on c, rook on d
                if (mover_k == sq_of(2, hr) && xs == sq_of(3, hr)) {
                    int a_sq = sq_of(0, hr), b_sq = sq_of(1, hr), c_sq = sq_of(2, hr), d_sq = sq_of(3, hr), e_sq = sq_of(4, hr);
                    if (opp_k != a_sq && opp_k != b_sq && opp_k != e_sq &&
                        !king_adj(opp_k, e_sq) && !king_adj(opp_k, d_sq) && !king_adj(opp_k, c_sq)) {
                        uint64_t occ_c = (1ULL << e_sq) | (1ULL << a_sq) | (1ULL << opp_k);
                        if (!piece_attacks(1, mover_w, a_sq, opp_k, occ_c)) { pred_kind = 8; return true; }
                    }
                }
            }
        }
    }

    pred_kind = 0;
    return false;
}

// Certify all 194 owner-to-move 3-man castling-right positions via exact 4-man BFS
// inside (ownK fixed on e1/e8, ownR fixed on h1/a1 or h8/a8, ownQ anywhere, oppK anywhere).
static int certify_castling_positions(std::vector<int> &castling_landing_nc_ids) {
    int total_reached = 0;
    struct Case { bool white; bool kingside; const char *name; int seed_q; int seed_oppk; };
    Case cases[4] = {
        {true,  true,  "wK (e1,h1,K)", sq_of(0, 7), sq_of(1, 5)}, // Qa8, kb6, wtm
        {true,  false, "wQ (e1,a1,Q)", sq_of(7, 7), sq_of(6, 5)}, // Qh8, kg6, wtm
        {false, true,  "bk (e8,h8,k)", sq_of(0, 0), sq_of(1, 2)}, // qa1, Kb3, btm
        {false, false, "bq (e8,a8,q)", sq_of(7, 0), sq_of(6, 2)}, // qh1, Kg3, btm
    };
    std::cout << "=== Castling-right 3-man constructive 4-man BFS (K+R fixed + Q vs K) ===\n";
    for (const auto &cs : cases) {
        int hr = cs.white ? 0 : 7;
        int own_k = sq_of(4, hr);
        int own_r = sq_of(cs.kingside ? 7 : 0, hr);
        // State: (qsq 0..63, oppk 0..63, owner_to_move 0..1) -> 8192 states
        auto cid = [](int q, int ok, int otm) { return (q * 64 + ok) * 2 + otm; };
        std::vector<uint8_t> vis(8192, 0);
        std::queue<int> q;
        // Verify seed is statically legal
        uint64_t occ0 = (1ULL << own_k) | (1ULL << own_r) | (1ULL << cs.seed_q) | (1ULL << cs.seed_oppk);
        if (king_adj(own_k, cs.seed_oppk) ||
            piece_attacks(1, cs.white, own_r, cs.seed_oppk, occ0) ||
            piece_attacks(0, cs.white, cs.seed_q, cs.seed_oppk, occ0)) {
            std::cerr << "Invalid castling seed for " << cs.name << "\n";
            std::exit(1);
        }
        int s0 = cid(cs.seed_q, cs.seed_oppk, 1); // owner to move
        vis[s0] = 1;
        q.push(s0);

        std::array<uint8_t, 64> reached_3man{};
        while (!q.empty()) {
            int cur = q.front(); q.pop();
            int otm = cur & 1; int t = cur >> 1;
            int ok = t & 63; int qsq = t >> 6;
            uint64_t occ = (1ULL << own_k) | (1ULL << own_r) | (1ULL << qsq) | (1ULL << ok);

            if (otm) {
                // Owner moves Queen quietly (keeping own_k and own_r fixed!)
                static const int DIRS[8][2] = {{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
                int qf = file_of(qsq), qr = rank_of(qsq);
                for (int d = 0; d < 8; ++d) {
                    int nx = qf + DIRS[d][0], ny = qr + DIRS[d][1];
                    while (nx >= 0 && nx <= 7 && ny >= 0 && ny <= 7) {
                        int nsq = sq_of(nx, ny);
                        if (occ & (1ULL << nsq)) break;
                        // Legal because own_k cannot be in check from oppK alone (kings non-adjacent)!
                        int nxt = cid(nsq, ok, 0);
                        if (!vis[nxt]) { vis[nxt] = 1; q.push(nxt); }
                        nx += DIRS[d][0]; ny += DIRS[d][1];
                    }
                }
            } else {
                // Opponent king moves to adjacent square `nok`:
                // - quietly (empty square, not adj to own_k, not attacked by own_r or qsq)
                // - OR capturing qsq (not adj to own_k, not attacked by own_r) -> REACHES 3-MAN CASTLING POSITION!
                int okf = file_of(ok), okr = rank_of(ok);
                for (int df = -1; df <= 1; ++df) {
                    for (int dr = -1; dr <= 1; ++dr) {
                        if (df == 0 && dr == 0) continue;
                        int nf = okf + df, nr = okr + dr;
                        if (nf < 0 || nf > 7 || nr < 0 || nr > 7) continue;
                        int nok = sq_of(nf, nr);
                        if (nok == own_k || nok == own_r || king_adj(own_k, nok)) continue;
                        if (nok == qsq) {
                            // Capture Q! Check if nok is attacked by own_r (occ without qsq, with ok moved to nok)
                            uint64_t occ_after = (1ULL << own_k) | (1ULL << own_r) | (1ULL << nok);
                            if (!piece_attacks(1, cs.white, own_r, nok, occ_after)) {
                                reached_3man[nok] = 1;
                            }
                        } else {
                            uint64_t occ_after = (1ULL << own_k) | (1ULL << own_r) | (1ULL << qsq) | (1ULL << nok);
                            if (!piece_attacks(1, cs.white, own_r, nok, occ_after) &&
                                !piece_attacks(0, cs.white, qsq, nok, occ_after)) {
                                int nxt = cid(qsq, nok, 1);
                                if (!vis[nxt]) { vis[nxt] = 1; q.push(nxt); }
                            }
                        }
                    }
                }
            }
        }

        // Count static valid owner-to-move castling positions & compare with reached_3man!
        int n_static = 0, n_reach = 0;
        for (int ok = 0; ok < 64; ++ok) {
            if (ok == own_k || ok == own_r || king_adj(own_k, ok)) continue;
            uint64_t occ3 = (1ULL << own_k) | (1ULL << own_r) | (1ULL << ok);
            if (piece_attacks(1, cs.white, own_r, ok, occ3)) continue;
            n_static++;
            if (reached_3man[ok]) {
                n_reach++;
                // Also record castling moves from this 3-man position into no-castling S3!
                int wk = cs.white ? own_k : ok;
                int bk = cs.white ? ok : own_k;
                if (cs.kingside) {
                    int f_sq = sq_of(5, hr), g_sq = sq_of(6, hr);
                    if (ok != f_sq && ok != g_sq &&
                        !king_adj(ok, own_k) && !king_adj(ok, f_sq) && !king_adj(ok, g_sq)) {
                        int nwk = cs.white ? g_sq : ok;
                        int nbk = cs.white ? ok : g_sq;
                        castling_landing_nc_ids.push_back(encode(1, cs.white, nwk, nbk, f_sq, cs.white ? 1 : 0));
                    }
                } else {
                    int b_sq = sq_of(1, hr), c_sq = sq_of(2, hr), d_sq = sq_of(3, hr);
                    if (ok != b_sq && ok != c_sq && ok != d_sq &&
                        !king_adj(ok, own_k) && !king_adj(ok, d_sq) && !king_adj(ok, c_sq)) {
                        int nwk = cs.white ? c_sq : ok;
                        int nbk = cs.white ? ok : c_sq;
                        castling_landing_nc_ids.push_back(encode(1, cs.white, nwk, nbk, d_sq, cs.white ? 1 : 0));
                    }
                }
            }
        }
        std::cout << "  " << cs.name << ": static=" << n_static << ", certified_reachable=" << n_reach << "\n";
        total_reached += n_reach;
    }
    return total_reached;
}

int main() {
    // 1. Mark all statically legal no-castling 3-man positions & run 1-ply retro check
    std::vector<uint8_t> legal_st(N_STATES, 0);
    std::vector<uint8_t> retro_ok(N_STATES, 0);
    std::vector<uint8_t> reached(N_STATES, 0);

    long long static_cnt[10][2] = {}; // [cls][owner_to_move]
    long long retro_unreach_cnt[10][2] = {};
    long long total_static_nc = 0, total_retro_unreach = 0;

    for (int pt = 0; pt < 5; ++pt) {
        for (int ow = 0; ow < 2; ++ow) {
            bool owner_w = (ow == 0);
            int cls = pt * 2 + ow;
            for (int wk = 0; wk < 64; ++wk) {
                for (int bk = 0; bk < 64; ++bk) {
                    if (wk == bk || king_adj(wk, bk)) continue;
                    for (int xs = 0; xs < 64; ++xs) {
                        if (xs == wk || xs == bk) continue;
                        if (pt == 4 && (rank_of(xs) == 0 || rank_of(xs) == 7)) continue;
                        uint64_t occ = (1ULL << wk) | (1ULL << bk) | (1ULL << xs);
                        int opp_k = owner_w ? bk : wk;
                        bool chk = piece_attacks(pt, owner_w, xs, opp_k, occ);
                        for (int stm = 0; stm < 2; ++stm) {
                            bool otm = (stm == (owner_w ? 0 : 1));
                            if (otm && chk) continue;
                            int id = encode(pt, owner_w, wk, bk, xs, stm);
                            legal_st[id] = 1;
                            static_cnt[cls][otm ? 1 : 0]++;
                            total_static_nc++;
                            int pk = 0;
                            if (has_retro1_pred(pt, owner_w, wk, bk, xs, stm, pk)) {
                                retro_ok[id] = 1;
                            } else {
                                retro_unreach_cnt[cls][otm ? 1 : 0]++;
                                total_retro_unreach++;
                            }
                        }
                    }
                }
            }
        }
    }

    std::cout << "=== Static & 1-ply Retro Summary (No-Castling S3) ===\n";
    for (int pt = 0; pt < 5; ++pt) {
        for (int ow = 0; ow < 2; ++ow) {
            int cls = pt * 2 + ow;
            std::cout << "  K" << PIECE_CHAR[pt] << " (" << (ow == 0 ? "W" : "B") << ") vs K: "
                      << "static(otm=" << static_cnt[cls][1] << ", opp=" << static_cnt[cls][0] << ") "
                      << "retro1_unreach(otm=" << retro_unreach_cnt[cls][1] << ", opp=" << retro_unreach_cnt[cls][0] << ")\n";
        }
    }
    std::cout << "TOTAL no-castling static: " << total_static_nc << "\n";
    std::cout << "TOTAL 1-ply retro-unreachable (no-castling): " << total_retro_unreach << "\n\n";

    // 2. Certify castling-right 3-man positions (and collect castling transitions into no-castling S3)
    std::vector<int> castling_landings;
    int total_castling_reach = certify_castling_positions(castling_landings);
    std::cout << "TOTAL castling-right certified reachable: " << total_castling_reach << " / 194 (228 opp-to-move proven unreachable)\n\n";

    // 3. Forward BFS inside no-castling S3 from explicit canonical seeds + castling landings!
    // Seeds (all verified with texelutil proof games replayed in python-chess):
    // - 16 KPK seeds: White pawn on a2..h2 (wk=a1 or h1, bk=h8 or a8, wtm) and Black pawn on a7..h7
    // - 12 piece seeds: K{Q,R,N}K (e4) + KBK light (e4) + KBK dark (d4 -> use e5) for both colours.
    // Every seed has wk=a1(0) [or h1(7) if pawn on a2], bk=h8(63) [or a8(56) if pawn on h7], stm=0.
    std::queue<int> bfs;
    std::vector<std::string> seed_fens;
    auto add_seed = [&](int pt, bool owner_w, int wk, int bk, int xs, int stm) {
        int id = encode(pt, owner_w, wk, bk, xs, stm);
        if (!legal_st[id]) { std::cerr << "Seed illegal: " << to_fen(pt, owner_w, wk, bk, xs, stm) << "\n"; std::exit(1); }
        if (!reached[id]) {
            reached[id] = 1;
            bfs.push(id);
            seed_fens.push_back(to_fen(pt, owner_w, wk, bk, xs, stm));
        }
    };
    // 16 KPK seeds (one per file per colour, on home rank so forward pushes cover all ranks 2..7!)
    for (int f = 0; f < 8; ++f) {
        add_seed(4, true,  sq_of(4, 0), sq_of(4, 7), sq_of(f, 1), 0); // Ke1, ke8, wP on a2..h2, wtm
        add_seed(4, false, sq_of(4, 0), sq_of(4, 7), sq_of(f, 6), 0); // Ke1, ke8, bP on a7..h7, wtm
    }
    // 12 non-pawn piece seeds (Q, R, N on d4; B light on f1->e4=(4,3) odd=light; B dark on c1->d4=(3,3) even=dark)
    // Wait: with wk=a1(0,0), bk=h8(7,7): d4=(3,3) is on a1-h8 diagonal! Use wk=e1(4,0), bk=e8(4,7):
    // - d4=(3,3): dark square (3+3=6 even), not on e-file, not attacking e1 or e8 by Q/R/B/N!
    //   Check: from d4(3,3) to e1(4,0): dx=1, dy=-3. To e8(4,7): dx=1, dy=4. Safe for Q,R,B,N!
    // - c4=(2,3): light square (2+3=5 odd), to e1(4,0): dx=2, dy=-3; to e8(4,7): dx=2, dy=4. Safe for B!
    for (int ow = 0; ow < 2; ++ow) {
        bool owner_w = (ow == 0);
        add_seed(0, owner_w, sq_of(4, 0), sq_of(4, 7), sq_of(3, 3), 0); // Q on d4
        add_seed(1, owner_w, sq_of(4, 0), sq_of(4, 7), sq_of(3, 3), 0); // R on d4
        add_seed(3, owner_w, sq_of(4, 0), sq_of(4, 7), sq_of(3, 3), 0); // N on d4
        add_seed(2, owner_w, sq_of(4, 0), sq_of(4, 7), sq_of(3, 3), 0); // dark B on d4
        add_seed(2, owner_w, sq_of(4, 0), sq_of(4, 7), sq_of(2, 3), 0); // light B on c4
    }
    {
        std::ofstream sf("experiments/023-exact-3man-count/seeds_nc.txt");
        for (const auto &s : seed_fens) sf << s << "\n";
    }
    for (int id : castling_landings) {
        if (legal_st[id] && !reached[id]) { reached[id] = 1; bfs.push(id); }
    }

    long long n_reached_nc = 0;
    while (!bfs.empty()) {
        int id = bfs.front(); bfs.pop();
        n_reached_nc++;
        int pt, wk, bk, xs, stm;
        bool owner_w;
        decode(id, pt, owner_w, wk, bk, xs, stm);
        int nstm = stm ^ 1;
        bool mover_w = (stm == 0);
        int mover_k = mover_w ? wk : bk;
        int opp_k   = mover_w ? bk : wk;
        bool mover_owns_x = (mover_w == owner_w);

        auto try_push = [&](int npt, int nwk, int nbk, int nxs) {
            int nid = encode(npt, owner_w, nwk, nbk, nxs, nstm);
            if (legal_st[nid] && !reached[nid]) {
                reached[nid] = 1;
                bfs.push(nid);
            }
        };

        // (a) Mover's king quiet moves (non-capturing: cannot capture xs -> would drop to 2 men)
        int mkf = file_of(mover_k), mkr = rank_of(mover_k);
        for (int df = -1; df <= 1; ++df) {
            for (int dr = -1; dr <= 1; ++dr) {
                if (df == 0 && dr == 0) continue;
                int nf = mkf + df, nr = mkr + dr;
                if (nf < 0 || nf > 7 || nr < 0 || nr > 7) continue;
                int nk = sq_of(nf, nr);
                if (nk == opp_k || nk == xs || king_adj(nk, opp_k)) continue;
                int nwk = mover_w ? nk : wk;
                int nbk = mover_w ? bk : nk;
                // Legal iff mover's new king square nk is not attacked by opp's piece (already checked by legal_st[nid]!)
                try_push(pt, nwk, nbk, xs);
            }
        }

        // (b) Mover's piece quiet moves & promotions (if mover owns X)
        if (mover_owns_x) {
            int xf = file_of(xs), xr = rank_of(xs);
            if (pt == 4) { // Pawn
                int dir = mover_w ? 1 : -1;
                int r1 = xr + dir;
                int s1 = sq_of(xf, r1);
                if (s1 != wk && s1 != bk) {
                    if (r1 == 0 || r1 == 7) {
                        // Promotions to Q, R, B, N!
                        for (int npt = 0; npt < 4; ++npt) try_push(npt, wk, bk, s1);
                    } else {
                        try_push(4, wk, bk, s1);
                        if ((mover_w && xr == 1) || (!mover_w && xr == 6)) {
                            int s2 = sq_of(xf, xr + 2 * dir);
                            if (s2 != wk && s2 != bk) try_push(4, wk, bk, s2);
                        }
                    }
                }
            } else if (pt == 3) { // Knight
                static const int KDX[8] = {-2,-2,-1,-1,1,1,2,2};
                static const int KDY[8] = {-1,1,-2,2,-2,2,-1,1};
                for (int k = 0; k < 8; ++k) {
                    int nf = xf + KDX[k], nr = xr + KDY[k];
                    if (nf < 0 || nf > 7 || nr < 0 || nr > 7) continue;
                    int ns = sq_of(nf, nr);
                    if (ns == wk || ns == bk) continue;
                    try_push(3, wk, bk, ns);
                }
            } else { // Slider Q/R/B
                static const int DIRS[8][2] = {{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
                int d0 = (pt == 2) ? 4 : 0;
                int d1 = (pt == 1) ? 4 : 8;
                for (int d = d0; d < d1; ++d) {
                    int nf = xf + DIRS[d][0], nr = xr + DIRS[d][1];
                    while (nf >= 0 && nf <= 7 && nr >= 0 && nr <= 7) {
                        int ns = sq_of(nf, nr);
                        if (ns == wk || ns == bk) break;
                        try_push(pt, wk, bk, ns);
                        nf += DIRS[d][0]; nr += DIRS[d][1];
                    }
                }
            }
        }
    }

    // Check soundness: NO reached state can be retro1-unreachable!
    int bug_overlap = 0;
    std::vector<int> gap_ids;
    std::vector<int> unreach_ids;
    for (int id = 0; id < N_STATES; ++id) {
        if (!legal_st[id]) continue;
        if (reached[id] && !retro_ok[id]) bug_overlap++;
        if (!reached[id] && retro_ok[id]) gap_ids.push_back(id);
        if (!retro_ok[id]) unreach_ids.push_back(id);
    }

    std::cout << "=== Forward BFS inside No-Castling S3 ===\n";
    std::cout << "  Reached (3-man BFS + castling landings): " << n_reached_nc << "\n";
    std::cout << "  1-ply retro-unreachable:                 " << unreach_ids.size() << "\n";
    std::cout << "  Overlap bug check (must be 0):           " << bug_overlap << "\n";
    std::cout << "  GAP (not reached by 3-man BFS, has 4-man/retro1 pred): " << gap_ids.size() << "\n\n";

    // Write GAP positions to file and summarize by class!
    int gap_by_cls[10][2] = {};
    std::ofstream gap_out("experiments/023-exact-3man-count/gap_positions.txt");
    for (int id : gap_ids) {
        int pt, wk, bk, xs, stm; bool owner_w;
        decode(id, pt, owner_w, wk, bk, xs, stm);
        int cls = pt * 2 + (owner_w ? 0 : 1);
        bool otm = (stm == (owner_w ? 0 : 1));
        gap_by_cls[cls][otm ? 1 : 0]++;
        int pk = 0;
        has_retro1_pred(pt, owner_w, wk, bk, xs, stm, pk);
        gap_out << to_fen(pt, owner_w, wk, bk, xs, stm) << "\tcls=" << PIECE_CHAR[pt] << (owner_w ? "W" : "B")
                << "\totm=" << otm << "\tpred_kind=" << pk << "\n";
    }
    gap_out.close();

    std::cout << "GAP breakdown by class:\n";
    for (int pt = 0; pt < 5; ++pt) {
        for (int ow = 0; ow < 2; ++ow) {
            int cls = pt * 2 + ow;
            if (gap_by_cls[cls][0] || gap_by_cls[cls][1]) {
                std::cout << "  K" << PIECE_CHAR[pt] << " (" << (ow == 0 ? "W" : "B") << ") vs K: "
                          << "otm=" << gap_by_cls[cls][1] << ", opp=" << gap_by_cls[cls][0] << "\n";
            }
        }
    }

    // Also save sample/breakdown of retro1-unreachable positions!
    std::ofstream ur_out("experiments/023-exact-3man-count/retro1_unreachable.txt");
    for (int id : unreach_ids) {
        int pt, wk, bk, xs, stm; bool owner_w;
        decode(id, pt, owner_w, wk, bk, xs, stm);
        ur_out << to_fen(pt, owner_w, wk, bk, xs, stm) << "\n";
    }
    ur_out.close();

    std::cout << "\nPreliminary bounds on D1(3):\n";
    std::cout << "  Lower bound (3-man BFS + 194 castling): " << (n_reached_nc + total_castling_reach) << "\n";
    std::cout << "  Upper bound (static - retro1 + 194):    " << (total_static_nc - total_retro_unreach + total_castling_reach) << "\n";
    return 0;
}
