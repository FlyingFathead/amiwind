/* SPDX-License-Identifier: GPL-3.0-only
 * NPC-SCRIPTED-ROUTINES-SWEEP-74: the scripted-routine bench. One script of the game, compiled at run time from the
 * player's own masters by the builder's own compiler and writer (tests/routine_bench.py), runs here through the real
 * engine modules, linked whole: the script interpreter (aw_mwvm.c), the script host (aw_mwhost.c), the ambient actor AI
 * (aw_ambient.c, its engine part), the actor record (aw_actorstate.c), the companion's follow think (aw_companion.c),
 * the paths (aw_npcpath.c), the move rules (aw_move_rules.c), the clock (aw_clock.c) and the state, journal history and
 * world change list (aw_state.c, aw_jhist.c, aw_ledger.c). This file is the world they run in, as small as they allow:
 *   - a server with one map (an exterior on the quarter scale, or a room with its worldspawn's cell number and id), the
 *     player's edict and the actors as the engine makes them: an aw_npc or aw_creature edict with its reference
 *     (aw_ref) and record id (aw_source_id), no health of its own (world.qc sets none on a resident), thinking;
 *   - the game code's extra fields made on demand (ED_FindField / GetEdictFieldValue), the files read from one folder
 *     (COM_FOpenFile), the console printed, the cvars registered with their defaults;
 *   - flat open ground: a step goes where it is aimed (AW_ActorStep) and every trace is clear (SV_Move), but for the
 *     walls and the floor a scenario sets; every point is in the open (SV_PointContents); an actor's animation has its
 *     walk (AW_AnimOf), so it can walk;
 *   - a load door (FOLLOWER-STANDS-AFTER-DOOR-74): the player's followers leave with their entity blocks and packages
 *     (aw_mwhost.c followers, as aw_scene.c calls it), the old map's edicts go and the modules' map state is reset (as
 *     sv_main.c SV_SpawnServer does), and they arrive beside the player in the new map (the world change list's row and
 *     the spawn of a visitor, aw_actors.c AW_ActorsArriveHere and AW_ActorsSpawnVisitor, modelled here);
 *   - a fight's body state (AW_CombatSlotState): 2 for an actor the scenario marks dead, 0 otherwise.
 * Everything else an engine module calls and no module here defines is a generated stub (tests/routine_bench.py: it
 * returns 0 and counts its calls; the counts are printed at the end, the paths this bench does not model).
 *
 * The scenario (argv[1]) is one line a command, in the order given:
 *   data DIR                      the folder with mwscript.awm and npc-ambient.lut
 *   map ext [X Y HALF] | room NUMBER ID
 *                                 the map: outdoors (game units / 4; the square of half-size HALF around X Y, game
 *                                 units, as an area map holds a part of the island; named as an area map, vf4095, so
 *                                 the modules read it as an exterior), or the room NUMBER (its cell id ID, no spaces:
 *                                 '_' for ' ')
 *   shift X Y Z                   the map's shift (map units = game units / 4 + shift): a recentred room's, or an
 *                                 exterior area map's origin, negated (ESCORT-FOLLOW-QUESTS-IN-PLAY-74)
 *   clock HOUR MINUTE             the game clock at the start
 *   player X Y Z                  the player, in game units
 *   actor REF ID npc|creature X Y Z [dead] [health H]   an actor edict (in every ID, a room's and a quest's
 *                                 too, '|' stands for a space)
 *   object REF ID X Y Z           an activator, door or container edict with its reference
 *   enable REF                    the actor REF enabled when the game starts it disabled (the console's Enable)
 *   console TEXT                  a line of the original's console (aw_mwhost.c AW_MwConsoleLine)
 *   ambient [WORDS]               the engine console's "chim actors ambient WORDS" (aw_ambient.c AW_AmbientCommand:
 *                                 bare, its counters and the travels' records; travelend openmw|old, reset, ...)
 *   tick                          run one frame now (the first loads the scripts and attaches the map's; a local,
 *                                 a StartScript or a trace needs it first)
 *   watch SCRIPT [REF]            report SCRIPT's instance (REF: the placed one; 0 or none: the global one)
 *   trace REF                     the interpreter's bounded trace of REF's script runs (AW_MwvmTrace)
 *   start SCRIPT                  StartScript (a global script, as its starter or a dialogue result starts it)
 *   local REF SCRIPT SLOT BITS    a local of REF's instance (0: the global instance of SCRIPT)
 *   global INDEX BITS             a global variable
 *   journal QUEST INDEX           the journal (SetJournalIndex)
 *   follow REF TARGET [HOURS [X Y Z]]   an AIFollow as a dialogue result starts it (TARGET a reference, 0 the
 *                                 player; HOURS its duration, X Y Z its final point in game units)
 *   escort REF TARGET X Y Z [HOURS]   an AIEscort of TARGET to X Y Z (game units)
 *   travel REF X Y Z              an AITravel to X Y Z (game units)
 *   wander REF DISTANCE [HOURS [REPEAT [I2 I3 I4 I5 I6 I7 I8 I9]]]   a script's AIWander (no idles unless the eight
 *                                 chances follow: it walks at every choice)
 *   idles REF                     the actor's animation table holds idle2..idle9, ten frames each at ten a second, so its
 *                                 Wander plays them (AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75); without, it has none
 *   span REF                      from here on, the farthest REF goes from where it stands now
 *   spanout REF                   that farthest, and where it is now from there and from its spawn (game units)
 *   free REF                      the actor's edict freed (an actor that is gone)
 *   pkgsave                       the packages' saved block (AWPK), printed in hex
 *   pkgload [HEX]                 a saved game's load: the slots stale, the block (the last saved one, or HEX) read
 *   moveplayer X Y Z SECONDS      the player walks there (game units) over SECONDS from the next frame
 *   wall x|y AT [FROM TO [TOP]]   a wall along the plane x = AT or y = AT (game units), endless or from FROM to TO along
 *                                 the other axis (FROM >= TO: endless), endless in height or up to the height TOP (game
 *                                 units, a low wall: FOLLOW-START-SIGHT-FROM-FEET-74): a trace (a point or a box) that
 *                                 crosses it below its top stops there, one that starts across it is in the solid, an
 *                                 actor's step does not cross it; a trace wholly above its top passes
 *   bodies                        from here on the player and the actors stand in the engine's own boxes instead of the
 *                                 bench's small ones (FOLLOW-START-SIGHT-FROM-FEET-74): an actor's origin at its soles,
 *                                 its box 0 to 33.25 map units high and 7.32 by 7.12 wide, no view offset (world.qc
 *                                 aw_npc_floor; a creature too); the player's origin in the middle of the same box
 *                                 (-16.625 to 16.625), its eye 13.3 over the origin (world.qc PutClientInServer). The
 *                                 player now and every actor spawned after this line
 *   floor                         a floor at the player's feet as it stands now: a trace going down onto it stops there
 *                                 (one that starts below it is not stopped, so the actors' own steps are as before)
 *   door X Y Z YAW [ext [cross] | room NUMBER ID] [SX SY SZ]
 *                                 the player through a load door into another map, of the same kind or the one named
 *                                 (an exterior area map, or the room NUMBER with its cell id ID), with the shift SX SY
 *                                 SZ (else the same), at X Y Z (game units) facing YAW (degrees): its followers go
 *                                 along and arrive (the walls and the floor stay); "ext cross" is a region map's load
 *                                 (the player walks on into the next area map: AW_SceneLoadVia "region crossing")
 *   frames N DT                   N frames of DT seconds
 *   paralyse REF MAGNITUDE        a Paralyze of MAGNITUDE on the actor REF in the effect pool from here on (0: none), as
 *                                 a cast, a scroll or a strike lands it (ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76; aw_effects.c
 *                                 is not linked: the pool's every other answer is 0, as its counted stub gave)
 *   pose REF                      the actor's frame and its aw_moving field (1: the game code steps no standing pose)
 *   facing REF                    the actor's facing (yaw, degrees), its aw_moving field and where it is (map units)
 * Output (stdout), one line an event: call, pkg, moved, near, local, run, journal, con, span, spanout, pose, facing,
 * door, arrive, stub, end. */
#include "quakedef.h"
#include "aw_mwvm.h"
#include "aw_anim.h"
#include "aw_ambient.h"
#include "aw_clock.h"
#include "aw_actorstate.h"
#include "aw_questdbg.h"
#include "aw_actors.h"
#include "aw_skel.h"
#include <stdarg.h>
#include <ctype.h>

/* ---------------------------------------------------------------- the server and the game code */
server_t sv;
server_static_t svs;
client_static_t cls;
edict_t *sv_player;
keydest_t key_dest=key_game;
double host_frametime,realtime;
int host_framecount;
dprograms_t *progs;
char *pr_strings;
ddef_t *pr_fielddefs;
int pr_edict_size;
globalvars_t *pr_global_struct;
static globalvars_t globals_block;
static dprograms_t progs_block;
static client_t client;
static model_t world;
static char entities_text[16384];
static char data_dir[512];
static double clock_now;
static int frame;

#define STRINGS (1<<20)
static char strings[STRINGS];static int nstrings=1;
static int string_of(const char *s){
    int at=nstrings,n=(int)strlen(s)+1;
    if(nstrings+n>STRINGS){printf("bench: strings full\n");exit(3);}
    memcpy(strings+nstrings,s,(size_t)n);nstrings+=n;return at;
}
char *ED_NewString(char *s){return strings+string_of(s);}

/* the game code's fields after the C ones, made on demand: three cells each (a vector fits) */
#define FIELDS 160
static ddef_t fields[FIELDS];static int nfields,field_base;
ddef_t *ED_FindField(char *name){
    int i;
    for(i=0;i<nfields;i++)if(!strcmp(strings+fields[i].s_name,name))return &fields[i];
    if(nfields>=FIELDS){printf("bench: fields full at %s\n",name);exit(3);}
    fields[nfields].type=2;fields[nfields].ofs=(unsigned short)(field_base+3*nfields);fields[nfields].s_name=string_of(name);
    return &fields[nfields++];
}
eval_t *GetEdictFieldValue(edict_t *ed,char *field){
    ddef_t *d=ED_FindField(field);
    return d?(eval_t *)((char *)&ed->v+d->ofs*4):NULL;
}
edict_t *EDICT_NUM(int n){
    if(n<0 || n>=sv.max_edicts){printf("bench: EDICT_NUM %d out of range\n",n);exit(3);}
    return (edict_t *)((byte *)sv.edicts+n*pr_edict_size);
}
int NUM_FOR_EDICT(edict_t *e){
    int n=(int)(((byte *)e-(byte *)sv.edicts)/pr_edict_size);
    if(n<0 || n>=sv.max_edicts){printf("bench: NUM_FOR_EDICT bad pointer\n");exit(3);}
    return n;
}
edict_t *ED_Alloc(void){
    edict_t *e;
    if(sv.num_edicts>=sv.max_edicts){printf("bench: edicts full\n");exit(3);}
    e=EDICT_NUM(sv.num_edicts++);memset(e,0,pr_edict_size);return e;
}
void ED_Free(edict_t *e){e->free=true;e->freetime=(float)sv.time;}

/* ---------------------------------------------------------------- files, console, cvars, time */
int com_fopen_buffer;
int COM_FOpenFile(char *filename,FILE **file){
    char path[1024];long n;FILE *f;
    snprintf(path,sizeof(path),"%s/%s",data_dir,filename);
    *file=NULL;
    if(!(f=fopen(path,"rb")))return -1;
    fseek(f,0,SEEK_END);n=ftell(f);fseek(f,0,SEEK_SET);
    *file=f;return (int)n;
}
static void con_line(const char *head,const char *format,va_list a){
    char b[2048];int n;
    vsnprintf(b,sizeof(b),format,a);
    for(n=(int)strlen(b);n>0 && (b[n-1]=='\n' || b[n-1]=='\r');n--)b[n-1]=0;
    if(b[0])printf("%s %d %s\n",head,frame,b);
}
void Con_Printf(char *format,...){va_list a;va_start(a,format);con_line("con",format,a);va_end(a);}
void Con_DPrintf(char *format,...){va_list a;va_start(a,format);con_line("con",format,a);va_end(a);}
void Con_SafePrintf(char *format,...){va_list a;va_start(a,format);con_line("con",format,a);va_end(a);}
void Sys_Printf(char *format,...){va_list a;va_start(a,format);con_line("con",format,a);va_end(a);}
/* the words of the Quake console command the scenario's "ambient" line runs (cmd.c Cmd_Argc and Cmd_Argv: an
 * argument past the last is the empty string) */
static int bench_argc;static char *bench_argv[16];
int Cmd_Argc(void){return bench_argc;}
char *Cmd_Argv(int arg){return arg>=0 && arg<bench_argc?bench_argv[arg]:"";}
void Sys_Error(char *format,...){va_list a;va_start(a,format);con_line("error",format,a);va_end(a);exit(4);}
void Host_Error(char *format,...){va_list a;va_start(a,format);con_line("error",format,a);va_end(a);exit(4);}
double Sys_FloatTime(void){return clock_now;}
static cvar_t *cvars[256];static int ncvars;
void Cvar_RegisterVariable(cvar_t *v){
    v->value=(float)atof(v->string);
    if(ncvars<256)cvars[ncvars++]=v;
}
static cvar_t *cvar_find(const char *name){int i;for(i=0;i<ncvars;i++)if(!strcmp(cvars[i]->name,name))return cvars[i];return NULL;}
float Cvar_VariableValue(char *name){cvar_t *v=cvar_find(name);return v?v->value:0;}
void Cvar_SetValue(char *name,float value){cvar_t *v=cvar_find(name);if(v)v->value=value;}
void Cvar_Set(char *name,char *value){cvar_t *v=cvar_find(name);if(v)v->value=(float)atof(value);}
void *AW_TryMalloc(unsigned long size){return calloc(1,size?size:1);}
void *AW_TryCalloc(unsigned long count,unsigned long size){return calloc(count?count:1,size?size:1);}
void *AW_TryRealloc(void *old,unsigned long size){return realloc(old,size?size:1);}
int Q_strcasecmp(char *a,char *b){return strcasecmp(a,b);}
int Q_strncasecmp(char *a,char *b,int n){return strncasecmp(a,b,(size_t)n);}
float Q_atof(char *s){return (float)atof(s);}
int Q_atoi(char *s){return atoi(s);}

/* ---------------------------------------------------------------- the map: open flat ground, the quarter scale */
static int outdoors;
#define EXT_ID 4095            /* an exterior map's name: an area map's (vfNNNN), from the last ID down, door by door */
#define EXT_NAME "vf4095"
/* an exterior map: the square of half-size window[2] around window[0..1] (game); SHIFT: the map's frame, map units =
 * game units / 4 + SHIFT (a recentred room's shift; an exterior's: its area map's origin, negated) */
static float shift[3],window[3];
static int in_window(const float *source){
    return window[2]<=0 || (fabs(source[0]-window[0])<=window[2] && fabs(source[1]-window[1])<=window[2]);
}
int AW_SourceToWorld(const char *name,const float *source,float *out){
    int i;
    if(!outdoors || !name || strcmp(name,sv.name) || !in_window(source))return 0;
    for(i=0;i<3;i++)out[i]=source[i]*0.25f+shift[i];
    return 1;
}
int AW_WorldToSource(const char *name,const float *local,float *out){
    int i;
    if(!outdoors || !name || strcmp(name,sv.name))return 0;
    for(i=0;i<3;i++)out[i]=(local[i]-shift[i])*4.0f;
    return 1;
}
int AW_WorldContains(const char *name,const float *local){
    float s[3];
    if(!outdoors || !name || strcmp(name,sv.name))return 0;
    s[0]=(local[0]-shift[0])*4.0f;s[1]=(local[1]-shift[1])*4.0f;s[2]=0;
    return in_window(s);
}
static unsigned long steps,traces;
/* the scenario's walls (planes of one axis, map units; LOW: up to the height TOP only) and its floor (map units), none
 * by default */
#define WALLS 8
static struct {int axis,low;float at,from,to,top;} walls[WALLS];static int nwalls,floor_on;static float floor_z;
/* the box MINS..MAXS at P against the wall W's length (along its other horizontal axis; from >= to: endless) and its
 * height (a low wall: the box's bottom under its top) */
static int on_wall(int w,const float *p,const float *mins,const float *maxs){
    int b=1-walls[w].axis;
    if(walls[w].low && p[2]+mins[2]>=walls[w].top)return 0;   /* wholly above a low wall */
    return walls[w].from>=walls[w].to || (p[b]+maxs[b]>walls[w].from && p[b]+mins[b]<walls[w].to);
}
/* the walls against the box MINS..MAXS moved from START to END: T's fraction, plane and solid flags */
static void walls_trace(const float *start,const float *mins,const float *maxs,const float *end,trace_t *t){
    int i,k;
    for(i=0;i<nwalls;i++){
        /* the box's span along the wall's axis, at the start and at the end */
        int a=walls[i].axis;float at=walls[i].at,lo=start[a]+mins[a],hi=start[a]+maxs[a],move=end[a]-start[a],f,p[3];
        if(lo<at && hi>at){
            if(on_wall(i,start,mins,maxs)){t->startsolid=t->allsolid=true;t->fraction=0;return;}
            continue;
        }
        if(move>0 && hi<=at && end[a]+maxs[a]>at)f=(at-hi)/move;
        else if(move<0 && lo>=at && end[a]+mins[a]<at)f=(lo-at)/-move;
        else continue;
        for(k=0;k<3;k++)p[k]=start[k]+(end[k]-start[k])*f;
        if(!on_wall(i,p,mins,maxs))continue;   /* it passes the wall's end */
        if(f<t->fraction){
            t->fraction=f;t->plane.normal[0]=t->plane.normal[1]=t->plane.normal[2]=0;t->plane.normal[a]=move>0?-1:1;}
    }
}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *passedict){
    trace_t t;int i;(void)type;(void)passedict;
    memset(&t,0,sizeof(t));t.fraction=1;traces++;
    walls_trace(start,mins,maxs,end,&t);
    if(!t.startsolid && floor_on && end[2]<start[2] && start[2]+mins[2]>=floor_z && end[2]+mins[2]<floor_z){
        float f=(start[2]+mins[2]-floor_z)/(start[2]-end[2]);
        if(f<t.fraction){t.fraction=f;t.plane.normal[0]=t.plane.normal[1]=0;t.plane.normal[2]=1;}
    }
    for(i=0;i<3;i++)t.endpos[i]=t.fraction>=1?end[i]:start[i]+(end[i]-start[i])*t.fraction;
    return t;
}
int SV_PointContents(vec3_t p){(void)p;return CONTENTS_EMPTY;}
void SV_LinkEdict(edict_t *ent,qboolean touch_triggers){(void)ent;(void)touch_triggers;}
void SV_UnlinkEdict(edict_t *ent){(void)ent;}
qboolean AW_ActorStep(edict_t *e,vec3_t move,double dt){
    /* a step that would cross a wall is not taken (the walls only: no wall, every step goes where it is aimed) */
    if(nwalls){
        trace_t t;vec3_t to;
        memset(&t,0,sizeof(t));t.fraction=1;VectorAdd(e->v.origin,move,to);
        walls_trace(e->v.origin,e->v.mins,e->v.maxs,to,&t);
        if(t.fraction<1)return false;
    }
    (void)dt;VectorAdd(e->v.origin,move,e->v.origin);steps++;return true;
}
qboolean AW_ActorSettle(edict_t *e){(void)e;return false;}
static aw_anim_t walker_anim;
const aw_anim_t *AW_AnimOf(struct edict_s *e){(void)e;return &walker_anim;}
/* `idles REF` (AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75): one model whose animation table holds idle2..idle9, ten frames
 * each at ten a second, which aw_ambient.c play_idle reads (its model's alias header, aw_skel.h); every other model and
 * table answers as the counted stubs did (no header, group 0, nothing written) */
static aw_skel_table_t idle_table;static aliashdr_t idle_header;static model_t idle_model;
void *Mod_Extradata(model_t *m){return m==&idle_model?(void *)&idle_header:NULL;}
int AW_SkelGroup(const aw_skel_table_t *t,const char *name){
    if(t!=&idle_table)return 0;
    return !strncmp(name,"idle",4) && name[4]>='2' && name[4]<='9' && !name[5]?name[4]-'2':-1;
}
void AW_SkelGroupAt(const aw_skel_table_t *t,int index,aw_skel_group_t *out){
    if(t!=&idle_table)return;
    memset(out,0,sizeof(*out));out->first=(unsigned)(index*10);out->last=out->first+9;
}
/* the saved named facts (aw_story.c) a script's control, menu and moon switches go to: kept */
int AW_ControlSet(int controls,int enable){(void)controls;(void)enable;return 1;}
int AW_StoryMenuEnable(int menus){(void)menus;return 1;}
int AW_MoonRedSet(int red){(void)red;return 1;}

/* ---------------------------------------------------------------- the actors */
#define ACTORS 160   /* more than the 128 actor slots (SAVE-PACKAGES-LOAD-READS-64-75) */
static struct {edict_t *e;uint32_t ref;char id[64];int dead;float start[3],at[3];int kind,done,moved,started,near,off;
               edict_t *target;float spawn[3],span_at[3],span_max;int span_on;} actors[ACTORS];
static int nactors;
static int actor_index(const edict_t *e){int i;for(i=0;i<nactors;i++)if(actors[i].e==e)return i;return -1;}
static const char *who(const edict_t *e){
    static char b[4][80];static int k;int i;
    if(!e)return "none";
    if(e==sv_player)return "player";
    k=(k+1)&3;i=actor_index(e);
    if(i<0)snprintf(b[k],sizeof(b[k]),"edict%d",NUM_FOR_EDICT((edict_t *)e));
    else snprintf(b[k],sizeof(b[k]),"%lu",(unsigned long)actors[i].ref);
    return b[k];
}
int AW_CombatSlotState(edict_t *e,float *health){
    int i=actor_index(e);
    if(health)*health=0;
    return i>=0 && actors[i].dead?2:0;
}
/* the effect pool as the scenario's `paralyse` lines set it (aw_effects.h AW_EffectsMagnitude): a Paralyze (45) of a
 * magnitude on a reference, every other effect 0 */
#define PARALYSED 8
static struct {uint32_t ref;float magnitude;} paralysed[PARALYSED];static int nparalysed;
float AW_EffectsMagnitude(uint32_t owner,int effect,int arg){
    int i;(void)arg;
    if(effect!=45)return 0;
    for(i=0;i<nparalysed;i++)if(paralysed[i].ref==owner)return paralysed[i].magnitude;
    return 0;
}
/* a record id on a command line: '|' stands for its spaces ('_' is a character of many ids) */
static void underscores(char *s){for(;*s;s++)if(*s=='|')*s=' ';}
/* `bodies` (FOLLOW-START-SIGHT-FROM-FEET-74): the engine's own boxes (world.qc) from here on, 0 the bench's small ones */
static int bodies_on;
static edict_t *spawn_at(uint32_t ref,const char *id,int creature,const float origin[3]){
    edict_t *e=ED_Alloc();
    e->v.classname=string_of(creature?"aw_creature":"aw_npc");
    VectorCopy(origin,e->v.origin);
    if(bodies_on){   /* world.qc aw_npc_floor: the origin at the soles, no view offset */
        e->v.mins[0]=-7.32f;e->v.mins[1]=-7.12f;e->v.mins[2]=0;e->v.maxs[0]=7.32f;e->v.maxs[1]=7.12f;e->v.maxs[2]=33.25f;
        e->v.view_ofs[2]=0;
    }else{e->v.mins[0]=e->v.mins[1]=-7;e->v.mins[2]=-24;e->v.maxs[0]=e->v.maxs[1]=7;e->v.maxs[2]=8;e->v.view_ofs[2]=6;}
    e->v.solid=SOLID_SLIDEBOX;e->v.movetype=MOVETYPE_STEP;e->v.flags=FL_MONSTER|FL_ONGROUND;
    e->v.nextthink=1;e->v.health=0;   /* a resident: thinking, no health of its own (world.qc aw_npc) */
    GetEdictFieldValue(e,"aw_ref")->_float=(float)ref;
    GetEdictFieldValue(e,"aw_source_id")->string=string_of(id);
    return e;
}
static edict_t *spawn(uint32_t ref,const char *id,int creature,const float game[3]){
    float o[3];int i;
    for(i=0;i<3;i++)o[i]=game[i]*0.25f+shift[i];
    return spawn_at(ref,id,creature,o);
}

/* ---------------------------------------------------------------- a load door: the followers' arrival */
void (*aw_scene_followers)(struct edict_s *player,int leave);   /* aw_scene.c's in the engine; aw_mwhost.c sets it */
/* aw_scene.c's load in flight: its map and how it started. Only the bench's region crossing ("door ... ext cross")
 * names them, while its followers leave; any other door has none pending, as before */
static char crossing_to[16];static int crossing_now;
const char *AW_SceneLoadTarget(void){return crossing_now?crossing_to:NULL;}
const char *AW_SceneLoadVia(void){return crossing_now?"region crossing":"door";}
#define ARRIVALS 8
static struct {unsigned ref;float origin[3],yaw;} arrivals[ARRIVALS];static int narrivals;
/* aw_actors.c: REFERENCE's row of the world change list puts it in this map at ORIGIN; here the place its spawn takes */
int AW_ActorsArriveHere(unsigned reference,const float origin[3],float yaw){
    if(narrivals>=ARRIVALS)return 0;
    arrivals[narrivals].ref=reference;VectorCopy(origin,arrivals[narrivals].origin);arrivals[narrivals].yaw=yaw;
    narrivals++;
    printf("arrive %d %u at %.1f %.1f %.1f\n",frame,reference,origin[0],origin[1],origin[2]);
    return 1;
}
/* the value of KEY in an entity block, as the map's entity text writes it ("key" "value") */
static int block_value(const char *text,unsigned long length,const char *key,char *out,int size){
    unsigned long i,n=strlen(key);int k=0;
    for(i=0;i+n+2<length;i++){
        if(text[i]!='"' || strncmp(text+i+1,key,n) || text[i+1+n]!='"')continue;
        for(i+=n+2;i<length && (text[i]==' ' || text[i]=='\t');i++);
        if(i>=length || text[i]!='"')return 0;
        for(i++;i<length && text[i]!='"' && k<size-1;i++)out[k++]=text[i];
        out[k]=0;
        return 1;
    }
    return 0;
}
/* aw_actors.c: an actor of another place spawned from its entity block at its row's place. Only an arrival through a
 * door is modelled (another visitor, a placed or moved actor, is not: NULL, as the counted stub gave before); the
 * scenario's actor of that reference is its new edict from here on. */
edict_t *AW_ActorsSpawnVisitor(const char *text,unsigned long length){
    char value[64],kind[32],id[64];unsigned ref;int i,k;edict_t *e;
    if(!block_value(text,length,"aw_ref",value,sizeof(value)))return NULL;
    ref=(unsigned)strtoul(value,NULL,10);
    for(k=0;k<narrivals && arrivals[k].ref!=ref;k++);
    if(k==narrivals || !block_value(text,length,"classname",kind,sizeof(kind)) ||
       !block_value(text,length,"aw_source_id",id,sizeof(id)))return NULL;
    e=spawn_at(ref,id,!strcmp(kind,"aw_creature"),arrivals[k].origin);e->v.angles[1]=arrivals[k].yaw;
    arrivals[k]=arrivals[--narrivals];
    for(i=0;i<nactors;i++)if(actors[i].ref==ref){
        actors[i].e=e;VectorCopy(e->v.origin,actors[i].start);VectorCopy(e->v.origin,actors[i].spawn);
        actors[i].moved=actors[i].near=0;
        if(actors[i].target!=sv_player)actors[i].target=NULL;   /* another actor's edict of the old map is gone */
    }
    return e;
}

/* ---------------------------------------------------------------- the reports: the hooks, the journal, the locals */
static int (*real_wander)(struct edict_s *,int,int,int,const unsigned char [8],int);
static int (*real_travel)(struct edict_s *,const float [3]);
static int (*real_follow)(struct edict_s *,struct edict_s *,float,const float *);
static int (*real_package)(struct edict_s *,struct edict_s *,int,float,const float *,long);
static void started(edict_t *e,int ok,edict_t *target){
    int i=actor_index(e);
    if(i>=0 && ok){
        VectorCopy(e->v.origin,actors[i].start);actors[i].started++;actors[i].moved=0;actors[i].near=0;
        actors[i].target=target;
    }
}
static int bench_wander(struct edict_s *e,int distance,int duration,int hour,const unsigned char idle[8],int repeat){
    int ok=real_wander(e,distance,duration,hour,idle,repeat);
    printf("call %d wander %s distance %d duration %d repeat %d ok %d\n",frame,who(e),distance,duration,repeat,ok);
    started(e,ok,NULL);return ok;
}
static int bench_travel(struct edict_s *e,const float to[3]){
    int ok=real_travel(e,to);
    printf("call %d travel %s to %.1f %.1f %.1f from %.1f %.1f %.1f ok %d\n",frame,who(e),to[0],to[1],to[2],
           e?e->v.origin[0]:0,e?e->v.origin[1]:0,e?e->v.origin[2]:0,ok);
    started(e,ok,NULL);return ok;
}
static int bench_follow(struct edict_s *e,struct edict_s *target,float hours,const float *final){
    int ok=real_follow(e,target,hours,final);
    printf("call %d follow %s target %s hours %.1f final %d ok %d\n",frame,who(e),who(target),hours,final!=NULL,ok);
    started(e,ok,target);return ok;
}
static int bench_package(struct edict_s *e,struct edict_s *target,int kind,float hours,const float *point,long place){
    int ok=real_package(e,target,kind,hours,point,place);
    printf("call %d package %s kind %d target %s hours %.1f place %ld ok %d\n",frame,who(e),kind,who(target),hours,place,ok);
    started(e,ok,target);return ok;
}
extern void (*aw_event_journal)(const char *quest,int32_t index,int32_t was,int how);
static void bench_journal(const char *quest,int32_t index,int32_t was,int how){
    printf("journal %d %s %ld was %ld how %d\n",frame,quest,(long)index,(long)was,how);
}
static void trace_out(const char *line){printf("trace %d %s\n",frame,line);}

#define WATCHES 8
static struct {int script;uint32_t ref;int count;uint32_t cells[64];int seen;float last_run;} watches[WATCHES];
static int nwatches;
static void locals_each(void *user,uint32_t reference,int script,int global,int running,const aw_mwcell_t *cells,int count){
    int w;(void)user;
    for(w=0;w<nwatches;w++){
        int i,changed=0;
        if(watches[w].script!=script || (watches[w].ref?reference!=watches[w].ref:!global))continue;
        if(count>64)count=64;
        for(i=0;i<count;i++)if(!watches[w].seen || watches[w].cells[i]!=(uint32_t)cells[i].i)changed=1;
        if(!watches[w].seen || count!=watches[w].count)changed=1;
        if(changed){
            printf("local %d %d %lu running %d",frame,script,(unsigned long)reference,running);
            for(i=0;i<count;i++){watches[w].cells[i]=(uint32_t)cells[i].i;printf(" %lu",(unsigned long)watches[w].cells[i]);}
            printf("\n");
        }
        watches[w].count=count;watches[w].seen=1;
    }
}
static void observe(void){
    int i,k,n=AW_MwvmInstanceCount();
    AW_MwvmLocalsEach(locals_each,NULL);
    for(k=0;k<n;k++){
        aw_mwvm_instance_t *in=AW_MwvmInstance(k);int w;
        if(!in || !(in->flags&AWI_USED))continue;
        for(w=0;w<nwatches;w++){
            if(watches[w].script!=in->script || (watches[w].ref?in->reference!=watches[w].ref:!(in->flags&AWI_GLOBAL)))continue;
            if(in->last_run!=watches[w].last_run){
                watches[w].last_run=in->last_run;
                printf("run %d %d %lu flags %u\n",frame,in->script,(unsigned long)in->reference,(unsigned)in->flags);
            }
        }
    }
    for(i=0;i<nactors;i++){
        edict_t *e=actors[i].e;int done=0,kind=AW_AmbientAiPackage(e,&done),off=AW_ObjectDisabled(actors[i].ref)!=0;
        float dx,dy;
        if(off!=actors[i].off){   /* a script's Disable or Enable (the frame it is seen) */
            printf("disabled %d %lu %d\n",frame,(unsigned long)actors[i].ref,off);actors[i].off=off;}
        if(kind!=actors[i].kind || done!=actors[i].done){
            printf("pkg %d %lu kind %d done %d at %.1f %.1f %.1f\n",frame,(unsigned long)actors[i].ref,kind,done,
                   e->v.origin[0],e->v.origin[1],e->v.origin[2]);
            actors[i].kind=kind;actors[i].done=done;
        }
        if(actors[i].span_on){   /* the farthest it went from where `span` was given (game units, in the plane) */
            float sx=e->v.origin[0]-actors[i].span_at[0],sy=e->v.origin[1]-actors[i].span_at[1],d=4*(float)sqrt(sx*sx+sy*sy);
            if(d>actors[i].span_max)actors[i].span_max=d;
        }
        dx=e->v.origin[0]-actors[i].start[0];dy=e->v.origin[1]-actors[i].start[1];
        if(actors[i].started && !actors[i].moved && dx*dx+dy*dy>4*4){
            actors[i].moved=1;
            printf("moved %d %lu at %.1f %.1f %.1f\n",frame,(unsigned long)actors[i].ref,e->v.origin[0],e->v.origin[1],e->v.origin[2]);
        }
        if(actors[i].target && actors[i].moved && !actors[i].near){
            /* a follower or an escort came up to its target: within 192 game units (48 map units; the ambient
             * follow stands at 16 + the two hulls, 34 map units for two people) */
            dx=e->v.origin[0]-actors[i].target->v.origin[0];dy=e->v.origin[1]-actors[i].target->v.origin[1];
            if(dx*dx+dy*dy<48*48){
                actors[i].near=1;
                printf("near %d %lu to %s at %.1f %.1f %.1f\n",frame,(unsigned long)actors[i].ref,who(actors[i].target),
                       e->v.origin[0],e->v.origin[1],e->v.origin[2]);
            }
        }
    }
}

/* ---------------------------------------------------------------- the frame */
void AW_MwscriptInit(void);
void AW_MwscriptTick(float dt);
void AW_MwscriptServerReset(void);
void AW_AmbientInit(void);
void AW_AmbientPhysics(void);
int AW_MwscriptQuestCount(void);
int AW_MwscriptRunResult(const char *record,unsigned long reference,const char *text,int length);
int AW_MwConsoleLine(const char *text);
static float player_to[3],player_from[3],player_seconds,player_left;
static unsigned char pkg_block[16384];static int pkg_bytes;   /* the last saved AWPK block (pkgsave / pkgload): 255
                                                                * packages of 39 bytes and the header fit */
static void tick(float dt){
    frame++;
    sv.time+=dt;realtime+=dt;clock_now+=dt;host_frametime=dt;host_framecount++;
    AW_ClockAdvance((int)(dt*1000.0f*30.0f));   /* the game's time scale: 30 game seconds a second */
    if(player_left>0){
        float k;int i;
        player_left-=dt;if(player_left<0)player_left=0;
        k=player_seconds>0?1-player_left/player_seconds:1;
        for(i=0;i<3;i++)sv_player->v.origin[i]=player_from[i]+(player_to[i]-player_from[i])*k;
    }
    AW_MwscriptTick(dt);
    AW_AmbientPhysics();
    observe();
}
static void world_setup(void){
    int i;
    field_base=(int)(sizeof(entvars_t)/4);
    pr_edict_size=(int)((sizeof(edict_t)+FIELDS*3*4+15)&~15);
    pr_strings=strings;pr_fielddefs=fields;pr_global_struct=&globals_block;
    progs=&progs_block;progs_block.entityfields=(int)(pr_edict_size-sizeof(edict_t)+sizeof(entvars_t))/4;
    sv.max_edicts=MAX_EDICTS;sv.edicts=(edict_t *)calloc(MAX_EDICTS,(size_t)pr_edict_size);
    sv.num_edicts=0;ED_Alloc();   /* the world */
    EDICT_NUM(0)->v.classname=string_of("worldspawn");
    sv_player=ED_Alloc();sv_player->v.classname=string_of("player");sv_player->v.health=100;
    sv_player->v.mins[0]=sv_player->v.mins[1]=-4;sv_player->v.mins[2]=-6;sv_player->v.maxs[0]=sv_player->v.maxs[1]=4;
    sv_player->v.maxs[2]=8;sv_player->v.view_ofs[2]=5;sv_player->v.flags=FL_CLIENT|FL_ONGROUND;
    svs.maxclients=1;svs.clients=&client;client.active=true;client.spawned=true;client.edict=sv_player;
    sv.active=true;sv.state=ss_active;cls.signon=SIGNONS;key_dest=key_game;
    sv.worldmodel=&world;sv.models[1]=&world;world.entities=entities_text;
    walker_anim.from_layout=1;
    for(i=0;i<AW_ANIM_GROUPS;i++){walker_anim.g[i].count=8;walker_anim.g[i].step=0.1f;}
    walker_anim.g[AW_ANIM_IDLE].present=walker_anim.g[AW_ANIM_WALK].present=1;
    walker_anim.g[AW_ANIM_WALK].x=40;
    idle_model.type=mod_alias;idle_header.aw_skel=1;idle_header.aw_skel_table=&idle_table;idle_table.rate=10;
    sv.models[2]=&idle_model;   /* `idles REF` gives an actor this model's index */
    clock_now=1;sv.time=1;realtime=1;
}
static unsigned long stub_hits_total(void);
extern const int bench_stub_count;
extern const char *const bench_stub_names[];
extern unsigned long bench_stub_hits[];
int main(int argc,char **argv){
    FILE *f;static char line[32768];int inited=0;   /* a full AWPK block as hex fits */
    setvbuf(stdout,NULL,_IOLBF,0);
    if(argc<2 || !(f=fopen(argv[1],"r"))){printf("usage: aga_routine_bench SCENARIO\n");return 2;}
    world_setup();
    while(fgets(line,sizeof(line),f)){
        char word[32],a[160],b[160];float x,y,z,t;unsigned long r,s,k,v;int n;
        if(sscanf(line,"%31s",word)!=1 || word[0]=='#')continue;
        if(!inited && strcmp(word,"data") && strcmp(word,"map") && strcmp(word,"shift")){
            /* the engine's own init, as the host runs it at its start */
            AW_MwscriptInit();
            AW_AmbientInit();
            real_wander=aw_mwscript_wander;real_travel=aw_mwscript_travel;real_follow=aw_mwscript_follow;
            real_package=aw_mwscript_package;
            aw_mwscript_wander=bench_wander;aw_mwscript_travel=bench_travel;aw_mwscript_follow=bench_follow;
            aw_mwscript_package=bench_package;aw_event_journal=bench_journal;
            AW_ClockEnsure();
            printf("init hooks wander %d travel %d follow %d package %d ai_package %d\n",real_wander!=NULL,
                   real_travel!=NULL,real_follow!=NULL,real_package!=NULL,aw_mwscript_ai_package!=NULL);
            inited=1;
        }
        if(!strcmp(word,"data") && sscanf(line,"%*s %511s",data_dir)==1)continue;
        if(!strcmp(word,"map")){
            if(sscanf(line,"%*s %159s",a)==1 && !strcmp(a,"ext")){
                /* named as an open-world area map (aw_maps.h AW_TerrainId), so the ambient module reads it as an
                 * exterior (aw_ambient.c AW_AmbientMapExterior), the last ID of Vvardenfell's block: no area of the
                 * island (the world change list's rows by map) */
                outdoors=1;strcpy(sv.name,EXT_NAME);
                if(sscanf(line,"%*s %*s %f %f %f",&window[0],&window[1],&window[2])!=3)window[2]=0;
                snprintf(entities_text,sizeof(entities_text),"{\n\"classname\" \"worldspawn\"\n}\n");
            }else{
                sscanf(line,"%*s %159s %lu %159s",a,&r,b);
                outdoors=0;strcpy(sv.name,"bench_room");underscores(b);
                snprintf(entities_text,sizeof(entities_text),"{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" \"%lu\"\n"
                         "\"_aw_cell_id\" \"%s\"\n}\n",r,b);
            }
            continue;
        }
        if(!strcmp(word,"shift") && sscanf(line,"%*s %f %f %f",&shift[0],&shift[1],&shift[2])==3)continue;
        if(!strcmp(word,"clock") && sscanf(line,"%*s %lu %lu",&r,&s)==2){AW_ClockSetTime((int)r,(int)s);continue;}
        if(!strcmp(word,"player") && sscanf(line,"%*s %f %f %f",&x,&y,&z)==3){
            float g[3];int i;g[0]=x;g[1]=y;g[2]=z;
            for(i=0;i<3;i++)sv_player->v.origin[i]=g[i]*0.25f+shift[i];
            continue;
        }
        if(!strcmp(word,"actor") && sscanf(line,"%*s %lu %159s %159s %f %f %f",&r,a,b,&x,&y,&z)==6){
            float g[3];char *h;
            if(nactors>=ACTORS){printf("bench: actors full\n");return 3;}
            g[0]=x;g[1]=y;g[2]=z;underscores(a);
            actors[nactors].e=spawn((uint32_t)r,a,!strcmp(b,"creature"),g);actors[nactors].ref=(uint32_t)r;
            Q_strcpy_bounded(actors[nactors].id,a,sizeof(actors[nactors].id));
            actors[nactors].dead=strstr(line," dead")!=NULL;actors[nactors].kind=-9;
            if((h=strstr(line," health "))!=NULL)actors[nactors].e->v.health=(float)atof(h+8);
            VectorCopy(actors[nactors].e->v.origin,actors[nactors].start);
            VectorCopy(actors[nactors].e->v.origin,actors[nactors].spawn);
            nactors++;continue;
        }
        if(!strcmp(word,"object") && sscanf(line,"%*s %lu %159s %f %f %f",&r,a,&x,&y,&z)==5){
            /* an activator, a door or a container the map keeps as an edict with its reference (a BIND_EDICT row) */
            edict_t *e=ED_Alloc();int i;float g[3];
            g[0]=x;g[1]=y;g[2]=z;underscores(a);
            e->v.classname=string_of("aw_placed");
            for(i=0;i<3;i++)e->v.origin[i]=g[i]*0.25f+shift[i];
            GetEdictFieldValue(e,"aw_ref")->_float=(float)r;
            GetEdictFieldValue(e,"aw_source_id")->string=string_of(a);
            continue;
        }
        if(!strcmp(word,"enable") && sscanf(line,"%*s %lu",&r)==1){
            /* an actor the game starts disabled (the new game's world changes) is enabled, as a script's Enable does,
             * through the console's Enable on it */
            int i,was=AW_ObjectDisabled((unsigned)r),ok=-1;char text[160];
            for(i=0;i<nactors;i++)if(actors[i].ref==r && was){
                Q_snprintf(text,sizeof(text),"\"%s\"->Enable",actors[i].id);ok=AW_MwConsoleLine(text);}
            printf("set %d enable %lu was_disabled %d ok %d now %d\n",frame,r,was,ok,AW_ObjectDisabled((unsigned)r));
            continue;
        }
        if(!strcmp(word,"console")){
            int ok=AW_MwConsoleLine(line+8);
            printf("set %d console ok %d\n",frame,ok);continue;
        }
        if(!strcmp(word,"ambient")){
            /* NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (v0.0.76): "chim actors ambient WORDS" (aw_ambient.c
             * AW_AmbientCommand, its answer on con lines): the words after it, 12 at most */
            static char words[512];char *p;
            Q_strcpy_bounded(words,line,sizeof(words));
            bench_argv[0]="chim";bench_argv[1]="actors";bench_argv[2]="ambient";bench_argc=3;
            strtok(words," \t\r\n");
            while(bench_argc<16 && (p=strtok(NULL," \t\r\n"))!=NULL)bench_argv[bench_argc++]=p;
            AW_AmbientCommand();bench_argc=0;continue;
        }
        if(!strcmp(word,"tick")){tick(0.1f);continue;}
        if(!strcmp(word,"watch") && (n=sscanf(line,"%*s %lu %lu",&s,&r))>=1 && nwatches<WATCHES){
            watches[nwatches].script=(int)s;watches[nwatches].ref=n>1?(uint32_t)r:0;watches[nwatches].last_run=-1;nwatches++;
            continue;
        }
        if(!strcmp(word,"trace") && sscanf(line,"%*s %lu",&r)==1){AW_MwvmTrace((uint32_t)r,4000,trace_out);continue;}
        if(!strcmp(word,"start") && sscanf(line,"%*s %lu",&s)==1){
            AW_MwvmStartScript((int)s);printf("start %d %lu\n",frame,s);continue;}
        if(!strcmp(word,"local") && sscanf(line,"%*s %lu %lu %lu %lu",&r,&s,&k,&v)==4){
            int ok=r?AW_MwvmLocalSet((uint32_t)r,(int)s,(int)k,(uint32_t)v):AW_MwvmGlobalScriptLocal((int)s,(int)k,(uint32_t)v);
            AW_MwvmStateChanged();printf("set %d local %lu %lu %lu %lu ok %d\n",frame,r,s,k,v,ok);continue;
        }
        if(!strcmp(word,"global") && sscanf(line,"%*s %lu %lu",&k,&v)==2){
            AW_MwvmGlobalSetBits((int)k,(uint32_t)v);AW_MwvmStateChanged();printf("set %d global %lu %lu\n",frame,k,v);continue;}
        if(!strcmp(word,"journal") && sscanf(line,"%*s %159s %lu",a,&v)==2){
            int i,q=AW_MwscriptQuestCount(),found=0;
            underscores(a);
            for(i=0;i<q;i++)if(AW_MwscriptQuestId(i) && !strcasecmp(AW_MwscriptQuestId(i),a)){
                AW_MwscriptQuestSet(i,(int32_t)v,0);found=1;break;}
            AW_MwvmStateChanged();printf("set %d journal %s %lu ok %d\n",frame,a,v,found);continue;
        }
        if(!strcmp(word,"follow") && sscanf(line,"%*s %lu %lu",&r,&s)==2){
            int i,j=-1,ok=0;edict_t *target=sv_player;float hours=0,g[3],to[3];
            n=sscanf(line,"%*s %*s %*s %f %f %f %f",&hours,&g[0],&g[1],&g[2]);
            for(i=0;i<3 && n==4;i++)to[i]=g[i]*0.25f+shift[i];
            for(i=0;i<nactors;i++){if(actors[i].ref==r)j=i;if(s && actors[i].ref==s)target=actors[i].e;}
            if(j>=0)ok=aw_mwscript_follow(actors[j].e,target,n>=1?hours:0,n==4?to:NULL);
            printf("set %d follow %lu %lu ok %d\n",frame,r,s,ok);continue;
        }
        if(!strcmp(word,"escort") && sscanf(line,"%*s %lu %lu %f %f %f",&r,&s,&x,&y,&z)==5){
            int i,j=-1,ok=0;edict_t *target=sv_player;float hours=0,g[3],to[3];
            g[0]=x;g[1]=y;g[2]=z;sscanf(line,"%*s %*s %*s %*s %*s %*s %f",&hours);
            for(i=0;i<3;i++)to[i]=g[i]*0.25f+shift[i];
            for(i=0;i<nactors;i++){if(actors[i].ref==r)j=i;if(s && actors[i].ref==s)target=actors[i].e;}
            if(j>=0)ok=aw_mwscript_package(actors[j].e,target,2,hours,to,0);
            printf("set %d escort %lu %lu ok %d\n",frame,r,s,ok);continue;
        }
        if(!strcmp(word,"travel") && sscanf(line,"%*s %lu %f %f %f",&r,&x,&y,&z)==4){
            int i,j=-1,ok=0;float g[3],to[3];
            g[0]=x;g[1]=y;g[2]=z;
            for(i=0;i<3;i++)to[i]=g[i]*0.25f+shift[i];
            for(i=0;i<nactors;i++)if(actors[i].ref==r)j=i;
            if(j>=0)ok=aw_mwscript_travel(actors[j].e,to);
            printf("set %d travel %lu ok %d\n",frame,r,ok);continue;
        }
        if(!strcmp(word,"wander") && sscanf(line,"%*s %lu %f",&r,&x)==2){
            /* a script's AIWander on REF: DISTANCE [HOURS [REPEAT [I2..I9]]], no idles unless the eight chances follow */
            int i,j=-1,ok=0,c[8];float hours=0,rep=0;unsigned char idle[8];
            memset(idle,0,sizeof(idle));
            if(sscanf(line,"%*s %*s %*s %f %f %d %d %d %d %d %d %d %d",&hours,&rep,&c[0],&c[1],&c[2],&c[3],&c[4],&c[5],
                      &c[6],&c[7])==10)
                for(i=0;i<8;i++)idle[i]=(unsigned char)c[i];
            for(i=0;i<nactors;i++)if(actors[i].ref==r)j=i;
            if(j>=0)ok=aw_mwscript_wander(actors[j].e,(int)x,(int)hours,0,idle,rep!=0);
            printf("set %d wander %lu ok %d\n",frame,r,ok);continue;
        }
        if(!strcmp(word,"span") && sscanf(line,"%*s %lu",&r)==1){
            /* from here on, the farthest REF goes from where it stands now (printed by spanout) */
            int i;
            for(i=0;i<nactors;i++)if(actors[i].ref==r){
                VectorCopy(actors[i].e->v.origin,actors[i].span_at);actors[i].span_max=0;actors[i].span_on=1;
                printf("span %d %lu from %.1f %.1f %.1f\n",frame,r,actors[i].span_at[0],actors[i].span_at[1],actors[i].span_at[2]);}
            continue;
        }
        if(!strcmp(word,"spanout") && sscanf(line,"%*s %lu",&r)==1){
            /* the farthest REF went from its span's point, where it is from it now and from its spawn (game units) */
            int i;
            for(i=0;i<nactors;i++)if(actors[i].ref==r){
                const float *o=actors[i].e->v.origin;
                float ax=o[0]-actors[i].span_at[0],ay=o[1]-actors[i].span_at[1],bx=o[0]-actors[i].spawn[0],by=o[1]-actors[i].spawn[1];
                printf("spanout %d %lu max %.1f now %.1f spawn %.1f\n",frame,r,actors[i].span_max,4*(float)sqrt(ax*ax+ay*ay),
                       4*(float)sqrt(bx*bx+by*by));}
            continue;
        }
        if(!strcmp(word,"free") && sscanf(line,"%*s %lu",&r)==1){
            /* the actor's edict removed, as the engine frees an entity (a target that is gone) */
            int i;
            for(i=0;i<nactors;i++)if(actors[i].ref==r && !actors[i].e->free){ED_Free(actors[i].e);
                printf("set %d free %lu\n",frame,r);}
            continue;
        }
        if(!strcmp(word,"pkgsave")){
            /* the actors' packages as a saved game keeps them (the AWPK block), printed in hex */
            int i,bytes=AW_AmbientPackagesExport(pkg_block,(int)sizeof(pkg_block));
            pkg_bytes=bytes>0?bytes:0;
            printf("pkgblock %d %d ",frame,bytes);
            for(i=0;i<pkg_bytes;i++)printf("%02x",pkg_block[i]);
            printf("\n");continue;
        }
        if(!strcmp(word,"pkgload")){
            /* a saved game loaded: the map's slots stale (a new map, AW_AmbientServerReset), then the block read (the
             * last saved one, or HEX); the packages start again at the next once-a-second scan with the actor here */
            unsigned c;const char *h=line+7;int ok;
            while(*h==' ')h++;
            if(isxdigit((unsigned char)*h)){pkg_bytes=0;while(pkg_bytes<(int)sizeof(pkg_block) && sscanf(h,"%2x",&c)==1){pkg_block[pkg_bytes++]=(unsigned char)c;h+=2;}}
            AW_AmbientServerReset();
            ok=AW_AmbientPackagesImport(pkg_block,pkg_bytes);
            printf("set %d pkgload bytes %d ok %d\n",frame,pkg_bytes,ok);continue;
        }
        if(!strcmp(word,"result") && sscanf(line,"%*s %lu %n",&r,&n)>=1){
            /* a dialogue answer's result script, by its text (hex), on the speaker REF, as the dialogue window runs it */
            static char text[8192];int len=0,ran;const char *h=line+n;unsigned c;
            while(len<(int)sizeof(text)-1 && sscanf(h,"%2x",&c)==1){text[len++]=(char)c;h+=2;}
            text[len]=0;
            ran=AW_MwscriptRunResult(NULL,r,text,len);
            printf("set %d result %lu bytes %d ran %d\n",frame,r,len,ran);continue;
        }
        if(!strcmp(word,"moveplayer") &&sscanf(line,"%*s %f %f %f %f",&x,&y,&z,&t)==4){
            float g[3];int i;g[0]=x;g[1]=y;g[2]=z;
            VectorCopy(sv_player->v.origin,player_from);
            for(i=0;i<3;i++)player_to[i]=g[i]*0.25f+shift[i];
            player_seconds=player_left=t;continue;
        }
        if(!strcmp(word,"wall") && sscanf(line,"%*s %159s %f",a,&x)==2 && (a[0]=='x' || a[0]=='y') && !a[1] &&
           nwalls<WALLS){
            int axis=a[0]=='x'?0:1;
            walls[nwalls].axis=axis;walls[nwalls].at=x*0.25f+shift[axis];
            walls[nwalls].from=walls[nwalls].to=0;   /* endless */
            walls[nwalls].low=0;walls[nwalls].top=0;  /* endless in height */
            n=sscanf(line,"%*s %*s %*f %f %f %f",&y,&z,&t);
            if(n>=2 && y<z){
                walls[nwalls].from=y*0.25f+shift[1-axis];walls[nwalls].to=z*0.25f+shift[1-axis];}
            if(n==3){walls[nwalls].low=1;walls[nwalls].top=t*0.25f+shift[2];}   /* a low wall */
            nwalls++;continue;
        }
        if(!strcmp(word,"bodies")){
            /* the engine's own boxes (world.qc PutClientInServer and aw_npc_floor): the player now, the actors from
             * their spawn on */
            bodies_on=1;
            sv_player->v.mins[0]=-7.32f;sv_player->v.mins[1]=-7.12f;sv_player->v.mins[2]=-16.625f;
            sv_player->v.maxs[0]=7.32f;sv_player->v.maxs[1]=7.12f;sv_player->v.maxs[2]=16.625f;
            sv_player->v.view_ofs[2]=13.3f;
            continue;
        }
        if(!strcmp(word,"floor")){floor_on=1;floor_z=sv_player->v.origin[2]+sv_player->v.mins[2];continue;}
        if(!strcmp(word,"door") && sscanf(line,"%*s %f %f %f %f",&x,&y,&z,&t)==4){
            /* the old map's entity text holds its actors' blocks; the followers leave with theirs and their packages
             * (aw_scene.c load_scene); the next map's spawn takes every edict of the old one and resets the ambient
             * and script modules' map state (sv_main.c SV_SpawnServer); once the player stands there, they arrive
             * (aw_scene.c AW_SceneSpawn). The next map: of the same kind, or "ext" an exterior ("ext cross": the
             * player walks on into it, a region map's load, not a door), or "room NUMBER ID"; then its shift (map
             * units), else the same */
            static int doors;int i,len=(int)strlen(entities_text),kind=outdoors,o=0;float g[3],next[3];char *cut,*rest;
            static char room_id[160];unsigned long number=0;
            VectorCopy(shift,next);
            rest=line;for(i=0;i<5 && rest;i++){rest=strpbrk(rest," \t");if(rest)rest+=strspn(rest," \t");}
            if(rest && !strncmp(rest,"ext",3) && (rest[3]==' ' || rest[3]=='\n' || rest[3]=='\r' || !rest[3])){kind=1;rest+=3;
                rest+=strspn(rest," \t");
                if(!strncmp(rest,"cross",5)){crossing_now=1;rest+=5;}}
            else if(rest && sscanf(rest,"room %lu %159s%n",&number,room_id,&o)==2){kind=0;underscores(room_id);rest+=o;}
            if(rest)sscanf(rest,"%f %f %f",&next[0],&next[1],&next[2]);
            for(i=0;i<nactors;i++)if(!actors[i].e->free && len<(int)sizeof(entities_text)-256)
                len+=snprintf(entities_text+len,sizeof(entities_text)-(size_t)len,
                              "{\n\"classname\" \"%s\"\n\"aw_ref\" \"%lu\"\n\"aw_source_id\" \"%s\"\n}\n",
                              pr_strings+actors[i].e->v.classname,(unsigned long)actors[i].ref,actors[i].id);
            snprintf(crossing_to,sizeof(crossing_to),"vf%04d",EXT_ID-doors-1);   /* the next area map's name */
            if(aw_scene_followers)aw_scene_followers(sv_player,1);
            crossing_now=0;
            for(i=0;i<nactors;i++)if(!actors[i].e->free)ED_Free(actors[i].e);
            if((cut=strstr(entities_text,"}\n"))!=NULL)cut[2]=0;   /* the next map's text: its worldspawn */
            ++doors;
            if(kind)snprintf(sv.name,sizeof(sv.name),"vf%04d",EXT_ID-doors);   /* another area map */
            else snprintf(sv.name,sizeof(sv.name),"bench_room_door%d",doors);
            if(number)snprintf(entities_text,sizeof(entities_text),"{\n\"classname\" \"worldspawn\"\n\"_aw_cell_int\" "
                               "\"%lu\"\n\"_aw_cell_id\" \"%s\"\n}\n",number,room_id);
            else if(kind && !outdoors)snprintf(entities_text,sizeof(entities_text),"{\n\"classname\" \"worldspawn\"\n}\n");
            outdoors=kind;VectorCopy(next,shift);
            AW_AmbientServerReset();AW_MwscriptServerReset();
            g[0]=x;g[1]=y;g[2]=z;
            for(i=0;i<3;i++)sv_player->v.origin[i]=g[i]*0.25f+shift[i];
            sv_player->v.angles[1]=t;player_left=0;
            printf("door %d to %s at %.1f %.1f %.1f yaw %.0f\n",frame,sv.name,sv_player->v.origin[0],
                   sv_player->v.origin[1],sv_player->v.origin[2],t);
            if(aw_scene_followers)aw_scene_followers(sv_player,0);
            continue;
        }
        if(!strcmp(word,"paralyse") && sscanf(line,"%*s %lu %f",&r,&x)==2){
            /* a Paralyze of magnitude X on REF in the effect pool from here on (0: none) */
            int i;
            for(i=0;i<nparalysed && paralysed[i].ref!=(uint32_t)r;i++){}
            if(i==nparalysed && nparalysed<PARALYSED)nparalysed++;
            if(i<nparalysed){paralysed[i].ref=(uint32_t)r;paralysed[i].magnitude=x;}
            printf("set %d paralyse %lu %.1f\n",frame,r,x);continue;
        }
        if(!strcmp(word,"pose") && sscanf(line,"%*s %lu",&r)==1){
            /* the actor's frame and its aw_moving field */
            int i;
            for(i=0;i<nactors;i++)if(actors[i].ref==r)
                printf("pose %d %lu frame %.0f moving %.0f at %.1f %.1f %.1f\n",frame,r,actors[i].e->v.frame,
                       GetEdictFieldValue(actors[i].e,"aw_moving")->_float,actors[i].e->v.origin[0],
                       actors[i].e->v.origin[1],actors[i].e->v.origin[2]);
            continue;
        }
        if(!strcmp(word,"facing") && sscanf(line,"%*s %lu",&r)==1){
            /* the actor's facing, its aw_moving field and where it is (AMBIENT-WANDER-NEAR-START-NEVER-WALKS-75) */
            int i;
            for(i=0;i<nactors;i++)if(actors[i].ref==r)
                printf("facing %d %lu yaw %.2f moving %.0f at %.2f %.2f %.2f\n",frame,r,actors[i].e->v.angles[1],
                       GetEdictFieldValue(actors[i].e,"aw_moving")->_float,actors[i].e->v.origin[0],
                       actors[i].e->v.origin[1],actors[i].e->v.origin[2]);
            continue;
        }
        if(!strcmp(word,"idles") && sscanf(line,"%*s %lu",&r)==1){
            /* the actor's model is the one whose table holds idle2..idle9 */
            int i;
            for(i=0;i<nactors;i++)if(actors[i].ref==r)actors[i].e->v.modelindex=2;
            continue;
        }
        if(!strcmp(word,"frames") && sscanf(line,"%*s %lu %f",&r,&t)==2){
            unsigned long i;for(i=0;i<r;i++)tick(t);continue;}
        printf("bench: unknown line %s",line);return 2;
    }
    fclose(f);
    {
        int i;
        for(i=0;i<nactors;i++)printf("actor %lu at %.1f %.1f %.1f kind %d done %d started %d\n",(unsigned long)actors[i].ref,
                                     actors[i].e->v.origin[0],actors[i].e->v.origin[1],actors[i].e->v.origin[2],
                                     actors[i].kind,actors[i].done,actors[i].started);
        for(i=0;i<bench_stub_count;i++)if(bench_stub_hits[i])printf("stub %s %lu\n",bench_stub_names[i],bench_stub_hits[i]);
        printf("end %d steps %lu traces %lu stubs %lu\n",frame,steps,traces,stub_hits_total());
    }
    return 0;
}
static unsigned long stub_hits_total(void){unsigned long n=0;int i;for(i=0;i<bench_stub_count;i++)n+=bench_stub_hits[i];return n;}
