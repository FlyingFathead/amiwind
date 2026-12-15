/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact_rules.c: the rules of dbg goto and dbg interact (aw_interact.h; DBG-INTERACT-ROUTES-73), no engine
 * dependencies (tests/aga_goto_test.c): the words, a reference in the id table, the point a target is faced at and the
 * view to it, the straight walk's verdict, and what a use changed. */
#include <math.h>
#include <string.h>
#include "aw_listbox.h"
#include "aw_interact.h"
/* mathlib.c's FPU-safe arc tangent: libm's atan2 reaches instructions a 68040 does not implement */
double Q_atan2(double y,double x);
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

/* ---- the words ---- */
static int lower(int c){return c>='A' && c<='Z'?c-'A'+'a':c;}
static int same_word(const char *a,const char *b){
    for(;*a && *b;a++,b++)if(lower((unsigned char)*a)!=lower((unsigned char)*b))return 0;
    return !*a && !*b;
}
static const char *const hows[AW_IX_HOWS]={"walk","run","tp","auto"};
const char *AW_InteractHowName(int how){return how>=0 && how<AW_IX_HOWS?hows[how]:"?";}
static int how_word(const char *w){
    int i;
    for(i=0;i<AW_IX_HOWS;i++)if(same_word(w,hows[i]))return i;
    return -1;
}
/* a number of at most DIGITS digits */
static int number_word(const char *w,int digits,unsigned long *n){
    unsigned long v=0;int i;
    if(!w || !w[0])return 0;
    for(i=0;w[i];i++){
        if(w[i]<'0' || w[i]>'9' || i>=digits)return 0;
        v=v*10+(unsigned long)(w[i]-'0');
    }
    *n=v;return 1;
}
int AW_InteractArgs(int argc,char **argv,aw_ix_args_t *out){
    int i=0,used=0,h,way;unsigned long n;
    if(!out)return 0;
    memset(out,0,sizeof(*out));
    out->how=AW_IX_WALK;
    if(argc<1 || !argv[0])return 0;
    if(argc==1 && same_word(argv[0],"stop")){out->verb=AW_IX_STOP;return 1;}
    if(argc==1 && same_word(argv[0],"status")){out->verb=AW_IX_STATUS;return 1;}
    out->verb=AW_IX_GO;
    if(same_word(argv[0],"ref")){
        /* a stable reference: master index x 2^20 + number, or the merged master's x 2^22 form: under 2^32 */
        if(argc<2 || !number_word(argv[1],10,&n) || !n || n>0xFFFFFFFFul)return 0;
        out->reference=n;i=2;
    }else{
        /* the id: its words up to the first number or way word (Morrowind ids hold spaces: caius cosades) */
        for(;i<argc && argv[i] && !number_word(argv[i],6,&n) && how_word(argv[i])<0 && !same_word(argv[i],"path");
            i++){
            int len=(int)strlen(argv[i]);
            if(!len)continue;
            if(used+(used?1:0)+len>=AW_IX_ID)return 0;
            if(used)out->id[used++]=' ';
            memcpy(out->id+used,argv[i],(size_t)len);used+=len;out->id[used]=0;
        }
        if(!used)return 0;
        if(i<argc && argv[i] && number_word(argv[i],6,&n)){
            if(n<1)return 0;
            out->copy=(long)n;i++;
        }
    }
    /* the way and path, each once, in either order */
    for(way=0;i<argc;i++){
        if(!argv[i])return 0;
        if(same_word(argv[i],"path")){
            if(out->path)return 0;
            out->path=1;continue;
        }
        if((h=how_word(argv[i]))<0 || way)return 0;   /* a second number, a word that is no way, a second way */
        out->how=h;way=1;
    }
    return !(out->path && out->how==AW_IX_TP);         /* a teleport walks no route */
}

/* ---- the reference ---- */
unsigned long AW_InteractRefOther(unsigned long r){
    if(r>=(1ul<<22) && r<(3ul<<22))return ((r>>22)<<20)|(r&0x3FFFFFul);
    if(r>=(1ul<<20) && r<(3ul<<20))return ((r>>20)<<22)|(r&0xFFFFFul);
    return r;
}
static unsigned long be32(const unsigned char *p){
    return (unsigned long)p[0]<<24|(unsigned long)p[1]<<16|(unsigned long)p[2]<<8|p[3];
}
long AW_InteractRefFind(FILE *f,long base,long size,unsigned long reference,char *id,long *first,long *count){
    unsigned char block[AW_IX_SCAN*AW_TPI_PLACE_ROW],r[AW_TPI_ID_ROW];long ids,places,maps,at,n=-1,i,k,lo,hi,mid;
    unsigned long from,many;
    if(id)id[0]=0;
    if(first)*first=0;
    if(count)*count=0;
    if(!reference || !AW_TpIdsOpen(f,base,size,&ids,&places,&maps))return -1;
    at=base+AW_TPI_HEADER+ids*(long)AW_TPI_ID_ROW+maps*(long)AW_TPI_MAP_ROW;
    if(fseek(f,at,SEEK_SET))return -1;
    for(i=0;i<places && n<0;i+=k){
        k=places-i<AW_IX_SCAN?(int)(places-i):AW_IX_SCAN;
        if(fread(block,AW_TPI_PLACE_ROW,(size_t)k,f)!=(size_t)k)return -1;
        for(mid=0;mid<k;mid++)if(be32(block+mid*AW_TPI_PLACE_ROW+16)==reference){n=i+mid;break;}
    }
    if(n<0)return -1;
    /* the id row that holds placement N: the rows' first placements rise with the rows (tools/tp_places_lut.py
     * encode_ids writes each id's placements together, in the ids' order) */
    lo=0;hi=ids-1;
    while(lo<=hi){
        mid=lo+(hi-lo)/2;
        if(fseek(f,base+AW_TPI_HEADER+mid*(long)AW_TPI_ID_ROW,SEEK_SET) || fread(r,1,AW_TPI_ID_ROW,f)!=AW_TPI_ID_ROW)
            return -1;
        from=be32(r+AW_TP_ID);many=be32(r+AW_TP_ID+4);
        if((unsigned long)n<from)hi=mid-1;
        else if((unsigned long)n>=from+many)lo=mid+1;
        else {
            if(id){memcpy(id,r,AW_TP_ID-1);id[AW_TP_ID-1]=0;}
            if(first)*first=(long)from;
            if(count)*count=(long)many;
            return n;
        }
    }
    return -1;
}

/* ---- facing it ---- */
void AW_InteractAimPoint(const float origin[3],float zmin,float zmax,int being,float out[3]){
    if(!(zmax-zmin>=1.0f)){zmin=0;zmax=AW_IX_STANDING;}
    out[0]=origin[0];out[1]=origin[1];
    out[2]=origin[2]+zmin+(zmax-zmin)*(being?AW_IX_FACE_SHARE:0.5f);
}
float AW_InteractView(const float eye[3],const float at[3],float *yaw,float *pitch){
    float dx=at[0]-eye[0],dy=at[1]-eye[1],dz=at[2]-eye[2],flat=(float)sqrt(dx*dx+dy*dy),y,p;
    if(flat>=0.01f){
        y=(float)(Q_atan2(dy,dx)*180/M_PI);
        if(y<0)y+=360;
        if(y>=360)y-=360;
        *yaw=y;
    }
    p=(float)(-Q_atan2(dz,flat)*180/M_PI);   /* down is +pitch */
    *pitch=p<-70?-70:p>80?80:p;
    return (float)sqrt(flat*flat+dz*dz);
}

/* ---- the straight walk ---- */
void AW_InteractWalkStart(aw_ix_walk_t *w,double now){
    w->started=w->best_at=now;w->best=0;w->judged=0;
}
int AW_InteractWalkJudge(aw_ix_walk_t *w,float distance,float stop,int clear,double now){
    if(distance<=stop && clear)return AW_IX_ARRIVED;
    if(!w->judged || distance<w->best-AW_IX_STALL_GAIN){w->best=distance;w->best_at=now;w->judged=1;}
    if(now-w->started>=AW_IX_WALK_SECONDS)return AW_IX_TOO_LONG;
    if(now-w->best_at>=AW_IX_STALL_SECONDS)return AW_IX_STALLED;
    return AW_IX_GOING;
}
/* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74 (aw_interact.h): the good places on the level lie between LEAST (nearer, the
 * view tilts past its limit) and MOST (further, the reach or the stop is passed) from the aim point */
int AW_InteractStand(float flat,float half,float dz,float reach,float stop){
    float room=reach-AW_IX_REACH_MARGIN,height=(float)fabs(dz),least,most,level;
    if(!(flat>=0))flat=0;
    if(!(half>=0))half=0;
    least=height/(dz<0?AW_IX_TILT_DOWN_TAN:AW_IX_TILT_UP_TAN);
    level=room>height?(float)sqrt(room*room-height*height):-1;
    most=level<0?-1:half+(level<stop?level:stop);
    if(flat<least)return most>=least?AW_IX_STAND_BACK:AW_IX_STAND_OUT;
    if(most<least || flat>most)return AW_IX_STAND_NEARER;
    return AW_IX_STAND_OK;
}
/* LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74 (aw_interact.h) */
static const char *const aim_try_names[AW_IX_AIM_TRIES]={"middle","side facing the eye","near corner","other near side",
                                                         "top"};
const char *AW_InteractAimTryName(int k){return k>=0 && k<AW_IX_AIM_TRIES?aim_try_names[k]:"middle";}
int AW_InteractAimTry(const float lo[3],const float hi[3],const float eye[3],int k,float out[3]){
    float mid[3],side[3],out_by[2],inset[3];int a,first;
    if(k<0 || k>=AW_IX_AIM_TRIES)return 0;
    for(a=0;a<3;a++){
        mid[a]=(lo[a]+hi[a])*.5f;
        inset[a]=(hi[a]-lo[a])*.5f;
        if(inset[a]>AW_IX_AIM_INSET)inset[a]=AW_IX_AIM_INSET;
        if(!(inset[a]>0))inset[a]=0;
        side[a]=eye[a]<mid[a]?lo[a]+inset[a]:hi[a]-inset[a];   /* the side toward the eye */
    }
    for(a=0;a<2;a++)out_by[a]=eye[a]<lo[a]?lo[a]-eye[a]:eye[a]>hi[a]?eye[a]-hi[a]:0;
    first=out_by[1]>out_by[0];                               /* 0: the x side faces the eye most, 1: the y side */
    out[0]=mid[0];out[1]=mid[1];out[2]=mid[2];
    if(k==1)out[first]=side[first];
    else if(k==2){out[0]=side[0];out[1]=side[1];}
    else if(k==3)out[!first]=side[!first];
    else if(k==4)out[2]=hi[2]-inset[2];
    return 1;
}

/* ---- what a use changed ---- */
int AW_InteractScreen(const char *name){
    if(!name)return AW_IX_SCREEN_OTHER;
    if(!strcmp(name,"game"))return AW_IX_SCREEN_GAME;
    if(!strcmp(name,"dialogue"))return AW_IX_SCREEN_DIALOGUE;
    if(!strcmp(name,"container"))return AW_IX_SCREEN_CONTAINER;
    if(!strcmp(name,"book"))return AW_IX_SCREEN_BOOK;
    if(!strcmp(name,"messagebox"))return AW_IX_SCREEN_MESSAGEBOX;
    return AW_IX_SCREEN_OTHER;
}
unsigned long AW_InteractHash(const char *text){
    unsigned long h=2166136261ul;
    for(;text && *text;text++){h^=(unsigned char)*text;h=(h*16777619ul)&0xFFFFFFFFul;}
    return h;
}
unsigned AW_InteractChanges(const aw_ix_seen_t *b,const aw_ix_seen_t *n){
    unsigned bits=0;
    if(!b || !n || n->loading)return 0;
    if(n->scene!=b->scene)bits|=AW_IX_DOOR_USED;
    if(n->screen!=b->screen){
        if(n->screen==AW_IX_SCREEN_DIALOGUE)bits|=AW_IX_DIALOGUE;
        if(n->screen==AW_IX_SCREEN_CONTAINER)bits|=AW_IX_CONTAINER;
        if(n->screen==AW_IX_SCREEN_BOOK)bits|=AW_IX_BOOK;
        if(n->screen==AW_IX_SCREEN_MESSAGEBOX)bits|=AW_IX_MESSAGE;
    }
    if((b->items>=0 && n->items>b->items) || (n->gone && !b->gone))bits|=AW_IX_ITEM;
    if(n->movers!=b->movers)bits|=AW_IX_LEVER;
    if(b->door>=0 && n->door>=0 && n->door!=b->door)bits|=n->door?AW_IX_OPENED:AW_IX_CLOSED;
    return bits;
}
static const char *const outcomes[AW_IX_OUTCOMES]={"door used","dialogue opened","container opened","book opened",
    "item taken","lever moved","door opened","door closed","message box"};
unsigned AW_InteractMain(unsigned bits){
    int k;
    for(k=0;k<AW_IX_OUTCOMES;k++)if(bits&(1u<<k))return 1u<<k;
    return 0;
}
const char *AW_InteractOutcome(unsigned bit){
    int k;
    for(k=0;k<AW_IX_OUTCOMES;k++)if(bit==1u<<k)return outcomes[k];
    return "nothing happened";
}
int AW_InteractFinal(unsigned bits){
    return (bits&(AW_IX_DOOR_USED|AW_IX_DIALOGUE|AW_IX_CONTAINER|AW_IX_BOOK|AW_IX_MESSAGE))!=0;
}
