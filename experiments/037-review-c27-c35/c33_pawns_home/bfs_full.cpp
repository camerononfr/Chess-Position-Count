// Independent full BFS of the C33 space (cross-model review, 2026-12-07): 32-man positions with all
// 16 pawns on their home squares. Own model, written from the rules:
//  * no pawn ever moved and nothing was captured, so every intermediate position is in the space;
//  * kings, queens and bishops are boxed in for ever (all their neighbours are own pawns/pieces);
//  * knights roam ranks 3-6 plus whichever of a1,b1,g1,h1,a8,b8,g8,h8 are empty;
//  * each rook can only shuttle between its corner and the adjacent b/g square;
//    castling right present iff that rook has never moved (state 0); castling itself is impossible
//    (f1/g1, d1/c1/b1 never all empty);
//  * the only possible checks are knight checks (white king e1 from d3/f3, black king e8 from d6/f6).
// State = (4 rook states in {0 corner+right, 1 corner no right, 2 adjacent square}, white knight pair,
// black knight pair, side to move). BFS from the start; print reachable counts by side to move, and
// the number of "candidate" states (side not to move not in check, side to move not in double check,
// ply parity consistent) that were not reached, with their FENs.
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <vector>
#include <string>
using namespace std;
static int SQ(const char*s){return (s[0]-'a')+8*(s[1]-'1');}
int main(){
    vector<int> cand; // the 40 knight squares
    for(int r=2;r<=5;r++) for(int f=0;f<8;f++) cand.push_back(r*8+f);
    const char* extra[8]={"a1","b1","g1","h1","a8","b8","g8","h8"};
    for(auto e:extra) cand.push_back(SQ(e));
    int NC=cand.size(); // 40
    int idxOf[64]; for(int i=0;i<64;i++) idxOf[i]=-1; for(int i=0;i<NC;i++) idxOf[cand[i]]=i;
    int pairId[40][40]; vector<pair<int,int>> pairs;
    for(int i=0;i<NC;i++) for(int j=i+1;j<NC;j++){ pairId[i][j]=pairId[j][i]=pairs.size(); pairs.push_back({i,j}); }
    int NP=pairs.size(); // 780
    // rooks: 0 wa (a1/b1), 1 wh (h1/g1), 2 ba (a8/b8), 3 bh (h8/g8)
    int rCorner[4]={SQ("a1"),SQ("h1"),SQ("a8"),SQ("h8")}, rAdj[4]={SQ("b1"),SQ("g1"),SQ("b8"),SQ("g8")};
    auto rookSq=[&](int k,int st){return st==2?rAdj[k]:rCorner[k];};
    int knbr[64][8], nkn[64];
    for(int s=0;s<64;s++){ nkn[s]=0; int f=s%8,r=s/8; int D[8][2]={{1,2},{2,1},{-1,2},{-2,1},{1,-2},{2,-1},{-1,-2},{-2,-1}};
        for(auto&d:D){int ff=f+d[0],rr=r+d[1]; if(ff>=0&&ff<8&&rr>=0&&rr<8) knbr[s][nkn[s]++]=rr*8+ff;} }
    int wkChk[2]={SQ("d3"),SQ("f3")}, bkChk[2]={SQ("d6"),SQ("f6")};
    auto light=[](int s){return ((s%8)+(s/8)+1)%2==0;};
    const uint64_t NS=(uint64_t)81*NP*NP*2;
    vector<uint8_t> vis((NS+7)/8,0);
    auto enc=[&](int rs,int wp,int bp,int stm)->uint64_t{ return (((uint64_t)rs*NP+wp)*NP+bp)*2+stm; };
    auto dec=[&](uint64_t id,int&rs,int&wp,int&bp,int&stm){ stm=id%2; id/=2; bp=id%NP; id/=NP; wp=id%NP; id/=NP; rs=(int)id; };
    auto getv=[&](uint64_t id){return (vis[id>>3]>>(id&7))&1;}; auto setv=[&](uint64_t id){vis[id>>3]|=(1<<(id&7));};
    auto rst=[&](int rs,int k){ for(int i=0;i<k;i++) rs/=3; return rs%3; };
    auto withR=[&](int rs,int k,int v){ int p=1; for(int i=0;i<k;i++) p*=3; return rs-rst(rs,k)*p+v*p; };
    vector<uint64_t> q; q.reserve(30000000);
    uint64_t start=enc(0,pairId[idxOf[SQ("b1")]][idxOf[SQ("g1")]],pairId[idxOf[SQ("b8")]][idxOf[SQ("g8")]],0);
    setv(start); q.push_back(start);
    for(size_t h=0;h<q.size();h++){
        int rs,wp,bp,stm; dec(q[h],rs,wp,bp,stm);
        int occ[64]={0};
        for(int k=0;k<4;k++) occ[rookSq(k,rst(rs,k))]=1;
        int w0=cand[pairs[wp].first], w1=cand[pairs[wp].second], b0=cand[pairs[bp].first], b1=cand[pairs[bp].second];
        occ[w0]=occ[w1]=occ[b0]=occ[b1]=1;
        bool white=(stm==0);
        // own king attacked? then no legal move stays in the space (checker cannot be captured or blocked here)
        if(white){ if(b0==wkChk[0]||b0==wkChk[1]||b1==wkChk[0]||b1==wkChk[1]) continue; }
        else { if(w0==bkChk[0]||w0==bkChk[1]||w1==bkChk[0]||w1==bkChk[1]) continue; }
        int my0= white?w0:b0, my1= white?w1:b1;
        // knight moves
        for(int which=0;which<2;which++){ int s= which?my1:my0, other= which?my0:my1;
            for(int t=0;t<nkn[s];t++){ int d=knbr[s][t]; if(idxOf[d]<0||occ[d]) continue;
                int np=pairId[idxOf[d]][idxOf[other]];
                uint64_t id= white? enc(rs,np,bp,1) : enc(rs,wp,np,0);
                if(!getv(id)){setv(id); q.push_back(id);} } }
        // rook moves
        for(int k= white?0:2; k< (white?2:4); k++){ int st=rst(rs,k); int cur=rookSq(k,st);
            int dst = (st==2)? rCorner[k] : rAdj[k]; if(occ[dst]) continue; int nst=(st==2)?1:2;
            uint64_t id = enc(withR(rs,k,nst),wp,bp,white?1:0);
            if(!getv(id)){setv(id); q.push_back(id);} (void)cur; }
    }
    uint64_t reach[2]={0,0}; for(auto id:q) reach[id%2]++;
    printf("BFS reachable: WTM=%llu BTM=%llu total=%llu\n",(unsigned long long)reach[0],(unsigned long long)reach[1],(unsigned long long)(reach[0]+reach[1]));
    // candidates
    auto parityOK=[&](int rs,int wp,int bp,int stm){ int n=0; for(int k=0;k<4;k++) n+=light(rookSq(k,rst(rs,k)));
        n+=light(cand[pairs[wp].first])+light(cand[pairs[wp].second])+light(cand[pairs[bp].first])+light(cand[pairs[bp].second]);
        int n0=light(SQ("a1"))+light(SQ("h1"))+light(SQ("a8"))+light(SQ("h8"))+light(SQ("b1"))+light(SQ("g1"))+light(SQ("b8"))+light(SQ("g8"));
        return ((n-n0)%2+2)%2==stm; };
    uint64_t candN[2]={0,0}, miss[2]={0,0}; long long rawN=0;
    FILE* fo=fopen("bfs_full_unreached.txt","w");
    for(int rs=0;rs<81;rs++){ int occR[64]={0}; for(int k=0;k<4;k++) occR[rookSq(k,rst(rs,k))]=1;
      for(int wp=0;wp<NP;wp++){ int w0=cand[pairs[wp].first], w1=cand[pairs[wp].second]; if(occR[w0]||occR[w1]) continue;
        for(int bp=0;bp<NP;bp++){ int b0=cand[pairs[bp].first], b1=cand[pairs[bp].second]; if(occR[b0]||occR[b1]||b0==w0||b0==w1||b1==w0||b1==w1) continue;
          for(int stm=0;stm<2;stm++){ rawN++;
            int wchk=(b0==wkChk[0]||b0==wkChk[1])+(b1==wkChk[0]||b1==wkChk[1]);
            int bchk=(w0==bkChk[0]||w0==bkChk[1])+(w1==bkChk[0]||w1==bkChk[1]);
            if(stm==0){ if(bchk) continue; if(wchk>=2) continue; } else { if(wchk) continue; if(bchk>=2) continue; }
            if(!parityOK(rs,wp,bp,stm)) continue;
            candN[stm]++;
            if(!getv(enc(rs,wp,bp,stm))){ miss[stm]++;
                char bd[64]; memset(bd,0,64);
                const char* back="RNBQKBNR"; for(int f=0;f<8;f++){ bd[8+f]='P'; bd[48+f]='p'; }
                bd[SQ("c1")]='B'; bd[SQ("d1")]='Q'; bd[SQ("e1")]='K'; bd[SQ("f1")]='B';
                bd[SQ("c8")]='b'; bd[SQ("d8")]='q'; bd[SQ("e8")]='k'; bd[SQ("f8")]='b';
                for(int k=0;k<4;k++) bd[rookSq(k,rst(rs,k))]= k<2?'R':'r';
                bd[w0]=bd[w1]='N'; bd[b0]=bd[b1]='n'; (void)back;
                string fen; for(int r=7;r>=0;r--){ int e=0; for(int f=0;f<8;f++){ char c=bd[r*8+f]; if(!c){e++;continue;} if(e){fen+=char('0'+e);e=0;} fen+=c;} if(e) fen+=char('0'+e); if(r) fen+='/'; }
                string cs; if(rst(rs,1)==0) cs+='K'; if(rst(rs,0)==0) cs+='Q'; if(rst(rs,3)==0) cs+='k'; if(rst(rs,2)==0) cs+='q'; if(cs.empty()) cs="-";
                fprintf(fo,"%s %c %s -\n",fen.c_str(),stm?'b':'w',cs.c_str()); }
          } } } }
    fclose(fo);
    printf("raw states=%lld  candidates WTM=%llu BTM=%llu total=%llu  | candidates not reached WTM=%llu BTM=%llu total=%llu\n",
        rawN,(unsigned long long)candN[0],(unsigned long long)candN[1],(unsigned long long)(candN[0]+candN[1]),
        (unsigned long long)miss[0],(unsigned long long)miss[1],(unsigned long long)(miss[0]+miss[1]));
    return 0;
}
