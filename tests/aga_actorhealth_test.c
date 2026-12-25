/* SPDX-License-Identifier: GPL-3.0-only
 * ACTOR-HEALTH-STATES-74: the one reading of an actor's health and death (engine aw_actorhealth.c) on the real live
 * records (aw_actorstate.c over a table the builder's own writer made, tests/test_actor_health_native.py). The stand-ins
 * below are the engine around it as far as the module sees it: entities with the two fields it reads (aw_ref,
 * aw_source_id) after Quake's own, their classes, the player, the character sheet and the fight slots (aw_combat.c
 * AW_CombatFighter and AW_CombatSlotState: a sheet while an entity fights, 2 for a fight's body).
 *
 * The resident is the real shape of the fault (EVERY-RESIDENT-SAVED-AS-HURT-74, NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74):
 * its record at 63 of 80, its entity's health field 0, as world.qc aw_npc leaves it.
 *
 * Usage: aga_actorhealth_test OUT FILE.awm */
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_character.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"
#include <assert.h>
#include <time.h>

server_t sv;
server_static_t svs;
edict_t *sv_player;
static dprograms_t fake_progs;
dprograms_t *progs=&fake_progs;
static ddef_t defs[2];
ddef_t *pr_fielddefs=defs;
static char strings[512];
char *pr_strings=strings;
aw_character_t aw_character;
unsigned long AW_ActorStateGeneration(void);
/* the records the module made, by whom (aw_actorhealth.c since its fight sheet step): weak, absent before */
void AW_ActorHealthMadeCounts(unsigned long out[2]) __attribute__((weak));
/* a saved death laid down again (aw_actorhealth.c since MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76): weak, absent before */
int AW_ActorSavedDeath(struct edict_s *e) __attribute__((weak));

#define ENTS 18
static struct {edict_t e;float fields[4];} store[ENTS];
static client_t client;
static aw_fighter_t sheets[ENTS];
static int states[ENTS];          /* 0 not fighting, 1 fighting, 2 a fight's body */
static unsigned long changed_calls;
static FILE *out;

int NUM_FOR_EDICT(edict_t *e){return (int)(((char *)e-(char *)store)/(long)sizeof(store[0]));}
ddef_t *ED_FindField(char *name){return !strcmp(name,"aw_ref")?&defs[0]:!strcmp(name,"aw_source_id")?&defs[1]:NULL;}
const aw_fighter_t *AW_CombatFighter(edict_t *e){int n=NUM_FOR_EDICT(e);return states[n]?&sheets[n]:NULL;}
int AW_CombatSlotState(edict_t *e,float *health){
    int n=NUM_FOR_EDICT(e);
    if(states[n] && health)*health=sheets[n].health;
    return states[n];
}
void AW_MwvmStateChanged(void){changed_calls++;}

static int string_at;
static string_t str(const char *s){int at=string_at;strcpy(strings+at,s);string_at+=(int)strlen(s)+1;return at;}
static edict_t *ent(int n,const char *classname,float ref,const char *id){
    edict_t *e=&store[n].e;
    memset(&store[n],0,sizeof(store[n]));
    e->v.classname=classname?str(classname):0;
    store[n].fields[0]=ref;
    if(id)((eval_t *)&store[n].fields[1])->string=str(id);
    return e;
}
static unsigned char *file;static long size;
static int rd(void *c,uint32_t off,void *o,uint32_t n){(void)c;if(off+n>(uint32_t)size)return 1;memcpy(o,file+off,n);return 0;}
static void vitals_line(const char *what,edict_t *e){
    aw_vitals_t v;int is=AW_ActorVitals(e,&v);
    fprintf(out,"%s vitals %d source %d health %.0f of %.0f magicka %.0f of %.0f fatigue %.0f of %.0f dead %d | isdead %d "
            "alive %d hurt %d health %.0f\n",what,is,v.source,v.current[0],v.maximum[0],v.current[1],v.maximum[1],
            v.current[2],v.maximum[2],v.dead,AW_ActorIsDead(e),AW_ActorIsAlive(e),AW_ActorHurt(e),AW_ActorHealth(e));
}
static void counts_line(const char *what){
    unsigned long c[5];AW_ActorHealthCounts(c);
    fprintf(out,"%s reads %lu hits %lu searches %lu made %lu notable %lu\n",what,c[0],c[1],c[2],c[3],c[4]);
}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}

/* THE OBSERVER EFFECT: the script host's actor opcode as the engine has it (aw_mwhost.c host_actor and the sheet copies
 * it calls, cut out of it by tests/test_actor_health_native.py), on a resident in a fight. Before v0.0.74 it wrote the
 * fight's sheet into the record before every read, and a fallen sheet killed the record: a script's GetHealth during a
 * fight was a sync of its own. The stand-ins: the opcode's actor (its record and entity), no actor AI effects, and the
 * hooks a change calls (the death, the player's store, the disposition), which a read never reaches. */
#include "aw_mwvm.h"
static unsigned long actor_calls,actor_misses,actor_reads_made;
static int dagoth_ur_1=-2;
static aw_actor_t *observed;
static int observed_row;
static edict_t *observed_e;
static int far_row[2];static edict_t *far_e[2];   /* DAGOTH-UR-HEALTH-RULE-TEST-75: NULL while he is not loaded */
static aw_actor_t *actor_of(int instance,int target,edict_t **edict){
    (void)instance;
    if(target==11){*edict=NULL;return AW_ActorGet(1241,observed_row,1);}   /* an actor not loaded, with no record */
    if(target==12 || target==13){
        *edict=far_e[target-12];return AW_ActorGet((uint32_t)(1260+target-12),far_row[target-12],1);
    }
    *edict=observed_e;return observed;
}
static int ai_effects_of(const aw_actor_t *a,int mod[2]){(void)a;mod[0]=mod[1]=0;return 0;}
static void disposition_keep(aw_actor_t *a){(void)a;}
/* GetDisposition's derived value (aw_mwhost.c disposition_derived, MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68; its own
 * test is tests/test_person_standing_native.py): the record's own here, no read of this fixture asks it */
static int disposition_derived(const aw_actor_t *a){return a?(int)AW_ActorStat(a,AWA_DISPOSITION):0;}
static void script_death(aw_actor_t *a,edict_t *e,int was_dead,float before){(void)a;(void)e;(void)was_dead;(void)before;}
static void player_store(const aw_actor_t *a){(void)a;}
/* the player's damage kept apart (aw_mwhost.c, PLAYER-FORTIFY-END-AS-DAMAGE-61; tests/test_magic_stat_end_native.py) */
static void player_damage_set(const aw_actor_t *a,int stat){(void)a;(void)stat;}
int AW_CombatAiSetting(int base,int mod,int capped){(void)capped;return base+mod;}
/* the loaded actor's greeting distance (aw_glut.c AW_GlutHelloSet, MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68): counted */
static int hello_sets,hello_last=-1;static edict_t *hello_on;
int AW_GlutHelloSet(edict_t *e,int hello);
int AW_GlutHelloSet(edict_t *e,int hello){hello_sets++;hello_last=hello;hello_on=e;return 1;}
/* a save's load under way (aw_save.c AW_SaveLoadPending: its places spawn before its records are in) */
static int load_pending;
int AW_SaveLoadPending(void);
int AW_SaveLoadPending(void){return load_pending;}
#define field_ref(e) field_of((e),0)
#include "host_actor_slice.c"
static aw_mwcell_t opcode(int verb,int stat,float value){aw_mwcell_t v;v.f=value;return host_actor(0,10,verb,stat,v);}
static void observer(int row){
    edict_t *e=ent(10,"aw_npc",1240,"fixed_npc");aw_actor_t was;aw_mwcell_t h,m,fa,r,d;aw_actor_t *a;
    a=observed=AW_ActorGet(1240,row,1);observed_e=e;observed_row=row;
    /* its record: 63 of 94, magicka 40, fatigue 150 of 208; its fight's sheet: 50 of 94, magicka 33, fatigue 120 */
    a->dyn_base[0]=94;a->dyn_cur[0]=63;a->dyn_cur[1]=40;a->dyn_base[2]=208;a->dyn_cur[2]=150;
    memset(&sheets[10],0,sizeof(sheets[10]));
    sheets[10].health=50;sheets[10].health_max=94;sheets[10].magicka=33;sheets[10].fatigue=120;sheets[10].fatigue_max=208;
    states[10]=1;
    was=*a;
    h=opcode(AWV_GET,AWA_HEALTH,0);m=opcode(AWV_GET,AWA_MAGICKA,0);fa=opcode(AWV_GET,AWA_FATIGUE,0);
    r=opcode(AWV_RATIO,AWA_HEALTH,0);d=opcode(AWV_GET,AWA_DEAD,0);
    fprintf(out,"observer read health %.1f magicka %.1f fatigue %.1f ratio %.3f dead %d | record same %d health %.1f "
            "magicka %.1f fatigue %.1f\n",h.f,m.f,fa.f,r.f,(int)d.i,!memcmp(&was,a,sizeof(was)),a->dyn_cur[0],a->dyn_cur[1],
            a->dyn_cur[2]);
    /* its sheet fallen (the slot's body): the reads say dead; the record is not killed by a read */
    sheets[10].dead=1;sheets[10].health=0;states[10]=2;was=*a;
    d=opcode(AWV_GET,AWA_DEAD,0);h=opcode(AWV_GET,AWA_HEALTH,0);
    fprintf(out,"observer fallen dead %d health %.1f | record same %d dead %d health %.1f\n",(int)d.i,h.f,
            !memcmp(&was,a,sizeof(was)),(a->flags&AWL_DEAD)!=0,a->dyn_cur[0]);
    /* a change (SetHealth 70): the fight's values onto the record, the change, then back onto the sheet */
    sheets[10].dead=0;sheets[10].health=50;states[10]=1;
    opcode(AWV_SET,AWA_HEALTH,70);
    fprintf(out,"observer set health record %.1f of %.1f sheet %.1f of %.1f magicka record %.1f fatigue record %.1f\n",
            a->dyn_cur[0],a->dyn_base[0],sheets[10].health,sheets[10].health_max,a->dyn_cur[1],a->dyn_cur[2]);
    states[10]=0;
    /* a read of an actor that has no record: the script host makes it from its base (counted: dbg actorstate counts) */
    {unsigned long was_made=actor_reads_made;int had=AW_ActorGet(1241,AW_ACTOR_NONE,0)!=NULL;aw_mwcell_t zero;
     zero.i=0;h=host_actor(0,11,AWV_GET,AWA_HEALTH,zero);
     fprintf(out,"observer unmade had %d health %.1f made %d reads-made %lu\n",had,h.f,
             AW_ActorGet(1241,AW_ACTOR_NONE,0)!=NULL,actor_reads_made-was_made);}
    fprintf(out,"observer calls %lu misses %lu\n",actor_calls,actor_misses);
}

/* DAGOTH-UR-HEALTH-RULE-TEST-75: each of the seven ash vampires' deaths takes 50 health, 50 fatigue, 250 magicka and 5
 * Strength, Willpower and Speed from dagoth_ur_1 (the original's ashvampire script), wherever he is. Seven deaths while
 * he is not loaded leave his 300 health, his magicka and his fatigue (OpenMW statsextensions.cpp OpModDynamic), and his
 * three attributes 35 lower, as OpenMW's OpModAttribute has no such exception. One more while he is loaded lands whole.
 * OTHER, a creature with the same values and another id, is the control: the rule is his alone, and what lands on OTHER
 * is what would land on him without it. */
static void ash_vampire(int target){
    static const struct {int stat;float value;} change[6]={{AWA_HEALTH,-50},{AWA_FATIGUE,-50},{AWA_MAGICKA,-250},
        {AWA_ATTRIBUTE+0,-5},{AWA_ATTRIBUTE+2,-5},{AWA_ATTRIBUTE+4,-5}};
    aw_mwcell_t v;int i;
    for(i=0;i<6;i++){v.f=change[i].value;host_actor(0,target,AWV_MOD,change[i].stat,v);}
}
static void far_line(const char *what,int target){
    aw_actor_t *a=AW_ActorGet((uint32_t)(1260+target-12),far_row[target-12],1);
    fprintf(out,"%s health %.0f of %.0f magicka %.0f of %.0f fatigue %.0f of %.0f strength %.0f willpower %.0f speed "
            "%.0f dead %d\n",what,a->dyn_cur[0],a->dyn_base[0],a->dyn_cur[1],a->dyn_base[1],a->dyn_cur[2],
            a->dyn_base[2],AW_ActorStat(a,AWA_ATTRIBUTE+0),AW_ActorStat(a,AWA_ATTRIBUTE+2),
            AW_ActorStat(a,AWA_ATTRIBUTE+4),(a->flags&AWL_DEAD)!=0);
}
static void far_changes(void){
    int i,t;aw_mwcell_t v;
    far_row[0]=AW_ActorFind("dagoth_ur_1");far_row[1]=AW_ActorFind("other_ur");
    fprintf(out,"far rows %d %d\n",far_row[0]>=0,far_row[1]>=0);
    far_line("far ur placed",12);far_line("far other placed",13);
    for(t=12;t<14;t++)for(i=0;i<7;i++)ash_vampire(t);           /* seven deaths, neither of them loaded */
    far_line("far ur after-seven",12);far_line("far other after-seven",13);
    far_e[0]=ent(14,"aw_creature",1260,"dagoth_ur_1");         /* the player reaches him: his edict is there */
    vitals_line("far ur met",far_e[0]);
    ash_vampire(12);far_line("far ur loaded-one-more",12);     /* a change while he is loaded lands */
    far_e[0]=NULL;v.f=120;host_actor(0,12,AWV_SET,AWA_HEALTH,v); /* SetHealth from afar: OpenMW has no exception */
    far_line("far ur set",12);
}

/* MAGIC-STAT-EFFECTS-IN-RULES-72: a fighter's sheet takes its record's MODIFIED attributes and skills each time the
 * record goes onto it (AW_ActorRecordToSheet: the fight's start, a landing, an effect's step and end), as OpenMW's
 * combat reads getModified. The sheet as the fight's start makes it holds the base (every attribute 40, Long Blade 30);
 * then a Fortify Strength of 50, a Drain Agility of 20 and a Fortify Long Blade of 25 on the record, and the copy. A
 * Drain past the base reads 0. A creature's sheet keeps its own skills. Before v0.0.76 the copy took health, magicka
 * and fatigue only: the sheet kept 40, 40 and 30. */
static void sheet_stats(int row){
    aw_actor_t *a=AW_ActorGet(1270,row,1);aw_fighter_t f;int i;
    for(i=0;i<8;i++){a->attr_base[i]=40;a->attr_mod[i]=0;}
    for(i=0;i<27;i++){a->skill_base[i]=30;a->skill_mod[i]=0;}
    a->kind=0;
    memset(&f,0,sizeof(f));
    for(i=0;i<8;i++)f.attributes[i]=40;
    for(i=0;i<27;i++)f.skills[i]=30;
    a->attr_mod[0]+=50;a->attr_mod[3]-=20;a->skill_mod[5]+=25;a->attr_mod[4]-=60;
    AW_ActorRecordToSheet(a,&f);
    fprintf(out,"sheet npc strength %d agility %d speed %d longblade %d luck %d\n",f.attributes[0],f.attributes[3],
            f.attributes[4],f.skills[5],f.attributes[7]);
    memset(&f,0,sizeof(f));f.creature=1;
    for(i=0;i<27;i++)f.skills[i]=60;
    AW_ActorRecordToSheet(a,&f);
    fprintf(out,"sheet creature strength %d longblade %d\n",f.attributes[0],f.skills[5]);
}

/* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: a SetHello or ModHello that changes the value reaches the loaded actor's greeting
 * distance at once (host_actor -> aw_glut.c AW_GlutHelloSet), once per change: the original's CharGenClassNPC (the
 * Census and Excise Office's clerk) sets Hello 30 every frame once the captain is done. An actor not loaded keeps its
 * record only (its spawn takes it, aw_mwhost.c spawn_hello). Before v0.0.76 nothing but GetHello read the value. */
static void live_hello(int row){
    aw_mwcell_t v;int i,was;aw_actor_t *a;
    observed_e=&store[10].e;observed_row=row;states[10]=0;          /* the observer's resident (ref 1240), loaded */
    a=observed=AW_ActorGet(1240,row,1);a->hello=0;hello_sets=0;
    for(i=0;i<3;i++){v.i=30;host_actor(0,10,AWV_SET,AWA_HELLO,v);}
    fprintf(out,"hello set %d sets %d last %d on-it %d\n",(int)a->hello,hello_sets,hello_last,hello_on==observed_e);
    v.i=-10;host_actor(0,10,AWV_MOD,AWA_HELLO,v);
    fprintf(out,"hello mod %d sets %d last %d\n",(int)a->hello,hello_sets,hello_last);
    v.i=0;host_actor(0,10,AWV_SET,AWA_HELLO,v);
    fprintf(out,"hello zero %d sets %d last %d\n",(int)a->hello,hello_sets,hello_last);
    v.i=40;host_actor(0,10,AWV_SET,AWA_FIGHT,v);    /* another setting: no greeting change */
    fprintf(out,"hello fight sets %d\n",hello_sets);
    was=hello_sets;v.i=50;host_actor(0,11,AWV_SET,AWA_HELLO,v);
    fprintf(out,"hello unloaded %d sets %d\n",(int)AW_ActorGet(1241,AW_ACTOR_NONE,0)->hello,hello_sets-was);
}
/* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: the Flee a script left on the record is the one the fight weighs (OpenMW 0.53
 * aicombataction.cpp vanillaRateFlee 463: the actor's Flee now). The sheet a fight starts from carries the game data's
 * Flee (combat/actors.txt: 30 here); the fight's start (AW_ActorSheetLoad) and a SetFlee or ModFlee during the fight
 * (host_actor's to_fighter) put the record's on it. At whole health a Flee of 30 rates 0 and he fights, 100 rates 100
 * and he flees (aw_combat_rules.c AW_CombatFleeRating; tests/aga_combat_rules_test.c, Mevil at 400 units). Before
 * v0.0.76 the sheet kept 30 whatever the script set. */
static void live_flee(int row){
    aw_mwcell_t v;int i,loaded;aw_actor_t *a;aw_fighter_t start;
    observed_e=&store[10].e;observed_row=row;
    a=observed=AW_ActorGet(1240,row,1);
    for(i=0;i<8;i++)a->attr_base[i]=40;
    a->flee=30;AW_ActorSetStat(a,AWA_FLEE,100);                       /* SetFlee 100 before the fight */
    memset(&start,0,sizeof(start));start.flee=30;start.health=start.health_max=94;
    loaded=AW_ActorSheetLoad(observed_e,&start);
    fprintf(out,"flee start load %d sheet %d\n",loaded,start.flee);
    AW_ActorSetStat(a,AWA_FLEE,30);
    memset(&sheets[10],0,sizeof(sheets[10]));sheets[10].health=sheets[10].health_max=94;sheets[10].flee=30;states[10]=1;
    v.i=100;host_actor(0,10,AWV_SET,AWA_FLEE,v);                    /* SetFlee 100 during it */
    fprintf(out,"flee set record %d sheet %d\n",a->flee,sheets[10].flee);
    v.i=30;host_actor(0,10,AWV_SET,AWA_FLEE,v);v.i=20;host_actor(0,10,AWV_MOD,AWA_FLEE,v);   /* ModFlee 20 on 30 */
    fprintf(out,"flee mod record %d sheet %d\n",a->flee,sheets[10].flee);
    states[10]=0;
}
/* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68: the Hello a save brings back (the record keeps it, 16 bits since v4:
 * ACTOR-HELLO-CLAMPED-61). A place spawned while the save loads takes none (the pool still holds the game before it:
 * aw_mwhost.c spawn_hello -1, the game data's distance), and once the save's records are in each loaded actor takes its
 * own (aw_save.c AW_SaveSpawn -> loaded_hello); a spawn outside a load takes the record's at once. An untouched record
 * (its placement's distance is the game data's) and the player bring none. */
static void live_hello_load(int row){
    aw_mwcell_t v;edict_t *plain=&store[15].e;
    observed_e=&store[10].e;observed_row=row;states[10]=0;
    observed=AW_ActorGet(1240,row,1);
    v.i=30;host_actor(0,10,AWV_SET,AWA_HELLO,v);
    load_pending=1;fprintf(out,"hello spawn loading %d\n",spawn_hello(observed_e));
    load_pending=0;fprintf(out,"hello spawned %d\n",spawn_hello(observed_e));
    hello_sets=0;hello_last=-1;hello_on=NULL;loaded_hello(observed_e);
    fprintf(out,"hello loaded sets %d last %d on-it %d\n",hello_sets,hello_last,hello_on==observed_e);
    store[15].fields[0]=1290;AW_ActorGet(1290,row,1);                  /* a placed resident no script touched */
    hello_sets=0;loaded_hello(plain);
    fprintf(out,"hello untouched %d sets %d\n",spawn_hello(plain),hello_sets);
    fprintf(out,"hello player %d\n",spawn_hello(sv_player));
}

/* G: a save and its load through the engine's own writer and reader of the actor records (aw_mwhost.c
 * actor_records_export: AW_ActorStateRecordsCopy, and the actor block AW_ActorStateExportCounts; the load's
 * AW_ActorStateImport, then script_import's AW_ActorStateImportRecords): a hurt resident, one killed by the record's
 * own kill (AW_ActorKill), and one never touched, each read through the one reading on its entity (health field 0)
 * before the save, in the new game the load starts from (the pool emptied), and after the load. */
static void *save_alloc(unsigned long bytes){return malloc(bytes);}
static void save_line(const char *what,edict_t *hurt,edict_t *killed,edict_t *untouched){
    fprintf(out,"save %s hurt dead %d hurt %d health %.0f | killed dead %d health %.0f | untouched dead %d hurt %d made %d\n",
            what,AW_ActorIsDead(hurt),AW_ActorHurt(hurt),AW_ActorHealth(hurt),AW_ActorIsDead(killed),
            AW_ActorHealth(killed),AW_ActorIsDead(untouched),AW_ActorHurt(untouched),
            AW_ActorGet(1252,AW_ACTOR_NONE,0)!=NULL);
}
static void save_load(int row){
    edict_t *hurt=ent(11,"aw_npc",1250,"fixed_npc"),*killed=ent(12,"aw_npc",1251,"fixed_npc"),
            *untouched=ent(13,"aw_npc",1252,"fixed_npc");
    aw_actor_t *h=AW_ActorGet(1250,row,1),*k=AW_ActorGet(1251,row,1);unsigned char *records,counts[16384];
    int bytes=0,n,copied,imported,imported_records;
    h->dyn_base[0]=80;h->dyn_cur[0]=63;h->dyn_cur[1]=12;h->dyn_cur[2]=90;AW_ActorMarkChanged(h);   /* hurt: 63 of 80 */
    AW_ActorKill(k);                                                                              /* the record's kill */
    save_line("before",hurt,killed,untouched);
    copied=AW_ActorStateRecordsCopy(save_alloc,1UL<<22,&records,&bytes);
    n=AW_ActorStateExportCounts(counts,sizeof(counts));
    AW_ActorStateImport(NULL,0);                                    /* a new game: no record */
    save_line("new-game",hurt,killed,untouched);
    imported=AW_ActorStateImport(counts,n);imported_records=AW_ActorStateImportRecords(records,bytes);
    fprintf(out,"save written %d records %d counts %d | read %d %d\n",copied,bytes>0,n>0,imported,imported_records);
    save_line("loaded",hurt,killed,untouched);
    h=AW_ActorGet(1250,AW_ACTOR_NONE,0);k=AW_ActorGet(1251,AW_ACTOR_NONE,0);
    fprintf(out,"save records hurt %.0f of %.0f magicka %.0f fatigue %.0f changed %d | killed %.0f dead %d died %d\n",
            h?h->dyn_cur[0]:-1,h?h->dyn_base[0]:-1,h?h->dyn_cur[1]:-1,h?h->dyn_cur[2]:-1,h && (h->flags&AWL_CHANGED),
            k?k->dyn_cur[0]:-1,k && (k->flags&AWL_DEAD),k && (k->flags&AWL_DIED));
    free(records);
}

/* O (MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76): OnDeath across a death now, a cell's reload, a save's load of the same game
 * data and one of other game data (whose actor records and dead counts are left out, aw_save.c), and a joining cell.
 * The original's rule as OpenMW 0.51 keeps it: the died mark is set only when a death happens (actors.cpp killDeadActors
 * 1838-1841, character.cpp kill 2825-2828), read and cleared by OnDeath (statsextensions.cpp OpOnDeath 1104-1123), and
 * saved with the actor (creaturestats.cpp writeState 517-519, readState 576-578): a body loaded dead never reads 1 again,
 * a mark saved unread reads 1 once. The run's fault: Dagoth Gares (ref 470765, his script CorprusOnPC gives Corprus, a
 * message box and a journal entry on OnDeath 1, with no guard of its own), killed and his OnDeath read, then a save of
 * the v0.0.75-dev2 game loaded on the v0.0.76-dev3 image: his record left out, his body laid down again, and the box up.
 * Two actor ids: GARES (ref 1280) and JOINED (1282) of the NPC row, UNREAD (1281) of the creature row. */
static unsigned long killed_reports,died_reports;
static void killed_report(const aw_actor_t *a){(void)a;killed_reports++;}   /* the host's: soul trap, essential box */
static void died_report(const aw_actor_t *a){(void)a;died_reports++;}       /* dbg events' death line */
/* a death now, as a fight's (aw_combat.c actor_died): the fallen sheet stored on its record */
static void fight_death(edict_t *e){
    int n=NUM_FOR_EDICT(e);aw_fighter_t *s=&sheets[n];
    memset(s,0,sizeof(*s));AW_ActorSheetLoad(e,s);s->dead=1;s->health=0;states[n]=2;
    AW_ActorSheetStore(e,s);states[n]=0;
}
/* a saved death's body laid down again, as aw_combat.c AW_CombatLayCorpse does it (a load's change list, a room's or a
 * joining cell's body, aw_actors.c ApplyLoaded and the join): its hook aw_combat_saved_death, bound by aw_mwhost.c to
 * AW_ActorSavedDeath (the engine before has none), then the body's slot (AW_CombatTestEngage(t,1): the sheet loaded from
 * the record, a dead record giving only a body's slot), whose actor_died stores the fallen sheet on the record
 * (AW_ActorSheetStore, since e249b9e1b7). The order in the engine: tests/test_actor_health_native.py
 * SavedDeathWiringTests. */
static void lay_body(edict_t *e){
    int n=NUM_FOR_EDICT(e);aw_fighter_t *s=&sheets[n];
    if(AW_ActorSavedDeath)AW_ActorSavedDeath(e);
    memset(s,0,sizeof(*s));AW_ActorSheetLoad(e,s);s->dead=1;s->health=0;states[n]=2;
    AW_ActorSheetStore(e,s);states[n]=0;
}
/* OnDeath as a script reads it: the actor opcode (host_actor) on the actor's record */
static int ondeath(edict_t *e,uint32_t ref,int row){
    observed=AW_ActorGet(ref,row,1);observed_e=e;observed_row=row;
    return (int)opcode(AWV_GET,AWA_ONDEATH,0).i;
}
static int flag_of(uint32_t ref,int flag){aw_actor_t *x=AW_ActorGet(ref,AW_ACTOR_NONE,0);return x && (x->flags&flag);}
/* a save (aw_mwhost.c actor_records_export) and its load of the same game data (script_import) */
static void save_and_load(void){
    unsigned char *records,counts[16384];int bytes=0,n;
    AW_ActorStateRecordsCopy(save_alloc,1UL<<22,&records,&bytes);n=AW_ActorStateExportCounts(counts,sizeof(counts));
    AW_ActorStateImport(NULL,0);AW_ActorStateImport(counts,n);AW_ActorStateImportRecords(records,bytes);
    free(records);
}
static void ondeath_load(int row){
    int rat=AW_ActorFind("test_rat"),a,b,died;
    edict_t *gares=ent(15,"aw_npc",1280,"fixed_npc"),*unread=ent(16,"aw_creature",1281,"test_rat"),
            *joined=ent(17,"aw_npc",1282,"fixed_npc");
    AW_ActorStateImport(NULL,0);                                   /* a new game: no record, no dead count */
    aw_actor_killed=killed_report;aw_actor_died=died_report;
    /* a death now: OnDeath 1 once */
    fight_death(gares);a=ondeath(gares,1280,row);b=ondeath(gares,1280,row);
    fprintf(out,"ondeath now first %d second %d dead %d count %d reports %lu %lu\n",a,b,flag_of(1280,AWL_DEAD),
            AW_ActorDeadCount(row),killed_reports,died_reports);
    /* his cell loaded again in the same game: his body laid down again */
    lay_body(gares);
    fprintf(out,"ondeath reload read %d dead %d count %d reports %lu %lu\n",ondeath(gares,1280,row),flag_of(1280,AWL_DEAD),
            AW_ActorDeadCount(row),killed_reports,died_reports);
    /* two more deaths now: JOINED's OnDeath read, UNREAD's not */
    fight_death(joined);(void)ondeath(joined,1282,row);fight_death(unread);
    fprintf(out,"ondeath before-save npc %d creature %d reports %lu %lu\n",AW_ActorDeadCount(row),AW_ActorDeadCount(rat),
            killed_reports,died_reports);
    /* a save and its load of the same game data: the loaded cell's bodies laid down again */
    save_and_load();lay_body(gares);lay_body(unread);
    a=ondeath(unread,1281,rat);b=ondeath(unread,1281,rat);
    fprintf(out,"ondeath same-build gares %d dead %d | unread first %d second %d dead %d | npc %d creature %d reports %lu %lu\n",
            ondeath(gares,1280,row),flag_of(1280,AWL_DEAD),a,b,flag_of(1281,AWL_DEAD),AW_ActorDeadCount(row),
            AW_ActorDeadCount(rat),killed_reports,died_reports);
    /* the save loaded on another build (other game data: aw_save.c leaves its actor records and dead counts out) */
    AW_ActorStateImport(NULL,0);
    fprintf(out,"ondeath left-out records %d %d %d npc %d creature %d\n",AW_ActorGet(1280,AW_ACTOR_NONE,0)!=NULL,
            AW_ActorGet(1281,AW_ACTOR_NONE,0)!=NULL,AW_ActorGet(1282,AW_ACTOR_NONE,0)!=NULL,AW_ActorDeadCount(row),
            AW_ActorDeadCount(rat));
    lay_body(gares);lay_body(unread);                              /* the loaded cell's bodies, from the change list */
    died=flag_of(1280,AWL_DIED)!=0;a=ondeath(gares,1280,row);b=ondeath(gares,1280,row);
    fprintf(out,"ondeath other-build gares mark %d first %d second %d dead %d | creature %d dead %d | npc %d creature %d "
            "reports %lu %lu\n",died,a,b,flag_of(1280,AWL_DEAD),ondeath(unread,1281,rat),flag_of(1281,AWL_DEAD),
            AW_ActorDeadCount(row),AW_ActorDeadCount(rat),killed_reports,died_reports);
    /* a cell that joins later, with JOINED's body; and that cell loaded again */
    lay_body(joined);
    fprintf(out,"ondeath join read %d dead %d | npc %d creature %d reports %lu %lu\n",ondeath(joined,1282,row),
            flag_of(1282,AWL_DEAD),AW_ActorDeadCount(row),AW_ActorDeadCount(rat),killed_reports,died_reports);
    lay_body(joined);
    fprintf(out,"ondeath join-again read %d dead %d | npc %d creature %d reports %lu %lu\n",ondeath(joined,1282,row),
            flag_of(1282,AWL_DEAD),AW_ActorDeadCount(row),AW_ActorDeadCount(rat),killed_reports,died_reports);
    /* the game saved again and loaded (the same game data): the deaths are the records', dead, no mark */
    save_and_load();
    fprintf(out,"ondeath kept gares dead %d died %d | joined dead %d died %d | creature dead %d died %d | npc %d creature %d\n",
            flag_of(1280,AWL_DEAD),flag_of(1280,AWL_DIED),flag_of(1282,AWL_DEAD),flag_of(1282,AWL_DIED),
            flag_of(1281,AWL_DEAD),flag_of(1281,AWL_DIED),AW_ActorDeadCount(row),AW_ActorDeadCount(rat));
    lay_body(gares);lay_body(unread);lay_body(joined);
    fprintf(out,"ondeath kept-laid gares %d joined %d creature %d | npc %d creature %d reports %lu %lu\n",
            ondeath(gares,1280,row),ondeath(joined,1282,row),ondeath(unread,1281,rat),AW_ActorDeadCount(row),
            AW_ActorDeadCount(rat),killed_reports,died_reports);
    aw_actor_killed=NULL;aw_actor_died=NULL;
}

int main(int argc,char **argv){
    FILE *f;aw_actorstate_io_t io={rd,NULL};int row,i,k;aw_actor_t *a;
    edict_t *player,*resident,*fresh,*body,*role,*thing,*fighter;
    if(argc<3)return 2;
    if(!(out=fopen(argv[1],"w")))return 2;
    defs[0].ofs=(unsigned short)(sizeof(entvars_t)/4);defs[1].ofs=(unsigned short)(sizeof(entvars_t)/4+1);
    string_at=1;
    player=ent(1,"player",0,NULL);resident=ent(2,"aw_npc",1234,"fixed_npc");fresh=ent(3,"aw_npc",1235,"fixed_npc");
    body=ent(4,"aw_corpse",1236,"fixed_npc");role=ent(5,"aw_npc",0,NULL);thing=ent(6,"info_notnull",0,NULL);
    fighter=ent(7,"aw_creature",1237,"test_rat");
    sv_player=player;svs.clients=&client;svs.maxclients=1;client.edict=player;
    aw_character.valid=1;aw_character.maximum[0]=90;aw_character.maximum[1]=40;aw_character.maximum[2]=200;
    aw_character.current[1]=30;aw_character.current[2]=150;

    /* no actor table yet: the player by his entity, an actor alive with no values */
    player->v.health=50;
    vitals_line("notable player",player);vitals_line("notable resident",resident);
    counts_line("notable");

    f=fopen(argv[2],"rb");fseek(f,0,SEEK_END);size=ftell(f);fseek(f,0,SEEK_SET);file=malloc((size_t)size);
    if(fread(file,1,(size_t)size,f)!=(size_t)size)return 2;
    fclose(f);
    assert(AW_ActorStateOpen(file,(uint32_t)size,&io));
    row=AW_ActorFind("fixed_npc");
    a=AW_ActorGet(1234,row,1);a->dyn_base[0]=80;a->dyn_cur[0]=63;   /* the resident: 63 of 80, its entity's health 0 */
    resident->v.health=0;

    vitals_line("player",player);
    player->v.health=0;vitals_line("player-dead",player);player->v.health=50;
    vitals_line("resident",resident);
    /* an actor never touched: alive, not hurt, no record made by those; its values make its record (the base's) */
    fprintf(out,"fresh before %d isdead %d hurt %d after %d\n",AW_ActorGet(1235,AW_ACTOR_NONE,0)!=NULL,
            AW_ActorIsDead(fresh),AW_ActorHurt(fresh),AW_ActorGet(1235,AW_ACTOR_NONE,0)!=NULL);
    vitals_line("fresh",fresh);
    fprintf(out,"fresh made %d\n",AW_ActorGet(1235,AW_ACTOR_NONE,0)!=NULL);
    if(AW_ActorHealthMadeCounts){unsigned long m[2];AW_ActorHealthMadeCounts(m);
                                 fprintf(out,"made by a read %lu by a fight %lu\n",m[0],m[1]);}
    vitals_line("body",body);vitals_line("role",role);vitals_line("thing",thing);
    /* while it fights: its sheet, the newer copy (the record keeps 63 until written back) */
    sheets[2].health=20;sheets[2].health_max=80;sheets[2].fatigue=100;sheets[2].fatigue_max=180;sheets[2].magicka=7;
    states[2]=1;vitals_line("resident-fighting",resident);
    states[2]=2;sheets[2].dead=1;sheets[2].health=0;vitals_line("resident-fallen",resident);
    states[2]=0;sheets[2].dead=0;vitals_line("resident-released",resident);
    /* a record under 1 health not yet marked dead (the original's isDead: health below 1): dead out of a fight; while it
     * fights its sheet holds the newer health */
    {aw_actor_t *x=AW_ActorGet(1235,AW_ACTOR_NONE,0);float was=x->dyn_cur[0];
     x->dyn_cur[0]=0.5f;vitals_line("fresh-under1",fresh);
     sheets[3].health=12;sheets[3].health_max=50;states[3]=1;vitals_line("fresh-under1-fighting",fresh);
     states[3]=0;x->dyn_cur[0]=was;}
    /* its record's death, with no fight: a script's kill, a body whose slot went (F3) */
    AW_ActorKill(a);vitals_line("resident-killed",resident);
    /* a fighter without a record (no table row for its id: arena-like) and the role in a fight */
    sheets[5].health=33;sheets[5].health_max=40;states[5]=1;vitals_line("role-fighting",role);states[5]=0;
    sheets[7].health=4;sheets[7].health_max=8;states[7]=1;vitals_line("creature-fighting",fighter);states[7]=0;

    /* the table: one search per entity and record, then hits; a record made elsewhere moves the generation, and an
     * entity found without one is searched once more */
    counts_line("before");
    for(i=0;i<1000;i++)AW_ActorIsDead(resident);
    counts_line("resident x1000");
    for(i=0;i<1000;i++)AW_ActorIsDead(body);           /* a body placed dead: no record read at all */
    {aw_actor_t *g;edict_t *none=ent(8,"aw_npc",4321,"fixed_npc");unsigned long g0;
     for(i=0;i<1000;i++)AW_ActorIsDead(none);
     counts_line("none x1000");
     g0=AW_ActorStateGeneration();g=AW_ActorGet(999,row,1);(void)g;
     for(i=0;i<1000;i++)AW_ActorIsDead(none);
     counts_line("none after a record made");
     fprintf(out,"generation moved %d\n",AW_ActorStateGeneration()!=g0);
     /* the entity given to another actor (its reference changed): searched again, then found */
     store[8].fields[0]=1234;fprintf(out,"reused isdead %d\n",AW_ActorIsDead(none));
     counts_line("reused");}
    /* the pool emptied (a loaded game of another build): no record, alive again, the stale index refused */
    AW_ActorStateDropAll();vitals_line("dropped",resident);

    /* the cost: 1,000 changed records (kept, so the pool grows to hold them all), two residents' records last; reading
     * the two in turn, as a frame reads one actor after another: the old reading (the script host's AW_ActorGet by
     * reference, a scan past the pool's last hit) against the table's */
    for(k=0;k<1000;k++)AW_ActorMarkChanged(AW_ActorGet((uint32_t)(20000+k),row,1));
    AW_ActorMarkChanged(AW_ActorGet(1234,row,1));AW_ActorMarkChanged(AW_ActorGet(1238,row,1));
    {edict_t *other=ent(9,"aw_npc",1238,"fixed_npc");double t0,t1,t2;volatile int sink=0;int n=200000;
     unsigned long c0[5],c1[5];
     AW_ActorIsDead(resident);AW_ActorIsDead(other);AW_ActorHealthCounts(c0);
     t0=now();for(i=0;i<n;i++){aw_actor_t *x=AW_ActorGet(i&1?1238:1234,AW_ACTOR_NONE,0);sink+=x && (x->flags&AWL_DEAD);}
     t1=now();for(i=0;i<n;i++)sink+=AW_ActorIsDead(i&1?other:resident);
     t2=now();AW_ActorHealthCounts(c1);
     fprintf(out,"cost records %d searches %lu hits %lu of %d | old %.0f ns new %.0f ns per read\n",AW_ActorRecordSlots(),
             c1[2]-c0[2],c1[1]-c0[1],n,(t1-t0)*1e9/n,(t2-t1)*1e9/n);
     (void)sink;}
    counts_line("end");
    observer(row);
    save_load(row);
    far_changes();
    sheet_stats(row);
    live_hello(row);
    live_flee(row);
    live_hello_load(row);
    ondeath_load(row);
    fprintf(out,"done\n");
    fclose(out);
    AW_ActorStateClose();free(file);
    return 0;
}
