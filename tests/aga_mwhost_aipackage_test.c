/* SPDX-License-Identifier: GPL-3.0-only
 * FARGOTH-STASH-STUMP-69 (v0.0.69-dev9): a script's walk of AITravel legs, each waited for with
 * GetAIPackageDone, as lookoutScript walks Fargoth to his hiding place at night. Through the real interpreter
 * (aw_mwvm.c) on a file the builder's own compiler and writer made (tests/test_script_ai_package_done.py), the script
 * host's own calls cut out of aw_mwhost.c (host_ai_package, host_wander and the AITravel case of host_call, in
 * host_slice.c) and the script hooks exactly as the ambient module's AW_AmbientInit sets them (wire_slice.c, its
 * aw_mwscript_wander / aw_mwscript_travel / aw_mwscript_ai_package lines; a hook it never sets stays NULL here too).
 * The range rule is the ambient module's own (aw_ambient.c AW_AmbientTravelInRange, its pure part). The stand-ins below
 * are the ambient module's packages as far as the script sees them: the travel walks straight, 25 units a second, and
 * arrives within 16 (aw_ambient.c ARRIVE); a wander stands; the package and its end are read as
 * aw_ambient.c AW_AmbientAiPackage reads them (1 Travel, done once arrived; 0 Wander). The old engine: the init never
 * set aw_mwscript_ai_package, every GetAIPackageDone read 0 and the walk stood at its first leg for ever.
 * NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: the walker is a resident, its edict's health 0 (world.qc aw_npc sets none);
 * host_ai_package's death test (actor_dead, cut out with it) asks the actor health module (aw_actorhealth.c
 * AW_ActorIsDead, ACTOR-HEALTH-STATES-74: a fight's body or the record's death; stood in for below, its own native
 * test is tests/test_actor_health_native.py), never the edict's health; the old test read -1 for every living
 * resident.
 * NPC-SCRIPTED-ROUTINES-SWEEP-74: the same harness runs the walker's own script in the shape of Mehra Milo's (its
 * GetAIPackageDone read only inside a GetCurrentAIPackage == 1 block, a position failsafe beside it); HEALTH gives the
 * walker's edict a health of its own (the control: a body with health, which the old death test read as living).
 *
 * Usage: aga_mwhost_aipackage_test OUT FILE.awm SCRIPT_REF WALKDONE_GLOBAL [HEALTH] */
#include "quakedef.h"
#include "aw_mwvm.h"
#include "aw_mwcode.h"
#include "aw_actorstate.h"
#include "aw_ambient.h"
#include "aw_actors.h"
#include "aw_actorhealth.h"
#include <assert.h>
server_t sv;
edict_t *sv_player;
static edict_t entities[2];             /* 0 the player, 1 the walker */
static FILE *out;
static unsigned char buf[1 << 20];
static long nbuf;
void Con_DPrintf(char *format,...){(void)format;}

/* the script hooks, as aw_mwhost.c defines them */
int (*aw_mwscript_wander)(struct edict_s *e,int distance,int duration,int hour,const unsigned char idle[8],int repeat);
int (*aw_mwscript_travel)(struct edict_s *e,const float to[3]);
int (*aw_mwscript_ai_package)(struct edict_s *e,int *done);
void (*aw_mwscript_travel_by)(struct edict_s *e,const char *script,int topic,const char *quest,long index,
                              const char *dialogue,long entry);

/* the ambient module's packages, as the script sees them */
static struct {int travel,wandering,dead,record_dead;float to[3];unsigned long starts,arrivals;} walker;
/* the fight module's view of the body: 2 dead (a fight's dead body or one placed dead), else not in a fight */
int AW_CombatSlotState(edict_t *e,float *health){
    if(health)*health=0;
    return e==&entities[1] && walker.dead?2:0;
}
int AW_MwscriptActors(void){return 1;}
/* the actor health module's answer (aw_actorhealth.c AW_ActorIsDead): the player by his health; the walker dead by its
 * fight (a fight's body or one placed dead) or by its record (a death a script gave it, a body whose slot went) */
int AW_ActorIsDead(edict_t *e){
    if(e==sv_player)return e->v.health<=0;
    return e==&entities[1] && (AW_CombatSlotState(e,NULL)==2 || walker.record_dead);
}
int AW_AmbientTravel(struct edict_s *e,const float to[3]){
    if(e!=&entities[1] || !to)return 0;
    if(!AW_AmbientTravelInRange((int)(to[0]-e->v.origin[0]),(int)(to[1]-e->v.origin[1]),(int)(to[2]-e->v.origin[2])))
        return 0;
    VectorCopy(to,walker.to);walker.travel=1;walker.wandering=0;walker.starts++;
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
    if(len<=16.0f){walker.travel=2;walker.arrivals++;return;}
    if(step>len)step=len;
    e->v.origin[0]+=dx*step/len;e->v.origin[1]+=dy*step/len;
}

/* aw_mwhost.c's lookups for these targets: the walker is the one actor (its edict 1, no actor record needed) */
static float room_shift[3];
static edict_t *edict_of(int number){return number>0 && number<2?&entities[number]:NULL;}
static int locate(int instance,int target,vec3_t at){
    (void)instance;(void)target;VectorCopy(entities[1].v.origin,at);return 1;}
static aw_actor_t *actor_of(int instance,int target,edict_t **edict){
    (void)instance;(void)target;*edict=&entities[1];return NULL;}
static unsigned long actor_calls,actor_misses,wanders,travels,travels_refused;
/* a travel's record (aw_mwhost.c travel_origin, diagnostics only): this fixture's ambient keeps none */
static void travel_origin(edict_t *e,int instance){(void)e;(void)instance;}
#include "host_slice.c"
static int host_call(int instance,int target,int function,const aw_mwcell_t *numbers,int count,
                     const unsigned char *strings,int nstrings,aw_mwcell_t *result){
    (void)strings;(void)nstrings;(void)result;
    switch(function){
#include "travel_slice.c"
    }
    return 0;
}
#include "wire_slice.c"

static uint32_t be32(const unsigned char *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static int attach(void){
    uint32_t off,rows,bytes,r;int i,n=0;
    if(!AW_MwvmSection("BIND",&off,&rows,&bytes))return 0;
    for(r=0;r<rows;r++){
        const unsigned char *p=buf+off+24*r;float o[3];
        for(i=0;i<3;i++)o[i]=(float)(int32_t)be32(p+12+4*i)*0.25f;
        if(AW_MwvmAttach(be32(p),(p[4]<<8)|p[5],(p[6]<<8)|p[7],-1,o)>=0)n++;
    }
    return n;
}
/* WalkTest's locals: timer walkstate travelling bothseen lastread */
static int local_int(uint32_t ref,int slot){
    int script;aw_mwcell_t v;
    return AW_MwvmLocalGet(ref,slot,&script,&v)?(int)v.i:-99;
}
int main(int argc,char **argv){
    FILE *f;uint32_t lookout;int walkdone,tick,last=-1;float player[3]={0,0,0};
    static aw_mwvm_host_t host;
    if(argc<5){printf("usage: OUT FILE LOOKOUT_REF WALKDONE_GLOBAL\n");return 2;}
    if(!(out=fopen(argv[1],"w")))return 2;
    if(!(f=fopen(argv[2],"rb")))return 2;
    nbuf=(long)fread(buf,1,sizeof(buf),f);fclose(f);
    lookout=(uint32_t)strtoul(argv[3],NULL,10);walkdone=atoi(argv[4]);
    memset(&sv,0,sizeof(sv));memset(entities,0,sizeof(entities));
    sv_player=&entities[0];entities[0].v.health=100;
    entities[1].v.health=argc>5?(float)atof(argv[5]):0;   /* a resident's edict: no health of its own */
    host.ai_package=host_ai_package;host.wander=host_wander;host.call=host_call;
    assert(AW_MwvmLoad(buf,(unsigned long)nbuf,&host));
    AW_MwvmBeginMap();
    wire();
    fprintf(out,"resident health %.0f\n",entities[1].v.health);
    fprintf(out,"hooks wander %d travel %d package %d\n",aw_mwscript_wander!=NULL,aw_mwscript_travel!=NULL,
            aw_mwscript_ai_package!=NULL);
    fprintf(out,"attached %d\n",attach());
    for(tick=0;tick<800;tick++){            /* 200 s of game time, a quarter second a tick */
        int state;
        walk(0.25f);
        AW_MwvmTick(0.25f,player);
        state=local_int(lookout,1);
        if(state!=last){
            fprintf(out,"state %d tick %d at %.0f %.0f travel %d\n",state,tick,entities[1].v.origin[0],
                    entities[1].v.origin[1],walker.travel);
            last=state;
        }
    }
    /* the package read after the walk: alive, its body dead, its record dead, the living resident again */
    {
        static const char *const what[4]={"alive","body-dead","record-dead","living-resident"};int step,t;
        for(step=0;step<4;step++){
            walker.dead=step==1;walker.record_dead=step==2;
            AW_MwvmStateChanged();
            for(t=0;t<4;t++)AW_MwvmTick(0.25f,player);
            fprintf(out,"read %s %d\n",what[step],local_int(lookout,4));
        }
    }
    fprintf(out,"locals %d %d %d %d %d\n",local_int(lookout,0),local_int(lookout,1),local_int(lookout,2),
            local_int(lookout,3),local_int(lookout,4));
    fprintf(out,"end walkstate %d walkdone %ld travelling %d bothseen %d legs %lu arrivals %lu travels %lu refused %lu wanders %lu "
            "queries %lu at %.0f %.0f\n",local_int(lookout,1),(long)AW_MwvmGlobalInt(walkdone),local_int(lookout,2),local_int(lookout,3),
            walker.starts,walker.arrivals,travels,travels_refused,wanders,ai_queries,entities[1].v.origin[0],
            entities[1].v.origin[1]);
    fprintf(out,"done\n");
    fclose(out);
    return 0;
}
