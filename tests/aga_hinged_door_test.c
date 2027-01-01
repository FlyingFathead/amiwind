/* SPDX-License-Identifier: GPL-2.0-or-later
 * Ordinary hinged doors (engine/aga/src/aw_hinged_door.c) on the engine's
 * own collision (world.c SV_Move, SV_ClipMoveToEntity with a turned brush
 * model, SV_LinkEdict): the table, the 90 degree turn in one second, the
 * prompt, the sounds, locks, reversing, a door that holds when it would turn
 * into the player, and a CHIM placement door through the CHIM hooks; the door
 * in the way of a move for the debug walker (way). */
#include "quakedef.h"
#include "aw_hinged_door.h"
#include "aw_state.h"
#include "aw_inventory.h"
#include "chim/chim.h"
#include <assert.h>
#include <stdarg.h>

server_t sv;server_static_t svs;client_state_t cl;int pr_edict_size;
globalvars_t *pr_global_struct;
void PR_ExecuteProgram(func_t f){(void)f;}
#define VectorSet(v,x,y,z) ((v)[0]=(x),(v)[1]=(y),(v)[2]=(z))
void ClearLink(link_t *l){l->prev=l->next=l;}
void RemoveLink(link_t *l){l->next->prev=l->prev;l->prev->next=l->next;}
void InsertLinkBefore(link_t *l,link_t *before){l->next=before;l->prev=before->prev;l->prev->next=l;l->next->prev=l;}
static edict_t edicts[8];static eval_t refs[8];static client_t client;
char *pr_strings="\0func_wall\0info_null";
#define FUNC_WALL 1
int (*aw_hinged_use)(void);
int (*aw_hinged_hint)(const char **name,const char **action);
float (*aw_hinged_aim)(void);   /* aw_scene.c's in the engine (HUD-TEXTS-OVERLAP-67) */
void (*aw_hinged_spawn)(void);
void (*aw_hinged_tick)(double seconds);
int (*aw_hinged_locked_sound)(void);
int (*aw_load_door_lock)(unsigned reference,int use);
int (*aw_trap_spring)(unsigned reference);   /* aw_inventory.c in the engine */
int (*aw_trap_spring_far)(unsigned reference);   /* aw_inventory.c in the engine (TELEKINESIS-EFFECT-73) */
void (*aw_hinged_reach)(float extra);   /* aw_scene.c's in the engine: the reach Telekinesis adds */
const char *(*aw_trap_armed)(unsigned reference);   /* aw_inventory.c in the engine (the focus box's Trapped line) */
int (*aw_door_focus)(unsigned reference,int *level);   /* aw_scene.c in the engine (DOOR-TRAPS-NOT-SPRUNG-55: a door's box) */
int AW_DoorFocus(unsigned reference,int *level);       /* aw_hinged_door.c, declared there */
int (*aw_lock_pass)(unsigned reference,const char *key);   /* aw_inventory.c in the engine (LOCKED-CONTAINERS-NEVER-OPEN-67) */
int (*aw_owner_holds)(const char *owner,int faction,int rank,const char *global);   /* aw_inventory.c in the engine */
/* aw_security.c in the engine (LOCKPICK-OPEN-67: AW_HingedDoorInit starts it, dbg door security and pick go to it) */
#include "aw_security.h"
static int security_inits,security_commands;
/* LOCK-TRAP-PROMPT-WORDS-75: the player's use a door's lock refused, as aw_security.c is told it */
static int refused_calls;static unsigned refused_ref;
static void count_refused(unsigned reference){refused_calls++;refused_ref=reference;}
void AW_SecurityInit(void){security_inits++;}
void AW_SecurityCommand(int first){assert(first==1);security_commands++;}
/* The player's items: the engine's aw_state.c (linked); the key's catalogue name. */
static void carry_key(int on){AW_StateSet(&aw_state,AW_ITEM,"key_Private Quarters",on);
    assert(AW_StateGet(&aw_state,AW_ITEM,"key_Private Quarters")==on);}
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){
    if(strcmp(id,"key_Private Quarters"))return 0;strcpy(out->name,"Private Quarters Key");return 1;
}
/* a door's open flag as the engine keeps it (aw_state.c in the engine: aw_door_open, set by use_door at the press) */
static int leaf_flag;
static int flag_door(unsigned reference,int set){(void)reference;if(set>=0)leaf_flag=set;return leaf_flag;}
/* a script's lock on one reference (aw_mwhost.c AW_ObjectLockLevel in the engine) */
static unsigned script_ref;static int script_level;
static int script_lock(unsigned reference,int original){return reference==script_ref?script_level:original;}
int (*aw_chim_door_yaw)(unsigned pid,float yaw);
int (*aw_chim_door_clip)(unsigned pid,vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,trace_t *trace);
int (*aw_chim_door_model)(unsigned pid,float origin[3],float mins[3],float maxs[3],float rot[3][3]);
int (*aw_chim_place_shift)(unsigned pid,const float *d,int relink);
int (*aw_chim_place_turn)(unsigned pid,const float *d,float *now);
int (*aw_chim_place_origin)(unsigned pid,float *out);
/* chim/chim_room.c's in the engine (ChimRoom_Adopt, MWSCRIPT-ROTATE-NO-ENTITY-59); a stand-in here */
int (*aw_chim_place_adopt)(unsigned reference,const float *near,unsigned *pid);
int AW_MoverAdopt(unsigned reference,const float *near);
int AW_MoverAngles(unsigned reference,float *out);
int AW_MoverAdoptedCounts(unsigned long out[4]);
int AW_PlacementTouches(unsigned reference,const float *near,edict_t *who,int standing);

static const char *table;
static int opens,started,stopped,last_entity,last_channel;static float last_volume,last_attenuation;
static char last_path[64];static sfx_t sample;static xcommand_t door_command;static char *argv1;
edict_t *EDICT_NUM(int n){assert(n>=0 && n<sv.max_edicts);return &edicts[n];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-edicts);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){return strcmp(name,"aw_ref")?NULL:&refs[e-edicts];}
int COM_FOpenFile(char *path,FILE **f){
    if(strcmp(path,"hinged-doors.txt") || !table){*f=NULL;return -1;}
    opens++;*f=tmpfile();fputs(table,*f);rewind(*f);return (int)strlen(table);
}
sfx_t *S_PrecacheSound(char *name){strcpy(last_path,name);strcpy(sample.name,name);return &sample;}
void S_StartSound(int entnum,int channel,sfx_t *s,vec3_t origin,float volume,float attenuation){
    (void)origin;assert(s==&sample);started++;last_entity=entnum;last_channel=channel;last_volume=volume;last_attenuation=attenuation;
}
void S_StopSound(int entnum,int channel){(void)entnum;assert(channel==6);stopped++;}
float Cvar_VariableValue(char *name){assert(!strcmp(name,"aw_door_sounds"));return 1;}
void Cmd_AddCommand(char *name,xcommand_t f){assert(!strcmp(name,"aw_hinged_door"));door_command=f;}
static char *argv2,*argv3;
int Cmd_Argc(void){return argv3?4:argv2?3:argv1?2:1;}
char *Cmd_Argv(int i){return i==1 && argv1?argv1:i==2 && argv2?argv2:i==3 && argv3?argv3:"";}
void Con_Printf(char *fmt,...){va_list ap;va_start(ap,fmt);vprintf(fmt,ap);va_end(ap);}
void Con_DPrintf(char *fmt,...){(void)fmt;}
void Sys_Error(char *fmt,...){va_list ap;va_start(ap,fmt);vfprintf(stderr,fmt,ap);va_end(ap);exit(2);}
void Host_Error(char *fmt,...){va_list ap;va_start(ap,fmt);vfprintf(stderr,fmt,ap);va_end(ap);exit(3);}
void *Hunk_AllocName(int n,char *name){(void)name;return calloc(1,n);}
int SV_ModelIndex(char *name){(void)name;return 0;}
void AW_BarrierClip(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,edict_t *entity,trace_t *trace){
    (void)start;(void)mins;(void)maxs;(void)end;(void)entity;(void)trace;
}
static char last_subtitle[96];static int subtitles;
void AW_UISubtitle(const char *name,const char *text,double duration){
    (void)name;(void)duration;strncpy(last_subtitle,text,sizeof(last_subtitle)-1);subtitles++;
}

/* A box as a chain of six axial planes: outside each plane is empty. */
typedef struct {mplane_t planes[6];dclipnode_t nodes[6];} box_hull_t;
static void box_hull(hull_t *hull,box_hull_t *b,const vec3_t lo,const vec3_t hi,const vec3_t clip_mins){
    int i;
    memset(b,0,sizeof(*b));memset(hull,0,sizeof(*hull));
    for(i=0;i<6;i++){
        b->planes[i].normal[i/2]=(i&1)?-1:1;b->planes[i].type=3;
        b->planes[i].dist=(i&1)?-lo[i/2]:hi[i/2];
        b->nodes[i].planenum=i;b->nodes[i].children[0]=CONTENTS_EMPTY;
        b->nodes[i].children[1]=i==5?CONTENTS_SOLID:i+1;
    }
    hull->planes=b->planes;hull->clipnodes=b->nodes;hull->firstclipnode=0;hull->lastclipnode=5;
    if(clip_mins)VectorCopy(clip_mins,hull->clip_mins);
}
static vec3_t pmins={-7.32f,-7.12f,-16.625f},pmaxs={7.32f,7.12f,16.625f};
/* The door: local x 0..4 (thickness), y 0..32 (width, hinge at the origin), z 0..48. */
static vec3_t dlo={0,0,0},dhi={4,32,48};
static model_t world,door,wall;static box_hull_t door0,door1,wall0;static mleaf_t leafs[2];
static dclipnode_t empty_node;static mplane_t empty_plane;

static void setup(void){
    vec3_t lo,hi;int i;
    memset(edicts,0,sizeof(edicts));memset(refs,0,sizeof(refs));
    pr_edict_size=sizeof(edict_t);sv.edicts=edicts;sv.max_edicts=8;sv.num_edicts=5;sv.active=true;
    memset(&world,0,sizeof(world));world.type=mod_brush;
    VectorSet(world.mins,-4096,-4096,-4096);VectorSet(world.maxs,4096,4096,4096);
    leafs[1].contents=CONTENTS_EMPTY;world.leafs=leafs;world.nodes=(mnode_t *)&leafs[1];
    empty_plane.normal[2]=1;empty_plane.dist=-9000;empty_plane.type=2;
    empty_node.planenum=0;empty_node.children[0]=empty_node.children[1]=CONTENTS_EMPTY;
    for(i=0;i<3;i++){world.hulls[i].planes=&empty_plane;world.hulls[i].clipnodes=&empty_node;}
    sv.worldmodel=&world;sv.models[1]=&world;
    memset(&door,0,sizeof(door));door.type=mod_brush;door.nummodelsurfaces=6;
    VectorCopy(dlo,door.mins);VectorCopy(dhi,door.maxs);
    box_hull(&door.hulls[0],&door0,dlo,dhi,NULL);
    VectorAdd(dlo,pmins,lo);VectorAdd(dhi,pmaxs,hi);box_hull(&door.hulls[1],&door1,lo,hi,pmins);
    sv.models[2]=&door;
    SV_ClearWorld();
    edicts[0].v.modelindex=1;edicts[0].v.solid=SOLID_BSP;edicts[0].v.movetype=MOVETYPE_PUSH;
    /* 1: an unlocked hinged door at the origin, closed yaw 0 */
    edicts[1].v.classname=FUNC_WALL;edicts[1].v.modelindex=2;edicts[1].v.solid=SOLID_BSP;
    edicts[1].v.movetype=MOVETYPE_PUSH;VectorCopy(dlo,edicts[1].v.mins);VectorCopy(dhi,edicts[1].v.maxs);refs[1]._float=100;
    /* 3: a locked door far east; 4: the census hall door (lock level 100; the story holds its lock) */
    edicts[3]=edicts[1];VectorSet(edicts[3].v.origin,300,0,0);refs[3]._float=200;
    edicts[4]=edicts[1];VectorSet(edicts[4].v.origin,-300,0,0);refs[4]._float=172860;
    for(i=1;i<5;i++)if(i!=2)SV_LinkEdict(&edicts[i],false);
    /* 2: the player, standing east of the door's middle, looking west at it */
    edicts[2].v.solid=SOLID_SLIDEBOX;edicts[2].v.movetype=MOVETYPE_WALK;
    VectorCopy(pmins,edicts[2].v.mins);VectorCopy(pmaxs,edicts[2].v.maxs);edicts[2].v.view_ofs[2]=13.3f;
    VectorSet(edicts[2].v.origin,40,16,16.625f);SV_LinkEdict(&edicts[2],false);
    client.edict=&edicts[2];svs.clients=&client;svs.maxclients=1;
    VectorSet(cl.viewangles,0,180,0);
}
static void place_player(float x,float y,float yaw){
    VectorSet(edicts[2].v.origin,x,y,16.625f);SV_LinkEdict(&edicts[2],false);cl.viewangles[1]=yaw;
}
static int solid_at(edict_t *e,float x,float y,float z){
    vec3_t p;trace_t t;VectorSet(p,x,y,z);
    t=SV_ClipMoveToEntity(e,p,vec3_origin,vec3_origin,p);return t.startsolid || t.allsolid;
}
static void tick(double seconds,int steps){int i;for(i=0;i<steps;i++)AW_HingedDoorTick(seconds);}

static const char *good=
    "AWHD1\n"
    "W doors/d0123456789abcdef.wav 0.5 1.2\n"
    "W doors/dfedcba9876543210.wav 0.25 0.9\n"
    "W doors/d00000000000000aa.wav 1 0.4\n"
    "B 0 1 Door\n"
    "B -1 -1 Gate of the Tribunal\n"
    "D 100 0 0 0\n"
    "D 150 9 0 0\n"
    "D 200 1 50 1\n"
    "D 199 0 0 0\n"
    "D 172860 0 100 1\n"
    "L 2\n";

static void table_mode(void){
    table=good;
    assert(AW_HingedDoorRow(100)==0 && AW_HingedDoorRow(200)==1 && AW_HingedDoorRow(172860)==2);
    /* out of order and a base that does not exist: left out */
    assert(AW_HingedDoorRow(150)<0 && AW_HingedDoorRow(199)<0 && AW_HingedDoorRow(7)<0 && opens==1);
    printf("table ok\n");
}
static void bad_table_mode(void){
    /* a sample outside doors/ would renumber everything after it: the whole table goes */
    table="AWHD1\nW ../evil.wav 1 1\nW doors/d0123456789abcdef.wav 0.5 1.2\nB 0 0 Door\nD 100 0 0 0\n";
    assert(AW_HingedDoorRow(100)<0);
    printf("bad table ok\n");
}

static void door_mode(void){
    const char *name,*action;edict_t *d=&edicts[1];int i;
    table=good;setup();AW_HingedDoorInit();assert(door_command && aw_hinged_use==AW_HingedDoorUse);
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();AW_HingedDoorSpawn();	/* a second spawn adds nothing */
    assert(AW_HingedDoorProtect(&edicts[1]) && AW_HingedDoorProtect(&edicts[3]) && AW_HingedDoorProtect(&edicts[4]));
    /* closed: blocks the doorway (x 0..4, y 0..32), the swing quadrant east is open */
    assert(solid_at(d,2,16,24) && !solid_at(d,16,-2,24));
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(name,"Door") && !strcmp(action,"E: Open"));
    /* HUD-TEXTS-OVERLAP-67: the aimed door's distance along the view is given to the one focus a frame (within reach),
     * and the engine's scene reads it through the hook */
    assert(aw_hinged_aim==AW_HingedDoorAimDistance);
    {float at=AW_HingedDoorAimDistance();printf("hinged door aimed at %.1f\n",at);assert(at>0 && at<=56);}   /* HD_REACH */
    /* nothing moves, nothing is turned or tested */
    tick(.1,5);assert(d->v.angles[1]==0 && started==0);
    /* open: the Open Sound at the door, 90 degrees in one second, yaw falling */
    assert(AW_HingedDoorUse() && started==1 && last_entity==1 && last_channel==6 && last_volume==.5f &&
           last_attenuation==1 && !strcmp(last_path,"doors/d0123456789abcdef.wav"));
    tick(.05,10);assert(fabs(d->v.angles[1]+45)<.01f);
    tick(.1,4);assert(fabs(d->v.angles[1]+81)<.01f);	/* 0.9 s: not there yet */
    tick(.1,1);assert(d->v.angles[1]==-90);
    /* the collision turned with it: the doorway is free, the door lies along x, y -4..0 */
    assert(!solid_at(d,2,16,24) && solid_at(d,16,-2,24));
    /* the doorway is clear: the ray where the door stood finds nothing */
    assert(!AW_HingedDoorHint(&name,&action) && AW_HingedDoorAimDistance()<0);
    /* close: the Close Sound, back to the placed yaw */
    place_player(45,-2,180);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Close"));
    assert(AW_HingedDoorUse() && started==2 && last_volume==.25f && !strcmp(last_path,"doors/dfedcba9876543210.wav"));
    tick(.1,10);assert(d->v.angles[1]==0 && solid_at(d,2,16,24));
    /* a use while it turns reverses it from where it is */
    place_player(40,16,180);
    assert(AW_HingedDoorUse());tick(.1,3);assert(fabs(d->v.angles[1]+27)<.01f);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Close"));
    assert(AW_HingedDoorUse());tick(.1,2);assert(fabs(d->v.angles[1]+9)<.01f);
    tick(.1,5);assert(d->v.angles[1]==0);
    /* the player in the swing: the door turns until it would touch them and holds, its sound stops */
    place_player(20,14,180);
    assert(AW_HingedDoorUse());i=stopped;tick(.05,40);
    assert(d->v.angles[1]<-5 && d->v.angles[1]>-80 && stopped>i);
    /* the player reads why, once for the whole hold (40 ticks held) */
    assert(subtitles==1 && !strcmp(last_subtitle,AW_HINGE_HELD_TEXT));
    {
        trace_t t=SV_ClipMoveToEntity(d,edicts[2].v.origin,pmins,pmaxs,edicts[2].v.origin);
        assert(!t.startsolid && !t.allsolid);	/* never turned into the player */
    }
    /* the player steps away: it goes on */
    place_player(60,60,180);tick(.1,10);assert(d->v.angles[1]==-90);
    /* closing on the player: the same rule */
    {
        float before;
        place_player(30,-20,135);	/* aim at the open door from the south-east */
        assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Close"));
        assert(AW_HingedDoorUse());place_player(20,14,135);tick(.05,40);
        before=d->v.angles[1];assert(before<-10 && before>-85 && subtitles==2);
        place_player(60,60,180);tick(.1,10);assert(d->v.angles[1]==0 && subtitles==2);
    }
    /* locked: the locked sound, nothing turns, the prompt says so */
    place_player(340,16,180);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(name,"Gate of the Tribunal") && !strcmp(action,"E: Open"));
    i=started;assert(AW_HingedDoorUse() && started==i+1 && !strcmp(last_path,"doors/d00000000000000aa.wav"));
    tick(.1,10);assert(edicts[3].v.angles[1]==0);
    /* dbg door opens it anyway (testing); dbg door status/list print */
    argv1=NULL;door_command();tick(.1,10);assert(edicts[3].v.angles[1]==-90);
    argv1="list";door_command();argv1=NULL;
    /* the hall door is a hinged door too; with no story rule its table lock (level 100) keeps it shut */
    place_player(-260,16,180);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(name,"Door") && !strcmp(action,"E: Open"));
    assert(AW_HingedDoorUse());tick(.1,10);assert(edicts[4].v.angles[1]==0);
    /* object state (v0.0.51): a script's Unlock opens a door the game data locks, its Lock shuts an open one;
     * the story's word still comes first (tested below); the game data's own levels for GetLocked */
    assert(AW_HingedDoorOriginalLock(200)==50 && AW_HingedDoorOriginalLock(100)==0 &&
           AW_HingedDoorOriginalLock(172860)==100 && AW_HingedDoorOriginalLock(999)==-1);
    script_ref=172860;script_level=0;aw_object_lock_level=script_lock;
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    script_ref=172860;script_level=40;
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    aw_object_lock_level=NULL;
    /* out of reach: nothing */
    place_player(200,16,180);assert(!AW_HingedDoorHint(&name,&action));
    /* a new map forgets the doors */
    AW_HingedDoorMapBegin();place_player(40,16,180);assert(!AW_HingedDoorHint(&name,&action));
    printf("door ok\n");
}

/* A CHIM placement door: the CHIM hooks turn and clip it (stand-ins here,
 * the real ones are tested in tests/aga_chim_world_test.c "door"). */
static edict_t *chim_door;static int chim_turns;
static int chim_yaw(unsigned pid,float yaw){assert(pid==7);chim_door->v.angles[1]=yaw;chim_turns++;return 1;}
static int chim_clip(unsigned pid,vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,trace_t *trace){
    assert(pid==7);*trace=SV_ClipMoveToEntity(chim_door,start,mins,maxs,end);return 1;
}
static void chim_mode(void){
    const char *name,*action;float yaw=30,d[2]={100,0};int n;
    table=good;setup();
    /* the world trace holds the placement (CHIM merges its placements into the world's trace) */
    chim_door=&edicts[5];memset(chim_door,0,sizeof(*chim_door));chim_door->v.modelindex=2;chim_door->v.solid=SOLID_BSP;chim_door->v.movetype=MOVETYPE_PUSH;
    VectorSet(chim_door->v.origin,0,0,0);chim_door->v.angles[1]=30;
    world.hulls[0]=door.hulls[0];world.hulls[1]=door.hulls[1];
    for(n=1;n<5;n++)if(n!=2){SV_UnlinkEdict(&edicts[n]);edicts[n].free=1;}
    AW_HingedDoorInit();
    aw_chim_door_yaw=chim_yaw;aw_chim_door_clip=chim_clip;
    AW_HingedDoorMapBegin();
    assert(!AW_HingedDoorPlacement(8,999,chim_door->v.origin,32.2f,&yaw));		/* not a door */
    assert(AW_HingedDoorPlacement(9,172860,chim_door->v.origin,32.2f,&yaw));	/* the hall door: hinged too */
    assert(AW_HingedDoorPlacement(7,100,chim_door->v.origin,32.2f,&yaw) && yaw==30);
    AW_HingedDoorSpawn();	/* the map's edicts do not drop the placement */
    /* the world's yaw-0 hull stands in for the placement drawn at yaw 0: aim at its middle */
    chim_door->v.angles[1]=0;yaw=0;AW_HingedDoorMapBegin();
    assert(AW_HingedDoorPlacement(7,100,chim_door->v.origin,32.2f,&yaw) && yaw==0);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    assert(AW_HingedDoorUse() && last_entity==MAX_EDICTS);
    n=chim_turns;tick(.1,10);assert(chim_turns>n && chim_door->v.angles[1]==-90);
    /* a chunk that loads again gets the door's present pose */
    yaw=0;assert(AW_HingedDoorPlacement(7,100,chim_door->v.origin,32.2f,&yaw) && yaw==-90);
    /* a window recentre moves the door with the frame */
    AW_HingedDoorRecentre(d);argv1="list";door_command();argv1=NULL;
    /* DOOR-BANK-STREAMED-FRAME-51, hinged doors: after a streamed crossing the running map keeps its coordinates and
     * CHIM places the frame the player walked into at its window slot's offset (chim_chunks.c: dx, dy), in the same
     * coordinates as the player, so its doors are picked and turned with no shift of their own (unlike the load
     * doors' banks, which are in each frame's own coordinates). A door 2048 east and 1024 north of the start frame's
     * origin: picked and opened from there; the same eye at the start frame's origin finds nothing. */
    {
        static box_hull_t far0,far1;vec3_t lo,hi,o={2048,1024,0};
        VectorCopy(o,chim_door->v.origin);chim_door->v.angles[1]=0;
        VectorAdd(dlo,o,lo);VectorAdd(dhi,o,hi);box_hull(&world.hulls[0],&far0,lo,hi,NULL);
        VectorAdd(lo,pmins,lo);VectorAdd(hi,pmaxs,hi);box_hull(&world.hulls[1],&far1,lo,hi,pmins);
        yaw=0;AW_HingedDoorMapBegin();
        assert(AW_HingedDoorPlacement(7,100,chim_door->v.origin,32.2f,&yaw) && yaw==0);
        place_player(o[0]+40,o[1]+16,180);
        assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
        n=chim_turns;assert(AW_HingedDoorUse());tick(.1,10);assert(chim_turns>n && chim_door->v.angles[1]==-90);
        place_player(40,16,180);assert(!AW_HingedDoorHint(&name,&action));
        world.hulls[0]=door.hulls[0];world.hulls[1]=door.hulls[1];VectorCopy(vec3_origin,chim_door->v.origin);
    }
    /* A locked placement door (reference 200, lock level 50; a CHIM room's or a frame's: the same hooks) stays
     * shut: the prompt says Locked, the use plays the locked sound and nothing is turned. */
    chim_door->v.angles[1]=0;yaw=0;AW_HingedDoorMapBegin();
    assert(AW_HingedDoorPlacement(7,200,chim_door->v.origin,32.2f,&yaw) && yaw==0);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    n=chim_turns;assert(AW_HingedDoorUse() && !strcmp(last_path,"doors/d00000000000000aa.wav"));
    tick(.1,10);assert(chim_turns==n && chim_door->v.angles[1]==0);
    /* An activated object's collision-only marker (a func_wall whose model has no faces, kept by a CHIM map:
     * tools/chim/frame_map.py keep_activated) for a door the placement draws: it stops being solid, so it
     * neither stands shut in the doorway nor hides the placement from the aim. A marker of anything else stays. */
    {
        static model_t marker;edict_t *m=&edicts[6],*other=&edicts[7];
        memset(&marker,0,sizeof(marker));marker.type=mod_brush;marker.nummodelsurfaces=0;
        VectorCopy(dlo,marker.mins);VectorCopy(dhi,marker.maxs);marker.hulls[0]=door.hulls[0];marker.hulls[1]=door.hulls[1];
        sv.models[3]=&marker;sv.num_edicts=8;
        memset(m,0,sizeof(*m));m->v.classname=FUNC_WALL;m->v.modelindex=3;m->v.solid=SOLID_BSP;m->v.movetype=MOVETYPE_PUSH;
        VectorCopy(dlo,m->v.mins);VectorCopy(dhi,m->v.maxs);refs[6]._float=200;SV_LinkEdict(m,false);
        *other=*m;memset(&other->area,0,sizeof(other->area));refs[7]._float=172859;SV_LinkEdict(other,false);
        AW_HingedDoorSpawn();
        assert(m->v.solid==SOLID_NOT && other->v.solid==SOLID_BSP);
        sv.num_edicts=5;
    }
    printf("chim ok\n");
}

/* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: a hinged door measured by its leaf as it stands now (AW_HingedDoorBox), for
 * dbg interact and dbg tp id (aw_interact.c measure, aw_tpplaces.c measure_box). They measured a room's hinged door by
 * its placement's drawn box, the square the room grows round the hinge to hold every pose (chim_room.c): in Andrano
 * Ancestral Tomb (map ri8c361151ce, Interior, base game) the door 332329 (in_velothismall_ndoor_01, hinge at local
 * 656 1217 3312, closed yaw 90) has its leaf at x 624..656, y 1215..1217, z 3312..3360 (its model read from the NIF
 * and placed by the record) and that square at x 624..688, y 1185..1249; the player stood at local 678 1243 3328,
 * facing SW 221, tilt -24 (v0.0.74-dev5), inside the square and beside the doorway, and was told he stood 0 from the
 * door. The CHIM
 * hook's matrix here is the yaw one ChimChunks_PlaceModel gives a record turned by its yaw alone (the real hook on a
 * frame's and a room's placement: tests/aga_chim_world_test.c door and roomdoor). */
static const char *leaf_table=
    "AWHD1\n"
    "W doors/d0123456789abcdef.wav 0.5 1.2\n"
    "W doors/dfedcba9876543210.wav 0.25 0.9\n"
    "B 0 1 Door\n"
    "D 100 0 0 0\n"
    "D 332329 0 0 0\n";
static float leaf_yaw,leaf_origin[3]={656,1217,3312};
static const float leaf_mins[3]={-2,0,0},leaf_maxs[3]={0,32,48};   /* its model's own bounds about the hinge */
static int leaf_turn(unsigned pid,float yaw){assert(pid==11);leaf_yaw=yaw;return 1;}
static int leaf_model(unsigned pid,float origin[3],float mins[3],float maxs[3],float rot[3][3]){
    float s=(float)sin(leaf_yaw*M_PI/180),c=(float)cos(leaf_yaw*M_PI/180);
    if(pid!=11)return 0;
    VectorCopy(leaf_origin,origin);VectorCopy(leaf_mins,mins);VectorCopy(leaf_maxs,maxs);
    rot[0][0]=c;rot[0][1]=-s;rot[0][2]=0;rot[1][0]=s;rot[1][1]=c;rot[1][2]=0;rot[2][0]=rot[2][1]=0;rot[2][2]=1;
    return 1;
}
/* the upright box round the measured one (aw_listbox_rules.c AW_BoxBounds' rule) */
static void leaf_bounds(unsigned reference,float lo[3],float hi[3]){
    float centre[3],axis[3][3],r;int j,k;
    assert(AW_HingedDoorBox(reference,centre,axis));
    for(j=0;j<3;j++){
        for(r=0,k=0;k<3;k++)r+=(float)fabs(axis[k][j]);
        lo[j]=centre[j]-r;hi[j]=centre[j]+r;
    }
}
static int at_box(const float lo[3],const float hi[3],float x0,float y0,float z0,float x1,float y1,float z1){
    return fabs(lo[0]-x0)<.01f && fabs(lo[1]-y0)<.01f && fabs(lo[2]-z0)<.01f &&
           fabs(hi[0]-x1)<.01f && fabs(hi[1]-y1)<.01f && fabs(hi[2]-z1)<.01f;
}
static void leaf_box_mode(void){
    float lo[3],hi[3],yaw=90,radius,centre[3],axis[3][3],spot[2]={678,1243},dx,dy;int k;
    table=leaf_table;setup();AW_HingedDoorInit();
    /* an edict door (door_mode's: x 0..4, y 0..32, z 0..48 about its hinge at the origin, closed yaw 0) */
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();
    leaf_bounds(100,lo,hi);assert(at_box(lo,hi,0,0,0,4,32,48));
    assert(AW_HingedDoorUse());tick(.1,10);assert(edicts[1].v.angles[1]==-90);
    leaf_bounds(100,lo,hi);assert(at_box(lo,hi,0,-4,0,32,0,48));            /* opened: along x, y -4..0 */
    assert(!AW_HingedDoorBox(200,centre,axis) && !AW_HingedDoorBox(0,centre,axis));   /* no door row, no reference */
    /* the tomb's door, a room's placement */
    aw_chim_door_yaw=leaf_turn;aw_chim_door_clip=NULL;aw_chim_door_model=leaf_model;
    AW_HingedDoorMapBegin();
    radius=(float)sqrt(32*32+2*2);   /* chim_chunks.c ChimChunks_HingeRadius: the record box's farthest corner */
    assert(AW_HingedDoorPlacement(11,332329,leaf_origin,radius,&yaw) && yaw==90);leaf_yaw=yaw;
    leaf_bounds(332329,lo,hi);
    printf("door 332329 closed: x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f\n",lo[0],hi[0],lo[1],hi[1],lo[2],hi[2]);
    assert(at_box(lo,hi,624,1215,3312,656,1217,3360));
    /* where the player stood: inside the square (x 624..688, y 1185..1249), outside the leaf, its nearest corner 34
     * off on the level, within the door's reach 56 (aw_interact.h AW_IX_DOOR_REACH) */
    for(k=0;k<2;k++)assert(spot[k]>=leaf_origin[k]-radius && spot[k]<=leaf_origin[k]+radius);
    assert(spot[0]>hi[0] && spot[1]>hi[1]);
    dx=spot[0]-hi[0];dy=spot[1]-hi[1];assert(sqrt(dx*dx+dy*dy)<35 && sqrt(dx*dx+dy*dy)>33);
    /* opened by a script's Activate (its lock 0): the leaf turns about its hinge, the measure with it */
    assert(AW_HingedDoorActivate(332329));tick(.1,10);assert(leaf_yaw==0);
    leaf_bounds(332329,lo,hi);assert(at_box(lo,hi,654,1217,3312,656,1249,3360));
    /* without the CHIM hook, or out of the map: not measured (the tools fall back to the room's box) */
    aw_chim_door_model=NULL;assert(!AW_HingedDoorBox(332329,centre,axis));
    aw_chim_door_model=leaf_model;AW_HingedDoorMapBegin();assert(!AW_HingedDoorBox(332329,centre,axis));
    aw_chim_door_yaw=NULL;aw_chim_door_model=NULL;
    printf("leafbox ok\n");
}

/* The census hall door (172860, "chargen door hall": lock level 100, no key,
 * no script). The story holds its lock (aw_opening.c AW_OpeningHingedStory:
 * the door guard unlocks it once the player has the papers, as the original's
 * CharGenDoorGuardTalker does); after that it turns like every hinged door.
 * The stand-in story below keeps the same answers. */
static int story_hall,story_open,story_events[5];
static int census_story(unsigned ref,int event){
    if(ref!=172860)return -1;
    assert(event>=0 && event<5);story_events[event]++;
    switch(event){
    case AW_HINGE_STORY_LOCK:return story_hall?0:1;
    case AW_HINGE_STORY_OPEN:story_open=1;return 1;
    case AW_HINGE_STORY_CLOSED:story_open=0;return 1;
    case AW_HINGE_STORY_SPAWN:return story_open;
    }
    return 1;
}
static void census_mode(void){
    const char *name,*action;edict_t *h=&edicts[4];int i;
    table=good;setup();AW_HingedDoorInit();aw_hinged_story=census_story;
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();
    assert(AW_HingedDoorProtect(h));
    /* before the papers: Locked; the use plays the locked sound and the story says why; nothing turns */
    place_player(-260,16,180);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(name,"Door") && !strcmp(action,"E: Open"));
    i=started;
    /* LOCK-TRAP-PROMPT-WORDS-75: the story's lock is no pick's work: its refusal readies no lockpick */
    aw_door_lock_refused=count_refused;refused_calls=0;
    assert(AW_HingedDoorUse() && started==i+1 && !strcmp(last_path,"doors/d00000000000000aa.wav") &&
           story_events[AW_HINGE_STORY_REFUSED]==1 && !story_open && !refused_calls);
    aw_door_lock_refused=NULL;
    tick(.1,10);assert(h->v.angles[1]==0 && solid_at(h,-298,16,24));
    /* the story's lock holds in god mode too (DEBUG-GOD-LOCKED-DOORS-51: only a door's own lock gives way) */
    edicts[2].v.flags=FL_GODMODE;i=started;
    assert(AW_HingedDoorUse() && started==i+1 && story_events[AW_HINGE_STORY_REFUSED]==2);
    tick(.1,10);assert(h->v.angles[1]==0);edicts[2].v.flags=0;
    /* the papers shown, the guard unlocks it: Open; its record's open sound; 90 degrees in one second */
    story_hall=1;
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    assert(AW_HingedDoorUse() && !strcmp(last_path,"doors/d0123456789abcdef.wav") && story_open==1);
    tick(.1,5);assert(fabs(h->v.angles[1]+45)<.01f);
    tick(.1,5);assert(h->v.angles[1]==-90);
    /* its collision turned with it: the doorway is free, the door lies along x */
    assert(!solid_at(h,-298,16,24) && solid_at(h,-284,-2,24));
    /* the census map again (a loaded game, the map loaded again): it stands as it was left */
    AW_HingedDoorMapBegin();h->v.angles[1]=0;SV_LinkEdict(h,false);AW_HingedDoorSpawn();
    assert(h->v.angles[1]==-90 && !solid_at(h,-298,16,24));
    /* closing on the player in its swing: it holds, its sound stops, the words once; then it shuts */
    place_player(-270,-20,135);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Close"));
    i=subtitles;assert(AW_HingedDoorUse());place_player(-280,14,135);tick(.05,40);
    assert(h->v.angles[1]<-10 && h->v.angles[1]>-85 && subtitles==i+1 && !strcmp(last_subtitle,AW_HINGE_HELD_TEXT));
    assert(story_open==1);
    place_player(-240,60,180);tick(.1,10);assert(h->v.angles[1]==0 && story_open==0 && solid_at(h,-298,16,24));
    argv1="list";door_command();argv1=NULL;
    aw_hinged_story=NULL;
    /* the locked sound to the player alone (a room door this start cannot open, aw_scene.c) */
    assert(aw_hinged_locked_sound==AW_HingedDoorLockedSound);
    i=started;assert(AW_HingedDoorLockedSound() && started==i+1 && !strcmp(last_path,"doors/d00000000000000aa.wav") &&
                     last_attenuation==0);
    printf("census ok\n");
}

/* DEBUG-GOD-LOCKED-DOORS-51: the K rows (locked load doors 5000, 5001; hinged door 200 names a key), the key's
 * way through with the GMST text, god mode with the maintainer's box, dbg doorlocks. */
static const char *locked_table=
    "AWHD1\n"
    "W doors/d0123456789abcdef.wav 0.5 1.2\n"
    "W doors/dfedcba9876543210.wav 0.25 0.9\n"
    "W doors/d00000000000000aa.wav 1 0.4\n"
    "B 0 1 Door\n"
    "B -1 -1 Gate of the Tribunal\n"
    "D 100 0 0 0\n"
    "D 200 1 50 3\n"
    "D 172860 0 100 1\n"
    "L 2\n"
    "K 200 50 3 key_Private Quarters\n"
    "K 5000 30 1\n"
    "K 5001 0 3 key_Private Quarters\n"
    "K 4999 10 1\n"
    "K 5002 300 1\n"
    "U used to open lock\n";
static void locks_mode(void){
    const char *name,*action;int i;
    table=locked_table;setup();AW_HingedDoorInit();assert(aw_load_door_lock==AW_HingedDoorLoadLock);
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();
    /* the game data's levels (GetLocked): a key-only lock reads 1; rows out of order or out of range are left out */
    assert(AW_HingedDoorOriginalLock(5000)==30 && AW_HingedDoorOriginalLock(5001)==1);
    assert(AW_HingedDoorOriginalLock(4999)==-1 && AW_HingedDoorOriginalLock(5002)==-1 && AW_HingedDoorOriginalLock(200)==50);
    assert(AW_HingedDoorLoadLock(5000,0) && !AW_HingedDoorLoadLock(6000,0) && !AW_HingedDoorLoadLock(6000,1));
    /* locked, no key, no god mode: refused, the LockedDoor sound to the player */
    i=started;assert(AW_HingedDoorLoadLock(5000,1) && started==i+1 && !strcmp(last_path,"doors/d00000000000000aa.wav"));
    /* god mode: through, and the message box says so */
    edicts[2].v.flags=FL_GODMODE;i=subtitles;
    assert(!AW_HingedDoorLoadLock(5000,1) && subtitles==i+1 && !strcmp(last_subtitle,AW_DOOR_GOD_TEXT));
    edicts[2].v.flags=0;
    /* the door's key: through, "<the key's name> used to open lock" (GMST sKeyUsed); another door's lock holds */
    assert(AW_HingedDoorLoadLock(5001,1));carry_key(1);
    assert(!AW_HingedDoorLoadLock(5001,1) && !strcmp(last_subtitle,"Private Quarters Key used to open lock"));
    assert(AW_HingedDoorLoadLock(5000,1));carry_key(0);
    /* a script's Unlock opens a load door, its Lock locks one the game data leaves open */
    script_ref=5000;script_level=0;aw_object_lock_level=script_lock;assert(!AW_HingedDoorLoadLock(5000,0));
    script_ref=6000;script_level=20;assert(AW_HingedDoorLoadLock(6000,0));aw_object_lock_level=NULL;
    /* the hinged door 200 (lock 50, its key named): refused; god mode opens it with the box */
    place_player(340,16,180);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    i=started;assert(AW_HingedDoorUse() && started==i+1);tick(.1,10);assert(edicts[3].v.angles[1]==0);
    /* LOCK-TRAP-PROMPT-WORDS-75: the key first and one word; with its key carried the door reads "E: Unlock" and its
     * box's flags say so (bit 4: the load door's line, aw_scene.c); the key-only load door 5001 alike. The player's
     * use the lock refuses goes on to the lockpick's readying (aw_door_lock_refused, aw_security.c): the hinged door's
     * E and a load door's use (1, and 2 at range), never a script's Activate (the hinged door's own, a load door's use
     * 3), god mode or the key. Fails on the code before: the line read "Locked" and no refusal went on. */
    carry_key(1);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Unlock"));
    {int level=-1;assert(AW_DoorFocus(0,&level)==5 && level==50);
     level=-1;assert(AW_DoorFocus(5001,&level)==5 && level==0);
     carry_key(0);level=-1;assert(AW_DoorFocus(5001,&level)==1 && AW_DoorFocus(0,&level)==1);}
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    aw_door_lock_refused=count_refused;refused_calls=0;refused_ref=0;
    i=started;assert(AW_HingedDoorUse() && started==i+1 && refused_calls==1 && refused_ref==200);
    assert(AW_HingedDoorActivate(200) && started==i+2 && refused_calls==1);            /* a script's: the sound alone */
    assert(AW_HingedDoorLoadLock(5000,1) && refused_calls==2 && refused_ref==5000);
    assert(AW_HingedDoorLoadLock(5000,2) && refused_calls==3);
    assert(AW_HingedDoorLoadLock(5000,3) && started==i+5 && refused_calls==3);         /* a script's: refused, the sound */
    assert(!AW_HingedDoorLoadLock(6000,1) && refused_calls==3);                         /* no lock */
    carry_key(1);assert(!AW_HingedDoorLoadLock(5001,1) && refused_calls==3);carry_key(0);
    edicts[2].v.flags=FL_GODMODE;assert(!AW_HingedDoorLoadLock(5000,1) && refused_calls==3);edicts[2].v.flags=0;
    tick(.1,10);assert(edicts[3].v.angles[1]==0);
    edicts[2].v.flags=FL_GODMODE;
    assert(AW_HingedDoorUse() && !strcmp(last_subtitle,AW_DOOR_GOD_TEXT));tick(.1,10);assert(edicts[3].v.angles[1]==-90);
    assert(refused_calls==3);aw_door_lock_refused=NULL;
    edicts[2].v.flags=0;
    /* the same door again from closed: its key opens it */
    AW_HingedDoorMapBegin();edicts[3].v.angles[1]=0;SV_LinkEdict(&edicts[3],false);AW_HingedDoorSpawn();
    carry_key(1);
    assert(AW_HingedDoorUse() && !strcmp(last_subtitle,"Private Quarters Key used to open lock"));
    tick(.1,10);assert(edicts[3].v.angles[1]==-90);carry_key(0);
    /* dbg doorlocks off: every lock ignored (load and hinged); on again; a bad word changes nothing */
    AW_HingedDoorMapBegin();edicts[3].v.angles[1]=0;SV_LinkEdict(&edicts[3],false);AW_HingedDoorSpawn();
    argv1="locks";argv2="off";door_command();
    assert(!AW_HingedDoorLoadLock(5000,0) && !AW_HingedDoorLoadLock(5000,1));
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    argv2="sideways";door_command();assert(!AW_HingedDoorLoadLock(5000,0));
    argv2="on";door_command();assert(AW_HingedDoorLoadLock(5000,0));
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    argv2=NULL;door_command();argv1=NULL;   /* prints the switch */
    printf("locks ok\n");
}

/* CELL-CHANGES-59 slice 2: the doors' poses and the lock changes kept on the world change list, through the hooks
 * (aw_mwhost.c door_open and AW_ObjectLock in the engine; a stand-in list here): a door opened stands open when its
 * map comes back (left and entered again, or a loaded save) and closed when it was closed; the direction of the use
 * is what is kept (a reversed turn keeps closed); a recorded open placement door comes back turned; the player's key
 * unlocks for good (no key needed after); god mode unlocks nothing; dbg door lock / unlock on the aimed door. */
static unsigned kept_open[8];static int kept_count,lock_calls,lock_last_lock;static unsigned lock_last_ref;
static int kept_door(unsigned reference,int set){
    int i;
    for(i=0;i<kept_count && kept_open[i]!=reference;i++);
    if(set<0)return i<kept_count;
    if(set && i==kept_count){assert(kept_count<8);kept_open[kept_count++]=reference;}
    if(!set && i<kept_count)kept_open[i]=kept_open[--kept_count];
    return set;
}
static int kept_lock(unsigned reference,int lock,int level){
    lock_calls++;lock_last_ref=reference;lock_last_lock=lock;
    script_ref=reference;script_level=lock?(level<0?50:level):0;
    return 1;
}
static void kept_mode(void){
    const char *name,*action;edict_t *d=&edicts[1];float yaw;int i;
    table=locked_table;setup();AW_HingedDoorInit();
    aw_door_open=kept_door;aw_object_lock=kept_lock;aw_object_lock_level=script_lock;script_ref=0;
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();
    /* opened: kept at the use */
    assert(AW_HingedDoorUse() && kept_count==1 && kept_open[0]==100);
    tick(.1,10);assert(d->v.angles[1]==-90);
    /* the map again: it stands open, its collision with it */
    AW_HingedDoorMapBegin();d->v.angles[1]=0;SV_LinkEdict(d,false);AW_HingedDoorSpawn();
    assert(d->v.angles[1]==-90 && !solid_at(d,2,16,24));
    place_player(45,-2,180);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Close"));
    /* closed: no longer kept; the map again: closed */
    assert(AW_HingedDoorUse() && kept_count==0);tick(.1,10);assert(d->v.angles[1]==0);
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();assert(d->v.angles[1]==0 && solid_at(d,2,16,24));
    /* a turn reversed half way: where it goes now is kept (closed) */
    place_player(40,16,180);
    assert(AW_HingedDoorUse() && kept_count==1);tick(.1,3);
    assert(AW_HingedDoorUse() && kept_count==0);tick(.1,5);assert(d->v.angles[1]==0);
    /* aw_hinged_door lock N [level] / unlock [N] (door N of the list, else the aimed one): kept like a script's */
    argv1="lock";argv2="0";argv3="30";door_command();argv3=NULL;
    assert(lock_calls==1 && lock_last_ref==100 && lock_last_lock==1 && script_level==30);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    /* use N while it is locked: the lock holds, nothing turns, nothing kept */
    argv1="use";door_command();assert(kept_count==0 && !d->v.angles[1]);
    argv1="lock";argv2=NULL;door_command();assert(lock_calls==2 && script_level==50);   /* aimed, no level: the last */
    argv1="unlock";door_command();
    assert(lock_calls==3 && lock_last_lock==0 && AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    /* use N unlocked: it opens and is kept, as with E; again: it closes */
    argv2="0";argv1="use";door_command();assert(kept_count==1);tick(.1,10);assert(d->v.angles[1]==-90);
    door_command();assert(kept_count==0);tick(.1,10);assert(d->v.angles[1]==0);
    argv2="7";argv1="lock";i=lock_calls;door_command();assert(lock_calls==i);     /* no door 7: nothing */
    argv1=argv2=NULL;
    /* a CHIM placement door kept open comes back turned; one not kept as placed */
    kept_open[0]=100;kept_count=1;AW_HingedDoorMapBegin();
    yaw=30;assert(AW_HingedDoorPlacement(7,100,d->v.origin,32.2f,&yaw) && yaw==30-90);
    yaw=30;assert(AW_HingedDoorPlacement(9,200,d->v.origin,32.2f,&yaw) && yaw==30);
    kept_count=0;
    /* the player's key unlocks the door for good (OpenMW: the reference is unlocked); after it no key is needed */
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();script_ref=0;
    place_player(340,16,180);carry_key(1);
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Unlock"));   /* LOCK-TRAP-PROMPT-WORDS-75 */
    i=lock_calls;assert(AW_HingedDoorUse() && lock_calls==i+1 && lock_last_ref==200 && lock_last_lock==0);
    tick(.1,10);assert(edicts[3].v.angles[1]==-90);carry_key(0);
    AW_HingedDoorMapBegin();edicts[3].v.angles[1]=0;SV_LinkEdict(&edicts[3],false);AW_HingedDoorSpawn();
    assert(edicts[3].v.angles[1]==-90);
    place_player(345,-2,180);assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Close"));
    /* a load door's key the same; god mode goes through but unlocks nothing */
    carry_key(1);i=lock_calls;
    assert(!AW_HingedDoorLoadLock(5001,1) && lock_calls==i+1 && lock_last_ref==5001 && lock_last_lock==0);
    carry_key(0);assert(!AW_HingedDoorLoadLock(5001,0));
    edicts[2].v.flags=FL_GODMODE;i=lock_calls;
    assert(!AW_HingedDoorLoadLock(5000,1) && lock_calls==i);edicts[2].v.flags=0;
    /* aw_hinged_door go N (test sessions): the player in front of door N, aimed at it */
    argv1="go";argv2="0";door_command();argv1=argv2=NULL;
    assert(AW_HingedDoorHint(&name,&action) && !strcmp(name,"Door") && !strcmp(action,"E: Open"));
    assert(fabs(edicts[2].v.origin[0]-40)<.5f && fabs(edicts[2].v.origin[1]-16.1f)<.5f);
    aw_door_open=NULL;aw_object_lock=NULL;aw_object_lock_level=NULL;
    printf("kept ok\n");
}

/* WORLD-BUTTONS-62: the M rows. The Ghostgate's switch script raises its portcullis (a CHIM placement without an
 * entity) with MoveWorld z 70 for three seconds (210 game units, 52.5 map units) and puts it back with SetAtStart. */
static unsigned shifted_pid;static float shifted[3];static int shifts,relinks;
static int chim_shift(unsigned pid,const float *d,int relink){
    int k;shifted_pid=pid;for(k=0;k<3;k++)shifted[k]+=d[k];shifts++;relinks+=relink;return 1;
}
/* the placement's origin now: its start (0 0 0) plus what it was shifted by */
static unsigned origin_pid;
static int chim_origin(unsigned pid,float *out){int k;origin_pid=pid;for(k=0;k<3;k++)out[k]=shifted[k];return 1;}
static void movers_mode(void){
    float d[3]={0,0,0},yaw=0;int i;
    table="AWHD1\nW doors/d0123456789abcdef.wav 0.5 1.2\nB 0 0 Door\nD 100 0 0 0\n"
          "M 5000\nM 4000\nM 6000\nM 6000 x\n";   /* out of order and a trailing word: left out */
    aw_chim_place_shift=chim_shift;
    assert(AW_HingedDoorRow(100)==0 && AW_MoverCount()==2);
    AW_HingedDoorMapBegin();
    /* moved before its placement loads: the move is kept, nothing drawn moves */
    d[2]=1;assert(AW_MoverShift(5000,d) && shifts==0 && AW_MoverMoved()==1);
    /* the placement loads (the frames' door hook answers for it, its yaw untouched) and goes where the scripts left
     * it on the next tick, relinked; a move before that tick waits for it too */
    assert(AW_HingedDoorPlacement(77,5000,d,10,&yaw) && yaw==0 && !AW_HingedDoorPlacement(78,4001,d,10,&yaw));
    d[2]=.5f;assert(AW_MoverShift(5000,d) && shifts==0);
    AW_HingedDoorTick(.02);assert(shifts==1 && relinks==1 && fabs(shifted[2]-1.5f)<.01f);
    AW_HingedDoorTick(.02);assert(shifts==1);
    shifts=relinks=0;shifted[2]=0;
    /* three seconds at 70 game units a second in 30 frames: 52.5 map units, relinked every 32 */
    d[2]=70*0.1f*0.25f;
    for(i=0;i<30;i++)assert(AW_MoverShift(5000,d));
    assert(shifted_pid==77 && fabs(shifted[2]-52.5f)<.01f && shifts==30 && relinks==1);
    /* not a mover: the call is not taken */
    assert(!AW_MoverShift(4001,d) && !AW_MoverAtStart(4001));
    /* WORLD-BUTTONS-62 round two: the console's GetPos reads where the loaded placement stands now; none without
     * the frames' hook, none for a reference that is no mover */
    {float at[3]={0,0,0};
     assert(!AW_MoverOrigin(5000,at));
     aw_chim_place_origin=chim_origin;
     assert(AW_MoverOrigin(5000,at) && origin_pid==77 && fabs(at[2]-shifted[2])<.01f && !AW_MoverOrigin(4001,at));
     aw_chim_place_origin=NULL;}
    /* SetAtStart: back by everything it moved (1.5 before and 52.5 now), relinked */
    assert(AW_MoverAtStart(5000) && fabs(shifted[2]+1.5f)<.01f && relinks==2 && AW_MoverMoved()==0);
    /* SETPOS-MOVER-NO-ENTITY-68: SetPos Z of a mover (the Forgotten Sewer's floating crates ride the water this way):
     * to the value from where it stands now, the other axes kept; nothing without its position now (no hook), for a
     * reference that is no mover, or an axis past Z; the same value again moves nothing. Before, SetPos needed an
     * entity and a mover never moved */
    {float before=shifted[2];int n;
     assert(!AW_MoverSetAxis(5000,2,20));                   /* the frames' hook does not answer: no position now */
     aw_chim_place_origin=chim_origin;n=shifts;
     assert(AW_MoverSetAxis(5000,2,20) && fabs(shifted[2]-20)<.01f && shifted[0]==0 && shifted[1]==0 && shifts==n+1);
     assert(AW_MoverMoved()==1 && AW_MoverSetAxis(5000,2,20) && shifts==n+1);
     assert(!AW_MoverSetAxis(4001,2,20) && !AW_MoverSetAxis(5000,3,20) && !AW_MoverSetAxis(5000,-1,20));
     assert(AW_MoverAtStart(5000) && fabs(shifted[2]-before)<.01f && AW_MoverMoved()==0);
     aw_chim_place_origin=NULL;}
    /* ROUTE-SWITCH-PRESS-77: the moves that moved a mover are counted (a waypoint walk's USE waits until the count
     * stops growing); a move of nothing, a reference that is no mover and a SetAtStart of one at its start count none */
    {unsigned long m=AW_MoverMotion();float none[3]={0,0,0};
     assert(AW_MoverAtStart(5000) && AW_MoverMotion()==m);              /* at its start already: nothing moved */
     assert(AW_MoverShift(5000,none) && AW_MoverTurn(5000,none) && AW_MoverMotion()==m);
     assert(!AW_MoverShift(4001,d) && AW_MoverMotion()==m);
     assert(AW_MoverShift(5000,d) && AW_MoverMotion()==m+1);
     d[0]=0;d[1]=3;d[2]=0;assert(AW_MoverTurn(5000,d) && AW_MoverMotion()==m+2);d[1]=0;
     assert(AW_MoverAtStart(5000) && AW_MoverMotion()==m+3 && AW_MoverMoved()==0);
     assert(AW_MoverAtStart(5000) && AW_MoverMotion()==m+3);}
    /* New Game: every mover back at its start */
    d[2]=5;assert(AW_MoverShift(6000,d) && !AW_MoverShift(4000,d) && AW_MoverMoved()==1);
    AW_MoverReset();assert(AW_MoverMoved()==0);
    /* a new map forgets the placements: a move then moves no drawn copy */
    AW_HingedDoorMapBegin();shifts=0;assert(AW_MoverShift(5000,d) && shifts==0);
    aw_chim_place_shift=NULL;
    printf("movers ok\n");
}
/* WORLD-BUTTONS-62 part 2: a crank (its own script's Rotate X 20) and a Dwemer door (named, Rotate Z) turn as
 * placements; SetAngle sets one angle from the placement's own; SetAtStart and New Game undo the turns */
static unsigned turned_pid;static float turned[3]={0,0,0},placed_angles[3]={0,90,0};static int turns;
static int chim_turn(unsigned pid,const float *d,float *now){
    int k;turned_pid=pid;turns++;
    for(k=0;k<3;k++){turned[k]+=d[k];placed_angles[k]+=d[k];}
    if(now)for(k=0;k<3;k++)now[k]=placed_angles[k];
    return 1;
}
static void turns_mode(void){
    float d[3]={0,0,0},yaw=0;int i;
    table="AWHD1\nW doors/d0123456789abcdef.wav 0.5 1.2\nB 0 0 Door\nD 100 0 0 0\nM 7000\nM 7100\n";
    aw_chim_place_turn=chim_turn;
    assert(AW_MoverCount()==2);
    AW_HingedDoorMapBegin();
    /* turned before it loads: kept; loaded: turned to it on the next tick */
    d[0]=10;assert(AW_MoverTurn(7000,d) && turns==0 && AW_MoverMoved()==1);
    assert(AW_HingedDoorPlacement(55,7000,d,10,&yaw));
    AW_HingedDoorTick(.02);assert(turns==1 && turned_pid==55 && turned[0]==10);
    /* the crank turns 20 degrees a second for a second (10 frames) */
    d[0]=2;for(i=0;i<10;i++)assert(AW_MoverTurn(7000,d));
    assert(turns==11 && fabs(turned[0]-30)<.01f);
    /* SetAngle on yaw: from its angle now (90) to 45, one turn of -45 */
    assert(AW_MoverSetAngle(7000,1,45) && fabs(placed_angles[1]-45)<.01f && fabs(turned[1]+45)<.01f);
    /* not a mover; a mover not loaded cannot take SetAngle */
    assert(!AW_MoverTurn(4242,d) && !AW_MoverSetAngle(7100,1,0));
    /* SetAtStart: every turn undone */
    assert(AW_MoverAtStart(7000) && fabs(turned[0])<.01f && fabs(turned[1])<.01f && AW_MoverMoved()==0);
    d[0]=0;d[1]=5;assert(AW_MoverTurn(7100,d) && AW_MoverMoved()==1);AW_MoverReset();assert(AW_MoverMoved()==0);
    /* WORLD-BUTTONS-62 part 3: saved games keep the moved ones (AWMV), a game without them loads none moved */
    {unsigned char block[256];int n;float s[3]={0,0,52.5f};
     d[0]=0;d[1]=-90;d[2]=0;assert(AW_MoverTurn(7100,d) && AW_MoverShift(7000,s));
     assert(AW_MoverExport(block,6)==-1);
     n=AW_MoverExport(block,sizeof(block));assert(n==7+2*28 && !memcmp(block,"AWMV",4) && block[4]==1 && block[6]==2);
     AW_MoverReset();assert(AW_MoverMoved()==0);
     turns=0;assert(AW_MoverImport(block,n)==n && AW_MoverMoved()==2);
     /* 7000's placement is loaded (pid 55): it is turned and moved on the next tick; 7100's when it loads */
     shifts=0;aw_chim_place_shift=chim_shift;shifted[2]=0;
     AW_HingedDoorTick(.02);assert(shifts==1 && fabs(shifted[2]-52.5f)<.01f);
     /* a cut block or a bad number: unreadable; a row of other game data: left out */
     assert(AW_MoverImport(block,n-1)==-1);
     block[7+3]=0x99;AW_MoverReset();assert(AW_MoverImport(block,n)==n && AW_MoverMoved()==1);
     memcpy(block+7+4,"\x7f\xc0\x00\x00",4);assert(AW_MoverImport(block,n)==-1);
     aw_chim_place_shift=NULL;}
    aw_chim_place_turn=NULL;
    printf("turns ok\n");
}

/* MWSCRIPT-ROTATE-NO-ENTITY-59 (v0.0.70): a placement of the loaded room a script acts on that is no M row becomes a
 * mover at its first call (adopted), the room's placement 0 included (a room numbers its placements from 0: a pid of 0
 * moved nothing before, the rows took pid 0 for "not loaded"); saved with the top bit of its reference and adopted
 * again by the load; dropped at a map change when at its start or when its script sets it back now and then; full at
 * 64 (refused, counted); none after New Game. The room's stand-in draws references 8000 (pid 0) to 8099. */
static unsigned adopt_calls,adopt_last;static float adopt_near[3];static int adopt_had_near;
static int room_adopt(unsigned reference,const float *near,unsigned *pid){
    adopt_calls++;adopt_last=reference;adopt_had_near=near!=NULL;if(near)memcpy(adopt_near,near,sizeof(adopt_near));
    if(reference<8000 || reference>=8100)return 0;
    *pid=reference-8000;return 1;
}
static unsigned room_turn_pid;static float room_turned[3];static int room_turns;
static int room_turn(unsigned pid,const float *d,float *now){
    int k;room_turn_pid=pid;room_turns++;
    for(k=0;k<3;k++)room_turned[k]+=d[k];
    if(now)for(k=0;k<3;k++)now[k]=room_turned[k];
    return 1;
}
/* the origin hook of a drawn placement (a row's placement is drawn here now) */
static int room_origin(unsigned pid,float *out){out[0]=out[1]=out[2]=(float)pid;return 1;}
/* the streamed frame's stand-in (chim/chim_room.c ChimFrame_Adopt): it finds a placement only where the script's object
 * stands, never without that place (a saved game's row) */
static int frame_adopt(unsigned reference,const float *near,unsigned *pid){
    adopt_calls++;
    if(!near || reference<8000 || reference>=8100)return 0;
    *pid=reference-8000;return 1;
}
static void adopt_mode(void){
    float d[3]={0,0,0},near[3]={1,2,3},at[3];unsigned long n[4];int i;unsigned char block[2048];int bytes;
    table="AWHD1\nW doors/d0123456789abcdef.wav 0.5 1.2\nB 0 0 Door\nD 100 0 0 0\nM 5000\n";
    aw_chim_place_turn=room_turn;aw_chim_place_adopt=NULL;
    assert(AW_MoverCount()==1);AW_HingedDoorMapBegin();
    /* the old route: no room hook, no row: the call is not taken */
    d[2]=-110*.1f;assert(!AW_MoverAdopt(8000,near) && !AW_MoverTurn(8000,d) && room_turns==0);
    aw_chim_place_adopt=room_adopt;
    /* an M row needs no room (its placement comes by the frames' hook) */
    i=adopt_calls;assert(AW_MoverAdopt(5000,NULL) && adopt_calls==i);
    /* the bar counter flap of the room, its placement 0: adopted, turned as the script says, ten frames of a second */
    assert(AW_MoverAdopt(8000,near) && adopt_last==8000 && adopt_had_near && adopt_near[2]==3 && AW_MoverCount()==2);
    for(i=0;i<10;i++)assert(AW_MoverTurn(8000,d));
    assert(room_turns==10 && room_turn_pid==0 && fabs(room_turned[2]+110)<.01f && AW_MoverMoved()==1);
    assert(AW_MoverAngles(8000,at) && fabs(at[2]+110)<.01f && room_turns==11);
    /* found once: the next call asks no room */
    i=adopt_calls;assert(AW_MoverAdopt(8000,near) && adopt_calls==i);
    /* not drawn here: refused, nothing made */
    assert(!AW_MoverAdopt(9000,near) && !AW_MoverTurn(9000,d) && AW_MoverCount()==2);
    /* the saved game keeps it (the top bit of its reference), a load adopts it again from the loaded room */
    bytes=AW_MoverExport(block,sizeof(block));
    assert(bytes==7+28 && block[6]==1 && block[7]==0x80 && block[10]==(8000&255) && block[9]==(8000>>8));
    AW_MoverReset();assert(AW_MoverCount()==1 && AW_MoverMoved()==0 && fabs(room_turned[2])<.01f);
    room_turns=0;assert(AW_MoverImport(block,bytes)==bytes && AW_MoverCount()==2 && AW_MoverMoved()==1);
    AW_HingedDoorTick(.02);assert(room_turns==1 && fabs(room_turned[2]+110)<.01f);
    /* a top-bit row of reference 0 is no reference: left out */
    {unsigned char z[7+28];memcpy(z,block,sizeof(z));z[7]=0x80;z[8]=z[9]=z[10]=0;
     AW_MoverReset();assert(AW_MoverImport(z,sizeof(z))==(int)sizeof(z) && AW_MoverCount()==1);}
    /* a map change: kept while moved and its script never set it back; gone at its start or once set back */
    room_turned[0]=room_turned[1]=room_turned[2]=0;
    assert(AW_MoverAdopt(8001,NULL) && AW_MoverAdopt(8002,NULL) && AW_MoverAdopt(8003,NULL) && AW_MoverCount()==4);
    assert(AW_MoverTurn(8001,d) && AW_MoverTurn(8002,d) && AW_MoverAtStart(8002) && AW_MoverTurn(8002,d));
    AW_HingedDoorMapBegin();
    assert(AW_MoverCount()==2 && AW_MoverMoved()==1);   /* the M row and 8001 (8002 swings, 8003 never moved) */
    /* not loaded on this map: its turns are kept for when its room loads (the frames' hook), as an M row's */
    room_turns=0;assert(AW_MoverTurn(8001,d) && room_turns==0);
    {float yaw=0;assert(AW_HingedDoorPlacement(1,8001,d,10,&yaw));}
    AW_HingedDoorTick(.02);assert(room_turns==1 && room_turn_pid==1);
    /* 64 adopted at most (MWSCRIPT-ROTATE-NO-ENTITY-59, the outdoor half: a walk past the streamed towns' swinging signs
     * adopts more than that in one map): full, a row nothing draws now or at its start makes room (the lowest such
     * first), so all 70 are taken; a row a script moved for good is never dropped (8001) */
    {unsigned long before[4];AW_MoverAdoptedCounts(before);
     for(i=0;i<70;i++)assert(AW_MoverAdopt(8010+(unsigned)i,NULL));
     AW_MoverAdoptedCounts(n);assert(n[0]==64 && n[2]==before[2] && n[3]==before[3]+7 && AW_MoverCount()==65);}
    i=adopt_calls;assert(AW_MoverAdopt(8079,NULL) && AW_MoverAdopt(8001,NULL) && adopt_calls==i);   /* kept */
    assert(AW_MoverAdopt(8010,NULL) && adopt_calls==i+1 && AW_MoverCount()==65);   /* made room again */
    assert(AW_MoverOrigin(5000,at)==0);   /* the M row is not loaded: nothing */
    /* every adopted row moved for good: the next is refused and counted */
    room_turned[0]=room_turned[1]=room_turned[2]=0;
    for(i=8010;i<8080;i++)AW_MoverTurn((unsigned)i,d);
    AW_MoverAdoptedCounts(n);i=(int)n[2];
    assert(!AW_MoverAdopt(8090,NULL));AW_MoverAdoptedCounts(n);assert(n[2]==(unsigned long)i+1 && n[0]==64);
    /* drawn rows (the origin hook): one at its start goes before one its script sets back, which goes back at its
     * start first (as its script does), then is dropped */
    aw_chim_place_origin=room_origin;
    assert(AW_MoverAtStart(8079) && AW_MoverAtStart(8078) && AW_MoverTurn(8078,d));
    assert(AW_MoverAdopt(8090,NULL) && AW_MoverTurn(8090,d));
    i=adopt_calls;assert(AW_MoverAdopt(8078,NULL) && adopt_calls==i);              /* the swinging one is kept */
    assert(!AW_MoverTurn(8079,d));                                                 /* the one at its start went */
    room_turns=0;assert(AW_MoverAdopt(8091,NULL) && room_turns==1);                 /* now it goes, set back first */
    i=adopt_calls;assert(AW_MoverAdopt(8078,NULL) && adopt_calls==i+1);            /* adopted again */
    aw_chim_place_origin=NULL;
    /* a saved row read before its placement is known here (the frame's search needs where the script's object stands,
     * the load has no place): found at its script's first call, then it stands where it was left */
    AW_MoverReset();room_turned[0]=room_turned[1]=room_turned[2]=0;
    assert(AW_MoverAdopt(8005,near) && AW_MoverTurn(8005,d) && AW_MoverTurn(8005,d));
    bytes=AW_MoverExport(block,sizeof(block));assert(bytes==7+28);
    AW_MoverReset();room_turned[0]=room_turned[1]=room_turned[2]=0;
    aw_chim_place_adopt=frame_adopt;room_turns=0;
    assert(AW_MoverImport(block,bytes)==bytes && AW_MoverCount()==2 && AW_MoverMoved()==1);
    AW_HingedDoorTick(.02);assert(room_turns==0);                                   /* not known yet */
    assert(AW_MoverAdopt(8005,near) && room_turns==0);
    AW_HingedDoorTick(.02);assert(room_turns==1 && room_turn_pid==5 && fabs(room_turned[2]-2*d[2])<.01f);
    AW_MoverReset();AW_MoverAdoptedCounts(n);assert(n[0]==0 && AW_MoverCount()==1);
    aw_chim_place_turn=NULL;aw_chim_place_adopt=NULL;
    printf("adopt ok\n");
}

/* MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69: who stands on or touches a placement (GetStandingPC, HurtCollidingActor ...),
 * by the placement's own collision (aw_chim_door_clip; here an axis-aligned box of the room's placement 3, x and y
 * -20..20, z 0..30, swept or overlapped, as the placed collision path answers). The player stands on it with his feet a
 * hair above its top; walks against its side within a unit; stands beside it a unit and a half away; stands on a
 * placement it is not. Nothing without the clip hook, for a reference nothing draws, for a free edict. */
static int box_clip(unsigned pid,vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,trace_t *tr){
    static const float lo[3]={-20,-20,0},hi[3]={20,20,30};int k,in=1;
    if(pid!=3)return 0;
    for(k=0;k<3;k++)if(start[k]+maxs[k]<=lo[k] || start[k]+mins[k]>=hi[k])in=0;
    if(in){tr->startsolid=tr->allsolid=true;tr->fraction=0;return 1;}
    /* a sweep straight down onto its top */
    if(end[2]<start[2] && start[2]+mins[2]>=hi[2] && end[2]+mins[2]<hi[2]){
        for(k=0;k<2;k++)if(start[k]+maxs[k]<=lo[k] || start[k]+mins[k]>=hi[k])return 1;
        tr->fraction=(start[2]+mins[2]-hi[2])/(start[2]-end[2]);tr->plane.normal[2]=1;
    }
    return 1;
}
static void touch_mode(void){
    edict_t *p;
    table="AWHD1\nW doors/d0123456789abcdef.wav 0.5 1.2\nB 0 0 Door\nD 100 0 0 0\n";
    setup();p=&edicts[2];
    aw_chim_place_adopt=room_adopt;aw_chim_door_clip=NULL;
    VectorSet(p->v.origin,0,0,30+16.625f+.03125f);
    assert(!AW_PlacementTouches(8003,NULL,p,1));         /* no clip hook: nothing */
    aw_chim_door_clip=box_clip;
    /* on its top: standing and touching */
    assert(AW_PlacementTouches(8003,NULL,p,1) && AW_PlacementTouches(8003,NULL,p,0));
    /* a fall from above, 3 units over it: neither */
    p->v.origin[2]+=3;assert(!AW_PlacementTouches(8003,NULL,p,1) && !AW_PlacementTouches(8003,NULL,p,0));
    /* against its side within a unit: touching, not standing; a unit and a half away: neither */
    VectorSet(p->v.origin,-20-7.32f-.5f,0,16.625f);
    assert(!AW_PlacementTouches(8003,NULL,p,1) && AW_PlacementTouches(8003,NULL,p,0));
    p->v.origin[0]-=1;assert(!AW_PlacementTouches(8003,NULL,p,0));
    /* another placement of the room (pid 4): this box says nothing of it; nothing drawn at 9000; a free edict */
    VectorSet(p->v.origin,0,0,30+16.625f+.03125f);
    assert(!AW_PlacementTouches(8004,NULL,p,1) && !AW_PlacementTouches(9000,NULL,p,1));
    p->free=true;assert(!AW_PlacementTouches(8003,NULL,p,1));p->free=false;
    assert(!AW_PlacementTouches(0,NULL,p,1));
    aw_chim_door_clip=NULL;aw_chim_place_adopt=NULL;
    printf("touch ok\n");
}

/* TRAPS-WHEN-OPENED-63: the T rows (hinged door 100 and the locked hinged door 200, load door 5000, container 7000;
 * out of order and an id past 63 bytes left out). A trapped door's use casts the trap on the player (aw_mwhost.c
 * trap_cast in the engine; a stand-in here) and does not open it; the next use opens it; the key that opens the
 * lock disarms the trap (no cast); a used-up trap is a named fact; the container hook is set. */
static const char *trap_table=
    "AWHD1\n"
    "W doors/d0123456789abcdef.wav 0.5 1.2\n"
    "W doors/dfedcba9876543210.wav 0.25 0.9\n"
    "W doors/d00000000000000aa.wav 1 0.4\n"
    "B 0 1 Door\n"
    "B -1 -1 Gate of the Tribunal\n"
    "D 100 0 0 4\n"
    "D 200 1 50 7\n"
    "D 172860 0 100 1\n"
    "L 2\n"
    "K 200 50 3 key_Private Quarters\n"
    "K 5000 30 1\n"
    "T 100 trap_fire00\n"
    "T 200 Trap_Fire00\n"
    "T 150 trap_frost00\n"
    "T 5000 dread curse: health\n"
    "T 7000 trap_poison00\n"
    "T 7001 aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n";
static int casts;static char cast_spell[64];
static int stand_in_cast(const char *spell){casts++;strncpy(cast_spell,spell,sizeof(cast_spell)-1);return 1;}
/* TRAPS-WHEN-OPENED-63: the trap's sounds (aw_security.c in the engine): sprung, disarmed by the key */
static int trap_sprung_sounds,trap_disarm_sounds;static unsigned trap_sound_ref;
static void stand_in_trap_sound(unsigned reference,int sprung){trap_sound_ref=reference;if(sprung)trap_sprung_sounds++;else trap_disarm_sounds++;}
static void traps_mode(void){
    unsigned long n[4];int i;
    table=trap_table;setup();AW_HingedDoorInit();aw_trap_cast=stand_in_cast;assert(aw_trap_spring==AW_TrapSpring);
    assert(aw_trap_armed==AW_TrapSpell);   /* the focus box's Trapped line asks the same table */
    aw_trap_sound=stand_in_trap_sound;trap_sprung_sounds=trap_disarm_sounds=0;
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();
    AW_TrapCounts(n);assert(n[0]==4);
    assert(AW_TrapSpell(150)==NULL && AW_TrapSpell(7001)==NULL && AW_TrapSpell(9)==NULL);
    assert(!strcmp(AW_TrapSpell(7000),"trap_poison00") && !strcmp(AW_TrapSpell(200),"trap_fire00"));
    /* DOOR-TRAPS-NOT-SPRUNG-55: the box of the aimed door says what the original's door tooltip says (OpenMW 0.53
     * door.cpp 282-291): the trapped door 100 (no lock): trapped, no lock line; once sprung, nothing */
    assert(aw_door_focus==AW_DoorFocus);
    {const char *name,*action;int level=-1;
     place_player(40,16,180);
     assert(AW_HingedDoorHint(&name,&action) && AW_DoorFocus(0,&level)==2 && level==0);}
    /* the trapped hinged door: the use springs the trap on the player, the door stays shut; the next use opens it */
    place_player(40,16,180);
    i=casts;assert(AW_HingedDoorUse() && casts==i+1 && !strcmp(cast_spell,"trap_fire00"));
    tick(.1,10);assert(edicts[1].v.angles[1]==0 && AW_TrapSpell(100)==NULL);
    {const char *name,*action;int level=-1;
     assert(AW_HingedDoorHint(&name,&action) && AW_DoorFocus(0,&level)==0 && level==0);}
    /* the locked (50) and trapped door 200: locked with its level, and trapped; the load door 5000 (K row: 30): the
     * same by its reference; a door no hint named: nothing */
    {const char *name,*action;int level=-1;
     place_player(340,16,180);
     assert(AW_HingedDoorHint(&name,&action) && AW_DoorFocus(0,&level)==3 && level==50);
     level=-1;assert(AW_DoorFocus(200,&level)==3 && level==50);   /* by its reference (dbg door security) */
     level=-1;assert(AW_DoorFocus(100,&level)==0 && level==0);    /* sprung above: nothing */
     level=-1;assert(AW_DoorFocus(5000,&level)==3 && level==30);
     place_player(40,16,0);   /* looking away: no door aimed */
     level=-1;assert(!AW_HingedDoorHint(&name,&action) && AW_DoorFocus(0,&level)==0 && level==0);}
    place_player(40,16,180);
    assert(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:trap:100")==1);
    assert(AW_HingedDoorUse() && casts==i+1);tick(.1,10);assert(edicts[1].v.angles[1]==-90);
    /* the locked, trapped door 200: refused without the key (no cast); its key opens it and disarms the trap */
    place_player(340,16,180);
    i=casts;assert(AW_HingedDoorUse() && casts==i);tick(.1,10);assert(edicts[3].v.angles[1]==0 && AW_TrapSpell(200));
    carry_key(1);
    assert(AW_HingedDoorUse() && casts==i && AW_TrapSpell(200)==NULL);tick(.1,10);assert(edicts[3].v.angles[1]==-90);
    carry_key(0);
    /* the locked, trapped load door 5000: god mode passes the lock and the trap springs (no way through) */
    edicts[2].v.flags=FL_GODMODE;
    assert(AW_HingedDoorLoadLock(5000,1) && casts==i+1 && !strcmp(cast_spell,"dread curse: health"));
    assert(!AW_HingedDoorLoadLock(5000,1) && casts==i+1);
    edicts[2].v.flags=0;
    /* the container: sprung once through the hook, then it opens */
    assert(aw_trap_spring(7000)==1 && casts==i+2 && aw_trap_spring(7000)==0);
    AW_TrapCounts(n);assert(n[1]==3 && n[2]==1 && n[3]==0);
    /* every spring sounded "Disarm Trap Fail" (the door 100, the load door 5000, the container 7000), the key's disarm
     * of door 200 "Disarm Trap" once; a spent trap and a door without a trap sound nothing */
    assert(trap_sprung_sounds==3 && trap_disarm_sounds==1 && trap_sound_ref==7000);
    aw_trap_cast=NULL;aw_trap_sound=NULL;
    printf("traps ok\n");
}
/* LOCKED-CONTAINERS-NEVER-OPEN-67: a locked container's way through, the doors' own rule through the hook
 * (aw_inventory.c container_open asks it with the key its area record names): no key carried and no god mode: refused,
 * nothing unlocked; the key carried: through, the original's message, unlocked for good on the world change list
 * (aw_object_lock) and its trap disarmed without a cast; god mode: through with its notice, nothing unlocked;
 * dbg doorlocks off: every lock passes. */
static void container_locks_mode(void){
    int i,calls;
    table=trap_table;setup();AW_HingedDoorInit();assert(aw_lock_pass!=NULL);
    aw_trap_cast=stand_in_cast;aw_object_lock=kept_lock;lock_calls=0;
    /* no key carried: the named key does not open it, nor no key at all */
    i=subtitles;assert(!aw_lock_pass(7000,"key_Private Quarters") && !aw_lock_pass(7000,NULL) && subtitles==i);
    assert(lock_calls==0 && AW_TrapSpell(7000));
    /* the key carried: through, unlocked for good, the trap disarmed (no cast) */
    carry_key(1);calls=casts;
    assert(aw_lock_pass(7000,"key_Private Quarters") && !strcmp(last_subtitle,"Private Quarters Key used to open lock"));
    assert(lock_calls==1 && lock_last_ref==7000 && lock_last_lock==0 && AW_TrapSpell(7000)==NULL && casts==calls);
    /* another container's key is not this one's */
    assert(!aw_lock_pass(7001,NULL) && lock_calls==1);
    carry_key(0);
    /* god mode: through with the container's notice, nothing unlocked */
    edicts[2].v.flags=FL_GODMODE;
    assert(aw_lock_pass(7002,NULL) && !strcmp(last_subtitle,"God mode used to open a locked container") && lock_calls==1);
    edicts[2].v.flags=0;
    /* dbg doorlocks off: every lock passes; on again: refused */
    argv1="locks";argv2="off";door_command();assert(aw_lock_pass(7002,NULL));
    argv2="on";door_command();assert(!aw_lock_pass(7002,NULL));argv1=argv2=NULL;
    aw_trap_cast=NULL;aw_object_lock=NULL;
    printf("container locks ok\n");
}
/* LOCKPICK-OPEN-67: the O rows (tools/prepare_door_audio.py door_owners): a locked or trapped door's owner, an NPC or a
 * faction, found by its reference; out of order and too long ids left out, the rest of the table kept (before, an O row
 * dropped the whole table as a line the loader did not know). The aimed hinged door with its lock now and the data's,
 * the lock level of a load door, and dbg door security / pick handed to the security part. */
static const char *owner_table=
    "AWHD1\n"
    "W doors/d0123456789abcdef.wav 0.5 1.2\n"
    "B 0 0 Door\n"
    "D 100 0 0 0\n"
    "D 200 0 50 1\n"
    "K 5000 30 1\n"
    "O 200 0 Fargoth\n"
    "O 150 0 out_of_order\n"
    "O 5000 1 thieves guild\n"
    "O 6000 0 aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n"
    "O 7000 2 fargoth\n"
    "O 8000 0 FARGOTH\n";
static void owners_mode(void){
    char owner[40];int faction,level,original,story;unsigned ref;float at[3];char name[32];
    table=owner_table;setup();security_inits=security_commands=0;AW_HingedDoorInit();assert(security_inits==1);
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();
    assert(AW_HingedDoorRow(100)==0 && AW_HingedDoorRow(200)==1);   /* the table stands with its O rows */
    assert(AW_DoorOwner(200,owner,sizeof(owner),&faction) && !strcmp(owner,"Fargoth") && faction==0);
    assert(AW_DoorOwner(5000,owner,sizeof(owner),&faction) && !strcmp(owner,"thieves guild") && faction==1);
    assert(!AW_DoorOwner(150,owner,sizeof(owner),&faction) && owner[0]==0);   /* out of order */
    assert(!AW_DoorOwner(6000,owner,sizeof(owner),&faction) && !AW_DoorOwner(7000,owner,sizeof(owner),&faction));
    assert(AW_DoorOwner(8000,owner,sizeof(owner),&faction) && !strcmp(owner,"Fargoth"));   /* the pool keeps one id */
    assert(!AW_DoorOwner(100,owner,sizeof(owner),&faction));
    /* the lock levels: the hinged door's D row, the load door's K row, a script's change through aw_object_lock_level */
    assert(AW_DoorLockLevel(200,&original)==50 && original==50 && AW_DoorLockLevel(5000,&original)==30 && original==30);
    assert(AW_DoorLockLevel(100,&original)==0 && original==0 && AW_DoorLockLevel(9999,NULL)==0);
    script_ref=200;script_level=0;aw_object_lock_level=script_lock;
    assert(AW_DoorLockLevel(200,&original)==0 && original==50);
    /* the aimed door: the locked one in front of the player */
    place_player(340,16,180);
    assert(AW_HingedDoorAimed(&ref,at,name,sizeof(name),&level,&original,&story) && ref==200 && level==0 &&
           original==50 && !story && !strcmp(name,"Door") && at[0]==300);
    script_level=50;
    assert(AW_HingedDoorAimed(&ref,NULL,NULL,0,&level,NULL,NULL) && level==50);
    aw_object_lock_level=NULL;
    place_player(1000,1000,180);assert(!AW_HingedDoorAimed(&ref,NULL,NULL,0,NULL,NULL,NULL));
    /* OPEN-SPELL-TARGET-BOLT-LOCKS-70: the same door asked along the line of the view within a Target bolt's flight:
     * 500 units off it is past the use's reach, in the line within 1500 (where the line meets it), not within 100 */
    place_player(800,16,180);assert(!AW_HingedDoorAimed(&ref,NULL,NULL,0,NULL,NULL,NULL));
    {float d=-1;
     assert(AW_HingedDoorInLine(1500,&d,&ref,at,name,sizeof(name),&level,&original,&story) && ref==200 && level==50 &&
            original==50 && !story && at[0]==300);
     printf("hinged door in the line at %.1f\n",d);assert(d>400 && d<500);
     d=-1;assert(!AW_HingedDoorInLine(100,&d,&ref,NULL,NULL,0,NULL,NULL,NULL) && d==-1);
     place_player(340,16,180);assert(AW_HingedDoorInLine(56,&d,&ref,NULL,NULL,0,NULL,NULL,NULL) && ref==200 && d<56);}
    /* the console words go to the security part */
    argv1="security";door_command();argv1="pick";door_command();argv1=NULL;assert(security_commands==2);
    printf("owners ok\n");
}
/* OWNED-FACTION-RANK-GLOBAL-IGNORED-67: the R rows give an O row's owner the faction rank it asks of a member and the
 * global variable that frees the door (tools/prepare_door_audio.py door_owners); AW_DoorOwner asks the crime layer
 * (aw_owner_holds, a stand-in here: a member of rank 3, the global rent_room at 1) whether its owner holds the door
 * against the player now. Rows of no O row, out of order, unusable, a 33rd global: left out, the table kept. Fails on
 * the code before: an R row dropped the whole table (no row of that kind), no rank, no global was kept or asked. */
static const char *owner_rule_table=
    "AWHD1\n"
    "W doors/d0123456789abcdef.wav 0.5 1.2\n"
    "B 0 0 Door\n"
    "D 100 0 0 0\n"
    "D 200 0 50 1\n"
    "O 100 1 telvanni\n"
    "O 200 0 lucky\n"
    "O 300 1 imperial legion\n"
    "O 400 1 telvanni\n"
    "R 100 8 -\n"
    "R 200 0 rent_room\n"
    "R 250 3 no_owner_row\n"
    "R 300 2 -\n"
    "R 400 300 -\n"
    "R 400 two words\n";
static int holds_calls,holds_rank;static char holds_owner[40],holds_global[40];
static int holds_stand_in(const char *owner,int faction,int rank,const char *global){
    holds_calls++;holds_rank=rank;snprintf(holds_owner,sizeof(holds_owner),"%s",owner);
    snprintf(holds_global,sizeof(holds_global),"%s",global);
    if(global[0] && !strcmp(global,"rent_room"))return 0;          /* the room is rented */
    return !faction || rank>3;                                       /* a member of rank 3 */
}
/* KEY-ONLY-LOCK-PICKABLE-75: the doors held by their key alone (the K row: level 0, locked, a key; the Assemanu
 * Shrine's two load doors in the game data), which no pick opens: AW_DoorKeyOnly from the table; a door with a level,
 * one without a key, no K row, and one a script has changed (aw_object_lock_level answers its change) are not. Fails on
 * the code before: no such answer (the engine held the lock at 1 and the pick tried it). */
static const char *key_only_table=
    "AWHD1\n"
    "W doors/d0123456789abcdef.wav 0.5 1.2\n"
    "B 0 0 Door\n"
    "D 100 0 0 3\n"
    "D 200 0 40 3\n"
    "K 100 0 3 key_hinged\n"
    "K 200 40 3 key_b\n"
    "K 5000 0 3 key_assemanu_02\n"
    "K 6000 0 1\n"
    "K 7000 20 1\n";
static void key_only_mode(void){
    int original;
    table=key_only_table;setup();AW_HingedDoorInit();aw_object_lock_level=NULL;
    assert(AW_HingedDoorRow(100)==0 && AW_HingedDoorRow(200)==1);
    assert(AW_DoorKeyOnly(100) && !AW_DoorKeyOnly(200) && AW_DoorKeyOnly(5000));
    assert(!AW_DoorKeyOnly(6000) && !AW_DoorKeyOnly(7000) && !AW_DoorKeyOnly(9999));
    /* held at level 1 all the same: locked, its key opens it (the lock check and the aim box as before) */
    assert(AW_DoorLockLevel(100,&original)==1 && original==1 && AW_DoorLockLevel(5000,&original)==1 && original==1);
    /* a script's Lock 30 or the key's unlock on the change list: no longer the data's key-only lock */
    script_ref=5000;script_level=30;aw_object_lock_level=script_lock;
    assert(!AW_DoorKeyOnly(5000) && AW_DoorKeyOnly(100));
    script_level=0;assert(!AW_DoorKeyOnly(5000));
    aw_object_lock_level=NULL;script_ref=0;
    printf("key-only doors ok\n");
}
static void owner_rules_mode(void){
    char owner[40];int faction;
    table=owner_rule_table;setup();AW_HingedDoorInit();
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();
    assert(AW_HingedDoorRow(100)==0 && AW_HingedDoorRow(200)==1);   /* the table stands with its R rows */
    /* without the crime layer every owner holds (the tools' own tests) */
    aw_owner_holds=NULL;
    assert(AW_DoorOwner(100,owner,sizeof(owner),&faction) && !strcmp(owner,"telvanni") && faction==1);
    assert(AW_DoorOwner(200,owner,sizeof(owner),&faction) && !strcmp(owner,"lucky") && faction==0);
    aw_owner_holds=holds_stand_in;
    /* rank 8 asked: a member of rank 3 trespasses */
    assert(AW_DoorOwner(100,owner,sizeof(owner),&faction) && holds_rank==8 && !holds_global[0] && faction==1);
    /* the rented room's door: freed, no owner */
    assert(!AW_DoorOwner(200,owner,sizeof(owner),&faction) && !owner[0] && !strcmp(holds_global,"rent_room") &&
           !strcmp(holds_owner,"lucky"));
    /* rank 2 asked of the legion: the member of rank 3 is allowed */
    assert(!AW_DoorOwner(300,owner,sizeof(owner),&faction) && holds_rank==2);
    /* the R rows left out (rank 300, two words): its owner asks no rank, so the member is allowed */
    assert(!AW_DoorOwner(400,owner,sizeof(owner),&faction) && holds_rank==0 && !holds_global[0]);
    assert(!AW_DoorOwner(250,owner,sizeof(owner),&faction));        /* an R row of no O row adds no owner */
    aw_owner_holds=NULL;
    printf("owner rules ok (%d asked)\n",holds_calls);
}
/* TELEKINESIS-EFFECT-73: ordinary doors and traps used at range with Telekinesis (OpenMW 0.53 mwclass/door.cpp 125-139:
 * a door used farther than the activation distance glows in the effect's colour for 1 second, before its lock is asked;
 * mwworld/class.hpp 320: a door allows it; mwworld/actiontrap.cpp 20-27: a trap sprung at range goes off at the object,
 * not on the player). The trapped door 100 (door 1, its face 36 out from 40 east) past its own reach (56) from 100 east
 * (96 out); 10 feet (55: the reach 111) reach it. E glows it once over its box and springs its trap at the door: no
 * spell on the player, the door stays shut; the next E (glowing again) opens it. The effect ended: out of reach again.
 * The locked, trapped door 200 (door 3) at range glows and is refused (no key), nothing cast; at hand nothing glows. A
 * container's trap sprung at range and the trapped load door 5000 used at range in god mode: nothing cast on the
 * player either. Fails on the code before: the reach was 56 alone and every trap was cast on the player. */
static int tk_glows,tk_mgef;static float tk_lo[3],tk_hi[3];
static int tk_glow(const float mins[3],const float maxs[3],int mgef,float seconds){
    int k;tk_glows++;tk_mgef=mgef;assert(seconds==1.0f);for(k=0;k<3;k++){tk_lo[k]=mins[k];tk_hi[k]=maxs[k];}return 24;
}
static void telekinesis_mode(void){
    extern int (*aw_door_glow)(const float mins[3],const float maxs[3],int mgef,float seconds);
    unsigned ref=0;unsigned long n[4];int i;
    table=trap_table;setup();AW_HingedDoorInit();aw_trap_cast=stand_in_cast;
    AW_HingedDoorMapBegin();AW_HingedDoorSpawn();
    assert(aw_hinged_reach && aw_trap_spring_far && aw_hinged_use==AW_HingedDoorUse);   /* given out at init */
    aw_door_glow=tk_glow;
    place_player(40,16,180);assert(AW_HingedDoorAimed(&ref,NULL,NULL,0,NULL,NULL,NULL) && ref==100);
    place_player(100,16,180);assert(!AW_HingedDoorAimed(&ref,NULL,NULL,0,NULL,NULL,NULL) && aw_hinged_aim()<0);
    assert(!aw_hinged_use() && tk_glows==0);
    aw_hinged_reach(10*5.5f);
    ref=0;assert(AW_HingedDoorAimed(&ref,NULL,NULL,0,NULL,NULL,NULL) && ref==100);
    {float d=aw_hinged_aim();printf("telekinesis: hinged door aimed at %.1f\n",d);assert(d>56 && d<=111);}
    i=casts;assert(aw_hinged_use() && tk_glows==1 && tk_mgef==59 && casts==i && AW_TrapSpell(100)==NULL);
    assert(tk_lo[0]<=4 && tk_hi[0]>=0 && tk_lo[1]<=32 && tk_hi[1]>=0);   /* over door 1's box */
    tick(.1,10);assert(edicts[1].v.angles[1]==0);                       /* shut: the trap instead */
    assert(aw_hinged_use() && tk_glows==2 && casts==i);tick(.1,10);assert(edicts[1].v.angles[1]==-90);
    aw_hinged_reach(0);
    assert(!AW_HingedDoorAimed(&ref,NULL,NULL,0,NULL,NULL,NULL) && !aw_hinged_use() && tk_glows==2);
    /* the locked, trapped door 200 (door 3, its face 96 out from 400 east): at range it glows and is refused */
    place_player(400,16,180);aw_hinged_reach(10*5.5f);
    assert(aw_hinged_use() && tk_glows==3 && casts==i && AW_TrapSpell(200));
    tick(.1,10);assert(edicts[3].v.angles[1]==0);
    /* at hand (36 out) with the effect on: no glow, refused as before */
    place_player(340,16,180);assert(aw_hinged_use() && tk_glows==3 && casts==i);
    /* a container's trap at range (aw_inventory.c through aw_trap_spring_far): sprung at it, then spent */
    assert(aw_trap_spring_far(7000)==1 && casts==i && aw_trap_spring_far(7000)==0);
    /* the trapped load door 5000 used at range (aw_scene.c: use 2) in god mode: the lock passes, the trap goes off at
     * the door, nothing cast; spent */
    edicts[2].v.flags=FL_GODMODE;
    assert(AW_HingedDoorLoadLock(5000,2) && casts==i && !AW_HingedDoorLoadLock(5000,2));
    edicts[2].v.flags=0;
    AW_TrapCounts(n);assert(n[1]==3 && n[3]==0);   /* door 100, container 7000, load door 5000: sprung, none missed */
    aw_hinged_reach(0);aw_door_glow=NULL;aw_trap_cast=NULL;
    printf("telekinesis ok\n");
}
/* DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: the hinged door in the way of a move of the player's box, for the debug walker
 * (aw_hinged_door.h AW_HingedDoorInWay, AW_HingedDoorPose), on an entity door and on a CHIM placement. A room's doors
 * are placements: the map's own trace meets the world there, so the walk named them the map and stopped (v0.0.75-dev2:
 * Arrille's Tradehouse, map tradehouse, Interior, "Seyda Neen, Arrille's Tradehouse", local -2 -17 112 facing S 176,
 * tilt 0, the hinged door 331481, lock 40, its key key_arrile; the Samarys Ancestral Tomb, map ri84f3427b6b, Interior,
 * local 78 118 16 facing E 081, tilt 0, the hinged door 167475, not locked). Asking says, unlocks and springs nothing. */
static const char *way_table=
    "AWHD1\n"
    "W doors/d0123456789abcdef.wav 0.5 1.2\n"
    "W doors/dfedcba9876543210.wav 0.25 0.9\n"
    "W doors/d00000000000000aa.wav 1 0.4\n"
    "B 0 1 Door\n"
    "B -1 -1 Gate of the Tribunal\n"
    "D 100 0 0 0\n"
    "D 150 0 0 4\n"
    "D 200 1 50 3\n"
    "D 172860 0 100 1\n"
    "L 2\n"
    "K 200 50 3 key_Private Quarters\n"
    "T 150 trap_frost00\n"
    "U used to open lock\n";
static int way_close(float a,float b,float e){return fabs(a-b)<=e;}
/* the player's box at X,Y (feet on the floor, facing west) moved DX along x: the map's own trace in *T, the door asked */
static int way_move(float x,float y,float dx,aw_hinged_way_t *w,trace_t *t){
    vec3_t s,e;
    place_player(x,y,180);
    VectorSet(s,x,y,16.625f);VectorSet(e,x+dx,y,16.625f);
    *t=SV_Move(s,pmins,pmaxs,e,MOVE_NORMAL,&edicts[2]);
    return AW_HingedDoorInWay(s,pmins,pmaxs,e,w);
}
static void way_mode(void){
    aw_hinged_way_t w;trace_t t;float amount=-1,yaw=0;int dir=-2,held=-1,i,n;const char *name,*action;
    table=way_table;setup();AW_HingedDoorInit();AW_HingedDoorMapBegin();AW_HingedDoorSpawn();
    /* the unlocked door 100 (x 0..4, y 0..32): the box walking west at y 16 meets it 4.68 of 24 units on; an entity
     * door, so the map's own trace meets it there too */
    assert(way_move(16,16,-24,&w,&t) && w.reference==100 && !strcmp(w.name,"Door"));
    assert(way_close(w.fraction,4.68f/24,.01f) && t.ent==&edicts[1] && way_close(t.fraction,w.fraction,.01f));
    assert(!w.amount && !w.dir && !w.held && !w.locked && !w.level && w.passes && !w.trapped && !w.key[0] && !w.trap[0]);
    assert(!w.origin[0] && !w.origin[1]);
    /* beside the doorway, and walking away from it: none */
    assert(!way_move(16,60,-24,&w,&t) && !w.reference);
    assert(!way_move(16,16,24,&w,&t));
    /* the locked door 200 (lock 50, its key named): locked to the player; with its key carried, or in god mode, his use
     * gets through; the asking says, unlocks and springs nothing (the lock holds after it) */
    n=subtitles;
    assert(way_move(316,16,-24,&w,&t) && w.reference==200 && !strcmp(w.name,"Gate of the Tribunal"));
    assert(w.locked && w.level==50 && w.original==50 && !w.passes && !w.key_carried);
    assert(!strcmp(w.key,"key_Private Quarters") && !w.trapped);
    carry_key(1);assert(way_move(316,16,-24,&w,&t) && w.locked && w.passes && w.key_carried);carry_key(0);
    edicts[2].v.flags=FL_GODMODE;assert(way_move(316,16,-24,&w,&t) && w.locked && w.passes && !w.key_carried);
    edicts[2].v.flags=0;
    assert(subtitles==n && AW_HingedDoorOriginalLock(200)==50);
    /* LOCK-TRAP-PROMPT-WORDS-75 (uifocus75, met here on the v0.0.75-dev4 line): the locked door's action line reads the
     * key first and one word ("E: Open", nothing readied, its key not carried); the lock is the status line's, not the
     * action's (before, "Locked") */
    place_player(340,16,180);assert(AW_HingedDoorHint(&name,&action) && !strcmp(action,"E: Open"));
    /* a script's Unlock: no longer locked */
    script_ref=200;script_level=0;aw_object_lock_level=script_lock;
    assert(way_move(316,16,-24,&w,&t) && !w.locked && !w.level && w.passes);
    aw_object_lock_level=NULL;
    /* the pose: used from in front, it turns away and stands open; the doorway is clear then */
    place_player(40,16,180);assert(AW_HingedDoorUse());
    assert(AW_HingedDoorPose(100,&amount,&dir,&held) && amount==0 && dir==1 && !held);
    tick(.1,3);assert(AW_HingedDoorPose(100,&amount,&dir,&held) && amount>20 && amount<40 && dir==1);
    tick(.1,10);assert(AW_HingedDoorPose(100,&amount,&dir,&held) && amount==90 && !dir);
    assert(!way_move(16,16,-24,&w,&t));
    assert(!AW_HingedDoorPose(999,&amount,&dir,&held));
    /* the player in its swing: it holds against him (HELD) till he steps back */
    AW_HingedDoorMapBegin();edicts[1].v.angles[1]=0;SV_LinkEdict(&edicts[1],false);AW_HingedDoorSpawn();
    {int (*kept)(unsigned,int)=aw_door_open;
     leaf_flag=0;aw_door_open=flag_door;
     place_player(20,16,180);assert(AW_HingedDoorUse());tick(.1,10);
     assert(AW_HingedDoorPose(100,&amount,&dir,&held) && held && dir==1 && amount>0 && amount<90);
     assert(leaf_flag==1);   /* the open flag is up since the press: no sign that the door stands open */
     place_player(60,16,180);tick(.1,12);   /* out of its swing it turns on by itself, with no second use */
     assert(AW_HingedDoorPose(100,&amount,&dir,&held) && amount==90 && !held && !dir);
     aw_door_open=kept;}
    /* a CHIM placement, a room's door with no entity: the map's own trace meets the world; asked, the door is named */
    chim_door=&edicts[5];memset(chim_door,0,sizeof(*chim_door));chim_door->v.modelindex=2;
    chim_door->v.solid=SOLID_BSP;chim_door->v.movetype=MOVETYPE_PUSH;
    world.hulls[0]=door.hulls[0];world.hulls[1]=door.hulls[1];
    for(i=1;i<5;i++)if(i!=2){SV_UnlinkEdict(&edicts[i]);edicts[i].free=1;}
    aw_chim_door_yaw=chim_yaw;aw_chim_door_clip=chim_clip;
    AW_HingedDoorMapBegin();yaw=0;assert(AW_HingedDoorPlacement(7,200,chim_door->v.origin,32.2f,&yaw) && yaw==0);
    assert(way_move(16,16,-24,&w,&t) && t.ent==sv.edicts && t.fraction<1);
    assert(w.reference==200 && way_close(w.fraction,t.fraction,.01f) && w.locked && w.level==50 && !w.passes);
    assert(AW_HingedDoorPose(200,&amount,&dir,&held) && amount==0 && !dir && !held);
    /* the trapped door 150 (not locked, its trap armed): the use would spring it */
    AW_HingedDoorMapBegin();yaw=0;assert(AW_HingedDoorPlacement(7,150,chim_door->v.origin,32.2f,&yaw));
    assert(way_move(16,16,-24,&w,&t) && w.reference==150 && !w.locked && w.passes && w.trapped);
    assert(!strcmp(w.trap,"trap_frost00") && AW_TrapSpell(150));
    /* the unlocked door 100 as a placement: the use key opens it */
    AW_HingedDoorMapBegin();yaw=0;assert(AW_HingedDoorPlacement(7,100,chim_door->v.origin,32.2f,&yaw));
    assert(way_move(16,16,-24,&w,&t) && w.reference==100 && w.passes && !w.trapped && !w.locked);
    printf("way ok\n");
}

int main(int argc,char **argv){
    assert(argc==2);
    if(!strcmp(argv[1],"telekinesis")){telekinesis_mode();return 0;}
    if(!strcmp(argv[1],"owners")){owners_mode();return 0;}
    if(!strcmp(argv[1],"ownerrules")){owner_rules_mode();return 0;}
    if(!strcmp(argv[1],"keyonly")){key_only_mode();return 0;}
    if(!strcmp(argv[1],"traps")){traps_mode();return 0;}
    if(!strcmp(argv[1],"containerlocks")){container_locks_mode();return 0;}
    if(!strcmp(argv[1],"movers")){movers_mode();return 0;}
    if(!strcmp(argv[1],"turns")){turns_mode();return 0;}
    if(!strcmp(argv[1],"adopt")){adopt_mode();return 0;}
    if(!strcmp(argv[1],"touch")){touch_mode();return 0;}
    if(!strcmp(argv[1],"locks")){locks_mode();return 0;}
    if(!strcmp(argv[1],"kept")){kept_mode();return 0;}
    if(!strcmp(argv[1],"way")){way_mode();return 0;}
    if(!strcmp(argv[1],"leafbox")){leaf_box_mode();return 0;}
    if(!strcmp(argv[1],"table"))table_mode();
    else if(!strcmp(argv[1],"badtable"))bad_table_mode();
    else if(!strcmp(argv[1],"door"))door_mode();
    else if(!strcmp(argv[1],"chim"))chim_mode();
    else if(!strcmp(argv[1],"census"))census_mode();
    else return 1;
    return 0;
}
