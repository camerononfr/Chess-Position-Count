// Independent pawn-structure DP for the C35 Mode B cross-check (cross-model review, 2026-12-07).
// Built from the written definitions (033 soundness_proof.md §1.3 / Lemma 2.1, 036 §3), NOT from 036 code.
//
// Board-side formulation: for every file, enumerate all 3^6 contents of ranks 2..7 (empty/W/B),
// reject W on forbidden-white-pawn squares and any pawn on masked squares (black king square and
// any ray squares of a Bonferroni event); the opposing-pair multiplicity of a file is the number of
// adjacent "W then B" pairs in its pawn string (W at i, B at j>i, no pawn strictly between).
// A file contributes weight 1 with no pair chosen, or weight npairs with one pair chosen.
// DP across files tracks (dfa state, #W, #B, #opp, pawns in zone 1..4); zone 5 = rest.
// Output: for final FAIL states only, lines "W B opp p1 p2 p3 p4 p5 count".
//
// usage: pawn_dp dfa.txt sk mask_squares(comma list or -) [minopp maxopp] > out
// (optional pruning: drop states whose final #opp cannot land in [minopp, maxopp])
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <unordered_map>
#include <map>
#include <cstdint>
#include <array>
using namespace std;
typedef unsigned __int128 u128;

static string u128s(u128 v){ if(!v) return "0"; string s; while(v){ s+=char('0'+(int)(v%10)); v/=10;} return string(s.rbegin(),s.rend()); }

int main(int argc,char**argv){
    if(argc<4){fprintf(stderr,"usage\n");return 1;}
    FILE*fd=fopen(argv[1],"r"); int wM,bM; if(fscanf(fd,"%d %d",&wM,&bM)!=2) return 2;
    int sizes[9]; for(int i=0;i<9;i++) if(fscanf(fd,"%d",&sizes[i])!=1) return 3;
    vector<vector<array<int,7>>> tr(8);
    for(int L=0;L<8;L++){ tr[L].resize(sizes[L]); for(int s=0;s<sizes[L];s++) for(int r=0;r<7;r++) if(fscanf(fd,"%d",&tr[L][s][r])!=1) return 4; }
    vector<int> ffail(sizes[8]); for(int s=0;s<sizes[8];s++) if(fscanf(fd,"%d",&ffail[s])!=1) return 5;
    fclose(fd);
    int sk=atoi(argv[2]); int fk=sk%8, rk=sk/8+1; // rank 1..8
    bool masked[64]={0}; masked[sk]=true;
    if(strcmp(argv[3],"-")){ string m=argv[3]; size_t p=0; while(p<m.size()){ size_t q=m.find(',',p); if(q==string::npos) q=m.size(); masked[atoi(m.substr(p,q-p).c_str())]=true; p=q+1; } }
    int omin=0, omax=8; if(argc>=6){ omin=atoi(argv[4]); omax=atoi(argv[5]); }
    auto light=[](int f,int r){return ((f+r)%2)==0;};
    bool ck=light(fk,rk);
    // zone of a square (for squares that are free of fixed/masked stuff): 1 orth adj, 2 diag adj, 3 knight, 4 colour==ck, 5 other
    auto zone=[&](int f,int r)->int{ int df=abs(f-fk), dr=abs(r-rk);
        if(df+dr==1) return 1; if(df==1&&dr==1) return 2; if((df==1&&dr==2)||(df==2&&dr==1)) return 3;
        return light(f,r)==ck?4:5; };
    bool nowp[64]={0}; // white pawn forbidden (would check black king)
    for(int d=-1;d<=1;d+=2){ int f=fk+d, r=rk-1; if(f>=0&&f<8&&r>=2&&r<=7) nowp[f+8*(r-1)]=true; }
    // role classifier on the column string
    auto role=[](const string&s)->int{ if(s=="") return 0; if(s=="WB") return 1; if(s=="W") return 2; if(s=="B") return 3;
        if(s=="WW"||s=="WWB"||s=="WBW") return 4; if(s=="BB"||s=="WBB"||s=="BWB") return 5; return 6; };
    // per-file entries aggregated: key (w,b,role,pair,z1,z2,z3,z4) -> weight
    struct E{int w,b,role,pair,z[5]; uint64_t wt;};
    vector<vector<E>> ent(8);
    for(int f=0;f<8;f++){
        map<vector<int>,uint64_t> agg;
        for(int code=0;code<729;code++){
            int c=code; int cell[6]; bool ok=true; string s; int w=0,b=0,z[5]={0,0,0,0,0};
            for(int i=0;i<6;i++){ cell[i]=c%3; c/=3; }
            for(int i=0;i<6;i++){ int r=i+2, sq=f+8*(r-1);
                if(cell[i]==0) continue;
                if(masked[sq]) {ok=false;break;}
                if(cell[i]==1 && nowp[sq]) {ok=false;break;}
                if(cell[i]==1){ s+='W'; w++; } else { s+='B'; b++; }
                z[zone(f,r)-1]++; }
            if(!ok) continue;
            int np=0; for(size_t i=0;i+1<s.size();i++) if(s[i]=='W'&&s[i+1]=='B') np++;
            int rl=role(s);
            vector<int> k0={w,b,rl,0,z[0],z[1],z[2],z[3],z[4]}; agg[k0]+=1;
            if(np){ vector<int> k1={w,b,rl,1,z[0],z[1],z[2],z[3],z[4]}; agg[k1]+=np; }
        }
        for(auto&kv:agg){ E e; e.w=kv.first[0]; e.b=kv.first[1]; e.role=kv.first[2]; e.pair=kv.first[3]; for(int i=0;i<5;i++) e.z[i]=kv.first[4+i]; e.wt=kv.second; ent[f].push_back(e); }
    }
    // DP state packing: dfa(8b) W(4b) B(4b) opp(4b) z1(3b) z2(3b) z3(4b) z4(5b)
    auto pack=[](int d,int W,int B,int o,int a,int b2,int c,int e)->uint64_t{
        return ((uint64_t)d<<27)|((uint64_t)W<<23)|((uint64_t)B<<19)|((uint64_t)o<<15)|((uint64_t)a<<12)|((uint64_t)b2<<9)|((uint64_t)c<<5)|(uint64_t)e; };
    unordered_map<uint64_t,u128> cur, nxt; cur[pack(0,0,0,0,0,0,0,0)]=1;
    for(int f=0;f<8;f++){
        nxt.clear(); nxt.reserve(cur.size()*4+16);
        for(auto&kv:cur){ uint64_t k=kv.first; int d=k>>27, W=(k>>23)&15, B=(k>>19)&15, o=(k>>15)&15, a=(k>>12)&7, b2=(k>>9)&7, c=(k>>5)&15, e=k&31;
            for(auto&en:ent[f]){ int W2=W+en.w, B2=B+en.b; if(W2>8||B2>8) continue;
                int o2=o+en.pair; if(o2>omax || o2+(7-f)<omin) continue;
                int d2=tr[f][d][en.role];
                uint64_t k2=pack(d2,W2,B2,o+en.pair,a+en.z[0],b2+en.z[1],c+en.z[2],e+en.z[3]);
                nxt[k2]+= kv.second*(u128)en.wt; } }
        swap(cur,nxt);
    }
    // aggregate FAIL states
    map<vector<int>,u128> out;
    for(auto&kv:cur){ uint64_t k=kv.first; int d=k>>27; if(!ffail[d]) continue; int W=(k>>23)&15, B=(k>>19)&15, o=(k>>15)&15, a=(k>>12)&7, b2=(k>>9)&7, c=(k>>5)&15, e=k&31;
        int p5=W+B-a-b2-c-e; out[{W,B,o,a,b2,c,e,p5}]+=kv.second; }
    for(auto&kv:out){ for(int x:kv.first) printf("%d ",x); printf("%s\n",u128s(kv.second).c_str()); }
    fprintf(stderr,"sk=%d states_final=%zu fail_rows=%zu\n",sk,cur.size(),out.size());
    return 0;
}
