/* SPDX-License-Identifier: GPL-3.0-only
 * GUARDS-FIGHT-EACH-OTHER-65: who is on whose side in a fight, and the player's friendly hits. The real code, cut out
 * of the engine by tests/test_guard_sides.py into sides_slice.c: aw_ambient.c AW_AmbientLeaderOf (and
 * AW_AmbientChaseOf where the tree has it), aw_mwhost.c join_fights (the allies' and guards' joins, once a second) and
 * summon_friendly_blow (the friendly-hit hook aw_combat.c asks for the player's melee blow or harmful spell on an actor
 * in no fight; with follower_friendly_blow and follower_hits_look where the tree has them), linked with the real rules
 * (aw_summon_rules.c). Stood in for here: the ambient module's slots (a follow 3, an active follow or pursuit 4, an
 * escort 5, and the one followed), the crime rows (a guard's pursuit), the fight module's view (who fights whom, its
 * sheet), the edicts' references, the sight and notice checks (always yes) and join_against (recorded, not run).
 *
 * The rules (OpenMW 0.53, read, not copied): only an AiFollow and an AiEscort side with their target
 * (apps/openmw/mwmechanics/aifollow.hpp 61, aiescort.hpp 41; aipackage.hpp 41 false for the rest, AiPursue's too;
 * actors.cpp getActorsSidingWith 2175, engageCombat 778); combat.cpp friendlyHit 783-804 (the player's hit on one who
 * sides with him: friendly while it fights, else counted, the fourth an attack); aisequence.cpp 86-89 and 258-262 (the
 * count back to 0 once its last fight has ended); actors.cpp engageCombat 765-790 (a guard against a creature in a
 * fight).
 *
 * The player is edict 1 at the origin. The actors: 2 guard A, fighting the player; 3 guard B, pursuing the player to
 * arrest (an active follow of the player whose crime row pursues); 4 C, the player's follower; 5 D, the player's escort;
 * 6 S, a stranger; 7 K, a creature fighting the player (in some cases); 8 the player's own summon. Every check prints
 * "ok: ..." or "FAILED: ..."; the last line counts the failures. Built with HAVE_CHASE and HAVE_FOLLOWER_HITS when the
 * tree has those (v0.0.76 on); without them (the engine before the change) the same cases run on what it has. */
#include "quakedef.h"
#include "aw_ambient.h"
#include "aw_actors.h"
#include "aw_combat.h"
#include "aw_crime.h"
#include "aw_actorhealth.h"
#include "aw_summon.h"
#include <assert.h>
#include <stdarg.h>

#ifndef AW_MOVE_UNIT_SCALE
#define AW_MOVE_UNIT_SCALE 0.25f
#endif

/* ---- the engine around it ---- */
server_t sv;
edict_t *sv_player;
char *pr_strings;
#define EDICTS 16
static edict_t ents[EDICTS];
edict_t *EDICT_NUM(int n){assert(n>=0 && n<EDICTS);return &ents[n];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-ents);}
static int readout=1;
float Cvar_VariableValue(char *name){(void)name;return (float)readout;}
void Con_Printf(char *fmt,...){va_list a;printf("console: ");va_start(a,fmt);vprintf(fmt,a);va_end(a);}

static int failed;
static void check(int ok,const char *fmt,...){
    va_list a;
    printf("%s: ",ok?"ok":"FAILED");va_start(a,fmt);vprintf(fmt,a);va_end(a);printf("\n");
    if(!ok)failed++;
}

/* ---- the ambient module's slots, as far as the cut functions read them ---- */
typedef struct {edict_t *e;float ref;unsigned char travel;short follow_num;} slot_t;
static slot_t slots[EDICTS];
static model_t world_model,*slots_world=&world_model;
static slot_t *slot_for(edict_t *e){int n=NUM_FOR_EDICT(e);return slots[n].e==e?&slots[n]:NULL;}

/* ---- the crime rows: a guard's pursuit (aw_crime.c AW_CrimePursues) ---- */
static unsigned long pursuing[EDICTS];
int AW_CrimePursues(unsigned long ref){int i;for(i=0;i<EDICTS;i++)if(ref && pursuing[i]==ref)return 1;return 0;}
static float alarm_radius=500;
float AW_CrimeAlarmRadius(void){return alarm_radius;}
int AW_CrimeSight(struct edict_s *from,struct edict_s *to){(void)from;(void)to;return 1;}

/* ---- the fight module's view: who fights whom (-1 the player, else an edict number), its sheet ---- */
static int fighting[EDICTS],foe[EDICTS];
static aw_fighter_t sheets[EDICTS];
const aw_fighter_t *AW_CombatFighter(struct edict_s *e){int n=NUM_FOR_EDICT(e);return fighting[n]?&sheets[n]:NULL;}
struct edict_s *AW_CombatTargetOf(struct edict_s *e,int *fights_player){
    int n=NUM_FOR_EDICT(e);
    if(fights_player)*fights_player=0;
    if(!fighting[n])return NULL;
    if(foe[n]<0){if(fights_player)*fights_player=1;return NULL;}
    return &ents[foe[n]];
}
int AW_ActorIsDead(struct edict_s *e){(void)e;return 0;}
int AW_MwscriptActors(void){return 1;}
int AW_MwscriptWerewolfNpc(struct edict_s *e){(void)e;return 0;}

/* ---- the script host around the cut functions (aw_mwhost.c) ---- */
static uint32_t refs[EDICTS];
static uint32_t ref_of_edict(edict_t *e){return e?refs[NUM_FOR_EDICT(e)]:0;}
static int actor[EDICTS],guards[EDICTS];
static int is_actor(const edict_t *e){return actor[(int)(e-ents)];}
static int crime_guard(edict_t *e){return guards[NUM_FOR_EDICT(e)];}
static int detected(edict_t *observer,edict_t *x){(void)observer;(void)x;return 1;}
static int ai_effects_edict(edict_t *e,int mod[2]){(void)e;mod[0]=mod[1]=0;return 0;}
static unsigned long calm_joins;
static float join_clock;static unsigned long joins_allies,joins_guards;
/* join_against (not run here): the joins it was asked for, "E>X" */
static char joined[256];
static void join_against(edict_t *e,edict_t *x){
    size_t n=strlen(joined);
    snprintf(joined+n,sizeof(joined)-n,"%s%d>%d",n?" ":"",NUM_FOR_EDICT(e),NUM_FOR_EDICT(x));
}
/* the summons (aw_mwhost.c summon_t, as far as summon_friendly_blow reads it) */
#define SUMMONS 8
typedef struct {unsigned char used,friendly;uint32_t key,owner;double dead_at;} summon_t;
static summon_t summons[SUMMONS];
static unsigned long summon_friendly_hits,summon_friendly_turns;

#include "sides_slice.c"

/* ---- the cases ---- */
enum {PLAYER=1,GUARD_A=2,GUARD_B=3,FOLLOWER=4,ESCORT=5,STRANGER=6,CREATURE=7,SUMMON=8};
static void place(int n,float x){
    ents[n].free=false;ents[n].v.origin[0]=x;ents[n].v.origin[1]=0;ents[n].v.origin[2]=0;ents[n].v.health=50;
    actor[n]=1;refs[n]=(uint32_t)(3000+n);
}
static void package(int n,int travel){slots[n].e=&ents[n];slots[n].ref=(float)refs[n];slots[n].travel=(unsigned char)travel;
                                     slots[n].follow_num=PLAYER;}
static void fresh(void){
    memset(ents,0,sizeof(ents));memset(slots,0,sizeof(slots));memset(pursuing,0,sizeof(pursuing));
    memset(fighting,0,sizeof(fighting));memset(foe,0,sizeof(foe));memset(sheets,0,sizeof(sheets));
    memset(refs,0,sizeof(refs));memset(actor,0,sizeof(actor));memset(guards,0,sizeof(guards));
    memset(summons,0,sizeof(summons));joined[0]=0;join_clock=0;
#ifdef HAVE_FOLLOWER_HITS
    memset(follower_hits,0,sizeof(follower_hits));
#endif
    {int n;for(n=2;n<EDICTS;n++)ents[n].free=true;}   /* placed below, the rest free */
    sv.worldmodel=&world_model;sv.num_edicts=10;
    ents[0].free=false;ents[PLAYER].free=false;ents[PLAYER].v.health=100;sv_player=&ents[PLAYER];
    place(GUARD_A,100);guards[GUARD_A]=1;fighting[GUARD_A]=1;foe[GUARD_A]=-1;   /* A fights the player */
    place(GUARD_B,140);guards[GUARD_B]=1;package(GUARD_B,4);pursuing[GUARD_B]=refs[GUARD_B];   /* B pursues him */
    place(FOLLOWER,-120);package(FOLLOWER,3);
    place(ESCORT,-160);package(ESCORT,5);
    place(STRANGER,300);
}
static const char *who(edict_t *e){
    static char b[8];
    if(!e)return "none";
    if(e==sv_player)return "the player";
    snprintf(b,sizeof(b),"%d",NUM_FOR_EDICT(e));return b;
}
static int has_join(int e,int x){char want[16];snprintf(want,sizeof(want),"%d>%d",e,x);
    {const char *p=joined;size_t w=strlen(want);
     while((p=strstr(p,want))!=NULL){if((p==joined || p[-1]==' ') && (p[w]==0 || p[w]==' '))return 1;p+=w;}}
    return 0;}

static void sides(void){
    fresh();
    printf("case sides\n");
    check(AW_AmbientLeaderOf(&ents[FOLLOWER])==sv_player,"the follower's side is the player's (leader %s)",
          who(AW_AmbientLeaderOf(&ents[FOLLOWER])));
    check(AW_AmbientLeaderOf(&ents[ESCORT])==sv_player,"the escort's side is the player's (leader %s)",
          who(AW_AmbientLeaderOf(&ents[ESCORT])));
    check(AW_AmbientLeaderOf(&ents[GUARD_B])==NULL,"a guard pursuing the player sides with no one (leader %s; "
          "aipackage.hpp 41, AiPursue)",who(AW_AmbientLeaderOf(&ents[GUARD_B])));
    check(AW_AmbientLeaderOf(&ents[STRANGER])==NULL,"a stranger sides with no one");
#ifdef HAVE_CHASE
    check(AW_AmbientChaseOf(&ents[GUARD_B])==sv_player,"the pursuing guard still moves after the player (chase %s)",
          who(AW_AmbientChaseOf(&ents[GUARD_B])));
    check(AW_AmbientChaseOf(&ents[FOLLOWER])==sv_player && AW_AmbientChaseOf(&ents[ESCORT])==sv_player,
          "the follower and the escort move after him too");
    pursuing[GUARD_B]=0;   /* the pursuit called off, a plain follow of the player left: a side again */
    check(AW_AmbientLeaderOf(&ents[GUARD_B])==sv_player,"a follow of the player that is no pursuit sides with him");
#endif
}

static void guard_on_guard(void){
    fresh();
    printf("case guard_on_guard\n");
    join_fights(1);
    printf("joins: %s\n",joined[0]?joined:"none");
    check(!has_join(GUARD_B,GUARD_A),"the guard pursuing the player does not join against the guard fighting him "
          "(joins: %s)",joined[0]?joined:"none");
    check(has_join(FOLLOWER,GUARD_A),"the player's follower joins against the guard fighting him (joins: %s)",
          joined[0]?joined:"none");
    check(has_join(ESCORT,GUARD_A),"the player's escort joins against the guard fighting him (joins: %s)",
          joined[0]?joined:"none");
    check(!has_join(STRANGER,GUARD_A),"a stranger joins no one");
}

static void guard_on_creature(void){
    /* the control: a guard pursuing the player still joins against a creature in a fight within fAlarmRadius
     * (engageCombat 765-790), as before the change */
    fresh();
    printf("case guard_on_creature\n");
    fighting[GUARD_A]=0;
    place(CREATURE,200);fighting[CREATURE]=1;foe[CREATURE]=-1;sheets[CREATURE].creature=1;
    join_fights(1);
    printf("joins: %s\n",joined[0]?joined:"none");
    check(has_join(GUARD_B,CREATURE),"the pursuing guard joins against the creature fighting (joins: %s)",
          joined[0]?joined:"none");
    check(has_join(FOLLOWER,CREATURE),"the follower joins against the creature fighting the player (joins: %s)",
          joined[0]?joined:"none");
    check(!has_join(STRANGER,CREATURE),"a stranger joins no one");
}

static void friendly_hits(void){
    int k,got[5];
    fresh();
    printf("case friendly_hits\n");
    fighting[GUARD_A]=0;
    for(k=0;k<4;k++)got[k]=summon_friendly_blow(&ents[FOLLOWER],1);
    check(got[0]==1,"the player's first hit on his follower (in no fight) is a friendly hit (%d)",got[0]);
    check(got[1]==1 && got[2]==1,"the second and the third too (%d %d)",got[1],got[2]);
    check(got[3]==0,"the fourth is an attack: it fights him (%d; combat.cpp 797-799)",got[3]);
    fresh();fighting[GUARD_A]=0;
    check(summon_friendly_blow(&ents[FOLLOWER],0)==1,"a swing that does not reach the follower starts nothing");
    check(summon_friendly_blow(&ents[ESCORT],1)==1,"the player's hit on his escort is a friendly hit");
    check(summon_friendly_blow(&ents[GUARD_B],1)==0,"the player's hit on a guard pursuing him is an attack (no side)");
    check(summon_friendly_blow(&ents[STRANGER],1)==0,"the player's hit on a stranger is an attack: it fights back");
    /* the player's own summon, as before (SUMMONED-CREATURES-62) */
    place(SUMMON,-40);summons[0].used=1;summons[0].key=refs[SUMMON];summons[0].owner=AW_ACTOR_PLAYER_REF;
    for(k=0;k<4;k++)got[k]=summon_friendly_blow(&ents[SUMMON],1);
    check(got[0]==1 && got[1]==1 && got[2]==1 && got[3]==0,"the player's summon: three friendly hits, the fourth an "
          "attack (%d %d %d %d)",got[0],got[1],got[2],got[3]);
}

static void count_resets(void){
    int k,got;
    fresh();
    printf("case count_resets\n");
    fighting[GUARD_A]=0;
    for(k=0;k<3;k++)(void)summon_friendly_blow(&ents[FOLLOWER],1);   /* three friendly hits */
    fighting[FOLLOWER]=1;foe[FOLLOWER]=STRANGER;join_fights(1);        /* a fight of its own, seen */
    fighting[FOLLOWER]=0;join_fights(1);                               /* ended: the count back to 0 */
    for(k=0,got=1;k<3;k++)got&=summon_friendly_blow(&ents[FOLLOWER],1);
    check(got==1,"after a fight of the follower's has ended, three more hits are friendly again (aisequence.cpp 86-89)");
    check(summon_friendly_blow(&ents[FOLLOWER],1)==0,"and the fourth after it is an attack");
    /* no fight in between: the count stays (it is the actor's, not the hour's) */
    fresh();fighting[GUARD_A]=0;
    for(k=0;k<3;k++)(void)summon_friendly_blow(&ents[FOLLOWER],1);
    for(k=0;k<30;k++)join_fights(1);
    check(summon_friendly_blow(&ents[FOLLOWER],1)==0,"with no fight in between, the fourth hit half a minute later is "
          "an attack");
}

#ifdef HAVE_FOLLOWER_HITS
static void rows(void){
    aw_summon_follower_t kept[AW_SUMMON_FOLLOWERS_KEPT];int k,count,friendly;
    printf("case rows\n");
    memset(kept,0,sizeof(kept));
    friendly=AW_SummonFollowerHit(kept,AW_SUMMON_FOLLOWERS_KEPT,77,4,1,&count);
    check(friendly==1 && count==0 && !kept[0].ref,"a follower in a fight: friendly, not counted, no row (795-796)");
    for(k=0;k<AW_SUMMON_FOLLOWERS_KEPT;k++)
        (void)AW_SummonFollowerHit(kept,AW_SUMMON_FOLLOWERS_KEPT,100+(unsigned long)k,k,0,&count);
    (void)AW_SummonFollowerHit(kept,AW_SUMMON_FOLLOWERS_KEPT,100,0,0,&count);   /* the first one twice */
    check(count==2,"a follower's second hit counts 2 (%d)",count);
    friendly=AW_SummonFollowerHit(kept,AW_SUMMON_FOLLOWERS_KEPT,200,9,0,&count);   /* a ninth: the table is full */
    check(friendly==1 && count==1 && kept[1].ref==200,"a ninth follower takes the row with the fewest hits (row %lu)",
          kept[1].ref);
    check(kept[0].ref==100 && kept[0].hits==2,"the one with more hits keeps its count");
    check(AW_SummonFollowerHit(kept,AW_SUMMON_FOLLOWERS_KEPT,0,0,0,&count)==0,"no reference: no row, an attack");
    AW_SummonFollowerLook(&kept[0],0);
    check(kept[0].ref==100 && kept[0].hits==2,"a look with no fight seen keeps the count");
    AW_SummonFollowerLook(&kept[0],1);AW_SummonFollowerLook(&kept[0],0);
    check(kept[0].ref==0 && kept[0].hits==0,"a fight seen and ended: the count 0, the row free again");
    /* the script host's counts and the status line's figures */
    check(follower_friendly_hits+follower_friendly_turns>0,"the host counted its friendly hits (%lu) and turns (%lu)",
          follower_friendly_hits,follower_friendly_turns);
}
#endif

int main(void){
    sides();
    guard_on_guard();
    guard_on_creature();
    friendly_hits();
    count_resets();
#ifdef HAVE_FOLLOWER_HITS
    rows();
#endif
    printf("passed: %d checks failed\n",failed);
    return failed?1:0;
}
