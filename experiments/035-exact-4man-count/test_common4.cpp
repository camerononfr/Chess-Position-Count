// Fast unit test for common4.hpp (< 2s, 1 thread):
// 1. Verifies Arch A-LR static counts across all 30 NC families + KPvKP_EP + KBPvK C1
// 2. Verifies encode/decode round-trip and Psi/Phi invariance
// 3. Verifies all 9 edge-case witnesses W1a-W1c, W2, W3, W4, W5, W6, W7
// 4. Verifies retro completeness on stdin FEN transition pairs (fed by test_common4.py from python-chess)

#include "common4.hpp"
#include <chrono>
#include <iostream>
#include <sstream>

using namespace d14;

static const uint64_t EXPECTED_FULL_NC[30] = {
    // Level 2
    14876172ULL, 14872176ULL,
    // Level 1
    33593716ULL, 36253272ULL, 37765388ULL, 38797828ULL,
    33409888ULL, 36126096ULL, 37708736ULL, 38743080ULL,
    // Level 0: K2 like
    19317704ULL, 21985768ULL, 23824640ULL, 25159888ULL,
    // Level 0: K2 dist
    41143760ULL, 42718032ULL, 43811760ULL, 46054848ULL, 47131264ULL, 49072176ULL,
    // Level 0: K11 sym
    17905216ULL, 21561456ULL, 23664928ULL, 25070512ULL,
    // Level 0: K11 asym
    39466672ULL, 41570144ULL, 42975728ULL, 45226384ULL, 46631968ULL, 48735440ULL
};

static int run_internal_tests() {
    auto t0 = std::chrono::steady_clock::now();
    // 1. Check exact total slots (Arch A, Phi-only, 3,612 kk)
    uint64_t total_slots = 0;
    for (int f = 0; f < 30; ++f) total_slots += FAMILIES[f].n_slots;
    if (total_slots != 666515136ULL) {
        std::cerr << "FAIL: total_slots=" << total_slots << " != 666515136\n";
        return 1;
    }

    // 2. Direct loop over all 3612 kk_id x piece pairs for all 30 families (~1.5s)
    uint64_t total_canon_nc = 0;
    uint64_t c1_canon = 0;
    for (int f = 0; f < 30; ++f) {
        const FamSpec &fs = FAMILIES[f];
        uint64_t cnt = 0;
        for (uint32_t kk = 0; kk < 3612; ++kk) {
            int wk = TBL.id_to_wk[kk];
            int bk = TBL.id_to_bk[kk];
            uint64_t k_occ = (1ULL << wk) | (1ULL << bk);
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
                    // stm=0 (WTM): bk not attacked by s1 or s2
                    bool bk_chk = TBL.piece_attacks_sq(fs.pt1, 0, s1, bk, occ) ||
                                  TBL.piece_attacks_sq(fs.pt2, 0, s2, bk, occ);
                    if (!bk_chk) {
                        cnt++;
                        if (f == 4 && ((s1 == SQ_A1 && s2 == SQ_B2) || (s1 == SQ_H1 && s2 == SQ_G2))) c1_canon++;
                    }
                    // stm=1 (BTM): wk never attacked by Black (no Black pieces!)
                    cnt++;
                    if (f == 4 && ((s1 == SQ_A1 && s2 == SQ_B2) || (s1 == SQ_H1 && s2 == SQ_G2))) c1_canon++;
                } else {
                    // K+1 vs K+1: piece1 White, piece2 Black
                    if (!TBL.piece_attacks_sq(fs.pt1, 0, s1, bk, occ)) cnt++; // stm=0
                    if (!fs.is_sym) {
                        if (!TBL.piece_attacks_sq(fs.pt2, 1, s2, wk, occ)) cnt++; // stm=1
                    }
                }
            }
        }
        uint64_t full = cnt * 2ULL;
        if (full != EXPECTED_FULL_NC[f]) {
            std::cerr << "FAIL family " << fs.name << ": got full=" << full << " expected=" << EXPECTED_FULL_NC[f] << "\n";
            return 1;
        }
        total_canon_nc += cnt;
    }

    // Check KPvKP_EP canonical static counts (Arch A: Phi-only, 3612 * 14 = 50,568 slots)
    uint64_t ep_canon = 0, ep_pre_bad = 0;
    for (uint32_t slot = 0; slot < 3612u * 14u; ++slot) {
        int wk, bk, wp, bp, ep_sq;
        decode_ep_canon(slot, wk, bk, wp, bp, ep_sq);
        int orig_sq = sq_of(file_of(bp), 6);
        if (wk == wp || wk == bp || wk == ep_sq || wk == orig_sq) continue;
        if (bk == wp || bk == bp || bk == ep_sq || bk == orig_sq) continue;
        if ((TBL.wpawn_atk[wp] >> bk) & 1ULL) continue;
        ep_canon++;
        if ((TBL.bpawn_atk[orig_sq] >> wk) & 1ULL) ep_pre_bad++;
    }

    if (total_canon_nc * 2ULL != 1035174640ULL || ep_canon != 43786ULL || ep_pre_bad != 1420ULL || c1_canon != 13306ULL) {
        std::cerr << "FAIL totals: nc=" << total_canon_nc * 2ULL << " ep=" << ep_canon
                  << " ep_bad=" << ep_pre_bad << " c1=" << c1_canon << "\n";
        return 1;
    }

    // 3. Test encode/decode round-trip and Phi invariance (NO Psi folding!) on 6,000 samples across all 30 families
    uint64_t rng = 0x123456789abcdef0ULL;
    auto next_u64 = [&]() {
        rng ^= rng >> 12; rng ^= rng << 25; rng ^= rng >> 27;
        return rng * 2685821657736338717ULL;
    };
    int rt_checked = 0;
    for (int f = 0; f < 30; ++f) {
        const FamSpec &fs = FAMILIES[f];
        int found = 0;
        while (found < 200) {
            uint32_t sl = uint32_t(next_u64() % fs.n_slots);
            SmallBoard b = nc_to_board(f, sl);
            if (!b.is_static_valid(false)) continue;
            found++;
            rt_checked++;
            for (int sym = 0; sym < 2; ++sym) {
                SmallBoard bs = (sym == 1) ? b.apply_phi() : b;
                int ef = -1; uint32_t esl = 0;
                bool ok = encode_nc_canon(bs.wk, bs.bk, bs.pt[0], bs.col[0], bs.sq[0],
                                          bs.pt[1], bs.col[1], bs.sq[1], bs.stm, ef, esl);
                if (!ok || ef != f || esl != sl) {
                    std::cerr << "FAIL sym roundtrip fam=" << fs.name << " sym=" << sym << " fen=" << bs.to_fen4() << "\n";
                    return 1;
                }
            }
        }
    }

    // 4. Test all 9 witnesses W1a-W1c, W2..W7 + C1 + Psi-asymmetry O-O+/O-O-O+ witnesses!
    struct Witness { const char *tag; const char *fen; bool expect_d1; bool expect_d2; };
    Witness witnesses[] = {
        {"W1a (KBPvK C1-desc b2-b3+)",     "8/8/8/8/3k4/1P6/8/B3K3 b - -",      false, false},
        {"W1b (KBPvK C1-desc b2-b4+)",     "8/8/8/8/1P1k4/8/8/B3K3 b - -",      false, false},
        {"W1c (KBPvK C1-desc b2xa3+)",     "8/8/8/8/3k4/P7/8/B3K3 b - -",       false, false},
        {"W2  (KPvKB 2-ply unreachable)",  "8/8/8/8/8/1k6/bP6/K7 b - -",        true,  false},
        {"W3  (KRRvK cr=K btm Rh1 chk)",   "8/8/8/7k/8/8/8/R3K2R b K -",        false, false},
        {"W4  (KRvKB cr=K wtm ba5+kb6)",   "8/8/1k6/b7/8/8/8/4K2R w K -",       false, false},
        {"W5  (KRRvK prom double check)",  "2Rk4/8/8/8/8/8/8/3R1K2 b - -",      true,  true},
        {"W6  (KRvKR cr=K cap-prom only)", "8/8/8/8/8/8/6k1/4K1rR w K -",       true,  true},
        {"W7  (KRPvK cr=K 5-man cap-disc)","8/8/8/8/8/6Pk/8/4K2R b K -",        true,  true},
        {"C1  (KBPvK Ba1+Pb2)",            "8/8/8/8/3k4/8/1P6/B3K3 b - -",      false, false},
        {"PSI_O-O_ok  (KRPvK O-O+ real)",  "8/8/8/8/8/8/5P2/2k2RK1 b - -",      true,  true},
        {"PSI_O-O_bad (KRPvK Psi mirror)", "8/8/8/8/8/8/2P5/1KR2k2 b - -",      false, false},
        {"PSI_OOO_ok  (KRvKN O-O-O+ real)","8/8/8/8/8/8/3n4/2KR2k1 b - -",      true,  true},
        {"PSI_OOO_bad (KRvKN Psi mirror)", "8/8/8/8/8/8/4n3/1k2RK2 b - -",      false, false},
    };
    for (const auto &w : witnesses) {
        SmallBoard b;
        if (!SmallBoard::from_fen(w.fen, b) || !b.is_static_valid()) {
            std::cerr << "FAIL parse/valid witness " << w.tag << "\n";
            return 1;
        }
        bool d1 = has_retro_depth(b, 1);
        bool d2 = has_retro_depth(b, 2);
        if (d1 != w.expect_d1 || d2 != w.expect_d2) {
            std::cerr << "FAIL witness " << w.tag << ": got d1=" << d1 << " d2=" << d2
                      << " expect d1=" << w.expect_d1 << " d2=" << w.expect_d2 << "\n";
            return 1;
        }
    }
    SmallBoard c1b;
    SmallBoard::from_fen("8/8/8/8/3k4/8/1P6/B3K3 b - -", c1b);
    if (!c1b.is_c1_unreachable()) { std::cerr << "FAIL C1 check\n"; return 1; }

    double dt = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::cout << "INTERNAL_TESTS_PASS (Arch A Phi-only): all 30 NC families exact (1,035,174,640), "
              << "EP exact (43,786 canon / 1,420 pre-push bad), C1 exact (13,306 canon = 26,612 full), "
              << rt_checked << "x2 Phi roundtrips OK, 14/14 witnesses (incl. Psi-asymmetry) OK in " << dt << "s\n";
    return 0;
}

static int run_retro_stream_check() {
    // Reads lines: "<y_fen4>\t<mv_uci>\t<x_fen4>" from stdin; checks enumerate_1ply_preds(x) finds matching y + mv!
    std::string line;
    int total = 0, missed = 0;
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        size_t t1 = line.find('\t');
        size_t t2 = line.find('\t', t1 + 1);
        std::string y_fen = line.substr(0, t1);
        std::string mv_uci = line.substr(t1 + 1, t2 - t1 - 1);
        std::string x_fen = line.substr(t2 + 1);

        SmallBoard x, y_want;
        if (!SmallBoard::from_fen(x_fen, x) || !SmallBoard::from_fen(y_fen, y_want)) {
            std::cerr << "PARSE FAIL: " << line << "\n";
            return 1;
        }
        if (!x.is_static_valid() || !y_want.is_static_valid()) {
            std::cerr << "STATIC VALID FAIL: " << line << "\n";
            return 1;
        }
        // Note: y_want might have higher cr than x (e.g. losing castling rights on non-castling move),
        // or y_want might have ep_sq set when mv_uci was NOT an EP capture.
        // Our retro engine produces y with y.cr = x.cr (or +castle_bit) and y.ep_sq = -1 (unless EP capture),
        // so we match exact piece placement + stm + mv_uci!
        std::string y_want_board = y_fen.substr(0, y_fen.find(' '));
        bool found = false;
        enumerate_1ply_preds(x, [&](const SmallBoard &y, const RetroMove &rm) -> bool {
            if (rm.to_uci() == mv_uci) {
                std::string yf = y.to_fen4();
                if (yf.substr(0, yf.find(' ')) == y_want_board && y.stm == y_want.stm) {
                    // For EP capture, also verify y.ep_sq == y_want.ep_sq!
                    if (rm.kind == 5 && y.ep_sq != y_want.ep_sq) return false;
                    found = true;
                    return true;
                }
            }
            return false;
        });
        total++;
        if (!found) {
            missed++;
            if (missed <= 10) {
                std::cerr << "RETRO MISS: y=" << y_fen << " mv=" << mv_uci << " x=" << x_fen << "\n";
            }
        }
    }
    std::cout << "RETRO_STREAM_CHECK: total=" << total << " missed=" << missed << "\n";
    return missed == 0 ? 0 : 1;
}

int main(int argc, char **argv) {
    set_low_priority();
    TBL.init();
    if (argc > 1 && std::string(argv[1]) == "--retro-stream") {
        return run_retro_stream_check();
    }
    return run_internal_tests();
}
