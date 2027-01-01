/* A debug walk that is stuck goes to the nearest road that passed in play and on over the roads (engine/aga/src/aw_interact.c,
 * THE STUCK WALK; WALK-STUCK-NEAREST-ROAD-77), run natively as it stands: tests/test_goto_stuck.py takes its text from the
 * engine's file with the roads' part and the recovery's own driver, and this file adds to tests/aga_goto_roads_test.c (the
 * tables, the ground, the blocks and files counted) what a walk needs: the player goes where his keys take him, STEP a
 * frame, and stops at a wall; the local route is the engine's own search and follow on its three lattices; the way of
 * today is a local route straight to the target, which is where a run is stuck here. Each case ends in an assert or "ok".
 * tests/test_goto_stuck_world.py builds it as a library and gives it a build's real ground (stuck_world, below) */
#include <assert.h>
#include <signal.h>
#define Q_snprintf snprintf
#include "goto_roads_head.h"
#define ROADS_STUCK
#define STEP 6.0f                     /* this map's units a frame */
/* the engine's own RS_LOOKS and RS_PLANS in the program tests/test_goto_stuck.py builds; less in the cases of a run's totals */
static int looks_most=3600,plans_most=12;

/* ---- what the driver asks of the engine round it ---- */
double host_frametime=.05;
static const char *map_named="here",*target_map="here";      /* the map he is in; the one the target is in */
static int fights,frames_run,crossed,at_border,ran,looks_run,whole_reads;static unsigned long reopened;static float heads[3];static char outcome_[64],detail_[1024];
static const char *verb(void);static void say(const char *fmt,...);
static void finish(const char *outcome,const char *detail);
static void lr_start(edict_t *p,const float *goal,int level,float reach,int end,const char *why);
static void lr_target(edict_t *p,const char *why){(void)p;(void)why;assert(0);}
static void lr_blocked(edict_t *p,const char *fmt,...){(void)p;(void)fmt;assert(0);}
static void lr_walk_again(void){ix.waits=0;}
static float walk_speed(void){return 200;}
static float flat_to(edict_t *p,const float *at){
    float x=at[0]-p->v.origin[0],y=at[1]-p->v.origin[1];return (float)sqrt(x*x+y*y);
}
static void place_words(edict_t *p,char *out,int size){snprintf(out,size,"%.0f %.0f",p->v.origin[0],p->v.origin[1]);}
static void track(edict_t *p){(void)p;}
static int waiting(edict_t *p,const float *to,usercmd_t *cmd){(void)p;(void)to;(void)cmd;return 0;}
static int going_round(edict_t *p,const float *to,usercmd_t *cmd){(void)p;(void)to;(void)cmd;return 0;}
static void wait_for(edict_t *p,const char *what,int being){(void)p;(void)what;(void)being;assert(0);}
static const char *walk_blocker(edict_t *p,const float *to){(void)p;(void)to;return "a wall";}
static int lr_passed(edict_t *p,const float *end,int last){(void)p;(void)end;(void)last;return 0;}
static void face_way(edict_t *p,const float *to){(void)p;VectorCopy(to,heads);}
static void steer(edict_t *p,const float *to,float left,usercmd_t *cmd){(void)p;(void)to;(void)left;(void)cmd;}
static void run_key(void){ran++;}
static void stop_run_key(void){}
static int player_down(void);
int AW_PlayerInCombat(void){return fights;}
const char *AW_CombatPlayerFighter(int n,float *d,int *water,unsigned long *ref){(void)n;(void)d;(void)water;(void)ref;return NULL;}
static void rv_fighters_keep(void){}
#define IX_AHEAD 24.f
int AW_BodyStateOf(edict_t *p,aw_body_t *b,int look){(void)p;(void)look;memset(b,0,sizeof(*b));return b->state=AW_BODY_GROUND;}
int AW_PathfindBend(edict_t *p,const float (*r)[3],int n,int seg,float *to);
int AW_PathfindBeingAhead(edict_t *p,const float *to,int know,int *side){(void)p;(void)to;(void)know;(void)side;return 0;}
int AW_PathfindLineClear(edict_t *p,const float *to);
static edict_t *player(void);static int here(float *out);static int aim_now(void){return here(NULL);}
static void drops_none(void){}

/* every index row of the stretches table read: how often */
static int whole_open(FILE *f,long base,long size,aw_vs_file_t *t){whole_reads++;return AW_VSOpen(f,base,size,t);}
#define AW_VSOpen whole_open
#include "aga_goto_roads_test.c"
#undef AW_VSOpen

/* ---- the engine round it, once the ground is there ---- */
/* TO the ground of a place, as the engine's (aw_pathfind.c): the box's middle above it */
int AW_PathfindLineClear(edict_t *p,const float *to){
    int b,i;float end[3],z,nz;
    VectorCopy(to,end);end[2]-=p->v.mins[2];
    for(i=0;strips && i<=32;i++)            /* the made-up ground's raised floors: a straight line does not climb them */
        if(ground.floor(NULL,p->v.origin[0]+(end[0]-p->v.origin[0])*i/32,p->v.origin[1]+(end[1]-p->v.origin[1])*i/32,
                        9999,-9999,&z,&nz,&b)==AW_LR_OPEN && p->v.origin[2]+(end[2]-p->v.origin[2])*i/32<z-.1f)return 0;
    return ground.sweep(NULL,p->v.origin,end,&b);
}
int AW_PathfindWayAhead(edict_t *p,const float *to,float ahead,int *blocker){     /* the engine's (aw_pathfind.c) */
    float d[2],end[3];int by;const float length=flat_to(p,to);
    if(blocker)*blocker=-1;
    if(length<1 || ahead<=0)return AW_LR_OPEN;
    d[0]=(to[0]-p->v.origin[0])/length;d[1]=(to[1]-p->v.origin[1])/length;
    return AW_LocalWalk(&ground,p->v.origin,d,ahead<length?ahead:length,AW_LR_STEP,end,&by,NULL);
}
int AW_PathfindBend(edict_t *p,const float (*r)[3],int n,int seg,float *to){
    return AW_LocalBend(&ground,r,n,seg,p->v.origin,to,NULL);
}
static edict_t *player(void){return &man;}
static int player_down(void){return down_now;}
static int here(float *out){(void)out;return !strcmp(map_named,target_map);}
static void finish(const char *outcome,const char *detail){
    assert(!outcome_[0]);                    /* one done line a run */
    snprintf(outcome_,sizeof(outcome_),"%s",outcome);snprintf(detail_,sizeof(detail_),"%s",detail?detail:"");
    if(rd_stuck_on)rd_said(&man);
    AW_PathfindLocalFree();rv_reset();rd_reset();ix.stage=0;
}
/* the local route: the engine's search, from the first lattice to the widest, then its line followed */
static void lr_search(void){
    AW_PathfindLocalCorridor(NULL,NULL,0);
    assert(AW_PathfindLocalBegin(&man,ix.lr_goal,ix.lr_level,ix.lr_reach,ix.lr_k,man.v.origin));
    ix.lr_searching=1;
}
static void lr_start(edict_t *p,const float *goal,int level,float reach_,int end,const char *why){
    (void)p;
    VectorCopy(goal,ix.lr_goal);ix.lr_level=level;ix.lr_reach=reach_;ix.lr_end=end;ix.lr_k=0;ix.lr_seg=0;
    snprintf(ix.lr_why,sizeof(ix.lr_why),"%s",why);
    stage(IX_LOCAL);lr_search();
}
static void local_frame(edict_t *p,usercmd_t *cmd){
    int st;float to[3],along,off;
    if(cross_now())return;
    if(!game_has_keys()){fail("interrupted","the local route was stopped");return;}
    if(!aim_now() && !rd.stuck){fail("missing reference","left the scene or died during the walk");return;}
    if(ix.lr_searching){
        if((st=AW_PathfindLocalRun())==AW_LR_RUNNING)return;
        ix.lr_searching=0;
        /* further than a search reaches: a part of the way there, and searched on from its end */
        ix.lr_partial=st==AW_LR_PARTIAL && ix.lr_end==LR_END_RV && around.points>1 && around.length>16;
        if(st==AW_LR_FOUND || ix.lr_partial){ix.lr_best_at=realtime;ix.lr_best_along=0;ix.lr_seg=0;run_key();return;}
        if(++ix.lr_k<AW_LR_SIZES)lr_search();
        else if(ix.lr_end==LR_END_RV)rv_retry(p,"no way to its entry within the local route's lattices","");
        else fail("blocked","no way to the target from %.0f %.0f",p->v.origin[0]*4+map_x,p->v.origin[1]*4+map_y);
        return;
    }
    st=AW_LocalFollow((const float (*)[3])around.route,around.points,p->v.origin,&ix.lr_seg,AW_LR_LOOK,AW_LR_END_NEAR,to,
                      &along,&off);
    if(st==AW_LR_FOLLOW_END && ix.lr_partial){ix.lr_partial=ix.lr_k=0;lr_search();return;}
    if(st==AW_LR_FOLLOW_END){if(ix.lr_end==LR_END_RV)rv_arrived(p);else finish("reached","");return;}
    if(along>ix.lr_best_along+4){ix.lr_best_along=along;ix.lr_best_at=realtime;}
    if(realtime-ix.lr_best_at>AW_IX_STALL_SECONDS){
        if(ix.lr_end==LR_END_RV)rv_retry(p,"its way to the entry stalled, in the way","a wall");
        else fail("blocked","the local route stopped");
        return;
    }
    face_way(p,to);cmd->forwardmove=walk_speed();
}
/* the plan made as without the roads: straight to the target */
static void plan_route(edict_t *p){
    today++;
    if(rd_ask(p,goal))return;
    lr_start(p,goal,0,reach,LR_END_TARGET,"to the target");
}
static void keys_frame(edict_t *p){
    assert(!rd.stuck && !rv);
    if(!here(NULL)){finish("over the border","");return;}      /* a walk over the map borders: not here */
    ix.cross=1;stages++;plan_route(p);
}
static void cross_frame(edict_t *p,usercmd_t *cmd){
    (void)cmd;
    if(AW_SceneStarting())return;
    if(ix.frames++<2)return;
    ix.lr_searching=0;
    if(rv_crossed(p))return;
    stage(IX_KEYS);
}
/* the next map of the open world at X (the original's units): its load, then he stands where he stood */
static void border(void){
    float g[3];
    if(loading){
        assert(AW_WorldToSource(sv.name,man.v.origin,g));
        map_named=crossed&1?"here":"next";strcpy(sv.name,map_named);map_x+=crossed&1?-4000:4000;crossed++;loading=0;spawns++;
        assert(AW_SourceToWorld(sv.name,g,man.v.origin));goal[0]+=crossed&1?-1000:1000;
    }else if(at_border && (man.v.origin[0]*4+map_x>at_border)!=(crossed&1))loading=1;
}
/* a run from FROM to TO, frame by frame, until its done line: what it ends with into OUTCOME_ and DETAIL_ */
static void set_out(const float *from_,const float *to){
    float g[3];
    map_named=target_map="here";
    begins(from_,to);
    outcome_[0]=detail_[0]=0;frames_run=crossed=ran=looks_run=check_blocks=whole_reads=0;reopened=0;realtime=100;
    VectorCopy(to,ix.point);ix.spot=1;VectorCopy(goal,g);goal[2]-=man.v.mins[2];ix.how=AW_IX_WALK;
    man.v.maxs[0]=16;
    strcpy(ix.label,"the target");stage(IX_KEYS);
}
static void one_frame(void){
    static const float turn[7]={0,.35f,-.35f,.79f,-.79f,1.22f,-1.22f};       /* along a wall he walks into, as he slides */
    usercmd_t cmd;float to[3],x,y,d,z,nz;int by,k,opens_=opens,whole_=whole_reads;unsigned long read_=read_bytes;
    memset(&cmd,0,sizeof(cmd));realtime+=host_frametime;frames_run++;
    border();
    if(rd.stuck && rd.check && !rd.check->naming)looks_run++;
    ix_frame(&cmd);
    if(opens>opens_ && whole_reads==whole_ && read_bytes-read_>reopened)reopened=read_bytes-read_;
    assert(blocks<=1 && !(blocks && search_blocks && !rd.check && !rv));
    if(!cmd.forwardmove)return;
    assert(!rd.plan && !rd.check && !opened);   /* no file open and no plan kept while he walks */
    x=heads[0]-man.v.origin[0];y=heads[1]-man.v.origin[1];d=(float)sqrt(x*x+y*y);
    if(d>STEP){x*=STEP/d;y*=STEP/d;}
    if(ground.floor==ground_floor){
        VectorCopy(man.v.origin,to);to[0]+=x;to[1]+=y;
        if(ground.floor(NULL,to[0],to[1],to[2]+AW_LR_STEP_HEIGHT,to[2]-200,&z,&nz,&by)==AW_LR_OPEN){
            to[2]=z;VectorCopy(to,man.v.origin);
        }
        return;
    }
    d=(float)sqrt(x*x+y*y);
    for(k=0;d>0 && k<21;k++){                /* on real ground a step, half of it, a quarter: up to what he walks into */
        float c=(float)cos(turn[k%7]),s=(float)sin(turn[k%7]),way[2],part=d*c/(float)(1<<k/7);
        way[0]=(x*c-y*s)/d;way[1]=(x*s+y*c)/d;
        if(AW_LocalWalk(&ground,man.v.origin,way,part,part,to,&by,NULL)!=AW_LR_OPEN)continue;
        VectorCopy(to,man.v.origin);
        return;
    }
}
static void goes(void){
    while(!outcome_[0]){one_frame();assert(frames_run<60000);}
    assert(!blocks && !opened && !search_blocks && !live && !rv && !rd.plan && !rd.check);
}
static void global_now(float *g){assert(AW_WorldToSource(sv.name,man.v.origin,g));}
/* until he walks along a road, its own line followed, past X or Y of the original's units */
static void until_on_road(float x,float y){
    float g[3];
    for(;;){
        one_frame();assert(!outcome_[0] && frames_run<60000);
        global_now(g);
        if(rvs.state==RV_FOLLOW && g[0]>=x && g[1]>=y)return;
    }
}
static int times(const char *what){
    int n=0;const char *at=said;
    while((at=strstr(at,what))!=NULL){n++;at+=strlen(what);}
    return n;
}
#define ENDS(what) assert(!strcmp(outcome_,what))
/* two roads side by side (tests/test_goto_stuck.py LANES; BACK: both against their walks), and he is driven from the one to the
 * other: whenever he has walked a piece along one of them there is a wall across it ahead of him, and, OVER_IT, every other time
 * one on the other road's place beside him as well. To the run's end; what it took into TOOK_: the plans since he was stuck, the frames of their
 * checks, the checks begun with none of those frames left, what was left out. 1: the frames were over as he came to a road's
 * place, before any of the way along it was told */
static struct {int plans,looks,late,left_out,alone;} took_;
static void driven(int over_it){
    static const float from_[3]={20000,19700,76},to_[3]={84300,20100,76};
    float g[3],lane,gone_=0;int began_,pieces=0;
    walls=0;memset(&took_,0,sizeof(took_));
    set_out(from_,to_);
    while(!outcome_[0]){
        int alone=rv && rv->n==1 && rvs.state==RV_APPROACH && looks_run>=looks_most;
        began_=check_blocks;
        one_frame();assert(frames_run<60000);
        if(alone && rvs.state!=RV_APPROACH)took_.alone=1;
        if(check_blocks>began_ && looks_run>=looks_most)took_.late++;
        if(outcome_[0] || ix.roads_gone<=gone_)continue;
        gone_=ix.roads_gone;global_now(g);
        lane=g[1]<20100?20000:20200;
        walled_at(g[0]+150,lane-60,g[0]+170,lane+60);
        if(over_it && !(pieces++&1))walled_at(g[0]-20,40180-lane,g[0]+20,40220-lane);
    }
    assert(!blocks && !opened && !search_blocks && !live && !rv && !rd.plan && !rd.check);
    took_.plans=times("roads: planning over")-(strstr(said,"roads: planning over")<strstr(said,"roads: stuck (time 1"));
    took_.looks=looks_run;
    took_.left_out=times(" is shut in that direction")+times("left out that way")+times("nothing more of that way can be told");
    walls=0;
}

/* ---- a build's real ground (tests/test_goto_stuck_world.py) ----
 * A run from FROM to the use box at TO, as roads_world has them (tests/aga_goto_roads_test.c), walked until he stands at the
 * end of the last road (from there he goes as every walk does, which is not here) or it ends before: what it said into OUT,
 * its done line behind; into END: 1 at the roads' end, how far he went over them, the frames, those he stood with the keys
 * let go, the most bytes held at once, the place row of that end, the frames of the checks since he was stuck, the most bytes of
 * the tables read in a frame that opened them again; where he was every tenth frame into TRAIL (MOST_ of them),
 * how many returned */
int stuck_world(int (*on_floor)(void *,float,float,float,float,float *,float *,int *),
                int (*on_sweep)(void *,const float *,const float *,int *),const char *tables,const float *from_,
                const float *to,float near_,char *out,int size,int *end,float (*trail)[3],int most_){
    int n=0,at_end=0,stood=0;float was[3];
    floor_of=on_floor;sweep_of=on_sweep;ground.floor=counted_floor;ground.sweep=counted_sweep;map_x=map_y=0;reach=near_;largest=999999;
    strcpy(folder,tables);rd_stuck_on=rd_names_on=1;
    set_out(from_,to);ix.plan_box=1;ix.spot=0;ix.point[2]+=4*man.v.mins[2];
    while(!outcome_[0] && !at_end && frames_run<60000){
        VectorCopy(man.v.origin,was);
        one_frame();
        if(!memcmp(was,man.v.origin,sizeof(was)))stood++;
        at_end=!outcome_[0] && ix.roads && !rd.stuck && rd.left>=0;
        if(n<most_ && !(frames_run%10)){VectorCopy(man.v.origin,trail[n]);n++;}
    }
    snprintf(out,size,"%s%s: %s\n",said,outcome_[0]?outcome_:at_end?"at the roads' end":"still going",detail_);
    end[0]=at_end;end[1]=(int)ix.roads_gone;end[2]=frames_run;end[3]=stood;end[4]=(int)peak;end[5]=(int)rd.left;
    end[6]=looks_run;end[7]=(int)reopened;
    if(!outcome_[0])finish("","");
    return n;
}

int main(int argc,char **argv){
    int k;float g[3],gone;
    (void)drops_none;
    signal(SIGABRT,stopped);
    assert(argc==3);
    strcpy(folder,argv[1]);largest=999999;rd_stuck_on=1;
    if(!strcmp(argv[2],"walks")){
        /* 3400 to the target, further than a local route reaches: stuck; to the road 300 off, along its walk, over the join, the
         * other road against its walk, and from its end as every walk is planned */
        for(k=0;k<2;k++){
            set_out(here_,there);if(k){ix.spot=0;ix.point[2]+=4*man.v.mins[2];}
            rd_names_on=k;
            while(!(rd.stuck && rd.plan))one_frame();
            assert(fabs(rd.goal[2]-goal[2])<.01);     /* a player's origin there, whichever the target's place is */
            goes();rd_names_on=0;ENDS("reached");
            assert(ix.roads==1 && times("roads: stuck (time 1 of 6 a run)")==1 && times("stuck no more")==1 && ran);
            assert(ix.roads_gone>3900 && ix.roads_gone<4000);
            if(!k)printf("%s",said);
            else{const char *at=strstr(said,"the routes of that way");assert(at);printf("%.*s\n",(int)strcspn(at,"\n"),at);}
        }
    }else if(!strcmp(argv[2],"off")){
        /* the switch off: the walk's own end, not a word of the roads' more than today */
        rd_stuck_on=0;set_out(here_,there);goes();ENDS("failed: blocked");
        assert(!ix.roads && !times("stuck") && !strcmp(detail_,"no way to the target from 20000 19700"));
    }else if(!strcmp(argv[2],"who")){
        /* who does not: a waypoint walk, points given, the target in a room, one that takes the teleport where it stops,
         * indoors, no path asked for, at the face, no table: each ends as today, nothing planned for it */
        for(k=0;k<9;k++){
            set_out(here_,there);rd.asked=1;while(ix.stage==IX_KEYS)one_frame();
            assert(ix.stage==IX_LOCAL && !rd.plans);
            wp.on=k==1;rt.r.points=k==2;if(k==3)strcpy(ix.map,"room");
            helped=k==4;inside=k==5;if(k==6)ix.path=0;if(k==7)ix.stage=IX_FACE;if(k==8)rd.table=-1;
            fail("blocked","in the way");
            if(k){ENDS("failed: blocked");assert(!strcmp(detail_,"in the way") && !times("stuck") && !ix.roads);}
            else assert(!outcome_[0] && rd.plan && ix.roads==1);
            wp.on=rt.r.points=helped=inside=0;AW_PathfindLocalFree();rd_reset();rv_reset();nothing_kept();
            rd.table=0;
        }
        /* and an end that is not a block is none to take over */
        set_out(here_,there);rd.asked=1;while(ix.stage==IX_KEYS)one_frame();
        fail("not reached","another");ENDS("failed: not reached");assert(!times("stuck"));
    }else if(!strcmp(argv[2],"nearest")){
        /* the nearest place of the road behind a wall round it: not reached, the next road that he can get to is */
        set_out(here_,there);
        walled_at(19600,19800,21700,19840);
        goes();printf("%s",said);ENDS("reached");assert(ix.roads==1);
        assert(times("stuck: to the road road_a, 300 from him")==1 && times("stuck: from the nearest")==1);
        /* a longer wall: on the widest lattice alone, as his own walk there would be found */
        walls=0;set_out(here_,there);
        walled_at(18500,19800,21900,19840);
        goes();ENDS("reached");assert(ix.roads==1);
        assert(times("stuck: to the road road_a, 300 from him")==1 && times("stuck: from the nearest")==1);
    }else if(!strcmp(argv[2],"none")){
        /* no road he can get to: his own blocked end with what was tried, once, everything given back */
        set_out(here_,there);
        walled_at(19400,19400,20600,19420);walled_at(19400,19940,20600,19960);
        walled_at(19400,19400,19420,19960);walled_at(20580,19400,20600,19960);
        goes();printf("%s",said);puts(detail_);ENDS("failed: blocked");
        assert(ix.roads==1 && strstr(detail_,"no way to the target from 20000 19700; roads: none that he can reach leads there"));
        /* something where he stands himself: no other road is asked for from there */
        walls=0;set_out(here_,there);rd.asked=1;while(ix.stage==IX_KEYS)one_frame();
        walled_at(19990,19690,20010,19710);
        goes();printf("%s",said);puts(detail_);ENDS("failed: blocked");
        assert(ix.roads==1 && times("stuck: from the nearest")==1 && strstr(detail_,"; roads: he does not stand free"));
    }else if(!strcmp(argv[2],"sill")){
        /* a low sill across the road just past where he joins it: shut to a straight line, open to his own step */
        set_out(here_,there);
        strips=1;strip[0][0]=20040;strip[0][1]=20072;strip[0][2]=19000;strip[0][3]=21000;strip[0][4]=24;strip[0][5]=0;
        goes();strips=0;ENDS("reached");
        assert(ix.roads==1 && !times("left out that way") && times("stuck: from the nearest")==1);
    }else if(!strcmp(argv[2],"wedged")){
        /* a wall across the road that was not there when it was looked at, on a stretch a walk went: left out from the leg he
         * was stopped on, and planned again from where he stands */
        set_out(here_,there);until_on_road(20800,0);
        walled_at(21300,19800,21320,20200);
        goes();printf("%s",said);ENDS("reached");
        assert(times("left out that way, planned again from here")==1 && times("stuck: to the road at place 2")==1);
        assert(times("stuck: over a join to the road road_b")==1);
    }else if(!strcmp(argv[2],"border")){
        /* a map border on the way to the road's end, there and back over it: the same way in the next map's units */
        for(k=0;k<2;k++){
            set_out(here_,there);at_border=k?22100:21000;goes();at_border=0;
            assert(crossed==1);map_x=1000;
            printf("%s",said);ENDS("over the border");
            assert(times("map border: ")==1 && times("stuck no more")==1 && !times("left out that way"));
        }
    }else if(!strcmp(argv[2],"nearer")){
        /* the ground loaded near him only: the check goes on where what it could tell ended, each time he is there */
        set_out(here_,there);loaded=350;goes();loaded=0;ENDS("reached");
        printf("%s",said);assert(ix.roads==1 && times("checked on the ground")>2 && times("stuck: from the nearest")==1);
    }else if(!strcmp(argv[2],"fight")){
        /* a fight on the road: he stands with the keys let go until it is over, and goes on along it */
        set_out(here_,there);until_on_road(20800,0);
        fights=1;global_now(g);for(k=0;k<100;k++)one_frame();
        gone=g[0];global_now(g);assert(g[0]-gone<30 && rvs.state==RV_HOLD);
        fights=0;goes();ENDS("reached");assert(ix.roads==1 && !times("left out that way"));
    }else if(!strcmp(argv[2],"again")){
        /* the way from the roads' end to the target shut: stuck there again, that end left out, and so on to the run's end:
         * never the same end twice, a bounded number of times */
        set_out(here_,there);
        walled_at(22330,21830,22670,21850);walled_at(22330,22110,22670,22130);
        walled_at(22330,21830,22350,22130);walled_at(22650,21830,22670,22130);
        goes();printf("%s",said);puts(detail_);ENDS("failed: blocked");
        assert(ix.roads>1 && ix.roads<=RS_TRIES);
        /* and stuck further from the target than that end is: not that end again */
        set_out(here_,there);while(!(rd.left>=0 && !rd.stuck && rd.tries))one_frame();
        man.v.origin[1]-=100;goes();ENDS("failed: blocked");
        assert(ix.roads>1 && times("planned from here; at 5300 599")==1);
    }else if(!strcmp(argv[2],"tries")){
        /* the last time a run may be stuck: the next time it is, its own end and no more */
        set_out(here_,there);rd.tries=RS_TRIES-1;
        walled_at(22330,21830,22670,21850);walled_at(22330,22110,22670,22130);
        walled_at(22330,21830,22350,22130);walled_at(22650,21830,22670,22130);
        goes();ENDS("failed: blocked");
        assert(ix.roads==RS_TRIES && times("stuck (time ")==1 && !strncmp(detail_,"no way to the target from 2",27) && !strstr(detail_,"roads"));
    }else if(!strcmp(argv[2],"stops")){
        /* a window while it plans, checks or walks: the run's own end for that, nothing kept */
        for(k=0;k<4;k++){
            set_out(here_,there);
            while(k==0?!(rd.stuck && rd.plan):k==1?!(rd.stuck && rd.check):k==2?rvs.state!=RV_APPROACH:rvs.state!=RV_FOLLOW)one_frame();
            window_open=1;goes();window_open=0;ENDS("failed: interrupted");
        }
    }else if(!strcmp(argv[2],"memory")){
        /* no memory for its plan, its check, the walk along it: the walk's own end */
        for(k=0;k<3;k++){
            set_out(here_,there);while(ix.stage!=IX_LOCAL)one_frame();
            if(k==2)while(!(rd.stuck && rd.check))one_frame();
            if(k==1)refuse_check=1;else refuse=1;
            goes();refuse=refuse_check=0;ENDS("failed: blocked");printf("%s%s\n",said,detail_);
        }
    }else if(!strcmp(argv[2],"totals")){
        /* what a run takes in all, however often he gets on and is stopped again: one end, and what was used up by then */
        driven(0);ENDS("failed: blocked");
        printf("%d plans, %d frames, %d left out: %s\n",took_.plans,took_.looks,took_.left_out,detail_);fflush(stdout);
        assert(took_.plans==plans_most && took_.looks<=looks_most && ix.roads==1 && ix.roads_gone>20000);
        assert(strstr(detail_,"; roads: none that he can reach leads there: as many plans as a run makes"));
        plans_most=1000;looks_most=100000;
        driven(1);ENDS("failed: blocked");
        printf("%d plans, %d frames, %d left out: %s\n",took_.plans,took_.looks,took_.left_out,detail_);fflush(stdout);
        assert(took_.left_out==AW_VR_REFUSED && strstr(detail_,": as many pieces left out as a run may"));
        for(k=1;k<9;k++){
            plans_most=k;driven(k&1);ENDS("failed: blocked");
            assert(took_.plans==k && strstr(detail_,": as many plans as a run makes"));
        }
        plans_most=12;
    }else if(!strcmp(argv[2],"looks")){
        /* the frames of the checks used up at every one of them in turn: never one more, no block taken for a check that could
         * have none, one end */
        int alone=0,most_=0;
        for(k=1;k<=400;k+=k<150?1:23){
            looks_most=k;driven(0);ENDS("failed: blocked");
            assert(took_.looks<=k && !took_.late && took_.plans<=plans_most);
            if(took_.looks==k)assert(strstr(detail_,": as many frames of checks as a run takes"));
            alone+=took_.alone;most_+=took_.looks==k;
        }
        printf("%d of them used up, %d at a road's place with nothing told of the way along it\n",most_,alone);
        assert(most_>100 && alone);
    }else if(!strcmp(argv[2],"reads")){
        /* the stretches table's index read through once a run, however often its files are opened again; not the one read then:
         * no walk goes on by it */
        set_out(here_,there);goes();ENDS("reached");
        assert(whole_reads==1 && opens>=6);
        set_out(here_,there);until_on_road(20800,0);
        strcat(folder,"_other");goes();ENDS("failed: blocked");
        assert(whole_reads==1 && times("none to plan over this session (route-stretches.lut: ")==1);
        assert(strstr(detail_,"; roads: its tables could not be read again"));
    }else assert(0);
    puts("ok");
    return 0;
}
