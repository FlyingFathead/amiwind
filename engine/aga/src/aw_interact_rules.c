/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact_rules.c: the rules of dbg goto and dbg interact (aw_interact.h; DBG-INTERACT-ROUTES-73), no engine
 * dependencies (tests/aga_goto_test.c): the words, a reference in the id table, the point a target is faced at and the
 * view to it, the straight walk's verdict, the orbit round an object the focus does not reach from the face's spot
 * (DBG-INTERACT-PLACE-POINT-CROUCH-74: its rings, stands, strafe keys, crosshair positions and lines), and what a use
 * changed. */
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "aw_listbox.h"
#include "aw_interact.h"
#include "aw_aimpoint.h"   /* the one aim point (AIM-LEVEL-WALK-CENTRE-MASS-74) */
#include "aw_localroute.h" /* the step rule's kinds (AW_InteractGroundWords) */
/* mathlib.c's FPU-safe arc tangent: libm's atan2 reaches instructions a 68040 does not implement */
double Q_atan2(double y,double x);
/* ... and its sine and cosine of degrees (no libm trigonometry, the same reason) */
void Q_SinCosDeg(float degrees,float *s,float *c);
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

/* ---- the words ---- */
static int lower(int c){return c>='A' && c<='Z'?c-'A'+'a':c;}
static int same_word(const char *a,const char *b){
    for(;*a && *b;a++,b++)if(lower((unsigned char)*a)!=lower((unsigned char)*b))return 0;
    return !*a && !*b;
}
static const char *const hows[AW_IX_HOWS]={"walk","run","tp","auto","fly"};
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
/* GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: a point's coordinate as the debug HUD and the master write it: an optional sign,
 * at most 7 digits, an optional fraction of at most 3 (no libm: atof reaches the same instructions as atan2) */
static int coord_word(const char *w,float *v){
    int i=0,digits=0,frac=0,neg=0;double x=0,scale=1;
    if(!w)return 0;
    if(w[i]=='-' || w[i]=='+')neg=w[i++]=='-';
    for(;w[i]>='0' && w[i]<='9';i++){
        if(++digits>7)return 0;
        x=x*10+(w[i]-'0');
    }
    if(w[i]=='.')for(i++;w[i]>='0' && w[i]<='9';i++){
        if(++frac>3)return 0;
        scale/=10;x+=(w[i]-'0')*scale;
    }
    if(w[i] || !digits)return 0;
    *v=(float)(neg?-x:x);return 1;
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
    if(same_word(argv[0],"point")){
        /* GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: a place, X Y Z, no object */
        if(argc<4 || !coord_word(argv[1],&out->at[0]) || !coord_word(argv[2],&out->at[1]) ||
           !coord_word(argv[3],&out->at[2]))return 0;
        out->point=1;i=4;
    }else if(same_word(argv[0],"ref")){
        /* a stable reference: master index x 2^20 + number, or the merged master's x 2^22 form: under 2^32 */
        if(argc<2 || !number_word(argv[1],10,&n) || !n || n>0xFFFFFFFFul)return 0;
        out->reference=n;i=2;
    }else{
        /* the id: its words up to the first number or way word (Morrowind ids hold spaces: caius cosades) */
        for(;i<argc && argv[i] && !number_word(argv[i],6,&n) && how_word(argv[i])<0 && !same_word(argv[i],"path") &&
            !same_word(argv[i],"noorbit") && !same_word(argv[i],"jump") && !same_word(argv[i],"magic") &&
            !same_word(argv[i],"usable");i++){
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
    /* the way, path, noorbit, jump and magic, each once (magic NAME up to AW_OM_NAMES times), in any order */
    for(way=0;i<argc;i++){
        if(!argv[i])return 0;
        if(same_word(argv[i],"path")){
            if(out->path)return 0;
            out->path=1;continue;
        }
        if(same_word(argv[i],"noorbit")){
            if(out->noorbit)return 0;
            out->noorbit=1;continue;
        }
        /* DBG-USE-WHEN-FOCUS-75: the walk ends where the use key's focus is it (aw_interact.h AW_InteractUsableAsk) */
        if(same_word(argv[i],"usable")){
            if(out->usable)return 0;
            out->usable=1;continue;
        }
        /* DBG-INTERACT-FIND-LADDER-75: the jump is asked for, never assumed (it costs fatigue and trains Acrobatics) */
        if(same_word(argv[i],"jump")){
            if(out->jump)return 0;
            out->jump=1;continue;
        }
        /* DBG-INTERACT-FIND-LADDER-75: magic and its word: one policy, or names, never both (a name beside any or
         * active would say two things). A name too long to be kept whole is refused, never cut into another's */
        if(same_word(argv[i],"magic")){
            const char *w=i+1<argc && argv[i+1]?argv[i+1]:"";
            int any=same_word(w,"any"),active=same_word(w,"active");
            if(!w[0] || strlen(w)>=AW_OM_NAME)return 0;
            i++;
            if(any || active){
                if(out->magic_said)return 0;
                out->magic_said=1;out->magic.policy=any?AW_OM_ANY:AW_OM_ACTIVE;continue;
            }
            if(out->magic_said==1 || out->magic.n>=AW_OM_NAMES)return 0;
            out->magic_said=2;out->magic.policy=AW_OM_NAMED;strcpy(out->magic.name[out->magic.n++],w);
            continue;
        }
        if((h=how_word(argv[i]))<0 || way)return 0;   /* a second number, a word that is no way, a second way */
        out->how=h;way=1;
    }
    /* a teleport walks no route; a flight is in the air, the path grid on the ground (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75) */
    if(out->path && (out->how==AW_IX_TP || out->how==AW_IX_FLY))return 0;
    if(out->usable && (out->point || out->how==AW_IX_TP))return 0;   /* DBG-USE-WHEN-FOCUS-75: nothing to focus, no walk */
    /* a point is walked to: never a teleport (tp, auto's fallback), a flight or an orbit (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75) */
    if(out->point && (out->jump || out->magic_said))return 0;   /* DBG-INTERACT-FIND-LADDER-75: nothing at a point to
                                                                 * jump at, or to reach by magic */
    return !(out->point && (out->how==AW_IX_TP || out->how==AW_IX_AUTO || out->how==AW_IX_FLY || out->noorbit));
}

/* MSQ-ASSISTED-LANE-75 (aw_interact.h): the lanes. Why: the main quest's rungs are played honestly by the walker, and
 * where a walk stops (a leg blocked, a link of the path grid closed) every later rung goes unchecked until that walk is
 * fixed; the assisted lane checks them meanwhile, its teleports declared on each done line so that the quest ladder
 * holds those steps as interventions, never as a played pass. Its fallback is auto's own (the same lines, the same
 * dbg tp id), never a new shortcut; tp is the teleport already. A point, a flight and a STUCK walk: up to 30faf5331
 * (v0.0.75-dev12) they kept their honest end in the assisted lane too (a road point blocked, a flight stopped, a walk
 * found STUCK stopped the batch), so a rung after a road point or a flight stayed unchecked in the very pass meant to
 * reach it (the lane's limits read in its source and reported, no run in play); since then they fall back too, a
 * point by dbg tp X Y Z to its own numbers (it has no record), a flight by its record's dbg tp id, a STUCK walk by its
 * own way's teleport once. A point in a room's own units keeps its walk: dbg tp X Y Z takes the original's global
 * units only, and a new form of teleport would be a new shortcut. */
static const char *const lanes[AW_IX_LANES]={"honest","assisted"};
int AW_InteractLaneWord(const char *word){
    int i;
    if(!word)return -1;
    for(i=0;i<AW_IX_LANES;i++)if(same_word(word,lanes[i]))return i;
    return -1;
}
const char *AW_InteractLaneName(int lane){return lane>=0 && lane<AW_IX_LANES?lanes[lane]:"?";}
int AW_InteractSwitchWord(const char *word){
    static const char *const words[7]={"off","on","status","false","true","0","1"};static const signed char is[7]={0,1,2,0,1,0,1};
    int i;
    if(!word)return -1;
    for(i=0;i<7;i++)if(same_word(word,words[i]))return is[i];
    return -1;
}
int AW_InteractTeleportFallback(int how,int target,int lane){
    if(how==AW_IX_TP || target==AW_IX_TO_ROOM_POINT)return 0;
    if(lane!=AW_IX_LANE_ASSISTED)return how==AW_IX_AUTO && target==AW_IX_TO_RECORD;   /* honest: auto's alone */
    return how==AW_IX_WALK || how==AW_IX_RUN || how==AW_IX_AUTO || how==AW_IX_FLY;
}
/* a STUCK (dbg stucktest) is a failure of its own in the honest lane, auto's walk included; in the assisted lane the
 * run's teleport, once: a STUCK after it would only send him back where he stands */
int AW_InteractStuckFallback(int how,int target,int lane,int teleported){
    return lane==AW_IX_LANE_ASSISTED && !teleported && AW_InteractTeleportFallback(how,target,lane);
}

/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: dbg goto route [walk|run] [path] X Y Z [X Y Z ...] */
int AW_InteractRouteArgs(int argc,char **argv,aw_ix_route_t *out){
    int i=1,way=0,h,k;
    if(!out)return 0;
    memset(out,0,sizeof(*out));
    out->how=AW_IX_WALK;
    if(argc<1 || !argv || !argv[0] || !same_word(argv[0],"route"))return 0;
    /* the way and path, each once, before the numbers; only walk or run: a route is walked */
    for(;i<argc && argv[i];i++){
        if(same_word(argv[i],"path")){if(out->path)return 0;out->path=1;continue;}
        if((h=how_word(argv[i]))<0)break;
        if(way || (h!=AW_IX_WALK && h!=AW_IX_RUN))return 0;
        out->how=h;way=1;
    }
    if(i>=argc || (argc-i)%3 || (argc-i)/3>AW_IX_ROUTE_POINTS)return 0;
    for(k=0;i<argc;k++,i+=3)
        if(!coord_word(argv[i],&out->at[k][0]) || !coord_word(argv[i+1],&out->at[k][1]) ||
           !coord_word(argv[i+2],&out->at[k][2]))return 0;
    out->points=k;
    return 1;
}

/* DBG-READMAP-ROUTE-77: dbg goto waypoint FILE [walk|run] [path] [from N] [to M] [reverse] [resume] */
int AW_InteractWaypointArgs(int argc,char **argv,aw_ix_waypoint_t *out){
    int i,way=0,h;unsigned long n;
    if(!out)return 0;
    memset(out,0,sizeof(*out));
    out->how=AW_IX_WALK;
    if(argc<2 || !argv || !argv[0] || !argv[1] || !same_word(argv[0],"waypoint"))return 0;
    if(!argv[1][0] || strlen(argv[1])>=AW_IX_WAYPOINT_WORD || how_word(argv[1])>=0 || same_word(argv[1],"path") ||
       same_word(argv[1],"from") || same_word(argv[1],"to") || same_word(argv[1],"reverse") || same_word(argv[1],"resume") ||
       same_word(argv[1],"followground"))
        return 0;
    strcpy(out->file,argv[1]);
    for(i=2;i<argc;i++){
        if(!argv[i])return 0;
        if(same_word(argv[i],"path")){if(out->path)return 0;out->path=1;continue;}
        if(same_word(argv[i],"reverse")){if(out->reverse)return 0;out->reverse=1;continue;}
        if(same_word(argv[i],"resume")){if(out->resume || out->from)return 0;out->resume=1;continue;}
        if(same_word(argv[i],"followground")){   /* AWPOINT-FOLLOWGROUND-77 */
            if(out->ground || i+1>=argc || !argv[i+1])return 0;
            if(same_word(argv[i+1],"on"))out->ground=1;
            else if(same_word(argv[i+1],"off"))out->ground=2;
            else return 0;
            i++;continue;
        }
        if(same_word(argv[i],"from") || same_word(argv[i],"to")){
            int from=same_word(argv[i],"from");
            if(i+1>=argc || !number_word(argv[i+1],5,&n) || !n || (from?out->from:out->to) || (from && out->resume))return 0;
            if(from)out->from=(long)n;else out->to=(long)n;
            i++;continue;
        }
        if((h=how_word(argv[i]))<0 || way || (h!=AW_IX_WALK && h!=AW_IX_RUN))return 0;
        out->how=h;way=1;
    }
    return 1;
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
/* the one aim rule (aw_aimpoint_rules.c, AIM-LEVEL-WALK-CENTRE-MASS-74) with what a box tells */
void AW_InteractAimPoint(const float origin[3],float zmin,float zmax,int being,float out[3]){
    aw_aimpoint_in_t in;aw_aimpoint_t a;
    memset(&in,0,sizeof(in));
    in.kind=being==AW_AIMPOINT_PERSON || being==AW_AIMPOINT_CREATURE?being:AW_AIMPOINT_OBJECT;
    in.origin[0]=origin[0];in.origin[1]=origin[1];in.origin[2]=origin[2];in.zmin=zmin;in.zmax=zmax;
    AW_AimPointRule(&in,&a);
    out[0]=a.point[0];out[1]=a.point[1];out[2]=a.point[2];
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
    *pitch=p<-AW_IX_VIEW_UP?-AW_IX_VIEW_UP:p>AW_IX_VIEW_DOWN?AW_IX_VIEW_DOWN:p;   /* the player's own range */
    return (float)sqrt(flat*flat+dz*dz);
}

/* ---- the straight walk ---- */
void AW_InteractWalkStart(aw_ix_walk_t *w,double now){
    w->started=w->best_at=now;w->best=0;w->judged=0;
}
int AW_InteractJudge(aw_ix_walk_t *w,float distance,float stop,int clear,double now,double limit){
    if(distance<=stop && clear)return AW_IX_ARRIVED;
    if(!w->judged || distance<w->best-AW_IX_STALL_GAIN){w->best=distance;w->best_at=now;w->judged=1;}
    if(now-w->started>=limit)return AW_IX_TOO_LONG;
    if(now-w->best_at>=AW_IX_STALL_SECONDS)return AW_IX_STALLED;
    return AW_IX_GOING;
}
int AW_InteractWalkJudge(aw_ix_walk_t *w,float distance,float stop,int clear,double now){
    return AW_InteractJudge(w,distance,stop,clear,now,AW_IX_WALK_SECONDS);
}
/* GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75 (aw_interact.h) */
int AW_InteractPointJudge(aw_ix_walk_t *w,float flat,float reach,int long_walk,double now){
    return long_walk?AW_InteractLongWalkJudge(w,flat,reach,1,now):AW_InteractWalkJudge(w,flat,reach,1,now);
}

/* ---- the flight (LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75, aw_interact.h) ---- */
int AW_InteractFlyTilt(const float from[3],const float to[3]){
    float dx=to[0]-from[0],dy=to[1]-from[1],dz=to[2]-from[2],flat=(float)sqrt(dx*dx+dy*dy);
    if(flat<=AW_IX_FLY_PLUMB)return 1;   /* FLY-PLANNER-NO-SHAFT-CLIMB-75: plumb, flown at the view's limit round its line */
    if(dz>0)return dz<=flat*AW_IX_FLY_UP_TAN;
    return -dz<=flat*AW_IX_FLY_DOWN_TAN;
}
int AW_InteractFlyRoute(const float eye[3],const float aim[3],float stop,int k,float legs[AW_IX_FLY_LEGS][3]){
    /* the ways round the aim point in steps of 45 degrees from the way back to the player: 0, +1, -1, +2, ... 4; their
     * cosines and sines (no trigonometry call: mathlib.c's FPU-safe rule) */
    static const float turn_cos[AW_IX_FLY_TURNS]={1,.70710678f,.70710678f,0,0,-.70710678f,-.70710678f,-1};
    static const float turn_sin[AW_IX_FLY_TURNS]={0,.70710678f,-.70710678f,1,-1,.70710678f,-.70710678f,0};
    static const float radius[AW_IX_FLY_RADII]={2,4,8};
    static const float rise[AW_IX_FLY_RISES]={1,2,4};
    float ux,uy,len,r,c,s,st;int t,i,h;
    if(k<0 || k>=AW_IX_FLY_ROUTES || !eye || !aim || !legs)return 0;
    if(k==0){legs[0][0]=aim[0];legs[0][1]=aim[1];legs[0][2]=aim[2];return 1;}
    st=stop>8?stop:8;
    if(k>=AW_IX_FLY_PLUMB_FIRST){
        /* FLY-PLANNER-NO-SHAFT-CLIMB-75: straight up (or down) first from the START to an eighth of a stop over the aim's
         * height, a quarter, a half, one stop over it (the lowest first: the hall at a shaft's top may be little higher
         * than the player, and a frame's flight past the point lifts the box), the aim's own height; then across */
        static const float plumb[AW_IX_FLY_PLUMBS]={.125f,.25f,.5f,1,0};
        h=k-AW_IX_FLY_PLUMB_FIRST;
        legs[0][0]=eye[0];legs[0][1]=eye[1];legs[0][2]=aim[2]+plumb[h]*st;
        legs[1][0]=aim[0];legs[1][1]=aim[1];legs[1][2]=aim[2];
        return 2;
    }
    if(k>=AW_IX_FLY_ACROSS){
        /* FLY-PLANNER-NO-RISE-OVER-RIM-75: rise first, by a point beside and over the START (the way toward the aim
         * first, then 45 degrees either side, round; 2, 4 and 8 stops out; 1, 2 and 4 stops up), then down to the aim */
        k-=AW_IX_FLY_ACROSS;
        t=k%AW_IX_FLY_TURNS;i=(k/AW_IX_FLY_TURNS)%AW_IX_FLY_RADII;h=k/(AW_IX_FLY_TURNS*AW_IX_FLY_RADII);
        ux=aim[0]-eye[0];uy=aim[1]-eye[1];len=(float)sqrt(ux*ux+uy*uy);
        if(len<0.01f){ux=1;uy=0;}else{ux/=len;uy/=len;}   /* right under or over it: east first */
        c=turn_cos[t];s=turn_sin[t];r=radius[i]*st;
        legs[0][0]=eye[0]+(ux*c-uy*s)*r;legs[0][1]=eye[1]+(ux*s+uy*c)*r;legs[0][2]=eye[2]+rise[h]*st;
        legs[1][0]=aim[0];legs[1][1]=aim[1];legs[1][2]=aim[2];
        return 2;
    }
    k--;
    t=k%AW_IX_FLY_TURNS;i=(k/AW_IX_FLY_TURNS)%AW_IX_FLY_RADII;h=k/(AW_IX_FLY_TURNS*AW_IX_FLY_RADII);
    ux=eye[0]-aim[0];uy=eye[1]-aim[1];len=(float)sqrt(ux*ux+uy*uy);
    if(len<0.01f){ux=1;uy=0;}else{ux/=len;uy/=len;}   /* right under or over it: east first */
    c=turn_cos[t];s=turn_sin[t];
    r=radius[i]*st;
    legs[0][0]=aim[0]+(ux*c-uy*s)*r;legs[0][1]=aim[1]+(ux*s+uy*c)*r;legs[0][2]=aim[2]+(h?st:0);
    legs[1][0]=aim[0];legs[1][1]=aim[1];legs[1][2]=aim[2];
    return 2;
}
int AW_InteractFlyRouteWords(const float legs[AW_IX_FLY_LEGS][3],int count,const float aim[3],char *out,int size){
    float dx,dy;int n;
    if(!out || size<1)return 0;
    if(count<2 || !legs || !aim)n=snprintf(out,(size_t)size,"straight");
    else{
        dx=legs[0][0]-aim[0];dy=legs[0][1]-aim[1];
        n=snprintf(out,(size_t)size,"up and across by local %ld %ld %ld, %ld from it, %ld above it",(long)legs[0][0],
                   (long)legs[0][1],(long)legs[0][2],(long)(sqrt(dx*dx+dy*dy)+.5),(long)(legs[0][2]-aim[2]));
    }
    return n<0?0:n>=size?size-1:n;
}
int AW_InteractFlyRouteWordsFrom(int k,const float eye[3],const float legs[AW_IX_FLY_LEGS][3],int count,
                                 const float aim[3],char *out,int size){
    float dx,dy;int n;
    if(k<AW_IX_FLY_ACROSS || count<2 || !eye || !legs)return AW_InteractFlyRouteWords(legs,count,aim,out,size);
    if(!out || size<1)return 0;
    if(k>=AW_IX_FLY_PLUMB_FIRST){
        dy=legs[0][2]-eye[2];
        n=snprintf(out,(size_t)size,"straight %s first to local %ld %ld %ld, %ld %s the start",dy<0?"down":"up",
                   (long)legs[0][0],(long)legs[0][1],(long)legs[0][2],(long)(fabs(dy)+.5),dy<0?"below":"above");
        return n<0?0:n>=size?size-1:n;
    }
    dx=legs[0][0]-eye[0];dy=legs[0][1]-eye[1];
    n=snprintf(out,(size_t)size,"rise first by local %ld %ld %ld, %ld out from the start, %ld above it",(long)legs[0][0],
               (long)legs[0][1],(long)legs[0][2],(long)(sqrt(dx*dx+dy*dy)+.5),(long)(legs[0][2]-eye[2]+.5));
    return n<0?0:n>=size?size-1:n;
}
float AW_InteractFlyLegReach(float speed,float frame){
    float step;
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75 (aw_interact.h): uncapped up to v0.0.75-dev12, a 1 s hitch at 200 units/s
     * counted a leg flown 400 short of its point; the frame counted at most AW_IX_FLY_REACH_FRAME_MAX (NaN too) */
    if(!(frame<=AW_IX_FLY_REACH_FRAME_MAX))frame=AW_IX_FLY_REACH_FRAME_MAX;
    if(!(frame>=0))frame=0;
    step=speed*frame*2;
    return step>AW_IX_FLY_REACH_MIN?step:AW_IX_FLY_REACH_MIN;
}
float AW_InteractFlySegmentNear(const float from[3],const float eye[3],const float to[3]){
    float d[3],w[3],len2,t=0,x,y,z;int k;
    for(k=0;k<3;k++){d[k]=eye[k]-from[k];w[k]=to[k]-from[k];}
    len2=d[0]*d[0]+d[1]*d[1]+d[2]*d[2];
    if(len2>0)t=(w[0]*d[0]+w[1]*d[1]+w[2]*d[2])/len2;
    if(t<0)t=0;
    if(t>1)t=1;
    x=from[0]+d[0]*t-to[0];y=from[1]+d[1]*t-to[1];z=from[2]+d[2]*t-to[2];
    return (float)sqrt(x*x+y*y+z*z);
}
int AW_InteractFlyLegFlown(int k,int leg,float from_z,const float eye[3],const float to[3],float reach){
    float dx,dy,dz;
    if(!eye || !to)return 0;
    dx=to[0]-eye[0];dy=to[1]-eye[1];dz=to[2]-eye[2];
    if(!(dx*dx+dy*dy+dz*dz<=reach*reach))return 0;
    if(k<AW_IX_FLY_PLUMB_FIRST || k>=AW_IX_FLY_ROUTES || leg!=0)return 1;
    return to[2]>=from_z?eye[2]>=to[2]:eye[2]<=to[2];   /* the climb at its height, the sink at its depth */
}
int AW_InteractFlyLegPassed(int k,int leg,float from_z,const float from[3],const float eye[3],const float to[3],
                            float reach){
    if(AW_InteractFlyLegFlown(k,leg,from_z,eye,to,reach))return 1;
    if(!from || !eye || !to)return 0;
    /* GOTO-POINT-COUNTED-WHILE-BLOCKED-75 (aw_interact.h): past it within a frame: its own segment, never a wider
     * window */
    if(!(AW_InteractFlySegmentNear(from,eye,to)<=AW_IX_FLY_REACH_MIN))return 0;
    if(k<AW_IX_FLY_PLUMB_FIRST || k>=AW_IX_FLY_ROUTES || leg!=0)return 1;
    return to[2]>=from_z?eye[2]>=to[2]:eye[2]<=to[2];
}
int AW_InteractLongWalkJudge(aw_ix_walk_t *w,float distance,float stop,int clear,double now){
    int verdict=AW_InteractWalkJudge(w,distance,stop,clear,now);
    if(verdict!=AW_IX_TOO_LONG)return verdict;
    if(now-w->best_at>=AW_IX_STALL_SECONDS)return AW_IX_STALLED;
    w->started=now;
    return AW_IX_GOING;
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (aw_interact.h): a target on another map of the open world is walked to by every
 * way but tp; a room's, or one the player would have to come out of a room for, only by the teleport auto declares */
int AW_InteractFarWay(int how,int exterior,int outdoors){
    if(how==AW_IX_TP)return AW_IX_FAR_TP;
    if(exterior && outdoors && (how==AW_IX_WALK || how==AW_IX_RUN || how==AW_IX_AUTO))return AW_IX_FAR_WALK;
    return how==AW_IX_AUTO?AW_IX_FAR_TP:AW_IX_FAR_FAIL;
}
int AW_InteractCrossVerdict(int outdoors,float moved){
    if(!outdoors)return AW_IX_CROSS_ROOM;
    if(!(moved>=0) || moved>AW_IX_CROSS_MOVED)return AW_IX_CROSS_AWAY;
    return AW_IX_CROSS_ON;
}
/* GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (aw_interact.h) */
int AW_InteractFarAtPoint(int spot,float flat,float reach,int counts){
    return spot && counts && reach>0 && flat>=0 && flat<=reach;
}
const char *AW_InteractGroundWords(int kind){
    switch(kind){
    case AW_LR_STEEP:return "a slope too steep to walk (its floor steeper than the walkable 46.4 degrees)";
    case AW_LR_RISE:return "a step too high (a rise past the step's 8.5 units and the walkable slope)";
    case AW_LR_DROP:return "a drop (no floor ahead within a step and the walkable slope)";
    case AW_LR_WATER:return "water ahead (the box's middle under its surface there)";
    case AW_LR_UNLOADED:return "the ground ahead, not loaded yet";
    default:return NULL;
    }
}
/* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74 (aw_interact.h): the good places on the level lie between LEAST (nearer, the
 * view tilts past its limit) and MOST (further, the reach or the stop is passed) from the aim point */
static void stand_band(float half,float dz,float reach,float stop,float *least,float *most){
    float room=reach-AW_IX_REACH_MARGIN,height=(float)fabs(dz),level;
    if(!(half>=0))half=0;
    *least=height/(dz<0?AW_IX_TILT_DOWN_TAN:AW_IX_TILT_UP_TAN);
    level=room>height?(float)sqrt(room*room-height*height):-1;
    *most=level<0?-1:half+(level<stop?level:stop);
}
int AW_InteractStand(float flat,float half,float dz,float reach,float stop){
    float least,most;
    if(!(flat>=0))flat=0;
    stand_band(half,dz,reach,stop,&least,&most);
    if(flat<least)return most>=least?AW_IX_STAND_BACK:AW_IX_STAND_OUT;
    if(most<least || flat>most)return AW_IX_STAND_NEARER;
    return AW_IX_STAND_OK;
}
int AW_InteractStandBand(float half,float dz,float reach,float stop,float *least,float *most){
    stand_band(half,dz,reach,stop,least,most);
    return *most>=*least;
}
/* OPENING-HATCH-OUT-OF-REACH-DEV1-76 (aw_interact.h) */
int AW_InteractGridToFloor(float half,float dz_here,float half_end,float dz_end,float reach,float stop){
    float least,most;
    if(AW_InteractStandBand(half,dz_here,reach,stop,&least,&most))return 0;   /* his floor can use it: weighed */
    return AW_InteractStandBand(half_end,dz_end,reach,stop,&least,&most);     /* only the grid's floor can */
}
static long whole(float v){return (long)(v<0?-v+.5f:v+.5f);}
int AW_InteractBandWords(float half,float dz,float reach,float stop,char *out,int size){
    float least,most,room=reach-AW_IX_REACH_MARGIN;int n;
    if(!out || size<=0)return 0;
    if(AW_InteractStandBand(half,dz,reach,stop,&least,&most))
        n=snprintf(out,(size_t)size,"the stand band on this floor: %ld to %ld from it on the level",whole(least),
                   whole(most));
    else if(!(room>(dz<0?-dz:dz)))
        n=snprintf(out,(size_t)size,"the stand band on this floor is empty: its aim point %ld %s the eye is past the "
                   "use reach %ld less its margin %ld",whole(dz),dz<0?"below":"above",whole(reach),
                   (long)AW_IX_REACH_MARGIN);
    else
        n=snprintf(out,(size_t)size,"the stand band on this floor is empty: the view tilts to its aim point %ld %s the "
                   "eye only from %ld away on the level (%d %s at most), and the use reach %ld less its margin %ld ends "
                   "at %ld",whole(dz),dz<0?"below":"above",whole(least),dz<0?AW_IX_TILT_DOWN:AW_IX_TILT_UP,
                   dz<0?"down":"up",whole(reach),(long)AW_IX_REACH_MARGIN,whole(most));
    return n<0?0:n>=size?size-1:n;
}
/* INTERACT-WAISTWORKS-DOOR-NO-WAY-76 (aw_interact.h). Not a number (DZ or REACH) is no reach: the stop */
float AW_InteractLocalReach(float dz,float reach,float stop){
    float room=reach-AW_IX_REACH_MARGIN,height=(float)fabs(dz),level;
    if(!(stop>0))stop=0;
    if(!(room>height))return stop;
    level=(float)sqrt(room*room-height*height);
    return level>stop?level:stop;
}
float AW_InteractLocalEnd(int walking,float away,float room,float stop){
    return walking && away<=room?stop:room;
}
/* GOTO-NO-DROP-TO-LOWER-FLOOR-76 (aw_interact.h) */
int AW_InteractDropWanted(float half,float dz_here,float reach,float stop){
    float least,most;
    return dz_here<0 && !AW_InteractStandBand(half,dz_here,reach,stop,&least,&most);
}
/* the most the aim point may lie below (DOWN) or above the eye with the band not empty, to a hundredth of a unit: the
 * band narrows as the height grows (the tilt's least grows, the reach's most shrinks), so one bisection finds it */
static float band_height(float half,float reach,float stop,int down){
    float lo=0,hi=reach-AW_IX_REACH_MARGIN,least,most;int i;
    if(!(hi>0))return -1;
    for(i=0;i<24;i++){
        float m=(lo+hi)*.5f;
        if(AW_InteractStandBand(half,down?-m:m,reach,stop,&least,&most))lo=m;else hi=m;
    }
    return lo;
}
int AW_InteractDropWindow(float half,float lo,float hi,float reach,float stop,float *eye_lo,float *eye_hi){
    float down=band_height(half,reach,stop,1),up=band_height(half,reach,stop,0);
    if(down<0 || up<0 || hi<lo){*eye_lo=1;*eye_hi=0;return 0;}
    *eye_lo=lo-up;*eye_hi=hi+down;
    return 1;
}
float AW_InteractDropMost(float (*loss)(void *ctx,float height),void *ctx,float health,float look){
    float lo=0,hi=look;int i;
    if(!(look>0) || !(health>=AW_IX_DROP_SPARE))return 0;
    if(!loss || health-loss(ctx,look)>=AW_IX_DROP_SPARE)return look;   /* no loss (god mode), or every fall survived */
    if(health-loss(ctx,0)<AW_IX_DROP_SPARE)return 0;
    for(i=0;i<24;i++){float m=(lo+hi)*.5f;if(health-loss(ctx,m)>=AW_IX_DROP_SPARE)lo=m;else hi=m;}
    return lo;
}
/* LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75 (aw_interact.h) */
float AW_InteractUseReach(int being,int door,float activate){
    return being?AW_IX_TALK_REACH:door?AW_IX_DOOR_REACH:activate;
}
/* DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75 (aw_interact.h) */
float AW_InteractReachNow(int being,int open_way,float own,float extra){
    return being || open_way || !(extra>0)?own:own+extra;
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (aw_interact.h). Unmeasured (below 0, or not a number) is never within the reach */
int AW_InteractRangeWords(int assisted,float distance,float reach,const char *what,unsigned long reference,char *out,
                          int size){
    int ok,n;
    if(!what || !*what)what="target";
    if(assisted){
        ok=1;
        if(!(distance>=0))n=snprintf(out,(size_t)size,"the assisted lane: no reach check (the %s %lu is not placed in "
                                     "this scene)",what,reference);
        else n=snprintf(out,(size_t)size,"the assisted lane: no reach check (the %s %lu is %.1f from the eye, the use "
                        "reach %.1f)",what,reference,distance,reach);
    }else if(!(distance>=0)){
        ok=0;n=snprintf(out,(size_t)size,"the %s %lu is not placed in this scene: no spot within the use reach %.1f of "
                        "it to use it from",what,reference,reach);
    }else if(!(distance<=reach)){
        ok=0;n=snprintf(out,(size_t)size,"the %s %lu is %.1f from the eye, past the use reach %.1f: walk to it first "
                        "(dbg goto ref %lu walk)",what,reference,distance,reach,reference);
    }else{
        ok=1;n=snprintf(out,(size_t)size,"the %s %lu is %.1f from the eye, within the use reach %.1f",what,reference,
                        distance,reach);
    }
    if(n<0 && size>0)out[0]=0;
    return ok;
}
/* INTERACT-WALK-BLOCKED-BY-WANDERER-75 (v0.0.76): who holds the link a blocked walk could not pass (aw_interact.h) */
int AW_InteractHeldWords(const char *who,int creature,unsigned long reference,const float at[3],int waits,char *out,
                         int size){
    char ref[32],place[64];int n;
    if(!out || size<=0)return 0;
    if(!who || !*who)who="someone";
    if(reference)snprintf(ref,sizeof(ref),"reference %lu",reference);
    else snprintf(ref,sizeof(ref),"no reference");
    if(at)snprintf(place,sizeof(place),"standing at local %ld %ld %ld",(long)at[0],(long)at[1],(long)at[2]);
    else snprintf(place,sizeof(place),"standing at a place not measured");
    n=snprintf(out,(size_t)size,"held by %s is not fighting and stays in the way: %s (%s), %s, still there after %d "
               "wait%s; the walk does not pass there",creature?"a creature that":"a person who",who,ref,place,waits,
               waits==1?"":"s");
    if(n<0){out[0]=0;return 0;}
    return n<size?n:size-1;
}
int AW_InteractStallUse(int verdict,float distance,float reach,int focus){
    return verdict==AW_IX_STALLED && focus && distance>=0 && distance<=reach;
}
/* DBG-USE-WHEN-FOCUS-75 (aw_interact.h) */
int AW_InteractUsableAsk(float distance,float reach,unsigned long frame,unsigned long last){
    if(!(distance>=0) || !(distance<=reach))return 0;   /* unmeasured or beyond the reach: no focus asked */
    return !last || frame<last || frame-last>=AW_IX_USABLE_FRAMES;
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (aw_interact.h) */
int AW_InteractPlanGoal(int door_box,const float placed[3],const float lo[3],const float hi[3],float goal[3]){
    float at[3];
    if(!door_box || !lo || !hi || hi[0]<lo[0] || hi[1]<lo[1] || hi[2]<lo[2]){
        if(goal!=placed){goal[0]=placed[0];goal[1]=placed[1];goal[2]=placed[2];}
        return 0;
    }
    at[0]=(lo[0]+hi[0])*.5f;at[1]=(lo[1]+hi[1])*.5f;at[2]=lo[2];
    goal[0]=at[0];goal[1]=at[1];goal[2]=at[2];
    return 1;
}
/* INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75 (aw_interact.h) */
int AW_InteractLineBlocks(float short_by,float allow,int own){return short_by>allow && !own;}
int AW_InteractDoorFront(const float lo[3],const float hi[3],const float from[3],float at[3]){
    float half[2],mid[2],side,out;int n,a;   /* N: the axis the face looks along, A: the axis along the face */
    if(!lo || !hi || !from || !at || !(hi[0]>=lo[0]) || !(hi[1]>=lo[1]))return 0;
    half[0]=(hi[0]-lo[0])*.5f;half[1]=(hi[1]-lo[1])*.5f;
    mid[0]=lo[0]+half[0];mid[1]=lo[1]+half[1];
    if(half[0]>=half[1]*AW_IX_FRONT_RATIO){n=1;a=0;}        /* thin across y: the face looks along y */
    else if(half[1]>=half[0]*AW_IX_FRONT_RATIO){n=0;a=1;}   /* thin across x */
    else return 0;                                           /* near square: no face */
    if(!(half[a]>AW_IX_FRONT_INSET))return 0;                /* too narrow for a face */
    if(fabs(from[a]-mid[a])<=half[a]-AW_IX_FRONT_INSET)return 0;   /* in front of it already */
    side=from[n]>=mid[n]?1.f:-1.f;
    out=(float)fabs(from[n]-mid[n])+AW_IX_FRONT_BACK;
    if(out<AW_IX_FRONT_MIN)out=AW_IX_FRONT_MIN;
    if(out>AW_IX_FRONT_MAX)out=AW_IX_FRONT_MAX;
    at[a]=mid[a];at[n]=mid[n]+side*out;at[2]=from[2];
    return 1;
}
int AW_InteractFrontReached(const float lo[3],const float hi[3],const float from[3],const float at[3]){
    float spot[3],x,y;
    if(!lo || !hi || !from || !at)return 1;   /* nothing to walk to: on to the door */
    x=at[0]-from[0];y=at[1]-from[1];
    if(x*x+y*y<=AW_IX_FRONT_REACH*AW_IX_FRONT_REACH)return 1;
    return !AW_InteractDoorFront(lo,hi,from,spot);   /* in front of the face (or it has none): there */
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

/* ---- the orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74, aw_interact.h) ---- */
/* V turned DEGREES round the vertical (+ counterclockwise seen from above), into OUT: in turns of at most ten degrees,
 * each by its sine and cosine's series (no sine call: mathlib.c's FPU-safe trig only; under 1e-7 off at ten degrees) */
static void turn(const float v[2],float degrees,float out[2]){
    float x=v[0],y=v[1],a,c,s,nx;int n,i;
    n=(int)(fabs(degrees)/10.0f)+1;
    a=(float)(degrees/n*M_PI/180);
    c=1-a*a/2+a*a*a*a/24;s=a-a*a*a/6+a*a*a*a*a/120;
    for(i=0;i<n;i++){nx=x*c-y*s;y=x*s+y*c;x=nx;}
    out[0]=x;out[1]=y;
}
static float flat_length(const float v[2]){return (float)sqrt(v[0]*v[0]+v[1]*v[1]);}
/* the way from CENTRE to P on the level, of length one (east when P is on it) */
static void way_out(const float centre[2],const float p[2],float out[2]){
    float d;
    out[0]=p[0]-centre[0];out[1]=p[1]-centre[1];d=flat_length(out);
    if(d<1e-3f){out[0]=1;out[1]=0;return;}
    out[0]/=d;out[1]/=d;
}
static int apart(const float *radius,int n,float r){
    int i;
    for(i=0;i<n;i++)if(fabs(radius[i]-r)<AW_IX_ORBIT_RING_APART)return 0;
    return 1;
}
int AW_InteractOrbitRings(float flat,float least,float most,float nearest,float radius[AW_IX_ORBIT_RINGS]){
    float low=least>nearest?least:nearest,r;int n=0;
    if(!(most>=low))return 0;
    radius[n++]=flat<low?low:flat>most?most:flat;
    r=most-2;
    if(r>=low && apart(radius,n,r))radius[n++]=r;
    r=low+2;
    if(n<AW_IX_ORBIT_RINGS && r<=most && apart(radius,n,r))radius[n++]=r;
    return n;
}
void AW_InteractOrbitStart(aw_ix_orbit_t *o,const float centre[2],const float from[2],const float *radius,int rings,
                           int side){
    int i;
    memset(o,0,sizeof(*o));
    o->centre[0]=centre[0];o->centre[1]=centre[1];
    way_out(centre,from,o->u0);
    o->rings=rings<0?0:rings>AW_IX_ORBIT_RINGS?AW_IX_ORBIT_RINGS:rings;
    for(i=0;i<o->rings;i++)o->radius[i]=radius[i];
    o->side=side<0?-1:1;
    if(!o->rings)o->phase=4;
}
#define BLOCKED(o,s) ((o)->blocked[(s)>0?0:1])
static int reached_that_way(const aw_ix_orbit_t *o,int s){return s>0?o->hi:-o->lo;}
int AW_InteractOrbitNext(aw_ix_orbit_t *o,int *step){
    int whole=AW_IX_ORBIT_STANDS,covered=o->hi-o->lo+1;
    if(o->phase==0){*step=o->target=0;return 1;}
    if(o->phase==1){
        if(!BLOCKED(o,o->side) && covered<whole){*step=o->target=o->side;return 1;}
        o->phase=2;
    }
    if(o->phase==2){
        if(!BLOCKED(o,-o->side) && covered<whole){*step=o->target=-o->side*(reached_that_way(o,-o->side)+1);return 1;}
        o->phase=3;
    }
    if(o->phase==3){
        if(!BLOCKED(o,o->side) && covered<whole){*step=o->target=o->side*(reached_that_way(o,o->side)+1);return 1;}
        o->phase=4;
    }
    return 0;
}
void AW_InteractOrbitMoved(aw_ix_orbit_t *o,int reached){
    if(reached){
        if(o->target>o->hi)o->hi=o->target;
        if(o->target<o->lo)o->lo=o->target;
        o->stands++;
    }else if(!o->target){o->phase=4;return;}     /* the ring's start not reached: the ring is given up */
    else BLOCKED(o,o->target)=1;
    if(o->phase==0)o->phase=1;
    else if(o->phase==1)o->phase=2;
}
int AW_InteractOrbitNextRing(aw_ix_orbit_t *o,const float from[2]){
    if(o->ring+1>=o->rings){o->phase=4;return 0;}
    o->ring++;
    way_out(o->centre,from,o->u0);
    o->phase=0;o->lo=o->hi=0;o->blocked[0]=o->blocked[1]=0;o->target=0;
    return 1;
}
void AW_InteractOrbitStandAt(const aw_ix_orbit_t *o,int step,float out[2]){
    float way[2],r=o->radius[o->ring<o->rings?o->ring:0];
    turn(o->u0,(float)(step*AW_IX_ORBIT_STEP),way);
    out[0]=o->centre[0]+r*way[0];out[1]=o->centre[1]+r*way[1];
}
int AW_InteractOrbitFirstSide(float right_short,float left_short){return left_short<right_short?-1:1;}
float AW_InteractTurned(const float centre[2],const float from[2],const float to[2]){
    float a[2],b[2];
    way_out(centre,from,a);way_out(centre,to,b);
    return (float)(Q_atan2(a[0]*b[1]-a[1]*b[0],a[0]*b[0]+a[1]*b[1])*180/M_PI);
}
float AW_InteractOrbitKeys(const float centre[2],float radius,const float pos[2],const float facing[2],float left,
                           float *forward,float *side){
    float way[2],carrot[2],stand[2],m[2],f[2],d[2],len,chord,scale,out,on;
    way_out(centre,pos,way);
    d[0]=pos[0]-centre[0];d[1]=pos[1]-centre[1];out=flat_length(d);
    on=(float)fabs(left)<AW_IX_ORBIT_CARROT?left:left<0?-AW_IX_ORBIT_CARROT:AW_IX_ORBIT_CARROT;
    turn(way,on,carrot);carrot[0]=centre[0]+radius*carrot[0];carrot[1]=centre[1]+radius*carrot[1];
    turn(way,left,stand);stand[0]=centre[0]+radius*stand[0];stand[1]=centre[1]+radius*stand[1];
    m[0]=carrot[0]-pos[0];m[1]=carrot[1]-pos[1];len=flat_length(m);
    d[0]=stand[0]-pos[0];d[1]=stand[1]-pos[1];chord=flat_length(d);
    f[0]=facing[0];f[1]=facing[1];
    if(flat_length(f)<1e-6f || len<1e-3f){*forward=*side=0;}
    else{
        float fl=flat_length(f);f[0]/=fl;f[1]/=fl;
        scale=chord>=8?1:chord/8;
        if(scale<.25f)scale=.25f;
        *forward=(m[0]*f[0]+m[1]*f[1])/len*scale;
        *side=(m[0]*f[1]-m[1]*f[0])/len*scale;              /* the right: (f.y, -f.x) */
    }
    return (float)(radius*fabs(left)*M_PI/180+fabs(out-radius));
}
static const char *const sweep_names[AW_IX_SWEEP]={"its middle","the side facing the eye","the near corner",
    "the other near side","its top","a little above its middle","a little below its middle",
    "a little left of its middle","a little right of its middle"};
const char *AW_InteractSweepName(int k){return k>=0 && k<AW_IX_SWEEP?sweep_names[k]:"its middle";}
int AW_InteractSweepPoint(const float lo[3],const float hi[3],const float eye[3],int k,float out[3]){
    float mid[3],v[3],r[3],up[3],fl,len,off,keep_side,keep_up;int a,sized,dir;
    if(k<0 || k>=AW_IX_SWEEP)return 0;
    sized=0;
    for(a=0;a<3;a++){mid[a]=(lo[a]+hi[a])*.5f;if(hi[a]-lo[a]>.01f)sized=1;}
    if(k==0 || (sized && k<=4)){
        if(k==0){out[0]=mid[0];out[1]=mid[1];out[2]=mid[2];return 1;}
        return AW_InteractAimTry(lo,hi,eye,k,out);
    }
    for(a=0;a<3;a++)v[a]=mid[a]-eye[a];
    fl=(float)sqrt(v[0]*v[0]+v[1]*v[1]);len=(float)sqrt(fl*fl+v[2]*v[2]);
    if(fl>1e-3f){r[0]=v[1]/fl;r[1]=-v[0]/fl;}else{r[0]=1;r[1]=0;}   /* the view's right on the level */
    r[2]=0;
    if(len>1e-3f){up[0]=(r[1]*v[2])/len;up[1]=(-r[0]*v[2])/len;up[2]=(r[0]*v[1]-r[1]*v[0])/len;}   /* r x v */
    else{up[0]=up[1]=0;up[2]=1;}
    off=len*AW_IX_SWEEP_TAN;
    dir=sized?k-5:(k-1)%4;
    if(!sized && k>=5)off*=2;
    if(sized){
        /* kept within the box: at most 0.45 of its size that way */
        keep_side=.45f*(float)(fabs(r[0])*(hi[0]-lo[0])+fabs(r[1])*(hi[1]-lo[1]));
        keep_up=.45f*(float)(fabs(up[0])*(hi[0]-lo[0])+fabs(up[1])*(hi[1]-lo[1])+fabs(up[2])*(hi[2]-lo[2]));
        if(dir<2 && off>keep_up)off=keep_up;
        if(dir>=2 && off>keep_side)off=keep_side;
    }
    for(a=0;a<3;a++){
        if(dir==0)out[a]=mid[a]+off*up[a];
        else if(dir==1)out[a]=mid[a]-off*up[a];
        else if(dir==2)out[a]=mid[a]-off*r[a];
        else out[a]=mid[a]+off*r[a];
    }
    return 1;
}
int AW_InteractCrouchHelps(float aim_z,float eye_z){return aim_z<eye_z;}
int AW_InteractViewWords(float yaw,float pitch,char *out,int size){
    static const char *const compass[8]={"N","NE","E","SE","S","SW","W","NW"};
    long heading=(long)(90-yaw);
    while(heading<0)heading+=360;
    while(heading>=360)heading-=360;
    return snprintf(out,(size_t)size,"%s %03ld P:%ld",compass[((heading+22)/45)&7],heading,(long)pitch);
}
int AW_InteractTryWords(const aw_ix_try_t *t,char *out,int size){
    char round[64],view[24];long deg=(long)t->step*AW_IX_ORBIT_STEP;
    if(!t->step)snprintf(round,sizeof(round),"where the ring starts");
    else snprintf(round,sizeof(round),"%ld degrees to the %s of where the ring starts",deg<0?-deg:deg,
                  deg<0?"left":"right");
    AW_InteractViewWords(t->yaw,t->pitch,view,(int)sizeof(view));
    return snprintf(out,(size_t)size,"orbit stand %d of ring %d (%s, %ld from its middle), %s, %s%s, facing %s: the focus "
                    "is %s",t->stand,t->ring,round,(long)(t->radius+.5f),t->crouched?"crouched":"standing",
                    t->position<0?"strafing, the crosshair on ":"the crosshair on ",
                    AW_InteractSweepName(t->position<0?0:t->position),view,t->focus?t->focus:"unknown");
}

/* ---- what a use changed ---- */
int AW_InteractScreen(const char *name){
    if(!name)return AW_IX_SCREEN_OTHER;
    if(!strcmp(name,"game"))return AW_IX_SCREEN_GAME;
    if(!strcmp(name,"dialogue"))return AW_IX_SCREEN_DIALOGUE;
    if(!strcmp(name,"container"))return AW_IX_SCREEN_CONTAINER;
    if(!strcmp(name,"book"))return AW_IX_SCREEN_BOOK;
    if(!strcmp(name,"messagebox"))return AW_IX_SCREEN_MESSAGEBOX;
    if(!strcmp(name,"rest"))return AW_IX_SCREEN_REST;   /* round 4: a bed's rest window */
    return AW_IX_SCREEN_OTHER;
}
/* OPENING-PLAYED-FROM-RESTART-75: the walk holds for a script's message box only (aw_interact.h) */
int AW_InteractBoxHold(int walking,int screen,int same_scene,int alive){
    return walking && screen==AW_IX_SCREEN_MESSAGEBOX && same_scene && alive;
}
/* PLAYTHROUGH-HEALTH-CHECK-REST-77 (aw_interact.h): an attacker the walk stops for and fights back */
int AW_InteractFightBackDue(int walking,int same_scene,int alive,int keys,float distance,int pure_water,int in_water,
                            int kept){
    if(!walking || !same_scene || !alive || !keys || kept)return 0;
    if(!(distance>=0 && distance<=AW_IX_FIGHT_RANGE))return 0;
    return !pure_water || in_water;
}
/* PLAYTHROUGH-HEALTH-CHECK-REST-77 round 2 (aw_interact.h): the recovery not under way: the hold ends, never with him
 * hurt after a recovery that was refused, given up or had healed him (hurt again since). FIGHTING releases him hurt, the
 * one deliberate exception (aw_interact.h round 3), and only where every fighter at him is a kept one (round 4): at the
 * fight back's end, whose fighters still at him are kept then (aw_interact.c fb_fight_over; one more than the list
 * holds ends the walk, WHY KEPT), or in REST with fighting_kept (the REST branch holds for any other fight); round 5:
 * a way about to set out goes on in a fight only with fighting_kept too (the OFF branch fights back or holds for any
 * other) */
static int fb_settled(const aw_ix_fb_view_t *v,int *why){
    if(v->recovery==AW_IX_RECOVERY_BLOCKED && v->injured){*why=AW_IX_FB_WHY_BLOCKED;return AW_IX_FB_STOP;}
    if(v->recovery==AW_IX_RECOVERY_HEALED && v->injured){*why=AW_IX_FB_WHY_HURT;return AW_IX_FB_STOP;}
    return AW_IX_FB_RELEASE;   /* healed, recovered by his own means, no recovery (dbg autorest off), or the kept fight */
}
int AW_InteractFightBackStep(const aw_ix_fb_view_t *v,int *why){
    int w=AW_IX_FB_WHY_NONE,act;
    if(v->hold==AW_IX_FB_FIGHT && v->fight_running)act=AW_IX_FB_FIGHTING;   /* the fight's keys */
    else if(v->hold!=AW_IX_FB_OFF && v->dead){act=AW_IX_FB_STOP;w=AW_IX_FB_WHY_DIED;}
    else if(v->hold!=AW_IX_FB_FIGHT && v->attacker && !v->dead)act=AW_IX_FB_START_FIGHT;   /* walking or resting */
    else if(v->hold==AW_IX_FB_OFF){
        act=AW_IX_FB_WALK;
        if(v->dead){}
        else if(v->travels && v->recovery==AW_IX_RECOVERY_BLOCKED && v->injured){
            act=AW_IX_FB_STOP;w=AW_IX_FB_WHY_BLOCKED;   /* no leg sets out hurt after a recovery that cannot heal */
        }else if(v->failed && v->injured){   /* round 3: given up on by a walk: never held for again, never set out on */
            if(v->travels){act=AW_IX_FB_STOP;w=AW_IX_FB_WHY_FAILED;}   /* a use where he stands goes on */
        }else if((v->walking || v->sets_out) && v->recovery==AW_IX_RECOVERY_PENDING && (v->new_request || v->injured))
            act=AW_IX_FB_START_REST;   /* a rest owed for a fight the walk did not fight back (kept, or before it); round
                                        * 4: a way about to set out, the teleport and the flight too: held for, never
                                        * sent before it settles (aw_interact.c fb_sets_out); a flight in the air
                                        * goes on (the rest is asked on the ground) */
        else if(v->sets_out && v->recovery==AW_IX_RECOVERY_FIGHTING && !v->fighting_kept &&
                (v->new_request || v->injured))
            act=AW_IX_FB_START_REST;   /* round 5: a way about to set out with a fight on that is not the kept fighters'
                                        * alone and no attacker to fight back now (one is: START_FIGHT above): held
                                        * for as the rest is (the REST branch: AW_IX_REST_WAIT at most), never sent
                                        * into it; every fighter at him kept: it goes, the one exception */
    }else if(v->hold==AW_IX_FB_FIGHT)   /* the fight back is over: the recovery under way is held for */
        act=v->recovery==AW_IX_RECOVERY_PENDING?AW_IX_FB_START_REST:fb_settled(v,&w);
    else if(v->box){   /* REST: the level-up box after the rest, held for as a message box, then the walk ends */
        if(v->box_held<AW_IX_BOX_WAIT)act=AW_IX_FB_HOLD;
        else{act=AW_IX_FB_STOP;w=AW_IX_FB_WHY_BOX;}
    }
    /* REST: held while it comes and passes, AW_IX_REST_WAIT at most; round 4: so is a fight on that is not the kept
     * fighters' alone (one the hold cannot fight back now: a window over the game, the run not walking) */
    else if(v->recovery==AW_IX_RECOVERY_PENDING || (v->recovery==AW_IX_RECOVERY_FIGHTING && !v->fighting_kept)){
        if(v->held<AW_IX_REST_WAIT)act=AW_IX_FB_HOLD;
        else if(v->injured){act=AW_IX_FB_STOP;w=AW_IX_FB_WHY_EXPIRED;}
        else act=AW_IX_FB_RELEASE;   /* not hurt: the rest left for magicka alone never holds the walk past it */
    }
    else act=fb_settled(v,&w);
    if(why)*why=w;
    return act;
}
int AW_InteractFightBackMoves(int act){return act==AW_IX_FB_WALK || act==AW_IX_FB_FIGHTING;}
/* PLAYTHROUGH-HEALTH-CHECK-REST-77 round 3 (aw_interact.h): the kept fighters */
int AW_InteractFightKept(const aw_ix_kept_t *k,unsigned long r){
    int i;
    if(!k)return 0;
    if(!r)return k->unnamed;
    for(i=0;i<k->n && i<AW_IX_FIGHT_KEPT;i++)if(k->kept[i]==r)return 1;
    return 0;
}
int AW_InteractFightKeep(aw_ix_kept_t *k,unsigned long r){
    if(!k)return 0;
    if(AW_InteractFightKept(k,r))return 1;
    if(!r){k->unnamed=1;return 1;}
    if(k->n<0 || k->n>=AW_IX_FIGHT_KEPT)return 0;   /* full: the walk ends with R named, never fights R again and again */
    k->kept[k->n++]=r;
    return 1;
}
int AW_InteractNextLeg(int points,int point,int more,const char *outcome){
    return points && (point<points || more) && outcome && !strcmp(outcome,"reached");
}
unsigned long AW_InteractHash(const char *text){
    unsigned long h=2166136261ul;
    for(;text && *text;text++){h^=(unsigned char)*text;h=(h*16777619ul)&0xFFFFFFFFul;}
    return h;
}
int AW_InteractLeaf(float amount,int dir){
    return dir || (amount>90-AW_IX_WAYDOOR_OPEN && amount<AW_IX_WAYDOOR_OPEN)?AW_IX_LEAF_PART:
           amount>=AW_IX_WAYDOOR_OPEN?AW_IX_LEAF_OPEN:AW_IX_LEAF_SHUT;
}
/* the leaf rests at another end than it stood, or than the part way it was used at */
static int leaf_moved(const aw_ix_seen_t *b,const aw_ix_seen_t *n){
    return b->door!=AW_IX_LEAF_NONE && (n->door==AW_IX_LEAF_SHUT || n->door==AW_IX_LEAF_OPEN) && n->door!=b->door;
}
unsigned AW_InteractChanges(const aw_ix_seen_t *b,const aw_ix_seen_t *n){
    unsigned bits=0;
    if(!b || !n || n->loading)return 0;
    /* INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75: another scene, or the same one loaded again since the use (a load
     * door whose destination is in its own map: the St. Olms Haunted Manor's door 182002, map voi010) */
    if(n->scene!=b->scene || n->loaded)bits|=AW_IX_DOOR_USED;
    if(n->screen!=b->screen){
        if(n->screen==AW_IX_SCREEN_DIALOGUE)bits|=AW_IX_DIALOGUE;
        if(n->screen==AW_IX_SCREEN_CONTAINER)bits|=AW_IX_CONTAINER;
        if(n->screen==AW_IX_SCREEN_BOOK)bits|=AW_IX_BOOK;
        if(n->screen==AW_IX_SCREEN_MESSAGEBOX)bits|=AW_IX_MESSAGE;
        if(n->screen==AW_IX_SCREEN_REST)bits|=AW_IX_REST;
    }
    /* DBG-INTERACT-FIND-LADDER-75: the gym's box opens with no strip; its count of opens tells it */
    if(b->gym && n->gym && n->gym_opens!=b->gym_opens)bits|=AW_IX_CONTAINER;
    if((b->items>=0 && n->items>b->items) || (n->gone && !b->gone))bits|=AW_IX_ITEM;
    if(n->movers!=b->movers)bits|=AW_IX_LEVER;
    if(leaf_moved(b,n))bits|=n->door==AW_IX_LEAF_OPEN?AW_IX_OPENED:AW_IX_CLOSED;
    /* DBG-INTERACT-NOTICE-READS-NOTHING-74: a notice line shown since, a magic effect new on the player */
    if(n->notices!=b->notices)bits|=AW_IX_NOTICE;
    if(AW_InteractNewEffects(b,n,NULL,0))bits|=AW_IX_EFFECT;
    return bits;
}
/* DBG-INTERACT-SECOND-SAME-EFFECT-NOT-NEW-75: each entry of BEFORE stands for one entry of NOW only. What went wrong: up
 * to 67789ef (v0.0.75-dev12) every entry of NOW was looked for in the whole of BEFORE, so two entries could both be the
 * same old one, and a second potion of a kind read as no new effect while the first had as much time left as it (the
 * outside review's case, one healing effect to two; read in the source and run natively, tests/aga_goto_test.c
 * same_effect_checks, not seen in a run). The use then ended "nothing happened". From the least time left up, each entry
 * of NOW takes the unpaired old one with the least time that is enough: the most pairs there can be, and what is left
 * over, the new ones, are those with the most time left, as a dose just taken has. Two passes over at most AW_IX_FX
 * entries each, 2 x AW_IX_FX bytes of the stack while it runs, nothing kept */
int AW_InteractNewEffects(const aw_ix_seen_t *b,const aw_ix_seen_t *n,int *which,int max){
    unsigned char old[AW_IX_FX],now[AW_IX_FX];   /* paired (1); of NOW also: new (2) */
    int i,j,at,best,found=0,nb,nn;
    if(!b || !n)return 0;
    nb=b->fx_count<0?0:b->fx_count>AW_IX_FX?AW_IX_FX:b->fx_count;
    nn=n->fx_count<0?0:n->fx_count>AW_IX_FX?AW_IX_FX:n->fx_count;
    memset(old,0,sizeof(old));memset(now,0,sizeof(now));
    for(;;){
        const aw_ix_fx_t *e;
        for(i=0,at=-1;i<nn;i++)if(!now[i] && (at<0 || n->fx[i].left<n->fx[at].left))at=i;
        if(at<0)break;
        e=&n->fx[at];
        for(j=0,best=-1;j<nb;j++){
            const aw_ix_fx_t *o=&b->fx[j];
            if(!old[j] && o->effect==e->effect && o->arg==e->arg && o->source==e->source &&
               ((o->left<0 && e->left<0) || (o->left>=0 && e->left>=0 && o->left>=e->left)) &&
               (best<0 || o->left<b->fx[best].left))best=j;
        }
        if(best>=0)old[best]=1;
        now[at]=best>=0?1:2;
    }
    for(i=0;i<nn;i++){
        if(now[i]!=2)continue;
        if(which && found<max)which[found]=i;
        found++;
    }
    return found;
}
int AW_InteractEffectWords(int effect,const char *name,const char *arg,float magnitude,float left,char *out,int size){
    char base[40];int n,cut;long whole=(long)(magnitude+.5f),seconds=left>0?(long)(left+.5f):0;
    if(!out || size<1)return 0;
    if(name && *name){
        snprintf(base,sizeof(base),"%s",name);
        n=(int)strlen(base);cut=n;
        /* the record's word for what it names gives way to the name itself (aw_spelllist_rules.c effect_name) */
        if(arg && *arg){
            if(n>10 && !strcmp(base+n-10," Attribute"))cut=n-10;
            else if(n>6 && !strcmp(base+n-6," Skill"))cut=n-6;
            base[cut]=0;
        }
    }else snprintf(base,sizeof(base),"effect %d",effect);
    /* its magnitude in whole points (none below one: Water Breathing, a cure), then its time: no float formatting
     * (the engine's FPU-safe rule, ENGINE-FPU-UNIMPL-31) */
    if(whole>=1){
        if(left<0)snprintf(out,(size_t)size,"%s%s%s %ld, constant",base,arg && *arg?" ":"",arg && *arg?arg:"",whole);
        else snprintf(out,(size_t)size,"%s%s%s %ld for %ld s",base,arg && *arg?" ":"",arg && *arg?arg:"",whole,seconds);
    }else if(left<0)snprintf(out,(size_t)size,"%s%s%s, constant",base,arg && *arg?" ":"",arg && *arg?arg:"");
    else snprintf(out,(size_t)size,"%s%s%s for %ld s",base,arg && *arg?" ":"",arg && *arg?arg:"",seconds);
    return (int)strlen(out);
}
int AW_InteractNoticeWords(const char *text,char *out,int size){
    int i=0,k=0,limit;
    if(!out || size<1)return 0;
    limit=size-1<AW_IX_NOTICE_TEXT?size-1:AW_IX_NOTICE_TEXT;
    if(!text)text="";
    while(text[i]==' ' || text[i]=='\n' || text[i]=='\r')i++;
    for(;text[i] && k<limit;i++){
        char c=text[i];
        if(c=='\n' || c=='\r' || c=='\t')c=' ';
        if(c==' ' && k>0 && out[k-1]==' ')continue;   /* "\n\n" between paragraphs: one space */
        out[k++]=c;
    }
    while(k>0 && out[k-1]==' ')k--;
    while(text[i]==' ' || text[i]=='\n' || text[i]=='\r' || text[i]=='\t')i++;
    if(text[i] && limit>=3){   /* longer: cut, the last three places "..." */
        k=limit-3<k?limit-3:k;
        while(k>0 && out[k-1]==' ')k--;
        out[k++]='.';out[k++]='.';out[k++]='.';
    }
    out[k]=0;
    return k;
}
static const char *const outcomes[AW_IX_OUTCOMES]={"door used","dialogue opened","container opened","book opened",
    "item taken","lever moved","door opened","door closed","message box","rest window opened",
    "notice","magic effect on the player"};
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
    return (bits&(AW_IX_DOOR_USED|AW_IX_DIALOGUE|AW_IX_CONTAINER|AW_IX_BOOK|AW_IX_MESSAGE|AW_IX_REST))!=0;
}
double AW_InteractWatchStep(double seconds){
    return seconds>AW_IX_FRAME_CAP?AW_IX_FRAME_CAP:seconds>0?seconds:0;
}
/* DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75 (aw_interact.h): a being a script moved is sought where its row puts it */
int AW_InteractMovedTarget(int being,int moved,long room,long here,int alive){
    if(!being || !moved)return AW_IX_MOVED_NO;
    if(room!=here)return AW_IX_MOVED_AWAY;
    return alive?AW_IX_MOVED_HERE:AW_IX_MOVED_GONE;
}
/* ---- a hinged door in the walk's way (DBG-GOTO-HINGED-DOOR-NAMED-MAP-74, aw_interact.h) ---- */
int AW_InteractDoorFirst(float door_at,float trace_at){return door_at<=trace_at+AW_IX_WAYDOOR_FIRST;}
int AW_InteractDoorNext(float amount,int dir,int passes,int trapped,int uses){
    if(dir>0)return AW_IX_WAYDOOR_WAIT;
    if(!dir && amount>=AW_IX_WAYDOOR_OPEN)return AW_IX_WAYDOOR_PASS;
    if(uses>=AW_IX_WAYDOOR_USES)return AW_IX_WAYDOOR_TRIED;
    if(!passes)return AW_IX_WAYDOOR_LOCKED;
    if(trapped)return AW_IX_WAYDOOR_TRAPPED;
    return AW_IX_WAYDOOR_USE;
}
int AW_InteractDoorAim(int k,float *turn,float *tilt){
    static const signed char aims[AW_IX_WAYDOOR_AIMS][2]={{0,0},{15,0},{-15,0},{0,10},{30,0},{-30,0},{15,10},
                                                          {-15,10},{0,-10},{45,0},{-45,0},{0,20}};
    if(k<0 || k>=AW_IX_WAYDOOR_AIMS)return 0;
    *turn=aims[k][0];*tilt=aims[k][1];
    return 1;
}
/* OPENING-PLAYED-FROM-RESTART-75 (aw_interact.h) */
int AW_InteractHingedTries(int door,int measured,int hinged){
    return door && !measured && hinged?AW_IX_WAYDOOR_AIMS:0;
}
int AW_InteractHingedAim(int k,const float eye[3],const float placed[3],float at[3]){
    float turn,tilt,dx=placed[0]-eye[0],dy=placed[1]-eye[1],flat=(float)sqrt(dx*dx+dy*dy),yaw,s,c,ts,tc;
    if(!AW_InteractDoorAim(k,&turn,&tilt))return 0;
    yaw=flat>=0.01f?(float)(Q_atan2(dy,dx)*180/M_PI):0;
    if(flat<AW_IX_HINGED_NEAR)flat=AW_IX_HINGED_NEAR;
    Q_SinCosDeg(yaw+turn,&s,&c);Q_SinCosDeg(tilt,&ts,&tc);
    at[0]=eye[0]+c*flat;at[1]=eye[1]+s*flat;
    at[2]=eye[2]-(tc>0.01f?ts/tc:0)*flat;                  /* tilt + down: the view's own pitch */
    return 1;
}
int AW_InteractDoorWords(const aw_ix_door_t *d,char *out,int size){
    char pose[48],lock[160];int n;
    if(size<=0)return 0;
    if(d->dir)snprintf(pose,sizeof(pose),"%s, %d of 90 degrees open",d->dir>0?"opening":"closing",(int)d->amount);
    else if(d->amount>=AW_IX_WAYDOOR_OPEN)snprintf(pose,sizeof(pose),"open");
    else if(d->amount>0)snprintf(pose,sizeof(pose),"%d of 90 degrees open",(int)d->amount);
    else snprintf(pose,sizeof(pose),"shut");
    if(!d->locked)snprintf(lock,sizeof(lock),"not locked");
    else if(d->story_lock)snprintf(lock,sizeof(lock),"locked by the story");
    else if(d->key && d->key[0])snprintf(lock,sizeof(lock),"locked: lock %d, its key %.64s, %s",d->level,d->key,
                                         d->key_carried?"carried":"not carried");
    else snprintf(lock,sizeof(lock),"locked: lock %d, no key",d->level);
    n=snprintf(out,(size_t)size,"the hinged door %s (reference %lu), %s, %s%s%s",d->name && d->name[0]?d->name:"Door",
               d->reference,pose,lock,d->trap && d->trap[0]?", trapped: ":"",d->trap && d->trap[0]?d->trap:"");
    return n<0?0:n>=size?size-1:n;
}

/* ---- the find ladder (DBG-INTERACT-FIND-LADDER-75, aw_interact.h) ---- */
/* TEXT appended to OUT (SIZE bytes, OUT always ended), as far as it fits */
static void put(char *out,int size,const char *fmt,...){
    va_list ap;size_t at=strlen(out);
    if(size<=0 || at+1>=(size_t)size)return;
    va_start(ap,fmt);vsnprintf(out+at,(size_t)size-at,fmt,ap);va_end(ap);
}
static long units(float v){return (long)(v<0?-v+.5f:v+.5f);}
int AW_InteractTiltOk(float pitch){return pitch>=-AW_IX_VIEW_UP && pitch<=AW_IX_VIEW_DOWN;}
int AW_InteractHeightWords(float dz,float distance,float reach,int tilt_ok,const char *blocker,float short_by,char *out,
                           int size){
    int clear=!blocker || !blocker[0];
    if(!out || size<=0)return 0;
    out[0]=0;
    if(dz>AW_IX_LEVEL)put(out,size,"its aim point %ld above the eye",units(dz));
    else if(dz<-AW_IX_LEVEL)put(out,size,"its aim point %ld below the eye",units(dz));
    else if(units(dz))put(out,size,"its aim point level with the eye (%ld %s it, level within %ld)",units(dz),
                          dz<0?"below":"above",(long)AW_IX_LEVEL);
    else put(out,size,"its aim point level with the eye (level within %ld)",(long)AW_IX_LEVEL);
    /* in reach as the face judges it (aw_interact.c face_frame: out of reach only past the reach) */
    if(distance<=reach)put(out,size,", %ld from the eye, within the use reach %ld",units(distance),units(reach));
    else put(out,size,", %ld from the eye, beyond the use reach %ld by %ld",units(distance),units(reach),
             units(distance-reach));
    if(tilt_ok && clear){
        put(out,size,"; in view (the view tilts to it within its range, the line from the eye is clear)");
        return (int)strlen(out);
    }
    put(out,size,"; not in view (");
    if(!tilt_ok)put(out,size,"the view would tilt past its range, %d up and %d down",AW_IX_VIEW_UP,AW_IX_VIEW_DOWN);
    if(!clear)put(out,size,"%sthe line from the eye meets %s %ld short of it",tilt_ok?"":"; ",blocker,units(short_by));
    put(out,size,")");
    return (int)strlen(out);
}
int AW_InteractLadderWords(const aw_ix_ladder_t *l,char *out,int size){
    const char *why;
    if(!out || size<=0)return 0;
    out[0]=0;
    if(!l)return 0;
    why=l->orbit_why && l->orbit_why[0]?l->orbit_why:NULL;
    /* DBG-INTERACT-FIND-LADDER-75, dbg npcaim: a being's own words (aw_interact.h) */
    if(l->being==AW_AIMPOINT_PERSON && l->heights>1)
        put(out,size,"the crosshair on %d heights of its body (%.2f, %.2f, %.2f and %.2f of its height)",l->heights,
            (double)AW_AimPointShare(0),(double)AW_AimPointShare(1),(double)AW_AimPointShare(2),(double)AW_AimPointShare(3));
    else if(l->being==AW_AIMPOINT_PERSON)
        put(out,size,"the crosshair on its one aim point, %.2f of its height%s",(double)AW_AimPointShare(0),
            l->heights_off?" (dbg npcaim off)":"");
    else if(l->being)put(out,size,"the crosshair on the middle of its drawn body");
    else if(!l->measured)put(out,size,"the crosshair on its placed point (no box of it measured)");
    else put(out,size,"the crosshair on %d point%s over its box",l->aims>1?l->aims:1,l->aims>1?"s":"");
    if(l->hinges>0)put(out,size,"; %d crosshair position%s on the door",l->hinges,l->hinges==1?"":"s");
    put(out,size,"%s",l->tilt_past?"; the view to it tilted past its range where the walk ended":
                                   "; the view tilted to it within its range");
    put(out,size,"%s",l->backed?"; a step back taken":l->tilt_past?"; no step back":"; no step back needed");
    if(l->stall)put(out,size,"; the use key's focus asked where the walk stopped short");
    switch(l->orbit){
    case AW_IX_LADDER_ORBIT_RAN:
        put(out,size,"; the orbit: %d ring%s, %d stand%s, %d crosshair position%s, standing%s",l->rings,
            l->rings==1?"":"s",l->stands,l->stands==1?"":"s",l->positions,l->positions==1?"":"s",
            l->crouched?" and crouched":"");
        if(why)put(out,size," (%s)",why);
        break;
    case AW_IX_LADDER_ORBIT_BEING:put(out,size,"; no orbit (not for a person or creature)");break;
    case AW_IX_LADDER_ORBIT_DOOR:put(out,size,"; no orbit (not for a door)");break;
    case AW_IX_LADDER_ORBIT_NOORBIT:put(out,size,"; no orbit (the word noorbit)");break;
    case AW_IX_LADDER_ORBIT_HELD:put(out,size,"; no orbit (the use key's focus cannot hold it here)");break;
    default:put(out,size,"; the orbit could not begin%s%s%s",why?" (":"",why?why:"",why?")":"");break;
    }
    /* a person's or a door's half round (an object: its orbit above) */
    switch(l->side_why){
    case AW_IX_SIDE_RUN:
        put(out,size,"; the half round: %d stand%s to the right and %d to the left, %d degrees apart, %d crosshair "
            "position%s",l->side_right,l->side_right==1?"":"s",l->side_left,AW_IX_ORBIT_STEP,l->side_positions,
            l->side_positions==1?"":"s");break;
    case AW_IX_SIDE_SPOT:put(out,size,"; no half round (the word noorbit)");break;
    case AW_IX_SIDE_FAR:put(out,size,"; no half round (past the use reach, which it does not bring nearer)");break;
    case AW_IX_SIDE_OVER:put(out,size,"; no half round (it is right above or below)");break;
    default:break;
    }
    /* the jump: what it did, or why none was made (a reader never takes its absence for a try) */
    if(l->jumps>0)
        put(out,size,"; the jump: %d tr%s, the feet %ld up at most, fatigue %ld -> %ld of %ld, the focus never it",
            l->jumps,l->jumps==1?"y":"ies",units(l->rise),units(l->fatigue_before),units(l->fatigue_after),
            units(l->fatigue_max));
    else{
        char why_not[96];
        AW_InteractJumpWords(l->jump_why,l->headroom,why_not,(int)sizeof(why_not));
        put(out,size,"; no jump (%s)",why_not);
    }
    AW_InteractMagicWords(l->magic,l->magics,out+strlen(out),size-(int)strlen(out));
    return (int)strlen(out);
}
/* DBG-INTERACT-FIND-LADDER-75, the player's own magic (aw_interact.h) */
int AW_InteractMagicNext(const aw_ix_magic_t *m){
#define MG_LEFT(k) (!(m->tried&(1u<<(k))))
    int above;
    if(!m)return AW_IX_MAGIC_NONE;
    above=m->dz>AW_IX_LEVEL;
    if(MG_LEFT(AW_IX_MAGIC_TELEKINESIS) && !m->being && !m->open_way && m->clear && m->distance>m->reach)
        return AW_IX_MAGIC_TELEKINESIS;
    if(MG_LEFT(AW_IX_MAGIC_LEVITATE) && ((above && !m->clear) || ((above || m->blocked) && m->distance>m->reach)))
        return AW_IX_MAGIC_LEVITATE;
    if(MG_LEFT(AW_IX_MAGIC_FEATHER) && m->jump && above && m->jump_why==AW_IX_JUMP_CANNOT)return AW_IX_MAGIC_FEATHER;
    if(MG_LEFT(AW_IX_MAGIC_JUMP) && m->jump && above && m->jump_why==AW_IX_JUMP_SPENT)return AW_IX_MAGIC_JUMP;
#undef MG_LEFT
    return AW_IX_MAGIC_NONE;
}
int AW_InteractMagicEffect(int magic){
    static const signed char effects[AW_IX_MAGICS]={-1,59,10,8,9};   /* aw_effects.h, aw_activate.h */
    return magic>AW_IX_MAGIC_NONE && magic<AW_IX_MAGICS?effects[magic]:-1;
}
const char *AW_InteractMagicName(int magic){
    static const char *const names[AW_IX_MAGICS]={"none","Telekinesis","Levitate","Feather","Jump"};
    return names[magic>AW_IX_MAGIC_NONE && magic<AW_IX_MAGICS?magic:AW_IX_MAGIC_NONE];
}
float AW_InteractMagicNeed(int magic,float distance,float own){
    float foot=22.0f*0.25f,feet;   /* aw_activate.h AW_TELEKINESIS_UNITS_PER_FOOT and AW_TELEKINESIS_MAP_SCALE */
    if(magic!=AW_IX_MAGIC_TELEKINESIS || distance<=own)return 0;
    feet=(distance-own)/foot;
    return feet>(float)(long)feet?(float)((long)feet+1):feet;
}
int AW_InteractMagicWords(const char *policy,const signed char *state,char *out,int size){
    static const char *const how[AW_IX_MGS]={"","does not run on him","nothing of it he may use","used, it never took",
                                             "ran, the focus never it","ran, its flight stopped"};
    int k,n=0;
    if(!out || size<=0)return 0;
    out[0]=0;
    for(k=1;state && k<AW_IX_MAGICS;k++){
        if(state[k]<=AW_IX_MG_NONE || state[k]>=AW_IX_MGS)continue;
        if(!n++)put(out,size,"; the player's own magic (%s)",policy?policy:"active");
        put(out,size,"%s %s: %s",n==1?":":",",AW_InteractMagicName(k),how[(int)state[k]]);
    }
    if(!n)put(out,size,"; the player's own magic: none of it serves here");
    return (int)strlen(out);
}
/* DBG-INTERACT-FIND-LADDER-75, the half round: right first (one order, so a run is the same every time), each side from
 * the spot outward, so a wall on one side costs that side only */
int AW_InteractSideStand(int k){
    if(k<0 || k>=2*AW_IX_SIDE_STEPS)return 0;
    return (k>=AW_IX_SIDE_STEPS?-1:1)*(k%AW_IX_SIDE_STEPS+1);
}
int AW_InteractSideVerdict(int beside,int noorbit,float distance,float reach,float flat){
    if(!beside)return AW_IX_SIDE_ORBIT;
    if(noorbit)return AW_IX_SIDE_SPOT;
    if(distance>reach)return AW_IX_SIDE_FAR;
    if(flat<AW_IX_SIDE_LEAST)return AW_IX_SIDE_OVER;
    return AW_IX_SIDE_RUN;
}
int AW_InteractSideNext(int k,int blocked){
    if(k<0)return 0;
    if(blocked)return k<AW_IX_SIDE_STEPS?AW_IX_SIDE_STEPS:2*AW_IX_SIDE_STEPS;
    return k+1<2*AW_IX_SIDE_STEPS?k+1:2*AW_IX_SIDE_STEPS;
}
int AW_InteractJumpVerdict(int asked,int tries,float dz,int boosted,int on_ground,int crouched,float velocity,
                           float headroom){
    if(!asked)return AW_IX_JUMP_UNASKED;
    if(tries>=AW_IX_JUMP_TRIES)return AW_IX_JUMP_SPENT;
    if(dz<=AW_IX_LEVEL)return AW_IX_JUMP_NOT_ABOVE;
    if(boosted)return AW_IX_JUMP_BOOSTED;
    if(!on_ground)return AW_IX_JUMP_FOOTING;
    if(crouched)return AW_IX_JUMP_CROUCHED;
    if(velocity<=0)return AW_IX_JUMP_CANNOT;
    if(headroom<AW_IX_JUMP_ROOM)return AW_IX_JUMP_ROOMLESS;
    return AW_IX_JUMP_OK;
}
int AW_InteractJumpWords(int verdict,float headroom,char *out,int size){
    if(!out || size<=0)return 0;
    out[0]=0;
    switch(verdict){
    case AW_IX_JUMP_UNASKED:put(out,size,"the word jump not given");break;
    case AW_IX_JUMP_SPENT:put(out,size,"its %d tries made",AW_IX_JUMP_TRIES);break;
    case AW_IX_JUMP_NOT_ABOVE:put(out,size,"it is not above the eye");break;
    case AW_IX_JUMP_BOOSTED:put(out,size,"superspeed, noclip or a hold is on the player: such a jump is no player's");break;
    case AW_IX_JUMP_FOOTING:put(out,size,"the player is not standing on the ground");break;
    case AW_IX_JUMP_CROUCHED:put(out,size,"the player is crouched");break;
    case AW_IX_JUMP_CANNOT:put(out,size,"the game's jump is 0 now: the load over its limit");break;
    case AW_IX_JUMP_ROOMLESS:put(out,size,"no room above the head: %ld clear, %ld needed",units(headroom),
                                 (long)AW_IX_JUMP_ROOM);break;
    default:put(out,size,"not judged");break;
    }
    return (int)strlen(out);
}
int AW_InteractJumpTryWords(int k,int tries,float rise,float before,float after,float max,const char *focus,int left,
                            char *out,int size){
    if(!out || size<=0)return 0;
    out[0]=0;
    put(out,size,"jump %d of %d: ",k,tries);
    if(!left)put(out,size,"the feet never left the ground in %.1f s",AW_IX_JUMP_TAKEOFF);
    else put(out,size,"the feet %ld up at the top",units(rise));
    put(out,size,", fatigue %ld -> %ld of %ld, the focus %s: %s",units(before),units(after),units(max),
        left?"at the top":"there",focus && focus[0]?focus:"nothing");
    return (int)strlen(out);
}
/* the proof (DBG-INTERACT-FIND-LADDER-75; aw_interact.h "the proof"): what was seen of the target itself, by its kind;
 * a window, a load or a count that could be another's is never taken for it */
const char *AW_InteractProofWord(int proof){
    static const char *const words[AW_IX_PROOFS]={"never READY","READY, not used","USED, not verified","VERIFIED"};
    return proof>=0 && proof<AW_IX_PROOFS?words[proof]:words[0];
}
static int proof_window(const aw_ix_seen_t *b,const aw_ix_seen_t *n){
    if(n->screen==b->screen)return 0;
    return n->screen==AW_IX_SCREEN_DIALOGUE || n->screen==AW_IX_SCREEN_CONTAINER || n->screen==AW_IX_SCREEN_BOOK?n->screen:0;
}
static const char *proof_whose(int whose){
    return whose==AW_IX_WHOSE_OTHER?"is another's, not its own":"does not tell whose it is";
}
/* the gym's box: the counts' own steps since the use, exactly one each (DBG-INTERACT-FIND-LADDER-75) */
static int proof_gym(const aw_ix_seen_t *b,const aw_ix_seen_t *n,char *why,int size){
    long opens,tokens,carried;
    if(!n->gym){snprintf(why,(size_t)size,"the gym visit it was used in is over");return AW_IX_PROOF_USED;}
    opens=(long)(n->gym_opens-b->gym_opens);tokens=(long)(n->gym_tokens-b->gym_tokens);
    carried=n->gym_carried-b->gym_carried;
    if(opens==1 && tokens==1 && carried==1){
        snprintf(why,(size_t)size,"its opens (%lu), its tokens (%lu) and the tokens carried (%ld) are each up by one",
                 n->gym_opens,n->gym_tokens,n->gym_carried);
        return AW_IX_PROOF_VERIFIED;
    }
    snprintf(why,(size_t)size,"its opens are up by %ld, its tokens by %ld and the tokens carried by %ld: one each is "
             "its result",opens,tokens,carried);
    return AW_IX_PROOF_USED;
}
int AW_InteractProof(int kind,const aw_ix_seen_t *b,const aw_ix_seen_t *n,char *why,int size){
    int window;const char *name;
    if(!why || size<1)return AW_IX_PROOF_USED;
    why[0]=0;
    if(!b || !n)return AW_IX_PROOF_USED;
    if(b->gym)return proof_gym(b,n,why,size);
    window=proof_window(b,n);
    name=window==AW_IX_SCREEN_DIALOGUE?"the dialogue window":window==AW_IX_SCREEN_BOOK?"the reader":"the strip";
    switch(kind){
    case AW_TPI_PERSON:case AW_TPI_CREATURE:case AW_TPI_CONTAINER:
        if(kind==AW_TPI_CONTAINER?window==AW_IX_SCREEN_CONTAINER:window && window!=AW_IX_SCREEN_BOOK){
            if(n->whose==AW_IX_WHOSE_IT){
                snprintf(why,(size_t)size,"%s is its own",window==AW_IX_SCREEN_CONTAINER?"the strip of things open":name);
                return AW_IX_PROOF_VERIFIED;
            }
            snprintf(why,(size_t)size,"%s that opened %s",name,proof_whose(n->whose));
        }else snprintf(why,(size_t)size,"%s",kind==AW_TPI_CONTAINER?"no strip of its things opened":
                       "no dialogue window and no strip of its things opened");
        return AW_IX_PROOF_USED;
    case AW_TPI_ITEM:case AW_TPI_LIGHT:
        if(window==AW_IX_SCREEN_BOOK && n->whose==AW_IX_WHOSE_IT){
            snprintf(why,(size_t)size,"the reader has this very placement open");return AW_IX_PROOF_VERIFIED;
        }
        if(n->gone && !b->gone && b->items>=0 && n->items>b->items){
            snprintf(why,(size_t)size,"its placement is gone and %ld carried, was %ld",n->items,b->items);
            return AW_IX_PROOF_VERIFIED;
        }
        if(n->gone && !b->gone)snprintf(why,(size_t)size,"its placement is gone, but the count carried is not up (%ld, was %ld)",
                                        n->items,b->items);
        else if(b->items>=0 && n->items>b->items)
            snprintf(why,(size_t)size,"%ld carried, was %ld, but its placement is still there",n->items,b->items);
        else if(window==AW_IX_SCREEN_BOOK)snprintf(why,(size_t)size,"the reader that opened %s",proof_whose(n->whose));
        else snprintf(why,(size_t)size,"it was neither taken nor opened to read");
        return AW_IX_PROOF_USED;
    case AW_TPI_DOOR:
        /* a load first: after one, the other place has no row of a hinged door to ask */
        if(n->scene!=b->scene || n->loaded){
            if(n->by_it){snprintf(why,(size_t)size,"the load was its own");return AW_IX_PROOF_VERIFIED;}
            snprintf(why,(size_t)size,"a load came, but not by this door");return AW_IX_PROOF_USED;
        }
        if(leaf_moved(b,n)){
            snprintf(why,(size_t)size,"it stands %s now, was %s",n->door==AW_IX_LEAF_OPEN?"open":"closed",
                     b->door==AW_IX_LEAF_PART?"part way":b->door==AW_IX_LEAF_OPEN?"open":"closed");
            return AW_IX_PROOF_VERIFIED;
        }
        if(n->door==AW_IX_LEAF_PART){
            snprintf(why,(size_t)size,"its leaf is at %d of 90 degrees%s, not at rest open or shut",n->degrees,
                     n->held?", held against the player":"");
            return AW_IX_PROOF_USED;
        }
        snprintf(why,(size_t)size,"it did not move and no load came");
        return AW_IX_PROOF_USED;
    default:
        snprintf(why,(size_t)size,"nothing of its own to expect from this kind: the done line says what changed");
        return AW_IX_PROOF_USED;
    }
}
int AW_InteractWrongWindow(int kind,const aw_ix_seen_t *b,const aw_ix_seen_t *n){
    int window;
    if(!b || !n || n->whose!=AW_IX_WHOSE_OTHER)return 0;
    window=proof_window(b,n);
    if(kind==AW_TPI_PERSON || kind==AW_TPI_CREATURE)return window==AW_IX_SCREEN_DIALOGUE || window==AW_IX_SCREEN_CONTAINER;
    return kind==AW_TPI_CONTAINER && window==AW_IX_SCREEN_CONTAINER;
}
int AW_InteractViaDoor(const char *via,unsigned long *reference){
    unsigned long r=0;const char *c;
    if(!via || strncmp(via,"door ",5) || via[5]<'0' || via[5]>'9')return 0;
    for(c=via+5;*c>='0' && *c<='9';c++)r=r*10+(unsigned long)(*c-'0');
    if(*c || !r)return 0;
    if(reference)*reference=r;
    return 1;
}
int AW_InteractCoins(const char *id){
    static const char *const tail[4]={"005","010","025","100"};static const char head[]="gold_";int i;
    if(!id)return 0;
    for(i=0;i<5;i++)if((id[i]>='A' && id[i]<='Z'?id[i]-'A'+'a':id[i])!=head[i])return 0;
    for(i=0;i<4;i++)if(!strcmp(id+5,tail[i]))return 1;
    return 0;
}
int AW_InteractSendVerdict(int same_scene,int game_keys,int focus_is_it){
    if(!same_scene)return AW_IX_SEND_SCENE;
    if(!game_keys)return AW_IX_SEND_KEYS;
    if(!focus_is_it)return AW_IX_SEND_FOCUS;
    return AW_IX_SEND_OK;
}
const char *AW_InteractSendWords(int verdict){
    switch(verdict){
    case AW_IX_SEND_OK:return "the use key's command ran with the focus on it";
    case AW_IX_SEND_SCENE:return "the scene changed before the use key's command ran (a load, or the gym visit ended)";
    case AW_IX_SEND_KEYS:return "a window, the console or a load had the keys when the use key's command ran";
    default:return "the use key's focus was no longer it when its command ran (something came between)";
    }
}
int AW_InteractFocusWords(const char *words,unsigned long *reference,char *id){
    char w[96];int n=0,i;unsigned long r;
    if(reference)*reference=0;
    if(id)id[0]=0;
    if(!words)return 0;
    while(*words==' ')words++;
    for(i=0;words[i] && n<(int)sizeof(w)-1;i++){
        if(words[i]==' ' && (!n || w[n-1]==' '))continue;   /* one space between words */
        w[n++]=words[i];
    }
    if(words[i])return 0;                                   /* longer than any id or reference */
    while(n && w[n-1]==' ')n--;
    w[n]=0;
    if(!n)return 0;
    if(n>=3 && lower((unsigned char)w[0])=='r' && lower((unsigned char)w[1])=='e' && lower((unsigned char)w[2])=='f' &&
       (!w[3] || w[3]==' ')){
        /* "ref N": one stable reference, as dbg interact ref N takes it (under 2^32, never 0) */
        if(!w[3] || !number_word(w+4,10,&r) || !r || r>0xFFFFFFFFul)return 0;
        if(reference)*reference=r;
        return 1;
    }
    if(n>=AW_IX_ID)return 0;
    if(id)memcpy(id,w,(size_t)n+1);
    return 1;
}
