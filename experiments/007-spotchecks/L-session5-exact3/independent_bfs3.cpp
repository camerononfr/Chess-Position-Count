// Independent Verifier V-K2 — Clean-room independent 3-man static enumerator & forward BFS
// Written from scratch without reading or copying solve3.cpp.
// Compiles to D:\tools\tmp\vk2\independent_bfs3.exe

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <queue>
#include <random>
#include <sstream>
#include <string>
#include <vector>

using namespace std;

// Colors: 0 = White, 1 = Black
// Piece types: 0 = Q, 1 = R, 2 = B, 3 = N, 4 = P
static constexpr int WHITE = 0;
static constexpr int BLACK = 1;
static constexpr int PT_Q = 0;
static constexpr int PT_R = 1;
static constexpr int PT_B = 2;
static constexpr int PT_N = 3;
static constexpr int PT_P = 4;

static constexpr int NC_TOTAL_SLOTS = 2 * 5 * 2 * 64 * 64 * 64; // 5,242,880

inline int sq_rank(int sq) { return sq >> 3; }
inline int sq_file(int sq) { return sq & 7; }
inline int make_sq(int r, int f) { return (r << 3) | f; }
inline bool on_board(int r, int f) { return r >= 0 && r < 8 && f >= 0 && f < 8; }

inline bool kings_adjacent(int a, int b) {
    int dr = abs(sq_rank(a) - sq_rank(b));
    int df = abs(sq_file(a) - sq_file(b));
    return dr <= 1 && df <= 1;
}

inline int nc_index(int owner, int ptype, int stm, int wk, int bk, int psq) {
    return (((((owner * 5 + ptype) * 2 + stm) * 64 + wk) * 64 + bk) * 64) + psq;
}

inline void decode_nc(int idx, int &owner, int &ptype, int &stm, int &wk, int &bk, int &psq) {
    psq = idx & 63; idx >>= 6;
    bk  = idx & 63; idx >>= 6;
    wk  = idx & 63; idx >>= 6;
    stm = idx & 1;  idx >>= 1;
    ptype = idx % 5;
    owner = idx / 5;
}

inline int sgn(int x) { return (x > 0) - (x < 0); }

// True iff piece (owner, ptype) on psq attacks target, with single possible blocker b1 (and optional b2 = -1)
bool piece_attacks(int owner, int ptype, int psq, int target, int b1, int b2 = -1) {
    if (psq == target) return false;
    int r1 = sq_rank(psq), f1 = sq_file(psq);
    int r2 = sq_rank(target), f2 = sq_file(target);
    int dr = r2 - r1, df = f2 - f1;
    int adr = abs(dr), adf = abs(df);

    if (ptype == PT_N) {
        return (adr == 1 && adf == 2) || (adr == 2 && adf == 1);
    }
    if (ptype == PT_P) {
        int dir = (owner == WHITE) ? 1 : -1;
        return dr == dir && adf == 1;
    }
    bool slide = false;
    if (ptype == PT_R) slide = (dr == 0 || df == 0);
    else if (ptype == PT_B) slide = (adr == adf);
    else if (ptype == PT_Q) slide = (dr == 0 || df == 0 || adr == adf);
    if (!slide) return false;

    int sr = sgn(dr), sf = sgn(df);
    int r = r1 + sr, f = f1 + sf;
    while (r != r2 || f != f2) {
        int cur = make_sq(r, f);
        if (cur == b1 || cur == b2) return false;
        r += sr;
        f += sf;
    }
    return true;
}

bool is_static_legal_nc(int owner, int ptype, int stm, int wk, int bk, int psq) {
    if (wk == bk || psq == wk || psq == bk) return false;
    if (kings_adjacent(wk, bk)) return false;
    if (ptype == PT_P) {
        int pr = sq_rank(psq);
        if (pr == 0 || pr == 7) return false;
    }
    int own_k = (owner == WHITE) ? wk : bk;
    int opp_k = (owner == WHITE) ? bk : wk;
    if (stm == owner) {
        // Opponent is side NOT to move: opponent king must not be in check
        if (piece_attacks(owner, ptype, psq, opp_k, own_k)) return false;
    }
    return true;
}

string sq_to_str(int sq) {
    string s(2, ' ');
    s[0] = char('a' + sq_file(sq));
    s[1] = char('1' + sq_rank(sq));
    return s;
}

char piece_char(int owner, int ptype) {
    static const char WCHARS[5] = {'Q', 'R', 'B', 'N', 'P'};
    static const char BCHARS[5] = {'q', 'r', 'b', 'n', 'p'};
    return (owner == WHITE) ? WCHARS[ptype] : BCHARS[ptype];
}

string to_fen_nc(int owner, int ptype, int stm, int wk, int bk, int psq) {
    char board[64];
    fill(begin(board), end(board), 0);
    board[wk] = 'K';
    board[bk] = 'k';
    board[psq] = piece_char(owner, ptype);

    string fen;
    for (int r = 7; r >= 0; --r) {
        int empty = 0;
        for (int f = 0; f < 8; ++f) {
            char c = board[make_sq(r, f)];
            if (!c) {
                ++empty;
            } else {
                if (empty) { fen.push_back(char('0' + empty)); empty = 0; }
                fen.push_back(c);
            }
        }
        if (empty) fen.push_back(char('0' + empty));
        if (r > 0) fen.push_back('/');
    }
    fen += (stm == WHITE) ? " w - -" : " b - -";
    return fen;
}

struct CastlingSpec {
    char sym;
    int owner;
    int k_sq;
    int r_sq;
    int k_dest;
    int r_dest;
    int empty_sq[3]; // squares between k and r (padded with -1)
    int no_atk_sq[3]; // squares king starts/passes/lands on (k_sq, transit, k_dest)
};

static const CastlingSpec CSPECS[4] = {
    // K: e1=4, h1=7, g1=6, f1=5
    {'K', WHITE, 4, 7, 6, 5, {5, 6, -1}, {4, 5, 6}},
    // Q: e1=4, a1=0, c1=2, d1=3; b1=1 empty only, not checked for attack
    {'Q', WHITE, 4, 0, 2, 3, {1, 2, 3}, {4, 3, 2}},
    // k: e8=60, h8=63, g8=62, f8=61
    {'k', BLACK, 60, 63, 62, 61, {61, 62, -1}, {60, 61, 62}},
    // q: e8=60, a8=56, c8=58, d8=59; b8=57 empty only
    {'q', BLACK, 60, 56, 58, 59, {57, 58, 59}, {60, 59, 58}}
};

string to_fen_castling3(int c, int opp_k, int stm) {
    const auto &sp = CSPECS[c];
    char board[64];
    fill(begin(board), end(board), 0);
    if (sp.owner == WHITE) {
        board[sp.k_sq] = 'K';
        board[sp.r_sq] = 'R';
        board[opp_k] = 'k';
    } else {
        board[sp.k_sq] = 'k';
        board[sp.r_sq] = 'r';
        board[opp_k] = 'K';
    }
    string fen;
    for (int r = 7; r >= 0; --r) {
        int empty = 0;
        for (int f = 0; f < 8; ++f) {
            char ch = board[make_sq(r, f)];
            if (!ch) ++empty;
            else {
                if (empty) { fen.push_back(char('0' + empty)); empty = 0; }
                fen.push_back(ch);
            }
        }
        if (empty) fen.push_back(char('0' + empty));
        if (r > 0) fen.push_back('/');
    }
    fen += (stm == WHITE) ? " w " : " b ";
    fen.push_back(sp.sym);
    fen += " -";
    return fen;
}

bool parse_nc_fen(const string &fen, int &out_idx) {
    istringstream iss(fen);
    string placement, stm_s, cr_s, ep_s;
    if (!(iss >> placement >> stm_s >> cr_s >> ep_s)) return false;
    if (cr_s != "-" || ep_s != "-") return false;
    int stm = (stm_s == "w") ? WHITE : BLACK;
    int wk = -1, bk = -1, psq = -1, owner = -1, ptype = -1;
    int r = 7, f = 0;
    for (char ch : placement) {
        if (ch == '/') { --r; f = 0; }
        else if (ch >= '1' && ch <= '8') { f += (ch - '0'); }
        else {
            int sq = make_sq(r, f);
            ++f;
            if (ch == 'K') wk = sq;
            else if (ch == 'k') bk = sq;
            else {
                if (psq != -1) return false; // > 3 pieces
                psq = sq;
                owner = isupper(static_cast<unsigned char>(ch)) ? WHITE : BLACK;
                char u = char(toupper(static_cast<unsigned char>(ch)));
                if (u == 'Q') ptype = PT_Q;
                else if (u == 'R') ptype = PT_R;
                else if (u == 'B') ptype = PT_B;
                else if (u == 'N') ptype = PT_N;
                else if (u == 'P') ptype = PT_P;
                else return false;
            }
        }
    }
    if (wk < 0 || bk < 0 || psq < 0) return false;
    out_idx = nc_index(owner, ptype, stm, wk, bk, psq);
    return true;
}

bool parse_castling4_seed(const string &fen, int &c_out, int &qsq_out, int &oppk_out, int &stm_out) {
    istringstream iss(fen);
    string placement, stm_s, cr_s, ep_s;
    if (!(iss >> placement >> stm_s >> cr_s >> ep_s)) return false;
    if (cr_s.size() != 1 || ep_s != "-") return false;
    c_out = -1;
    for (int i = 0; i < 4; ++i) if (CSPECS[i].sym == cr_s[0]) c_out = i;
    if (c_out < 0) return false;
    const auto &sp = CSPECS[c_out];
    stm_out = (stm_s == "w") ? WHITE : BLACK;

    int wk = -1, bk = -1, rsq = -1, qsq = -1;
    int r = 7, f = 0;
    for (char ch : placement) {
        if (ch == '/') { --r; f = 0; }
        else if (ch >= '1' && ch <= '8') { f += (ch - '0'); }
        else {
            int sq = make_sq(r, f);
            ++f;
            if (ch == 'K') wk = sq;
            else if (ch == 'k') bk = sq;
            else if ((sp.owner == WHITE && ch == 'R') || (sp.owner == BLACK && ch == 'r')) rsq = sq;
            else if ((sp.owner == WHITE && ch == 'Q') || (sp.owner == BLACK && ch == 'q')) qsq = sq;
            else return false;
        }
    }
    int own_k = (sp.owner == WHITE) ? wk : bk;
    int opp_k = (sp.owner == WHITE) ? bk : wk;
    if (own_k != sp.k_sq || rsq != sp.r_sq || qsq < 0 || opp_k < 0) return false;
    qsq_out = qsq;
    oppk_out = opp_k;
    return true;
}

struct Edge {
    int dst;
    string uci;
};

// Generate ALL legal non-capture moves from a statically legal no-castling 3-man state
void gen_nc_moves(int idx, vector<Edge> &out) {
    out.clear();
    int owner, ptype, stm, wk, bk, psq;
    decode_nc(idx, owner, ptype, stm, wk, bk, psq);
    int own_k = (owner == WHITE) ? wk : bk;
    int opp_k = (owner == WHITE) ? bk : wk;
    int opp = 1 - owner;

    static const int KDR[8] = {-1,-1,-1, 0, 0, 1, 1, 1};
    static const int KDF[8] = {-1, 0, 1,-1, 1,-1, 0, 1};
    static const int NDR[8] = {-2,-2,-1,-1, 1, 1, 2, 2};
    static const int NDF[8] = {-1, 1,-2, 2,-2, 2,-1, 1};

    if (stm == owner) {
        // 1. Own king quiet moves
        int kr = sq_rank(own_k), kf = sq_file(own_k);
        for (int d = 0; d < 8; ++d) {
            int nr = kr + KDR[d], nf = kf + KDF[d];
            if (!on_board(nr, nf)) continue;
            int nsq = make_sq(nr, nf);
            if (nsq == psq || kings_adjacent(nsq, opp_k)) continue;
            int nwk = (owner == WHITE) ? nsq : wk;
            int nbk = (owner == WHITE) ? bk : nsq;
            out.push_back({nc_index(owner, ptype, opp, nwk, nbk, psq), sq_to_str(own_k) + sq_to_str(nsq)});
        }
        // 2. Own piece quiet moves (+ quiet promotions)
        int pr = sq_rank(psq), pf = sq_file(psq);
        if (ptype == PT_N) {
            for (int d = 0; d < 8; ++d) {
                int nr = pr + NDR[d], nf = pf + NDF[d];
                if (!on_board(nr, nf)) continue;
                int nsq = make_sq(nr, nf);
                if (nsq == own_k || nsq == opp_k) continue;
                out.push_back({nc_index(owner, ptype, opp, wk, bk, nsq), sq_to_str(psq) + sq_to_str(nsq)});
            }
        } else if (ptype == PT_P) {
            int dir = (owner == WHITE) ? 1 : -1;
            int prom_rank = (owner == WHITE) ? 7 : 0;
            int start_rank = (owner == WHITE) ? 1 : 6;
            int nr = pr + dir;
            if (on_board(nr, pf)) {
                int nsq = make_sq(nr, pf);
                if (nsq != own_k && nsq != opp_k) {
                    if (nr == prom_rank) {
                        static const char PCHR[4] = {'q', 'r', 'b', 'n'};
                        for (int pt = 0; pt < 4; ++pt) {
                            out.push_back({nc_index(owner, pt, opp, wk, bk, nsq), sq_to_str(psq) + sq_to_str(nsq) + PCHR[pt]});
                        }
                    } else {
                        out.push_back({nc_index(owner, PT_P, opp, wk, bk, nsq), sq_to_str(psq) + sq_to_str(nsq)});
                        if (pr == start_rank) {
                            int nr2 = pr + 2 * dir;
                            int nsq2 = make_sq(nr2, pf);
                            if (nsq2 != own_k && nsq2 != opp_k) {
                                out.push_back({nc_index(owner, PT_P, opp, wk, bk, nsq2), sq_to_str(psq) + sq_to_str(nsq2)});
                            }
                        }
                    }
                }
            }
        } else {
            // Sliders: Q, R, B
            int d_start = (ptype == PT_B) ? 4 : 0;
            int d_end   = (ptype == PT_R) ? 4 : 8;
            static const int SDR[8] = {-1, 1, 0, 0, -1, -1, 1, 1};
            static const int SDF[8] = { 0, 0,-1, 1, -1,  1,-1, 1};
            for (int d = d_start; d < d_end; ++d) {
                int nr = pr + SDR[d], nf = pf + SDF[d];
                while (on_board(nr, nf)) {
                    int nsq = make_sq(nr, nf);
                    if (nsq == own_k || nsq == opp_k) break;
                    out.push_back({nc_index(owner, ptype, opp, wk, bk, nsq), sq_to_str(psq) + sq_to_str(nsq)});
                    nr += SDR[d];
                    nf += SDF[d];
                }
            }
        }
    } else {
        // Opponent bare king moves (excluding capturing psq, which leaves 3-man space)
        int kr = sq_rank(opp_k), kf = sq_file(opp_k);
        for (int d = 0; d < 8; ++d) {
            int nr = kr + KDR[d], nf = kf + KDF[d];
            if (!on_board(nr, nf)) continue;
            int nsq = make_sq(nr, nf);
            if (nsq == own_k || nsq == psq) continue;
            if (kings_adjacent(nsq, own_k)) continue;
            if (piece_attacks(owner, ptype, psq, nsq, own_k)) continue;
            int nwk = (owner == WHITE) ? wk : nsq;
            int nbk = (owner == WHITE) ? nsq : bk;
            out.push_back({nc_index(owner, ptype, owner, nwk, nbk, psq), sq_to_str(opp_k) + sq_to_str(nsq)});
        }
    }
}

int main(int argc, char **argv) {
    if (argc < 3) {
        cerr << "Usage: independent_bfs3 <seeds_tsv> <out_dir>\n";
        return 1;
    }
    string seeds_path = argv[1];
    string out_dir = argv[2];

    // 1. Enumerate static legality for no-castling 3-man universe
    vector<uint8_t> is_static(NC_TOTAL_SLOTS, 0);
    long long static_cnt[2][5][2] = {}; // [owner][ptype][rel_turn: 0=otm, 1=opp]
    long long total_static_nc = 0;

    for (int owner = 0; owner < 2; ++owner) {
        for (int ptype = 0; ptype < 5; ++ptype) {
            for (int stm = 0; stm < 2; ++stm) {
                int rel = (stm == owner) ? 0 : 1;
                for (int wk = 0; wk < 64; ++wk) {
                    for (int bk = 0; bk < 64; ++bk) {
                        if (kings_adjacent(wk, bk)) continue;
                        int p_lo = (ptype == PT_P) ? 8 : 0;
                        int p_hi = (ptype == PT_P) ? 56 : 64;
                        for (int psq = p_lo; psq < p_hi; ++psq) {
                            if (is_static_legal_nc(owner, ptype, stm, wk, bk, psq)) {
                                is_static[nc_index(owner, ptype, stm, wk, bk, psq)] = 1;
                                static_cnt[owner][ptype][rel]++;
                                total_static_nc++;
                            }
                        }
                    }
                }
            }
        }
    }

    // Static legality for castling-right 3-man universe
    bool castling_static[4][64][2] = {}; // [c][opp_k][rel_turn: 0=otm, 1=opp]
    long long castling_static_cnt[4][2] = {};
    long long total_static_castling = 0;
    for (int c = 0; c < 4; ++c) {
        const auto &sp = CSPECS[c];
        for (int opp_k = 0; opp_k < 64; ++opp_k) {
            if (opp_k == sp.k_sq || opp_k == sp.r_sq || kings_adjacent(sp.k_sq, opp_k)) continue;
            // rel=0 (owner to move): opp_k must not be attacked by rook
            if (!piece_attacks(sp.owner, PT_R, sp.r_sq, opp_k, sp.k_sq)) {
                castling_static[c][opp_k][0] = true;
                castling_static_cnt[c][0]++;
                total_static_castling++;
            }
            // rel=1 (opponent to move): always statically legal
            castling_static[c][opp_k][1] = true;
            castling_static_cnt[c][1]++;
            total_static_castling++;
        }
    }

    cout << "=== INDEPENDENT 3-MAN STATIC ENUMERATION ===\n";
    static const char *PNAMES[5] = {"KQ", "KR", "KB", "KN", "KP"};
    static const char *CNAMES[2] = {"W", "B"};
    for (int ptype = 0; ptype < 5; ++ptype) {
        for (int owner = 0; owner < 2; ++owner) {
            long long otm = static_cnt[owner][ptype][0];
            long long opp = static_cnt[owner][ptype][1];
            cout << "  " << PNAMES[ptype] << " (" << CNAMES[owner] << ") vs K [-]: "
                 << otm << " / " << opp << " = " << (otm + opp) << "\n";
        }
    }
    cout << "  Subtotal no-castling: " << total_static_nc << "\n";
    for (int c = 0; c < 4; ++c) {
        cout << "  Castling '" << CSPECS[c].sym << "': "
             << castling_static_cnt[c][0] << " / " << castling_static_cnt[c][1]
             << " = " << (castling_static_cnt[c][0] + castling_static_cnt[c][1]) << "\n";
    }
    cout << "  Subtotal castling   : " << total_static_castling << "\n";
    cout << "  GRAND TOTAL S_3     : " << (total_static_nc + total_static_castling) << "\n\n";

    // 2. Load verified seeds from replay step (format: kind \t tag \t fen)
    vector<string> castling_seed_fens;
    vector<int> nc_seed_idxs;
    vector<int> gap_seed_idxs;

    ifstream sf(seeds_path);
    if (!sf) { cerr << "Failed to open " << seeds_path << "\n"; return 1; }
    string line;
    while (getline(sf, line)) {
        if (line.empty()) continue;
        size_t t1 = line.find('\t');
        size_t t2 = line.find('\t', t1 + 1);
        string kind = line.substr(0, t1);
        string fen = line.substr(t2 + 1);
        if (kind == "castling_seed") {
            castling_seed_fens.push_back(fen);
        } else {
            int idx = -1;
            if (!parse_nc_fen(fen, idx) || !is_static[idx]) {
                cerr << "ERROR: seed FEN not in static nc S_3: " << fen << "\n";
                return 1;
            }
            if (kind == "nc_seed") nc_seed_idxs.push_back(idx);
            else gap_seed_idxs.push_back(idx);
        }
    }
    cout << "Loaded verified seeds: castling=" << castling_seed_fens.size()
         << ", nc_seed=" << nc_seed_idxs.size()
         << ", gap_seeds=" << gap_seed_idxs.size() << "\n\n";

    // 3. 4-man Castling BFS from the 4 verified castling seeds
    bool castling_reached[4][64] = {}; // [c][opp_k] for rel=0 (owner to move)
    vector<int> castling_landings_nc;  // landings into no-castling S_3 via O-O / O-O-O
    vector<int> castling_all_moves_nc; // all legal moves (including K/R non-castling moves)

    for (const string &fen : castling_seed_fens) {
        int c, qsq0, oppk0, stm0;
        if (!parse_castling4_seed(fen, c, qsq0, oppk0, stm0)) {
            cerr << "Failed to parse castling seed: " << fen << "\n";
            return 1;
        }
        const auto &sp = CSPECS[c];
        static bool vis4[64][64][2];
        memset(vis4, 0, sizeof(vis4));
        struct S4 { int q, ok, s; };
        queue<S4> q;
        vis4[qsq0][oppk0][stm0] = true;
        q.push({qsq0, oppk0, stm0});
        int states4_visited = 0;

        static const int DR8[8] = {-1,-1,-1, 0, 0, 1, 1, 1};
        static const int DF8[8] = {-1, 0, 1,-1, 1,-1, 0, 1};

        while (!q.empty()) {
            auto cur = q.front(); q.pop();
            states4_visited++;
            if (cur.s == sp.owner) {
                // Move own Queen quietly (keep K and R fixed)
                int qr = sq_rank(cur.q), qf = sq_file(cur.q);
                for (int d = 0; d < 8; ++d) {
                    int nr = qr + DR8[d], nf = qf + DF8[d];
                    while (on_board(nr, nf)) {
                        int nsq = make_sq(nr, nf);
                        if (nsq == sp.k_sq || nsq == sp.r_sq || nsq == cur.ok) break;
                        int ns = 1 - sp.owner;
                        if (!vis4[nsq][cur.ok][ns]) {
                            vis4[nsq][cur.ok][ns] = true;
                            q.push({nsq, cur.ok, ns});
                        }
                        nr += DR8[d];
                        nf += DF8[d];
                    }
                }
            } else {
                // Opponent king moves: quiet (stays 4-man) OR captures Queen (lands in 3-man castling!)
                int kr = sq_rank(cur.ok), kf = sq_file(cur.ok);
                for (int d = 0; d < 8; ++d) {
                    int nr = kr + DR8[d], nf = kf + DF8[d];
                    if (!on_board(nr, nf)) continue;
                    int nsq = make_sq(nr, nf);
                    if (nsq == sp.k_sq || nsq == sp.r_sq) continue;
                    if (kings_adjacent(nsq, sp.k_sq)) continue;
                    if (nsq == cur.q) {
                        // Captures Queen -> lands in 3-man castling (K, R, opp_k=nsq, stm=owner)
                        if (!piece_attacks(sp.owner, PT_R, sp.r_sq, nsq, sp.k_sq)) {
                            if (!castling_static[c][nsq][0]) {
                                cerr << "ERROR: castling landing not statically legal!\n";
                                return 1;
                            }
                            castling_reached[c][nsq] = true;
                        }
                    } else {
                        // Quiet king move in 4-man space
                        if (piece_attacks(sp.owner, PT_R, sp.r_sq, nsq, sp.k_sq, cur.q)) continue;
                        if (piece_attacks(sp.owner, PT_Q, cur.q, nsq, sp.k_sq, sp.r_sq)) continue;
                        if (!vis4[cur.q][nsq][sp.owner]) {
                            vis4[cur.q][nsq][sp.owner] = true;
                            q.push({cur.q, nsq, sp.owner});
                        }
                    }
                }
            }
        }
        int reached_c = 0;
        for (int ok = 0; ok < 64; ++ok) if (castling_reached[c][ok]) reached_c++;
        cout << "Castling 4-man BFS '" << sp.sym << "': visited " << states4_visited
             << " 4-man states -> reached " << reached_c << " / " << castling_static_cnt[c][0]
             << " otm 3-man castling positions\n";
    }

    int total_castling_reached = 0;
    ofstream f_creach(out_dir + "/reached_castling_194.txt");
    ofstream f_cunreach(out_dir + "/unreached_castling_228.txt");
    for (int c = 0; c < 4; ++c) {
        const auto &sp = CSPECS[c];
        for (int ok = 0; ok < 64; ++ok) {
            if (castling_static[c][ok][0]) {
                if (castling_reached[c][ok]) {
                    total_castling_reached++;
                    f_creach << to_fen_castling3(c, ok, sp.owner) << "\n";
                    // Check legal castling move O-O / O-O-O into no-castling S_3
                    bool can_castle = true;
                    for (int i = 0; i < 3; ++i) {
                        if (sp.empty_sq[i] >= 0 && ok == sp.empty_sq[i]) can_castle = false;
                        if (kings_adjacent(ok, sp.no_atk_sq[i])) can_castle = false;
                    }
                    if (can_castle) {
                        int wk = (sp.owner == WHITE) ? sp.k_dest : ok;
                        int bk = (sp.owner == WHITE) ? ok : sp.k_dest;
                        int dst = nc_index(sp.owner, PT_R, 1 - sp.owner, wk, bk, sp.r_dest);
                        if (!is_static[dst]) {
                            cerr << "ERROR: castling landing invalid!\n";
                            return 1;
                        }
                        castling_landings_nc.push_back(dst);
                    }
                } else {
                    cerr << "WARNING: unreached otm castling position!\n";
                }
            }
            if (castling_static[c][ok][1]) {
                f_cunreach << to_fen_castling3(c, ok, 1 - sp.owner) << "\n";
            }
        }
    }
    cout << "Total reached castling positions: " << total_castling_reached
         << " (castling O-O/O-O-O landings into nc S_3: " << castling_landings_nc.size() << ")\n\n";

    // 4. Forward BFS in no-castling 3-man space
    auto run_bfs = [&](const vector<int> &seeds, vector<uint8_t> &vis) -> long long {
        vis.assign(NC_TOTAL_SLOTS, 0);
        queue<int> q;
        for (int s : seeds) {
            if (!vis[s]) {
                vis[s] = 1;
                q.push(s);
            }
        }
        long long count = 0;
        vector<Edge> edges;
        while (!q.empty()) {
            int u = q.front(); q.pop();
            count++;
            gen_nc_moves(u, edges);
            for (const auto &e : edges) {
                if (!is_static[e.dst]) {
                    cerr << "ERROR: BFS generated non-static-legal dst!\n";
                    exit(1);
                }
                if (!vis[e.dst]) {
                    vis[e.dst] = 1;
                    q.push(e.dst);
                }
            }
        }
        return count;
    };

    // Pass 1: nc_seed (26) + castling landings only
    vector<int> pass1_seeds = nc_seed_idxs;
    pass1_seeds.insert(pass1_seeds.end(), castling_landings_nc.begin(), castling_landings_nc.end());
    vector<uint8_t> vis_pass1;
    long long reached_pass1 = run_bfs(pass1_seeds, vis_pass1);
    cout << "=== NO-CASTLING BFS PASS 1 (26 nc_seed + castling landings) ===\n";
    cout << "  Reached  : " << reached_pass1 << "\n";
    cout << "  Unreached: " << (total_static_nc - reached_pass1) << "\n\n";

    // Pass 2: nc_seed (26) + gap_seeds (244) + castling landings
    vector<int> pass2_seeds = pass1_seeds;
    pass2_seeds.insert(pass2_seeds.end(), gap_seed_idxs.begin(), gap_seed_idxs.end());
    vector<uint8_t> vis_pass2;
    long long reached_pass2 = run_bfs(pass2_seeds, vis_pass2);
    cout << "=== NO-CASTLING BFS PASS 2 (26 nc_seed + 244 gap + castling landings) ===\n";
    cout << "  Reached  : " << reached_pass2 << "\n";
    cout << "  Unreached: " << (total_static_nc - reached_pass2) << "\n";
    cout << "  Pass 2 minus Pass 1: " << (reached_pass2 - reached_pass1) << "\n\n";

    // Per-class breakdown for Pass 2
    long long reach_cnt[2][5][2] = {};
    long long unreach_cnt[2][5][2] = {};
    ofstream f_unreach(out_dir + "/unreached_nc_3112.txt");
    ofstream f_newly(out_dir + "/pass2_newly_reached.txt");

    vector<int> all_static_idxs;
    all_static_idxs.reserve(total_static_nc);

    for (int idx = 0; idx < NC_TOTAL_SLOTS; ++idx) {
        if (!is_static[idx]) continue;
        all_static_idxs.push_back(idx);
        int owner, ptype, stm, wk, bk, psq;
        decode_nc(idx, owner, ptype, stm, wk, bk, psq);
        int rel = (stm == owner) ? 0 : 1;
        if (vis_pass2[idx]) {
            reach_cnt[owner][ptype][rel]++;
            if (!vis_pass1[idx]) {
                f_newly << to_fen_nc(owner, ptype, stm, wk, bk, psq) << "\n";
            }
        } else {
            unreach_cnt[owner][ptype][rel]++;
            f_unreach << to_fen_nc(owner, ptype, stm, wk, bk, psq) << "\n";
        }
    }

    cout << "=== PER-CLASS BREAKDOWN (PASS 2 REACHED / UNREACHED) ===\n";
    for (int ptype = 0; ptype < 5; ++ptype) {
        for (int owner = 0; owner < 2; ++owner) {
            long long r_otm = reach_cnt[owner][ptype][0];
            long long r_opp = reach_cnt[owner][ptype][1];
            long long u_otm = unreach_cnt[owner][ptype][0];
            long long u_opp = unreach_cnt[owner][ptype][1];
            cout << "  " << PNAMES[ptype] << " (" << CNAMES[owner] << ") vs K [-]: "
                 << "reached=" << r_otm << " / " << r_opp << " (" << (r_otm + r_opp) << ")  "
                 << "unreached=" << u_otm << " / " << u_opp << " (" << (u_otm + u_opp) << ")\n";
        }
    }
    long long tot_r_otm = 0, tot_r_opp = 0, tot_u_otm = 0, tot_u_opp = 0;
    for (int o = 0; o < 2; ++o) for (int p = 0; p < 5; ++p) {
        tot_r_otm += reach_cnt[o][p][0];
        tot_r_opp += reach_cnt[o][p][1];
        tot_u_otm += unreach_cnt[o][p][0];
        tot_u_opp += unreach_cnt[o][p][1];
    }
    cout << "  Subtotal no-castling: reached=" << tot_r_otm << " / " << tot_r_opp
         << " (" << (tot_r_otm + tot_r_opp) << ")  unreached=" << tot_u_otm
         << " / " << tot_u_opp << " (" << (tot_u_otm + tot_u_opp) << ")\n";
    cout << "  Castling (W+B)      : reached=" << total_castling_reached << " / 0 (" << total_castling_reached
         << ")  unreached=0 / " << (total_static_castling - total_castling_reached) << "\n";
    cout << "  GRAND TOTAL D1(3)   : reached=" << (tot_r_otm + total_castling_reached)
         << " / " << tot_r_opp << " (" << (reached_pass2 + total_castling_reached) << ")\n\n";

    // 5. Export random sample of 20,000 states + their full non-capture move sets for adversarial python-chess audit
    mt19937_64 rng(20261204023ULL);
    ofstream f_audit(out_dir + "/movegen_audit_20k.tsv");
    vector<Edge> edges;
    int audit_n = 20000;
    uniform_int_distribution<size_t> dist(0, all_static_idxs.size() - 1);
    for (int i = 0; i < audit_n; ++i) {
        int idx = all_static_idxs[dist(rng)];
        int owner, ptype, stm, wk, bk, psq;
        decode_nc(idx, owner, ptype, stm, wk, bk, psq);
        string src_fen = to_fen_nc(owner, ptype, stm, wk, bk, psq);
        gen_nc_moves(idx, edges);
        // Format: src_fen \t uci1=dst_fen1;uci2=dst_fen2;...
        f_audit << src_fen << "\t";
        for (size_t j = 0; j < edges.size(); ++j) {
            if (j) f_audit << ";";
            int o2, p2, s2, wk2, bk2, ps2;
            decode_nc(edges[j].dst, o2, p2, s2, wk2, bk2, ps2);
            f_audit << edges[j].uci << "=" << to_fen_nc(o2, p2, s2, wk2, bk2, ps2);
        }
        f_audit << "\n";
    }
    cout << "Exported " << audit_n << " random states with full non-capture move lists to movegen_audit_20k.tsv\n";
    return 0;
}
