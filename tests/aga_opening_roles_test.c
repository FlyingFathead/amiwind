/* SPDX-License-Identifier: GPL-2.0-or-later */
/* PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73: the opening's target rule (aw_opening.c opening_target_from) looks up the
 * census office's three people once for each call, not up to three times for each edict, and finds the same target
 * as the rule before it (ref_target_from below, the loop as it was): the papers, the courtyard barrel, the clerk, the
 * captain and the hall door guard among a map's other things, and nothing of a role whose edict was freed, also when
 * the freed edict's slot holds something else at the next call. Random scenes compare the two rules. The file is
 * included for its static rule; tests/test_opening_roles.py builds and runs it. */
#include "aw_opening.c"
#include <assert.h>
#include <stdio.h>

server_t sv;server_static_t svs;double host_frametime=.1;
aw_character_t aw_character;char *pr_strings;
int pr_edict_size=sizeof(edict_t);client_state_t cl;

#define EDICTS 64
static edict_t ents[EDICTS],player;static client_t client;
static eval_t refs[EDICTS];static int has_ref[EDICTS];
static edict_t *bound[9];static long role_calls;
static char names[EDICTS*8];
static int hiding;   /* random scenes: some points are behind something (SV_Move below) */

edict_t *EDICT_NUM(int n){assert(n>=0 && n<EDICTS);return &ents[n];}
/* aw_intro.c's rule: a role whose edict has been freed is cleared before it is answered (validate_roles); every
 * lookup counted */
edict_t *AW_IntroRole(int role){
    int i;role_calls++;
    for(i=0;i<9;i++)if(bound[i] && bound[i]->free)bound[i]=NULL;
    return role>0 && role<9?bound[role]:NULL;
}
eval_t *GetEdictFieldValue(edict_t *e,char *s){
    long n;
    if(e==&player)return NULL;
    n=(long)(e-ents);
    return n>=0 && n<EDICTS && has_ref[n] && !strcmp(s,"aw_ref")?&refs[n]:NULL;
}
trace_t SV_Move(vec3_t a,vec3_t mi,vec3_t ma,vec3_t b,int type,edict_t *p){
    trace_t t;memset(&t,0,sizeof(t));
    t.fraction=hiding && ((int)(b[0]*7+b[1]*3)&7)==0?.5f:1;   /* the same answer for both rules */
    return t;
}
int AW_NavLoad(const char *s){return 1;}
void AW_NavStop(void){}
int AW_NavStart(edict_t *e,vec3_t goal){return 1;}
int AW_NavStartDirect(edict_t *e,vec3_t goal){return 1;}
int AW_NavStep(double dt,int wait){return 0;}
int AW_NavStartFixed(edict_t *e,const vec3_t *p,int n){return 1;}
long AW_NavFixedSolid(void){return 0;}
long AW_NavFixedWaits(void){return 0;}
long AW_NavFixedSettled(void){return 0;}
void AW_NavFixedReset(void){}
int AW_ActorTurnToward(edict_t *e,const vec3_t t,float rate,double dt){return 1;}
int AW_IntroSpeak(int role,const char *s){return 0;}
double AW_SpeechRemaining(void){return 0;}
int AW_CharacterDone(void){return 0;}
int AW_CharacterOpen(int kind){return 1;}
int AW_ReaderActive(void){return 0;}
int AW_ReaderResult(void){return 0;}
int AW_ReaderOpen(const char *s,int n){return 1;}
void AW_UISubtitle(const char *a,const char *b,double t){}
void AW_MsgBoxShow(const char *text,const char *const *buttons,int count){}
void IN_AWClearButtons(void){}
void Con_Printf(char *s,...){}
float AW_DoorSound(unsigned ref,int close){return 0;}
void SV_LinkEdict(edict_t *e,qboolean t){}
trace_t SV_ClipMoveToEntity(edict_t *e,vec3_t a,vec3_t mi,vec3_t ma,vec3_t b){
    trace_t tr;memset(&tr,0,sizeof(tr));tr.fraction=1;return tr;}
int SV_ModelIndex(char *s){return 0;}

/* the rule before PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73: the three people looked up again for every edict */
static edict_t *ref_target_from(const float *view)
{
    int i,ref,role;edict_t *p,*e,*target=NULL;eval_t *v;
    vec3_t eye,delta,forward,right,up,point,angles;float distance,best=57;trace_t tr;
    if(!sv.active || !svs.clients)return NULL;
    p=svs.clients[0].edict;if(!p || p->v.movetype!=MOVETYPE_WALK)return NULL;
    VectorCopy(view,angles);
    VectorAdd(p->v.origin,p->v.view_ofs,eye);AngleVectors(angles,forward,right,up);
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);if(e->free || !e->v.modelindex)continue;
        v=GetEdictFieldValue(e,"aw_ref");ref=v?(int)v->_float:0;
        role=e==AW_IntroRole(6)?6:e==AW_IntroRole(7)?7:e==AW_IntroRole(8)?8:0;
        if(role && !AW_CensusLegacy())continue;
        if(role){
            if(!AW_StoryRestricted() || strcmp(sv.name,"census") || near_actor(role)>=48 ||
               (role==6 && aw_story.census!=0) || (role==7 && aw_story.stage!=AW_STAGE_CAPTAIN))continue;
            VectorCopy(e->v.origin,point);point[2]+=27;
        }else{
            if(ref!=AW_REF_CENSUS_PAPERS && ref!=AW_REF_COURTYARD_BARREL)continue;
            if(ref==AW_REF_CENSUS_PAPERS && !AW_CensusLegacy())continue;
            VectorAdd(e->v.absmin,e->v.absmax,point);VectorScale(point,.5f,point);
        }
        VectorSubtract(point,eye,delta);distance=Length(delta);
        if(distance<.1f || distance>=best || distance>=49 || DotProduct(delta,forward)/distance<.65f)continue;
        tr=SV_Move(eye,vec3_origin,vec3_origin,point,MOVE_NORMAL,p);
        if(tr.startsolid || (tr.fraction<1 && tr.ent!=e && !own_surface(e,&tr)))continue;
        best=distance;target=e;
    }
    return target;
}

static int failures;static long calls;
#define CHECK(c,what) do{if(!(c) && failures++<8)printf("FAILED: %s: %s (line %d; lookups in the last call: %ld)\n",\
    what,#c,__LINE__,calls);}while(0)
/* the target along VIEW and the count of role lookups it took */
static edict_t *asked(const float *view){long before=role_calls;edict_t *t=opening_target_from(view);
    calls=role_calls-before;return t;}
static void empty_scene(void){
    memset(ents,0,sizeof(ents));memset(refs,0,sizeof(refs));memset(has_ref,0,sizeof(has_ref));
    memset(bound,0,sizeof(bound));sv.num_edicts=EDICTS;
}
static void place(edict_t *e,float x,float y,float z){
    e->v.origin[0]=e->v.absmin[0]=e->v.absmax[0]=x;e->v.origin[1]=e->v.absmin[1]=e->v.absmax[1]=y;
    e->v.origin[2]=e->v.absmin[2]=e->v.absmax[2]=z;
}
/* the map's other things in every slot: a model and a reference that is neither the papers nor the barrel, ahead */
static void furnish(void){
    int i;
    for(i=1;i<EDICTS;i++){
        ents[i].v.modelindex=2;has_ref[i]=1;refs[i]._float=(float)(400000+i);
        place(&ents[i],(float)(5+i%9*5),(float)(i%5*4-8),13);
    }
}
static edict_t *thing(int n,unsigned reference,float x){
    ents[n].free=0;ents[n].v.modelindex=1;ents[n].v.netname=0;has_ref[n]=1;refs[n]._float=(float)reference;
    place(&ents[n],x,0,13);return &ents[n];
}
static edict_t *person(int n,int role,float x){
    ents[n].free=0;ents[n].v.modelindex=1;ents[n].v.netname=n*8;has_ref[n]=0;place(&ents[n],x,0,0);
    bound[role]=&ents[n];return &ents[n];
}
static int hint_is(const char *want_name,const char *want_action){
    const char *name=NULL,*action=NULL;
    return AW_OpeningHint(&name,&action) && name && action && !strcmp(name,want_name) && !strcmp(action,want_action);
}
static unsigned long seed=20261221;
static unsigned rnd(void){seed=seed*1103515245+12345;return (unsigned)(seed>>16)&0x7fff;}
static float between(float a,float b){return a+(b-a)*(float)rnd()/32767.f;}

int main(void)
{
    static const int stages[]={AW_STAGE_OFFICE,AW_STAGE_CAPTAIN,AW_STAGE_COURTYARD,AW_STAGE_PAPERS,AW_STAGE_RELEASED};
    edict_t *papers,*clerk,*captain,*hall_guard,*a,*b;float view[3];
    int scene,i,r,differ=0,kinds[4]={0,0,0,0};long before,ref_total=0,new_total=0,ref_calls;
    memset(&player,0,sizeof(player));client.edict=&player;svs.clients=&client;
    player.v.movetype=MOVETYPE_WALK;player.v.view_ofs[2]=13;
    sv.active=1;strcpy(sv.name,"census");pr_strings=names;
    for(i=0;i<EDICTS;i++)sprintf(names+i*8,"p%d",i);
    aw_census_type.value=1;   /* the old path, where the people and the papers are the opening's targets */

    /* 63 other things with a model: no target, and the three people looked up once (before: three times each) */
    empty_scene();furnish();AW_StoryReset(1);aw_story.stage=AW_STAGE_PAPERS;
    CHECK(asked(cl.viewangles)==NULL,"63 other things: no target");
    printf("63 other things: %ld role lookups for one target query\n",calls);
    CHECK(calls==3,"63 other things: the three people looked up once for the call");
    /* the papers among them */
    papers=thing(40,AW_REF_CENSUS_PAPERS,30);
    CHECK(asked(cl.viewangles)==papers,"the papers");
    CHECK(calls==3,"the papers: the three people looked up once for the call");
    CHECK(hint_is("Identification papers","E: Read"),"the papers' prompt");
    /* the courtyard barrel */
    thing(40,AW_REF_COURTYARD_BARREL,30);aw_story.stage=AW_STAGE_COURTYARD;
    CHECK(asked(cl.viewangles)==&ents[40],"the barrel");
    CHECK(calls==3,"the barrel: the three people looked up once for the call");
    CHECK(AW_OpeningFocusReference(NULL)==AW_REF_COURTYARD_BARREL,"the barrel's reference");
    /* the clerk in front of the papers: the three lookups and his distance rule's own (near_actor) */
    empty_scene();furnish();papers=thing(40,AW_REF_CENSUS_PAPERS,30);clerk=person(20,6,20);
    AW_StoryReset(1);aw_story.stage=AW_STAGE_OFFICE;aw_story.census=0;
    CHECK(asked(cl.viewangles)==clerk,"the clerk");
    CHECK(calls==4,"the clerk: the three people looked up once for the call, and his distance rule");
    CHECK(hint_is("p20","E: Talk") && AW_OpeningFocusReference(NULL)==0,"the clerk's prompt");
    /* the captain */
    empty_scene();furnish();captain=person(21,7,20);AW_StoryReset(1);aw_story.stage=AW_STAGE_CAPTAIN;
    CHECK(asked(cl.viewangles)==captain,"the captain");
    CHECK(calls==4,"the captain: the three people looked up once for the call, and his distance rule");
    CHECK(hint_is("p21","E: Talk"),"the captain's prompt");
    /* the hall door guard */
    empty_scene();furnish();hall_guard=person(22,8,20);AW_StoryReset(1);aw_story.stage=AW_STAGE_COURTYARD;
    CHECK(asked(cl.viewangles)==hall_guard,"the hall door guard");
    CHECK(calls==4,"the hall door guard: the three people looked up once for the call, and his distance rule");
    CHECK(hint_is("p22","E: Talk"),"the hall door guard's prompt");
    /* a freed role: the clerk's edict freed, the papers behind him are the target; his slot then holding the courtyard
     * barrel at the next call is the barrel, never the clerk (nothing of a call is kept for the next) */
    empty_scene();furnish();papers=thing(40,AW_REF_CENSUS_PAPERS,30);clerk=person(20,6,20);
    AW_StoryReset(1);aw_story.stage=AW_STAGE_OFFICE;aw_story.census=0;
    CHECK(asked(cl.viewangles)==clerk,"the clerk before his edict is freed");
    clerk->free=1;
    CHECK(asked(cl.viewangles)==papers,"the clerk's edict freed: the papers");
    CHECK(calls==3,"the clerk's edict freed: the three people looked up once for the call");
    CHECK(AW_IntroRole(6)==NULL,"the freed clerk's role cleared");
    thing(20,AW_REF_COURTYARD_BARREL,20);
    CHECK(asked(cl.viewangles)==&ents[20],"the freed slot holding the barrel");
    CHECK(calls==3,"the freed slot holding the barrel: the three people looked up once for the call");
    CHECK(hint_is("Barrel","E: Take ring") || hint_is("Barrel","Empty"),"the freed slot's prompt is the barrel's");

    /* random scenes: every census type, map, stage and view; things, people (also on free or empty slots) and
     * hidden points: the same target as the rule before, at most three lookups and the distance rule's own */
    hiding=1;
    for(scene=0;scene<4000;scene++){
        empty_scene();
        aw_census_type.value=(float)(rnd()%4%3);   /* the old path (1) in half of them: the people are targets there */
        strcpy(sv.name,rnd()%4?"census":"seyda");
        AW_StoryReset(rnd()%5?1:0);
        aw_story.stage=stages[rnd()%5];aw_story.census=rnd()%3?0:10;
        for(i=1;i<EDICTS;i++){
            int kind=rnd()%10;
            if(!kind)continue;
            ents[i].v.modelindex=1+rnd()%3;ents[i].free=rnd()%8==0;ents[i].v.netname=i*8;
            place(&ents[i],between(-50,60),between(-40,40),between(0,30));
            has_ref[i]=kind<8;
            refs[i]._float=kind<=2?(float)AW_REF_CENSUS_PAPERS:kind<=4?(float)AW_REF_COURTYARD_BARREL:(float)(400000+i);
        }
        for(r=6;r<=8;r++)if(rnd()%4){
            bound[r]=&ents[1+rnd()%(EDICTS-1)];
            if(rnd()%2)place(bound[r],between(10,40),between(-10,10),between(-5,10));   /* ahead, within reach */
        }
        view[0]=between(-30,30);view[1]=rnd()%2?between(-40,40):between(-180,180);view[2]=0;
        before=role_calls;a=ref_target_from(view);ref_calls=role_calls-before;
        b=asked(view);
        if(a!=b && !differ++)printf("scene %d: the rule before: edict %ld; now: edict %ld\n",scene,
                                    a?(long)(a-ents):-1L,b?(long)(b-ents):-1L);
        CHECK(calls<=6,"a random scene: the three people looked up once (and near_actor for each in reach)");
        ref_total+=ref_calls;new_total+=calls;
        kinds[!b?0:b==bound[6] || b==bound[7] || b==bound[8]?1:refs[b-ents]._float==(float)AW_REF_CENSUS_PAPERS?2:3]++;
    }
    CHECK(differ==0,"random scenes: the same target as the rule before");
    CHECK(kinds[0] && kinds[1] && kinds[2] && kinds[3],"random scenes: every kind of target met");
    printf("4000 random scenes: %d differ; targets: none %d, a person %d, the papers %d, the barrel %d; "
           "role lookups before %ld, now %ld\n",differ,kinds[0],kinds[1],kinds[2],kinds[3],ref_total,new_total);
    if(failures)printf("%d checks failed\n",failures);
    return failures?1:0;
}
