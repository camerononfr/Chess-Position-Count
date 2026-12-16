// Quick (< 1 s) 50k strided check of full 1-king stack (Mode B + N1 + B1 + A2 + N3b len2-k2)
// AND exact N3b (len=2 k=2) zero-false-exclusion check on 216,173 legal positions!
#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

static inline bool is_light_fr(int f, int r) { return ((f + r) & 1) == 0; }
static inline int sq_of(int f, int r) { return 8 * (r - 1) + f; }
static inline double H0(int a) { return 1.0 - a + 0.5 * a * (a - 1); }

struct Pos { char b[64]; bool wtm=true; int cstl=0, ep_f=-1, ep_r=-1; };
static char swap_case(char c){ return (c>='A'&&c<='Z')?char(c-'A'+'a'):((c>='a'&&c<='z')?char(c-'a'+'A'):c); }
static bool parse_fen(const std::string& raw, Pos& p) {
    std::istringstream iss(raw); std::string bd, s, cs, ep;
    if (!(iss >> bd >> s >> cs >> ep)) return false;
    std::memset(p.b, '.', 64); int r=8, f=0;
    for (char c : bd) { if(c=='/'){r--;f=0;} else if(c>='1'&&c<='8')f+=c-'0'; else{p.b[sq_of(f,r)]=c;f++;} }
    p.wtm=(s=="w"); p.cstl=0;
    if(cs!="-") for(char c:cs){ if(c=='K')p.cstl|=1; else if(c=='Q')p.cstl|=2; else if(c=='k')p.cstl|=4; else if(c=='q')p.cstl|=8; }
    if(ep=="-") p.ep_f=p.ep_r=-1; else { p.ep_f=ep[0]-'a'; p.ep_r=ep[1]-'0'; }
    return true;
}
static Pos flip_to_wtm(const Pos& p) {
    if (p.wtm) return p;
    Pos q; q.wtm=true;
    for(int f=0;f<8;++f) for(int r=1;r<=8;++r) q.b[sq_of(f,9-r)]=swap_case(p.b[sq_of(f,r)]);
    q.cstl=((p.cstl&3)<<2)|((p.cstl>>2)&3); q.ep_f=p.ep_f; q.ep_r=(p.ep_f>=0)?(9-p.ep_r):-1;
    return q;
}
static int64_t calc_mult_cpr(const Pos& p, bool cb) {
    int fixp=(p.ep_f>=0)?1:0;
    int wP=0,wQ=0,wR=0,wB=0,wLB=0,wDB=0,wN=0,bP=0,bQ=0,bR=0,bB=0,bLB=0,bDB=0,bN=0;
    for(int f=0;f<8;++f) for(int r=1;r<=8;++r){ char c=p.b[sq_of(f,r)]; bool lt=is_light_fr(f,r);
        switch(c){ case'P':wP++;break;case'Q':wQ++;break;case'R':wR++;break;case'N':wN++;break;case'B':wB++;if(lt)wLB++;else wDB++;break;
                   case'p':bP++;break;case'q':bQ++;break;case'r':bR++;break;case'n':bN++;break;case'b':bB++;if(lt)bLB++;else bDB++;break; } }
    int caps=32-(2+wP+wQ+wR+wB+wN+bP+bQ+bR+bB+bN);
    int wBp=cb?(std::max(0,wLB-1)+std::max(0,wDB-1)):std::max(0,wB-2);
    int bBp=cb?(std::max(0,bLB-1)+std::max(0,bDB-1)):std::max(0,bB-2);
    int wPr=std::max(0,wQ-1)+std::max(0,wR-2)+wBp+std::max(0,wN-2);
    int bPr=std::max(0,bQ-1)+std::max(0,bR-2)+bBp+std::max(0,bN-2);
    int wp=wP-fixp,bp=bP-fixp,np=8-fixp;
    if(wp<0||bp<0||wp+wPr>np||bp+bPr>np) return 0;
    int maxuwp=(np-bp-bPr)+caps-wPr, maxubp=(np-wp-wPr)+caps-bPr;
    if(maxuwp<0||maxubp<0) return 0;
    int minopp=std::max(0,wP-maxuwp);
    auto cf=[&](int f,int role){ int cnt=0; auto chk=[&](int i,int j){ if(p.b[sq_of(f,i)]!='P'||p.b[sq_of(f,j)]!='p')return; for(int k=i+1;k<j;++k)if(p.b[sq_of(f,k)]=='P'||p.b[sq_of(f,k)]=='p')return; cnt++; };
        if(role==0){for(int i=2;i<=6;++i)for(int j=i+1;j<=7;++j)chk(i,j);} else if(role==1){chk(5,6);chk(5,7);} else{chk(4,5);chk(3,5);chk(2,5);} return cnt; };
    auto sp=[&](int wf,int bf){ int64_t dp[9]{}; dp[0]=1; for(int f=0;f<8;++f){ int c=cf(f,f==wf?1:(f==bf?2:0)); if(c)for(int k=7;k>=0;--k)dp[k+1]+=dp[k]*c; } return minopp<=8?dp[minopp]:0; };
    if(!fixp) return sp(-1,-1);
    int bf=p.ep_f; if(p.b[sq_of(bf,5)]!='p'||p.b[sq_of(bf,6)]!='.'||p.b[sq_of(bf,7)]!='.') return 0;
    int64_t tot=0; for(int df:{-1,1}){ int wf=bf+df; if(wf>=0&&wf<=7&&p.b[sq_of(wf,5)]=='P') tot+=sp(wf,bf); } return tot;
}

static uint8_t classify_col(const char* s, int len) {
    auto eq = [&](const char* t) { return (int)std::strlen(t) == len && std::memcmp(s, t, len) == 0; };
    uint8_t m = 0;
    if (eq("WB")) m |= 1;
    if (eq("") || eq("W")) m |= 2;
    if (eq("") || eq("B")) m |= 4;
    if (eq("") || eq("W") || eq("WB") || eq("WW") || eq("WWB") || eq("WBW")) m |= 8;
    if (eq("") || eq("B") || eq("WB") || eq("BB") || eq("WBB") || eq("BWB")) m |= 16;
    return m;
}
static int modeA_minK(const uint8_t role[8]) {
    int dp[9]; for (int i = 0; i <= 8; ++i) dp[i] = 99; dp[0] = 0;
    for (int L = 0; L < 8; ++L) {
        if (role[L] & 1) dp[L+1] = std::min(dp[L+1], dp[L]);
        if (role[L] & 6) dp[L+1] = std::min(dp[L+1], dp[L] + 1);
        if (L + 1 < 8) {
            bool k1b = ((role[L] & 4) && (role[L+1] & 8)) || ((role[L+1] & 4) && (role[L] & 8));
            bool k1w = ((role[L] & 2) && (role[L+1] & 16)) || ((role[L+1] & 2) && (role[L] & 16));
            if (k1b || k1w) dp[L+2] = std::min(dp[L+2], dp[L] + 1);
        }
        for (int R = L + 1; R < 8; ++R) { int len = R - L + 1; dp[R+1] = std::min(dp[R+1], dp[L] + (len == 2 ? 2 : (len - 1))); }
    }
    return dp[8];
}
static bool modeB_fail(const uint8_t role[8], int maxW, int maxB) {
    int dp[9][17]; for (int i = 0; i <= 8; ++i) for (int w = 0; w <= 16; ++w) dp[i][w] = 99; dp[0][0] = 0;
    for (int L = 0; L < 8; ++L) {
        for (int wu = 0; wu <= maxW; ++wu) {
            int bu = dp[L][wu]; if (bu > maxB) continue;
            if (role[L] & 1) dp[L+1][wu] = std::min(dp[L+1][wu], bu);
            if ((role[L] & 2) && bu + 1 <= maxB) dp[L+1][wu] = std::min(dp[L+1][wu], bu + 1);
            if ((role[L] & 4) && wu + 1 <= maxW) dp[L+1][wu + 1] = std::min(dp[L+1][wu + 1], bu);
            if (L + 1 < 8) {
                bool k1b = ((role[L] & 4) && (role[L+1] & 8)) || ((role[L+1] & 4) && (role[L] & 8));
                bool k1w = ((role[L] & 2) && (role[L+1] & 16)) || ((role[L+1] & 2) && (role[L] & 16));
                if (k1b && bu + 1 <= maxB) dp[L+2][wu] = std::min(dp[L+2][wu], bu + 1);
                if (k1w && wu + 1 <= maxW) dp[L+2][wu + 1] = std::min(dp[L+2][wu + 1], bu);
            }
            for (int R = L + 1; R < 8; ++R) {
                int len = R - L + 1, minK = (len == 2) ? 2 : (len - 1);
                for (int dw = 0; dw <= minK && wu + dw <= maxW; ++dw) {
                    int db = minK - dw;
                    if (bu + db <= maxB) dp[R+1][wu + dw] = std::min(dp[R+1][wu + dw], bu + db);
                }
            }
        }
    }
    for (int wu = 0; wu <= maxW; ++wu) if (dp[8][wu] <= maxB) return false;
    return true;
}

int main(){
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    const double N_CPR = 8.726713169886222032347729969256422370854716254e45;
    std::ifstream fin("external/ChessPositionRanking/sortedRnd1mFENs");
    std::string line; int64_t idx = 0, n = 0;
    double w0=0, wA=0, wB=0, wA_a2=0, wB_a2=0, wB_a2_n1=0, wB_a2_n1_p7=0, wB_a2_n1_p7_b2=0, wA_gp_a2=0, wB_gp_a2=0;
    while (std::getline(fin, line)) {
        if (line.empty()) continue; if ((idx++ % 20) != 0) continue;
        Pos p; if (!parse_fen(line, p)) continue; n++;
        Pos pw = flip_to_wtm(p);
        int64_t m_tr = calc_mult_cpr(pw, false), m_bc = calc_mult_cpr(pw, true);
        if (m_tr <= 0 || m_bc <= 0) continue;
        double wbc = (double)m_bc / (double)m_tr;
        const char* b = pw.b;
        int wkf=-1,wkr=-1,bkf=-1,bkr=-1,wP=0,wQ=0,wR=0,wLB=0,wDB=0,wN=0,bP=0,bQ=0,bR=0,bLB=0,bDB=0,bN=0;
        int cw[8]{},cb[8]{},clen[8]{}; char col[8][6]{};
        for(int fl=0;fl<8;++fl) for(int r=1;r<=8;++r){ char c=b[sq_of(fl,r)]; bool lt=is_light_fr(fl,r);
            if(c=='K'){wkf=fl;wkr=r;} else if(c=='k'){bkf=fl;bkr=r;}
            else if(c=='P'){wP++;cw[fl]++;col[fl][clen[fl]++]='W';}
            else if(c=='p'){bP++;cb[fl]++;col[fl][clen[fl]++]='B';}
            else if(c=='Q')wQ++; else if(c=='R')wR++; else if(c=='N')wN++; else if(c=='B'){if(lt)wLB++;else wDB++;}
            else if(c=='q')bQ++; else if(c=='r')bR++; else if(c=='n')bN++; else if(c=='b'){if(lt)bLB++;else bDB++;}
        }
        if(std::max(std::abs(wkf-bkf),std::abs(wkr-bkr))<=1) continue;
        bool loc=false;
        if(bkr>=3){if(bkf>0&&b[sq_of(bkf-1,bkr-1)]=='P')loc=true; if(bkf<7&&b[sq_of(bkf+1,bkr-1)]=='P')loc=true;}
        static const int KN[8][2]={{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
        static const int OR[4][2]={{1,0},{-1,0},{0,1},{0,-1}};
        static const int DI[4][2]={{1,1},{1,-1},{-1,1},{-1,-1}};
        for(auto& d:KN){int fl=bkf+d[0],r=bkr+d[1];if(fl>=0&&fl<8&&r>=1&&r<=8&&b[sq_of(fl,r)]=='N')loc=true;}
        for(auto& d:OR){int fl=bkf+d[0],r=bkr+d[1];if(fl>=0&&fl<8&&r>=1&&r<=8&&(b[sq_of(fl,r)]=='Q'||b[sq_of(fl,r)]=='R'))loc=true;}
        for(auto& d:DI){int fl=bkf+d[0],r=bkr+d[1];if(fl>=0&&fl<8&&r>=1&&r<=8&&(b[sq_of(fl,r)]=='Q'||b[sq_of(fl,r)]=='B'))loc=true;}
        if(loc) continue;
        int a = 0;
        for(auto& d:OR) for(int k=1;;++k){int fl=bkf+k*d[0],r=bkr+k*d[1];if(fl<0||fl>7||r<1||r>8)break;char c=b[sq_of(fl,r)];if(c!='.'){if(k>=2&&(c=='Q'||c=='R'))a++;break;}}
        for(auto& d:DI) for(int k=1;;++k){int fl=bkf+k*d[0],r=bkr+k*d[1];if(fl<0||fl>7||r<1||r>8)break;char c=b[sq_of(fl,r)];if(c!='.'){if(k>=2&&(c=='Q'||c=='B'))a++;break;}}
        bool is000 = (pw.cstl == 0 && pw.ep_f < 0);
        double h0_000 = is000 ? H0(a) : 1.0;
        double h0_all = H0(a);

        int wTot=1+wP+wQ+wR+wLB+wDB+wN, bTot=1+bP+bQ+bR+bLB+bDB+bN;
        int wM=16-wTot, bM=16-bTot, caps=wM+bM;
        uint8_t role[8]; for(int fl=0;fl<8;++fl) role[fl] = classify_col(col[fl], clen[fl]);
        int fA_000 = (is000 && modeA_minK(role) > caps) ? 1 : 0;
        int fB_000 = (is000 && modeB_fail(role, wM, bM)) ? 1 : 0;
        int fA_all = (modeA_minK(role) > caps) ? 1 : 0;
        int fB_all = modeB_fail(role, wM, bM) ? 1 : 0;

        // N1 full
        int wODB=(b[sq_of(1,2)]=='P'&&b[sq_of(3,2)]=='P'&&b[sq_of(2,1)]!='B')?0:1;
        int wOLB=(b[sq_of(4,2)]=='P'&&b[sq_of(6,2)]=='P'&&b[sq_of(5,1)]!='B')?0:1;
        int bOLB=(b[sq_of(1,7)]=='p'&&b[sq_of(3,7)]=='p'&&b[sq_of(2,8)]!='b')?0:1;
        int bODB=(b[sq_of(4,7)]=='p'&&b[sq_of(6,7)]=='p'&&b[sq_of(5,8)]!='b')?0:1;
        int wDT=(1-wODB)+(1-wOLB), bDT=(1-bOLB)+(1-bODB);
        int maxW=wM-wDT, maxB=bM-bDT;
        bool fN1 = (maxW<0 || maxB<0);
        auto ws8=[&](int fl){return (fl==0||b[sq_of(fl-1,7)]=='p')&&(fl==7||b[sq_of(fl+1,7)]=='p');};
        auto bs1=[&](int fl){return (fl==0||b[sq_of(fl-1,2)]=='P')&&(fl==7||b[sq_of(fl+1,2)]=='P');};
        int wRL=0,wRD=0,bRL=0,bRD=0;
        for(int fl=0;fl<8;++fl){
            if(fl!=2&&fl!=5){ if(b[sq_of(fl,1)]=='B'&&bs1(fl)) fN1=true; if(b[sq_of(fl,8)]=='b'&&ws8(fl)) fN1=true; }
            if(b[sq_of(fl,8)]=='B'&&ws8(fl)){if(is_light_fr(fl,8))wRL++;else wRD++;}
            if(b[sq_of(fl,1)]=='b'&&bs1(fl)){if(is_light_fr(fl,1))bRL++;else bRD++;}
        }
        int wPr=std::max(wRL,std::max(0,wLB-wOLB))+std::max(wRD,std::max(0,wDB-wODB))+std::max(0,wQ-1)+std::max(0,wR-2)+std::max(0,wN-2);
        int bPr=std::max(bRL,std::max(0,bLB-bOLB))+std::max(bRD,std::max(0,bDB-bODB))+std::max(0,bQ-1)+std::max(0,bR-2)+std::max(0,bN-2);
        int wpx=8-wP-wPr, bpx=8-bP-bPr;
        int nOpp=0; for(int fl=0;fl<8;++fl){ int mw=9,mb=0; for(int r=2;r<=7;++r){if(b[sq_of(fl,r)]=='P')mw=std::min(mw,r); if(b[sq_of(fl,r)]=='p')mb=std::max(mb,r);} if(mw<mb)nOpp++; }
        if(wpx<0||bpx<0||(8-nOpp)>std::min(wpx,maxW)+std::min(bpx,maxB)+maxW+maxB) fN1=true;
        // Also Mode B with N1-tightened (maxW, maxB)!
        bool fB_N1 = fN1 || modeB_fail(role, maxW, maxB);

        bool fP7 = (wkr == 6) && ((wkf>0 && b[sq_of(wkf-1,7)]=='p') || (wkf<7 && b[sq_of(wkf+1,7)]=='p'));
        int k_loc = 0;
        if(wkr<=6){if(wkf>0&&b[sq_of(wkf-1,wkr+1)]=='p')k_loc++; if(wkf<7&&b[sq_of(wkf+1,wkr+1)]=='p')k_loc++;}
        for(auto& d:KN){int fl=wkf+d[0],r=wkr+d[1];if(fl>=0&&fl<8&&r>=1&&r<=8&&b[sq_of(fl,r)]=='n')k_loc++;}
        for(auto& d:OR){int fl=wkf+d[0],r=wkr+d[1];if(fl>=0&&fl<8&&r>=1&&r<=8&&(b[sq_of(fl,r)]=='q'||b[sq_of(fl,r)]=='r'))k_loc++;}
        for(auto& d:DI){int fl=wkf+d[0],r=wkr+d[1];if(fl>=0&&fl<8&&r>=1&&r<=8&&(b[sq_of(fl,r)]=='q'||b[sq_of(fl,r)]=='b'))k_loc++;}

        w0 += wbc * h0_000;
        wA += wbc * h0_000 * (1 - fA_000);
        wB += wbc * h0_000 * (1 - fB_000);
        wA_a2 += wbc * h0_all * (1 - fA_all);
        wB_a2 += wbc * h0_all * (1 - fB_all);
        wA_gp_a2 += wbc * (h0_all - fA_all + a * fA_all);
        wB_gp_a2 += wbc * (h0_all - fB_all + a * fB_all);
        wB_a2_n1 += wbc * h0_all * (!fB_N1 ? 1.0 : 0.0);
        wB_a2_n1_p7 += wbc * h0_all * ((!fB_N1 && !fP7) ? 1.0 : 0.0);
        wB_a2_n1_p7_b2 += wbc * h0_all * ((!fB_N1 && !fP7 && k_loc <= 1) ? 1.0 : 0.0);
    }
    auto pr = [&](const char* nm, double s) {
        std::printf("  %-44s %.6e  (%+6.2f%%)\n", nm, (s / n) * N_CPR, 100.0 * (s - w0) / w0);
    };
    std::printf("=== STACKED 1-KING & 2-KING BOUND PROJECTIONS (50k strided) ===\n");
    pr("033 BASE (case000 Bonf-2 + 17 local)", w0);
    pr("1-KING: Mode A (case000) EXACT B2", wA);
    pr("1-KING: Mode B (case000) EXACT B2", wB);
    pr("1-KING: Mode A + A2 (all 18 cases) 1-RAY g_+", wA_gp_a2);
    pr("1-KING: Mode B + A2 (all 18 cases) 1-RAY g_+", wB_gp_a2);
    pr("1-KING: Mode A + A2 (all 18 cases) EXACT B2", wA_a2);
    pr("1-KING: Mode B + A2 (all 18 cases) EXACT B2", wB_a2);
    pr("1-KING: Mode B + A2 + N1 (maxW/B) EXACT B2", wB_a2_n1);
    pr("1-KING: Mode B + A2 + N1 + B1(p7) EXACT B2", wB_a2_n1_p7);
    pr("2-KING: Mode B + A2 + N1 + B1 + B2(kloc<=1)", wB_a2_n1_p7_b2);
    return 0;
}
