// Experiment 035: Native C++ Bitboard Weighted A* 5-Man & 6-Man Steerer + Hub Planner
//
// Modes:
//   1. --plan-hubs --targets <targets.tsv> --out <needed_hubs.tsv> [--cap-mode <normal|all|6man>]
//        For every target 4-man position x (line: "<tag>\t<fen4>"), enumerates its cleanest
//        statically legal 5-man (or 6-man if needed) capture/cap-prom/EP predecessors y -> x,
//        and emits all distinct canonical hub_keys required (with a sample board y per key).
//   2. --steer --hubs <hubs.tsv> --targets <targets.tsv> --out <certs.tsv> --failed <failed.tsv>
//              [--threads <1|2>] [--max-nodes <15000>] [--allow-6man]
//        For every target x, tries its cleanest 5-man (and optionally 6-man) predecessors y
//        matching an available hub, runs native C++ bitboard weighted A* quiet steering
//        (with 1-ply and 2-ply quiet reverse fallback!), and writes:
//          <tag>\t<fen4>\t<hub_id>\t<space-separated suffix+last UCI moves>
//        Every single output suffix is then independently replayed 100% in python-chess 1.11.2!
//   3. --retro-depth <d> --targets <targets.tsv> --out-unreach <u.tsv> --out-rem <rem.tsv>
//        Runs exact depth-d retro check (d=3, 4, ...) on a hard tail!

#include "common4.hpp"
#include <atomic>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <mutex>
#include <queue>
#include <set>
#include <sstream>
#include <thread>
#include <unordered_map>

using namespace d14;

// Canonical hub_key string uniquely capturing ALL quiet-move invariants of a SmallBoard y:
//   - castling mask cr (0..15)
//   - sorted White non-king invariants: Q, R (or R@h1/R@a1 if cr-locked), B_L/B_D, N, P_f (file 0..7)
//   - sorted Black non-king invariants: same
//   - swapped opposite-colour pawns on same file f: records min black rank r (1..5)
//   - doubled same-colour pawns on same file f: naturally appears as two P_f entries!
static std::string compute_hub_key(const SmallBoard &b) {
    std::vector<std::string> wp, bp;
    int wp_rank_by_f[8], bp_rank_by_f[8];
    int wp_cnt_by_f[8]{}, bp_cnt_by_f[8]{};
    for (int f = 0; f < 8; ++f) { wp_rank_by_f[f] = 9; bp_rank_by_f[f] = -1; }

    for (int i = 0; i < b.n_other; ++i) {
        int s = b.sq[i], p = b.pt[i], c = b.col[i];
        std::string tok;
        if (p == PT_Q) tok = "Q";
        else if (p == PT_N) tok = "N";
        else if (p == PT_R) {
            bool locked = (c == 0 && (((b.cr & CR_WK) && s == SQ_H1) || ((b.cr & CR_WQ) && s == SQ_A1))) ||
                          (c == 1 && (((b.cr & CR_BK) && s == SQ_H8) || ((b.cr & CR_BQ) && s == SQ_A8)));
            tok = locked ? ("R@" + sq_to_str(s)) : "R";
        } else if (p == PT_B) {
            tok = sq_color(s) ? "BL" : "BD";
        } else if (p == PT_P) {
            int f = file_of(s), r = rank_of(s);
            tok = std::string("P") + char('a' + f);
            if (c == 0) { wp_cnt_by_f[f]++; wp_rank_by_f[f] = std::min(wp_rank_by_f[f], r); }
            else        { bp_cnt_by_f[f]++; bp_rank_by_f[f] = std::max(bp_rank_by_f[f], r); }
        }
        if (c == 0) wp.push_back(tok); else bp.push_back(tok);
    }
    std::sort(wp.begin(), wp.end());
    std::sort(bp.begin(), bp.end());

    // Check swapped opposite-colour pawns on any file f (wP strictly above bP!)
    std::vector<std::string> sw;
    for (int f = 0; f < 8; ++f) {
        if (wp_cnt_by_f[f] > 0 && bp_cnt_by_f[f] > 0 && wp_rank_by_f[f] > bp_rank_by_f[f]) {
            // Note: hub has bP on bp_rank_by_f[f] (actually wait: min b_rank of all bPs on file f!)
            // For 1 bP on file f, bp_rank_by_f[f] is exact!
            sw.push_back(std::string("SW") + char('a' + f) + std::to_string(bp_rank_by_f[f]));
        }
    }

    std::string key = "cr" + std::to_string(int(b.cr)) + "|W:";
    for (size_t i = 0; i < wp.size(); ++i) { if (i) key += ","; key += wp[i]; }
    key += "|B:";
    for (size_t i = 0; i < bp.size(); ++i) { if (i) key += ","; key += bp[i]; }
    if (!sw.empty()) {
        key += "|";
        for (size_t i = 0; i < sw.size(); ++i) { if (i) key += ","; key += sw[i]; }
    }
    return key;
}

// Compact canonical state key for A* visited map (up to 6 non-king pieces!)
struct StateKey {
    uint64_t lo = 0;
    uint64_t hi = 0;
    bool operator==(const StateKey &o) const { return lo == o.lo && hi == o.hi; }
};

struct StateKeyHash {
    size_t operator()(const StateKey &k) const {
        uint64_t x = k.lo ^ (k.hi * 0x9e3779b97f4a7c15ULL);
        x ^= x >> 30; x *= 0xbf58476d1ce4e5b9ULL;
        x ^= x >> 27; x *= 0x94d049bb133111ebULL;
        return size_t(x ^ (x >> 31));
    }
};

static inline StateKey make_state_key(const SmallBoard &b) {
    // Sort pieces by (col, pt, sq) into 10-bit entries: (col<<9)|(pt<<6)|sq
    uint16_t pcs[8];
    int n = std::min<int>(b.n_other, 8);
    for (int i = 0; i < n; ++i)
        pcs[i] = uint16_t((b.col[i] << 9) | (b.pt[i] << 6) | b.sq[i]);
    for (int i = 1; i < n; ++i) {
        uint16_t v = pcs[i];
        int j = i - 1;
        while (j >= 0 && pcs[j] > v) { pcs[j + 1] = pcs[j]; j--; }
        pcs[j + 1] = v;
    }
    uint64_t ep_enc = (b.ep_sq >= 0) ? uint64_t(b.ep_sq) : 64ULL;
    uint64_t lo = uint64_t(b.wk) | (uint64_t(b.bk) << 6) | (uint64_t(b.stm) << 12) |
                  (uint64_t(b.cr) << 13) | (ep_enc << 17) | (uint64_t(n) << 24);
    uint64_t hi = 0;
    for (int i = 0; i < n; ++i) {
        if (i < 3) lo |= uint64_t(pcs[i]) << (28 + 10 * i);
        else       hi |= uint64_t(pcs[i]) << (10 * (i - 3));
    }
    return StateKey{lo, hi};
}

static inline int piece_dist(int pt, int col, int s, int t) {
    if (s == t) return 0;
    int sf = file_of(s), sr = rank_of(s);
    int tf = file_of(t), tr = rank_of(t);
    if (pt == PT_K) return std::max(std::abs(sf - tf), std::abs(sr - tr));
    if (pt == PT_N) return TBL.knight_dist[s][t];
    if (pt == PT_R) return (sf == tf || sr == tr) ? 1 : 2;
    if (pt == PT_B) {
        if (sq_color(s) != sq_color(t)) return 999;
        return (std::abs(sf - tf) == std::abs(sr - tr)) ? 1 : 2;
    }
    if (pt == PT_Q) return (sf == tf || sr == tr || std::abs(sf - tf) == std::abs(sr - tr)) ? 1 : 2;
    if (pt == PT_P) {
        if (sf != tf) return 999;
        int d = (col == 0) ? (tr - sr) : (sr - tr);
        return (d >= 0) ? d : 999;
    }
    return 1;
}

// Compute weighted A* heuristic from cur -> goal (both have identical material!)
struct GoalInfo {
    uint8_t wk, bk, stm, cr;
    int8_t ep_sq;
    // Buckets by [col][pt] -> target squares (up to 4)
    uint8_t cnt[2][5]{};
    uint8_t tsq[2][5][4]{};

    static GoalInfo from(const SmallBoard &g) {
        GoalInfo gi{};
        gi.wk = g.wk; gi.bk = g.bk; gi.stm = g.stm; gi.cr = g.cr; gi.ep_sq = g.ep_sq;
        for (int i = 0; i < g.n_other; ++i) {
            int c = g.col[i], p = g.pt[i];
            gi.tsq[c][p][gi.cnt[c][p]++] = g.sq[i];
        }
        return gi;
    }

    int heur(const SmallBoard &b) const {
        int h = 2 * piece_dist(PT_K, 0, b.wk, wk) + 2 * piece_dist(PT_K, 1, b.bk, bk);
        uint8_t ccnt[2][5]{};
        uint8_t csq[2][5][4]{};
        for (int i = 0; i < b.n_other; ++i) {
            int c = b.col[i], p = b.pt[i];
            csq[c][p][ccnt[c][p]++] = b.sq[i];
        }
        static constexpr int W[5] = {1, 1, 1, 3, 3}; // Q, R, B, N, P
        for (int c = 0; c < 2; ++c) {
            for (int p = 0; p < 5; ++p) {
                int k = cnt[c][p];
                if (k == 0) continue;
                if (ccnt[c][p] != k) return 9999;
                if (k == 1) {
                    int d = piece_dist(p, c, csq[c][p][0], tsq[c][p][0]);
                    if (d >= 900) return 9999;
                    h += W[p] * d;
                } else if (k == 2) {
                    int d0 = piece_dist(p, c, csq[c][p][0], tsq[c][p][0]) + piece_dist(p, c, csq[c][p][1], tsq[c][p][1]);
                    int d1 = piece_dist(p, c, csq[c][p][0], tsq[c][p][1]) + piece_dist(p, c, csq[c][p][1], tsq[c][p][0]);
                    int d = std::min(d0, d1);
                    if (d >= 900) return 9999;
                    h += W[p] * d;
                } else if (k == 3) {
                    static constexpr int P3[6][3] = {{0,1,2},{0,2,1},{1,0,2},{1,2,0},{2,0,1},{2,1,0}};
                    int best = 9999;
                    for (int pi = 0; pi < 6; ++pi) {
                        int d = piece_dist(p, c, csq[c][p][0], tsq[c][p][P3[pi][0]]) +
                                piece_dist(p, c, csq[c][p][1], tsq[c][p][P3[pi][1]]) +
                                piece_dist(p, c, csq[c][p][2], tsq[c][p][P3[pi][2]]);
                        if (d < best) best = d;
                    }
                    if (best >= 900) return 9999;
                    h += W[p] * best;
                }
            }
        }
        if (b.cr != cr) h += 2;
        if (h == 0 && (b.stm != stm || b.ep_sq != ep_sq)) h = 1;
        return h;
    }
};

// Generate all strictly legal QUIET (non-capturing, non-promoting, non-castling) moves from `b`
// that preserve `want_cr` (and don't move any square in `fixed_mask`).
template <typename Fn>
static void gen_quiet_moves_preserving(const SmallBoard &b, uint8_t want_cr, uint64_t fixed_mask, Fn &&cb) {
    const int side = b.stm;
    const int opp = side ^ 1;
    const uint64_t occ = b.occ();
    const int my_k = (side == 0) ? b.wk : b.bk;
    const int opp_k = (side == 0) ? b.bk : b.wk;

    auto update_cr = [&](uint8_t cur_cr, int from_sq) -> uint8_t {
        if (from_sq == SQ_E1) cur_cr &= uint8_t(~(CR_WK | CR_WQ));
        else if (from_sq == SQ_H1) cur_cr &= uint8_t(~CR_WK);
        else if (from_sq == SQ_A1) cur_cr &= uint8_t(~CR_WQ);
        else if (from_sq == SQ_E8) cur_cr &= uint8_t(~(CR_BK | CR_BQ));
        else if (from_sq == SQ_H8) cur_cr &= uint8_t(~CR_BK);
        else if (from_sq == SQ_A8) cur_cr &= uint8_t(~CR_BQ);
        return cur_cr;
    };

    // 1. King quiet moves
    if (!((fixed_mask >> my_k) & 1ULL)) {
        uint8_t ncr = update_cr(b.cr, my_k);
        if ((ncr & want_cr) == want_cr) {
            uint64_t km = TBL.king_atk[my_k] & ~occ & ~TBL.king_atk[opp_k];
            while (km) {
                int nk = std::countr_zero(km); km &= km - 1;
                SmallBoard nb = b;
                nb.stm = uint8_t(opp);
                nb.cr = ncr;
                nb.ep_sq = -1;
                if (side == 0) nb.wk = uint8_t(nk); else nb.bk = uint8_t(nk);
                if (!nb.king_in_check(side, nb.occ())) {
                    cb(nb, uint16_t((my_k << 6) | nk));
                }
            }
        }
    }

    // 2. Non-king pieces quiet moves (no captures, no promotions)
    for (int i = 0; i < b.n_other; ++i) {
        if (b.col[i] != side) continue;
        int from = b.sq[i];
        if ((fixed_mask >> from) & 1ULL) continue;
        uint8_t ncr = update_cr(b.cr, from);
        if ((ncr & want_cr) != want_cr) continue;
        int p = b.pt[i];
        if (p == PT_P) {
            int dir = (side == 0) ? 1 : -1;
            int f = file_of(from), r = rank_of(from);
            int r1 = r + dir;
            if (r1 >= 1 && r1 <= 6) { // exclude promotions!
                int s1 = sq_of(f, r1);
                if (!((occ >> s1) & 1ULL)) {
                    SmallBoard nb = b;
                    nb.stm = uint8_t(opp); nb.cr = ncr; nb.ep_sq = -1;
                    nb.sq[i] = uint8_t(s1);
                    if (!nb.king_in_check(side, nb.occ())) {
                        cb(nb, uint16_t((from << 6) | s1));
                    }
                    // Double push
                    if ((side == 0 && r == 1) || (side == 1 && r == 6)) {
                        int s2 = sq_of(f, r + 2 * dir);
                        if (!((occ >> s2) & 1ULL)) {
                            SmallBoard nb2 = b;
                            nb2.stm = uint8_t(opp); nb2.cr = ncr; nb2.ep_sq = -1;
                            nb2.sq[i] = uint8_t(s2);
                            if (!nb2.king_in_check(side, nb2.occ())) {
                                // Exact D1 strict EP check!
                                if (nb2.has_strict_ep_capture(s1)) nb2.ep_sq = int8_t(s1);
                                cb(nb2, uint16_t((from << 6) | s2));
                            }
                        }
                    }
                }
            }
        } else {
            uint64_t pm = TBL.piece_attacks_bb(p, side, from, occ) & ~occ;
            while (pm) {
                int to = std::countr_zero(pm); pm &= pm - 1;
                SmallBoard nb = b;
                nb.stm = uint8_t(opp); nb.cr = ncr; nb.ep_sq = -1;
                nb.sq[i] = uint8_t(to);
                if (!nb.king_in_check(side, nb.occ())) {
                    cb(nb, uint16_t((from << 6) | to));
                }
            }
        }
    }
}

static bool steer_astar(const SmallBoard &start, const SmallBoard &goal, int max_nodes,
                        std::vector<std::string> &out_uci) {
    StateKey want_k = make_state_key(goal);
    StateKey start_k = make_state_key(start);
    if (start_k == want_k) { out_uci.clear(); return true; }

    GoalInfo gi = GoalInfo::from(goal);
    int h0 = gi.heur(start);
    if (h0 >= 9000) return false;

    uint64_t fixed_mask = 0;
    if (goal.cr & (CR_WK | CR_WQ)) fixed_mask |= (1ULL << SQ_E1);
    if (goal.cr & CR_WK) fixed_mask |= (1ULL << SQ_H1);
    if (goal.cr & CR_WQ) fixed_mask |= (1ULL << SQ_A1);
    if (goal.cr & (CR_BK | CR_BQ)) fixed_mask |= (1ULL << SQ_E8);
    if (goal.cr & CR_BK) fixed_mask |= (1ULL << SQ_H8);
    if (goal.cr & CR_BQ) fixed_mask |= (1ULL << SQ_A8);

    struct Node {
        SmallBoard b;
        int parent;
        uint16_t mv;
        uint16_t g;
    };
    struct PQItem {
        int f;
        uint16_t g;
        int idx;
        bool operator>(const PQItem &o) const {
            if (f != o.f) return f > o.f;
            return g > o.g;
        }
    };

    std::vector<Node> nodes;
    nodes.reserve(std::min(max_nodes + 64, 4096));
    nodes.push_back(Node{start, -1, 0, 0});

    std::unordered_map<StateKey, uint16_t, StateKeyHash> g_best;
    g_best.reserve(std::min(max_nodes * 2, 16384));
    g_best[start_k] = 0;

    std::priority_queue<PQItem, std::vector<PQItem>, std::greater<PQItem>> pq;
    pq.push(PQItem{3 * h0, 0, 0});

    int expanded = 0;
    while (!pq.empty() && expanded < max_nodes) {
        PQItem top = pq.top(); pq.pop();
        int idx = top.idx;
        StateKey k = make_state_key(nodes[idx].b);
        auto it = g_best.find(k);
        if (it != g_best.end() && top.g > it->second) continue;

        if (k == want_k) {
            out_uci.clear();
            int cur = idx;
            while (nodes[cur].parent >= 0) {
                uint16_t mv = nodes[cur].mv;
                out_uci.push_back(sq_to_str(mv >> 6) + sq_to_str(mv & 63));
                cur = nodes[cur].parent;
            }
            std::reverse(out_uci.begin(), out_uci.end());
            return true;
        }
        expanded++;

        SmallBoard cur_b = nodes[idx].b;
        uint16_t ng = uint16_t(top.g + 1);
        gen_quiet_moves_preserving(cur_b, goal.cr, fixed_mask, [&](const SmallBoard &nb, uint16_t mv) {
            if (int(nodes.size()) >= max_nodes * 4) return;
            StateKey nk = make_state_key(nb);
            auto nit = g_best.find(nk);
            if (nit != g_best.end() && ng >= nit->second) return;
            int h = gi.heur(nb);
            if (h >= 9000) return;
            g_best[nk] = ng;
            int nidx = int(nodes.size());
            nodes.push_back(Node{nb, idx, mv, ng});
            pq.push(PQItem{int(ng) + 3 * h, ng, nidx});
        });
    }
    return false;
}

// Quiet 1-ply reverse predecessors of a 5-man/6-man board (same material, non-pawn or pawn quiet!)
static std::vector<std::pair<SmallBoard, std::string>> quiet_rev_preds(const SmallBoard &g) {
    std::vector<std::tuple<int, SmallBoard, std::string>> cands;
    enumerate_1ply_preds(g, [&](const SmallBoard &y, const RetroMove &rm) -> bool {
        if (y.n_other != g.n_other || rm.prom >= 0 || rm.kind == 8 || rm.kind == 9) return false;
        if (y.cr != g.cr || y.ep_sq != -1) return false;
        int sc = 0;
        if (y.king_in_check(y.stm, y.occ())) sc += 100;
        if (rm.kind == 1) sc -= 10; // king moving away from cramped corner
        cands.push_back({sc, y, rm.to_uci()});
        return cands.size() >= 32;
    });
    std::sort(cands.begin(), cands.end(), [](const auto &a, const auto &b) {
        return std::get<0>(a) < std::get<0>(b);
    });
    std::vector<std::pair<SmallBoard, std::string>> out;
    for (size_t i = 0; i < std::min<size_t>(cands.size(), 8); ++i)
        out.push_back({std::get<1>(cands[i]), std::get<2>(cands[i])});
    return out;
}

static bool steer_with_fallback(const SmallBoard &hub, const SmallBoard &goal, int max_nodes,
                                std::vector<std::string> &out_uci) {
    if (steer_astar(hub, goal, max_nodes, out_uci)) return true;
    // 1-ply quiet reverse fallback (handles cramped corners & check traps!)
    auto r1 = quiet_rev_preds(goal);
    for (size_t i = 0; i < std::min<size_t>(r1.size(), 5); ++i) {
        if (steer_astar(hub, r1[i].first, max_nodes, out_uci)) {
            out_uci.push_back(r1[i].second);
            return true;
        }
    }
    // 2-ply quiet reverse fallback
    for (size_t i = 0; i < std::min<size_t>(r1.size(), 2); ++i) {
        auto r2 = quiet_rev_preds(r1[i].first);
        for (size_t j = 0; j < std::min<size_t>(r2.size(), 4); ++j) {
            if (steer_astar(hub, r2[j].first, max_nodes, out_uci)) {
                out_uci.push_back(r2[j].second);
                out_uci.push_back(r1[i].second);
                return true;
            }
        }
    }
    return false;
}

struct PredCand {
    int score;
    SmallBoard y;                  // 5-man or 6-man board to steer to (always ep_sq == -1!)
    std::vector<std::string> tail; // 1 or 2 UCI moves from y -> x
    std::string hkey;
};

// Enumerate clean 5-man (and optionally 6-man) capture/cap-prom/EP predecessors of 4-man `x`
static std::vector<PredCand> collect_entry_preds(const SmallBoard &x, bool allow_all_caps, bool allow_6man) {
    std::vector<PredCand> out;
    auto push_cand = [&](const SmallBoard &y, const std::vector<std::string> &tail, int base_sc) {
        if (y.ep_sq >= 0) {
            // Back up 1 more ply via unique double push z -> y!
            enumerate_1ply_preds(y, [&](const SmallBoard &z, const RetroMove &rmz) -> bool {
                int sc = base_sc + 150;
                if (z.king_in_check(z.stm, z.occ())) sc += 200;
                std::vector<std::string> t2;
                t2.push_back(rmz.to_uci());
                t2.insert(t2.end(), tail.begin(), tail.end());
                out.push_back(PredCand{sc, z, t2, compute_hub_key(z)});
                return true;
            });
            return;
        }
        int sc = base_sc;
        if (y.king_in_check(y.stm, y.occ())) sc += 200;
        // Penalize extra queens / same-colour bishops / doubled pawns / swapped pawns slightly so simple hubs win!
        std::string hk = compute_hub_key(y);
        if (hk.find("SW") != std::string::npos) sc += 50;
        out.push_back(PredCand{sc, y, tail, hk});
    };

    enumerate_1ply_preds(x, [&](const SmallBoard &y, const RetroMove &rm) -> bool {
        if (y.n_other <= x.n_other) return false; // skip 4-man quiet preds!
        if (!allow_all_caps && rm.cap_pt != PT_N && rm.kind != 5) return false;
        static constexpr int CAP_PEN[5] = {40, 30, 20, 0, 80}; // Q,R,B,N,P
        int sc = (rm.cap_pt >= 0 && rm.cap_pt < 5) ? CAP_PEN[rm.cap_pt] : 100;
        if (rm.kind == 7) sc += 60; // capture-promotion
        if (rm.kind == 5) sc += 120; // 5-man EP
        // Check if y itself has a 5-man quiet predecessor (if NOT, y might need 6-man entry!)
        bool has_5man_q = false;
        if (y.ep_sq < 0) {
            enumerate_1ply_preds(y, [&](const SmallBoard &z, const RetroMove &rmz) -> bool {
                if (z.n_other == y.n_other && rmz.prom < 0) { has_5man_q = true; return true; }
                return false;
            });
        } else {
            has_5man_q = true;
        }
        // Check if castling-right owner has >= 1 mobile non-pawn piece in y (otherwise y lacks waiting moves!)
        auto cr_owner_has_mobile_nonpawn = [](const SmallBoard &b) -> bool {
            if (b.cr == 0) return true;
            int owner = (b.cr & (CR_WK | CR_WQ)) ? 0 : 1;
            int kr = (owner == 0) ? SQ_H1 : SQ_H8;
            int qr = (owner == 0) ? SQ_A1 : SQ_A8;
            uint8_t kbit = (owner == 0) ? CR_WK : CR_BK;
            uint8_t qbit = (owner == 0) ? CR_WQ : CR_BQ;
            for (int i = 0; i < b.n_other; ++i) {
                if (b.col[i] != owner || b.pt[i] == PT_P) continue;
                if (b.pt[i] == PT_R && (((b.cr & kbit) && b.sq[i] == kr) || ((b.cr & qbit) && b.sq[i] == qr))) continue;
                return true;
            }
            return false;
        };
        bool need_6man = (!has_5man_q) || (!cr_owner_has_mobile_nonpawn(y));
        if (!need_6man) {
            push_cand(y, {rm.to_uci()}, sc);
        } else {
            // Penalize immobile-owner 5-man y so 6-man mobile-waiting-piece z wins!
            push_cand(y, {rm.to_uci()}, sc + 600);
            if (allow_6man) {
                enumerate_1ply_preds(y, [&](const SmallBoard &z, const RetroMove &rmz) -> bool {
                    if (z.n_other <= y.n_other) return false;
                    if (!allow_all_caps && rmz.cap_pt != PT_N) return false;
                    if (z.ep_sq >= 0) return false;
                    if (!cr_owner_has_mobile_nonpawn(z)) return false;
                    int sc2 = sc + 10 + ((rmz.cap_pt >= 0 && rmz.cap_pt < 5) ? CAP_PEN[rmz.cap_pt] : 80);
                    push_cand(z, {rmz.to_uci(), rm.to_uci()}, sc2);
                    return out.size() >= 96;
                });
            }
        }
        return false;
    });

    std::sort(out.begin(), out.end(), [](const PredCand &a, const PredCand &b) {
        return a.score < b.score;
    });
    return out;
}

int main(int argc, char **argv) {
    set_low_priority();
    TBL.init();

    std::string mode;
    std::string targets_path, hubs_path, out_path, nodes_path, failed_path, rem_path;
    int n_threads = 1;
    int max_nodes = 15000;
    int retro_depth = 3;
    bool allow_all_caps = false;
    bool allow_6man = false;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--plan-hubs") mode = "plan";
        else if (a == "--steer") mode = "steer";
        else if (a == "--steer-tree") mode = "steer-tree";
        else if (a == "--steer-exact") mode = "steer-exact";
        else if (a == "--retro-depth" && i + 1 < argc) { mode = "retro"; retro_depth = std::atoi(argv[++i]); }
        else if (a == "--targets" && i + 1 < argc) targets_path = argv[++i];
        else if (a == "--hubs" && i + 1 < argc) hubs_path = argv[++i];
        else if (a == "--out" && i + 1 < argc) out_path = argv[++i];
        else if (a == "--out-nodes" && i + 1 < argc) nodes_path = argv[++i];
        else if (a == "--failed" && i + 1 < argc) failed_path = argv[++i];
        else if (a == "--out-rem" && i + 1 < argc) rem_path = argv[++i];
        else if (a == "--threads" && i + 1 < argc) n_threads = std::min(2, std::max(1, std::atoi(argv[++i])));
        else if (a == "--max-nodes" && i + 1 < argc) max_nodes = std::atoi(argv[++i]);
        else if (a == "--all-caps") allow_all_caps = true;
        else if (a == "--allow-6man") allow_6man = true;
    }

    // Load targets: <tag>\t<fen4> (or gap_src_canon.tsv: scc_id\tscc_size\tfam\tslot\tscore\tfen4)
    struct Target { std::string tag, fen4; SmallBoard b; };
    std::vector<Target> targets;
    {
        std::ifstream fin(targets_path);
        if (!fin) { std::cerr << "ERROR: cannot open targets: " << targets_path << "\n"; return 1; }
        std::string line;
        while (std::getline(fin, line)) {
            if (line.empty()) continue;
            if (line.rfind("scc_id\t", 0) == 0) continue;
            size_t t = line.rfind('\t');
            std::string tag = (t == std::string::npos) ? "t" : line.substr(0, t);
            std::string fen = (t == std::string::npos) ? line : line.substr(t + 1);
            SmallBoard b;
            if (!SmallBoard::from_fen(fen, b) || !b.is_static_valid()) {
                std::cerr << "ERROR: invalid target FEN: " << fen << "\n"; return 1;
            }
            targets.push_back({tag, b.to_fen4(), b});
        }
    }

    if (mode == "retro") {
        std::ofstream fout_u(out_path);
        std::ofstream fout_r(rem_path);
        int nu = 0, nr = 0;
        for (const auto &tg : targets) {
            if (!has_retro_depth(tg.b, retro_depth)) {
                fout_u << retro_depth << "\t" << tg.tag << "\t" << tg.fen4 << "\n";
                nu++;
            } else {
                fout_r << tg.tag << "\t" << tg.fen4 << "\n";
                nr++;
            }
        }
        std::cout << "RETRO_DEPTH_" << retro_depth << ": total=" << targets.size()
                  << " unreach=" << nu << " rem=" << nr << "\n";
        return 0;
    }

    if (mode == "plan") {
        // For each target, find its top hub keys (preferring cap=N, falling back to all_caps / 6man if needed)
        std::map<std::string, std::string> key_to_sample_fen;
        int no_pred = 0;
        for (const auto &tg : targets) {
            auto cands = collect_entry_preds(tg.b, allow_all_caps, allow_6man);
            if (cands.empty() && !allow_all_caps) {
                cands = collect_entry_preds(tg.b, true, true);
            }
            if (cands.empty()) {
                no_pred++;
                continue;
            }
            // Pick best candidate (and if best has score >= 500, also try all_caps + 6man!)
            if (cands[0].score >= 500 && (!allow_all_caps || !allow_6man)) {
                auto c2 = collect_entry_preds(tg.b, true, true);
                if (!c2.empty() && c2[0].score < cands[0].score) cands = std::move(c2);
            }
            // Prefer an already-planned hub key among top 4 with similar score!
            int pick = 0;
            for (size_t k = 0; k < std::min<size_t>(cands.size(), 6); ++k) {
                if (cands[k].score <= cands[0].score + 20 && key_to_sample_fen.count(cands[k].hkey)) {
                    pick = int(k);
                    break;
                }
            }
            if (!key_to_sample_fen.count(cands[pick].hkey)) {
                key_to_sample_fen[cands[pick].hkey] = cands[pick].y.to_fen4();
            }
        }
        std::ofstream fout(out_path);
        for (const auto &[k, fen] : key_to_sample_fen) {
            fout << k << "\t" << fen << "\n";
        }
        std::cout << "PLAN_HUBS: targets=" << targets.size() << " distinct_hub_keys=" << key_to_sample_fen.size()
                  << " no_pred=" << no_pred << "\n";
        return 0;
    }

    if (mode == "steer") {
        // Load hubs: <hub_id>\t<hub_key>\t<hub_fen4>
        struct Hub { std::string id, key; SmallBoard b; };
        std::unordered_map<std::string, std::vector<Hub>> hubs_by_key;
        int n_hubs = 0;
        {
            std::ifstream hin(hubs_path);
            if (!hin) { std::cerr << "ERROR: cannot open hubs: " << hubs_path << "\n"; return 1; }
            std::string line;
            while (std::getline(hin, line)) {
                if (line.empty()) continue;
                size_t t1 = line.find('\t');
                size_t t2 = line.find('\t', t1 + 1);
                std::string hid = line.substr(0, t1);
                std::string hkey = line.substr(t1 + 1, t2 - t1 - 1);
                std::string hfen = line.substr(t2 + 1);
                SmallBoard hb;
                assert(SmallBoard::from_fen(hfen, hb) && hb.is_static_valid());
                hubs_by_key[hkey].push_back({hid, hkey, hb});
                n_hubs++;
            }
        }

        auto t0 = std::chrono::steady_clock::now();
        std::vector<std::string> results(targets.size());
        std::vector<uint8_t> ok_flags(targets.size(), 0);
        std::atomic<size_t> next_idx{0};
        std::atomic<int> solved_cnt{0};

        auto worker = [&]() {
            while (true) {
                size_t i = next_idx.fetch_add(1);
                if (i >= targets.size()) break;
                const auto &tg = targets[i];
                auto cands = collect_entry_preds(tg.b, true, allow_6man);
                bool solved = false;
                std::string out_line;
                int tried = 0;
                for (const auto &c : cands) {
                    auto it = hubs_by_key.find(c.hkey);
                    if (it == hubs_by_key.end()) continue;
                    tried++;
                    if (tried > 12) break;
                    for (const auto &hub : it->second) {
                        std::vector<std::string> suffix;
                        if (steer_with_fallback(hub.b, c.y, max_nodes, suffix)) {
                            std::ostringstream oss;
                            oss << tg.tag << "\t" << tg.fen4 << "\t" << hub.id << "\t";
                            bool first = true;
                            for (const auto &u : suffix) { if (!first) oss << ' '; oss << u; first = false; }
                            for (const auto &u : c.tail) { if (!first) oss << ' '; oss << u; first = false; }
                            out_line = oss.str();
                            solved = true;
                            break;
                        }
                    }
                    if (solved) break;
                }
                if (solved) {
                    results[i] = std::move(out_line);
                    ok_flags[i] = 1;
                    solved_cnt.fetch_add(1);
                }
            }
        };

        if (n_threads <= 1) worker();
        else { std::thread t1(worker), t2(worker); t1.join(); t2.join(); }

        std::ofstream fout(out_path);
        std::ofstream ffail(failed_path);
        int n_ok = 0, n_fail = 0;
        for (size_t i = 0; i < targets.size(); ++i) {
            if (ok_flags[i]) { fout << results[i] << "\n"; n_ok++; }
            else { ffail << targets[i].tag << "\t" << targets[i].fen4 << "\n"; n_fail++; }
        }
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::cout << "STEER5 DONE in " << std::fixed << std::setprecision(2) << dt
                  << "s (hubs=" << n_hubs << ", threads=" << n_threads << "): solved="
                  << n_ok << " / " << targets.size() << ", failed=" << n_fail << "\n";
        return 0;
    }

    if (mode == "steer-exact") {
        // Steer exact pairs: targets file has "<tag>\t<start_fen4>\t<goal_fen4>" (used to build exact mirror hubs!)
        std::ifstream fin(targets_path);
        std::ofstream fout(out_path);
        std::ofstream ffail(failed_path);
        std::string line;
        int ok = 0, fail = 0;
        while (std::getline(fin, line)) {
            if (line.empty()) continue;
            size_t t1 = line.find('\t');
            size_t t2 = line.find('\t', t1 + 1);
            std::string tag = line.substr(0, t1);
            std::string sfen = line.substr(t1 + 1, t2 - t1 - 1);
            std::string gfen = line.substr(t2 + 1);
            SmallBoard sb, gb;
            assert(SmallBoard::from_fen(sfen, sb) && SmallBoard::from_fen(gfen, gb));
            std::vector<std::string> suffix;
            if (steer_with_fallback(sb, gb, max_nodes, suffix)) {
                fout << tag << "\t";
                for (size_t i = 0; i < suffix.size(); ++i) { if (i) fout << ' '; fout << suffix[i]; }
                fout << "\n";
                ok++;
            } else {
                ffail << tag << "\t" << sfen << "\t" << gfen << "\n";
                fail++;
            }
        }
        std::cout << "STEER_EXACT: ok=" << ok << " fail=" << fail << "\n";
        return 0;
    }

    if (mode == "steer-tree") {
        // Tree-structured incremental 5-man/6-man steering (20x faster & 4x more compact certificates!)
        struct Hub { std::string id, key; SmallBoard b; };
        std::vector<Hub> hubs_vec;
        std::unordered_map<std::string, int> key_to_hub_idx;
        {
            std::ifstream hin(hubs_path);
            if (!hin) { std::cerr << "ERROR: cannot open hubs: " << hubs_path << "\n"; return 1; }
            std::string line;
            while (std::getline(hin, line)) {
                if (line.empty()) continue;
                size_t t1 = line.find('\t');
                size_t t2 = line.find('\t', t1 + 1);
                std::string hid = line.substr(0, t1);
                std::string hkey = line.substr(t1 + 1, t2 - t1 - 1);
                std::string hfen = line.substr(t2 + 1);
                SmallBoard hb;
                assert(SmallBoard::from_fen(hfen, hb) && hb.is_static_valid());
                int idx = int(hubs_vec.size());
                hubs_vec.push_back({hid, hkey, hb});
                if (!key_to_hub_idx.count(hkey)) key_to_hub_idx[hkey] = idx;
            }
        }
        auto t0 = std::chrono::steady_clock::now();

        // Assign each target to its cleanest available hub_idx!
        struct TaskItem {
            size_t orig_idx;
            int hub_idx;
            uint64_t sort_key;
            PredCand best_cand;
        };
        std::vector<std::vector<TaskItem>> buckets(hubs_vec.size());
        std::vector<size_t> unassigned;

        for (size_t i = 0; i < targets.size(); ++i) {
            auto cands = collect_entry_preds(targets[i].b, true, allow_6man);
            int chosen_h = -1;
            PredCand chosen_c;
            for (const auto &c : cands) {
                auto it = key_to_hub_idx.find(c.hkey);
                if (it != key_to_hub_idx.end()) {
                    chosen_h = it->second;
                    chosen_c = c;
                    break;
                }
            }
            if (chosen_h < 0) {
                unassigned.push_back(i);
            } else {
                // Sort key puts nearby boards consecutively: (bk, non-king pieces, wk, stm)
                // Wait: vary whichever king moves freely (wk for K+2vK btm, bk for wtm) in the LOW bits!
                const SmallBoard &y = chosen_c.y;
                uint64_t sk = 0;
                int free_k = (y.stm == 0) ? y.wk : y.bk;
                int fixed_k = (y.stm == 0) ? y.bk : y.wk;
                sk = uint64_t(fixed_k) << 42;
                for (int p = 0; p < std::min<int>(y.n_other, 4); ++p)
                    sk |= uint64_t(y.sq[p]) << (12 + 7 * p);
                sk |= uint64_t(free_k) << 2;
                sk |= uint64_t(y.stm);
                buckets[chosen_h].push_back(TaskItem{i, chosen_h, sk, std::move(chosen_c)});
            }
        }

        // Per-hub outputs (merged with contiguous global node IDs after parallel execution)
        struct LocalNode {
            int local_id;
            int local_parent; // -1 means parent is hubs_vec[h].id!
            std::string uci;
            std::string fen4;
        };
        struct LocalCert {
            size_t orig_idx;
            int local_node_id;
            std::string tail_uci;
        };
        std::vector<std::vector<LocalNode>> hub_nodes(hubs_vec.size());
        std::vector<std::vector<LocalCert>> hub_certs(hubs_vec.size());
        std::vector<std::vector<size_t>> hub_fails(hubs_vec.size());
        std::atomic<size_t> next_h{0};
        std::atomic<size_t> total_solved{0}, total_reused{0}, total_near{0}, total_from_hub{0};

        // Process largest buckets first for optimal 2-thread load balance!
        std::vector<size_t> hub_order(hubs_vec.size());
        for (size_t h = 0; h < hubs_vec.size(); ++h) hub_order[h] = h;
        std::sort(hub_order.begin(), hub_order.end(), [&](size_t a, size_t b) {
            return buckets[a].size() > buckets[b].size();
        });

        auto worker = [&]() {
            while (true) {
                size_t ord = next_h.fetch_add(1);
                if (ord >= hub_order.size()) break;
                size_t h = hub_order[ord];
                auto &items = buckets[h];
                if (items.empty()) continue;

                std::sort(items.begin(), items.end(), [](const TaskItem &a, const TaskItem &b) {
                    return a.sort_key < b.sort_key;
                });

                const SmallBoard &hub_b = hubs_vec[h].b;
                std::unordered_map<StateKey, int, StateKeyHash> visited_node;
                visited_node.reserve(items.size() * 2 + 16);
                visited_node[make_state_key(hub_b)] = -1; // -1 = hub root itself!

                struct CachedNode { int local_id; SmallBoard b; };
                std::vector<CachedNode> ring;
                ring.reserve(32);
                int ring_pos = 0;

                auto add_tree_node = [&](int parent_id, const SmallBoard &b, const std::vector<std::string> &path) -> int {
                    int nid = int(hub_nodes[h].size());
                    std::ostringstream oss;
                    for (size_t k = 0; k < path.size(); ++k) { if (k) oss << ' '; oss << path[k]; }
                    hub_nodes[h].push_back(LocalNode{nid, parent_id, oss.str(), b.to_fen4()});
                    visited_node[make_state_key(b)] = nid;
                    if (ring.size() < 24) ring.push_back(CachedNode{nid, b});
                    else { ring[ring_pos] = CachedNode{nid, b}; ring_pos = (ring_pos + 1) % 24; }
                    return nid;
                };

                auto join_tail = [](const std::vector<std::string> &t) {
                    std::ostringstream oss;
                    for (size_t k = 0; k < t.size(); ++k) { if (k) oss << ' '; oss << t[k]; }
                    return oss.str();
                };

                for (const auto &it : items) {
                    const SmallBoard &yg = it.best_cand.y;
                    StateKey yk = make_state_key(yg);
                    // 0. Exact tree-node reuse!
                    auto vit = visited_node.find(yk);
                    if (vit != visited_node.end()) {
                        hub_certs[h].push_back(LocalCert{it.orig_idx, vit->second, join_tail(it.best_cand.tail)});
                        total_reused.fetch_add(1);
                        total_solved.fetch_add(1);
                        continue;
                    }
                    // 1. Try steering from the nearest cached tree node (fast 2-6 ply step!)
                    GoalInfo gi = GoalInfo::from(yg);
                    int best_r = -1, best_h = 999999;
                    for (int r = 0; r < int(ring.size()); ++r) {
                        int hv = gi.heur(ring[r].b);
                        if (hv < best_h) { best_h = hv; best_r = r; }
                    }
                    std::vector<std::string> path;
                    bool ok = false;
                    int nid = -1;
                    if (best_r >= 0 && best_h <= 10) {
                        if (steer_astar(ring[best_r].b, yg, 400, path)) {
                            nid = add_tree_node(ring[best_r].local_id, yg, path);
                            ok = true;
                            total_near.fetch_add(1);
                        }
                    }
                    // 2. Fallback: direct fast steer from hub_b (in fast pass max_nodes<=5000: NO slow 14x reverse!)
                    if (!ok) {
                        bool ok2 = (max_nodes <= 5000)
                                   ? steer_astar(hub_b, yg, max_nodes, path)
                                   : steer_with_fallback(hub_b, yg, max_nodes, path);
                        if (ok2) {
                            nid = add_tree_node(-1, yg, path);
                            ok = true;
                            total_from_hub.fetch_add(1);
                        }
                    }
                    // 3. Only in deep pass (max_nodes > 5000): try alternate predecessors matching THIS SAME hub!
                    if (!ok && max_nodes > 5000) {
                        auto cands = collect_entry_preds(targets[it.orig_idx].b, true, allow_6man);
                        int alt_tried = 0;
                        for (const auto &ac : cands) {
                            if (ac.hkey != hubs_vec[h].key) continue;
                            if (make_state_key(ac.y) == yk) continue;
                            alt_tried++;
                            if (alt_tried > 6) break;
                            auto avit = visited_node.find(make_state_key(ac.y));
                            if (avit != visited_node.end()) {
                                hub_certs[h].push_back(LocalCert{it.orig_idx, avit->second, join_tail(ac.tail)});
                                ok = true;
                                total_reused.fetch_add(1);
                                break;
                            }
                            if (steer_with_fallback(hub_b, ac.y, max_nodes, path)) {
                                nid = add_tree_node(-1, ac.y, path);
                                hub_certs[h].push_back(LocalCert{it.orig_idx, nid, join_tail(ac.tail)});
                                ok = true;
                                total_from_hub.fetch_add(1);
                                break;
                            }
                        }
                        if (ok) { total_solved.fetch_add(1); continue; }
                    }

                    if (ok) {
                        hub_certs[h].push_back(LocalCert{it.orig_idx, nid, join_tail(it.best_cand.tail)});
                        size_t done_now = total_solved.fetch_add(1) + 1;
                        if ((done_now % 5000u) == 0u) {
                            double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
                            std::cout << "    [steer-tree progress] solved=" << done_now << "/" << targets.size()
                                      << " (near=" << total_near.load() << ", reused=" << total_reused.load()
                                      << ", hub=" << total_from_hub.load() << ") in " << el << "s\n" << std::flush;
                        }
                    } else {
                        hub_fails[h].push_back(it.orig_idx);
                    }
                }
            }
        };

        if (n_threads <= 1) worker();
        else { std::thread t1(worker), t2(worker); t1.join(); t2.join(); }

        // Write merged topological tree nodes, target certs, and failures!
        std::ofstream nout(nodes_path);
        std::ofstream cout_f(out_path);
        std::ofstream ffail(failed_path);
        uint64_t global_nid = 0;
        uint64_t total_nodes_written = 0, total_certs_written = 0, total_fail_written = 0;

        for (size_t h = 0; h < hubs_vec.size(); ++h) {
            uint64_t base = global_nid;
            for (const auto &ln : hub_nodes[h]) {
                uint64_t gid = base + uint64_t(ln.local_id);
                nout << "N" << gid << "\t";
                if (ln.local_parent < 0) nout << hubs_vec[h].id;
                else nout << "N" << (base + uint64_t(ln.local_parent));
                nout << "\t" << ln.uci << "\t" << ln.fen4 << "\n";
                total_nodes_written++;
            }
            global_nid += hub_nodes[h].size();
            for (const auto &lc : hub_certs[h]) {
                const auto &tg = targets[lc.orig_idx];
                cout_f << tg.tag << "\t" << tg.fen4 << "\t";
                if (lc.local_node_id < 0) cout_f << hubs_vec[h].id;
                else cout_f << "N" << (base + uint64_t(lc.local_node_id));
                cout_f << "\t" << lc.tail_uci << "\n";
                total_certs_written++;
            }
            for (size_t idx : hub_fails[h]) {
                ffail << targets[idx].tag << "\t" << targets[idx].fen4 << "\n";
                total_fail_written++;
            }
        }
        for (size_t idx : unassigned) {
            ffail << targets[idx].tag << "\t" << targets[idx].fen4 << "\n";
            total_fail_written++;
        }
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::cout << "STEER_TREE DONE in " << std::fixed << std::setprecision(2) << dt
                  << "s (hubs=" << hubs_vec.size() << ", threads=" << n_threads << "): solved="
                  << total_certs_written << " / " << targets.size()
                  << " (reused=" << total_reused.load() << ", near=" << total_near.load()
                  << ", from_hub=" << total_from_hub.load() << ", tree_nodes=" << total_nodes_written
                  << "), failed=" << total_fail_written << "\n";
        return 0;
    }

    std::cerr << "Specify --plan-hubs, --steer, --steer-tree, --steer-exact, or --retro-depth\n";
    return 1;
}
