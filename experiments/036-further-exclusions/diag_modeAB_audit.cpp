// Fast (< 2 s) zero-false-exclusion audit of Mode A & Mode B (role-only pawn-column N3a)
// on ALL 116,173 D1 proven-legal positions + 100,000 random legal games, PLUS 50k strided
// comparison of exact H0(a)*(1-b) vs 1-ray g_+(a, b) = H0(a) - b + a*b!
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

static bool parse_fen(const std::string& raw, Pos& p, bool req_legal = false, bool req_pass1_legal = false) {
    std::string line = raw;
    if (req_pass1_legal) {
        if (line.find("] legal ") == std::string::npos) return false;
    }
    size_t bar = line.find('|');
    if (bar != std::string::npos) line = line.substr(bar + 1);
    std::istringstream iss(line);
    std::string bd, s, cs, ep, f5, f6, f7;
    if (!(iss >> bd >> s >> cs >> ep)) return false;
    if (req_legal) {
        if (!(iss >> f5 >> f6 >> f7) || f7 != "legal:") return false;
    }
    std::memset(p.b, '.', 64); int r=8, f=0;
    for (char c : bd) {
        if (c == '/') { if (f != 8) return false; r--; f = 0; }
        else if (c >= '1' && c <= '8') f += (c - '0');
        else { if (r < 1 || f >= 8) return false; p.b[sq_of(f, r)] = c; f++; }
    }
    if (r != 1 || f != 8) return false;
    p.wtm = (s == "w"); p.cstl = 0;
    if (cs != "-") for (char c : cs) {
        if (c == 'K') p.cstl |= 1; else if (c == 'Q') p.cstl |= 2;
        else if (c == 'k') p.cstl |= 4; else if (c == 'q') p.cstl |= 8;
    }
    if (ep == "-") p.ep_f = p.ep_r = -1;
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

// Role bitmask (exact forward-promotion closure from len=1 and len=2 k=1 starting from "WB"):
//   bit 0: "WB" (k=0)
//   bit 1: "", "W" (len=1 bu=1; OR len=2 k=1 wu=1 source file losing B)
//   bit 2: "", "B" (len=1 wu=1; OR len=2 k=1 bu=1 source file losing W)
//   bit 3: "", "W", "WB", "WW", "WWB", "WBW" (len=2 k=1 bu=1 target file receiving W)
//   bit 4: "", "B", "WB", "BB", "WBB", "BWB" (len=2 k=1 wu=1 target file receiving B)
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
    int dp[9]; for (int i = 0; i <= 8; ++i) dp[i] = 99;
    dp[0] = 0;
    for (int L = 0; L < 8; ++L) {
        if (role[L] & 1) dp[L+1] = std::min(dp[L+1], dp[L]);
        if (role[L] & 6) dp[L+1] = std::min(dp[L+1], dp[L] + 1);
        if (L + 1 < 8) {
            bool k1b = ((role[L] & 4) && (role[L+1] & 8)) || ((role[L+1] & 4) && (role[L] & 8));
            bool k1w = ((role[L] & 2) && (role[L+1] & 16)) || ((role[L+1] & 2) && (role[L] & 16));
            if (k1b || k1w) dp[L+2] = std::min(dp[L+2], dp[L] + 1);
        }
        for (int R = L + 1; R < 8; ++R) {
            int len = R - L + 1;
            dp[R+1] = std::min(dp[R+1], dp[L] + (len == 2 ? 2 : (len - 1)));
        }
    }
    return dp[8];
}

static bool modeB_fail(const uint8_t role[8], int maxW, int maxB) {
    int dp[9][17];
    for (int i = 0; i <= 8; ++i) for (int w = 0; w <= 16; ++w) dp[i][w] = 99;
    dp[0][0] = 0;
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

static bool modeBplus_fail(const uint8_t role[8], const int cw[8], const int cb[8], int maxW, int maxB) {
    int dp[9][17];
    for (int i = 0; i <= 8; ++i) for (int w = 0; w <= 16; ++w) dp[i][w] = 99;
    dp[0][0] = 0;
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
            int wIn = cw[L], bIn = cb[L], exW = std::max(0, cw[L]-1), exB = std::max(0, cb[L]-1);
            for (int R = L + 1; R < 8; ++R) {
                wIn += cw[R]; bIn += cb[R];
                exW += std::max(0, cw[R]-1); exB += std::max(0, cb[R]-1);
                int len = R - L + 1;
                if (wIn <= len && bIn <= len) {
                    int minK = (len == 2) ? 2 : (len - 1);
                    for (int dw = exB; wu + dw <= maxW; ++dw) {
                        int db = std::max(exW, minK - dw);
                        if (bu + db <= maxB) dp[R+1][wu + dw] = std::min(dp[R+1][wu + dw], bu + db);
                    }
                }
            }
        }
    }
    for (int wu = 0; wu <= maxW; ++wu) if (dp[8][wu] <= maxB) return false;
    return true;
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

int main() {
    SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
    auto t0 = std::chrono::steady_clock::now();
    // Part 1: Zero-false-exclusion audit on ALL 216,173 legal positions
    struct Corpus { const char* name; const char* path; bool req_leg; bool req_p1; };
    std::vector<Corpus> corpora = {
        {"Tromp 1M #1 (Texel.out.94903)", "external/ChessPositionRanking/Texel.out.94903", true, false},
        {"Tromp 1M #2 (Texel.out.95544)", "external/ChessPositionRanking/Texel.out.95544", true, false},
        {"Pilot 1e7 S2 (s2_results.txt)", "D:/tools/runs/pilot1e7/results/s2_results.txt", true, false},
        {"Pilot 1e7 23 (pass1_summary.txt)", "experiments/022-pilot-unknowns/pass1_summary.txt", false, true},
        {"Pilot 10k (texel_final_out.txt)", "experiments/009-pilot-10k/texel_final_out.txt", true, false},
        {"Tromp 100k Games", "external/ChessPositionRanking/sortedRnd100kLegalFENs", false, false},
    };
    std::string line;
    int64_t d1_n = 0, d1_f = 0, all_n = 0, all_f = 0;
    std::printf("=== ZERO-FALSE-EXCLUSION AUDIT OF MODE A / MODE B / MODE B+ ===\n");
    for (size_t ci = 0; ci < corpora.size(); ++ci) {
        std::ifstream f(corpora[ci].path);
        int64_t cn = 0, fA = 0, fB = 0, fBp = 0;
        while (std::getline(f, line)) {
            Pos p; if (!parse_fen(line, p, corpora[ci].req_leg, corpora[ci].req_p1)) continue;
            cn++;
            Pos pw = flip_to_wtm(p);
            int wTot = 0, bTot = 0, cw[8]{}, cb[8]{}, clen[8]{}; char col[8][6]{};
            for (int fl = 0; fl < 8; ++fl) for (int r = 1; r <= 8; ++r) {
                char c = pw.b[sq_of(fl, r)];
                if (c >= 'A' && c <= 'Z') { wTot++; if (c == 'P') { cw[fl]++; col[fl][clen[fl]++] = 'W'; } }
                else if (c >= 'a' && c <= 'z') { bTot++; if (c == 'p') { cb[fl]++; col[fl][clen[fl]++] = 'B'; } }
            }
            int wM = 16 - wTot, bM = 16 - bTot, caps = wM + bM;
            uint8_t role[8]; for (int fl = 0; fl < 8; ++fl) role[fl] = classify_col(col[fl], clen[fl]);
            if (modeA_minK(role) > caps) fA++;
            if (modeB_fail(role, wM, bM)) fB++;
            if (modeBplus_fail(role, cw, cb, wM, bM)) fBp++;
        }
        std::printf("  %-34s n=%6lld  fails(ModeA=%lld, ModeB=%lld, ModeB+=%lld)\n",
                    corpora[ci].name, (long long)cn, (long long)fA, (long long)fB, (long long)fBp);
        if (ci < 5) { d1_n += cn; d1_f += fA + fB + fBp; }
        all_n += cn; all_f += fA + fB + fBp;
    }
    std::printf("SUBTOTAL D1 Proven-Legal: n=%lld, fails=%lld | GRAND TOTAL: n=%lld, fails=%lld\n\n",
                (long long)d1_n, (long long)d1_f, (long long)all_n, (long long)all_f);

    // Part 2: 50k strided comparison of EXACT H0(a)*(1-b) vs 1-RAY g_+(a,b) = H0(a) - b + a*b on case 000!
    const double N_CPR = 8.726713169886222032347729969256422370854716254e45;
    std::ifstream fin("external/ChessPositionRanking/sortedRnd1mFENs");
    int64_t idx = 0, n = 0;
    double w0 = 0, wA_ex = 0, wA_gp = 0, wB_ex = 0, wB_gp = 0, wBp_ex = 0, wBp_gp = 0;
    while (std::getline(fin, line)) {
        if (line.empty()) continue;
        if ((idx++ % 20) != 0) continue;
        Pos p; if (!parse_fen(line, p)) continue;
        n++;
        Pos pw = flip_to_wtm(p);
        int64_t m_tr = calc_mult_cpr(pw, false), m_bc = calc_mult_cpr(pw, true);
        if (m_tr <= 0 || m_bc <= 0) continue;
        double wbc = (double)m_bc / (double)m_tr;
        const char* b = pw.b;
        int wkf=-1,wkr=-1,bkf=-1,bkr=-1,wTot=0,bTot=0,cw[8]{},cb[8]{},clen[8]{}; char col[8][6]{};
        for(int fl=0;fl<8;++fl) for(int r=1;r<=8;++r){ char c=b[sq_of(fl,r)];
            if(c=='K'){wkf=fl;wkr=r;} else if(c=='k'){bkf=fl;bkr=r;}
            if(c>='A'&&c<='Z'){wTot++; if(c=='P'){cw[fl]++;col[fl][clen[fl]++]='W';}}
            else if(c>='a'&&c<='z'){bTot++; if(c=='p'){cb[fl]++;col[fl][clen[fl]++]='B';}}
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
        double h0 = is000 ? H0(a) : 1.0;
        int wM = 16 - wTot, bM = 16 - bTot, caps = wM + bM;
        uint8_t role[8]; for(int fl=0;fl<8;++fl) role[fl] = classify_col(col[fl], clen[fl]);
        int fA = (is000 && modeA_minK(role) > caps) ? 1 : 0;
        int fB = (is000 && modeB_fail(role, wM, bM)) ? 1 : 0;
        int fBp = (is000 && modeBplus_fail(role, cw, cb, wM, bM)) ? 1 : 0;

        w0 += wbc * h0;
        wA_ex  += wbc * h0 * (1 - fA);
        wA_gp  += wbc * (h0 - fA + a * fA);
        wB_ex  += wbc * h0 * (1 - fB);
        wB_gp  += wbc * (h0 - fB + a * fB);
        wBp_ex += wbc * h0 * (1 - fBp);
        wBp_gp += wbc * (h0 - fBp + a * fBp);
    }
    auto pr = [&](const char* nm, double s) {
        std::printf("  %-34s  %.6e  (%+6.2f%%)\n", nm, (s / n) * N_CPR, 100.0 * (s - w0) / w0);
    };
    std::printf("=== CASE-000 ONLY: EXACT B2(U') vs 1-RAY g_+(a,b) (n=50000, %.3fs) ===\n",
                std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count());
    pr("BASE_033", w0);
    pr("Mode A (minK<=caps) EXACT B2(U')", wA_ex);
    pr("Mode A (minK<=caps) 1-RAY g_+", wA_gp);
    pr("Mode B (wM,bM split) EXACT B2(U')", wB_ex);
    pr("Mode B (wM,bM split) 1-RAY g_+", wB_gp);
    pr("Mode B+ (wIn+ex)     EXACT B2(U')", wBp_ex);
    pr("Mode B+ (wIn+ex)     1-RAY g_+", wBp_gp);
    return 0;
}
