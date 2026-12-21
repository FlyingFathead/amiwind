/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_stucktest_rules.c: dbg stucktest's pure rules (aw_stucktest.h, DBG-STUCK-TEST-75): the order of the 24 tries, each
 * try's keys and phases, the gain that counts and the verdict; auto's watch. Nothing here reads the game: the engine
 * side (aw_stucktest.c) gives the place and the body state a frame and turns the keys into the move. Host-tested by
 * tests/aga_stucktest_test.c. */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_pathfind.h"
#include "aw_stucktest.h"

static const char *const dir_names[AW_ST_DIRECTIONS]={"forward","forward-right","right","back-right","back","back-left",
                                                     "left","forward-left"};
static const char *const dir_short[AW_ST_DIRECTIONS]={"F","FR","R","BR","B","BL","L","FL"};
static const signed char dir_forward[AW_ST_DIRECTIONS]={1,1,0,-1,-1,-1,0,1};
static const signed char dir_side[AW_ST_DIRECTIONS]={0,1,1,1,0,-1,-1,-1};

void AW_StuckTryOf(int i,int *dir,int *how){
    if(i<0)i=0;
    if(i>=AW_ST_TRIES)i=AW_ST_TRIES-1;
    *dir=i%AW_ST_DIRECTIONS;*how=i/AW_ST_DIRECTIONS;
}
void AW_StuckDirKeys(int dir,int *forward,int *side){
    dir=(dir%AW_ST_DIRECTIONS+AW_ST_DIRECTIONS)%AW_ST_DIRECTIONS;
    *forward=dir_forward[dir];*side=dir_side[dir];
}
const char *AW_StuckDirName(int dir){return dir>=0 && dir<AW_ST_DIRECTIONS?dir_names[dir]:"none";}
const char *AW_StuckHowName(int how){return how==AW_ST_RUN?"run":how==AW_ST_HOP?"hop":"walk";}
const char *AW_StuckModeName(int mode){return mode==AW_ST_OFF?"off":mode==AW_ST_ON?"on":"auto";}

/* DBG-STUCK-TEST-75: a gain counts only where his body is held up by something he can move on from. A frame in the
 * air is not one: a hop straight up gains its height and falls back, and a walk off a ledge is judged where it lands.
 * A body inside a solid, under the terrain or outside the loaded collision moves where no player can be, so its
 * "gain" is none (aw_pathfind.h AW_BodyState, the same states that refuse a walk's point) */
int AW_StuckHeldBody(int state){
    switch(state){
    case AW_BODY_GROUND:case AW_BODY_SLOPE:case AW_BODY_WADING:case AW_BODY_SWIMMING:case AW_BODY_WATER_WALKING:
    case AW_BODY_LEVITATING:
        return 1;
    default:
        return 0;
    }
}
float AW_StuckGain(const float from[3],const float at[3]){
    float d[3];int i;
    for(i=0;i<3;i++)d[i]=at[i]-from[i];
    return (float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
}
/* a long frame (a load, a hitch: the walk's GOTO-POINT-COUNTED-WHILE-BLOCKED-75 saw 1 s frames) never counts as
 * more than AW_ST_FRAME_MAX of holding the keys */
double AW_StuckFrame(double d){
    if(!(d>0))return 0;
    return d>AW_ST_FRAME_MAX?AW_ST_FRAME_MAX:d;
}

int AW_StuckWatch(aw_st_watch_t *w,int held,const float at[3],double d,float min){
    if(!held){w->held=0;w->time=0;return 0;}
    if(!w->held){w->held=1;w->time=0;memcpy(w->at,at,sizeof(w->at));return 0;}
    if(!(AW_StuckGain(w->at,at)<=min)){w->time=0;memcpy(w->at,at,sizeof(w->at));return 0;}   /* he moves */
    w->time+=AW_StuckFrame(d);
    if(w->time<AW_ST_AUTO_SECONDS)return 0;
    w->held=0;w->time=0;
    return 1;
}

void AW_StuckTestStart(aw_st_test_t *t,float min,double limit){
    int i;
    memset(t,0,sizeof(*t));
    t->on=1;t->phase=AW_ST_SETUP;t->unstuck_by=-1;
    t->min=min>=AW_ST_MIN_LOW && min<=AW_ST_MIN_HIGH?min:AW_ST_MIN_DEFAULT;
    t->limit=limit>=AW_ST_SECONDS_LOW && limit<=AW_ST_SECONDS_HIGH?limit:AW_ST_SECONDS_DEFAULT;
    for(i=0;i<AW_ST_TRIES;i++){t->gain[i]=-1;t->state[i]=AW_BODY_UNKNOWN;}
}
/* try t->try_no begins where he is: no move keys this frame (Shift and the jump key, sent as commands, reach the next
 * frame's move), its keys from the next */
static void setup(aw_st_test_t *t,const float at[3],aw_st_keys_t *k){
    int dir,how;
    AW_StuckTryOf(t->try_no,&dir,&how);
    memcpy(t->start,at,sizeof(t->start));
    t->gain[t->try_no]=0;t->tries=t->try_no+1;t->left_ground=0;
    t->phase=AW_ST_KEYS;t->phase_time=0;t->held_for=0;
    k->setup=1;k->run=how!=AW_ST_WALK;
}
static int verdict(aw_st_test_t *t,int v){t->on=0;return v;}

int AW_StuckTestFrame(aw_st_test_t *t,const float at[3],int state,int arrived,double d,aw_st_keys_t *k){
    int dir,how,held=AW_StuckHeldBody(state),i=t->try_no;float g;
    memset(k,0,sizeof(*k));
    if(!t->on)return AW_ST_GOING;
    d=AW_StuckFrame(d);
    t->time+=d;
    if(t->phase==AW_ST_SETUP){setup(t,at,k);return AW_ST_GOING;}
    AW_StuckTryOf(i,&dir,&how);
    /* the last frame's move: its gain, on a frame his body is held */
    if(held){
        g=AW_StuckGain(t->start,at);
        if(g>t->gain[i])t->gain[i]=g;
    }
    else if(state==AW_BODY_AIRBORNE)t->left_ground=1;
    t->state[i]=state;
    if(t->gain[i]>t->min){t->unstuck_by=i;return verdict(t,AW_ST_UNSTUCK);}
    if(t->phase==AW_ST_KEYS){
        /* the keys' time counts only for frames they reached the move; frames the game took them count toward HELD */
        if(arrived>0){t->phase_time+=d;t->held_for=0;}
        else if(!arrived && (t->held_for+=d)>=AW_ST_HELD_SECONDS)return verdict(t,AW_ST_HELD);
        if(how==AW_ST_HOP?(t->left_ground && held) || t->phase_time>=AW_ST_HOP_SECONDS:
                          t->phase_time>=AW_ST_KEYS_SECONDS){
            t->phase=AW_ST_SETTLE;t->phase_time=0;
        }
    }
    else t->phase_time+=d;
    if(t->phase==AW_ST_SETTLE && (held || t->phase_time>=AW_ST_SETTLE_SECONDS)){
        if(i+1>=AW_ST_TRIES)return verdict(t,AW_ST_STUCK);   /* every try made: none moved him */
        t->try_no=i+1;
        if(t->time>=t->limit)return verdict(t,AW_ST_STUCK);
        setup(t,at,k);
        return AW_ST_GOING;
    }
    if(t->time>=t->limit)return verdict(t,AW_ST_STUCK);
    if(t->phase==AW_ST_KEYS){
        AW_StuckDirKeys(dir,&k->forward,&k->side);
        k->run=how!=AW_ST_WALK;
        k->jump_up=how==AW_ST_HOP;   /* the jump key let go once its press has reached a move */
    }
    return AW_ST_GOING;
}

void AW_StuckGainWords(const aw_st_test_t *t,char *out,int size){
    int i,dir,how,n=0;
    if(!out || size<1)return;
    out[0]=0;
    for(i=0;i<AW_ST_TRIES && n<size-1;i++){
        AW_StuckTryOf(i,&dir,&how);
        if(dir==0)n+=snprintf(out+n,size-n,"%s%s",i?"; ":"",AW_StuckHowName(how));
        if(n>=size-1)break;
        if(t->gain[i]<0)n+=snprintf(out+n,size-n," %s -",dir_short[dir]);
        else n+=snprintf(out+n,size-n," %s %.1f",dir_short[dir],(double)t->gain[i]);
    }
    if(n>=size)out[size-1]=0;
}
