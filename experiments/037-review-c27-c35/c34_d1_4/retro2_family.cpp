// Independent 1-ply retrograde check for pawnless 4-man families "K X v K Y" with no castling rights
// and no e.p. (cross-model review of C34, 2026-12-07). Own code, written from the rules of chess.
//
// For every placement (wK, bK, X white, Y black) and side to move:
//   static legal  = kings not adjacent, side NOT to move not attacked;
//   has 1-ply predecessor = exists a retro move by the side that just moved (L):
//     quiet un-move or un-capture (captured stm piece Q/R/B/N, or P on ranks 2..7) of L's king or piece,
//     un-promotion of L's piece on L's last rank (quiet, or capture-promotion with Q/R/B/N captured),
//     un-castling (O-O / O-O-O) when L has a rook (P' must allow castling: e1,f1,g1 / e1,d1,c1 unattacked),
//   and in the predecessor P' the side to move in P is not attacked (and kings not adjacent).
// Prints static count and count with NO predecessor (U_1) per side to move.
// usage: retro1_family X Y [deadlist.fen]   (X,Y in Q R B N; white has X, black has Y)
// Pass 2 (added): a position alive at 1 ply is "dead at 2 ply" if it has no external predecessor
// (un-capture, un-promotion, un-castling: treated as alive) and every quiet in-family predecessor is
// itself dead at 1 ply.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <vector>
static int FIL(int s){return s&7;} static int RNK(int s){return s>>3;}
static const int KD[8][2]={{1,0},{-1,0},{0,1},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1}};
static const int ND[8][2]={{1,2},{2,1},{-1,2},{-2,1},{1,-2},{2,-1},{-1,-2},{-2,-1}};
static inline bool on(int f,int r){return f>=0&&f<8&&r>=0&&r<8;}
// board: 0 empty; uppercase white, lowercase black
static bool attacked(const char*b,int sq,bool byWhite){
    int f=FIL(sq), r=RNK(sq);
    // pawns
    if(byWhite){ for(int d=-1;d<=1;d+=2){int ff=f+d, rr=r-1; if(on(ff,rr)&&b[rr*8+ff]=='P') return true;} }
    else { for(int d=-1;d<=1;d+=2){int ff=f+d, rr=r+1; if(on(ff,rr)&&b[rr*8+ff]=='p') return true;} }
    char K=byWhite?'K':'k', N=byWhite?'N':'n', Q=byWhite?'Q':'q', R=byWhite?'R':'r', B=byWhite?'B':'b';
    for(auto&d:KD){int ff=f+d[0], rr=r+d[1]; if(on(ff,rr)&&b[rr*8+ff]==K) return true;}
    for(auto&d:ND){int ff=f+d[0], rr=r+d[1]; if(on(ff,rr)&&b[rr*8+ff]==N) return true;}
    for(int k=0;k<8;k++){ bool orth=k<4; int ff=f, rr=r;
        while(true){ ff+=KD[k][0]; rr+=KD[k][1]; if(!on(ff,rr)) break; char c=b[rr*8+ff]; if(!c) continue;
            if(c==Q || (orth&&c==R) || (!orth&&c==B)) return true; break; } }
    return false;
}
static bool isW(char c){return c>='A'&&c<='Z';}
// squares from which piece type t (upper-case letter) could have moved to 'to' (geometry + empty path), quiet path
static int sources(const char*b,int to,char t,int*out){
    int n=0, f=FIL(to), r=RNK(to);
    if(t=='K'){ for(auto&d:KD){int ff=f+d[0], rr=r+d[1]; if(on(ff,rr)&&!b[rr*8+ff]) out[n++]=rr*8+ff;} return n; }
    if(t=='N'){ for(auto&d:ND){int ff=f+d[0], rr=r+d[1]; if(on(ff,rr)&&!b[rr*8+ff]) out[n++]=rr*8+ff;} return n; }
    int k0=(t=='B')?4:0, k1=(t=='R')?4:8;
    for(int k=k0;k<k1;k++){ int ff=f, rr=r; while(true){ ff+=KD[k][0]; rr+=KD[k][1]; if(!on(ff,rr)) break; if(b[rr*8+ff]) break; out[n++]=rr*8+ff; } }
    return n;
}
int main(int argc,char**argv){
    if(argc<3){fprintf(stderr,"usage: retro1_family X Y\n");return 1;}
    char X=argv[1][0], Y=argv[2][0];
    const char CAPT[5]={'Q','R','B','N','P'};
    long long stat[2]={0,0}, dead[2]={0,0};
    FILE* dump = argc>=4 ? fopen(argv[3],"w") : nullptr;
    // pass-2 candidates: alive at 1 ply, but no alive quiet in-family predecessor and no un-promotion /
    // un-castling predecessor; last field 1 = has 5-man un-capture predecessors (checked in Python)
    FILE* dump2 = argc>=5 ? fopen(argv[4],"w") : nullptr;
    char b[64];
    std::vector<uint8_t> dead1((size_t)64*64*64*64*2,0), aliveExt((size_t)64*64*64*64*2,0);
    auto IDX=[](int wk,int bk,int xs,int ys,int stm)->size_t{ return ((((size_t)wk*64+bk)*64+xs)*64+ys)*2+stm; };
    for(int pass=1;pass<=2;pass++){
    long long dead2[2]={0,0};
    for(int wk=0;wk<64;wk++) for(int bk=0;bk<64;bk++){
        if(wk==bk) continue; if(abs(FIL(wk)-FIL(bk))<=1 && abs(RNK(wk)-RNK(bk))<=1) continue;
        for(int xs=0;xs<64;xs++){ if(xs==wk||xs==bk) continue;
        for(int ys=0;ys<64;ys++){ if(ys==wk||ys==bk||ys==xs) continue;
            memset(b,0,64); b[wk]='K'; b[bk]='k'; b[xs]=X; b[ys]=(char)(Y+32);
            for(int stm=0;stm<2;stm++){ // 0 = white to move
                bool wtm=(stm==0);
                int stmK = wtm?wk:bk, ntmK = wtm?bk:wk;
                if(attacked(b,ntmK,wtm)) continue; // non-mover attacked by mover -> illegal
                stat[stm]++;
                bool Lw=!wtm; // last mover
                int Lk = Lw?wk:bk, Lz = Lw?xs:ys; char Lzt = Lw?X:Y; // piece type upper
                bool found=false; bool extFound=false;
                char p2[64];
                auto valid=[&](const char*pp,int sk)->bool{ return !attacked(pp,sk,Lw); };
                // 1) king and piece un-moves (quiet + un-capture)
                for(int which=0; which<2 && !found; which++){
                    int to = which==0?Lk:Lz; char t = which==0?'K':Lzt; char pc = which==0?(Lw?'K':'k'):(Lw?Lzt:(char)(Lzt+32));
                    int src[32]; int ns=sources(b,to,t,src);
                    for(int i=0;i<ns && !found;i++){ int fr=src[i];
                        memcpy(p2,b,64); p2[to]=0; p2[fr]=pc;
                        int sk = stmK; // stm king never moves here
                        if(valid(p2,sk)) {
                            if(pass==1){ found=true; break; }
                            int nwk=wk,nbk=bk,nxs=xs,nys=ys; if(which==0){ if(Lw) nwk=fr; else nbk=fr; } else { if(Lw) nxs=fr; else nys=fr; }
                            if(!dead1[IDX(nwk,nbk,nxs,nys,1-stm)]) { found=true; break; }
                        }
                        for(int c=0;c<5;c++){ char C=CAPT[c]; int tr=RNK(to);
                            if(C=='P' && (tr==0||tr==7)) continue;
                            p2[to] = wtm? C : (char)(C+32);
                            if(valid(p2,sk)){ if(pass==1){found=true; break;} extFound=true; } }
                    }
                }
                // 2) un-promotion of L's piece on its last rank
                if(!found){ int lastR = Lw?7:0, preR = Lw?6:1; int to=Lz;
                    if(RNK(to)==lastR){ int f=FIL(to);
                        int q=preR*8+f; if(!b[q]){ memcpy(p2,b,64); p2[to]=0; p2[q]=Lw?'P':'p'; if(valid(p2,stmK)) found=true; }
                        for(int d=-1;d<=1 && !found;d+=2){ int ff=f+d; if(ff<0||ff>7) continue; int s=preR*8+ff; if(b[s]) continue;
                            for(int c=0;c<4 && !found;c++){ memcpy(p2,b,64); p2[s]=Lw?'P':'p'; p2[to]= wtm? CAPT[c] : (char)(CAPT[c]+32); if(valid(p2,stmK)) found=true; } }
                    }
                }
                // 3) un-castling (L must have a rook)
                if(!found && Lzt=='R'){ int home=Lw?0:7; char K=Lw?'K':'k', R=Lw?'R':'r';
                    int g=home*8+6,fq=home*8+5,e=home*8+4,h=home*8+7,c1=home*8+2,d1=home*8+3,a=home*8+0,bb=home*8+1;
                    if(b[g]==K && b[fq]==R && !b[e] && !b[h]){ memcpy(p2,b,64); p2[g]=0; p2[fq]=0; p2[e]=K; p2[h]=R;
                        if(valid(p2,stmK) && !attacked(p2,e,!Lw) && !attacked(p2,fq,!Lw) && !attacked(p2,g,!Lw)) found=true; }
                    if(!found && b[c1]==K && b[d1]==R && !b[e] && !b[a] && !b[bb]){ memcpy(p2,b,64); p2[c1]=0; p2[d1]=0; p2[e]=K; p2[a]=R;
                        if(valid(p2,stmK) && !attacked(p2,e,!Lw) && !attacked(p2,d1,!Lw) && !attacked(p2,c1,!Lw)) found=true; }
                }
                if(pass==1 && !found) dead1[IDX(wk,bk,xs,ys,stm)]=1;
                if(pass==2 && !found && !dead1[IDX(wk,bk,xs,ys,stm)]) { dead2[stm]++;
                    if(dump2){ char fen[100]; int n=0; for(int r=7;r>=0;r--){ int e=0; for(int f=0;f<8;f++){ char c=b[r*8+f]; if(!c){e++;continue;} if(e){fen[n++]='0'+e;e=0;} fen[n++]=c; } if(e) fen[n++]='0'+e; if(r) fen[n++]='/'; } fen[n]=0;
                        fprintf(dump2,"%s %c - - %d\n",fen,wtm?'w':'b',extFound?1:0); } }
                if(pass==1 && !found){ dead[stm]++;
                    if(dump){ // FEN
                        char fen[100]; int n=0; for(int r=7;r>=0;r--){ int e=0; for(int f=0;f<8;f++){ char c=b[r*8+f]; if(!c){e++;continue;} if(e){fen[n++]='0'+e;e=0;} fen[n++]=c; } if(e) fen[n++]='0'+e; if(r) fen[n++]='/'; } fen[n]=0;
                        fprintf(dump,"%s %c - -\n",fen,wtm?'w':'b'); }
                }
            }
        }}
    }
    if(pass==2){ printf("  pass 2: alive at 1 ply, no alive quiet in-family predecessor, no un-promotion/un-castling predecessor (candidates, 5-man un-captures checked separately): wtm=%lld btm=%lld total=%lld\n",dead2[0],dead2[1],dead2[0]+dead2[1]); if(dump2) fclose(dump2); }
    if(pass==1){
    if(dump) fclose(dump);
    printf("family K%cvK%c (white %c, black %c): static wtm=%lld btm=%lld total=%lld | no-1ply-predecessor wtm=%lld btm=%lld total=%lld\n",
        X,Y,X,Y,stat[0],stat[1],stat[0]+stat[1],dead[0],dead[1],dead[0]+dead[1]);
    fflush(stdout); }
    }
    return 0;
}
