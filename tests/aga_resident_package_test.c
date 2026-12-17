/* SPDX-License-Identifier: GPL-3.0-only
 * ACTOR-HEALTH-STATES-74 (NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74): a living resident's AI package as a script reads it,
 * through the script host's own opcode path: the real interpreter (aw_mwvm.c) runs a file the builder's own compiler
 * and writer made (tests/test_resident_package_native.py), the real actor records (aw_actorstate.c, over the actor table
 * in the same file), the real actor health module (aw_actorhealth.c, when the tree has it) and, cut unchanged out of
 * aw_mwhost.c into host_slice.c: actor_of (the actor lookup, which makes the record of an actor that has none),
 * actor_dead and host_ai_package (the death test and the query), host_wander and the AITravel case of host_call; the
 * script hooks as the ambient module's AW_AmbientInit sets them (wire_slice.c).
 *
 * The resident is the shape the game has: a person placed by its map, its entity's health field 0 (world.qc aw_npc sets
 * none), no record until a script's actor function makes it. HEALTH sets that field: 0 is the real shape, anything else
 * is a SYNTHETIC control (the one-field comparison: every other input the same). NESTING picks the script:
 *   mehra    the resident's own script asks GetAIPackageDone INSIDE "if ( GetCurrentAIPackage == 1 )", as Mehra Milo's
 *            does: a living resident read as dead (-1) never ends its walk;
 *   lookout  another object's script asks GetCurrentAIPackage inside "if ( GetAIPackageDone == 1 )", as lookoutScript
 *            does for Fargoth: the walk ends either way, the package read while it travels says whether it was seen.
 * After the walk: its record killed by the record's own kill (aw_actorstate.c AW_ActorKill), then alive again; then a
 * fight's dead body (the slot's state 2), then not.
 *
 * The stand-ins are the world around the script host as far as these calls see it: the walker's entity and its two
 * fields (aw_ref, aw_source_id), its fight slot (none, or a fight's dead body), the ambient module's packages (the
 * travel walks straight, 25 units a second, arrives within 16, as aw_ambient.c AW_AmbientAiPackage reads it: 1 travel,
 * done once arrived; 0 wander; a start and an arrival wake the scripts, as the ambient module's do), and aw_mwhost.c's
 * entity lookups (edict_of, entity_of_reference, row_of_edict by the
 * entity's id, speaker_edict none, the player's record none, disposition_restore as it is with no ledger).
 *
 * Usage: aga_resident_package_test OUT FILE.awm WALKER_REF LOOKOUT_REF HEALTH mehra|lookout */
#include "quakedef.h"
#include "aw_mwvm.h"
#include "aw_mwcode.h"
#include "aw_actorstate.h"
#include "aw_ambient.h"
#include "aw_actors.h"
#include "aw_combat.h"
#include "aw_character.h"
#include <assert.h>
#if defined(__has_include)
#if __has_include("aw_actorhealth.h")
#include "aw_actorhealth.h"      /* the engine before v0.0.74-dev8 has none */
#endif
#endif

server_t sv;
server_static_t svs;
edict_t *sv_player;
aw_character_t aw_character;
static char strings[256];
char *pr_strings=strings;
static edict_t entities[2];             /* 0 the player, 1 the walker */
static eval_t walker_fields[2];         /* aw_ref, aw_source_id */
static FILE *out;
static unsigned char buf[1 << 20];
static long nbuf;
void Con_DPrintf(char *format,...){(void)format;}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-entities);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    if(e!=&entities[1])return NULL;
    return !strcmp(name,"aw_ref")?&walker_fields[0]:!strcmp(name,"aw_source_id")?&walker_fields[1]:NULL;
}

/* the script hooks, as aw_mwhost.c defines them */
int (*aw_mwscript_wander)(struct edict_s *e,int distance,int duration,int hour,const unsigned char idle[8],int repeat);
int (*aw_mwscript_travel)(struct edict_s *e,const float to[3]);
int (*aw_mwscript_ai_package)(struct edict_s *e,int *done);
void (*aw_mwscript_travel_by)(struct edict_s *e,const char *script,int topic,const char *quest,long index,
                              const char *dialogue,long entry);

/* the walker's fight: none, or a fight's dead body (state 2) */
static int body;
const aw_fighter_t *AW_CombatFighter(edict_t *e){(void)e;return NULL;}
int AW_CombatSlotState(edict_t *e,float *health){
    if(health)*health=0;
    return e==&entities[1] && body?2:0;
}

/* the ambient module's packages, as a script sees them */
static struct {int travel,wandering;float to[3];unsigned long starts,arrivals;} walker;
int AW_AmbientTravel(struct edict_s *e,const float to[3]){
    if(e!=&entities[1] || !to)return 0;
    if(!AW_AmbientTravelInRange((int)(to[0]-e->v.origin[0]),(int)(to[1]-e->v.origin[1]),(int)(to[2]-e->v.origin[2])))
        return 0;
    VectorCopy(to,walker.to);walker.travel=1;walker.wandering=0;walker.starts++;
    AW_MwvmStateChanged();                      /* a package started: the scripts wake (as aw_ambient.c) */
    return 1;
}
int AW_AmbientWander(struct edict_s *e,int distance,int duration,int hour,const unsigned char idle[8],int repeat){
    (void)distance;(void)duration;(void)hour;(void)idle;(void)repeat;
    if(e!=&entities[1])return 0;
    walker.travel=0;walker.wandering=1;
    return 1;
}
int AW_AmbientAiPackage(struct edict_s *e,int *done){
    if(done)*done=0;
    if(e!=&entities[1])return -1;
    if(walker.travel){if(done)*done=walker.travel==2;return 1;}
    return walker.wandering?0:-1;
}
static void walk(float dt){
    edict_t *e=&entities[1];float dx,dy,len,step=25.0f*dt;
    if(walker.travel!=1)return;
    dx=walker.to[0]-e->v.origin[0];dy=walker.to[1]-e->v.origin[1];len=(float)sqrt(dx*dx+dy*dy);
    if(len<=16.0f){walker.travel=2;walker.arrivals++;AW_MwvmStateChanged();return;}   /* done: scripts wake */
    if(step>len)step=len;
    e->v.origin[0]+=dx*step/len;e->v.origin[1]+=dy*step/len;
}

/* aw_mwhost.c's lookups around actor_of, for this one placed actor */
static uint32_t walker_ref;
static float room_shift[3];
int AW_MwscriptActors(void){return 1;}
static edict_t *edict_of(int number){return number==1?&entities[1]:NULL;}
static int entity_of_reference(uint32_t ref){return ref && ref==walker_ref?1:0;}
static int row_of_edict(edict_t *e){
    eval_t *v=e?GetEdictFieldValue(e,"aw_source_id"):NULL;
    return v && v->string?AW_ActorFind(pr_strings+v->string):AW_ACTOR_NONE;
}
static edict_t *speaker_edict(uint32_t ref){(void)ref;return NULL;}
static aw_actor_t *player_record(void){return NULL;}
static aw_actor_t *disposition_restore(aw_actor_t *a){return a;}
static int locate(int instance,int target,vec3_t at){
    (void)instance;(void)target;VectorCopy(entities[1].v.origin,at);return 1;}
static unsigned long actor_calls,actor_misses,wanders,travels,travels_refused;
/* a travel's record (aw_mwhost.c travel_origin, diagnostics only): this fixture keeps none */
static void travel_origin(edict_t *e,int instance){(void)e;(void)instance;}
#include "host_slice.c"
static int host_call(int instance,int target,int function,const aw_mwcell_t *numbers,int count,
                     const unsigned char *strings_in,int nstrings,aw_mwcell_t *result){
    (void)strings_in;(void)nstrings;(void)result;
    switch(function){
#include "travel_slice.c"
    }
    return 0;
}
#include "wire_slice.c"

static uint32_t be32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
/* the map's bound scripts: the walker's own on its entity (mehra), or the lookout's (lookout) */
static int attach(uint32_t want){
    uint32_t off,rows,bytes,r;int i,n=0;
    if(!AW_MwvmSection("BIND",&off,&rows,&bytes))return 0;
    for(r=0;r<rows;r++){
        const unsigned char *p=buf+off+24*r;float o[3];
        if(be32(p)!=want)continue;
        for(i=0;i<3;i++)o[i]=(float)(int32_t)be32(p+12+4*i)*0.25f;
        if(AW_MwvmAttach(be32(p),(p[4]<<8)|p[5],(p[6]<<8)|p[7],be32(p)==walker_ref?1:-1,o)>=0)n++;
    }
    return n;
}
static unsigned char *file_at;
static int rd(void *c,uint32_t off,void *o,uint32_t n){(void)c;if(off+n>(uint32_t)nbuf)return 1;memcpy(o,file_at+off,n);return 0;}
/* the script's locals: state travelling seen lastread */
static int local_int(uint32_t ref,int slot){
    int script;aw_mwcell_t v;
    return AW_MwvmLocalGet(ref,slot,&script,&v)?(int)v.i:-99;
}
static void record_line(const char *what){
    aw_actor_t *a=AW_ActorGet(walker_ref,AW_ACTOR_NONE,0);
    if(a)fprintf(out,"%s record health %.0f of %.0f dead %d\n",what,a->dyn_cur[0],a->dyn_base[0],(a->flags&AWL_DEAD)!=0);
    else fprintf(out,"%s record none\n",what);
}
int main(int argc,char **argv){
    FILE *f;uint32_t script_ref;int tick,last=-1,mehra;float player[3]={0,0,0};
    static aw_mwvm_host_t host;static aw_actorstate_io_t io={rd,NULL};
    if(argc<7){printf("usage: OUT FILE WALKER_REF LOOKOUT_REF HEALTH mehra|lookout\n");return 2;}
    if(!(out=fopen(argv[1],"w")))return 2;
    if(!(f=fopen(argv[2],"rb")))return 2;
    nbuf=(long)fread(buf,1,sizeof(buf),f);fclose(f);file_at=buf;
    walker_ref=(uint32_t)strtoul(argv[3],NULL,10);mehra=!strcmp(argv[6],"mehra");
    script_ref=mehra?walker_ref:(uint32_t)strtoul(argv[4],NULL,10);
    memset(&sv,0,sizeof(sv));memset(entities,0,sizeof(entities));
    sv_player=&entities[0];entities[0].v.health=100;
    strcpy(strings+1,"aw_npc");strcpy(strings+8,"resident_walker");
    entities[1].v.classname=1;walker_fields[0]._float=(float)walker_ref;walker_fields[1].string=8;
    entities[1].v.health=(float)atof(argv[5]);    /* 0: a resident's entity as the game has it; else SYNTHETIC */
    host.ai_package=host_ai_package;host.wander=host_wander;host.call=host_call;
    assert(AW_MwvmLoad(buf,(unsigned long)nbuf,&host));
    assert(AW_ActorStateOpen(buf,(uint32_t)nbuf,&io));
    AW_MwvmBeginMap();
    wire();
    fprintf(out,"setup entity health %.0f%s nesting %s row %d\n",entities[1].v.health,
            entities[1].v.health!=0?" (synthetic)":"",argv[6],row_of_edict(&entities[1]));
    record_line("before");
    fprintf(out,"attached %d\n",attach(script_ref));
    for(tick=0;tick<800;tick++){            /* 200 s of game time, a quarter second a tick */
        int state;
        walk(0.25f);
        AW_MwvmTick(0.25f,player);
        state=local_int(script_ref,0);
        if(state!=last){
            fprintf(out,"state %d tick %d at %.0f %.0f travel %d\n",state,tick,entities[1].v.origin[0],
                    entities[1].v.origin[1],walker.travel);
            last=state;
        }
    }
    record_line("walked");
    fprintf(out,"walk state %d travelling %d seen %d arrivals %lu travels %lu refused %lu\n",local_int(script_ref,0),
            local_int(script_ref,1),local_int(script_ref,2),walker.arrivals,travels,travels_refused);
    {   /* the package read after the walk: alive; its record killed (the record's own kill); alive again; a fight's
         * dead body; not */
        static const char *const what[5]={"alive","record-killed","record-alive","body-dead","alive-again"};int step,t;
        aw_actor_t *a=AW_ActorGet(walker_ref,AW_ACTOR_NONE,0);
        for(step=0;step<5;step++){
            if(step==1 && a)AW_ActorKill(a);
            if(step==2 && a){a->flags&=~(AWL_DEAD|AWL_DIED);a->dyn_cur[0]=a->dyn_base[0];}
            body=step==3;
            AW_MwvmStateChanged();
            for(t=0;t<4;t++)AW_MwvmTick(0.25f,player);
            fprintf(out,"read %s %d\n",what[step],local_int(script_ref,3));
        }
    }
    fprintf(out,"done\n");
    fclose(out);
    AW_ActorStateClose();
    return 0;
}
