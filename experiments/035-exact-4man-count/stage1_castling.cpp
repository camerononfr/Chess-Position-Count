// Experiment 035: Stage 1 Exact 4-Man Castling Solver (all 15 non-empty masks, 226,316 full static states)
//
// Solves ALL 226,316 full static 4-man castling positions (both colours directly, verifying exact
// Phi symmetry count(W) == count(B) as a built-in self-check):
//   - 2-bit mixed masks (Kk, Kq, Qk, Qq): 8 static KRvKR -> 8/8 proven 1-ply unreachable (Castling STM)
//   - 2-bit same-side masks (KQ, kq): 190 static KRRvK/KvKRR -> 112 STM-unreach + 78 via 5-man KRR+Q vs K BFS
//   - 1-bit masks (K, Q, k, q):
//       * K+R+X vs K (5 families): 4-man BFS (incl. KRPvK quiet promotions + KRRvK KQ/kq rook-loss landings)
//       * KRvKY (5 families): stm!=owner 100% STM-unreach; stm==owner via 5-man KR+Q vs KY BFS
//         (incl. KR+Q vs KP quiet promotions AND bP x wQ = {Q,R,B,N} capture-promotions [W6]!)
//   - Runs General Castling STM + C1 + exact 1-ply retro + exact 2-ply retro on ALL unreached states!
//   - Emits any surviving GAP_castling states (e.g. W7) to castling_gap.txt; supports --extra-seeds <file>
//     for Pass-2 castling BFS once GAP_castling is constructively certified!
//   - Exports ALL castling-loss transitions (king moves, unmoved rook moves, O-O, O-O-O checking transit
//     attacks by BOTH opp_k and Y!) as canonical Arch A (Phi-only, NO Psi folding!) (fam, slot) pairs to castling_to_nc.bin!
//
// Usage:
//   stage1_castling.exe [--seeds <verified_seeds_list.txt>] [--extra-seeds <gap_c_certified.txt>]
//                       [--out-dir <D:\tools\tmp\s2_solve4>] [--internal-seeds]

#include "common4.hpp"
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <queue>
#include <set>
#include <sstream>
#include <unordered_map>

using namespace d14;

// Encode a 4-man castling state uniquely by its 4-field FEN? Even faster: canonical struct key!
struct CastlingState {
    uint8_t cr;        // 1..15
    uint8_t fam_idx;   // 0..9: kqrk,krrk,krbk,krnk,krpk,kqkr,krkr,krkb,krkn,krkp
    uint8_t wk, bk;
    uint8_t xsq;       // the non-fixed 4th piece square (or second fixed rook for 2-bit masks)
    uint8_t stm;       // 0=W, 1=B
    uint8_t status;    // 0=GAP, 1=REACHED, 2=U_STM, 3=U_1PLY, 4=U_2PLY
    SmallBoard brd;
};

static const char *CAS_FAM_NAMES[10] = {
    "kqrk", "krrk", "krbk", "krnk", "krpk",
    "kqkr", "krkr", "krkb", "krkn", "krkp"
};

static const uint64_t EXPECTED_CAS_STATIC[10] = {
    21356, 23284, 24090, 24750, 19692,
    21414, 22982, 24268, 24932, 19548
};
static const uint64_t EXPECTED_CAS_STM_BAD[10] = {
    0, 112, 0, 0, 1804,
    9494, 11062, 12348, 13012, 10308
};

// Map (same_side, pt 0..4) -> fam_idx 0..9
static inline int cas_fam_idx(bool same_side, int pt) {
    // pt: 0=Q, 1=R, 2=B, 3=N, 4=P
    return same_side ? pt : (5 + pt);
}

static std::string mask_to_str(uint8_t cr) {
    std::string s;
    if (cr & CR_WK) s += 'K';
    if (cr & CR_WQ) s += 'Q';
    if (cr & CR_BK) s += 'k';
    if (cr & CR_BQ) s += 'q';
    return s;
}

// Fast flat key for 1-bit mask 4-man states:
// mask_idx (0..3 for K,Q,k,q), same_side (0..1), pt (0..4), opp_k (0..63), xsq (0..63), stm (0..1)
// Total = 4 * 2 * 5 * 64 * 64 * 2 = 327,680 slots!
static inline int c1_slot(int midx, int same_side, int pt, int oppk, int xsq, int stm) {
    return (((((midx * 2 + same_side) * 5 + pt) * 64 + oppk) * 64 + xsq) * 2 + stm);
}
static constexpr int C1_TOTAL_SLOTS = 4 * 2 * 5 * 64 * 64 * 2; // 327,680

// 2-bit KQ/kq slot: is_black (0..1), opp_k (0..63), stm (0..1) -> 256 slots
static inline int c2_kq_slot(int is_black, int oppk, int stm) {
    return (is_black * 64 + oppk) * 2 + stm;
}

// Pack canonical NC landing (fam 0..29, slot 0..14.8M) into uint64_t
static inline uint64_t pack_nc(int fam, uint32_t slot) {
    return (uint64_t(fam) << 32) | uint64_t(slot);
}

int main(int argc, char **argv) {
    set_low_priority();
    TBL.init();
    auto t0 = std::chrono::steady_clock::now();

    std::string seeds_path = "D:\\tools\\tmp\\s2_solve4\\verified_seeds_list.txt";
    std::string extra_seeds_path;
    std::string out_dir = "D:\\tools\\tmp\\s2_solve4";
    bool use_internal_seeds = false;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--seeds" && i + 1 < argc) seeds_path = argv[++i];
        else if (a == "--extra-seeds" && i + 1 < argc) extra_seeds_path = argv[++i];
        else if (a == "--out-dir" && i + 1 < argc) out_dir = argv[++i];
        else if (a == "--internal-seeds") use_internal_seeds = true;
    }

    // Load verified seeds (castling seeds are 4-man KRX or 5-man KRRQ / KRQ_KY)
    std::vector<SmallBoard> seed_krrq;       // 5-man cr=KQ or kq
    std::vector<SmallBoard> seed_krx_4man;   // 4-man cr in {K,Q,k,q}, same_side=true
    std::vector<SmallBoard> seed_krpq;       // 5-man cr in {K,Q,k,q}, own_P + own_Q vs K
    std::vector<SmallBoard> seed_krq_ky;     // 5-man cr in {K,Q,k,q}, own_Q + opp_Y
    std::vector<SmallBoard> extra_4man_cas;  // Certified GAP_castling 4-man positions

    auto load_seed_file = [&](const std::string &path, bool is_extra) {
        std::ifstream fin(path);
        if (!fin) {
            std::cerr << "ERROR: cannot open seed file: " << path << "\n";
            std::exit(1);
        }
        std::string line;
        while (std::getline(fin, line)) {
            if (line.empty()) continue;
            // Format: either tab-separated "...\t<fen4>" or bare "<fen4>"
            std::string fen = line;
            size_t pos = line.rfind('\t');
            if (pos != std::string::npos) {
                std::string kind = line.substr(0, line.find('\t'));
                if (!is_extra && kind != "castling_seed") continue;
                fen = line.substr(pos + 1);
            }
            SmallBoard b;
            if (!SmallBoard::from_fen(fen, b) || !b.is_static_valid() || b.cr == 0) {
                std::cerr << "ERROR: invalid castling seed FEN: " << fen << "\n";
                std::exit(1);
            }
            if (is_extra) {
                if (b.n_other != 2) {
                    std::cerr << "ERROR: extra castling seed must be 4-man: " << fen << "\n";
                    std::exit(1);
                }
                extra_4man_cas.push_back(b);
            } else {
                if (b.cr == (CR_WK | CR_WQ) || b.cr == (CR_BK | CR_BQ)) {
                    seed_krrq.push_back(b);
                } else if (b.n_other == 2) {
                    seed_krx_4man.push_back(b);
                } else if (b.n_other == 3) {
                    int owner = (b.cr & (CR_WK | CR_WQ)) ? 0 : 1;
                    bool has_opp = false;
                    for (int i = 0; i < b.n_other; ++i) if (b.col[i] != owner) has_opp = true;
                    if (has_opp) seed_krq_ky.push_back(b);
                    else seed_krpq.push_back(b);
                }
            }
        }
    };

    if (use_internal_seeds) {
        // Minimal self-contained smoke seeds (for < 2s unit test only; production ALWAYS uses verified_seeds_list.txt!)
        auto add_s = [&](const char *fen) {
            SmallBoard b;
            assert(SmallBoard::from_fen(fen, b) && b.is_static_valid());
            if (b.cr == (CR_WK | CR_WQ) || b.cr == (CR_BK | CR_BQ)) {
                seed_krrq.push_back(b); seed_krrq.push_back(b.apply_phi());
            } else if (b.n_other == 2) {
                seed_krx_4man.push_back(b); seed_krx_4man.push_back(b.apply_phi());
            } else {
                seed_krq_ky.push_back(b); seed_krq_ky.push_back(b.apply_phi());
            }
        };
        add_s("8/6k1/8/3Q4/8/8/8/R3K2R w KQ -");
        for (int is_q = 0; is_q < 2; ++is_q) {
            uint8_t cr = is_q ? CR_WQ : CR_WK;
            int rsq = is_q ? SQ_A1 : SQ_H1;
            auto make_krx = [&](int pt, int xsq) {
                SmallBoard b; b.wk = SQ_E1; b.cr = cr; b.stm = 0; b.n_other = 2;
                b.sq[0] = uint8_t(rsq); b.pt[0] = PT_R; b.col[0] = 0;
                b.sq[1] = uint8_t(xsq); b.pt[1] = uint8_t(pt); b.col[1] = 0;
                for (int bk : {54, 49, 53, 50, 46, 41}) {
                    b.bk = uint8_t(bk);
                    if (b.is_static_valid()) { seed_krx_4man.push_back(b); seed_krx_4man.push_back(b.apply_phi()); return; }
                }
                assert(false);
            };
            make_krx(PT_Q, sq_of(3, 3));
            make_krx(PT_R, sq_of(3, 3));
            make_krx(PT_N, sq_of(3, 3));
            make_krx(PT_B, sq_of(3, 3));
            make_krx(PT_B, sq_of(2, 3));
            for (int f = 0; f < 8; ++f) {
                make_krx(PT_P, sq_of(f, 1));
                // Also 5-man KR+P+Q vs K seed for file f!
                SmallBoard bp; bp.wk = SQ_E1; bp.cr = cr; bp.stm = 0; bp.n_other = 3;
                bp.sq[0] = uint8_t(rsq); bp.pt[0] = PT_R; bp.col[0] = 0;
                bp.sq[1] = uint8_t(sq_of(f, 1)); bp.pt[1] = PT_P; bp.col[1] = 0;
                bool placed = false;
                for (int qsq : {sq_of(3, 3), sq_of(4, 3), sq_of(2, 3), sq_of(5, 3)}) {
                    if (qsq == bp.sq[1]) continue;
                    bp.sq[2] = uint8_t(qsq); bp.pt[2] = PT_Q; bp.col[2] = 0;
                    for (int bk : {54, 49, 46, 41, 53, 50, 40, 47}) {
                        bp.bk = uint8_t(bk);
                        if (bp.is_static_valid()) { seed_krpq.push_back(bp); seed_krpq.push_back(bp.apply_phi()); placed = true; break; }
                    }
                    if (placed) break;
                }
                assert(placed);
            }

            auto make_krq = [&](int ypt, int ysq) {
                SmallBoard b; b.wk = SQ_E1; b.cr = cr; b.stm = 0; b.n_other = 3;
                b.sq[0] = uint8_t(rsq); b.pt[0] = PT_R; b.col[0] = 0;
                b.sq[2] = uint8_t(ysq); b.pt[2] = uint8_t(ypt); b.col[2] = 1;
                for (int qsq : {sq_of(2, 4), sq_of(5, 4), sq_of(3, 3), sq_of(4, 3), sq_of(2, 2), sq_of(5, 2)}) {
                    if (qsq == ysq) continue;
                    b.sq[1] = uint8_t(qsq); b.pt[1] = PT_Q; b.col[1] = 0;
                    for (int bk : {54, 49, 46, 41, 53, 50, 40, 47}) {
                        if (bk == ysq || bk == qsq) continue;
                        b.bk = uint8_t(bk);
                        if (b.is_static_valid() && !b.king_in_check(0, b.occ())) {
                            seed_krq_ky.push_back(b); seed_krq_ky.push_back(b.apply_phi()); return;
                        }
                    }
                }
                assert(false);
            };
            make_krq(PT_Q, sq_of(0, 3));
            make_krq(PT_R, sq_of(0, 3));
            make_krq(PT_N, sq_of(0, 3));
            make_krq(PT_B, sq_of(2, 4));
            make_krq(PT_B, sq_of(0, 3));
            for (int f = 0; f < 8; ++f) make_krq(PT_P, sq_of(f, 6));
        }
    } else {
        load_seed_file(seeds_path, false);
    }
    if (!extra_seeds_path.empty()) {
        load_seed_file(extra_seeds_path, true);
    }

    std::cout << "=== Stage 1: Exact 4-Man Castling Solver ===\n";
    std::cout << "Loaded castling seeds: KRRQ=" << seed_krrq.size()
              << ", KRX_4man=" << seed_krx_4man.size()
              << ", KRQ_KY=" << seed_krq_ky.size()
              << ", extra_GAP=" << extra_4man_cas.size() << "\n";

    // ========================================================================
    // 1. Enumerate ALL 226,316 static 4-man castling states across all 15 masks
    // ========================================================================
    std::vector<uint8_t> c1_static(C1_TOTAL_SLOTS, 0);
    std::vector<uint8_t> c1_reached(C1_TOTAL_SLOTS, 0);
    std::array<uint8_t, 256> c2_kq_static{};
    std::array<uint8_t, 256> c2_kq_reached{};

    // Store mixed 2-bit KRvKR (8 states) explicitly
    std::vector<CastlingState> mixed_states;

    const uint8_t M1_BITS[4] = {CR_WK, CR_WQ, CR_BK, CR_BQ};
    const int M1_OWNER[4] = {0, 0, 1, 1};
    const int M1_OWNK[4] = {SQ_E1, SQ_E1, SQ_E8, SQ_E8};
    const int M1_OWNR[4] = {SQ_H1, SQ_A1, SQ_H8, SQ_A8};

    uint64_t static_by_fam[10]{};
    uint64_t stm_bad_by_fam[10]{};

    // 1a. 2-bit same-side (KQ, kq)
    for (int is_b = 0; is_b < 2; ++is_b) {
        int own_k = is_b ? SQ_E8 : SQ_E1;
        int r1 = is_b ? SQ_A8 : SQ_A1;
        int r2 = is_b ? SQ_H8 : SQ_H1;
        for (int ok = 0; ok < 64; ++ok) {
            if (ok == own_k || ok == r1 || ok == r2 || king_adj(own_k, ok)) continue;
            uint64_t occ = (1ULL << own_k) | (1ULL << r1) | (1ULL << r2) | (1ULL << ok);
            bool chk = TBL.piece_attacks_sq(PT_R, is_b, r1, ok, occ) ||
                       TBL.piece_attacks_sq(PT_R, is_b, r2, ok, occ);
            for (int stm = 0; stm < 2; ++stm) {
                bool otm = (stm == is_b);
                if (otm && chk) continue;
                c2_kq_static[c2_kq_slot(is_b, ok, stm)] = 1;
                static_by_fam[1]++; // krrk
                if (!otm) stm_bad_by_fam[1]++;
            }
        }
    }

    // 1b. 2-bit mixed (Kk, Kq, Qk, Qq) -> KRvKR
    for (uint8_t cr : {uint8_t(CR_WK | CR_BK), uint8_t(CR_WK | CR_BQ), uint8_t(CR_WQ | CR_BK), uint8_t(CR_WQ | CR_BQ)}) {
        int wr = (cr & CR_WK) ? SQ_H1 : SQ_A1;
        int br = (cr & CR_BK) ? SQ_H8 : SQ_A8;
        for (int stm = 0; stm < 2; ++stm) {
            SmallBoard b;
            b.wk = SQ_E1; b.bk = SQ_E8; b.stm = uint8_t(stm); b.cr = cr; b.n_other = 2;
            b.sq[0] = uint8_t(wr); b.pt[0] = PT_R; b.col[0] = 0;
            b.sq[1] = uint8_t(br); b.pt[1] = PT_R; b.col[1] = 1;
            if (!b.is_static_valid()) continue;
            assert(b.violates_castling_stm());
            CastlingState cs{cr, 6, SQ_E1, SQ_E8, uint8_t(br), uint8_t(stm), 2, b};
            mixed_states.push_back(cs);
            static_by_fam[6]++; // krkr
            stm_bad_by_fam[6]++;
        }
    }

    // 1c. 1-bit masks (K, Q, k, q)
    for (int midx = 0; midx < 4; ++midx) {
        int owner = M1_OWNER[midx];
        int own_k = M1_OWNK[midx];
        int own_r = M1_OWNR[midx];
        int home_pr = (owner == 0) ? 1 : 6;
        for (int same = 0; same < 2; ++same) {
            int x_col = same ? owner : (owner ^ 1);
            for (int pt = 0; pt < 5; ++pt) {
                int fidx = cas_fam_idx(same == 1, pt);
                for (int ok = 0; ok < 64; ++ok) {
                    if (ok == own_k || ok == own_r || king_adj(own_k, ok)) continue;
                    for (int xsq = 0; xsq < 64; ++xsq) {
                        if (xsq == own_k || xsq == own_r || xsq == ok) continue;
                        if (pt == PT_P && (rank_of(xsq) == 0 || rank_of(xsq) == 7)) continue;
                        uint64_t occ = (1ULL << own_k) | (1ULL << own_r) | (1ULL << ok) | (1ULL << xsq);
                        bool opp_chk = TBL.piece_attacks_sq(PT_R, owner, own_r, ok, occ) ||
                                       (same && TBL.piece_attacks_sq(pt, x_col, xsq, ok, occ));
                        bool own_chk = (!same) && TBL.piece_attacks_sq(pt, x_col, xsq, own_k, occ);
                        for (int stm = 0; stm < 2; ++stm) {
                            bool otm = (stm == owner);
                            if (otm && opp_chk) continue;
                            if (!otm && own_chk) continue;
                            c1_static[c1_slot(midx, same, pt, ok, xsq, stm)] = 1;
                            static_by_fam[fidx]++;
                            bool stm_bad = (!otm) && (!same || (pt == PT_P && rank_of(xsq) == home_pr));
                            if (stm_bad) stm_bad_by_fam[fidx]++;
                        }
                    }
                }
            }
        }
    }

    // Verify exact static counts match 031 Table 1.3 digit-for-digit!
    uint64_t tot_cas_static = 0, tot_cas_stm_bad = 0;
    for (int f = 0; f < 10; ++f) {
        if (static_by_fam[f] != EXPECTED_CAS_STATIC[f] || stm_bad_by_fam[f] != EXPECTED_CAS_STM_BAD[f]) {
            std::cerr << "FAIL castling static " << CAS_FAM_NAMES[f]
                      << ": got " << static_by_fam[f] << "/" << stm_bad_by_fam[f]
                      << " expected " << EXPECTED_CAS_STATIC[f] << "/" << EXPECTED_CAS_STM_BAD[f] << "\n";
            return 1;
        }
        tot_cas_static += static_by_fam[f];
        tot_cas_stm_bad += stm_bad_by_fam[f];
    }
    assert(tot_cas_static == 226316ULL && tot_cas_stm_bad == 58140ULL);
    std::cout << "Static castling check PASS: 226,316 total (168,176 STM-allowed + 58,140 STM-unreach), 10/10 families exact!\n";

    // ========================================================================
    // 2. Stage 1a: 5-man BFS for KRRvK (cr=KQ) and KvKRR (cr=kq)
    // ========================================================================
    std::vector<int> krr_1bit_landings; // c1_slot landings from KRRvK (KQ/kq) moving Ra1/Rh1 -> 1-bit KRRvK!
    for (int is_b = 0; is_b < 2; ++is_b) {
        int own_k = is_b ? SQ_E8 : SQ_E1;
        int r1 = is_b ? SQ_A8 : SQ_A1;
        int r2 = is_b ? SQ_H8 : SQ_H1;
        uint8_t cr = is_b ? (CR_BK | CR_BQ) : (CR_WK | CR_WQ);
        // State: (qsq 0..63, ok 0..63, otm 0..1) -> 8192 slots
        auto qid = [](int q, int ok, int otm) { return (q * 64 + ok) * 2 + otm; };
        std::vector<uint8_t> vis(8192, 0);
        std::queue<int> bfs;
        for (const auto &sb : seed_krrq) {
            if (sb.cr != cr) continue;
            int ok = is_b ? sb.wk : sb.bk;
            int qsq = -1;
            for (int i = 0; i < sb.n_other; ++i)
                if (sb.pt[i] == PT_Q && sb.col[i] == is_b) qsq = sb.sq[i];
            assert(qsq >= 0);
            int id = qid(qsq, ok, sb.stm == is_b ? 1 : 0);
            if (!vis[id]) { vis[id] = 1; bfs.push(id); }
        }
        while (!bfs.empty()) {
            int cur = bfs.front(); bfs.pop();
            int otm = cur & 1; int t = cur >> 1;
            int ok = t & 63; int qsq = t >> 6;
            uint64_t occ = (1ULL << own_k) | (1ULL << r1) | (1ULL << r2) | (1ULL << qsq) | (1ULL << ok);
            if (otm) {
                // Owner moves Queen quietly
                uint64_t qm = TBL.queen_attacks(qsq, occ) & ~occ;
                while (qm) {
                    int nq = std::countr_zero(qm); qm &= qm - 1;
                    int nid = qid(nq, ok, 0);
                    if (!vis[nid]) { vis[nid] = 1; bfs.push(nid); }
                }
            } else {
                // Opp king moves quietly OR captures Q!
                uint64_t km = TBL.king_atk[ok] & ~((1ULL << own_k) | (1ULL << r1) | (1ULL << r2) | TBL.king_atk[own_k]);
                while (km) {
                    int nok = std::countr_zero(km); km &= km - 1;
                    if (nok == qsq) {
                        uint64_t occ4 = (1ULL << own_k) | (1ULL << r1) | (1ULL << r2) | (1ULL << nok);
                        if (!TBL.piece_attacks_sq(PT_R, is_b, r1, nok, occ4) &&
                            !TBL.piece_attacks_sq(PT_R, is_b, r2, nok, occ4)) {
                            int sl = c2_kq_slot(is_b, nok, is_b);
                            assert(c2_kq_static[sl]);
                            c2_kq_reached[sl] = 1;
                        }
                    } else {
                        uint64_t occ5 = (1ULL << own_k) | (1ULL << r1) | (1ULL << r2) | (1ULL << qsq) | (1ULL << nok);
                        if (!TBL.piece_attacks_sq(PT_R, is_b, r1, nok, occ5) &&
                            !TBL.piece_attacks_sq(PT_R, is_b, r2, nok, occ5) &&
                            !TBL.piece_attacks_sq(PT_Q, is_b, qsq, nok, occ5)) {
                            int nid = qid(qsq, nok, 1);
                            if (!vis[nid]) { vis[nid] = 1; bfs.push(nid); }
                        }
                    }
                }
            }
        }
        // Emit rook-loss moves from reached KQ/kq -> 1-bit KRRvK (K/Q or k/q)
        int midx_k = is_b ? 2 : 0; // keeps h1/h8 (K or k)
        int midx_q = is_b ? 3 : 1; // keeps a1/a8 (Q or q)
        for (int ok = 0; ok < 64; ++ok) {
            if (!c2_kq_reached[c2_kq_slot(is_b, ok, is_b)]) continue;
            uint64_t occ4 = (1ULL << own_k) | (1ULL << r1) | (1ULL << r2) | (1ULL << ok);
            // Move r1 (a1/a8) quietly -> keeps K/k (r2)
            uint64_t rm1 = TBL.rook_attacks(r1, occ4) & ~occ4;
            while (rm1) {
                int nr = std::countr_zero(rm1); rm1 &= rm1 - 1;
                int sl = c1_slot(midx_k, 1, PT_R, ok, nr, is_b ^ 1);
                if (c1_static[sl]) krr_1bit_landings.push_back(sl);
            }
            // Move r2 (h1/h8) quietly -> keeps Q/q (r1)
            uint64_t rm2 = TBL.rook_attacks(r2, occ4) & ~occ4;
            while (rm2) {
                int nr = std::countr_zero(rm2); rm2 &= rm2 - 1;
                int sl = c1_slot(midx_q, 1, PT_R, ok, nr, is_b ^ 1);
                if (c1_static[sl]) krr_1bit_landings.push_back(sl);
            }
        }
    }
    int kq_reach_cnt = 0;
    for (int i = 0; i < 256; ++i) kq_reach_cnt += c2_kq_reached[i];
    std::cout << "Stage 1a (KRRvK KQ/kq): reached " << kq_reach_cnt << " / 78 STM-allowed!\n";

    // ========================================================================
    // 2b. Stage 1b-0: 5-man BFS inside KR+P+Q vs K (cr in {K,Q,k,q})
    //     Allows opp_k to walk freely while own_Q makes waiting moves and own_P advances,
    //     then opp_k captures own_Q -> certifies all KRPvK (cr, stm=owner) landings!
    // ========================================================================
    std::vector<int> krp_landings;
    for (int midx = 0; midx < 4; ++midx) {
        int owner = M1_OWNER[midx];
        int opp = owner ^ 1;
        int own_k = M1_OWNK[midx];
        int own_r = M1_OWNR[midx];
        uint8_t cr = M1_BITS[midx];
        // State: (psq_idx 0..47, qsq 0..63, ok 0..63, stm 0..1) -> 48 * 64 * 64 * 2 = 393,216 slots
        auto pid5 = [](int p48, int q, int ok, int stm) -> uint32_t {
            return (((uint32_t(p48) * 64u + uint32_t(q)) * 64u + uint32_t(ok)) << 1) | uint32_t(stm);
        };
        std::vector<uint8_t> vis(48u * 64u * 64u * 2u, 0);
        std::vector<uint32_t> qv;
        qv.reserve(200000);
        auto try_p5 = [&](int psq, int qsq, int ok, int nstm) {
            if (rank_of(psq) == 0 || rank_of(psq) == 7) return;
            uint32_t id = pid5(psq - 8, qsq, ok, nstm);
            if (vis[id]) return;
            uint64_t occ = (1ULL << own_k) | (1ULL << own_r) | (1ULL << psq) | (1ULL << qsq) | (1ULL << ok);
            if (nstm == owner) {
                // Opp is NOT to move -> ok not attacked by own_r, psq, or qsq
                if (TBL.piece_attacks_sq(PT_R, owner, own_r, ok, occ)) return;
                if (TBL.piece_attacks_sq(PT_P, owner, psq, ok, occ)) return;
                if (TBL.piece_attacks_sq(PT_Q, owner, qsq, ok, occ)) return;
            }
            vis[id] = 1;
            qv.push_back(id);
        };
        for (const auto &sb : seed_krpq) {
            if (sb.cr != cr) continue;
            int ok = (owner == 0) ? sb.bk : sb.wk;
            int psq = -1, qsq = -1;
            for (int i = 0; i < sb.n_other; ++i) {
                if (sb.col[i] == owner && sb.pt[i] == PT_P) psq = sb.sq[i];
                else if (sb.col[i] == owner && sb.pt[i] == PT_Q) qsq = sb.sq[i];
            }
            assert(psq >= 0 && qsq >= 0);
            try_p5(psq, qsq, ok, sb.stm);
        }
        size_t head = 0;
        while (head < qv.size()) {
            uint32_t cur = qv[head++];
            int stm = int(cur & 1u); cur >>= 1;
            int ok  = int(cur & 63u); cur >>= 6;
            int qsq = int(cur & 63u); cur >>= 6;
            int psq = int(cur) + 8;
            uint64_t occ = (1ULL << own_k) | (1ULL << own_r) | (1ULL << psq) | (1ULL << qsq) | (1ULL << ok);
            if (stm == owner) {
                // Owner moves Q quietly
                uint64_t qm = TBL.queen_attacks(qsq, occ) & ~occ;
                while (qm) {
                    int nq = std::countr_zero(qm); qm &= qm - 1;
                    try_p5(psq, nq, ok, opp);
                }
                // Owner pushes P quietly (no promotion needed here, stays in KRP+Q)
                int dir = (owner == 0) ? 1 : -1;
                int pf = file_of(psq), pr = rank_of(psq);
                int r1 = pr + dir;
                if (r1 >= 1 && r1 <= 6) {
                    int s1 = sq_of(pf, r1);
                    if (!((occ >> s1) & 1ULL)) {
                        try_p5(s1, qsq, ok, opp);
                        if ((owner == 0 && pr == 1) || (owner == 1 && pr == 6)) {
                            int s2 = sq_of(pf, pr + 2 * dir);
                            if (!((occ >> s2) & 1ULL)) try_p5(s2, qsq, ok, opp);
                        }
                    }
                }
            } else {
                // Opp king moves quietly OR captures Q -> KRPvK (cr, stm=owner)!
                uint64_t km = TBL.king_atk[ok] & ~((1ULL << own_k) | (1ULL << own_r) | (1ULL << psq) | TBL.king_atk[own_k]);
                while (km) {
                    int nok = std::countr_zero(km); km &= km - 1;
                    if (nok == qsq) {
                        int sl = c1_slot(midx, 1, PT_P, nok, psq, owner);
                        if (c1_static[sl]) krp_landings.push_back(sl);
                    } else {
                        try_p5(psq, qsq, nok, owner);
                    }
                }
            }
        }
    }

    // ========================================================================
    // 3. Stage 1b-A: 4-man BFS inside K+R_fixed+X vs K for each 1-bit mask (K, Q, k, q)
    // ========================================================================
    {
        std::queue<int> bfs;
        auto push_c1 = [&](int sl) {
            if (c1_static[sl] && !c1_reached[sl]) {
                c1_reached[sl] = 1;
                bfs.push(sl);
            }
        };
        for (int sl : krr_1bit_landings) push_c1(sl);
        for (int sl : krp_landings) push_c1(sl);
        auto inject_4man = [&](const std::vector<SmallBoard> &vec) {
            for (const auto &sb : vec) {
                int midx = -1;
                for (int m = 0; m < 4; ++m) if (sb.cr == M1_BITS[m]) midx = m;
                if (midx < 0) continue;
                int owner = M1_OWNER[midx];
                int own_r = M1_OWNR[midx];
                int ok = (owner == 0) ? sb.bk : sb.wk;
                // Find the non-castling piece
                int other_i = -1;
                for (int i = 0; i < sb.n_other; ++i) {
                    if (sb.col[i] == owner && sb.pt[i] == PT_R && sb.sq[i] == own_r) continue;
                    other_i = i;
                }
                assert(other_i >= 0);
                int same = (sb.col[other_i] == owner) ? 1 : 0;
                int sl = c1_slot(midx, same, sb.pt[other_i], ok, sb.sq[other_i], sb.stm);
                assert(c1_static[sl]);
                if (same == 1) push_c1(sl);
                else c1_reached[sl] = 1; // KRvKY certified GAP (no in-KRvKY 4-man quiet moves preserve STM-allowed!)
            }
        };
        inject_4man(seed_krx_4man);
        inject_4man(extra_4man_cas);

        while (!bfs.empty()) {
            int cur = bfs.front(); bfs.pop();
            int stm = cur & 1; int t = cur >> 1;
            int xsq = t & 63; t >>= 6;
            int ok = t & 63; t >>= 6;
            int pt = t % 5; t /= 5;
            int same = t & 1; t >>= 1;
            int midx = t;
            assert(same == 1);
            int owner = M1_OWNER[midx];
            int own_k = M1_OWNK[midx];
            int own_r = M1_OWNR[midx];
            uint64_t occ = (1ULL << own_k) | (1ULL << own_r) | (1ULL << ok) | (1ULL << xsq);

            if (stm == owner) {
                // Owner moves X quietly (or promotes if X == P!)
                if (pt == PT_P) {
                    int dir = (owner == 0) ? 1 : -1;
                    int xf = file_of(xsq), xr = rank_of(xsq);
                    int r1 = xr + dir;
                    int s1 = sq_of(xf, r1);
                    if (!((occ >> s1) & 1ULL)) {
                        if (r1 == 0 || r1 == 7) {
                            for (int npt = 0; npt < 4; ++npt)
                                push_c1(c1_slot(midx, 1, npt, ok, s1, stm ^ 1));
                        } else {
                            push_c1(c1_slot(midx, 1, PT_P, ok, s1, stm ^ 1));
                            if ((owner == 0 && xr == 1) || (owner == 1 && xr == 6)) {
                                int s2 = sq_of(xf, xr + 2 * dir);
                                if (!((occ >> s2) & 1ULL))
                                    push_c1(c1_slot(midx, 1, PT_P, ok, s2, stm ^ 1));
                            }
                        }
                    }
                } else {
                    uint64_t xm = TBL.piece_attacks_bb(pt, owner, xsq, occ) & ~occ;
                    while (xm) {
                        int nx = std::countr_zero(xm); xm &= xm - 1;
                        push_c1(c1_slot(midx, 1, pt, ok, nx, stm ^ 1));
                    }
                }
            } else {
                // Opp king moves quietly (cannot capture own_r or xsq)
                uint64_t km = TBL.king_atk[ok] & ~occ & ~TBL.king_atk[own_k];
                while (km) {
                    int nok = std::countr_zero(km); km &= km - 1;
                    push_c1(c1_slot(midx, 1, pt, nok, xsq, stm ^ 1));
                }
            }
        }
    }

    // ========================================================================
    // 4. Stage 1b-B: 5-man BFS inside KR+Q vs KY for each 1-bit mask (K, Q, k, q)
    //    Includes KR+Q vs KP quiet promotions AND bP x wQ = {Q,R,B,N} capture-promotions [W6]!
    // ========================================================================
    for (int midx = 0; midx < 4; ++midx) {
        int owner = M1_OWNER[midx];
        int opp = owner ^ 1;
        int own_k = M1_OWNK[midx];
        int own_r = M1_OWNR[midx];
        uint8_t cr = M1_BITS[midx];
        // Joint 5-man state across all 5 enemy piece types Y in 0..4:
        // (ypt 0..4, qsq 0..63, ok 0..63, ysq 0..63, stm 0..1) -> 5 * 64^3 * 2 = 2,621,440 bytes (~2.5 MB!)
        auto s5_id = [](int ypt, int q, int ok, int y, int stm) -> uint32_t {
            return ((((uint32_t(ypt) * 64u + uint32_t(q)) * 64u + uint32_t(ok)) * 64u + uint32_t(y)) << 1) | uint32_t(stm);
        };
        std::vector<uint8_t> vis(5u * 64u * 64u * 64u * 2u, 0);
        std::vector<uint32_t> qvec;
        qvec.reserve(600000);

        auto try_push5 = [&](int ypt, int qsq, int ok, int ysq, int nstm) {
            if (ypt == PT_P && (rank_of(ysq) == 0 || rank_of(ysq) == 7)) return;
            uint32_t id = s5_id(ypt, qsq, ok, ysq, nstm);
            if (vis[id]) return;
            // Verify side NOT to move (nstm ^ 1) is NOT in check!
            uint64_t occ = (1ULL << own_k) | (1ULL << own_r) | (1ULL << qsq) | (1ULL << ok) | (1ULL << ysq);
            if (nstm == owner) {
                // Opp is NOT to move -> ok not attacked by own_r or qsq
                if (TBL.piece_attacks_sq(PT_R, owner, own_r, ok, occ)) return;
                if (TBL.piece_attacks_sq(PT_Q, owner, qsq, ok, occ)) return;
            } else {
                // Owner is NOT to move -> own_k not attacked by ysq
                if (TBL.piece_attacks_sq(ypt, opp, ysq, own_k, occ)) return;
            }
            vis[id] = 1;
            qvec.push_back(id);
        };

        for (const auto &sb : seed_krq_ky) {
            if (sb.cr != cr) continue;
            int ok = (owner == 0) ? sb.bk : sb.wk;
            int qsq = -1, ysq = -1, ypt = -1;
            for (int i = 0; i < sb.n_other; ++i) {
                if (sb.col[i] == owner && sb.pt[i] == PT_R && sb.sq[i] == own_r) continue;
                if (sb.col[i] == owner && sb.pt[i] == PT_Q) qsq = sb.sq[i];
                else if (sb.col[i] == opp) { ysq = sb.sq[i]; ypt = sb.pt[i]; }
            }
            assert(qsq >= 0 && ysq >= 0 && ypt >= 0);
            try_push5(ypt, qsq, ok, ysq, sb.stm);
        }

        size_t head = 0;
        while (head < qvec.size()) {
            uint32_t cur = qvec[head++];
            int stm = int(cur & 1u); cur >>= 1;
            int ysq = int(cur & 63u); cur >>= 6;
            int ok  = int(cur & 63u); cur >>= 6;
            int qsq = int(cur & 63u); cur >>= 6;
            int ypt = int(cur);
            uint64_t occ = (1ULL << own_k) | (1ULL << own_r) | (1ULL << qsq) | (1ULL << ok) | (1ULL << ysq);

            if (stm == owner) {
                // Owner moves Q quietly (must leave own_k not in check from Y!)
                uint64_t qm = TBL.queen_attacks(qsq, occ) & ~occ;
                while (qm) {
                    int nq = std::countr_zero(qm); qm &= qm - 1;
                    try_push5(ypt, nq, ok, ysq, opp);
                }
            } else {
                // Opp moves opp_k (quietly OR capturing Q!)
                uint64_t km = TBL.king_atk[ok] & ~((1ULL << own_k) | (1ULL << own_r) | (1ULL << ysq) | TBL.king_atk[own_k]);
                while (km) {
                    int nok = std::countr_zero(km); km &= km - 1;
                    if (nok == qsq) {
                        // Opp king captures Q -> 4-man KRvKY (cr, stm=owner)!
                        int sl = c1_slot(midx, 0, ypt, nok, ysq, owner);
                        if (c1_static[sl]) c1_reached[sl] = 1;
                    } else {
                        try_push5(ypt, qsq, nok, ysq, owner);
                    }
                }
                // Opp moves Y (quietly, quiet prom, capturing Q, or capture-promoting Q [W6]!)
                if (ypt == PT_P) {
                    int dir = (opp == 0) ? 1 : -1;
                    int yf = file_of(ysq), yr = rank_of(ysq);
                    int r1 = yr + dir;
                    int s1 = sq_of(yf, r1);
                    // Quiet push / quiet promotion
                    if (!((occ >> s1) & 1ULL)) {
                        if (r1 == 0 || r1 == 7) {
                            for (int npt = 0; npt < 4; ++npt)
                                try_push5(npt, qsq, ok, s1, owner);
                        } else {
                            try_push5(PT_P, qsq, ok, s1, owner);
                            if ((opp == 0 && yr == 1) || (opp == 1 && yr == 6)) {
                                int s2 = sq_of(yf, yr + 2 * dir);
                                if (!((occ >> s2) & 1ULL))
                                    try_push5(PT_P, qsq, ok, s2, owner);
                            }
                        }
                    }
                    // Diagonal capture (or capture-promotion!) of Q!
                    uint64_t patk = (opp == 0) ? TBL.wpawn_atk[ysq] : TBL.bpawn_atk[ysq];
                    if ((patk >> qsq) & 1ULL) {
                        int qr = rank_of(qsq);
                        if (qr == 0 || qr == 7) {
                            // Capture-promotion bP x wQ = {Q, R, B, N}! (Solves W6!)
                            for (int npt = 0; npt < 4; ++npt) {
                                int sl = c1_slot(midx, 0, npt, ok, qsq, owner);
                                if (c1_static[sl]) c1_reached[sl] = 1;
                            }
                        } else {
                            int sl = c1_slot(midx, 0, PT_P, ok, qsq, owner);
                            if (c1_static[sl]) c1_reached[sl] = 1;
                        }
                    }
                } else {
                    uint64_t ym = TBL.piece_attacks_bb(ypt, opp, ysq, occ);
                    // Quiet moves of Y
                    uint64_t yq = ym & ~occ;
                    while (yq) {
                        int ny = std::countr_zero(yq); yq &= yq - 1;
                        try_push5(ypt, qsq, ok, ny, owner);
                    }
                    // Capture of Q by Y!
                    if ((ym >> qsq) & 1ULL) {
                        int sl = c1_slot(midx, 0, ypt, ok, qsq, owner);
                        if (c1_static[sl]) c1_reached[sl] = 1;
                    }
                }
            }
        }
    }

    // ========================================================================
    // 5. Classify ALL 226,316 castling states (REACHED, U_STM, U_1PLY, U_2PLY, GAP)
    //    + mandatory soundness check on ALL reached states (retro1 must return true!)
    //    + collect ALL castling-loss transitions into Stage 2 No-Castling!
    // ========================================================================
    uint64_t cnt_reach[10]{}, cnt_ustm[10]{}, cnt_u1[10]{}, cnt_u2[10]{}, cnt_gap[10]{};
    uint64_t cnt_reach_by_mask[16]{};
    int reached_retro_fail = 0;
    std::vector<SmallBoard> gap_boards;
    std::vector<std::string> gap_fams;
    std::vector<uint64_t> nc_landings;
    nc_landings.reserve(1000000);

    std::ofstream all_out(out_dir + "\\castling_all.tsv");
    all_out << "status\tfam\tmask\tfen4\n";

    auto emit_nc_if_valid = [&](const SmallBoard &nb) {
        if (!nb.is_static_valid(false)) return;
        assert(nb.n_other == 2 && nb.cr == 0);
        int fam = -1; uint32_t sl = 0;
        if (encode_nc_canon(nb.wk, nb.bk, nb.pt[0], nb.col[0], nb.sq[0],
                            nb.pt[1], nb.col[1], nb.sq[1], nb.stm, fam, sl)) {
            nc_landings.push_back(pack_nc(fam, sl));
        }
    };

    auto emit_castling_losses = [&](const SmallBoard &b) {
        // Owner is to move? Only owner moving king / unmoved rook / castling loses cr!
        int owner = (b.cr & (CR_WK | CR_WQ)) ? 0 : 1;
        if (b.stm != owner) return;
        int opp = owner ^ 1;
        int own_k = (owner == 0) ? b.wk : b.bk;
        int opp_k = (owner == 0) ? b.bk : b.wk;
        uint64_t occ = b.occ();

        // 1. Owner king quiet moves -> cr = 0!
        uint64_t km = TBL.king_atk[own_k] & ~occ & ~TBL.king_atk[opp_k];
        while (km) {
            int nk = std::countr_zero(km); km &= km - 1;
            SmallBoard nb = b;
            nb.cr = 0; nb.stm = uint8_t(opp);
            if (owner == 0) nb.wk = uint8_t(nk); else nb.bk = uint8_t(nk);
            emit_nc_if_valid(nb);
        }

        // 2. Owner unmoved rook quiet moves -> for 1-bit cr, cr becomes 0! (2-bit KQ rook moves stay in Stage 1)
        if (std::popcount(b.cr) == 1) {
            int r_sq = (b.cr == CR_WK) ? SQ_H1 : (b.cr == CR_WQ ? SQ_A1 : (b.cr == CR_BK ? SQ_H8 : SQ_A8));
            int r_idx = b.piece_idx_at(r_sq);
            assert(r_idx >= 0);
            uint64_t rm = TBL.rook_attacks(r_sq, occ) & ~occ;
            while (rm) {
                int nr = std::countr_zero(rm); rm &= rm - 1;
                SmallBoard nb = b;
                nb.cr = 0; nb.stm = uint8_t(opp);
                nb.sq[r_idx] = uint8_t(nr);
                emit_nc_if_valid(nb);
            }
        }

        // 3. O-O and O-O-O -> cr = 0! (Checks BOTH opp_k and enemy piece Y attacking e,f,g / e,d,c!)
        int hr = (owner == 0) ? 0 : 7;
        uint8_t k_bit = (owner == 0) ? CR_WK : CR_BK;
        uint8_t q_bit = (owner == 0) ? CR_WQ : CR_BQ;
        if (b.cr & k_bit) {
            int e_sq = sq_of(4, hr), f_sq = sq_of(5, hr), g_sq = sq_of(6, hr), h_sq = sq_of(7, hr);
            if (!((occ >> f_sq) & 1ULL) && !((occ >> g_sq) & 1ULL) &&
                !b.is_attacked_by(e_sq, opp, occ) &&
                !b.is_attacked_by(f_sq, opp, occ) &&
                !b.is_attacked_by(g_sq, opp, occ)) {
                SmallBoard nb = b;
                nb.cr = 0; nb.stm = uint8_t(opp);
                if (owner == 0) nb.wk = uint8_t(g_sq); else nb.bk = uint8_t(g_sq);
                int r_idx = nb.piece_idx_at(h_sq);
                assert(r_idx >= 0);
                nb.sq[r_idx] = uint8_t(f_sq);
                emit_nc_if_valid(nb);
            }
        }
        if (b.cr & q_bit) {
            int a_sq = sq_of(0, hr), b_sq = sq_of(1, hr), c_sq = sq_of(2, hr), d_sq = sq_of(3, hr), e_sq = sq_of(4, hr);
            if (!((occ >> b_sq) & 1ULL) && !((occ >> c_sq) & 1ULL) && !((occ >> d_sq) & 1ULL) &&
                !b.is_attacked_by(e_sq, opp, occ) &&
                !b.is_attacked_by(d_sq, opp, occ) &&
                !b.is_attacked_by(c_sq, opp, occ)) {
                SmallBoard nb = b;
                nb.cr = 0; nb.stm = uint8_t(opp);
                if (owner == 0) nb.wk = uint8_t(c_sq); else nb.bk = uint8_t(c_sq);
                int r_idx = nb.piece_idx_at(a_sq);
                assert(r_idx >= 0);
                nb.sq[r_idx] = uint8_t(d_sq);
                emit_nc_if_valid(nb);
            }
        }
    };

    // Process mixed 2-bit KRvKR (8 states)
    for (const auto &cs : mixed_states) {
        cnt_ustm[6]++;
        all_out << "U_STM\tkrkr\t" << mask_to_str(cs.cr) << "\t" << cs.brd.to_fen4() << "\n";
    }

    // Process 2-bit KQ/kq (190 states)
    for (int is_b = 0; is_b < 2; ++is_b) {
        int own_k = is_b ? SQ_E8 : SQ_E1;
        int r1 = is_b ? SQ_A8 : SQ_A1;
        int r2 = is_b ? SQ_H8 : SQ_H1;
        uint8_t cr = is_b ? (CR_BK | CR_BQ) : (CR_WK | CR_WQ);
        for (int ok = 0; ok < 64; ++ok) {
            for (int stm = 0; stm < 2; ++stm) {
                int sl = c2_kq_slot(is_b, ok, stm);
                if (!c2_kq_static[sl]) continue;
                SmallBoard b;
                b.wk = uint8_t(is_b ? ok : own_k);
                b.bk = uint8_t(is_b ? own_k : ok);
                b.stm = uint8_t(stm); b.cr = cr; b.n_other = 2;
                b.sq[0] = uint8_t(r1); b.pt[0] = PT_R; b.col[0] = uint8_t(is_b);
                b.sq[1] = uint8_t(r2); b.pt[1] = PT_R; b.col[1] = uint8_t(is_b);
                if (c2_kq_reached[sl]) {
                    cnt_reach[1]++;
                    cnt_reach_by_mask[cr]++;
                    if (!has_retro_depth(b, 1)) reached_retro_fail++;
                    all_out << "REACHED\tkrrk\t" << mask_to_str(cr) << "\t" << b.to_fen4() << "\n";
                    emit_castling_losses(b);
                } else if (b.violates_castling_stm()) {
                    cnt_ustm[1]++;
                    all_out << "U_STM\tkrrk\t" << mask_to_str(cr) << "\t" << b.to_fen4() << "\n";
                } else if (!has_retro_depth(b, 1)) {
                    cnt_u1[1]++;
                    all_out << "U_1\tkrrk\t" << mask_to_str(cr) << "\t" << b.to_fen4() << "\n";
                } else if (!has_retro_depth(b, 2)) {
                    cnt_u2[1]++;
                    all_out << "U_2\tkrrk\t" << mask_to_str(cr) << "\t" << b.to_fen4() << "\n";
                } else {
                    cnt_gap[1]++;
                    gap_boards.push_back(b);
                    gap_fams.push_back("krrk");
                    all_out << "GAP\tkrrk\t" << mask_to_str(cr) << "\t" << b.to_fen4() << "\n";
                }
            }
        }
    }

    // Process 1-bit masks (K, Q, k, q)
    for (int midx = 0; midx < 4; ++midx) {
        int owner = M1_OWNER[midx];
        int own_k = M1_OWNK[midx];
        int own_r = M1_OWNR[midx];
        uint8_t cr = M1_BITS[midx];
        std::string mstr = mask_to_str(cr);
        for (int same = 0; same < 2; ++same) {
            int x_col = same ? owner : (owner ^ 1);
            for (int pt = 0; pt < 5; ++pt) {
                int fidx = cas_fam_idx(same == 1, pt);
                for (int ok = 0; ok < 64; ++ok) {
                    for (int xsq = 0; xsq < 64; ++xsq) {
                        for (int stm = 0; stm < 2; ++stm) {
                            int sl = c1_slot(midx, same, pt, ok, xsq, stm);
                            if (!c1_static[sl]) continue;
                            SmallBoard b;
                            b.wk = uint8_t(owner == 0 ? own_k : ok);
                            b.bk = uint8_t(owner == 0 ? ok : own_k);
                            b.stm = uint8_t(stm); b.cr = cr; b.n_other = 2;
                            b.sq[0] = uint8_t(own_r); b.pt[0] = PT_R; b.col[0] = uint8_t(owner);
                            b.sq[1] = uint8_t(xsq);   b.pt[1] = uint8_t(pt); b.col[1] = uint8_t(x_col);
                            if (c1_reached[sl]) {
                                cnt_reach[fidx]++;
                                cnt_reach_by_mask[cr]++;
                                if (!has_retro_depth(b, 1)) reached_retro_fail++;
                                all_out << "REACHED\t" << CAS_FAM_NAMES[fidx] << "\t" << mstr << "\t" << b.to_fen4() << "\n";
                                emit_castling_losses(b);
                            } else if (b.violates_castling_stm()) {
                                cnt_ustm[fidx]++;
                                all_out << "U_STM\t" << CAS_FAM_NAMES[fidx] << "\t" << mstr << "\t" << b.to_fen4() << "\n";
                            } else if (!has_retro_depth(b, 1)) {
                                cnt_u1[fidx]++;
                                all_out << "U_1\t" << CAS_FAM_NAMES[fidx] << "\t" << mstr << "\t" << b.to_fen4() << "\n";
                            } else if (!has_retro_depth(b, 2)) {
                                cnt_u2[fidx]++;
                                all_out << "U_2\t" << CAS_FAM_NAMES[fidx] << "\t" << mstr << "\t" << b.to_fen4() << "\n";
                            } else {
                                cnt_gap[fidx]++;
                                gap_boards.push_back(b);
                                gap_fams.push_back(CAS_FAM_NAMES[fidx]);
                                all_out << "GAP\t" << CAS_FAM_NAMES[fidx] << "\t" << mstr << "\t" << b.to_fen4() << "\n";
                            }
                        }
                    }
                }
            }
        }
    }
    all_out.close();

    // Deduplicate and save castling -> NC landings
    std::sort(nc_landings.begin(), nc_landings.end());
    nc_landings.erase(std::unique(nc_landings.begin(), nc_landings.end()), nc_landings.end());
    {
        std::ofstream lout(out_dir + "\\castling_to_nc.bin", std::ios::binary);
        uint64_t n = nc_landings.size();
        lout.write(reinterpret_cast<const char *>(&n), sizeof(n));
        lout.write(reinterpret_cast<const char *>(nc_landings.data()), n * sizeof(uint64_t));
    }

    // Save GAP_castling FENs (both full and canonical Phi-reduced White-owner only!)
    {
        std::ofstream gout(out_dir + "\\castling_gap.tsv");
        for (size_t i = 0; i < gap_boards.size(); ++i) {
            gout << gap_fams[i] << "\t" << mask_to_str(gap_boards[i].cr) << "\t" << gap_boards[i].to_fen4() << "\n";
        }
    }

    // Print full table & Phi symmetry self-check!
    std::cout << "\nFamily   Static   Reached   U_STM     U_1     U_2     GAP\n";
    std::cout << "---------------------------------------------------------\n";
    uint64_t tot_r = 0, tot_stm = 0, tot_u1 = 0, tot_u2 = 0, tot_g = 0;
    for (int f = 0; f < 10; ++f) {
        uint64_t sum = cnt_reach[f] + cnt_ustm[f] + cnt_u1[f] + cnt_u2[f] + cnt_gap[f];
        assert(sum == EXPECTED_CAS_STATIC[f]);
        tot_r += cnt_reach[f]; tot_stm += cnt_ustm[f]; tot_u1 += cnt_u1[f]; tot_u2 += cnt_u2[f]; tot_g += cnt_gap[f];
        std::cout << std::left << std::setw(8) << CAS_FAM_NAMES[f]
                  << std::right << std::setw(7) << sum
                  << std::setw(10) << cnt_reach[f]
                  << std::setw(8) << cnt_ustm[f]
                  << std::setw(8) << cnt_u1[f]
                  << std::setw(8) << cnt_u2[f]
                  << std::setw(8) << cnt_gap[f] << "\n";
    }
    std::cout << "---------------------------------------------------------\n";
    std::cout << std::left << std::setw(8) << "TOTAL C"
              << std::right << std::setw(7) << (tot_r + tot_stm + tot_u1 + tot_u2 + tot_g)
              << std::setw(10) << tot_r
              << std::setw(8) << tot_stm
              << std::setw(8) << tot_u1
              << std::setw(8) << tot_u2
              << std::setw(8) << tot_g << "\n";

    std::cout << "\nMask Phi-symmetry check (must match K==k, Q==q, KQ==kq):\n";
    std::cout << "  K=" << cnt_reach_by_mask[CR_WK] << " vs k=" << cnt_reach_by_mask[CR_BK] << "\n";
    std::cout << "  Q=" << cnt_reach_by_mask[CR_WQ] << " vs q=" << cnt_reach_by_mask[CR_BQ] << "\n";
    std::cout << "  KQ=" << cnt_reach_by_mask[CR_WK | CR_WQ] << " vs kq=" << cnt_reach_by_mask[CR_BK | CR_BQ] << "\n";
    assert(cnt_reach_by_mask[CR_WK] == cnt_reach_by_mask[CR_BK]);
    assert(cnt_reach_by_mask[CR_WQ] == cnt_reach_by_mask[CR_BQ]);
    assert(cnt_reach_by_mask[CR_WK | CR_WQ] == cnt_reach_by_mask[CR_BK | CR_BQ]);

    std::cout << "Reached retro1 self-audit failures (must be 0): " << reached_retro_fail << "\n";
    assert(reached_retro_fail == 0);
    std::cout << "Unique canonical Arch A (Phi-only) castling-loss landings exported: " << nc_landings.size() << "\n";
    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "Stage 1 elapsed: " << std::fixed << std::setprecision(3) << dt << "s\n";
    return 0;
}
