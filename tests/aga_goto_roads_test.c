/* The debug walk's half of the plan over the roads that passed in play (engine/aga/src/aw_interact.c, THE ROADS;
 * WALK-STUCK-NEAREST-ROAD-77), run natively as it stands: tests/test_goto_roads.py takes its text from the engine's file
 * (goto_roads_head.h: from the file's start to the run's state; goto_roads_glue.h: the roads' part; goto_roads_frame.h: the
 * run's frame and its holds), the tables' reader, the planner and the local route's rules are the engine's own files, the tables real
 * files in the folder given, every byte read from them counted (linked with --wrap=fread). What the engine round it does is
 * stubbed here, but for the local route's rules, which are the engine's own file on a made-up ground (flat, with walls and
 * an end of what is loaded); every file opened and every block taken is counted and must be given back. Each case ends in
 * an assert or in "ok". tests/test_goto_roads_world.py builds it as a library and gives it a build's real ground
 * (roads_world, below). */
#include <assert.h>
#include <signal.h>
#ifndef ROADS_STUCK   /* tests/aga_goto_stuck_test.c is this file and what a walk needs */
#define Q_snprintf snprintf
#include "goto_roads_head.h"
#endif

/* ---- the engine round it ---- */
double realtime=100;server_t sv;client_static_t cls;int com_fopen_buffer;
static struct {int on;} wp;static struct {struct {int points;} r;} rt;
static char folder[512],said[1<<19];static int lines,opened,helped,inside,window_open,loading,dead;
static int blocks,check_blocks,refuse,refuse_check,asked_blocks;static long asked_bytes;static unsigned long largest;
static double held;static int holds,today;           /* AW_InteractHold's seconds; the plans made as without the roads */
static float grid_at[8][3];static int grid_n,grid_kept,grid_plans,windows;   /* the path grid's route, kept or freed */
static aw_pf_step_t grid_step;static float goal[3];static edict_t man;
static const char *verb(void){return "goto";}
static int falls_back(void){return helped;}
static int outdoors(void){return !inside;}
static int box_up;
static int game_has_keys(void){return !window_open && !loading && !box_up;}
int AW_SceneStarting(void){return loading;}
#define AW_PlayerDead() dead
static unsigned long check_bytes;static char memory[512];static int memories,drops;
/* the check's line of what it held, kept apart from the rest and held to the ledger below: exec's largest free block is
 * LARGEST less what is out. The line of a plan or a check thrown away the same: nothing of it is held then */
static int memory_line(void){
    unsigned long check,round,before_,least,now;int held_blocks,held_files;const char *at=strstr(memory," is thrown away, ");
    if(at){
        assert(sscanf(at," is thrown away, %d blocks and %d files of it still held: the largest free block %lu before it, %lu now",
                      &held_blocks,&held_files,&before_,&now)==4);
        assert(!held_blocks && !held_files && before_==largest && now==largest);
        return ++drops;
    }
    if(sscanf(memory,"goto: roads: the check held %lu bytes and %lu for ways round, given back: the largest free block %lu "
              "before, %lu at the least, %lu now",&check,&round,&before_,&least,&now)!=5)return 0;
    assert(check==check_bytes && before_==largest && now==largest && least==largest-check-round);
    return ++memories;
}
static void say(const char *fmt,...){
    size_t n=strlen(said);va_list ap;
    va_start(ap,fmt);vsnprintf(memory,sizeof(memory),fmt,ap);va_end(ap);
    if(memory_line())return;
    va_start(ap,fmt);vsnprintf(said+n,sizeof(said)-n,fmt,ap);va_end(ap);
    strncat(said,"\n",sizeof(said)-strlen(said)-1);lines++;
}
/* a map 1000 units east and 2000 south of the open world's zero (roads_world: none), a quarter of its scale */
static float map_x=1000,map_y=-2000;
#ifdef ROADS_STUCK
#define MAP_HERE map_named
#else
#define MAP_HERE "here"
#endif
int AW_WorldToSource(const char *map,const float *local,float *out){
    if(strcmp(map,MAP_HERE))return 0;
    out[0]=local[0]*4+map_x;out[1]=local[1]*4+map_y;out[2]=local[2]*4;return 1;
}
int AW_SourceToWorld(const char *map,const float *global,float *out){
    if(strcmp(map,MAP_HERE))return 0;
    out[0]=(global[0]-map_x)/4;out[1]=(global[1]-map_y)/4;out[2]=global[2]/4;return 1;
}
static int opens;static unsigned long read_bytes,probed;
size_t __real_fread(void *b,size_t size,size_t n,FILE *f);
size_t __wrap_fread(void *b,size_t size,size_t n,FILE *f){size_t got=__real_fread(b,size,n,f);read_bytes+=got*size;return got;}
int COM_FOpenFile(char *name,FILE **f){
    char path[600];long size;
    assert(com_fopen_buffer==AW_VS_FILE_BUFFER);
    sprintf(path,"%s/%s",folder,name);
    if(!(*f=fopen(path,"rb")))return -1;
    fseek(*f,0,SEEK_END);size=ftell(*f);fseek(*f,0,SEEK_SET);
    opened++;opens++;
    return (int)size;
}
static int counted_close(FILE *f){assert(f && opened>0);opened--;return fclose(f);}
/* what is taken and given back, in order (the bytes of this machine), and the most held at once */
static struct {const void *at;const char *what;unsigned long size;} kept[4];static char ledger[8192];
static unsigned long live,peak;
static void *took(void *b,const char *what,unsigned long size){
    int k;size_t n=strlen(ledger);
    for(k=0;kept[k].at;k++)assert(k<3);
    kept[k].at=b;kept[k].what=what;kept[k].size=size;live+=size;if(live>peak)peak=live;
    snprintf(ledger+n,sizeof(ledger)-n,"took %s %lu, %lu held\n",what,size,live);
    return b;
}
static void gave_back(const void *b){
    int k;size_t n=strlen(ledger);
    for(k=0;kept[k].at!=b;k++)assert(k<3);
    live-=kept[k].size;kept[k].at=NULL;
    snprintf(ledger+n,sizeof(ledger)-n,"gave back %s %lu, %lu held\n",kept[k].what,kept[k].size,live);
}
static void *counted_malloc(unsigned long size){
    asked_blocks++;asked_bytes=(long)size;
    if(refuse || (refuse_check && size==check_bytes))return NULL;
    blocks++;if(size==check_bytes)check_blocks++;
    return took(malloc(size),size==check_bytes?"the check's":"the plan's",size);
}
static void counted_free(void *b){assert(b && blocks>0);blocks--;gave_back(b);free(b);}
unsigned long AW_FastLargest(void){return largest-live;}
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
/* the ground: a floor everywhere, walls on it (x0 y0 x1 y1, the original's units, the player's box kept clear of them), a
 * rail no one crosses from RAIL to RAIL in x, as thin as it is (RAIL_Y: its two ends, none: it has none), floors raised by
 * STRIP's fifth from its x0 to x1 and y0 to y1 (VOID: nothing there), its sixth their normal (0: level); loaded within LOADED of the player, and not where a floor is asked for from
 * GAP to GAP in x (GAP_Y: but from its one to its other in y) */
static float wall[48][4],loaded,rail[2],rail_y[2],strip[16][6],gap[2],gap_y[2];static int strips;
#define VOID -99999
static int walls,probes,standing,searches,refuse_search,search_blocks;static float reach=10;
static int walled(float x,float y){
    int i;
    x=x*4+1000;y=y*4-2000;
    if(x>rail[0] && x<rail[1] && (rail_y[0]==rail_y[1] || (y>rail_y[0] && y<rail_y[1])))return 1;
    for(i=0;i<walls;i++)if(x+64>wall[i][0] && y+64>wall[i][1] && x-64<wall[i][2] && y-64<wall[i][3])return 1;
    return 0;
}
static int ground_floor(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker){
    float h=19,up=1,gx=x*4+1000,gy=y*4-2000;int i;
    (void)context;probes++;probed++;*blocker=-1;
    if(gx>gap[0] && gx<gap[1] && !(gy>gap_y[0] && gy<gap_y[1]))return AW_LR_UNLOADED;
    for(i=0;i<strips;i++)if(gx>strip[i][0] && gx<strip[i][1] && gy>strip[i][2] && gy<strip[i][3]){
        h+=strip[i][4]/4;if(strip[i][5]>0)up=strip[i][5];
    }
    if(loaded && (fabs(x-man.v.origin[0])>loaded || fabs(y-man.v.origin[1])>loaded))return AW_LR_UNLOADED;
    if(walled(x,y) || top<h){*blocker=0;return AW_LR_SOLID;}
    if(bottom>h)return AW_LR_DROP;
    *z=h;*nz=up;return AW_LR_OPEN;
}
static int ground_sweep(void *context,const float a[3],const float b[3],int *blocker){
    int i;
    (void)context;probes++;probed++;
    for(i=0;i<=16;i++)if(walled(a[0]+(b[0]-a[0])*i/16,a[1]+(b[1]-a[1])*i/16)){*blocker=0;return 0;}
    return 1;
}
static aw_lr_io_t ground={NULL,ground_floor,ground_sweep,NULL};static const aw_lr_fails_t no_fails;
static aw_lr_search_t around;static void *around_block;static float corridor[2][2],corridor_half;
/* what is asked about on the ground: every way of a line that no walk went, the original's units */
static float asked[600][2][3];static int nasked;
void AW_PathfindLineBegin(edict_t *p,aw_lr_line_t *l,const float (*way)[3],const unsigned char *marks,int points,
                          float near_end,float level){
    int k,e;
    assert(p==&man && marks);
    for(k=0;k+1<points;k++)if(!(marks[k]&AW_LR_LINE_OPEN)){
#ifdef ROADS_STUCK
        nasked=0;                            /* a whole walk's: not kept */
#endif
        assert(nasked<600);
        for(e=0;e<2;e++)assert(AW_WorldToSource(sv.name,way[k+e],asked[nasked][e]));
        nasked++;
    }
    AW_LocalLineBegin(l,&ground,way,marks,points,near_end,level);
}
int AW_PathfindLineRun(edict_t *p,aw_lr_line_t *l){assert(p==&man);return AW_LocalLineRun(l,AW_LR_FRAME_TRACES);}
void AW_PathfindLocalDrops(float most,float look,float lo,float hi){(void)look;(void)lo;(void)hi;assert(!most);}
void AW_PathfindLocalSwim(int on,float surface){(void)surface;assert(!on);}
void AW_PathfindLocalCorridor(const float *a,const float *b,float half){
    corridor_half=a && b?half:0;
    if(corridor_half){corridor[0][0]=a[0];corridor[0][1]=a[1];corridor[1][0]=b[0];corridor[1][1]=b[1];}
}
int AW_PathfindLocalBegin(edict_t *p,const float to[3],int level,float near_end,int k,const float *start){
    assert(p==&man && start);
    if(refuse_search)return 0;
    if(!around_block){
        around_block=took(malloc(AW_LocalSearchBytes(AW_LocalSize(1))),"the search's",AW_LocalSearchBytes(AW_LocalSize(1)));
        search_blocks++;
    }
    searches++;
    AW_LocalSearchBegin(&around,around_block,AW_LocalSize(k),AW_LocalSpacing(k),start,to,level,near_end,&ground,&no_fails,
                        realtime);
    if(corridor_half)AW_LocalSearchCorridor(&around,corridor[0],corridor[1],corridor_half);
    return 1;
}
int AW_PathfindLocalRun(void){return AW_LocalSearchRun(&around,AW_LR_FRAME_TRACES);}
const aw_lr_search_t *AW_PathfindLocal(void){return around_block?&around:NULL;}
unsigned long AW_PathfindLocalBytes(void){return AW_LocalSearchBytes(AW_LocalSize(1));}
void AW_PathfindLocalLooks(int most){AW_LocalSearchLooks(&around,most);}
int AW_PathfindLocalNotThere(void){return around_block?AW_LocalSearchNotThere(&around):0;}
void AW_PathfindLocalFree(void){if(around_block){gave_back(around_block);free(around_block);search_blocks--;}around_block=NULL;}
void AW_PathfindFailsAside(int on){(void)on;}   /* no stalls are remembered here */
void AW_PathfindBlockerName(int blocker,char *out,int size){(void)blocker;snprintf(out,size,"the map");}
static float lr_target_reach(edict_t *p,const float *to){assert(p==&man && to==goal);return reach;}
static void plan_route(edict_t *p);
#define fclose counted_close
#define malloc counted_malloc
#define free counted_free
static const char *died_words(void){return "the player died (last hurt 1.0 s before: a rat)";}
#include "goto_roads_glue.h"
#ifndef ROADS_STUCK
static void rs_on(edict_t *p){(void)p;assert(0);}   /* a stuck walk's: none here */
static void rs_stale(void){assert(0);}
static const char *rs_spent(void){return NULL;}
#endif
#undef fclose
#undef malloc
#undef free
#ifndef ROADS_STUCK
/* the plan as without the roads, and the place it asks for them at */
static void plan_route(edict_t *p){
    if(rd_ask(p,goal))return;
    today++;
}
#endif

/* ---- the run's own frame, ix_frame as it stands, and two of the holds before the roads' ---- */
static int down_now,box_up,stages,failed;static unsigned long spawns;
void (*aw_interact_frame)(usercmd_t *cmd);
unsigned long AW_MwscriptServerSpawns(void){return spawns;}
const char *AW_RemoteScreen(void){return box_up?"messagebox":"game";}
int AW_PathfindTrailAdd(edict_t *p){assert(p==&man);return 0;}
#ifndef ROADS_STUCK
static struct {double best_at;} *rv;
static edict_t *player(void){return &man;}
static int player_down(void){return down_now;}
static int here(float *out){(void)out;return 0;}
static void stage(int s){ix.stage=s;}
static void fail(const char *reason,const char *fmt,...){(void)reason;(void)fmt;failed++;}
#endif
static int fb_hold(usercmd_t *cmd){(void)cmd;return 0;}
#define STAGE(name) static void name(edict_t *p){assert(p==&man);stages++;}
#define STAGE_CMD(name) static void name(edict_t *p,usercmd_t *cmd){(void)cmd;assert(p==&man);stages++;}
STAGE(tp_frame) STAGE(face_frame) STAGE(movers_frame)
STAGE_CMD(used_frame) STAGE_CMD(walk_frame) STAGE_CMD(route_frame) STAGE_CMD(orbit_frame) STAGE_CMD(side_frame) STAGE_CMD(jump_frame)
STAGE_CMD(magic_frame) STAGE_CMD(far_frame) STAGE_CMD(door_frame) STAGE_CMD(fly_plan_frame) STAGE_CMD(fly_frame)
#ifndef ROADS_STUCK
STAGE(keys_frame) STAGE_CMD(local_frame) STAGE_CMD(rv_frame) STAGE_CMD(cross_frame)
#else
static void keys_frame(edict_t *p);static void local_frame(edict_t *p,usercmd_t *cmd);
static void cross_frame(edict_t *p,usercmd_t *cmd);
#endif
#include "goto_roads_frame.h"
/* one frame of the run: 1 when it did not come to its stage */
static int held_by(usercmd_t *cmd){int was=stages;ix_frame(cmd);return stages==was;}

/* ---- the cases ---- */
/* what frames cost: the probes of the ground, the bytes the tables' readers read, the files opened; FIRST the frame the run
 * asks in, MOST of those after it, ALL of a run's together */
typedef struct {int probes,opens;unsigned long read;} cost_t;
static cost_t first,most,all;
static void frame_from(void){probes=opens=0;read_bytes=0;}
static void frame_to(cost_t *c){
    all.probes+=probes;all.opens+=opens;all.read+=read_bytes;
    if(probes>c->probes)c->probes=probes;
    if(opens>c->opens)c->opens=opens;
    if(read_bytes>c->read)c->read=read_bytes;
}
static byte before[sizeof(ix)];static usercmd_t cmd_;
static void local_of(const float *global,float *out){assert(AW_SourceToWorld("here",global,out));}
static void begins(const float *from,const float *to){
    memset(&ix,0,sizeof(ix));rd_reset();
    ix.path=1;ix.stage=IX_WALK;ix.stage_at=99;ix.walked=7;ix.walk.best_at=98;
    strcpy(sv.name,"here");strcpy(ix.scene,"here");cls.signon=SIGNONS;
    man.v.mins[2]=-24;man.v.maxs[2]=32;
    local_of(from,man.v.origin);local_of(to,goal);goal[2]+=man.v.mins[2];
    spawns++;down_now=box_up=stages=failed=drops=0;memset(&first,0,sizeof(first));memset(&most,0,sizeof(most));memset(&all,0,sizeof(all));
    said[0]=0;ledger[0]=0;assert(!live);peak=0;lines=0;held=0;holds=today=grid_plans=0;asked_blocks=0;searches=nasked=0;check_bytes=sizeof(rd_check_t);
    memcpy(before,&ix,sizeof(ix));
}
/* nothing of the run's own is another than before; no file open, no block and no grid route kept */
static void nothing_kept(void){
    assert(!opened && !blocks && !grid_kept && !rd.plan && !rd.check && !rd.f && !rd.s && !search_blocks && !corridor_half && !live);
}
static void as_before(void){assert(!memcmp(before,&ix,sizeof(ix)));nothing_kept();}
static void no(void){assert(!rd_ask(&man,goal));as_before();}
/* the frames of a plan, half a second each, until the run plans as without the roads: how many */
static int frames(void){
    usercmd_t cmd;int n=0;
    while(rd.plan || rd.check){
        assert(opened==2 && blocks==1 && !(rd.plan && (rd.check || search_blocks)) && !grid_kept && !today);
        frame_from();standing++;
        memset(&cmd,0,sizeof(cmd));cmd.forwardmove=200;cmd.sidemove=cmd.upmove=3;
        realtime+=.5;n++;assert(n<5000);
        assert(held_by(&cmd));
        assert(!cmd.forwardmove && !cmd.sidemove && !cmd.upmove);
        assert(probes<AW_LR_FRAME_TRACES+AW_LR_LINE_PROBES);frame_to(&most);
    }
    memset(&cmd,0,sizeof(cmd));cmd.forwardmove=200;
    assert(!held_by(&cmd) && cmd.forwardmove==200);      /* the walk's own frames again, untouched */
    return n;
}

static const float from[3]={20000,19850,76},over[3]={23000,19850,76},walked[3]={23000,20050,76},beside[3]={20000,20050,76};
static const float off[3]={-20000,-20000,76},off_too[3]={-17000,-20000,76};

/* the way checked: along road_a 2000 to the east as it was walked, over a join of 200 to road_b, against its walk 1980 to the
 * north, 300 to the first and from the last (tests/test_goto_roads.py) */
static const float here_[3]={20000,19700,76},there[3]={22500,21980,76};
/* nothing is refused twice: what was found shut is in no later plan */
static int refused_once(void){
    int a,b;
    for(a=0;a<rd.nrefused;a++)for(b=0;b<a;b++)if(!memcmp(&rd.refused[a],&rd.refused[b],sizeof(rd.refused[a])))return 0;
    return 1;
}
static void walled_at(float x0,float y0,float x1,float y1){
    wall[walls][0]=x0;wall[walls][1]=y0;wall[walls][2]=x1;wall[walls][3]=y1;walls++;
}
static void nothing_at(float x0,float y0,float x1,float y1){
    strip[strips][0]=x0;strip[strips][1]=x1;strip[strips][2]=y0;strip[strips][3]=y1;strip[strips][4]=VOID;
    strip[strips++][5]=0;
}
static void asks(void){realtime=100;frame_from();plan_route(&man);frame_to(&first);assert(!probes && opens<=2);}
static int checked(void){int n;asks();assert(rd.plan);n=frames();as_before();return n;}
/* he goes on to the end of what was found open and the check goes on from there (RD_FOLLOW): how often until it ends */
static int nearer(void){
    int n=0;float was[3];
    while(rd.more){
        assert(n++<20);
        VectorCopy(rd.spot,was);assert(AW_SourceToWorld(rd.scene,rd.spot,man.v.origin));
        today=0;memset(&cmd_,0,sizeof(cmd_));cmd_.forwardmove=200;realtime+=.5;
        assert(held_by(&cmd_) && !cmd_.forwardmove && !today);
        frames();as_before();assert(today==1 || rd.plans>1);
        assert(!rd.more || fabs(rd.spot[0]-was[0])>RD_THERE/2 || fabs(rd.spot[1]-was[1])>RD_THERE/2);
        assert(!rd.more || rd.next.kind!=AW_VR_GO_EXIT || !(rd.gone>rd.paid));
    }
    return n;
}

/* a run on ground of the caller's, one frame after another until it plans as without the roads: from a player's place to
 * the use box of a door whose lower edge and middle TO is (the original's global units), used from within NEAR of this
 * map's units. The tables in TABLES. What the run said into OUT; what it ends with into END: 1 all of the way over the
 * roads open, the pieces open, the plans, the refusals, the frames it stood, the most bytes held at
 * once, how often the check went on from nearer by; the runs of the way into RUNS. WALKS: he goes on to the end of what was
 * found open and the check goes on from there, as often as there is more. roads_world_ledger: every block it took and
 * gave back; roads_world_man: where he stands, this map's units */
const char *roads_world_ledger(void){return ledger;}
const float *roads_world_man(void){return man.v.origin;}
/* what its frames cost: the bytes read in the one it asked in; the most probes, bytes read and files opened in one after it;
 * the bytes read and the files opened in all of them */
void roads_world_cost(int *out){
    out[0]=(int)first.read;out[1]=most.probes;out[2]=(int)most.read;out[3]=most.opens;out[4]=(int)all.read;out[5]=all.opens;
}
static int (*floor_of)(void *,float,float,float,float,float *,float *,int *);
static int (*sweep_of)(void *,const float *,const float *,int *);
static int counted_floor(void *context,float x,float y,float top,float bottom,float *z,float *nz,int *blocker){
    probes++;probed++;return floor_of(context,x,y,top,bottom,z,nz,blocker);
}
static int counted_sweep(void *context,const float a[3],const float b[3],int *blocker){
    probes++;probed++;return sweep_of(context,a,b,blocker);
}
int roads_world(int (*on_floor)(void *,float,float,float,float,float *,float *,int *),
                int (*on_sweep)(void *,const float *,const float *,int *),const char *tables,const float *from_,
                const float *to,float near_,int walks,char *out,int size,int *end,int *runs){
    int k,on=0;
    floor_of=on_floor;sweep_of=on_sweep;ground.floor=counted_floor;ground.sweep=counted_sweep;map_x=map_y=0;reach=near_;largest=999999;standing=0;
    strcpy(folder,tables);
    begins(from_,to);goal[2]-=man.v.mins[2];ix.plan_box=1;memcpy(before,&ix,sizeof(ix));
    asks();
    frames();as_before();
    if(walks)on=nearer();
    strncpy(out,said,size-1);out[size-1]=0;
    end[0]=rd.whole;end[1]=rd.open;end[2]=rd.plans;end[3]=rd.nrefused;end[4]=standing;end[5]=(int)peak;end[6]=on;
    for(k=0;k<rd.nruns;k++){runs[2*k]=rd.runs[k].from;runs[2*k+1]=rd.runs[k].to;}
    return rd.nruns;
}

/* a check that stops the case: what the run had said by then */
static void stopped(int signal_){(void)signal_;fputs(said,stderr);}

#ifndef ROADS_STUCK
int main(int argc,char **argv){
    static const float near_by[3]={22048,19850,76},far[3]={22049,19850,76};int k,n;usercmd_t cmd;
    signal(SIGABRT,stopped);
    assert(argc==3);
    strcpy(folder,argv[1]);largest=999999;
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
            else{assert(rd_ask(&man,goal) && opened==2 && blocks==1);rd_reset();as_before();}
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
            /* over the roads its ground is checked too: a second hold, and a line of what is open */
            assert(n>1 && today==1 && grid_plans==1 && holds==(k<2?2:1) && held==.5*n && lines==(k<2?3:2));as_before();
            assert(rd.nruns==(k<2) && rd.whole==(k<2) && rd.open==(k<2?3:0));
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
            memset(&cmd,0,sizeof(cmd));realtime+=.5;assert(held_by(&cmd) && rd.plan);
            window_open=k==0;loading=k==1;dead=k==2;if(k==3)strcpy(sv.name,"next");
            cmd.forwardmove=200;assert(!held_by(&cmd) && cmd.forwardmove==200);as_before();
            window_open=loading=dead=0;strcpy(sv.name,"here");
            assert(!rd.asked && !today && !holds && lines==1 && drops==1 && rd.let_go==(k<3));
            plan_route(&man);assert(rd.plan && rd.plans==2 && !rd.let_go);
            rd_reset();as_before();
        }
    }else if(!strcmp(argv[2],"fights")){
        /* a fight takes the block from a plan; it is planned anew from where he stands after it, RD_PLANS times at most */
        begins(from,over);plan_route(&man);
        for(k=1;;k++){
            memset(&cmd,0,sizeof(cmd));realtime+=.5;
            assert(rd.plans==k && rd.plan->from[0]==20000+40*(k-1));
            assert(held_by(&cmd) && rd.plan);
            rd_drop("a fight");as_before();
            man.v.origin[0]+=10;
            cmd.forwardmove=200;assert(held_by(&cmd) && !cmd.forwardmove);
            if(!rd.plan)break;
            assert(!today);
        }
        assert(k==RD_PLANS && today==1 && lines==RD_PLANS);as_before();
        assert(!held_by(&cmd));
        /* one that planned anew by itself after the fight: one plan, not two */
        begins(from,over);plan_route(&man);rd_drop("a fight");plan_route(&man);assert(rd.plans==2 && !rd.let_go);
        plan_route(&man);assert(!rd.plan && today==1);as_before();
        rd_drop("a fight");assert(!rd.let_go);   /* none searched: a fight changes nothing */
    }else if(!strcmp(argv[2],"open")){
        /* all of it open: the pieces in their order, the walls on a stretch a walk went that way not asked about */
        begins(here_,there);n=checked();
        assert(rd.whole && rd.open==5 && rd.nruns==2 && !rd.nrefused && rd.plans==1 && today==1 && !searches && lines==3);
        assert(n>5 && holds==2 && held==.5*n && memories==1);
        printf("%s",said);
        begins(here_,there);walled_at(20900,19000,20950,21000);checked();
        assert(rd.whole && rd.open==5 && rd.plans==1 && !searches);
        /* a post on the join: gone round */
        walls=0;walled_at(22090,19980,22110,20020);begins(here_,there);checked();
        assert(rd.whole && rd.open==5 && rd.plans==1 && searches==1 && memories==3);
        printf("%s",strstr(said,"checked on"));
    }else if(!strcmp(argv[2],"names")){
        /* dbg roads names: the routes told before the ground is checked, in the check's own block and in frames of their own:
         * the check after them is the same, frame for frame, and nothing is told with the switch off */
        int looked,frames_off;
        begins(here_,there);frames_off=checked();looked=rd.looked;assert(!strstr(said,"the routes of that way"));
        rd_names_on=1;
        begins(here_,there);n=checked();
        assert(rd.whole && rd.open==5 && rd.plans==1 && today==1 && rd.looked==looked && n>frames_off && n<frames_off+20);
        assert(held==.5*n && blocks==0 && asked_blocks==2);
        printf("%s",strchr(strchr(said,'\n')+1,'\n')+1);
        begins(there,here_);checked();assert(rd.whole);
        printf("%s",strchr(strchr(said,'\n')+1,'\n')+1);
        /* the way without the roads has none to tell */
        begins(beside,walked);checked();assert(rd.way==AW_VR_WAY_TODAY && !strstr(said,"the routes of that way"));
        /* a window while they are told: thrown away as in the check, and told again with the next plan */
        begins(here_,there);plan_route(&man);
        for(k=0;!rd.check || rd.check->w.names.frames<2;k++){memset(&cmd,0,sizeof(cmd));assert(k<900 && held_by(&cmd));}
        assert(rd.check->naming);window_open=1;memset(&cmd,0,sizeof(cmd));assert(!held_by(&cmd) && drops==1);as_before();
        window_open=0;said[0]=0;plan_route(&man);frames();as_before();assert(rd.whole && strstr(said,"the routes of that way"));
        rd_names_on=0;
    }else if(!strcmp(argv[2],"damaged")){
        /* a cell of the walks that no longer is what was written: found when its names are asked for, or its ground is checked */
        for(k=0;k<2;k++){
            rd_names_on=!k;rd.table=0;begins(here_,there);checked();
            assert(rd.table==-1 && !rd.nruns && !rd.open && !rd.whole && rd.looked==k*rd.looked && today==1);
            assert(!strstr(said,"the routes of that way") && strstr(said,"none to plan over this session (route-roads.lut: "));
        }
    }else if(!strcmp(argv[2],"slow")){
        /* built with few frames for them: what was not told is said to be so, and the ground is checked all the same */
        rd_names_on=1;begins(here_,there);checked();
        assert(rd.whole && rd.open==5 && today==1);
        printf("%s",said);
    }else if(!strcmp(argv[2],"join")){
        /* the join shut: refused that way alone, planned again without it */
        begins(here_,there);walled_at(22090,19300,22110,20700);checked();
        assert(rd.nrefused && rd.refused[0].kind==AW_VR_NO_JOIN && rd.plans>1 && refused_once() && today==1);
        printf("%s",said);
    }else if(!strcmp(argv[2],"short")){
        /* a join of 20 with a rail across its middle, there and back: the way round is found from where he stands, no step
         * of it made, within a search's reach of the place behind the rail. Shut that way, and planned again without it */
        for(k=0;k<2;k++){
            rail[0]=22008;rail[1]=22012;begins(k?there:here_,k?here_:there);checked();rail[0]=rail[1]=0;
            printf("%s",said);
            assert(!rd.whole && rd.nrefused && rd.refused[0].kind==AW_VR_NO_JOIN && refused_once() && today==1);
            begins(k?there:here_,k?here_:there);checked();          /* no rail */
            assert(rd.whole && rd.open==5 && !searches && !rd.nrefused && rd.plans==1);
        }
    }else if(!strcmp(argv[2],"shorter")){
        /* a join of 200, a rail in the last 8 of it: the way round goes all the way there and ends before the rail */
        for(k=0;k<2;k++){
            rail[0]=k?22002:22194;rail[1]=rail[0]+4;begins(k?there:here_,k?here_:there);checked();
            printf("%s",said);
            assert(!rd.whole && rd.nrefused && rd.refused[0].kind==AW_VR_NO_JOIN && refused_once() && today==1);
            /* the rail with two ends: the same search goes on and comes to the place from behind it */
            rail_y[0]=19940;rail_y[1]=20060;begins(k?there:here_,k?here_:there);checked();
            rail[0]=rail[1]=rail_y[0]=rail_y[1]=0;
            printf("%s",said);
            assert(rd.whole && rd.open==5 && searches==1 && !rd.nrefused && rd.plans==1);
        }
        /* two steps up to 48 over the place, and the place at their foot: no one gets down to it from there */
        for(k=0;k<2;k++){
            strips=2;
            for(n=0;n<2;n++){
                strip[n][0]=n?22130:22080;strip[n][1]=22196;strip[n][2]=k?19940:-90000;strip[n][3]=k?20060:90000;
                strip[n][4]=24;strip[n][5]=0;
            }
            begins(here_,there);checked();strips=0;
            printf("%s",said);
            if(k)assert(rd.whole && rd.open==5 && searches==1 && !rd.nrefused);
            else assert(!rd.whole && rd.nrefused && rd.refused[0].kind==AW_VR_NO_JOIN && today==1);
        }
    }else if(!strcmp(argv[2],"longer")){
        /* the way round the rail with what is left from the search's end to the place: 432 and 24, the most there may be; with
         * the rail 2 longer 450 and 24, too long */
        for(k=0;k<2;k++){
            rail[0]=22194;rail[1]=22198;rail_y[0]=19844-2*k;rail_y[1]=20156+2*k;begins(here_,there);checked();
            rail[0]=rail[1]=rail_y[0]=rail_y[1]=0;
            printf("%s",said);
            if(!k)assert(rd.whole && rd.open==5 && !rd.nrefused);
            else assert(!rd.whole && rd.nrefused && rd.refused[0].kind==AW_VR_NO_JOIN && strstr(said,"474 long, 456 at most"));
        }
    }else if(!strcmp(argv[2],"ledge")){
        /* the join on a way 32 wide, nothing on both sides, and on it, between two points of the search's lattice, a floor
         * no one stands on: he slides off. The lattice steps over it: no way for that; with an end to the empty places, the
         * way round them */
        for(k=0;k<4;k++){
            float y=k>1?60:90000;
            strips=3;memset(strip,0,sizeof(strip));
            for(n=0;n<3;n++){strip[n][0]=n==2?22100:22040;strip[n][1]=n==2?22124:22160;}
            strip[0][2]=20000-y;strip[0][3]=19984;strip[1][2]=20016;strip[1][3]=20000+y;strip[0][4]=strip[1][4]=VOID;
            strip[2][2]=19984;strip[2][3]=20016;strip[2][5]=.5f;
            begins(k&1?there:here_,k&1?here_:there);checked();strips=0;
            printf("%s",said);
            if(k>1)assert(rd.whole && rd.open==5 && searches==1 && !rd.nrefused);
            else assert(!rd.whole && rd.nrefused && rd.refused[0].kind==AW_VR_NO_JOIN && today==1);
        }
    }else if(!strcmp(argv[2],"unknown")){
        /* no collision loaded where a ledge is looked for between two steps, and everywhere else: not known, so neither
         * open nor shut */
        for(k=0;k<2;k++){
            gap[0]=k?22190:22006;gap[1]=gap[0]+4;begins(k?there:here_,k?here_:there);checked();gap[0]=gap[1]=0;
            printf("%s",said);
            assert(!rd.whole && rd.open==2 && !rd.nrefused && rd.plans==1 && today==1);
        }
        /* ... and on a way round a post, between two points of the search's lattice */
        gap[0]=22102;gap[1]=22106;gap_y[0]=19990;gap_y[1]=20010;walled_at(22090,19980,22110,20020);
        begins(here_,there);checked();gap[0]=gap[1]=gap_y[0]=gap_y[1]=0;walls=0;
        printf("%s",said);
        assert(!rd.whole && rd.open==2 && !rd.nrefused && rd.plans==1 && searches==1 && today==1);
    }else if(!strcmp(argv[2],"back")){
        /* the road shut where the way goes against its walk: refused that way alone, at that place */
        begins(here_,there);walled_at(21200,21300,23200,21340);checked();
        assert(rd.nrefused && rd.refused[0].kind==AW_VR_NO_ROAD && rd.plans>1 && refused_once() && today==1);
        assert(rd.refused[0].to==rd.refused[0].from-1);
        printf("%s",said);
    }else if(!strcmp(argv[2],"exits")){
        /* the target behind a rail, the road on a strip along it with nothing on its other side: each place's way to it
         * refused, as many plans as a run makes, then as without the roads */
        {static const float half_way[3]={22500,21650,76};begins(here_,half_way);}
        rail[0]=22240;rail[1]=22244;
        nothing_at(19000,20080,22190,99999);
        checked();rail[0]=rail[1]=0;strips=0;
        assert(rd.plans==RD_PLANS && rd.nrefused==RD_PLANS && refused_once() && !rd.nruns && !rd.open && !rd.whole && today==1);
        /* both tables opened and read through once for the six plans and their six checks, in the frame the run asked in */
        assert(first.opens==2 && !most.opens && all.opens==2 && grid_plans==RD_PLANS);
        assert(first.read>=AW_VS_HEADER+AW_VR_HEADER && most.read && most.probes>=AW_LR_FRAME_TRACES);
        for(k=0;k<rd.nrefused;k++)assert(rd.refused[k].kind==AW_VR_NO_EXIT);
        no();                                                               /* and not asked again */
        printf("%s",said);
    }else if(!strcmp(argv[2],"untold")){
        /* the target walled in on open ground: the search has used its probes before it was everywhere it could go. That is
         * not known, so not refused; what of the way was open is said */
        begins(here_,there);
        walled_at(22330,21830,22670,21850);walled_at(22330,22110,22670,22130);
        walled_at(22330,21830,22350,22130);walled_at(22650,21830,22670,22130);
        checked();walls=0;
        printf("%s",said);
        assert(!rd.whole && !rd.nrefused && rd.plans==1 && rd.open==4 && searches==1 && today==1);
    }else if(!strcmp(argv[2],"floors")){
        /* a person or a point 50 over the road is not reached under it; what only its side counts of is */
        begins(here_,there);goal[2]+=50;checked();assert(rd.whole && rd.plans==1);
        for(k=0;k<3;k++){
            begins(here_,there);goal[2]+=50;
            if(k==0)ix.being=1;
            if(k==1)ix.plan_box=1;
            if(k==2){ix.spot=1;goal[2]-=man.v.mins[2];}
            memcpy(before,&ix,sizeof(ix));
            /* the ground round it small enough for the search to have been all over it */
            nothing_at(22040,20080,22190,99999);nothing_at(22210,20080,99999,21900);nothing_at(22040,22100,99999,99999);
            nothing_at(22530,21800,99999,22200);
            checked();strips=0;assert(!rd.whole && rd.nrefused && rd.refused[0].kind==AW_VR_NO_EXIT);
            assert(strstr(said,"it comes by 50 under it"));
        }
    }else if(!strcmp(argv[2],"exact")){
        /* every way asked about, there and back: from one walk's own place to another's */
        for(k=0;k<2;k++){
            begins(k?there:here_,k?here_:there);checked();
            assert(rd.whole && rd.nruns==2 && !rd.nrefused && rd.plans==1);
            for(n=0;n<nasked;n++)
                printf("%d %.0f %.0f %.0f %.0f %.0f %.0f\n",k,asked[n][0][0],asked[n][0][1],asked[n][0][2],asked[n][1][0],
                       asked[n][1][1],asked[n][1][2]);
        }
    }else if(!strcmp(argv[2],"between")){
        /* a rail where one walk ended and another goes on, 38 further: shut that way, there and back; what stands on the
         * road a walk went is not asked about */
        for(k=0;k<2;k++){
            rail[0]=21010;rail[1]=21034;begins(k?there:here_,k?here_:there);checked();rail[0]=rail[1]=0;
            assert(rd.nrefused && rd.refused[0].kind==AW_VR_NO_ROAD && rd.refused[0].from==k && rd.refused[0].to==!k);
            assert(refused_once());
            printf("%s",said);
        }
        walled_at(20500,19000,20502,21000);begins(here_,there);checked();
        assert(rd.whole && rd.plans==1 && !searches);
    }else if(!strcmp(argv[2],"far")){
        /* the ground is loaded near the player only: open up to there, and no farther */
        begins(here_,there);loaded=350;checked();
        assert(!rd.whole && rd.open==2 && rd.nruns==2 && !rd.nrefused && rd.plans==1 && today==1);
        printf("%s",said);
        /* a wall, and past it ground not loaded: not shut for that */
        begins(here_,there);loaded=530;walled_at(22090,19900,22110,20700);checked();
        assert(!rd.whole && rd.open==2 && !rd.nrefused && rd.plans==1 && searches);
    }else if(!strcmp(argv[2],"off")){
        /* RD_FOLLOW 0: where a check ended is kept, and nothing goes on from there */
        begins(here_,there);loaded=350;checked();assert(rd.more && rd.open==2);n=lines;
        assert(AW_SourceToWorld("here",rd.spot,man.v.origin) && rd_there(&man));
        memset(&cmd,0,sizeof(cmd));cmd.forwardmove=200;
        assert(!held_by(&cmd) && cmd.forwardmove==200 && rd.more && lines==n);as_before();
    }else if(!strcmp(argv[2],"nearer")){
        /* the ground loaded near the player only, wherever he is: the join, and the road against its walk, from the place it
         * was not loaded at; the same way as with all of it loaded, planned once */
        begins(here_,there);loaded=350;checked();
        assert(rd.more && rd.open==2 && rd.next.kind==AW_VR_GO_JOIN && rd.spot[0]==22000 && rd.spot[1]==20000);
        printf("%s",said);said[0]=0;
        n=nearer();assert(n>=2 && rd.whole && rd.open==5 && rd.nruns==2 && rd.plans==1 && !rd.nrefused && memories==n+1);
        printf("%s",said);
        /* not before he is there, on that floor, with the keys his; never after a load, of the same scene or another */
        for(k=0;k<3;k++){
            begins(here_,there);checked();assert(rd.more && AW_SourceToWorld("here",rd.spot,man.v.origin));
            loading=k==0;if(k==1)strcpy(sv.name,"next");
            spawns+=k==2;
            memset(&cmd,0,sizeof(cmd));assert(!held_by(&cmd) && !rd.check && !rd.more && !drops);
            loading=0;strcpy(sv.name,"here");assert(!held_by(&cmd));
        }
        begins(here_,there);checked();
        for(k=0;k<5;k++){
            assert(AW_SourceToWorld("here",rd.spot,man.v.origin));
            if(k==0)man.v.origin[0]+=17;
            if(k==1)man.v.origin[2]+=17;
            window_open=k==2;dead=k==3;
            memset(&cmd,0,sizeof(cmd));assert(held_by(&cmd)==(k==4) && !!rd.check==(k==4) && rd.more==(k<4));
            window_open=dead=0;
        }
        /* a fight while it goes on: thrown away with the rest, and planned anew */
        rd_drop("a fight");as_before();assert(!rd.more && !rd.nruns && rd.let_go);rd_reset();
        /* no memory for it then: it goes as without the roads */
        begins(here_,there);checked();assert(AW_SourceToWorld("here",rd.spot,man.v.origin));
        refuse_check=1;memset(&cmd,0,sizeof(cmd));assert(!held_by(&cmd) && !rd.more && !rd.nruns && !rd.open);
        refuse_check=0;as_before();
        /* the join shut: found from nearer by and refused; he is near enough to the target by then to go as without them */
        begins(here_,there);rail[0]=22100;rail[1]=22104;checked();assert(rd.more && !rd.nrefused);said[0]=0;
        assert(AW_SourceToWorld("here",rd.spot,man.v.origin));memset(&cmd,0,sizeof(cmd));today=0;
        assert(held_by(&cmd));frames();rail[0]=rail[1]=0;as_before();
        assert(rd.nrefused==1 && rd.refused[0].kind==AW_VR_NO_JOIN && rd.plans==1 && today==1 && !rd.nruns);
        printf("%s",said);
    }else if(!strcmp(argv[2],"parts")){
        /* a target 3500 from the road's end: further than a search reaches. Straight there with nothing in the way, loaded
         * or not; past walls it has to go round, each part of it to where a search from there comes */
        static const float beyond[3]={26500,20100,76},far_off[3]={28500,20100,76},west[3]={14500,19900,76},near_it[3]={23900,20000,76};
        begins(from,beyond);checked();assert(rd.whole && rd.open==3 && !searches);
        begins(from,beyond);loaded=350;checked();n=nearer();
        assert(n>2 && rd.whole && rd.open==3 && !searches && rd.plans==1);
        begins(from,beyond);checked();
        for(k=0;k<3;k++){   /* what is behind him of it */
            assert(rd.more && AW_SourceToWorld("here",rd.spot,man.v.origin));
            if(k){float x=rd.spot[0]-23000,y=rd.spot[1]-20000;assert(rd.gone>0 && fabs(rd.gone-sqrt(x*x+y*y))<1);}
            memset(&cmd,0,sizeof(cmd));today=0;assert(held_by(&cmd));frames();
        }
        rd_reset();
        for(k=0;k<2;k++){
            loaded=k?350:0;walls=0;
            walled_at(23900,18000,23940,20500);walled_at(25200,19700,25240,22500);
            begins(from,beyond);checked();
            assert(!rd.whole && rd.open==2 && !rd.nrefused && searches==(k?0:2) && (k || !around.traces));   /* none run */
            n=nearer();
            printf("%s",said);
            assert(n>1 && rd.whole && rd.open==3 && searches>2 && !rd.nrefused && rd.plans==1);
        }
        /* what is left of what was paid counts for a part of the way to the target, and for the last one of the way to a
         * road (a wall before it); not for the last one to the target: from so near there is no other way over the roads.
         * Too long a way of parts is not known, so not refused */
        for(k=0;k<3;k++){
            const float *to=k==1?beyond:k?from:far_off;
            loaded=0;walls=0;
            if(!k){walled_at(23900,18000,23940,20500);walled_at(25900,19700,25940,22500);}
            if(k==1)walled_at(26200,19300,26240,21000);
            if(k==2)walled_at(19700,19100,19740,20700);
            begins(k<2?from:west,k<2?to:over);checked();
            for(n=0;;n++){
                assert(n<20 && rd.more && AW_SourceToWorld("here",rd.spot,man.v.origin));
                if(rd.gone>0 && (!k || fabs(rd.spot[0]-to[0])<(k==1?1800:2900)))break;
                memset(&cmd,0,sizeof(cmd));today=0;assert(held_by(&cmd));frames();
            }
            rd.paid=rd.gone+(k?100:1500);said[0]=0;nearer();
            printf("%s",said);
            assert(!rd.nrefused && rd.plans==1 && around.goal_inside==!!k);
            if(k==1)assert(rd.whole && rd.open==3);
            else assert(!rd.whole && rd.open==(k?0:2));
        }
        /* a part of the way leads to a wall that goes on past the lattice: what is left of what was paid leads round neither
         * end of it, but all that was paid may from where the way begins. Not known, so not refused */
        walls=0;walled_at(26200,14000,26240,26000);
        begins(from,beyond);checked();
        for(n=0;;n++){
            assert(n<20 && rd.more && AW_SourceToWorld("here",rd.spot,man.v.origin));
            if(rd.gone>0 && fabs(rd.spot[0]-beyond[0])<1800)break;
            memset(&cmd,0,sizeof(cmd));today=0;assert(held_by(&cmd));frames();
        }
        rd.paid=rd.gone+1500;rd.looked=0;said[0]=0;
        nearer();printf("%s",said);
        assert(rd.gone>0 && !rd.whole && rd.open==2 && !rd.nrefused && rd.plans==1 && around.goal_inside && around.edge);
        assert((rd.paid-rd.gone)*AW_MOVE_UNIT_SCALE<=(float)(around.size-4)*around.step-around.start_left);
        /* a place walled in, the way out of it the way he came: no part leads on, and the way is refused */
        walls=0;walled_at(22380,20300,23420,20320);walled_at(22380,19680,23420,19700);
        walled_at(22380,19680,22400,20320);walled_at(23400,19680,23420,20320);
        begins(from,beyond);checked();assert(rd.more && !rd.nrefused);said[0]=0;
        for(n=0;rd.more && !rd.nrefused;n++){
            assert(n<20 && AW_SourceToWorld("here",rd.spot,man.v.origin));
            memset(&cmd,0,sizeof(cmd));today=0;assert(held_by(&cmd));frames();
        }
        as_before();assert(rd.nrefused && rd.refused[0].kind==AW_VR_NO_EXIT);
        printf("%s",said);
        /* ground that is never loaded: as far as it is, and no more is asked there */
        walls=0;gap[0]=24000;gap[1]=24400;begins(from,beyond);checked();assert(rd.more);nearer();
        assert(!rd.whole && rd.open==2 && !rd.nrefused && rd.plans==1);
        printf("%s",said);
        /* ... between two points of a search's lattice, past the end of a wall: as far as the ledges were looked for */
        walled_at(23900,18000,23940,20500);gap[0]=24484;gap[1]=24494;begins(from,beyond);checked();assert(rd.more);
        assert(AW_SourceToWorld("here",rd.spot,man.v.origin));
        memset(&cmd,0,sizeof(cmd));today=0;said[0]=0;assert(held_by(&cmd));frames();
        printf("%s",said);
        assert(around.unlooked && around.looked>1 && around.looked<around.points && rd.more && rd.gone>0);
        assert(rd.spot[0]>23000 && rd.spot[0]<24484 && rd.spot[1]>20500);
        nearer();gap[0]=gap[1]=0;walls=0;assert(!rd.whole && !rd.nrefused && rd.plans==1);
        /* floors no one stands on between the points of the lattice, one after the other, no ledge at any, and a wall to go
         * round: each looked at round about, all of the way from where he stands */
        strips=12;memset(strip,0,sizeof(strip));
        for(n=0;n<strips;n++){
            strip[n][0]=23000+64*n+68;strip[n][1]=strip[n][0]+24;strip[n][2]=-90000;strip[n][3]=90000;strip[n][5]=.5f;
        }
        walls=0;walled_at(23440,19300,23480,20250);
        begins(from,near_it);checked();
        assert(!rd.whole && rd.more && around.unlooked && !rd.nrefused);   /* a walk's own share for them is too small */
        nearer();strips=0;walls=0;
        printf("%s",said);
        assert(rd.whole && rd.open==3 && searches && !around.unlooked && around.ck_traces>AW_LR_LEDGE_TRACES);
    }else if(!strcmp(argv[2],"end")){
        /* the line at the run's end: none without a plan; what was planned beside what he walked since, a teleport left out
         * and a map border no step; the pieces refused, over a run's plans */
        begins(here_,there);rd_said(&man);assert(!lines);
        begins(here_,there);checked();said[0]=0;
        man.v.origin[0]+=5000;rd_walked(&man);                       /* the first frame: where he is from now on */
        for(n=0;n<3;n++){man.v.origin[0]+=30;man.v.origin[1]-=40;man.v.origin[2]+=7;rd_walked(&man);}   /* 200 each */
        man.v.origin[1]+=2000;rd_walked(&man);
        map_x+=8192;man.v.origin[0]-=2048;rd_walked(&man);
        man.v.origin[1]+=25;rd_said(&man);map_x-=8192;
        assert(strstr(said,", 4772 long over them, 792 of it ") && strstr(said,": 700 (the original's units)"));
        printf("%s",said);
        begins(here_,there);rail[0]=22100;rail[1]=22104;checked();rail[0]=rail[1]=0;said[0]=0;
        assert(rd.plans==2 && rd.nrefused==1);
        rd_said(&man);assert(strstr(said,": 2 plans, 1 piece refused, 1 of them join;"));printf("%s",said);
        /* no plan came to its end */
        begins(here_,there);assert(rd_ask(&man,goal));said[0]=0;rd_said(&man);rd_reset();
        assert(strstr(said,"not made to its end"));
        printf("%s",said);
    }else if(!strcmp(argv[2],"memory")){
        /* no memory for the check: not checked, so not walked; none for a way round: open up to there */
        begins(here_,there);refuse_check=1;checked();refuse_check=0;
        assert(!rd.nruns && !rd.open && !rd.whole && rd.plans==1 && today==1 && lines==3);
        printf("%s",said);
        begins(here_,there);refuse_search=1;walled_at(22090,19980,22110,20020);checked();
        assert(!rd.whole && rd.open==2 && !rd.nrefused && today==1);
        printf("%s",strstr(said,"checked on"));
    }else if(!strcmp(argv[2],"frames")){
        /* the checks of all a run's plans together (built with 30 for a run): the first ends, the next is cut off at the
         * 30th, and with none left none is planned */
        begins(here_,there);checked();assert(rd.whole);
        rd.asked=today=0;checked();assert(!rd.whole && !rd.nrefused && rd.plans==2 && rd.looked==30 && today==1);
        printf("%s",said);
        rd.asked=today=0;plan_route(&man);assert(!rd.plan && rd.plans==2 && today==1);as_before();
    }else if(!strcmp(argv[2],"last")){
        /* a check that ends by itself in the run's last frame is no other than with frames left */
        begins(here_,there);checked();assert(rd.looked==RD_LOOKS);
        printf("%s",said);
    }else if(!strcmp(argv[2],"breaks")){
        /* a window, a load, his death, another scene, a fight, in the check, a way round searched or not: thrown away with
         * all it holds, and nothing of it left to walk */
        for(k=0;k<10;k++){
            begins(here_,there);walls=0;
            if(k>4)walled_at(22090,19300,22110,20700);
            plan_route(&man);
            for(n=0;!rd.check || (k>4 && !search_blocks);n++){memset(&cmd,0,sizeof(cmd));assert(n<900 && held_by(&cmd));}
            memset(&cmd,0,sizeof(cmd));cmd.forwardmove=200;
            window_open=k%5==0;loading=k%5==1;dead=k%5==2;if(k%5==3)strcpy(sv.name,"next");
            if(k%5==4){rd_drop("a fight");as_before();assert(rd.let_go && held_by(&cmd) && rd.plan && rd.plans==2);}
            else{
                assert(!held_by(&cmd) && cmd.forwardmove==200);as_before();
                assert(!rd.asked && !rd.nruns && !rd.open && drops==1);
            }
            window_open=loading=dead=0;strcpy(sv.name,"here");rd_reset();as_before();
        }
    }else if(!strcmp(argv[2],"interrupted")){
        /* the run's own frame with the player down or a message box over him, while a plan is searched, a line judged and a way
         * round searched: held, all of it kept, nothing read or probed. Then a load: the same scene anew, begun and done within
         * the hold; that with a frame of the game while it is pending; another scene. The next frame throws all of it away,
         * though the hold still answers that frame; planned anew from where he stands once nothing holds him, but in another
         * scene the stage's own frame first, and no plan of the roads' making after it */
        for(k=0;k<18;k++){
            int box=k&1,at=k/2%3,load=k/6;unsigned long was,was_read;
            begins(here_,there);walls=0;if(at==2)walled_at(22090,19300,22110,20700);
            asks();
            for(n=0;at==0?n<2:at==1?!(rd.check && rd.check->line.points && rd.check->line.state==AW_LR_RUNNING):!search_blocks;n++){
                memset(&cmd,0,sizeof(cmd));realtime+=.5;assert(n<900 && held_by(&cmd));
            }
            assert(blocks==1 && opened==2 && !!rd.plan==(at==0) && search_blocks==(at==2) && !!corridor_half==(at==2));
            was=probed;was_read=read_bytes;down_now=!box;box_up=box;
            for(n=0;n<3;n++){
                memset(&cmd,0,sizeof(cmd));cmd.forwardmove=200;realtime+=.5;assert(held_by(&cmd) && !cmd.forwardmove);
                assert(blocks==1 && opened==2 && search_blocks==(at==2) && probed==was && read_bytes==was_read && !drops);
            }
            assert(box?ix.box_at>0 && ix.boxes==1:ix.down_at>0 && ix.downs==1);
            if(load==1){loading=1;assert(held_by(&cmd));nothing_kept();loading=0;}
            if(load==2)strcpy(sv.name,"next");
            spawns++;man.v.origin[0]+=10;
            assert(held_by(&cmd));nothing_kept();
            assert(drops==1 && !today && !stages && probed==was && read_bytes==was_read && rd.plans==1);
            down_now=box_up=0;
            for(n=0;!rd.plan && !stages;n++){assert(n<3);held_by(&cmd);assert(probed==was && !today);}
            if(load<2){
                assert(rd.plans==2 && rd.plan->from[0]==20040 && opened==2 && !stages);
                frames();nothing_kept();assert(today==1 && (at==2?rd.nrefused>0:rd.whole));
            }else{
                assert(stages==1 && !rd.plan && read_bytes==was_read);nothing_kept();
                stage(IX_CROSS);strcpy(ix.scene,"next");
                assert(!held_by(&cmd) && stages==2 && !today);
                strcpy(sv.name,"here");strcpy(ix.scene,"here");   /* and back: not in the stage it asked in */
                assert(!held_by(&cmd) && stages==3 && !today && !rd.plan);
            }
            rd_reset();nothing_kept();assert(!failed);
        }
    }else if(!strcmp(argv[2],"held")){
        /* the player's box in a wall: no way is refused for it, and no plan made again */
        begins(here_,there);walled_at(19990,19690,20010,19710);checked();
        assert(!rd.whole && !rd.open && !rd.nrefused && rd.plans==1 && today==1);
        printf("%s",strstr(said,"checked on"));
    }else if(!strcmp(argv[2],"moved")){
        /* the way to the road shut: refused from this spot; from another it is asked about anew */
        begins(here_,there);walled_at(18000,19830,22000,19850);
        nothing_at(17000,18000,19900,19900);nothing_at(20100,18000,23000,19900);nothing_at(19900,18000,20100,19600);
        checked();
        assert(rd.nrefused && rd.refused[0].kind==AW_VR_NO_ENTRY);
        n=rd.nrefused;rd.asked=0;rd.plans=0;man.v.origin[0]+=20;assert(rd_ask(&man,goal) && rd.nrefused==n);
        rd_free();rd.asked=0;man.v.origin[0]+=20;assert(rd_ask(&man,goal) && !rd.nrefused);
        rd_reset();as_before();
    }else assert(0);
    puts("ok");
    return 0;
}
#endif
