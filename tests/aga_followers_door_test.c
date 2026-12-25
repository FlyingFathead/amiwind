/* SPDX-License-Identifier: GPL-3.0-only
 * The player's followers through a door, a travel or a region map's load: aw_ambient.c AW_AmbientFollowersOf, cut out
 * of the file by tests/test_followers_door.py into followers_slice.c, run on stand-ins for what it reads (the module's
 * slots and kept packages, the fight module's view of each actor) and records what it calls (AW_CombatActorEnd,
 * AW_ActorsCapture) and prints. The choice is OpenMW's (apps/openmw/mwworld/actionteleport.cpp: executeImp collects
 * the followers with includeHostiles set; getFollowers keeps one within 800 original units in 3D, exactly 800 kept;
 * teleport leaves one in combat with the player behind and stops its combat; one fighting anyone else goes along).
 * Read in our clone of OpenMW (c0790fc755): getFollowers lines 97-100 leave a follower whose script local
 * stayoutside is 1 and whose cell is an exterior when the destination is none (executeImp line 37: the destination's
 * isExterior); mwmechanics/actors.cpp getActorsFollowing 2207-2220 counts only a package that follows through doors,
 * which AiFollow alone sets (aifollow.hpp 62; aipackage.hpp 42 the default off; aipursue.hpp 34 and aiescort.hpp
 * 37-40 leave it off): a guard's pursuit to arrest goes through no door.
 * The player is edict 1 at the origin (with no box, but in the case "feet": its own box, the origin at its middle);
 * each case starts afresh. Per case the output holds "case NAME", the console
 * lines ("line ..."), "taken", "ended" and "captured" with the actors' names, and "asked" with the actors whose
 * script local was read. "exterior NAME N" lines give AW_AmbientMapExterior for a list of map names.
 *
 * Usage: aga_followers_door_test OUT */
#include "quakedef.h"
#include "aw_ambient.h"
#include "aw_actors.h"
#include "aw_combat.h"
#include <assert.h>
#include <stdarg.h>
server_t sv;
#define EDICTS 16
static edict_t ents[EDICTS];
static FILE *out;
void Con_Printf(char *fmt,...){va_list a;va_start(a,fmt);fputs("line ",out);vfprintf(out,fmt,a);va_end(a);}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-ents);}

/* the ambient module's state, as far as the function reads it */
#define SLOTS 16
#define SAVED_PACKAGES 16
typedef struct {edict_t *e;unsigned char travel;short follow_num;float ref;} slot_t;
typedef struct {float ref,follow_ref,hours,to[3];unsigned char travel,final;long place;} saved_pkg_t;
static slot_t slots[SLOTS];
static saved_pkg_t pend[SAVED_PACKAGES];static int npend;
static model_t world_model,*slots_world=&world_model;
static struct {unsigned long crossed;} st;
static void keep_package(slot_t *s,saved_pkg_t *k){memset(k,0,sizeof(*k));k->ref=s->ref;k->travel=s->travel;}
static const char *names[EDICTS];
static const char *source_id(edict_t *e){int n=NUM_FOR_EDICT(e);return n>=0 && n<EDICTS && names[n]?names[n]:"";}
static float field(edict_t *e,char *name,float fallback){(void)name;(void)fallback;return (float)(1000+NUM_FOR_EDICT(e));}

/* the fight module's view: 0 no fight, 1 in a fight, 2 dead; whom it fights (-1 the player, else an edict number) */
static int combat[EDICTS],foe[EDICTS],ended[EDICTS],captured[EDICTS];
int AW_CombatSlotState(edict_t *e,float *health){if(health)*health=0;return combat[NUM_FOR_EDICT(e)];}
edict_t *AW_CombatTargetOf(edict_t *e,int *fights_player){
    int n=NUM_FOR_EDICT(e);
    if(fights_player)*fights_player=combat[n]==1 && foe[n]<0;
    return combat[n]==1 && foe[n]>0?&ents[foe[n]]:NULL;
}
int AW_CombatActorEnd(edict_t *e){int n=NUM_FOR_EDICT(e);ended[n]++;combat[n]=0;return 1;}
/* the one reading of a death (aw_actorhealth.c AW_ActorIsDead): a fight's body, or a record marked dead (the engine's
 * death path marks it); the entity's own deadflag is not read */
static int record_dead[EDICTS];
int AW_ActorIsDead(edict_t *e){int n=NUM_FOR_EDICT(e);return combat[n]==2 || record_dead[n];}
void AW_ActorsCapture(edict_t *e){captured[NUM_FOR_EDICT(e)]++;}

/* the crime rows: who pursues the player to arrest, by reference (1000 + the edict) */
static int pursues[EDICTS];
int AW_CrimePursues(unsigned long ref){return ref>=1000 && ref<1000+EDICTS && pursues[ref-1000];}
/* the map a load is going to (NULL none pending) */
static const char *loading;
const char *AW_SceneLoadTarget(void){return loading;}
/* how the load started (aw_scene.c AW_SceneLoadVia): "door ...", "region crossing", ... */
static const char *via;
const char *AW_SceneLoadVia(void){return via;}
/* the script host's local by name: 1 found (local[]), 0 no such local, -1 the names cannot be read (named[]) */
static int named[EDICTS],asked[EDICTS];static long local[EDICTS];
static int script_local(edict_t *e,const char *name,long *value){
    int n=NUM_FOR_EDICT(e);
    assert(!strcmp(name,"stayoutside"));
    asked[n]++;*value=named[n]>0?local[n]:0;
    return named[n];
}
int (*aw_ambient_script_local)(edict_t *e,const char *name,long *value);

#include "followers_slice.c"

static void reset(void){
    memset(slots,0,sizeof(slots));memset(ents,0,sizeof(ents));memset(names,0,sizeof(names));
    memset(combat,0,sizeof(combat));memset(foe,0,sizeof(foe));memset(ended,0,sizeof(ended));
    memset(captured,0,sizeof(captured));npend=0;st.crossed=0;sv.worldmodel=&world_model;
    memset(pursues,0,sizeof(pursues));memset(named,0,sizeof(named));memset(asked,0,sizeof(asked));
    memset(local,0,sizeof(local));memset(record_dead,0,sizeof(record_dead));
    strcpy(sv.name,"vf0123");loading="balmora";via="door 4609";aw_ambient_script_local=script_local;
    names[1]="player";names[9]="thug";
}
/* a crossing from map FROM to map TO */
static void crossing(const char *from,const char *to){strcpy(sv.name,from);loading=to;}
/* actor N in slot N follows (TRAVEL 3/4), escorts (5) or ran another package; at X Y Z from the player */
static void actor(int n,const char *name,int travel,float x,float y,float z){
    slots[n].e=&ents[n];slots[n].travel=(unsigned char)travel;slots[n].follow_num=1;slots[n].ref=(float)(1000+n);
    names[n]=name;ents[n].v.origin[0]=x;ents[n].v.origin[1]=y;ents[n].v.origin[2]=z;
}
/* the player's own box: its origin the box's middle, 16.625 above its feet (the actors' origins are at their feet) */
static void player_box(void){
    edict_t *p=&ents[1];
    p->v.origin[2]=16.625f;p->v.mins[0]=-7.32f;p->v.mins[1]=-7.12f;p->v.mins[2]=-16.625f;
    p->v.maxs[0]=7.32f;p->v.maxs[1]=7.12f;p->v.maxs[2]=16.625f;
}
static void list(const char *what,const int *counts){
    int i;fputs(what,out);
    for(i=0;i<EDICTS;i++)if(counts[i])fprintf(out," %s",names[i]);
    fputc('\n',out);
}
static void run(const char *name,int max){
    edict_t *got[EDICTS];int i,n,taken[EDICTS];
    fprintf(out,"case %s\n",name);
    n=AW_AmbientFollowersOf(&ents[1],got,max);
    memset(taken,0,sizeof(taken));
    for(i=0;i<n;i++)taken[NUM_FOR_EDICT(got[i])]=1;
    list("taken",taken);list("ended",ended);list("captured",captured);list("asked",asked);
    fprintf(out,"kept %d\n",npend);
}
int main(int argc,char **argv){
    static const char *const maps[]={"vf0000","vf4095","sl0001","mh0003","seyda","balmora","vivec_foreign","sn012",
                                     "bm063","bm064","census","bmfighters","vqi000","ri0123456789","torchtest","",
                                     "vf12"};
    int i;
    if(argc<2 || !(out=fopen(argv[1],"w")))return 2;
#ifndef FOLLOWERS_NO_MAP_RULE   /* an engine tree before the map rule (AMIWIND_RUNTIME_SOURCE): the cases still run */
    for(i=0;i<(int)(sizeof(maps)/sizeof(maps[0]));i++)fprintf(out,"exterior %s %d\n",maps[i][0]?maps[i]:"(none)",
                                                             AW_AmbientMapExterior(maps[i]));
    fprintf(out,"exterior (null) %d\n",AW_AmbientMapExterior(NULL));
#else
    (void)maps;
#endif

    reset();actor(2,"calm",4,40,0,0);
    run("calm",8);
    reset();actor(2,"helper",4,40,0,0);combat[2]=1;foe[2]=9;
    run("fights-another",8);
    reset();actor(2,"angry",4,40,0,0);combat[2]=1;foe[2]=-1;
    run("fights-you",8);
    reset();actor(2,"angry",4,300,0,0);combat[2]=1;foe[2]=-1;
    run("fights-you-far",8);
    reset();actor(2,"fallen",4,40,0,0);combat[2]=2;
    run("dead",8);
    reset();actor(2,"killed",4,40,0,0);record_dead[2]=1;
    run("dead-by-the-engine",8);
    reset();actor(2,"edge",4,120,160,0);actor(3,"inside",4,199.5f,0,0);actor(4,"outside",4,200.5f,0,0);
    actor(5,"above",4,0,0,201);
    run("distance",8);
    /* feet to feet (OpenMW's positions, getFollowers 102-104): on the player's floor 799 and exactly 800 original units
     * kept, 801 left; one standing 30 higher up at 198 across is 200.3 away, left (from the player's middle, before
     * v0.0.76: the first three left at 200.4, 200.7 and 200.9, the one higher up taken at 198.5) */
    reset();player_box();actor(2,"near",4,199.75f,0,0);actor(3,"rim",4,200,0,0);actor(4,"past",4,200.25f,0,0);
    actor(5,"higher",4,198,0,30);
    run("feet",8);
    reset();actor(2,"escort",5,40,0,0);actor(3,"walker",1,40,0,0);actor(4,"arrived",2,40,0,0);actor(5,"wanderer",0,40,0,0);
    run("no-follow",8);
    reset();actor(2,"someone",4,40,0,0);slots[2].follow_num=7;
    run("follows-another",8);
    reset();for(i=2;i<11;i++)actor(i,i==10?"ninth":"many",4,40,0,0);
    run("too-many",8);
    reset();actor(2,"first",4,40,0,0);actor(3,"second",4,40,0,0);
    for(npend=0;npend<SAVED_PACKAGES-1;npend++)pend[npend].ref=(float)(5000+npend);
    run("packages-full",8);
    /* a guard pursuing the player to arrest (its follow of the player, travel 4), beside a real follower */
    reset();actor(2,"guard",4,40,0,0);pursues[2]=1;actor(3,"friend",4,60,0,0);
    run("pursuer",8);
    reset();actor(2,"guard",4,300,0,0);pursues[2]=1;
    run("pursuer-far",8);
    /* stayoutside: 1, 0, 2, no such local, names unreadable; from an exterior into a room */
    #define STAYERS() do{actor(2,"packguar",4,40,0,0);named[2]=1;local[2]=1;\
                         actor(3,"pal",4,40,0,0);named[3]=1;local[3]=0;\
                         actor(4,"odd",4,40,0,0);named[4]=1;local[4]=2;\
                         actor(5,"plain",4,40,0,0);named[5]=0;\
                         actor(6,"unread",4,40,0,0);named[6]=-1;}while(0)
    reset();STAYERS();crossing("vf0123","census");
    run("out-to-room",8);
    reset();STAYERS();crossing("bmfighters","bmmages");
    run("room-to-room",8);
    reset();STAYERS();crossing("vf0123","balmora");
    run("out-to-out",8);
    reset();STAYERS();crossing("census","seyda");
    run("room-to-out",8);
    reset();STAYERS();crossing("vf0123","mh0003");
    run("out-to-district",8);
    reset();STAYERS();crossing("mh0003","census");
    run("district-to-room",8);
    reset();STAYERS();crossing("vf0123",NULL);
    run("no-load-known",8);
    reset();STAYERS();crossing("vf0123","census");aw_ambient_script_local=NULL;
    run("no-reader",8);
    /* the order: stayoutside before the distance (getFollowers), and a pursuer or an escort is never asked */
    reset();crossing("vf0123","census");actor(2,"farguar",4,300,0,0);named[2]=1;local[2]=1;
    actor(3,"guard",4,40,0,0);pursues[3]=1;named[3]=1;local[3]=1;actor(4,"escort",5,40,0,0);named[4]=1;local[4]=1;
    run("stays-out-far",8);
    /* a region map's load (the player walks on into the next area map): an escort comes along, by the
     * follower's rules (in reach, no fight with the player); a pursuer still stays */
    reset();crossing("vf0123","vf0124");via="region crossing";actor(2,"escort",5,40,0,0);
    actor(3,"farescort",5,300,0,0);actor(4,"angryescort",5,40,0,0);combat[4]=1;foe[4]=-1;
    actor(5,"guard",4,40,0,0);pursues[5]=1;actor(6,"calm",4,40,0,0);
    run("region-crossing",8);
    reset();crossing("vf0123","vf0124");via="door 4609";actor(2,"escort",5,40,0,0);
    run("door-out-to-out",8);
    reset();crossing("vf0123",NULL);via="region crossing";actor(2,"escort",5,40,0,0);
    run("no-load-pending",8);
    fprintf(out,"done\n");
    fclose(out);
    return 0;
}
