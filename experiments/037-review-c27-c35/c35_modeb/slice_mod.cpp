// C++ port of slice_count.py's count_fast(), computed modulo three large primes (cross-model review, 2026-12-07).
// Purpose: the c = wM+bM = 3,4 slices are too slow in Python; agreement of all three residues with 036's logged
// integer is overwhelming evidence of exact equality (false agreement chance ~ 2^-180 if the values differ).
// Same definitions as slice_count.py (armies with C19 bishop-colour promotion bounds, (F), (G), minopp; zones
// relative to the black king; restricted placement DP; Black Q/R/N via a binomial factor).
// usage: slice_mod wM bM sk pawn_table.txt [dec]     dec = string of event checker types, e.g. "", "Q", "RB"
//   pawn_table.txt = output of pawn_dp.exe (rows "W B opp p1 p2 p3 p4 p5 count")
// prints the three residues of the count.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <string>
#include <vector>
#include <map>
#include <unordered_map>
#include <array>
#include <algorithm>
using namespace std;
typedef unsigned long long u64; typedef unsigned __int128 u128;
static const u64 P[3] = {2305843009213693951ULL, 4611686018427387847ULL, 9223372036854775783ULL}; // 2^61-1, 2^62-57, 2^63-25
struct R3 { u64 v[3]; };
static inline R3 r3(u64 x){ R3 r; for(int k=0;k<3;k++) r.v[k]=x%P[k]; return r; }
static inline R3 add(const R3&a,const R3&b){ R3 r; for(int k=0;k<3;k++){ u64 s=a.v[k]+b.v[k]; if(s>=P[k]||s<a.v[k]) s-=P[k]; r.v[k]=s;} return r; }
static inline R3 mul(const R3&a,const R3&b){ R3 r; for(int k=0;k<3;k++) r.v[k]=(u64)((u128)a.v[k]*b.v[k]%P[k]); return r; }
static R3 parseBig(const char*s){ R3 r=r3(0); R3 ten=r3(10); for(;*s>='0'&&*s<='9';s++){ r=mul(r,ten); r=add(r,r3(*s-'0')); } return r; }
static u64 C[65][65]; // exact binomials up to 64 (C(64,32) < 2^64)
static u64 FACT[21];
static bool light(int f,int r){ return (f+r)%2==0; } // r = 1..8
static const int ALLOWED[8][4]={{4,0,0,0},{2,4,0,0},{1,3,5,0},{1,3,5,0},{3,4,5,0},{3,4,5,0},{2,3,4,5},{1,2,4,5}};
static const int NALL[8]={1,2,3,3,3,3,4,4};
// restricted placement count (mod) with memo on (z, counts)
static unordered_map<u64,R3> memo;
static void rec(int i,int caps[5],const int cnt[8],R3 w,R3&acc){
    if(i==8){ acc=add(acc,w); return; }
    int n=cnt[i]; int na=NALL[i];
    // enumerate compositions of n over allowed zones
    // enumerate compositions
    vector<array<int,4>> comps;
    if(na==1){ comps.push_back({n,0,0,0}); }
    else if(na==2){ for(int x=0;x<=n;x++) comps.push_back({x,n-x,0,0}); }
    else if(na==3){ for(int x=0;x<=n;x++) for(int y=0;y<=n-x;y++) comps.push_back({x,y,n-x-y,0}); }
    else { for(int x=0;x<=n;x++) for(int y=0;y<=n-x;y++) for(int z=0;z<=n-x-y;z++) comps.push_back({x,y,z,n-x-y-z}); }
    for(auto&cp:comps){
        bool ok=true; R3 ww=w;
        for(int j=0;j<na;j++){ int zi=ALLOWED[i][j]-1; if(cp[j]>caps[zi]){ok=false;break;} }
        if(!ok) continue;
        for(int j=0;j<na;j++){ int zi=ALLOWED[i][j]-1; ww=mul(ww,r3(C[caps[zi]][cp[j]])); }
        for(int j=0;j<na;j++){ int zi=ALLOWED[i][j]-1; caps[zi]-=cp[j]; }
        rec(i+1,caps,cnt,ww,acc);
        for(int j=0;j<na;j++){ int zi=ALLOWED[i][j]-1; caps[zi]+=cp[j]; }
    }
}
// bottom-up version: states = remaining capacities (packed 5 x 6 bits) -> weight; identical states are merged
// (same result as rec(), which explores every composition sequence separately)
static R3 restricted(const int z[5],const int cnt[8]){
    u64 key=0; for(int i=0;i<5;i++) key=(key<<6)|(u64)z[i]; for(int i=0;i<8;i++) key=(key<<4)|(u64)cnt[i];
    auto it=memo.find(key); if(it!=memo.end()) return it->second;
    auto pack=[](const int c[5])->u64{ u64 k=0; for(int i=0;i<5;i++) k=(k<<6)|(u64)c[i]; return k; };
    unordered_map<u64,R3> cur, nxt; cur[pack(z)]=r3(1);
    for(int i=0;i<8;i++){
        int n=cnt[i], na=NALL[i];
        nxt.clear();
        for(auto&kv:cur){
            int caps[5]; u64 k=kv.first; for(int t=4;t>=0;t--){ caps[t]=(int)(k&63); k>>=6; }
            // enumerate compositions of n over the allowed zones
            int a[4]={0,0,0,0};
            int lim0 = n, lim1, lim2;
            for(a[0]=0;a[0]<=lim0;a[0]++){
              if(na==1){ if(a[0]!=n) continue; }
              lim1 = (na>=2)? n-a[0] : 0;
              for(a[1]=(na>=2?0:0);a[1]<=lim1;a[1]++){
                if(na==2 && a[0]+a[1]!=n) continue;
                lim2 = (na>=3)? n-a[0]-a[1] : 0;
                for(a[2]=0;a[2]<=lim2;a[2]++){
                  if(na==3 && a[0]+a[1]+a[2]!=n) continue;
                  a[3] = (na==4)? n-a[0]-a[1]-a[2] : 0;
                  bool ok=true; R3 w=kv.second; int nc[5]; for(int t=0;t<5;t++) nc[t]=caps[t];
                  for(int j=0;j<na;j++){ int zi=ALLOWED[i][j]-1; if(a[j]>nc[zi]){ok=false;break;} w=mul(w,r3(C[nc[zi]][a[j]])); nc[zi]-=a[j]; }
                  if(!ok) continue;
                  u64 nk=pack(nc); auto jt=nxt.find(nk); if(jt==nxt.end()) nxt.emplace(nk,w); else jt->second=add(jt->second,w);
                  if(na<3) break;
                }
                if(na<2) break;
              }
            }
        }
        swap(cur,nxt);
    }
    R3 acc=r3(0); for(auto&kv:cur) acc=add(acc,kv.second);
    if(memo.size()>3000000) memo.clear();
    memo[key]=acc; return acc;
}
static int promo(int q,int r,int l,int d,int n){ return max(q-1,0)+max(r-2,0)+max(l-1,0)+max(d-1,0)+max(n-2,0); }
struct Army{int q,r,lb,db,n,pr;};
static vector<Army> sideArmies(int missing,int pawns){
    vector<Army> v; int T=15-missing-pawns; if(T<0) return v;
    for(int q=0;q<=T;q++) for(int r=0;r<=T-q;r++) for(int l=0;l<=T-q-r;l++) for(int d=0;d<=T-q-r-l;d++){ int n=T-q-r-l-d; int w=promo(q,r,l,d,n); if(pawns+w<=8) v.push_back({q,r,l,d,n,w}); }
    return v;
}
int main(int argc,char**argv){
    if(argc<5){fprintf(stderr,"usage\n");return 1;}
    int wM=atoi(argv[1]), bM=atoi(argv[2]), sk=atoi(argv[3]); const char* tabf=argv[4]; string dec= argc>=6? argv[5] : "";
    if(dec=="-") dec="";
    for(int n=0;n<65;n++){ C[n][0]=1; for(int k=1;k<=n;k++) C[n][k]=(k==n)?1:C[n-1][k-1]+C[n-1][k]; for(int k=n+1;k<65;k++) C[n][k]=0; }
    FACT[0]=1; for(int i=1;i<=20;i++) FACT[i]=FACT[i-1]*i;
    int fk=sk%8, rk=sk/8+1; bool ck=light(fk,rk);
    // masked squares are read from the table file's first line "# mask a,b,c" (optional)
    FILE* f=fopen(tabf,"r"); if(!f){fprintf(stderr,"no table\n");return 2;}
    bool masked[64]={0}; masked[sk]=true;
    map<array<int,3>,vector<pair<array<int,5>,R3>>> tab;
    char line[512];
    while(fgets(line,sizeof line,f)){
        if(line[0]=='#'){ char* p=strstr(line,"mask"); if(p){ p+=4; while(*p){ while(*p==' '||*p==',') p++; if(*p<'0'||*p>'9') break; masked[atoi(p)]=true; while(*p>='0'&&*p<='9') p++; } } continue; }
        int W,B,o,p1,p2,p3,p4,p5; char num[200];
        if(sscanf(line,"%d %d %d %d %d %d %d %d %199s",&W,&B,&o,&p1,&p2,&p3,&p4,&p5,num)!=9) continue;
        tab[{W,B,o}].push_back({{p1,p2,p3,p4,p5},parseBig(num)});
    }
    fclose(f);
    // base zones
    int z0[5]={0,0,0,0,0};
    for(int s=0;s<64;s++){ if(masked[s]) continue; int ff=s%8, rr=s/8+1; int df=abs(ff-fk), dr=abs(rr-rk); int zn;
        if(df+dr==1) zn=1; else if(df==1&&dr==1) zn=2; else if((df==1&&dr==2)||(df==2&&dr==1)) zn=3; else zn= (light(ff,rr)==ck)?4:5; z0[zn-1]++; }
    int c=wM+bM; R3 total=r3(0);
    for(int wp=0;wp<=8;wp++) for(int bp=0;bp<=8;bp++){
        auto WA=sideArmies(wM,wp); if(WA.empty()) continue;
        auto BA=sideArmies(bM,bp); if(BA.empty()) continue;
        // black groups (Bp, LB, DB, m) -> sum m!/(Q!R!N!)
        map<array<int,4>,R3> bg;
        for(auto&b:BA){ int m=b.q+b.r+b.n; u64 mult=FACT[m]/(FACT[b.q]*FACT[b.r]*FACT[b.n]); array<int,4> k={b.pr,b.lb,b.db,m}; auto it=bg.find(k); if(it==bg.end()) bg[k]=r3(mult); else it->second=add(it->second,r3(mult)); }
        for(auto&a:WA){
            int bWc= ck? a.lb : a.db, bWo= ck? a.db : a.lb; int uq=a.q, ur=a.r, ubc=bWc;
            for(char t:dec){ if(t=='Q') uq--; else if(t=='R') ur--; else ubc--; }
            if(uq<0||ur<0||ubc<0) continue;
            for(auto&kv:bg){ int Bp=kv.first[0], LB=kv.first[1], DB=kv.first[2], m=kv.first[3];
                int maxuwp=(8-bp-Bp)+c-a.pr, maxubp=(8-wp-a.pr)+c-Bp; if(maxuwp<0||maxubp<0) continue;
                int minopp=max(0,wp-maxuwp);
                auto it=tab.find({wp,bp,minopp}); if(it==tab.end()) continue;
                int bBc= ck? LB : DB, bBo= ck? DB : LB;
                int cnt[8]={ubc,bBc,bWo,bBo,1,uq,ur,a.n}; int nres=0; for(int i=0;i<8;i++) nres+=cnt[i];
                if(nres>60) continue;
                for(auto&row:it->second){ int z[5]; int sz=0; for(int i=0;i<5;i++){ z[i]=z0[i]-row.first[i]; sz+=z[i]; }
                    int Rf=sz-nres; if(Rf<m) continue;
                    R3 t=mul(row.second,restricted(z,cnt)); t=mul(t,r3(C[Rf][m])); t=mul(t,kv.second); total=add(total,t); }
            }
        }
    }
    printf("%llu %llu %llu\n",total.v[0],total.v[1],total.v[2]);
    return 0;
}
