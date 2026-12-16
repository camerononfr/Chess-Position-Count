// Experiment 035: Stages 2, 3, Stage 4 Tier 1, and Pass 2 Exact Solver for No-Castling + EP S_4
// (Arch A, Phi-only: 30 undirected families, 666,515,136 flat slots @ 1 byte/slot = 666.52 MB + 50,568 EP slots;
//  NO Psi left-right folding because Stage-1 O-O+ / O-O-O+ landings break Psi in 40 NC positions!).
//
// Modes:
//   1. --movegen-audit <n_per_fam>
//        Samples stratified random static states across all 30 NC families + KPvKP_EP and prints
//        their exact outgoing canonical child FEN4s for 100% comparison against python-chess!
//   2. --pass1 --seeds <verified_seeds_list.txt> --castling-landings <castling_to_nc.bin>
//              --out-dir <D:\tools\tmp\s2_solve4> --threads <1|2>
//        - Populates FL_STATIC across all 30 families + KPvKP_EP, verifying exact 031 static counts
//        - Runs Stage 2 acyclic DAG forward BFS: Level 2 (KPPvK, joint KPvKP+EP) -> Level 1 (8) -> Level 0 (20)
//        - Runs Stage 3: marks 6,653 canonical C1 positions (KBPvK), runs complete 1-ply retro on all
//          UNREACHED states, plus mandatory 1% REACHED self-audit (must have 0 failures!)
//        - Runs Stage 4 Tier 1: exact depth-2 retro on GAP -> U_2+, builds induced 4-man transition graph
//          on remaining GAP, runs iterative Tarjan SCC -> extracts Source SCCs (GAP_src)
//        - Dumps binary reachability arrays + U_1/U_2+/U_C1/U_EP/GAP_src files to out-dir
//   3. --pass2 --certified-gap <gap_src_certified.txt> [--extra-unreach <extra_u.tsv>]
//              --out-dir <D:\tools\tmp\s2_solve4> --threads <1|2>
//        - Loads Pass-1 binary arrays, applies certified GAP_src (+ any Tier 3 depth-3/4 unreachables),
//          runs Pass-2 DAG forward BFS, verifies GAP_final == 0, writes final binary arrays,
//          solve4_summary.json, and retro_taxonomy.txt!

#include "common4.hpp"
#include <atomic>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <mutex>
#include <sstream>
#include <thread>
#include <unordered_map>

using namespace d14;

static const uint64_t EXPECTED_FULL_NC[30] = {
    14876172ULL, 14872176ULL,
    33593716ULL, 36253272ULL, 37765388ULL, 38797828ULL,
    33409888ULL, 36126096ULL, 37708736ULL, 38743080ULL,
    19317704ULL, 21985768ULL, 23824640ULL, 25159888ULL,
    41143760ULL, 42718032ULL, 43811760ULL, 46054848ULL, 47131264ULL, 49072176ULL,
    17905216ULL, 21561456ULL, 23664928ULL, 25070512ULL,
    39466672ULL, 41570144ULL, 42975728ULL, 45226384ULL, 46631968ULL, 48735440ULL
};

static constexpr uint32_t EP_SLOTS = 3612u * 14u; // 50,568

static inline uint64_t pack_key(int fam, uint32_t slot) {
    return (uint64_t(fam) << 32) | uint64_t(slot);
}

// Fast canonical slot encoder within the SAME family f (Arch A, Phi-only: NO Psi folding!)
static inline uint32_t canon_slot_same(int f, int wk, int bk, int s1, int s2, int stm) {
    const FamSpec &fs = FAMILIES[f];
    if (fs.is_sym) {
        // stm was 0 -> moved -> nstm == 1 -> always apply Phi!
        int twk = phi_sq(bk), tbk = phi_sq(wk);
        int ts1 = phi_sq(s2), ts2 = phi_sq(s1);
        wk = twk; bk = tbk; s1 = ts1; s2 = ts2;
        stm = 0;
    }
    int kk = TBL.kk_to_id[wk][bk];
    uint32_t pid = 0;
    switch (fs.kind) {
        case FK_K2_LIKE_PAWN:
            if (s1 > s2) std::swap(s1, s2);
            pid = uint32_t(TBL.tri48[s1 - 8][s2 - 8]);
            break;
        case FK_K11_SYM_PAWN:
            pid = uint32_t((s1 - 8) * 48 + (s2 - 8));
            break;
        case FK_K2_1PAWN:
        case FK_K11_1PAWN:
            pid = uint32_t(s1 * 48 + (s2 - 8));
            break;
        case FK_K2_LIKE_NP:
            if (s1 > s2) std::swap(s1, s2);
            pid = uint32_t(TBL.tri64[s1][s2]);
            break;
        default:
            pid = uint32_t((s1 << 6) | s2);
            break;
    }
    return (uint32_t(kk) * fs.n_pairs + pid) * fs.n_stm + (fs.is_sym ? 0u : uint32_t(stm));
}

// Emit ALL pseudo-legal quiet / quiet-prom / mandatory-EP moves from canonical NC state (f, slot).
// Callers MUST check `state[tf][ts] & FL_STATIC` (or `ep_state[es] & FL_STATIC`) for king-safety legality!
template <typename SameFn, typename PromFn, typename EpFn>
static inline void gen_nc_moves(int f, uint32_t slot, SameFn &&on_same, PromFn &&on_prom, EpFn &&on_ep) {
    const FamSpec &fs = FAMILIES[f];
    int wk, bk, s1, s2, stm;
    decode_nc_canon(f, slot, wk, bk, s1, s2, stm);
    const uint64_t occ = (1ULL << wk) | (1ULL << bk) | (1ULL << s1) | (1ULL << s2);

    if (stm == 0) {
        // 1. White king quiet moves
        uint64_t km = TBL.king_atk[wk] & ~occ & ~TBL.king_atk[bk];
        while (km) {
            int nwk = std::countr_zero(km); km &= km - 1;
            on_same(canon_slot_same(f, nwk, bk, s1, s2, 1));
        }
        // 2. White piece 1 (s1, pt1)
        if (fs.pt1 == PT_P) {
            // Only f==0 (KPPvK) and f==1 (KPvKP)
            int u1 = s1 + 8;
            if (!((occ >> u1) & 1ULL)) {
                if (rank_of(u1) == 7) {
                    int c2 = fs.is_k2 ? 0 : 1;
                    for (int npt = 0; npt < 4; ++npt) {
                        int tf = -1; uint32_t ts = 0;
                        if (encode_nc_canon(wk, bk, npt, 0, u1, fs.pt2, c2, s2, 1, tf, ts))
                            on_prom(tf, ts);
                    }
                } else {
                    on_same(canon_slot_same(f, wk, bk, u1, s2, 1));
                    if (rank_of(s1) == 1) {
                        int u2 = s1 + 16;
                        if (!((occ >> u2) & 1ULL)) {
                            if (f == 1 && rank_of(s2) == 3 && std::abs(file_of(s2) - file_of(s1)) == 1) {
                                // Mandatory D1 EP redirection in KPvKP!
                                uint32_t es = 0;
                                if (encode_ep_canon(wk, bk, u2, s2, u1, 1, es))
                                    on_ep(es);
                            } else {
                                on_same(canon_slot_same(f, wk, bk, u2, s2, 1));
                            }
                        }
                    }
                }
            }
        } else {
            uint64_t pm = TBL.piece_attacks_bb(fs.pt1, 0, s1, occ) & ~occ;
            while (pm) {
                int ns1 = std::countr_zero(pm); pm &= pm - 1;
                on_same(canon_slot_same(f, wk, bk, ns1, s2, 1));
            }
        }
        // 3. White piece 2 (only if K+2 vs K)
        if (fs.is_k2) {
            if (fs.pt2 == PT_P) {
                int u1 = s2 + 8;
                if (!((occ >> u1) & 1ULL)) {
                    if (rank_of(u1) == 7) {
                        for (int npt = 0; npt < 4; ++npt) {
                            int tf = -1; uint32_t ts = 0;
                            if (encode_nc_canon(wk, bk, fs.pt1, 0, s1, npt, 0, u1, 1, tf, ts))
                                on_prom(tf, ts);
                        }
                    } else {
                        on_same(canon_slot_same(f, wk, bk, s1, u1, 1));
                        if (rank_of(s2) == 1) {
                            int u2 = s2 + 16;
                            if (!((occ >> u2) & 1ULL))
                                on_same(canon_slot_same(f, wk, bk, s1, u2, 1));
                        }
                    }
                }
            } else {
                uint64_t pm = TBL.piece_attacks_bb(fs.pt2, 0, s2, occ) & ~occ;
                while (pm) {
                    int ns2 = std::countr_zero(pm); pm &= pm - 1;
                    on_same(canon_slot_same(f, wk, bk, s1, ns2, 1));
                }
            }
        }
    } else {
        // stm == 1 (only when !fs.is_sym)
        // 1. Black king quiet moves
        uint64_t km = TBL.king_atk[bk] & ~occ & ~TBL.king_atk[wk];
        while (km) {
            int nbk = std::countr_zero(km); km &= km - 1;
            on_same(canon_slot_same(f, wk, nbk, s1, s2, 0));
        }
        // 2. Black piece 2 (only if K+1 vs K+1)
        if (!fs.is_k2) {
            if (fs.pt2 == PT_P) {
                int d1 = s2 - 8;
                if (!((occ >> d1) & 1ULL)) {
                    if (rank_of(d1) == 0) {
                        for (int npt = 0; npt < 4; ++npt) {
                            int tf = -1; uint32_t ts = 0;
                            if (encode_nc_canon(wk, bk, fs.pt1, 0, s1, npt, 1, d1, 0, tf, ts))
                                on_prom(tf, ts);
                        }
                    } else {
                        on_same(canon_slot_same(f, wk, bk, s1, d1, 0));
                        if (rank_of(s2) == 6) {
                            int d2 = s2 - 16;
                            if (!((occ >> d2) & 1ULL))
                                on_same(canon_slot_same(f, wk, bk, s1, d2, 0));
                        }
                    }
                }
            } else {
                uint64_t pm = TBL.piece_attacks_bb(fs.pt2, 1, s2, occ) & ~occ;
                while (pm) {
                    int ns2 = std::countr_zero(pm); pm &= pm - 1;
                    on_same(canon_slot_same(f, wk, bk, s1, ns2, 0));
                }
            }
        }
    }
}

// Emit ALL pseudo-legal quiet in-S4 moves from canonical KPvKP_EP slot -> KPvKP_noEP (f=1)!
template <typename NcFn>
static inline void gen_ep_moves(uint32_t eslot, NcFn &&on_kpkp) {
    int wk, bk, wp, bp, ep_sq;
    decode_ep_canon(eslot, wk, bk, wp, bp, ep_sq);
    uint64_t occ = (1ULL << wk) | (1ULL << bk) | (1ULL << wp) | (1ULL << bp);
    // 1. White king quiet moves
    uint64_t km = TBL.king_atk[wk] & ~occ & ~TBL.king_atk[bk];
    while (km) {
        int nwk = std::countr_zero(km); km &= km - 1;
        on_kpkp(canon_slot_same(1, nwk, bk, wp, bp, 1));
    }
    // 2. White pawn quiet push (rank 5 -> rank 6, never promotion or double push!)
    int u1 = wp + 8;
    if (!((occ >> u1) & 1ULL)) {
        on_kpkp(canon_slot_same(1, wk, bk, u1, bp, 1));
    }
}

struct Solver4 {
    std::vector<uint8_t> st[30];
    std::vector<uint8_t> ep_st;
    uint64_t static_cnt[30]{};
    uint64_t static_wtm[30]{};
    uint64_t static_btm[30]{};
    uint64_t ep_static_cnt = 0;
    uint64_t ep_prebad_cnt = 0;

    void allocate_and_init_static(int n_threads) {
        ep_st.assign(EP_SLOTS, 0);
        ep_static_cnt = 0;
        ep_prebad_cnt = 0;
        for (uint32_t sl = 0; sl < EP_SLOTS; ++sl) {
            int wk, bk, wp, bp, ep_sq;
            decode_ep_canon(sl, wk, bk, wp, bp, ep_sq);
            int orig_sq = sq_of(file_of(bp), 6);
            if (wk == wp || wk == bp || wk == ep_sq || wk == orig_sq) continue;
            if (bk == wp || bk == bp || bk == ep_sq || bk == orig_sq) continue;
            if ((TBL.wpawn_atk[wp] >> bk) & 1ULL) continue;
            ep_st[sl] = FL_STATIC;
            ep_static_cnt++;
            if ((TBL.bpawn_atk[orig_sq] >> wk) & 1ULL) {
                ep_st[sl] |= FL_U_1; // Proven 1-ply unreachable pre-push!
                ep_prebad_cnt++;
            }
        }
        assert(ep_static_cnt == 43786ULL && ep_prebad_cnt == 1420ULL);

        for (int f = 0; f < 30; ++f) st[f].assign(FAMILIES[f].n_slots, 0);

        auto init_fam = [&](int f) {
            const FamSpec &fs = FAMILIES[f];
            uint8_t *arr = st[f].data();
            uint64_t cw = 0, cb = 0;
            for (uint32_t kk = 0; kk < 3612; ++kk) {
                int wk = TBL.id_to_wk[kk];
                int bk = TBL.id_to_bk[kk];
                uint64_t k_occ = (1ULL << wk) | (1ULL << bk);
                uint32_t base = kk * fs.n_pairs;
                for (uint32_t pid = 0; pid < fs.n_pairs; ++pid) {
                    int s1 = 0, s2 = 0;
                    switch (fs.kind) {
                        case FK_K2_LIKE_PAWN: s1 = TBL.tri48_p1[pid] + 8; s2 = TBL.tri48_p2[pid] + 8; break;
                        case FK_K11_SYM_PAWN: s1 = int(pid / 48) + 8; s2 = int(pid % 48) + 8; break;
                        case FK_K2_1PAWN:
                        case FK_K11_1PAWN:    s1 = int(pid / 48); s2 = int(pid % 48) + 8; break;
                        case FK_K2_LIKE_NP:   s1 = TBL.tri64_s1[pid]; s2 = TBL.tri64_s2[pid]; break;
                        default:              s1 = int(pid >> 6); s2 = int(pid & 63); break;
                    }
                    if (s1 == s2 || ((k_occ >> s1) & 1ULL) || ((k_occ >> s2) & 1ULL)) continue;
                    uint64_t occ = k_occ | (1ULL << s1) | (1ULL << s2);
                    if (fs.is_k2) {
                        uint32_t sl0 = (base + pid) * 2u;
                        bool bk_chk = TBL.piece_attacks_sq(fs.pt1, 0, s1, bk, occ) ||
                                      TBL.piece_attacks_sq(fs.pt2, 0, s2, bk, occ);
                        if (!bk_chk) { arr[sl0] = FL_STATIC; cw++; }
                        arr[sl0 + 1] = FL_STATIC; cb++;
                    } else if (fs.is_sym) {
                        if (!TBL.piece_attacks_sq(fs.pt1, 0, s1, bk, occ)) {
                            arr[base + pid] = FL_STATIC;
                            cw++;
                        }
                    } else {
                        uint32_t sl0 = (base + pid) * 2u;
                        if (!TBL.piece_attacks_sq(fs.pt1, 0, s1, bk, occ)) { arr[sl0] = FL_STATIC; cw++; }
                        if (!TBL.piece_attacks_sq(fs.pt2, 1, s2, wk, occ)) { arr[sl0 + 1] = FL_STATIC; cb++; }
                    }
                }
            }
            static_wtm[f] = cw;
            static_btm[f] = cb;
            static_cnt[f] = cw + cb;
            if (static_cnt[f] * 2ULL != EXPECTED_FULL_NC[f]) {
                std::cerr << "FATAL static mismatch " << fs.name << ": " << static_cnt[f] * 2ULL
                          << " != " << EXPECTED_FULL_NC[f] << "\n";
                std::exit(1);
            }
        };

        if (n_threads <= 1) {
            for (int f = 0; f < 30; ++f) init_fam(f);
        } else {
            std::atomic<int> next_f{0};
            auto worker = [&]() {
                while (true) {
                    int f = next_f.fetch_add(1);
                    if (f >= 30) break;
                    init_fam(f);
                }
            };
            std::thread t1(worker), t2(worker);
            t1.join(); t2.join();
        }
    }

    // Run forward BFS inside family f using reach_flag (FL_PASS1 or FL_PASS2)
    // Appends any cross-family promotion landings into prom_out[tf].
    void bfs_family(int f, std::vector<uint32_t> &queue, uint8_t reach_flag,
                    std::vector<uint32_t> prom_out[30], std::mutex *prom_mtx = nullptr) {
        uint8_t *arr = st[f].data();
        const uint8_t need_mask = FL_STATIC | reach_flag;

        if (f == 1) {
            // Joint BFS: KPvKP_noEP (f=1) + KPvKP_EP!
            std::vector<uint32_t> ep_q;
            ep_q.reserve(25000);
            // Also seed any already-marked EP states (for Pass 2)
            for (uint32_t es = 0; es < EP_SLOTS; ++es) {
                if ((ep_st[es] & need_mask) == need_mask) ep_q.push_back(es);
            }
            size_t nc_head = 0, ep_head = 0;
            std::vector<uint32_t> local_prom[30];
            while (nc_head < queue.size() || ep_head < ep_q.size()) {
                while (nc_head < queue.size()) {
                    uint32_t sl = queue[nc_head++];
                    gen_nc_moves(1, sl,
                        [&](uint32_t nsl) {
                            if ((arr[nsl] & need_mask) == FL_STATIC) {
                                arr[nsl] |= reach_flag;
                                queue.push_back(nsl);
                            }
                        },
                        [&](int tf, uint32_t ts) {
                            if (st[tf][ts] & FL_STATIC) local_prom[tf].push_back(ts);
                        },
                        [&](uint32_t es) {
                            if ((ep_st[es] & need_mask) == FL_STATIC) {
                                ep_st[es] |= reach_flag;
                                ep_q.push_back(es);
                            }
                        });
                }
                while (ep_head < ep_q.size()) {
                    uint32_t es = ep_q[ep_head++];
                    gen_ep_moves(es, [&](uint32_t nsl) {
                        if ((arr[nsl] & need_mask) == FL_STATIC) {
                            arr[nsl] |= reach_flag;
                            queue.push_back(nsl);
                        }
                    });
                }
            }
            if (prom_mtx) prom_mtx->lock();
            for (int tf = 0; tf < 30; ++tf) {
                if (!local_prom[tf].empty())
                    prom_out[tf].insert(prom_out[tf].end(), local_prom[tf].begin(), local_prom[tf].end());
            }
            if (prom_mtx) prom_mtx->unlock();
            return;
        }

        // General family f != 1 (no EP)
        std::vector<uint32_t> local_prom[30];
        size_t head = 0;
        while (head < queue.size()) {
            uint32_t sl = queue[head++];
            gen_nc_moves(f, sl,
                [&](uint32_t nsl) {
                    if ((arr[nsl] & need_mask) == FL_STATIC) {
                        arr[nsl] |= reach_flag;
                        queue.push_back(nsl);
                    }
                },
                [&](int tf, uint32_t ts) {
                    if (st[tf][ts] & FL_STATIC) local_prom[tf].push_back(ts);
                },
                [](uint32_t) {});
        }
        if (FAMILIES[f].level > 0) {
            if (prom_mtx) prom_mtx->lock();
            for (int tf = 0; tf < 30; ++tf) {
                if (!local_prom[tf].empty())
                    prom_out[tf].insert(prom_out[tf].end(), local_prom[tf].begin(), local_prom[tf].end());
            }
            if (prom_mtx) prom_mtx->unlock();
        }
    }

    void run_dag_bfs(std::vector<uint32_t> seeds[30], uint8_t reach_flag, int n_threads) {
        std::vector<uint32_t> prom_in[30];
        std::mutex prom_mtx;
        const uint8_t need_mask = FL_STATIC | reach_flag;

        auto run_level = [&](int level_fams_begin, int level_fams_end) {
            std::atomic<int> cur_f{level_fams_begin};
            auto worker = [&]() {
                while (true) {
                    int f = cur_f.fetch_add(1);
                    if (f >= level_fams_end) break;
                    std::vector<uint32_t> q;
                    q.reserve(FAMILIES[f].n_slots / 2);
                    uint8_t *arr = st[f].data();
                    for (uint32_t s : seeds[f]) {
                        if ((arr[s] & need_mask) == FL_STATIC) {
                            arr[s] |= reach_flag;
                            q.push_back(s);
                        }
                    }
                    for (uint32_t s : prom_in[f]) {
                        if ((arr[s] & need_mask) == FL_STATIC) {
                            arr[s] |= reach_flag;
                            q.push_back(s);
                        }
                    }
                    prom_in[f].clear();
                    prom_in[f].shrink_to_fit();
                    bfs_family(f, q, reach_flag, prom_in, (n_threads > 1 ? &prom_mtx : nullptr));
                }
            };
            if (n_threads <= 1) {
                worker();
            } else {
                std::thread t1(worker), t2(worker);
                t1.join(); t2.join();
            }
        };

        // Strictly acyclic DAG: Level 2 (0..1) -> Level 1 (2..9) -> Level 0 (10..29)
        run_level(0, 2);
        run_level(2, 10);
        run_level(10, 30);
    }

    void save_bins(const std::string &out_dir) const {
        for (int f = 0; f < 30; ++f) {
            char buf[64];
            std::snprintf(buf, sizeof(buf), "\\reach_nc_fam_%02d.bin", f);
            std::ofstream out(out_dir + buf, std::ios::binary);
            out.write(reinterpret_cast<const char *>(st[f].data()), st[f].size());
        }
        std::ofstream epout(out_dir + "\\reach_ep.bin", std::ios::binary);
        epout.write(reinterpret_cast<const char *>(ep_st.data()), ep_st.size());
    }

    void load_bins(const std::string &out_dir) {
        ep_st.resize(EP_SLOTS);
        {
            std::ifstream epin(out_dir + "\\reach_ep.bin", std::ios::binary);
            if (!epin) { std::cerr << "FATAL: missing reach_ep.bin\n"; std::exit(1); }
            epin.read(reinterpret_cast<char *>(ep_st.data()), ep_st.size());
        }
        for (int f = 0; f < 30; ++f) {
            st[f].resize(FAMILIES[f].n_slots);
            char buf[64];
            std::snprintf(buf, sizeof(buf), "\\reach_nc_fam_%02d.bin", f);
            std::ifstream in(out_dir + buf, std::ios::binary);
            if (!in) { std::cerr << "FATAL: missing " << buf << "\n"; std::exit(1); }
            in.read(reinterpret_cast<char *>(st[f].data()), st[f].size());
        }
    }
};

// Classify a 1-ply unreachable board for retro_taxonomy.txt
static std::string classify_u1_reason(const SmallBoard &b) {
    uint64_t occ = b.occ();
    int opp = b.stm;       // side to move in x (may be in check!)
    int mover = b.stm ^ 1; // side that just moved
    int opp_k = (opp == 0) ? b.wk : b.bk;
    int n_chk = 0;
    int chk_pt = -1, chk_sq = -1;
    for (int i = 0; i < b.n_other; ++i) {
        if (b.col[i] == mover && TBL.piece_attacks_sq(b.pt[i], mover, b.sq[i], opp_k, occ)) {
            n_chk++;
            chk_pt = b.pt[i];
            chk_sq = b.sq[i];
        }
    }
    if (n_chk >= 2) return "double_check_impossible";
    if (n_chk == 1) {
        if (chk_pt == PT_P) {
            int hr = (mover == 0) ? 1 : 6;
            if (rank_of(chk_sq) == hr) return "home_rank_pawn_check";
            return "other_pawn_check";
        }
        if (chk_pt == PT_B) {
            int f = file_of(chk_sq), r = rank_of(chk_sq);
            if ((f == 0 || f == 7) && (r == 0 || r == 7)) return "corner_bishop_check_or_c1_desc";
            return "blocked_bishop_check_or_c1_desc";
        }
        if (chk_pt == PT_R) return "blocked_rook_check";
        if (chk_pt == PT_Q) return "blocked_queen_check";
        if (chk_pt == PT_N) return "blocked_knight_check";
    }
    return "retro_stalemate_or_c1_desc";
}

// Score a GAP candidate for Source-SCC representative selection (lower = cleaner 5-man pred!)
static int score_gap_candidate(const SmallBoard &b) {
    int best = 1000000;
    enumerate_1ply_preds(b, [&](const SmallBoard &y, const RetroMove &rm) -> bool {
        if (y.n_other <= 2) return false; // skip 4-man quiet preds (we want 5-man entry!)
        int sc = 0;
        // Prefer Knight capture > Bishop > Rook > Queen > Pawn
        static constexpr int CAP_PEN[5] = {40, 30, 20, 0, 80}; // Q,R,B,N,P
        if (rm.cap_pt >= 0 && rm.cap_pt < 5) sc += CAP_PEN[rm.cap_pt];
        if (y.king_in_check(y.stm, y.occ())) sc += 200; // mover in check in y
        if (rm.kind == 7) sc += 100; // capture-promotion
        if (rm.kind == 5) sc += 300; // 5-man EP
        if (y.cr != 0) sc += 500;
        if (sc < best) best = sc;
        return best == 0;
    });
    return best;
}

static int run_movegen_audit(int n_per_fam) {
    Solver4 S;
    S.allocate_and_init_static(1);
    uint64_t rng = 0xdeadbeefcafebabeULL;
    auto next_u64 = [&]() {
        rng ^= rng >> 12; rng ^= rng << 25; rng ^= rng >> 27;
        return rng * 2685821657736338717ULL;
    };

    for (int f = 0; f < 30; ++f) {
        const FamSpec &fs = FAMILIES[f];
        int got = 0;
        while (got < n_per_fam) {
            uint32_t sl = uint32_t(next_u64() % fs.n_slots);
            if (!(S.st[f][sl] & FL_STATIC)) continue;
            got++;
            SmallBoard b = nc_to_board(f, sl);
            std::vector<std::string> kids;
            gen_nc_moves(f, sl,
                [&](uint32_t nsl) {
                    if (S.st[f][nsl] & FL_STATIC) kids.push_back(nc_to_board(f, nsl).to_fen4());
                },
                [&](int tf, uint32_t ts) {
                    if (S.st[tf][ts] & FL_STATIC) kids.push_back(nc_to_board(tf, ts).to_fen4());
                },
                [&](uint32_t es) {
                    if (S.ep_st[es] & FL_STATIC) kids.push_back(ep_to_board(es).to_fen4());
                });
            std::sort(kids.begin(), kids.end());
            kids.erase(std::unique(kids.begin(), kids.end()), kids.end());
            std::cout << b.to_fen4() << "\t";
            for (size_t i = 0; i < kids.size(); ++i) {
                if (i) std::cout << ",";
                std::cout << kids[i];
            }
            std::cout << "\n";
        }
    }
    // Also audit KPvKP_EP!
    int ep_got = 0;
    while (ep_got < n_per_fam * 2) {
        uint32_t es = uint32_t(next_u64() % EP_SLOTS);
        if (!(S.ep_st[es] & FL_STATIC)) continue;
        ep_got++;
        SmallBoard b = ep_to_board(es);
        std::vector<std::string> kids;
        gen_ep_moves(es, [&](uint32_t nsl) {
            if (S.st[1][nsl] & FL_STATIC) kids.push_back(nc_to_board(1, nsl).to_fen4());
        });
        std::sort(kids.begin(), kids.end());
        kids.erase(std::unique(kids.begin(), kids.end()), kids.end());
        std::cout << b.to_fen4() << "\t";
        for (size_t i = 0; i < kids.size(); ++i) {
            if (i) std::cout << ",";
            std::cout << kids[i];
        }
        std::cout << "\n";
    }
    return 0;
}

int main(int argc, char **argv) {
    set_low_priority();
    TBL.init();

    std::string mode;
    std::string seeds_path = "D:\\tools\\tmp\\s2_solve4\\verified_seeds_list.txt";
    std::string cas_land_path = "D:\\tools\\tmp\\s2_solve4\\castling_to_nc.bin";
    std::string cert_gap_path;
    std::string extra_u_path;
    std::string out_dir = "D:\\tools\\tmp\\s2_solve4";
    std::string summary_json_path = "experiments\\035-exact-4man-count\\solve4_summary.json";
    std::string taxonomy_path = "experiments\\035-exact-4man-count\\retro_taxonomy.txt";
    int n_threads = 1;
    int audit_n = 200;

    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--movegen-audit") { mode = "audit"; if (i + 1 < argc) audit_n = std::atoi(argv[++i]); }
        else if (a == "--pass1") mode = "pass1";
        else if (a == "--pass2") mode = "pass2";
        else if (a == "--seeds" && i + 1 < argc) seeds_path = argv[++i];
        else if (a == "--castling-landings" && i + 1 < argc) cas_land_path = argv[++i];
        else if (a == "--certified-gap" && i + 1 < argc) cert_gap_path = argv[++i];
        else if (a == "--extra-unreach" && i + 1 < argc) extra_u_path = argv[++i];
        else if (a == "--out-dir" && i + 1 < argc) out_dir = argv[++i];
        else if (a == "--summary-json" && i + 1 < argc) summary_json_path = argv[++i];
        else if (a == "--taxonomy" && i + 1 < argc) taxonomy_path = argv[++i];
        else if (a == "--threads" && i + 1 < argc) n_threads = std::min(2, std::max(1, std::atoi(argv[++i])));
    }

    if (mode == "audit") {
        return run_movegen_audit(audit_n);
    }

    auto t0 = std::chrono::steady_clock::now();
    Solver4 S;

    if (mode == "pass1") {
        std::cout << "=== solve4_nc PASS 1 (Stages 2, 3, Stage 4 Tier 1; threads=" << n_threads << ") ===\n";
        S.allocate_and_init_static(n_threads);
        double t_init = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::cout << "Static init PASS (all 30 NC = 1,035,174,640 full; EP = 87,572 full [2,840 pre-push bad]) in "
                  << std::fixed << std::setprecision(2) << t_init << "s\n" << std::flush;

        // Load verified NC seeds + Stage 1 castling landings
        std::vector<uint32_t> seeds[30];
        int n_nc_seeds = 0;
        {
            std::ifstream fin(seeds_path);
            if (!fin) { std::cerr << "ERROR: cannot open " << seeds_path << "\n"; return 1; }
            std::string line;
            while (std::getline(fin, line)) {
                if (line.empty()) continue;
                size_t t1 = line.find('\t');
                if (t1 == std::string::npos) continue;
                if (line.substr(0, t1) != "nc_seed") continue;
                std::string fen = line.substr(line.rfind('\t') + 1);
                SmallBoard b;
                if (!SmallBoard::from_fen(fen, b) || !b.is_static_valid() || b.n_other != 2 || b.cr != 0) {
                    std::cerr << "ERROR: invalid NC seed: " << fen << "\n"; return 1;
                }
                int fam = -1; uint32_t sl = 0;
                bool ok = encode_nc_canon(b.wk, b.bk, b.pt[0], b.col[0], b.sq[0],
                                          b.pt[1], b.col[1], b.sq[1], b.stm, fam, sl);
                assert(ok && (S.st[fam][sl] & FL_STATIC));
                seeds[fam].push_back(sl);
                n_nc_seeds++;
            }
        }
        uint64_t n_cas_land = 0;
        {
            std::ifstream lin(cas_land_path, std::ios::binary);
            if (!lin) { std::cerr << "ERROR: cannot open " << cas_land_path << "\n"; return 1; }
            lin.read(reinterpret_cast<char *>(&n_cas_land), sizeof(n_cas_land));
            std::vector<uint64_t> buf(n_cas_land);
            lin.read(reinterpret_cast<char *>(buf.data()), n_cas_land * sizeof(uint64_t));
            for (uint64_t pk : buf) {
                int fam = int(pk >> 32);
                uint32_t sl = uint32_t(pk & 0xFFFFFFFFULL);
                assert(fam >= 0 && fam < 30 && sl < FAMILIES[fam].n_slots && (S.st[fam][sl] & FL_STATIC));
                seeds[fam].push_back(sl);
            }
        }
        std::cout << "Loaded " << n_nc_seeds << " directed NC seeds + " << n_cas_land
                  << " unique Stage-1 castling landings.\n" << std::flush;

        // Stage 2: Pass-1 DAG BFS
        auto t_bfs0 = std::chrono::steady_clock::now();
        S.run_dag_bfs(seeds, FL_PASS1, n_threads);
        double t_bfs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_bfs0).count();

        uint64_t tot_p1_nc = 0, tot_unreach_nc = 0;
        for (int f = 0; f < 30; ++f) {
            uint64_t r = 0, u = 0;
            for (uint8_t v : S.st[f]) {
                if (!(v & FL_STATIC)) continue;
                if (v & FL_PASS1) r++; else u++;
            }
            tot_p1_nc += r; tot_unreach_nc += u;
        }
        uint64_t ep_p1 = 0, ep_unreach_leg = 0;
        for (uint8_t v : S.ep_st) {
            if (!(v & FL_STATIC)) continue;
            if (v & FL_PASS1) ep_p1++;
            else if (!(v & FL_U_1)) ep_unreach_leg++;
        }
        std::cout << "Stage 2 Pass-1 BFS done in " << t_bfs << "s: NC reached=" << tot_p1_nc
                  << " canon (" << tot_p1_nc * 2ULL << " full), unreached=" << tot_unreach_nc
                  << " canon; EP reached=" << ep_p1 << " canon (prepush-legal unreached=" << ep_unreach_leg << ")\n" << std::flush;

        // Stage 3: Mark Theorem C1 in KBPvK (f == 4), run 1-ply retro on ALL unreached, + 1% REACHED self-audit!
        auto t_s30 = std::chrono::steady_clock::now();
        uint64_t c1_marked = 0;
        {
            const FamSpec &fs = FAMILIES[4]; // KBPvK: s1=B, s2=P
            uint8_t *arr = S.st[4].data();
            for (uint32_t sl = 0; sl < fs.n_slots; ++sl) {
                if (!(arr[sl] & FL_STATIC)) continue;
                int wk, bk, s1, s2, stm;
                decode_nc_canon(4, sl, wk, bk, s1, s2, stm);
                if ((s1 == SQ_A1 && s2 == SQ_B2) || (s1 == SQ_H1 && s2 == SQ_G2)) {
                    assert(!(arr[sl] & FL_PASS1)); // C1 position MUST NEVER be reached!
                    arr[sl] |= FL_U_C1;
                    c1_marked++;
                }
            }
        }
        assert(c1_marked == 13306ULL); // 13,306 * 2 = 26,612 exact!

        std::atomic<uint64_t> audit_checked{0}, audit_failed{0};
        std::vector<uint32_t> gap1_per_fam[30];
        uint64_t u1_per_fam[30]{};
        {
            std::atomic<int> next_f{0};
            auto worker = [&]() {
                while (true) {
                    int f = next_f.fetch_add(1);
                    if (f >= 30) break;
                    uint8_t *arr = S.st[f].data();
                    uint32_t nsl = FAMILIES[f].n_slots;
                    uint64_t u1_c = 0, a_chk = 0, a_fail = 0;
                    for (uint32_t sl = 0; sl < nsl; ++sl) {
                        uint8_t v = arr[sl];
                        if (!(v & FL_STATIC)) continue;
                        if (v & FL_PASS1) {
                            // Mandatory 1% REACHED self-audit!
                            if ((sl % 100u) == 0u) {
                                SmallBoard b = nc_to_board(f, sl);
                                a_chk++;
                                if (b.is_c1_unreachable() || !has_retro_depth(b, 1)) a_fail++;
                            }
                        } else if (!(v & FL_U_C1)) {
                            SmallBoard b = nc_to_board(f, sl);
                            if (!has_retro_depth(b, 1)) {
                                arr[sl] |= FL_U_1;
                                u1_c++;
                            } else {
                                gap1_per_fam[f].push_back(sl);
                            }
                        }
                    }
                    u1_per_fam[f] = u1_c;
                    audit_checked.fetch_add(a_chk);
                    audit_failed.fetch_add(a_fail);
                }
            };
            if (n_threads <= 1) worker();
            else { std::thread t1(worker), t2(worker); t1.join(); t2.join(); }
        }
        double t_s3 = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_s30).count();
        uint64_t tot_u1 = 0, tot_gap1 = 0;
        for (int f = 0; f < 30; ++f) { tot_u1 += u1_per_fam[f]; tot_gap1 += gap1_per_fam[f].size(); }
        std::cout << "Stage 3 (C1 + 1-ply retro + 1% audit) done in " << t_s3 << "s:\n"
                  << "  U_C1 = " << c1_marked << " canon (" << c1_marked * 2ULL << " full)\n"
                  << "  U_1  = " << tot_u1 << " canon (" << tot_u1 * 2ULL << " full)\n"
                  << "  GAP1 = " << tot_gap1 << " canon (" << tot_gap1 * 2ULL << " full)\n"
                  << "  1% REACHED self-audit: checked=" << audit_checked.load()
                  << ", failures=" << audit_failed.load() << " (MUST BE 0!)\n" << std::flush;
        assert(audit_failed.load() == 0);

        // Stage 4 Tier 1a: Exact depth-2 retro on ALL GAP1 states (NC + any pre-push-legal unreached EP)!
        auto t_s40 = std::chrono::steady_clock::now();
        std::vector<uint32_t> gap2_per_fam[30];
        uint64_t u2_per_fam[30]{};
        {
            std::atomic<int> next_f{0};
            auto worker = [&]() {
                while (true) {
                    int f = next_f.fetch_add(1);
                    if (f >= 30) break;
                    uint8_t *arr = S.st[f].data();
                    uint64_t u2_c = 0;
                    for (uint32_t sl : gap1_per_fam[f]) {
                        SmallBoard b = nc_to_board(f, sl);
                        if (!has_retro_depth(b, 2)) {
                            arr[sl] |= FL_U_2PLUS;
                            u2_c++;
                        } else {
                            gap2_per_fam[f].push_back(sl);
                        }
                    }
                    u2_per_fam[f] = u2_c;
                }
            };
            if (n_threads <= 1) worker();
            else { std::thread t1(worker), t2(worker); t1.join(); t2.join(); }
        }
        // Check any unreached pre-push-legal EP states too
        std::vector<uint32_t> gap2_ep;
        uint64_t ep_u2 = 0;
        for (uint32_t es = 0; es < EP_SLOTS; ++es) {
            uint8_t v = S.ep_st[es];
            if (!(v & FL_STATIC) || (v & FL_PASS1) || (v & FL_U_1)) continue;
            SmallBoard b = ep_to_board(es);
            if (!has_retro_depth(b, 2)) {
                S.ep_st[es] |= FL_U_2PLUS;
                ep_u2++;
            } else {
                gap2_ep.push_back(es);
            }
        }
        uint64_t tot_u2 = 0, tot_gap2 = 0;
        for (int f = 0; f < 30; ++f) { tot_u2 += u2_per_fam[f]; tot_gap2 += gap2_per_fam[f].size(); }
        std::cout << "Stage 4 Tier 1a (depth-2 retro) done: U_2(NC)=" << tot_u2 << " canon (" << tot_u2 * 2ULL
                  << " full), U_2(EP)=" << ep_u2 << ", GAP_rem(NC)=" << tot_gap2 << " canon, GAP_rem(EP)=" << gap2_ep.size() << "\n" << std::flush;

        // Stage 4 Tier 1b: Build induced 4-man forward graph on GAP_rem and run iterative Tarjan SCC!
        std::vector<std::pair<int, uint32_t>> gap_nodes;
        gap_nodes.reserve(tot_gap2 + gap2_ep.size());
        std::unordered_map<uint64_t, int> node_id;
        node_id.reserve((tot_gap2 + gap2_ep.size()) * 2 + 16);
        for (int f = 0; f < 30; ++f) {
            for (uint32_t sl : gap2_per_fam[f]) {
                int id = int(gap_nodes.size());
                gap_nodes.push_back({f, sl});
                node_id[pack_key(f, sl)] = id;
            }
        }
        for (uint32_t es : gap2_ep) {
            int id = int(gap_nodes.size());
            gap_nodes.push_back({30, es});
            node_id[pack_key(30, es)] = id;
        }
        const int N = int(gap_nodes.size());
        std::vector<std::vector<int>> adj(N);
        for (int u = 0; u < N; ++u) {
            int f = gap_nodes[u].first;
            uint32_t sl = gap_nodes[u].second;
            auto add_edge = [&](int tf, uint32_t ts) {
                auto it = node_id.find(pack_key(tf, ts));
                if (it != node_id.end() && it->second != u) adj[u].push_back(it->second);
            };
            if (f < 30) {
                gen_nc_moves(f, sl,
                    [&](uint32_t nsl) { if (S.st[f][nsl] & FL_STATIC) add_edge(f, nsl); },
                    [&](int tf, uint32_t ts) { if (S.st[tf][ts] & FL_STATIC) add_edge(tf, ts); },
                    [&](uint32_t es) { if (S.ep_st[es] & FL_STATIC) add_edge(30, es); });
            } else {
                gen_ep_moves(sl, [&](uint32_t nsl) { if (S.st[1][nsl] & FL_STATIC) add_edge(1, nsl); });
            }
            std::sort(adj[u].begin(), adj[u].end());
            adj[u].erase(std::unique(adj[u].begin(), adj[u].end()), adj[u].end());
        }

        // Iterative Tarjan SCC
        std::vector<int> disc(N, -1), low(N, 0), scc_id(N, -1);
        std::vector<uint8_t> in_stk(N, 0);
        std::vector<int> tarjan_stk;
        std::vector<std::vector<int>> sccs;
        int timer = 0;
        struct Frame { int u; size_t idx; };
        std::vector<Frame> call_stk;
        for (int start = 0; start < N; ++start) {
            if (disc[start] != -1) continue;
            disc[start] = low[start] = timer++;
            tarjan_stk.push_back(start);
            in_stk[start] = 1;
            call_stk.push_back({start, 0});
            while (!call_stk.empty()) {
                auto &fr = call_stk.back();
                int u = fr.u;
                if (fr.idx < adj[u].size()) {
                    int v = adj[u][fr.idx++];
                    if (disc[v] == -1) {
                        disc[v] = low[v] = timer++;
                        tarjan_stk.push_back(v);
                        in_stk[v] = 1;
                        call_stk.push_back({v, 0});
                    } else if (in_stk[v]) {
                        low[u] = std::min(low[u], disc[v]);
                    }
                } else {
                    if (low[u] == disc[u]) {
                        int cid = int(sccs.size());
                        sccs.emplace_back();
                        while (true) {
                            int w = tarjan_stk.back(); tarjan_stk.pop_back();
                            in_stk[w] = 0;
                            scc_id[w] = cid;
                            sccs.back().push_back(w);
                            if (w == u) break;
                        }
                    }
                    call_stk.pop_back();
                    if (!call_stk.empty()) {
                        int p = call_stk.back().u;
                        low[p] = std::min(low[p], low[u]);
                    }
                }
            }
        }

        const int n_scc = int(sccs.size());
        std::vector<int> scc_indeg(n_scc, 0);
        for (int u = 0; u < N; ++u) {
            for (int v : adj[u]) {
                if (scc_id[u] != scc_id[v]) scc_indeg[scc_id[v]]++;
            }
        }

        std::ofstream gsrc_out(out_dir + "\\gap_src_canon.tsv");
        gsrc_out << "scc_id\tscc_size\tfam\tslot\tscore\tfen4\n";
        std::ofstream gscc_out(out_dir + "\\gap_src_scc_members.tsv");
        gscc_out << "scc_id\tfam\tslot\tscore\tfen4\n";

        int n_src_sccs = 0;
        for (int cid = 0; cid < n_scc; ++cid) {
            if (scc_indeg[cid] != 0) continue;
            n_src_sccs++;
            // Score members and pick cleanest representative!
            std::vector<std::pair<int, int>> scored;
            scored.reserve(sccs[cid].size());
            for (int u : sccs[cid]) {
                int f = gap_nodes[u].first;
                uint32_t sl = gap_nodes[u].second;
                SmallBoard b = (f < 30) ? nc_to_board(f, sl) : ep_to_board(sl);
                int sc = score_gap_candidate(b);
                scored.push_back({sc, u});
            }
            std::sort(scored.begin(), scored.end());
            int best_u = scored[0].second;
            int best_sc = scored[0].first;
            int bf = gap_nodes[best_u].first;
            uint32_t bsl = gap_nodes[best_u].second;
            if (bf < 30) S.st[bf][bsl] |= FL_GAP_SRC;
            else S.ep_st[bsl] |= FL_GAP_SRC;
            SmallBoard bb = (bf < 30) ? nc_to_board(bf, bsl) : ep_to_board(bsl);
            const char *fname = (bf < 30) ? FAMILIES[bf].name : "KPvKP_EP";
            gsrc_out << cid << "\t" << sccs[cid].size() << "\t" << fname << "\t" << bsl << "\t" << best_sc << "\t" << bb.to_fen4() << "\n";
            size_t lim = std::min<size_t>(scored.size(), 16);
            for (size_t k = 0; k < lim; ++k) {
                int u = scored[k].second;
                int f = gap_nodes[u].first;
                uint32_t sl = gap_nodes[u].second;
                SmallBoard b = (f < 30) ? nc_to_board(f, sl) : ep_to_board(sl);
                gscc_out << cid << "\t" << (f < 30 ? FAMILIES[f].name : "KPvKP_EP") << "\t" << sl << "\t" << scored[k].first << "\t" << b.to_fen4() << "\n";
            }
        }
        gsrc_out.close();
        gscc_out.close();

        double t_s4 = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_s40).count();
        std::cout << "Stage 4 Tier 1b (Tarjan SCC) done in " << t_s4 << "s: total GAP_rem=" << N
                  << " canon -> " << n_scc << " SCCs -> " << n_src_sccs << " Source SCCs (GAP_src)!\n" << std::flush;

        // Print per-family Pass-1 breakdown
        std::cout << "\nFamily    Static(full)  Pass1(canon)   U_C1(c)    U_1(c)    U_2(c)   GAP_rem(c)\n";
        std::cout << "-------------------------------------------------------------------------------\n";
        for (int f = 0; f < 30; ++f) {
            uint64_t r1 = 0, uc1 = 0;
            for (uint8_t v : S.st[f]) {
                if (!(v & FL_STATIC)) continue;
                if (v & FL_PASS1) r1++;
                if (v & FL_U_C1) uc1++;
            }
            std::cout << std::left << std::setw(8) << FAMILIES[f].name
                      << std::right << std::setw(14) << EXPECTED_FULL_NC[f]
                      << std::setw(14) << r1
                      << std::setw(10) << uc1
                      << std::setw(10) << u1_per_fam[f]
                      << std::setw(10) << u2_per_fam[f]
                      << std::setw(12) << gap2_per_fam[f].size() << "\n";
        }

        // Dump U_C1, U_1, U_2+, U_EP canonical FEN lists and Pass-1 binary state arrays!
        {
            std::ofstream f_c1(out_dir + "\\u_c1_canon.fens");
            std::ofstream f_u1(out_dir + "\\u_1_canon.fens");
            std::ofstream f_u2(out_dir + "\\u_2plus_canon.fens");
            for (int f = 0; f < 30; ++f) {
                const uint8_t *arr = S.st[f].data();
                uint32_t nsl = FAMILIES[f].n_slots;
                for (uint32_t sl = 0; sl < nsl; ++sl) {
                    uint8_t v = arr[sl];
                    if (v & FL_U_C1) f_c1 << FAMILIES[f].name << "\t" << nc_to_board(f, sl).to_fen4() << "\n";
                    else if (v & FL_U_1) f_u1 << FAMILIES[f].name << "\t" << nc_to_board(f, sl).to_fen4() << "\n";
                    else if (v & FL_U_2PLUS) f_u2 << "2\t" << FAMILIES[f].name << "\t" << nc_to_board(f, sl).to_fen4() << "\n";
                }
            }
            std::ofstream f_ep(out_dir + "\\u_ep_canon.fens");
            for (uint32_t es = 0; es < EP_SLOTS; ++es) {
                if (S.ep_st[es] & (FL_U_1 | FL_U_2PLUS)) {
                    f_ep << ((S.ep_st[es] & FL_U_1) ? "1" : "2") << "\tKPvKP_EP\t" << ep_to_board(es).to_fen4() << "\n";
                }
            }
        }
        S.save_bins(out_dir);
        double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::cout << "PASS 1 COMPLETE & SAVED in " << dt << "s!\n";
        return 0;
    }

    if (mode == "pass2") {
        std::cout << "=== solve4_nc PASS 2 (Final Certification & Partition Reconciliation) ===\n";
        S.load_bins(out_dir);
        // Copy FL_PASS1 -> FL_PASS2 everywhere
        for (int f = 0; f < 30; ++f) {
            for (uint8_t &v : S.st[f]) {
                if (v & FL_PASS1) v |= FL_PASS2;
            }
        }
        for (uint8_t &v : S.ep_st) {
            if (v & FL_PASS1) v |= FL_PASS2;
        }

        // Load certified GAP_src targets (replayed 4-mirror hub proof tree certifies BOTH b and Psi(b)!)
        std::vector<uint32_t> gap_seeds[30];
        int n_cert_nc = 0, n_cert_ep = 0;
        if (!cert_gap_path.empty()) {
            std::ifstream fin(cert_gap_path);
            if (!fin) { std::cerr << "ERROR: cannot open " << cert_gap_path << "\n"; return 1; }
            std::string line;
            while (std::getline(fin, line)) {
                if (line.empty()) continue;
                std::string fen = line;
                size_t pos = line.rfind('\t');
                if (pos != std::string::npos) fen = line.substr(pos + 1);
                SmallBoard b0;
                if (!SmallBoard::from_fen(fen, b0) || !b0.is_static_valid() || b0.n_other != 2 || b0.cr != 0) {
                    std::cerr << "ERROR: invalid certified GAP FEN: " << fen << "\n"; return 1;
                }
                SmallBoard pair_b[2] = {b0, b0.apply_psi()};
                for (int pi = 0; pi < 2; ++pi) {
                    const SmallBoard &b = pair_b[pi];
                    if (b.ep_sq >= 0) {
                        uint32_t es = 0;
                        int wp = (b.col[0] == 0) ? b.sq[0] : b.sq[1];
                        int bp = (b.col[0] == 1) ? b.sq[0] : b.sq[1];
                        bool ok = encode_ep_canon(b.wk, b.bk, wp, bp, b.ep_sq, b.stm, es);
                        assert(ok && (S.ep_st[es] & FL_STATIC));
                        S.ep_st[es] |= FL_PASS2;
                        n_cert_ep++;
                    } else {
                        int fam = -1; uint32_t sl = 0;
                        bool ok = encode_nc_canon(b.wk, b.bk, b.pt[0], b.col[0], b.sq[0],
                                                  b.pt[1], b.col[1], b.sq[1], b.stm, fam, sl);
                        assert(ok && (S.st[fam][sl] & FL_STATIC));
                        assert(!(S.st[fam][sl] & (FL_U_C1 | FL_U_1 | FL_U_2PLUS)));
                        gap_seeds[fam].push_back(sl);
                        n_cert_nc++;
                    }
                }
            }
        }
        // Optional extra depth>=3 unreachables from Tier 3 (both b and Psi(b) are non-castling retro-unreachable!)
        std::vector<std::tuple<int, int, uint32_t>> extra_u;
        if (!extra_u_path.empty()) {
            std::ifstream uin(extra_u_path);
            std::string line;
            while (std::getline(uin, line)) {
                if (line.empty()) continue;
                std::istringstream iss(line);
                int depth = 0; std::string fam_s, fen;
                iss >> depth >> fam_s;
                std::getline(iss >> std::ws, fen);
                SmallBoard b0;
                assert(SmallBoard::from_fen(fen, b0) && b0.is_static_valid());
                SmallBoard pair_b[2] = {b0, b0.apply_psi()};
                for (int pi = 0; pi < 2; ++pi) {
                    const SmallBoard &b = pair_b[pi];
                    int fam = -1; uint32_t sl = 0;
                    assert(encode_nc_canon(b.wk, b.bk, b.pt[0], b.col[0], b.sq[0],
                                           b.pt[1], b.col[1], b.sq[1], b.stm, fam, sl));
                    assert(!(S.st[fam][sl] & FL_PASS2));
                    if (!(S.st[fam][sl] & FL_U_2PLUS)) {
                        S.st[fam][sl] |= FL_U_2PLUS;
                        extra_u.push_back({depth, fam, sl});
                    }
                }
            }
        }

        std::cout << "Loaded certified GAP_src: nc=" << n_cert_nc << ", ep=" << n_cert_ep
                  << ", extra_unreach=" << extra_u.size() << "\n";

        // Run Pass-2 DAG BFS (expands ONLY from newly certified GAP_src!)
        S.run_dag_bfs(gap_seeds, FL_PASS2, n_threads);

        // Reconcile every single slot across all 30 NC families + EP!
        uint64_t tot_static_nc = 0, tot_reach_nc = 0, tot_uc1 = 0, tot_u1 = 0, tot_u2 = 0, tot_gap_final = 0;
        uint64_t tot_p1_nc = 0;
        std::unordered_map<std::string, uint64_t> tax_counts;

        struct FamRow {
            uint64_t stat_f, r_wtm_c, r_btm_c, r_f, p1_f, uc1_f, u1_f, u2_f, gap_f;
        } rows[30]{};

        for (int f = 0; f < 30; ++f) {
            const FamSpec &fs = FAMILIES[f];
            const uint8_t *arr = S.st[f].data();
            uint64_t sc = 0, rc = 0, rw = 0, rb = 0, p1c = 0, uc1 = 0, u1 = 0, u2 = 0, gf = 0;
            for (uint32_t sl = 0; sl < fs.n_slots; ++sl) {
                uint8_t v = arr[sl];
                if (!(v & FL_STATIC)) continue;
                sc++;
                bool is_r = (v & FL_PASS2) != 0;
                bool is_u = (v & (FL_U_C1 | FL_U_1 | FL_U_2PLUS)) != 0;
                assert(!(is_r && is_u)); // Disjointness R_4 \cap U = empty!
                if (v & FL_PASS1) p1c++;
                if (is_r) {
                    rc++;
                    if (fs.is_sym || (sl & 1u) == 0u) rw++; else rb++;
                } else if (v & FL_U_C1) {
                    uc1++;
                    tax_counts["U_C1_KBPvK_corner_bishop"] += 2;
                } else if (v & FL_U_1) {
                    u1++;
                    tax_counts["U_1_" + classify_u1_reason(nc_to_board(f, sl))] += 2;
                } else if (v & FL_U_2PLUS) {
                    u2++;
                    tax_counts[std::string("U_2plus_") + fs.name] += 2;
                } else {
                    gf++;
                }
            }
            assert(sc * 2ULL == EXPECTED_FULL_NC[f]);
            assert(rc + uc1 + u1 + u2 + gf == sc);
            rows[f] = {sc * 2ULL, rw, rb, rc * 2ULL, p1c * 2ULL, uc1 * 2ULL, u1 * 2ULL, u2 * 2ULL, gf * 2ULL};
            tot_static_nc += sc * 2ULL;
            tot_reach_nc += rc * 2ULL;
            tot_p1_nc += p1c * 2ULL;
            tot_uc1 += uc1 * 2ULL;
            tot_u1 += u1 * 2ULL;
            tot_u2 += u2 * 2ULL;
            tot_gap_final += gf * 2ULL;
        }

        // Exact Psi-asymmetry audit across ALL 517,587,320 Arch A NC static states!
        uint64_t psi_asym_archA = 0;
        {
            std::ofstream pout(out_dir + "\\psi_asymmetry_40.tsv");
            pout << "family\tunreach_fen4\treach_psi_mirror_fen4\n";
            for (int f = 0; f < 30; ++f) {
                const FamSpec &fs = FAMILIES[f];
                const uint8_t *arr = S.st[f].data();
                uint64_t fam_asym = 0;
                for (uint32_t sl = 0; sl < fs.n_slots; ++sl) {
                    uint8_t v = arr[sl];
                    if (!(v & FL_STATIC)) continue;
                    if (v & FL_PASS2) continue; // check unreachable states whose Psi-mirror IS reached!
                    SmallBoard b = nc_to_board(f, sl);
                    SmallBoard bp = b.apply_psi();
                    int pf = -1; uint32_t psl = 0;
                    bool ok = encode_nc_canon(bp.wk, bp.bk, bp.pt[0], bp.col[0], bp.sq[0],
                                              bp.pt[1], bp.col[1], bp.sq[1], bp.stm, pf, psl);
                    assert(ok && pf == f);
                    if (arr[psl] & FL_PASS2) {
                        assert(v & FL_U_1); // Must be proven 1-ply unreachable!
                        pout << fs.name << "\t" << b.to_fen4() << "\t" << bp.to_fen4() << "\n";
                        fam_asym++;
                        psi_asym_archA++;
                    }
                }
                if (fam_asym > 0) {
                    std::cout << "  Psi-asymmetry detected in " << fs.name << ": " << fam_asym
                              << " Arch A (" << fam_asym * 2ULL << " full) unreachable mirrors of castling landings!\n";
                }
            }
            std::cout << "  TOTAL Psi-asymmetric NC positions: " << psi_asym_archA
                      << " Arch A (" << psi_asym_archA * 2ULL << " full)\n";
        }

        // EP reconciliation
        uint64_t ep_s = 0, ep_r = 0, ep_u1 = 0, ep_u2 = 0, ep_gf = 0;
        for (uint32_t es = 0; es < EP_SLOTS; ++es) {
            uint8_t v = S.ep_st[es];
            if (!(v & FL_STATIC)) continue;
            ep_s++;
            bool is_r = (v & FL_PASS2) != 0;
            bool is_u = (v & (FL_U_1 | FL_U_2PLUS)) != 0;
            assert(!(is_r && is_u));
            if (is_r) ep_r++;
            else if (v & FL_U_1) ep_u1++;
            else if (v & FL_U_2PLUS) ep_u2++;
            else ep_gf++;
        }
        assert(ep_s == 43786ULL && ep_u1 == 1420ULL);
        tot_gap_final += ep_gf * 2ULL;

        // Append extra depth>=3 unreachables to u_2plus_canon.fens if any
        if (!extra_u.empty()) {
            std::ofstream f_u2(out_dir + "\\u_2plus_canon.fens", std::ios::app);
            for (const auto &[dep, fam, sl] : extra_u) {
                f_u2 << dep << "\t" << FAMILIES[fam].name << "\t" << nc_to_board(fam, sl).to_fen4() << "\n";
            }
        }
        S.save_bins(out_dir);

        // Save taxonomy
        {
            std::ofstream tout(taxonomy_path);
            tout << "=== Experiment 035: Unreachability Taxonomy (Full 4-Man Counts) ===\n";
            std::vector<std::pair<std::string, uint64_t>> items(tax_counts.begin(), tax_counts.end());
            std::sort(items.begin(), items.end());
            for (const auto &[k, v] : items) tout << std::left << std::setw(42) << k << std::right << std::setw(14) << v << "\n";
            tout << std::left << std::setw(42) << "U_EP_prepush_illegal" << std::right << std::setw(14) << ep_u1 * 2ULL << "\n";
            tout << std::left << std::setw(42) << "U_EP_2plus" << std::right << std::setw(14) << ep_u2 * 2ULL << "\n";
        }

        // Save summary JSON (Stage 1 castling totals merged by Python finalizer, or written directly)
        {
            std::ofstream jout(summary_json_path);
            jout << "{\n";
            jout << "  \"architecture\": \"Arch A (Phi-only, 3612 kk, NO Psi folding)\",\n";
            jout << "  \"psi_asymmetric_full\": " << psi_asym_archA * 2ULL << ",\n";
            jout << "  \"nc_static_full\": " << tot_static_nc << ",\n";
            jout << "  \"nc_pass1_full\": " << tot_p1_nc << ",\n";
            jout << "  \"nc_reached_full\": " << tot_reach_nc << ",\n";
            jout << "  \"nc_u_c1_full\": " << tot_uc1 << ",\n";
            jout << "  \"nc_u_1_full\": " << tot_u1 << ",\n";
            jout << "  \"nc_u_2plus_full\": " << tot_u2 << ",\n";
            jout << "  \"nc_gap_final_full\": " << (tot_gap_final - ep_gf * 2ULL) << ",\n";
            jout << "  \"ep_static_full\": " << ep_s * 2ULL << ",\n";
            jout << "  \"ep_reached_full\": " << ep_r * 2ULL << ",\n";
            jout << "  \"ep_u1_full\": " << ep_u1 * 2ULL << ",\n";
            jout << "  \"ep_u2_full\": " << ep_u2 * 2ULL << ",\n";
            jout << "  \"ep_gap_final_full\": " << ep_gf * 2ULL << ",\n";
            jout << "  \"families\": [\n";
            for (int f = 0; f < 30; ++f) {
                const auto &r = rows[f];
                // Arch A (Phi-only, all 3,612 kk): r.r_wtm_c and r.r_btm_c are direct one-dir counts!
                uint64_t od_w = r.r_wtm_c;
                uint64_t od_b = FAMILIES[f].is_sym ? od_w : r.r_btm_c;
                jout << "    {\"id\": " << f << ", \"name\": \"" << FAMILIES[f].name << "\", "
                     << "\"sym\": " << (FAMILIES[f].is_sym ? "true" : "false") << ", "
                     << "\"static_full\": " << r.stat_f << ", "
                     << "\"reached_one_dir_wtm\": " << od_w << ", "
                     << "\"reached_one_dir_btm\": " << od_b << ", "
                     << "\"reached_full\": " << r.r_f << ", "
                     << "\"pass1_full\": " << r.p1_f << ", "
                     << "\"u_c1_full\": " << r.uc1_f << ", "
                     << "\"u_1_full\": " << r.u1_f << ", "
                     << "\"u_2plus_full\": " << r.u2_f << ", "
                     << "\"gap_final_full\": " << r.gap_f << "}"
                     << (f < 29 ? "," : "") << "\n";
            }
            jout << "  ]\n}\n";
        }

        std::cout << "\n=== PASS 2 FINAL NO-CASTLING + EP SUMMARY (Arch A, Phi-only) ===\n";
        std::cout << "  NC Static:      " << tot_static_nc << "\n";
        std::cout << "  NC Reached:     " << tot_reach_nc << " (Pass1=" << tot_p1_nc << ", +GAP=" << (tot_reach_nc - tot_p1_nc) << ")\n";
        std::cout << "  NC U_C1:        " << tot_uc1 << "\n";
        std::cout << "  NC U_1:         " << tot_u1 << "\n";
        std::cout << "  NC U_2+:        " << tot_u2 << "\n";
        std::cout << "  EP Static:      " << ep_s * 2ULL << " -> Reached=" << ep_r * 2ULL << ", U_1=" << ep_u1 * 2ULL << ", U_2=" << ep_u2 * 2ULL << "\n";
        std::cout << "  GAP_FINAL (NC+EP): " << tot_gap_final << " (TARGET = 0!)\n";
        return 0;
    }

    std::cerr << "Specify --movegen-audit, --pass1, or --pass2\n";
    return 1;
}
