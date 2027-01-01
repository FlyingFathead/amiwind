/* The debug walk's half of the plan over the roads that passed in play (engine/aga/src/aw_interact.c, THE ROADS;
 * WALK-STUCK-NEAREST-ROAD-77), run natively as it stands: tests/test_goto_roads.py takes its text from the engine's file
 * (goto_roads_head.h: from the file's start to the run's state; goto_roads_glue.h: the roads' part), the tables' reader and
 * the planner are the engine's own files, the tables real files in the folder given. What the engine round it does is
 * stubbed here; every file opened and every block taken is counted and must be given back. Each case ends in an assert or
 * in "ok". */
#include <assert.h>
#define Q_snprintf snprintf
#include "goto_roads_head.h"

/* ---- the engine round it ---- */
double realtime=100;server_t sv;client_static_t cls;int com_fopen_buffer;
static struct {int on;} wp;static struct {struct {int points;} r;} rt;
static char folder[512],said[8192];static int lines,opened,helped,inside,window_open,loading,dead;
static int blocks,refuse,asked_blocks;static long asked_bytes;static unsigned long largest;
static double held;static int holds,today;           /* AW_InteractHold's seconds; the plans made as without the roads */
static float grid_at[8][3];static int grid_n,grid_kept,grid_plans,windows;   /* the path grid's route, kept or freed */
static aw_pf_step_t grid_step;static float goal[3];static edict_t man;
static const char *verb(void){return "goto";}
static int falls_back(void){return helped;}
static int outdoors(void){return !inside;}
static int game_has_keys(void){return !window_open;}
int AW_SceneStarting(void){return loading;}
#define AW_PlayerDead() dead
static void say(const char *fmt,...){
    size_t n=strlen(said);va_list ap;
    va_start(ap,fmt);vsnprintf(said+n,sizeof(said)-n,fmt,ap);va_end(ap);
    strncat(said,"\n",sizeof(said)-strlen(said)-1);lines++;
}
/* a map 1000 units east and 2000 south of the open world's zero, a quarter of its scale */
int AW_WorldToSource(const char *map,const float *local,float *out){
    if(strcmp(map,"here"))return 0;
    out[0]=local[0]*4+1000;out[1]=local[1]*4-2000;out[2]=local[2]*4;return 1;
}
int AW_SourceToWorld(const char *map,const float *global,float *out){
    if(strcmp(map,"here"))return 0;
    out[0]=(global[0]-1000)/4;out[1]=(global[1]+2000)/4;out[2]=global[2]/4;return 1;
}
int COM_FOpenFile(char *name,FILE **f){
    char path[600];long size;
    assert(com_fopen_buffer==AW_VS_FILE_BUFFER);
    sprintf(path,"%s/%s",folder,name);
    if(!(*f=fopen(path,"rb")))return -1;
    fseek(*f,0,SEEK_END);size=ftell(*f);fseek(*f,0,SEEK_SET);
    opened++;
    return (int)size;
}
static int counted_close(FILE *f){assert(f && opened>0);opened--;return fclose(f);}
static void *counted_malloc(unsigned long size){
    asked_blocks++;asked_bytes=(long)size;
    if(refuse)return NULL;
    blocks++;
    return malloc(size);
}
static void counted_free(void *b){assert(b && blocks>0);blocks--;free(b);}
unsigned long AW_FastLargest(void){return largest;}
static void feet_of(edict_t *p,float *feet){VectorCopy(p->v.origin,feet);feet[2]+=p->v.mins[2];}
int AW_RouteWindowGoal(const float from[3],const float to[3],float out[3]){
    (void)from;
    if(!windows)return 0;
    VectorCopy(to,out);out[0]-=400;return 1;
}
int AW_PathfindPlan(const float feet[3],const float to[3],const float global[3],aw_pf_plan_t *plan,char *why,int size,
                    char *about,int about_size){
    float g[3];
    (void)size;(void)about_size;
    memset(plan,0,sizeof(*plan));why[0]=about[0]=0;grid_plans++;
    assert(feet[2]==man.v.origin[2]+man.v.mins[2]);
    assert(AW_WorldToSource(sv.name,to,g) && g[0]==global[0] && g[1]==global[1] && g[2]==global[2]);
    assert(to[0]==(windows?goal[0]-100:goal[0]) && to[1]==goal[1] && to[2]==goal[2]);
    grid_kept=1;
    return grid_n?AW_PF_ROUTE_GRID:AW_PF_ROUTE_NONE;
}
const aw_pf_step_t *AW_PathfindStep(int k){
    assert(grid_kept);
    if(k>=grid_n)return NULL;
    VectorCopy(grid_at[k],grid_step.at);return &grid_step;
}
void AW_PathfindFree(void){grid_kept=0;}
void AW_InteractHold(double seconds){held+=seconds;holds++;}
static void plan_route(edict_t *p);
#define fclose counted_close
#define malloc counted_malloc
#define free counted_free
#include "goto_roads_glue.h"
#undef fclose
#undef malloc
#undef free
/* the plan as without the roads, and the place it asks for them at */
static void plan_route(edict_t *p){
    if(rd_ask(p,goal))return;
    today++;
}

/* ---- the cases ---- */
static byte before[sizeof(ix)];
static void local_of(const float *global,float *out){assert(AW_SourceToWorld("here",global,out));}
static void begins(const float *from,const float *to){
    memset(&ix,0,sizeof(ix));rd_reset();
    ix.path=1;ix.stage=IX_WALK;ix.stage_at=99;ix.walked=7;ix.walk.best_at=98;
    strcpy(sv.name,"here");strcpy(ix.scene,"here");
    man.v.mins[2]=-24;man.v.maxs[2]=32;
    local_of(from,man.v.origin);local_of(to,goal);goal[2]+=man.v.mins[2];
    said[0]=0;lines=0;held=0;holds=today=grid_plans=0;asked_blocks=0;
    memcpy(before,&ix,sizeof(ix));
}
/* nothing of the run's own is another than before; no file open, no block and no grid route kept */
static void as_before(void){
    assert(!memcmp(before,&ix,sizeof(ix)));assert(!opened && !blocks && !grid_kept && !rd.plan && !rd.f);
}
static void no(void){assert(!rd_ask(&man,goal));as_before();}
/* the frames of a plan, half a second each, until the run plans as without the roads: how many */
static int frames(void){
    usercmd_t cmd;int n=0;
    while(rd.plan){
        assert(opened==1 && blocks==1 && !grid_kept && !today);
        memset(&cmd,0,sizeof(cmd));cmd.forwardmove=200;cmd.sidemove=cmd.upmove=3;
        realtime+=.5;n++;assert(n<5000);
        assert(rd_hold(&man,&cmd));
        assert(!cmd.forwardmove && !cmd.sidemove && !cmd.upmove);
    }
    memset(&cmd,0,sizeof(cmd));cmd.forwardmove=200;
    assert(!rd_hold(&man,&cmd) && cmd.forwardmove==200);      /* the walk's own frames again, untouched */
    return n;
}

static const float from[3]={20000,19850,76},over[3]={23000,19850,76},walked[3]={23000,20050,76},beside[3]={20000,20050,76};
static const float off[3]={-20000,-20000,76},off_too[3]={-17000,-20000,76};

int main(int argc,char **argv){
    static const float near_by[3]={22048,19850,76},far[3]={22049,19850,76};int k,n;usercmd_t cmd;
    assert(argc==3);
    strcpy(folder,argv[1]);largest=99999;
    if(!strcmp(argv[2],"asks")){
        /* who asks: every run that does not leaves the tables shut */
        for(k=0;k<9;k++){
            begins(from,far);rd.table=0;
            helped=k==1;inside=k==2;wp.on=k==3;rt.r.points=k==4;
            if(k==5)ix.path=0;
            if(k==6)strcpy(ix.map,"room");
            if(k==7)strcpy(sv.name,"another");
            if(k==8)ix.lr_regrid=1;
            memcpy(before,&ix,sizeof(ix));
            if(k)no();
            else{assert(rd_ask(&man,goal) && opened==1 && blocks==1);rd_reset();as_before();}
            helped=inside=wp.on=rt.r.points=0;
            assert(rd.table==(k?0:1));assert(lines==(k?0:1));
        }
        begins(from,near_by);rd.table=0;no();assert(!rd.table && rd.asked);
        /* once a run: a second question of the same run opens nothing */
        begins(from,far);assert(rd_ask(&man,goal));rd_free();rd.table=0;no();assert(!rd.table);
        /* a point given is the box's middle, a target its feet: neither says which is far, both are on the level */
        begins(from,far);ix.spot=1;assert(rd_ask(&man,goal));
        assert(rd.plan->to[2]==76-96 && rd.plan->from[2]==76);
        begins(from,far);assert(rd_ask(&man,goal) && rd.plan->to[2]==76);
        rd_reset();as_before();
    }else if(!strcmp(argv[2],"none")){
        /* a table that is none: said once, for every run after it too */
        begins(from,far);
        plan_route(&man);frames();
        assert(rd.table==-1 && today==1);as_before();
        printf("%s",said);
        begins(from,far);no();assert(rd.table==-1 && !lines);
    }else if(!strcmp(argv[2],"plans")){
        /* over the roads, the way without them, none near: what it found said, then the plan as without the roads */
        for(k=0;k<4;k++){
            begins(k==3?off:k==2?beside:from,k==3?off_too:k==2?walked:over);
            grid_n=windows=0;
            if(k==1){   /* the path grid's route: it goes round by the south, its window ends short of the target */
                float a[3]={20000,19000,-20},b[3]={22600,19000,-20};
                local_of(a,grid_at[0]);local_of(b,grid_at[1]);grid_n=2;windows=1;
            }
            realtime=100;plan_route(&man);
            assert(rd.plan && rd.plan->ntoday==2+grid_n && rd.asked && lines==1 && !today);
            if(k==1)assert(rd.plan->today[1][0]==20000 && rd.plan->today[1][1]==19000 && rd.plan->today[1][2]==76);
            assert(asked_blocks==1 && asked_bytes==rd.bytes && rd.bytes==AW_VRPlanBlock(&rd.plan->l.t));
            n=frames();
            assert(n>1 && today==1 && grid_plans==1 && holds==1 && held==.5*n && lines==2);as_before();
            printf("%s",strchr(said,'\n')+1);
        }
    }else if(!strcmp(argv[2],"refused")){
        /* the block: none to be had, or more than a plan may take */
        begins(from,over);refuse=1;largest=5000;
        plan_route(&man);
        assert(today==1 && lines==1 && !holds && asked_blocks==(rd.bytes<=RD_BLOCK_MOST));as_before();
        printf("%s",said);
        plan_route(&man);assert(today==2 && lines==1);as_before();     /* not asked again */
    }else if(!strcmp(argv[2],"late")){
        begins(from,over);plan_route(&man);n=frames();
        assert(n==RD_FRAMES && today==1 && holds==1 && lines==2);as_before();
        printf("%s",said);
    }else if(!strcmp(argv[2],"stops")){
        /* a window, a load, his death, another scene: the plan is thrown away, the stage answers with its own frame, and
         * a run that goes on asks again */
        for(k=0;k<4;k++){
            begins(from,over);plan_route(&man);
            memset(&cmd,0,sizeof(cmd));realtime+=.5;assert(rd_hold(&man,&cmd) && rd.plan);
            window_open=k==0;loading=k==1;dead=k==2;if(k==3)strcpy(sv.name,"next");
            cmd.forwardmove=200;assert(!rd_hold(&man,&cmd) && cmd.forwardmove==200);as_before();
            window_open=loading=dead=0;strcpy(sv.name,"here");
            assert(!rd.asked && !today && !holds && lines==1);
            plan_route(&man);assert(rd.plan && rd.plans==2);
            rd_reset();as_before();
        }
    }else if(!strcmp(argv[2],"fights")){
        /* a fight takes the block from a plan; it is planned anew from where he stands after it, RD_PLANS times at most */
        begins(from,over);plan_route(&man);
        for(k=1;;k++){
            memset(&cmd,0,sizeof(cmd));realtime+=.5;
            assert(rd.plans==k && rd.plan->from[0]==20000+40*(k-1));
            assert(rd_hold(&man,&cmd) && rd.plan);
            rd_let_go();as_before();
            man.v.origin[0]+=10;
            cmd.forwardmove=200;assert(rd_hold(&man,&cmd) && !cmd.forwardmove);
            if(!rd.plan)break;
            assert(!today);
        }
        assert(k==RD_PLANS && today==1 && lines==RD_PLANS);as_before();
        assert(!rd_hold(&man,&cmd));
        /* one that planned anew by itself after the fight: one plan, not two */
        begins(from,over);plan_route(&man);rd_let_go();plan_route(&man);assert(rd.plans==2 && !rd.let_go);
        plan_route(&man);assert(!rd.plan && today==1);as_before();
        rd_let_go();assert(!rd.let_go);       /* none searched: a fight changes nothing */
    }else assert(0);
    puts("ok");
    return 0;
}
