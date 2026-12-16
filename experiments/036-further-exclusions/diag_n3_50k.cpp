// Quick (< 2 s) 1-thread strided-20 (50,000 uniform draws) diagnostic of:
// 1. caps = 32 - totalMen distribution inside 033's Bonf-2 bound
// 2. Pure pawn-column N3_CHAIN_DP (no bishop-square dependence) & N2_PAWN_PROM impact on 033
// 3. New proven 1-king per-file bound: sum_f minFileCap(f, k_W) + max(0, W' - O_W) <= bMiss
// 4. Overlap between C9 (nonWB cover), C5 (minFileCap+prom), C4 (N1), B1 (p7), and B2 (k_loc<=1)
#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

static inline bool is_light_fr(int f, int r) { return ((f + r) & 1) == 0; }
static inline int sq_of(int f, int r) { return 8 * (r - 1) + f; }
static inline double H0(int a) { return 1.0 - a + 0.5 * a * (a - 1); }

static int min_file_cap(int f, int k) {
    if (k <= 1) return 0;
    int d[8];
    for (int s = 0; s < 8; ++s) d[s] = std::abs(s - f);
    std::sort(d, d + 8);
    int sum = 0;
    for (int i = 0; i < k && i < 8; ++i) sum += d[i];
    return sum;
}

struct Pos {
    char b[64];
    bool wtm = true;
    int cstl = 0;
    int ep_f = -1, ep_r = -1;
};

static char swap_case(char ch) {
    if (ch >= 'A' && ch <= 'Z') return static_cast<char>(ch - 'A' + 'a');
    if (ch >= 'a' && ch <= 'z') return static_cast<char>(ch - 'a' + 'A');
    return ch;
}

static bool parse_fen(const std::string& raw, Pos& p) {
    std::istringstream iss(raw);
    std::string board, stm, cstl, ep;
    if (!(iss >> board >> stm >> cstl >> ep)) return false;
    std::memset(p.b, '.', 64);
    int r = 8, f = 0;
    for (char ch : board) {
        if (ch == '/') { r--; f = 0; }
        else if (ch >= '1' && ch <= '8') f += (ch - '0');
        else { p.b[sq_of(f, r)] = ch; f++; }
    }
    p.wtm = (stm == "w");
    p.cstl = 0;
    if (cstl != "-") for (char ch : cstl) {
        if (ch == 'K') p.cstl |= 1; else if (ch == 'Q') p.cstl |= 2;
        else if (ch == 'k') p.cstl |= 4; else if (ch == 'q') p.cstl |= 8;
    }
    if (ep == "-") { p.ep_f = p.ep_r = -1; }
    else { p.ep_f = ep[0] - 'a'; p.ep_r = ep[1] - '0'; }
    return true;
}

static Pos flip_to_wtm(const Pos& p) {
    if (p.wtm) return p;
    Pos q; q.wtm = true;
    for (int f = 0; f < 8; ++f) for (int r = 1; r <= 8; ++r)
        q.b[sq_of(f, 9 - r)] = swap_case(p.b[sq_of(f, r)]);
    q.cstl = ((p.cstl & 3) << 2) | ((p.cstl >> 2) & 3);
    q.ep_f = p.ep_f; q.ep_r = (p.ep_f >= 0) ? (9 - p.ep_r) : -1;
    return q;
}

static int64_t calc_mult_cpr(const Pos& p, bool colour_bishops) {
    int fixp = (p.ep_f >= 0) ? 1 : 0;
    int wP=0,wQ=0,wR=0,wB=0,wLB=0,wDB=0,wN=0,bP=0,bQ=0,bR=0,bB=0,bLB=0,bDB=0,bN=0;
    for (int f=0;f<8;++f) for (int r=1;r<=8;++r) {
        char c=p.b[sq_of(f,r)]; bool lt=is_light_fr(f,r);
        switch(c){
            case 'P':wP++;break; case 'Q':wQ++;break; case 'R':wR++;break; case 'N':wN++;break;
            case 'B':wB++; if(lt)wLB++;else wDB++; break;
            case 'p':bP++;break; case 'q':bQ++;break; case 'r':bR++;break; case 'n':bN++;break;
            case 'b':bB++; if(lt)bLB++;else bDB++; break;
        }
    }
    int caps = 32 - (2+wP+wQ+wR+wB+wN+bP+bQ+bR+bB+bN);
    int wBp = colour_bishops ? (std::max(0,wLB-1)+std::max(0,wDB-1)) : std::max(0,wB-2);
    int bBp = colour_bishops ? (std::max(0,bLB-1)+std::max(0,bDB-1)) : std::max(0,bB-2);
    int wPr = std::max(0,wQ-1)+std::max(0,wR-2)+wBp+std::max(0,wN-2);
    int bPr = std::max(0,bQ-1)+std::max(0,bR-2)+bBp+std::max(0,bN-2);
    int wp=wP-fixp, bp=bP-fixp, np=8-fixp;
    if (wp<0||bp<0||wp+wPr>np||bp+bPr>np) return 0;
    int maxuwp=(np-bp-bPr)+caps-wPr, maxubp=(np-wp-wPr)+caps-bPr;
    if (maxuwp<0||maxubp<0) return 0;
    int minopp=std::max(0, wP-maxuwp);
    auto cnt_f = [&](int f, int role) {
        int cnt=0;
        auto chk=[&](int i,int j){
            if(p.b[sq_of(f,i)]!='P'||p.b[sq_of(f,j)]!='p') return;
            for(int k=i+1;k<j;++k) if(p.b[sq_of(f,k)]=='P'||p.b[sq_of(f,k)]=='p') return;
            cnt++;
        };
        if(role==0){ for(int i=2;i<=6;++i) for(int j=i+1;j<=7;++j) chk(i,j); }
        else if(role==1){ chk(5,6); chk(5,7); }
        else { chk(4,5); chk(3,5); chk(2,5); }
        return cnt;
    };
    auto sp = [&](int wf, int bf) {
        int64_t dp[9]{}; dp[0]=1;
        for(int f=0;f<8;++f){ int c=cnt_f(f, f==wf?1:(f==bf?2:0)); if(c) for(int k=7;k>=0;--k) dp[k+1]+=dp[k]*c; }
        return minopp<=8 ? dp[minopp] : 0;
    };
    if(!fixp) return sp(-1,-1);
    int bf=p.ep_f;
    if(p.b[sq_of(bf,5)]!='p'||p.b[sq_of(bf,6)]!='.'||p.b[sq_of(bf,7)]!='.') return 0;
    int64_t tot=0;
    for(int df:{-1,1}){ int wf=bf+df; if(wf>=0&&wf<=7&&p.b[sq_of(wf,5)]=='P') tot+=sp(wf,bf); }
    return tot;
}

// Pure pawn-column Chain K1 (len=1 exact + len=2 k=1 exact + general relaxation for k>=2 / len>=3)
// Depends ONLY on pawn columns col[0..7], rank-2/rank-7 unmoved bits, and (wMiss, bMiss, wProm, bProm)!
// Zero non-pawn square positions used!
struct COpt { uint8_t wu, bu, wt, bt; };
struct CList {
    COpt a[64]; int n = 0;
    void add(COpt o) {
        for (int i = 0; i < n; ++i)
            if (a[i].wu == o.wu && a[i].bu == o.bu && a[i].wt >= o.wt && a[i].bt >= o.bt) return;
        for (int i = 0; i < n; ) {
            if (o.wu == a[i].wu && o.bu == a[i].bu && o.wt >= a[i].wt && o.bt >= a[i].bt) a[i] = a[--n];
            else ++i;
        }
        if (n < 64) a[n++] = o;
    }
};

static bool pure_pawn_N3a_fail(const char col[8][6], const int clen[8], const int cw[8], const int cb[8],
                               const bool blkW2[8], const bool blkB7[8],
                               int maxW, int maxB, int wProm, int bProm) {
    // match single file by forward proms
    auto match1 = [&](int f, const char* st, int slen, int& wt, int& bt) -> bool {
        int gl = clen[f];
        if (gl > slen) return false;
        bool found = false; wt = bt = 0;
        for (int off = 0; off + gl <= slen; ++off) {
            bool ok = true;
            for (int i = 0; i < gl; ++i) if (st[off + i] != col[f][i]) { ok = false; break; }
            if (!ok) continue;
            int nB = 0; for (int i = 0; i < off; ++i) { if (st[i] != 'B') { ok = false; break; } nB++; }
            if (!ok) continue;
            int nW = 0; for (int i = off + gl; i < slen; ++i) { if (st[i] != 'W') { ok = false; break; } nW++; }
            if (!ok) continue;
            if (nW > 0 && blkB7[f]) continue;
            if (nB > 0 && blkW2[f]) continue;
            if (!found) { found = true; wt = nW; bt = nB; }
            else { wt = std::max(wt, nW); bt = std::max(bt, nB); }
        }
        return found;
    };

    CList opts[8][8];
    for (int L = 0; L < 8; ++L) {
        // len = 1
        if (cw[L] <= 1 && cb[L] <= 1) {
            if (clen[L] == 2 && col[L][0] == 'W' && col[L][1] == 'B') opts[L][L].add({0, 0, 0, 0});
            if (maxB >= 1 && !blkB7[L]) { int wt, bt; if (match1(L, "W", 1, wt, bt)) opts[L][L].add({0, 1, (uint8_t)wt, 0}); }
            if (maxW >= 1 && !blkW2[L]) { int wt, bt; if (match1(L, "B", 1, wt, bt)) opts[L][L].add({1, 0, 0, (uint8_t)bt}); }
            if (maxW >= 1 && maxB >= 1 && !blkW2[L] && !blkB7[L] && clen[L] == 0) opts[L][L].add({1, 1, 0, 0});
        }
        // len = 2, k = 1 exact + k >= 2 general relaxation
        if (L + 1 < 8) {
            int wIn = cw[L] + cw[L+1], bIn = cb[L] + cb[L+1];
            if (wIn <= 2 && bIn <= 2 && maxW + maxB >= 1) {
                // k = 1 edge capture across (L, L+1)
                for (int dir = 0; dir < 2; ++dir) {
                    int s = dir == 0 ? 0 : 1, t = 1 - s;
                    int fs = L + s, ft = L + t;
                    const char base[2][2] = {{'W','B'},{'W','B'}};
                    for (int idx = 0; idx < 2; ++idx) {
                        if (idx == 0 && blkW2[fs]) continue;
                        if (idx == 1 && blkB7[fs]) continue;
                        char pc = base[s][idx];
                        bool white = (pc == 'W');
                        if (white && maxB < 1) continue;
                        if (!white && maxW < 1) continue;
                        char remS[1] = { base[s][1 - idx] };
                        int wts, bts;
                        if (!match1(fs, remS, 1, wts, bts)) continue;
                        uint8_t wu = white ? 0 : 1, bu = white ? 1 : 0;
                        // 1) pawn x enemy pawn on ft
                        int tidx = white ? 1 : 0;
                        if (!(tidx == 0 && blkW2[ft]) && !(tidx == 1 && blkB7[ft])) {
                            char nt[2] = { base[t][0], base[t][1] }; nt[tidx] = pc;
                            int wtt, btt;
                            if (match1(ft, nt, 2, wtt, btt))
                                opts[L][L+1].add({wu, bu, (uint8_t)(wts+wtt), (uint8_t)(bts+btt)});
                        }
                        // 2) pawn x piece on ft (insert into 0..2)
                        for (int ins = 0; ins <= 2; ++ins) {
                            if (ins == 0 && blkW2[ft]) continue;
                            if (ins == 2 && blkB7[ft]) continue;
                            char nt[3]; int p2 = 0;
                            for (int i = 0; i <= 2; ++i) { if (i == ins) nt[p2++] = pc; if (i < 2) nt[p2++] = base[t][i]; }
                            int wtt, btt;
                            if (match1(ft, nt, 3, wtt, btt))
                                opts[L][L+1].add({wu, bu, (uint8_t)(wts+wtt), (uint8_t)(bts+btt)});
                        }
                        // 3) capture-promotion onto ft (idx must be front: 1 for W, 0 for B -- Wait: base[s] is "WB" so W is at 0, B is at 1!
                        // Wait: W is behind B in "WB", so W CANNOT capture-promote before B leaves! Only if idx==ns-1 for W or idx==0 for B!
                        // Here ns=2: W is idx=0 (not front!), B is idx=1 (not front!). So 0 capture-promotions on k=1 from "WB"!)
                    }
                }
            }
        }
        // General relaxation for (L, R): minK = 2 for len=2, minK = len-1 for len>=3
        for (int R = L + 1; R < 8; ++R) {
            int len = R - L + 1;
            int minK = (len == 2) ? 2 : (len - 1);
            if (minK > maxW + maxB) continue;
            int wIn = 0, bIn = 0, exW = 0, exB = 0;
            int openW0 = 0, openB0 = 0;
            for (int f = L; f <= R; ++f) {
                wIn += cw[f]; bIn += cb[f];
                if (cw[f] > 1) exW += cw[f] - 1;
                if (cb[f] > 1) exB += cb[f] - 1;
                if (cw[f] == 0 && !blkB7[f]) openW0++;
                if (cb[f] == 0 && !blkW2[f]) openB0++;
            }
            if (wIn > len || bIn > len) continue;
            int wMaxP = len - wIn, bMaxP = len - bIn;
            for (int wu = exB; wu <= maxW; ++wu) {
                int buMin = std::max(exW, minK - wu);
                if (buMin > maxB) continue;
                int bus[2] = { buMin, (buMin == 0 && maxB >= 1) ? 1 : -1 };
                for (int bi = 0; bi < 2; ++bi) {
                    int bu = bus[bi]; if (bu < 0) continue;
                    int wt = (bu == 0) ? std::min(wMaxP, openW0) : wMaxP;
                    int bt = (wu == 0) ? std::min(bMaxP, openB0) : bMaxP;
                    opts[L][R].add({(uint8_t)wu, (uint8_t)bu, (uint8_t)wt, (uint8_t)bt});
                }
            }
        }
    }

    // 8-file DP: dp[pos][wu][bu] = max achievable (wt, bt) -- Pareto list of (wt, bt) per (wu, bu)
    // Even faster: just track max bt for each (wu, bu, wt)!
    int8_t dp[9][17][17][9];
    std::memset(dp, -1, sizeof(dp));
    dp[0][0][0][0] = 0;
    for (int pos = 0; pos < 8; ++pos) {
        for (int wu = 0; wu <= maxW; ++wu) {
            for (int bu = 0; bu <= maxB; ++bu) {
                for (int wt = 0; wt <= wProm; ++wt) {
                    int8_t bt = dp[pos][wu][bu][wt];
                    if (bt < 0) continue;
                    for (int R = pos; R < 8; ++R) {
                        const auto& ol = opts[pos][R];
                        for (int k = 0; k < ol.n; ++k) {
                            int nwu = wu + ol.a[k].wu, nbu = bu + ol.a[k].bu;
                            if (nwu > maxW || nbu > maxB) continue;
                            int nwt = std::min(wProm, wt + (int)ol.a[k].wt);
                            int nbt = std::min(bProm, (int)bt + (int)ol.a[k].bt);
                            if (nbt > dp[R + 1][nwu][nbu][nwt]) dp[R + 1][nwu][nbu][nwt] = (int8_t)nbt;
                        }
                    }
                }
            }
        }
    }
    for (int wu = 0; wu <= maxW; ++wu)
        for (int bu = 0; bu <= maxB; ++bu)
            if (dp[8][wu][bu][wProm] >= bProm) return false;
    return true;
}

int main() {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    auto t0 = std::chrono::steady_clock::now();
    const double N_CPR = 8.726713169886222032347729969256422370854716254e45;

    std::ifstream fin("external/ChessPositionRanking/sortedRnd1mFENs");
    std::string line;
    int64_t idx = 0, n = 0;
    double w_base = 0, w_mfc = 0, w_mfcprom = 0, w_cov = 0, w_cov_mfc = 0, w_n3a = 0, w_n3a_n1 = 0, w_b2 = 0, w_b2_n3a = 0, w_b2_cov_mfc = 0;
    double caps_hist[33]{}, caps_n3a_cut[33]{};

    while (std::getline(fin, line)) {
        if (line.empty()) continue;
        if ((idx++ % 20) != 0) continue;  // 50,000 uniform strided draws
        Pos p; if (!parse_fen(line, p)) continue;
        n++;
        Pos pw = flip_to_wtm(p);
        int64_t m_tr = calc_mult_cpr(pw, false);
        int64_t m_bc = calc_mult_cpr(pw, true);
        if (m_tr <= 0 || m_bc <= 0) continue;
        double wbc = (double)m_bc / (double)m_tr;
        const char* b = pw.b;

        int wkf=-1,wkr=-1,bkf=-1,bkr=-1;
        int wP=0,wQ=0,wR=0,wLB=0,wDB=0,wN=0,bP=0,bQ=0,bR=0,bLB=0,bDB=0,bN=0;
        int cw[8]{}, cb[8]{}, clen[8]{};
        char col[8][6]{};
        bool blkW2[8]{}, blkB7[8]{};
        for (int f=0;f<8;++f) for (int r=1;r<=8;++r) {
            char c = b[sq_of(f,r)]; bool lt = is_light_fr(f,r);
            if (c=='K'){wkf=f;wkr=r;} else if (c=='k'){bkf=f;bkr=r;}
            else if (c=='P'){wP++;cw[f]++;if(r==2)blkW2[f]=true; col[f][clen[f]++]='W';}
            else if (c=='p'){bP++;cb[f]++;if(r==7)blkB7[f]=true; col[f][clen[f]++]='B';}
            else if (c=='Q')wQ++; else if (c=='R')wR++; else if (c=='N')wN++;
            else if (c=='B'){if(lt)wLB++;else wDB++;}
            else if (c=='q')bQ++; else if (c=='r')bR++; else if (c=='n')bN++;
            else if (c=='b'){if(lt)bLB++;else bDB++;}
        }
        // local NTM
        if (std::max(std::abs(wkf-bkf), std::abs(wkr-bkr)) <= 1) continue;
        bool loc=false;
        if (bkr>=3) {
            if (bkf>0 && b[sq_of(bkf-1,bkr-1)]=='P') loc=true;
            if (bkf<7 && b[sq_of(bkf+1,bkr-1)]=='P') loc=true;
        }
        static const int KN[8][2]={{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
        static const int OR[4][2]={{1,0},{-1,0},{0,1},{0,-1}};
        static const int DI[4][2]={{1,1},{1,-1},{-1,1},{-1,-1}};
        for (auto& d:KN){int f=bkf+d[0],r=bkr+d[1];if(f>=0&&f<8&&r>=1&&r<=8&&b[sq_of(f,r)]=='N')loc=true;}
        for (auto& d:OR){int f=bkf+d[0],r=bkr+d[1];if(f>=0&&f<8&&r>=1&&r<=8&&(b[sq_of(f,r)]=='Q'||b[sq_of(f,r)]=='R'))loc=true;}
        for (auto& d:DI){int f=bkf+d[0],r=bkr+d[1];if(f>=0&&f<8&&r>=1&&r<=8&&(b[sq_of(f,r)]=='Q'||b[sq_of(f,r)]=='B'))loc=true;}
        if (loc) continue;

        int a_ntm = 0;
        for (auto& d:OR) for (int k=1;;++k){int f=bkf+k*d[0],r=bkr+k*d[1];if(f<0||f>7||r<1||r>8)break;char c=b[sq_of(f,r)];if(c!='.'){if(k>=2&&(c=='Q'||c=='R'))a_ntm++;break;}}
        for (auto& d:DI) for (int k=1;;++k){int f=bkf+k*d[0],r=bkr+k*d[1];if(f<0||f>7||r<1||r>8)break;char c=b[sq_of(f,r)];if(c!='.'){if(k>=2&&(c=='Q'||c=='B'))a_ntm++;break;}}
        bool is000 = (pw.cstl == 0 && pw.ep_f < 0);
        double w033 = wbc * (is000 ? H0(a_ntm) : 1.0);

        int wTot = 1+wP+wQ+wR+wLB+wDB+wN, bTot = 1+bP+bQ+bR+bLB+bDB+bN;
        int wMiss = 16-wTot, bMiss = 16-bTot, caps = wMiss+bMiss;
        int wProm = std::max(0,wQ-1)+std::max(0,wR-2)+std::max(0,wLB-1)+std::max(0,wDB-1)+std::max(0,wN-2);
        int bProm = std::max(0,bQ-1)+std::max(0,bR-2)+std::max(0,bLB-1)+std::max(0,bDB-1)+std::max(0,bN-2);

        int mfcW=0,mfcB=0,oW=0,oB=0;
        bool isWB[8]{};
        for(int f=0;f<8;++f){
            mfcW += min_file_cap(f, cw[f]); mfcB += min_file_cap(f, cb[f]);
            if(cw[f]==0 && !blkB7[f]) oW++;
            if(cb[f]==0 && !blkW2[f]) oB++;
            if(clen[f]==2 && col[f][0]=='W' && col[f][1]=='B') isWB[f]=true;
        }
        int cover=0;
        for(int f=0;f<8;++f) if(!isWB[f]){ cover++; if(f+1<8&&!isWB[f+1]) f++; }

        bool f_mfc = (mfcW > bMiss || mfcB > wMiss);
        bool f_mfcp = (mfcW + std::max(0, wProm - oW) > bMiss) || (mfcB + std::max(0, bProm - oB) > wMiss);
        bool f_cov = (cover > caps);
        bool f_n3a = pure_pawn_N3a_fail(col, clen, cw, cb, blkW2, blkB7, wMiss, bMiss, wProm, bProm);

        // STM k_loc
        int k_loc = 0;
        if (wkr <= 6) {
            if (wkf>0 && b[sq_of(wkf-1,wkr+1)]=='p') k_loc++;
            if (wkf<7 && b[sq_of(wkf+1,wkr+1)]=='p') k_loc++;
        }
        for (auto& d:KN){int f=wkf+d[0],r=wkr+d[1];if(f>=0&&f<8&&r>=1&&r<=8&&b[sq_of(f,r)]=='n')k_loc++;}
        for (auto& d:OR){int f=wkf+d[0],r=wkr+d[1];if(f>=0&&f<8&&r>=1&&r<=8&&(b[sq_of(f,r)]=='q'||b[sq_of(f,r)]=='r'))k_loc++;}
        for (auto& d:DI){int f=wkf+d[0],r=wkr+d[1];if(f>=0&&f<8&&r>=1&&r<=8&&(b[sq_of(f,r)]=='q'||b[sq_of(f,r)]=='b'))k_loc++;}
        bool f_b2 = (k_loc >= 2);

        w_base += w033;
        caps_hist[caps] += w033;
        if (f_n3a) caps_n3a_cut[caps] += w033;
        if (!f_mfc) w_mfc += w033;
        if (!f_mfcp) w_mfcprom += w033;
        if (!f_cov) w_cov += w033;
        if (!f_cov && !f_mfcp) w_cov_mfc += w033;
        if (!f_n3a) w_n3a += w033;
        if (!f_b2) w_b2 += w033;
        if (!f_b2 && !f_n3a) w_b2_n3a += w033;
        if (!f_b2 && !f_cov && !f_mfcp) w_b2_cov_mfc += w033;
        (void)w_n3a_n1;
    }

    auto pr = [&](const char* name, double s) {
        double est = (s / n) * N_CPR;
        double dp = 100.0 * (s - w_base) / w_base;
        std::printf("%-38s  %.6e  (%+6.2f%%)\n", name, est, dp);
    };
    std::printf("=== STRIDED 50k DIAGNOSTIC (n=%lld, %.3fs) ===\n", (long long)n,
                std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
    pr("BASE_033", w_base);
    pr("C5b_minFileCap", w_mfc);
    pr("C5d_minFileCap + promOpenFiles", w_mfcprom);
    pr("C9_nonWB_cover", w_cov);
    pr("C9_cover + C5d_mfcProm (1-king!)", w_cov_mfc);
    pr("PURE_PAWN_N3a (1-king!!)", w_n3a);
    pr("B2_k_loc<=1", w_b2);
    pr("B2 + C9_cover + C5d_mfcProm", w_b2_cov_mfc);
    pr("B2 + PURE_PAWN_N3a", w_b2_n3a);
    std::printf("\ncaps distribution in 033 (share of base, and pure_N3a cut inside bucket):\n");
    for (int c = 0; c <= 14; ++c) {
        if (caps_hist[c] > 0)
            std::printf("  caps=%2d: share=%6.2f%%  n3a_cut=%6.2f%% of base (%.1f%% of bucket)\n",
                        c, 100.0 * caps_hist[c] / w_base, 100.0 * caps_n3a_cut[c] / w_base,
                        100.0 * caps_n3a_cut[c] / caps_hist[c]);
    }
    return 0;
}
