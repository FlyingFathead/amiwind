/* SPDX-License-Identifier: GPL-2.0-or-later
 * ACTOR-HEALTH-STATES-74: an actor's fight sheet and its record, through the real combat layer.
 *
 * Built by tests/test_fight_sheet.py the way tests/test_combat_slots.py builds its fixture: around the combat fixture's
 * synthetic server (tests/aga_combat_test.c, included below with its main renamed), with the real combat layer
 * (aw_combat.c), the real actor health module (aw_actorhealth.c, built with AW_ACTORHEALTH_HOST_FIELDS: the fields here
 * are kept apart from the entities), and the script host's own frame sync (from_fighter, actors_from_fights and what
 * they call, cut unchanged out of engine/aga/src/aw_mwhost.c into fight_sync_slice.c by the test module). This file
 * gives the record pool over its own records (as aw_actorstate.c has the calls) and binds the combat layer's sheet hooks
 * to the module as aw_mwhost.c AW_MwscriptInit does.
 *
 * Every actor here is a resident of the game data ("mevil molor": its actor table row has health 94, magicka 112,
 * fatigue 208) whose live record is hurt: health 63 of 94, magicka 40 of 112, fatigue 150 of 208. The rules:
 * C  a fight starts from the record, whatever starts it (FIGHT-START-HEALS-HURT-RESIDENT-74): the player's blow, his
 *    shot, his harmful spell, sight, a resumed fight, a script's StartCombat, an actor that fights already; a record
 *    marked dead starts none. Read the moment the fight has started, before any frame's sync.
 * H1 every fight reaches its records each frame, a fight between two actors that both live included.
 * H2 the last blow before a slot is let go is kept: a disengage in the same frame, a place left, a save, the slot taken
 *    over by a fighter past the slot limit, a death.
 *
 * D  dbg actorstate (aw_actorhealth_dbg.c) reads the record and the sheet directly and writes neither; its trace shows
    every load and store with its reason.
 * E  a spell's effects on a fighter reach its sheet (MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74): each frame as the script host
 *    runs it (the frame's store, then each actor's effects' step, npc_effects_step cut from aw_mwhost.c with
 *    record_onto_sheet), a Damage or an Absorb of its magicka or fatigue takes its magnitude every second and a Drain's
 *    end gives back what it took (OpenMW 0.53 spelleffects.cpp 697-722, 777-807, 1359-1371). Against the engine before
 *    the change the step is the old loop's own body (below) and E2-E6 and E8 fail.
 * R  the hours of a rest, a wait, a training, a paid ride or a jail stay age every actor's effects near the player, as
 *    OpenMW 0.53 Actors::rest does (REST-HOURS-NPC-EFFECTS-NOT-RUN-75): AW_MwscriptEffectsAdvance and npc_effects_rest
 *    cut from aw_mwhost.c. Against the engine before it only the player's age and R2, R3, R5 and R6 fail.
 *
 * The calls new with the change are weak here, so this file also builds against the engine before it
 * (AMIWIND_RUNTIME_SOURCE) and fails there by its checks, not by its link. */
#include <stdarg.h>
#define main aga_combat_main
#define Con_Printf aga_combat_con_printf   /* the combat fixture's, which counts the lines; this file's echoes them */
#include "aga_combat_test.c"
#undef Con_Printf
#undef main
#include "aw_actorstate.h"
#include "aw_effects.h"
#if defined(__has_include)
#if __has_include("aw_actorhealth.h")
#include "aw_actorhealth.h"      /* the engine before v0.0.74 has none */
#endif
#endif

/* the combat layer's sheet hooks and its store of every fight (aw_combat.c since v0.0.74), and the module's load and
 * store (aw_actorhealth.c since v0.0.74): weak, absent before */
extern int (*aw_combat_sheet_load)(struct edict_s *e,aw_fighter_t *sheet) __attribute__((weak));
extern int (*aw_combat_sheet_store)(struct edict_s *e,const aw_fighter_t *sheet) __attribute__((weak));
void AW_CombatSheetsStore(void) __attribute__((weak));
int AW_ActorSheetLoad(struct edict_s *e,aw_fighter_t *sheet) __attribute__((weak));
int AW_ActorSheetStore(struct edict_s *e,const aw_fighter_t *sheet) __attribute__((weak));
void AW_ActorRecordToSheet(const aw_actor_t *a,aw_fighter_t *f) __attribute__((weak));
/* dbg actorstate and its trace (aw_actorhealth_dbg.c, aw_actorhealth.c, aw_combat.c since v0.0.74): weak, absent before */
void AW_ActorHealthDbgInit(void) __attribute__((weak));
void AW_ActorSheetWhy(const char *why) __attribute__((weak));
extern void (*aw_combat_sheet_why)(const char *why) __attribute__((weak));
extern void (*aw_actorhealth_trace)(int what,struct edict_s *e,const aw_actor_t *a,const float before[4],
                                    const aw_fighter_t *sheet,const char *why) __attribute__((weak));
/* the ambient tables' AI package (aw_ambient.c AW_AmbientAiPackage): every resident here travels */
int AW_AmbientAiPackage(struct edict_s *e,int *done);
int AW_AmbientAiPackage(struct edict_s *e,int *done){(void)e;if(done)*done=0;return 1;}
/* the script host's count of the records its actor functions made (aw_mwhost.c): none here */
void AW_MwscriptActorsMade(unsigned long out[2]);
void AW_MwscriptActorsMade(unsigned long out[2]){out[0]=out[1]=0;}
/* the console: counted as the combat fixture counts it, and echoed to the output while a check reads it */
void Con_Printf(char *f,...);
static int con_echo;
void Con_Printf(char *f,...){
    va_list ap;
    aga_combat_con_printf(f);
    if(con_echo){va_start(ap,f);vprintf(f,ap);va_end(ap);}
}

edict_t *sv_player;

/* --- the record pool (aw_actorstate.c's calls), over the records here: record k is edict k's --- */
#define RECORDS 16
static aw_actor_t records[RECORDS];static unsigned long generation=1,kills,marked,state_changes;
int AW_ActorStateReady(void){return 1;}
unsigned long AW_ActorStateGeneration(void){return generation;}
int AW_ActorRecordSlots(void){return RECORDS;}
aw_actor_t *AW_ActorRecordAt(int i){return i>=0 && i<RECORDS && records[i].reference?&records[i]:NULL;}
aw_actor_t *AW_ActorGet(uint32_t reference,int row,int create){
    int i;(void)row;(void)create;
    for(i=0;i<RECORDS;i++)if(reference && records[i].reference==reference)return &records[i];
    return NULL;
}
void AW_ActorKill(aw_actor_t *a){     /* as aw_actorstate.c: dead, died, its order ended, no health left */
    if(!a || (a->flags&AWL_DEAD))return;
    a->flags|=AWL_DEAD|AWL_DIED;a->flags&=~AWL_COMBAT;a->fight_ref=0;if(a->dyn_cur[0]>0)a->dyn_cur[0]=0;kills++;
}
void AW_ActorMarkChanged(aw_actor_t *a){if(a){a->flags|=AWL_CHANGED;marked++;}}
void AW_MwvmStateChanged(void){state_changes++;}

/* --- the script host around the cut frame sync (aw_mwhost.c declares the same names) --- */
#define field_ref(e) GetEdictFieldValue((e),"aw_ref")
static uint32_t ref_of_edict(edict_t *e){eval_t *v=e?field_ref(e):NULL;return v && v->_float>0?(uint32_t)v->_float:0;}
static int row_of_edict(edict_t *e){return e && ref_of_edict(e)?11:AW_ACTOR_NONE;}
/* R: the player's record and its store (aw_mwhost.c, around the cut AW_MwscriptEffectsAdvance), and the edict of an
 * actor whose effects tick (aw_mwhost.c fx_edict: record k's is edict k, while it is in the loaded world) */
static aw_actor_t player_rec;static unsigned long player_stores;
static aw_actor_t *player_record(void){return player_rec.reference?&player_rec:NULL;}
static void player_store(aw_actor_t *a){(void)a;player_stores++;}
static __attribute__((unused)) edict_t *fx_edict(uint32_t ref){
    int k=(int)ref-1000;
    return k>0 && k<RECORDS && !edicts[k].free && records[k].reference==ref?&edicts[k]:NULL;
}
#include "fight_sync_slice.c"
#ifndef AW_NPC_EFFECTS_STEP
/* the engine before MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74 has no step of its own: npc_effects_tick's body for one actor
 * (aw_mwhost.c), as it was */
static int npc_effects_step(edict_t *e,aw_actor_t *a,uint32_t owner,float dt){
    float before=a->dyn_cur[0];
    if(!AW_EffectsTick(a,dt))return 0;
    if(a->dyn_cur[0]!=before)AW_CombatSpellHit(e,a->dyn_cur[0],0);
    if(AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0])){if(!(a->flags&AWL_DEAD))AW_ActorKill(a);AW_EffectsForget(owner);}
    AW_MwvmStateChanged();
    return 1;
}
#endif

/* --- the checks --- */
static int failures,passes;
#define CHECK(cond,text) do{int ok_=(cond)!=0;printf("%s  %s\n",ok_?"PASS":"FAIL",text);if(ok_)passes++;else failures++;}while(0)
static const aw_fighter_t *sheet_of(int k){return AW_CombatFighter(&edicts[k]);}
static aw_actor_t *rec(int k){return &records[k];}
/* edict K, a resident placed by its map (the template edict 2's model, hull and QuakeC idle) with its hurt record */
static void place(int k,float x,float y){
    edict_t *e=&edicts[k];
    if(k!=2)*e=edicts[2];
    e->free=0;e->v.origin[0]=x;e->v.origin[1]=y;e->v.origin[2]=0;e->v.health=0;   /* world.qc aw_npc sets no health */
    e->v.solid=SOLID_BBOX;e->v.angles[2]=0;
    fields[k][3].string=fields[2][3].string;fields[k][4]._float=(float)(1000+k);
    memset(&records[k],0,sizeof(records[k]));
    records[k].reference=1000u+(unsigned)k;records[k].base=11;records[k].flags=AWL_USED|AWL_CHANGED;
    records[k].dyn_base[0]=94;records[k].dyn_base[1]=112;records[k].dyn_base[2]=208;   /* its actor table row's */
    records[k].dyn_cur[0]=63;records[k].dyn_cur[1]=40;records[k].dyn_cur[2]=150;      /* hurt since */
    generation++;
}
static void show(const char *what,int k){
    const aw_fighter_t *f=sheet_of(k);const aw_actor_t *a=rec(k);
    if(f)printf("  %s: sheet health %.1f of %.0f, magicka %.1f, fatigue %.1f of %.0f%s | record health %.1f of %.0f, "
                "magicka %.1f, fatigue %.1f%s\n",what,(double)f->health,(double)f->health_max,(double)f->magicka,
                (double)f->fatigue,(double)f->fatigue_max,f->dead?" dead":"",(double)a->dyn_cur[0],(double)a->dyn_base[0],
                (double)a->dyn_cur[1],(double)a->dyn_cur[2],(a->flags&AWL_DEAD)?" dead":"");
    else printf("  %s: no fight | record health %.1f of %.0f, magicka %.1f, fatigue %.1f%s\n",what,(double)a->dyn_cur[0],
                (double)a->dyn_base[0],(double)a->dyn_cur[1],(double)a->dyn_cur[2],(a->flags&AWL_DEAD)?" dead":"");
}
/* the sheet a fight starts from is the record's: magicka 40 of the record, not the table's 112; health no more than 63;
 * fatigue the record's 150 and what a second or three of the fight's own return gives back (the table's is 208) */
static int from_record(int k){
    const aw_fighter_t *f=sheet_of(k);
    return f && f->magicka==40 && f->health<=63 && f->health_max==94 && f->fatigue<=160 && f->fatigue_max==208;
}
static void clear(void){AW_CombatClear();target=NULL;shot_body=NULL;}
/* the table's sheet, as a blow, a shot, sight or a resumed fight reads it (aw_combat.c AW_CombatActorLoad) */
static aw_fighter_t table(void){aw_fighter_t f;assert(AW_CombatActorLoad("mevil molor",&f));return f;}
/* E: SECONDS of frames at 30 a second on actor K as AW_MwscriptTick runs them (the frame's store, then its effects'
 * step), and the next frame's store: what a script reads after them */
static void effect_frames(int k,float seconds){
    int i,n=(int)(seconds*30+0.5f);
    for(i=0;i<n;i++){actors_from_fights();npc_effects_step(&edicts[k],rec(k),rec(k)->reference,1.0f/30);}
    actors_from_fights();
}
static int about(float v,float want){return v>want-0.05f && v<want+0.05f;}
/* the landing's last step (aw_mwhost.c AW_MwscriptLandFrom): what its effects changed on the record onto the live sheet */
static void landed(int k){aw_fighter_t *f=(aw_fighter_t *)sheet_of(k);if(f && AW_ActorRecordToSheet)AW_ActorRecordToSheet(rec(k),f);}

int main(void){
    edict_t *p=&edicts[1],*npc=&edicts[2];int k,i;aw_fighter_t f;
    setvbuf(stdout,NULL,_IONBF,0);
    strcpy(dir,"data");mkdir(dir,0700);
    {char sub[96];sprintf(sub,"%s/combat",dir);mkdir(sub,0700);}
    write_file("combat/settings.txt","AWCS1\nfFatigueBase 1.25\nfFatigueMult 0.5\nfCombatDistance 128\nfHandToHandReach 1\n"
        "fMinHandToHandMult 0.1\nfMaxHandToHandMult 0.5\nfHandtoHandHealthPer 0.1\nfDamageStrengthBase 0.5\n"
        "fDamageStrengthMult 0.1\nfCombatArmorMinMult 0.25\nfCombatKODamageMult 1.5\nfCombatCriticalStrikeMult 4\n"
        "fKnockDownMult 0.5\niKnockDownOddsBase 50\niKnockDownOddsMult 50\nfFatigueAttackBase 2\nfFatigueAttackMult 0\n"
        "fWeaponFatigueMult 0.25\nfFatigueReturnBase 2.5\nfFatigueReturnMult 0.02\nfUnarmoredBase1 0.1\nfUnarmoredBase2 0.065\n"
        "iBlockMinChance 10\niBlockMaxChance 50\nfSwingBlockBase 1\nfSwingBlockMult 1\nfBlockStillBonus 1.25\n"
        "fFatigueBlockBase 4\nfFatigueBlockMult 0\nfWeaponFatigueBlockMult 1\nfCombatBlockLeftAngle -90\n"
        "fCombatBlockRightAngle 30\nfCombatDelayNPC 0.1\nfNPCHealthBarTime 3\nfNPCHealthBarFade 0.5\nfWeaponDamageMult 0.1\n"
        "fCombatAngleXY 60\nfCombatAngleZ 60\nfCombatInvisoMult 0.2\n"
        "anim knockdown 2.667\nanim block 1.333 0.25\n"
        "sound health combat/health.wav\nsound miss combat/miss.wav\n"
        /* the aggro and flee ratings' settings (the masters' values), for the start on sight */
        "ai iFightDistanceBase 20\nai fFightDistanceMultiplier 0.005\nai fFightDispMult 0.2\nai fAIFleeHealthMult 7\n"
        "ai fAIFleeFleeMult 0.3\nai fAIMeleeWeaponMult 2\nai fAIMeleeArmorMult 1\n");
    write_actors();
    {char from[160],to[160];sprintf(from,"%s/actors.txt",dir);sprintf(to,"%s/combat/actors.txt",dir);assert(!rename(from,to));}
    pr_strings=strings;progs=&program;program.entityfields=sizeof(entvars_t)/4;
    sv.active=1;sv.edicts=edicts;sv.num_edicts=12;sv.models[1]=&model;model.numframes=31;sv.time=1;
    svs.maxclients=1;svs.clients=&client;client.edict=p;client.active=client.spawned=1;cls.state=ca_connected;key_dest=key_game;
    fields[0][2]._float=.9f;
    p->v.origin[2]=16.625f;p->v.mins[2]=-16.625f;p->v.maxs[0]=7.32f;p->v.health=1000;sv_player=p;
    p->v.flags=(float)FL_GODMODE;                    /* the player lives through every case */
    aw_character.valid=1;for(i=0;i<8;i++)aw_character.attributes[i]=50;for(i=0;i<27;i++)aw_character.skills[i]=30;
    aw_character.current[0]=aw_character.maximum[0]=60;aw_character.current[2]=aw_character.maximum[2]=200;
    npc->v.classname=add_string("aw_npc");npc->v.netname=add_string("Mevil Molor");npc->v.modelindex=1;
    npc->v.solid=SOLID_BBOX;npc->v.nextthink=2;npc->v.think=7;
    npc->v.mins[0]=-7.32f;npc->v.mins[1]=-7.12f;npc->v.maxs[0]=7.32f;npc->v.maxs[1]=7.12f;npc->v.maxs[2]=33.25f;
    fields[2][3].string=add_string("mevil molor");
    AW_CombatInit();aw_combat_result=result;aw_combat_voice=bark;
    /* aw_mwhost.c AW_MwscriptInit: the fight starts from the record and ends on it */
    if(&aw_combat_sheet_load && AW_ActorSheetLoad)aw_combat_sheet_load=AW_ActorSheetLoad;
    if(&aw_combat_sheet_store && AW_ActorSheetStore)aw_combat_sheet_store=AW_ActorSheetStore;
    if(&aw_combat_sheet_why && AW_ActorSheetWhy)aw_combat_sheet_why=AW_ActorSheetWhy;   /* the stores' reasons */
    run("aw_combat_cmd seed 777");run("aw_combat_cmd readout off");
    f=table();
    printf("the actor table's sheet: health %.0f of %.0f, magicka %.0f, fatigue %.0f of %.0f\n",(double)f.health,
           (double)f.health_max,(double)f.magicka,(double)f.fatigue,(double)f.fatigue_max);
    CHECK(f.health==94 && f.magicka==112 && f.fatigue==208,"C0 control: the table's sheet is the full one (94, 112, 208)");

    printf("=== C: a fight starts from the record, whatever starts it ===\n");
    /* C1 the player's blow (a punch: its loss is the fatigue's first) on a resident in no fight */
    clear();place(3,30,0);p->v.origin[0]=0;p->v.origin[1]=0;p->v.v_angle[1]=0;target=&edicts[3];
    player_blow();show("C1 after the player's blow",3);
    CHECK(from_record(3),"C1 the player's blow: the fight starts from the record (magicka 40, health 63 at most)");
    /* C2 the player's arrow at a resident in no fight (as the combat fixture's own case) */
    clear();place(4,450,0);
    {   int round_ok;
        ranged_actor=0;shot_player=NULL;stationary=1;aw_combat_attacked=NULL;
        p->v.origin[0]=600;p->v.origin[1]=0;p->v.origin[2]=0;p->v.view_ofs[2]=22;p->v.v_angle[0]=0;p->v.v_angle[1]=180;
        shot_body=&edicts[4];player_rounds=1;rounds_spent=0;
        aw_combat_equipment=test_bow_equipment;aw_combat_player_ranged=test_player_ranged;
        aw_combat_player_round=test_player_round;aw_combat_player_spend_round=test_player_spend;
        p->v.button0=1;tick(1);fields[1][0]._float=3;fields[1][1]._float=(float)sv.time;p->v.button0=0;tick(50);
        fields[1][0]._float=2;tick(100);
        round_ok=rounds_spent==1;show("C2 after the player's shot",4);
        CHECK(round_ok && sheet_of(4) && from_record(4) && sheet_of(4)->health<63,
              "C2 the player's shot: the fight starts from the record (magicka 40, health under 63 after the hit)");
        aw_combat_equipment=NULL;aw_combat_player_ranged=NULL;aw_combat_player_round=NULL;aw_combat_player_spend_round=NULL;
        stationary=0;p->v.origin[2]=16.625f;p->v.view_ofs[2]=0;p->v.v_angle[1]=0;
    }
    /* C3 sight: an actor whose Fight makes it attack the player it sees, its sheet read from the table */
    clear();place(5,200,0);p->v.origin[0]=0;
    {   int rating=0,started;float distance=0;aw_fighter_t t=table();t.fight=100;
        started=AW_CombatAggro(&edicts[5],&t,NULL,30,&rating,&distance);
        printf("  C3 sight: started %d (rating %d at %.0f units)\n",started,rating,(double)distance);
        show("C3 at the start on sight",5);
        CHECK(started==1 && from_record(5) && sheet_of(5)->health==63,"C3 sight: the fight starts from the record");
    }
    /* C4 the player's harmful spell: the health the spell left (55), the rest from the record */
    clear();place(6,200,0);
    AW_CombatSpellHit(&edicts[6],55,1);show("C4 after the player's harmful spell",6);
    CHECK(sheet_of(6) && sheet_of(6)->health==55 && sheet_of(6)->magicka==40 && sheet_of(6)->fatigue==150,
          "C4 the player's harmful spell: health 55 from the spell, magicka 40 and fatigue 150 from the record");
    /* C5 a resumed fight (the change list's kept fight against the player, a direct engage) */
    clear();place(7,200,0);
    AW_CombatTestEngage(&edicts[7],0);show("C5 at a resumed fight",7);
    CHECK(from_record(7) && sheet_of(7)->health==63 && sheet_of(7)->fatigue==150,"C5 a resumed fight starts from the record");
    /* C6 a script's StartCombat, a crime, an ally's join: the host fills the sheet from the record (to_fighter) */
    clear();place(8,200,0);
    {   aw_fighter_t t=table();
        t.health=rec(8)->dyn_cur[0];t.health_max=rec(8)->dyn_base[0];t.fatigue=rec(8)->dyn_cur[2];   /* to_fighter */
        t.fatigue_max=rec(8)->dyn_base[2];t.magicka=rec(8)->dyn_cur[1];
        AW_CombatEngage(&edicts[8],&t,NULL);show("C6 at StartCombat",8);
        CHECK(from_record(8) && sheet_of(8)->health==63,"C6 control: StartCombat (the host's own copy) starts from the record");
    }
    /* C7 an actor that fights already, engaged again with the table's sheet (an ally joins it to another fight) */
    clear();place(9,200,0);
    AW_CombatTestEngage(&edicts[9],0);AW_CombatSpellHit(&edicts[9],50,0);   /* hurt in its fight, not yet synced */
    {aw_fighter_t t=table();AW_CombatEngage(&edicts[9],&t,NULL);}
    show("C7 engaged again",9);
    CHECK(sheet_of(9) && sheet_of(9)->health==50,"C7 an actor engaged again keeps its fight's health (50), not the table's");
    /* C8 a record marked dead starts no fight; its body's slot is still laid */
    clear();place(10,200,0);rec(10)->flags|=AWL_DEAD;rec(10)->dyn_cur[0]=0;
    {int ok=AW_CombatTestEngage(&edicts[10],0);show("C8 a dead record engaged",10);
     CHECK(!ok && !sheet_of(10),"C8 a record marked dead starts no fight");
     CHECK(AW_CombatTestEngage(&edicts[10],1) && AW_CombatSlotState(&edicts[10],NULL)==2,"C9 its body's slot is laid");}
    CHECK(rec(3)->dyn_cur[0]==63 && rec(5)->dyn_cur[0]==63 && rec(7)->dyn_cur[0]==63,
          "C10 a start reads the record and writes nothing to it");

    printf("=== H1: a fight between two actors that both live reaches their records each frame ===\n");
    clear();place(3,200,0);place(4,240,0);
    {   aw_fighter_t a=table(),b=table();int ok;
        a.health=63;a.magicka=40;a.fatigue=150;b=a;
        ok=AW_CombatEngageAgainst(&edicts[3],&a,&edicts[4],&b);
        AW_CombatSpellHit(&edicts[3],45,0);AW_CombatSpellHit(&edicts[4],52,0);   /* each hurt by the other */
        printf("  H1: fighting %d, hostiles of the player %d\n",ok,AW_CombatHostiles());
        actors_from_fights();                         /* one frame's sync (aw_mwhost.c AW_MwscriptTick) */
        show("H1 a after one frame",3);show("H1 b after one frame",4);
        CHECK(ok && AW_CombatHostiles()==0,"H1 control: the two fight each other, no hostile of the player");
        CHECK(rec(3)->dyn_cur[0]==45 && rec(4)->dyn_cur[0]==52,"H1 one frame's sync carries both fighters' health to their records");
    }

    printf("=== H2: the last blow before a slot is let go is kept ===\n");
    clear();place(5,200,0);AW_CombatTestEngage(&edicts[5],0);AW_CombatSpellHit(&edicts[5],40,0);
    AW_CombatActorEnd(&edicts[5]);show("H2a the blow and the disengage in one frame",5);
    CHECK(!sheet_of(5) && rec(5)->dyn_cur[0]==40,"H2a a blow then a disengage in the same frame: the record keeps it (40)");
    clear();place(6,200,0);AW_CombatTestEngage(&edicts[6],0);AW_CombatSpellHit(&edicts[6],41,0);
    if(AW_CombatSheetsStore)AW_CombatSheetsStore();   /* the place unloads: aw_save.c AW_SaveLeave's first step */
    AW_CombatServerReset();                           /* the new server: the slots emptied with no release */
    show("H2b the blow and a place left",6);
    CHECK(!sheet_of(6) && rec(6)->dyn_cur[0]==41,"H2b a blow then a place left: the record keeps it (41)");
    clear();place(7,200,0);AW_CombatTestEngage(&edicts[7],0);AW_CombatSpellHit(&edicts[7],42,0);
    if(AW_CombatSheetsStore)AW_CombatSheetsStore();   /* a save: aw_mwhost.c actor_records_export's first step */
    show("H2c the blow and a save",7);
    CHECK(sheet_of(7) && rec(7)->dyn_cur[0]==42,"H2c a blow then a save: the record the save copies holds it (42), the fight goes on");
    clear();run("aw_combat_cmd slots 2");place(8,200,0);place(9,220,0);place(10,240,0);
    {   unsigned long k0=kills;
        AW_CombatTestEngage(&edicts[8],0);AW_CombatSpellHit(&edicts[8],0,0);    /* the killing blow: a fallen fighter */
        AW_CombatTestEngage(&edicts[9],0);
        show("H2d the fallen fighter before its slot is taken",8);
        AW_CombatTestEngage(&edicts[10],0);                                      /* the third: past the two slots */
        show("H2d the fallen fighter after its slot was taken",8);
        CHECK(sheet_of(10) && !sheet_of(8),"H2d control: the third fighter takes the fallen one's slot");
        CHECK((rec(8)->flags&AWL_DEAD) && rec(8)->dyn_cur[0]<=0 && kills-k0==1,
              "H2d a killing blow then its slot taken past the limit: the record is dead, once");
    }
    run("aw_combat_cmd slots 16");
    clear();place(3,200,0);AW_CombatTestEngage(&edicts[3],0);
    {   unsigned long k0=kills;
        AW_CombatSpellHit(&edicts[3],0,0);show("H2e a death",3);
        CHECK((rec(3)->flags&AWL_DEAD) && (rec(3)->flags&AWL_DIED) && kills-k0==1,
              "H2e a death reaches the record at once, before any frame's sync");
        actors_from_fights();
        CHECK(kills-k0==1,"H2f the next frame's sync does not count it again");
    }

    printf("=== D: dbg actorstate reads the stores directly; its trace ===\n");
    if(AW_ActorHealthDbgInit){
        aw_actor_t was;aw_fighter_t sheet;
        AW_ActorHealthDbgInit();
        clear();place(3,200,0);
        con_echo=1;
        run("aw_actorstate 1003");                  /* out of a fight: its record, no slot */
        run("aw_actorstate trace on");
        AW_CombatTestEngage(&edicts[3],0);           /* a fight starts: its load */
        was=*rec(3);sheet=*sheet_of(3);
        run("aw_actorstate 1003");                  /* in its fight */
        CHECK(!memcmp(&was,rec(3),sizeof(was)) && !memcmp(&sheet,sheet_of(3),sizeof(sheet)),
              "D1 the readout in a fight leaves the record and the sheet as they were");
        AW_CombatSpellHit(&edicts[3],50,0);
        actors_from_fights();                        /* its first frame's store: shown */
        actors_from_fights();                        /* nothing changed: not shown */
        AW_CombatActorEnd(&edicts[3]);               /* let go: the release's store */
        place(4,240,0);AW_CombatTestEngage(&edicts[4],0);AW_CombatSpellHit(&edicts[4],0,0);   /* a death's store */
        if(AW_CombatSheetsStore){place(5,260,0);AW_CombatTestEngage(&edicts[5],0);AW_CombatSheetsStore();}
        run("aw_actorstate fights");
        run("aw_actorstate counts");
        CHECK(&aw_actorhealth_trace && aw_actorhealth_trace,"D2 trace on sets the trace");
        run("aw_actorstate trace off");
        CHECK(!aw_actorhealth_trace,"D3 trace off clears it (the default)");
        clear();place(6,280,0);AW_CombatTestEngage(&edicts[6],0);   /* not traced */
        con_echo=0;
    }

    printf("=== E: a spell's effects on a fighter reach its sheet ===\n");
    {   aw_actor_t *a;const aw_fighter_t *s;
        /* E1 out of a fight: the record alone, no sheet to write over it */
        clear();AW_EffectsReset();place(3,200,0);a=rec(3);
        AW_EffectsLand(a,24,AW_EFFECT_NO_ARG,5,3,AW_EFFECT_NO_SOURCE);effect_frames(3,3.5f);
        show("E1 Damage Magicka 5 for 3 s, no fight",3);
        CHECK(!sheet_of(3) && about(a->dyn_cur[1],25),
              "E1 control: out of a fight, Damage Magicka 5 for 3 s takes 15 from the record (40 to 25)");
        /* E2 Damage Magicka 5 for 3 s on a fighter (a resumed fight: its sheet from the record) */
        clear();AW_EffectsReset();place(4,200,0);a=rec(4);AW_CombatTestEngage(&edicts[4],0);
        AW_EffectsLand(a,24,AW_EFFECT_NO_ARG,5,3,AW_EFFECT_NO_SOURCE);landed(4);effect_frames(4,3.5f);
        show("E2 Damage Magicka 5 for 3 s in a fight",4);s=sheet_of(4);
        CHECK(s && about(s->magicka,25) && about(a->dyn_cur[1],25),
              "E2 a fighter's Damage Magicka 5 for 3 s takes 15 (40 to 25), on its sheet and its record");
        /* E3 Absorb Magicka 4 for 2 s (no caster to gain it) */
        clear();AW_EffectsReset();place(5,200,0);a=rec(5);AW_CombatTestEngage(&edicts[5],0);
        AW_EffectsLand(a,87,AW_EFFECT_NO_ARG,4,2,AW_EFFECT_NO_SOURCE);landed(5);effect_frames(5,2.5f);
        show("E3 Absorb Magicka 4 for 2 s in a fight",5);s=sheet_of(5);
        CHECK(s && about(s->magicka,32) && about(a->dyn_cur[1],32),"E3 a fighter's Absorb Magicka 4 for 2 s takes 8 (40 to 32)");
        /* E4 Damage Magicka 30 for 3 s: it stops at 0 (spelleffects.cpp 697-722) */
        clear();AW_EffectsReset();place(6,200,0);a=rec(6);AW_CombatTestEngage(&edicts[6],0);
        AW_EffectsLand(a,24,AW_EFFECT_NO_ARG,30,3,AW_EFFECT_NO_SOURCE);landed(6);effect_frames(6,3.5f);
        show("E4 Damage Magicka 30 for 3 s in a fight",6);s=sheet_of(6);
        CHECK(s && about(s->magicka,0) && about(a->dyn_cur[1],0),"E4 a fighter's Damage Magicka stops at 0, never below");
        /* E5 Drain Magicka 10 for 2 s: down at its landing, back at its end */
        clear();AW_EffectsReset();place(7,200,0);a=rec(7);AW_CombatTestEngage(&edicts[7],0);
        AW_EffectsLand(a,19,AW_EFFECT_NO_ARG,10,2,AW_EFFECT_NO_SOURCE);landed(7);effect_frames(7,1);
        {   float during=sheet_of(7)?sheet_of(7)->magicka:-1;
            effect_frames(7,1.5f);show("E5 Drain Magicka 10 for 2 s in a fight, after its end",7);s=sheet_of(7);
            printf("  E5 during %.1f\n",(double)during);
            CHECK(about(during,30) && s && about(s->magicka,40) && about(a->dyn_cur[1],40),
                  "E5 a fighter's Drain Magicka 10 for 2 s: 30 while it runs, back to 40 at its end");
        }
        /* E6 Drain Magicka 50 for 2 s: below 0 while it runs (spelleffects.cpp 777-807), back at its end */
        clear();AW_EffectsReset();place(8,200,0);a=rec(8);AW_CombatTestEngage(&edicts[8],0);
        AW_EffectsLand(a,19,AW_EFFECT_NO_ARG,50,2,AW_EFFECT_NO_SOURCE);landed(8);effect_frames(8,1);
        {   float during=sheet_of(8)?sheet_of(8)->magicka:-1;
            effect_frames(8,1.5f);show("E6 Drain Magicka 50 for 2 s in a fight, after its end",8);s=sheet_of(8);
            printf("  E6 during %.1f\n",(double)during);
            CHECK(about(during,-10) && s && about(s->magicka,40) && about(a->dyn_cur[1],40),
                  "E6 a fighter's Drain Magicka 50 for 2 s: -10 while it runs, back to 40 at its end");
        }
        /* E7 control: Damage Health 5 for 2 s on a fighter (its health went by its fight's own path before too) */
        clear();AW_EffectsReset();place(9,200,0);a=rec(9);AW_CombatTestEngage(&edicts[9],0);
        AW_EffectsLand(a,23,AW_EFFECT_NO_ARG,5,2,AW_EFFECT_NO_SOURCE);landed(9);effect_frames(9,2.5f);
        show("E7 Damage Health 5 for 2 s in a fight",9);s=sheet_of(9);
        CHECK(s && about(s->health,53) && about(a->dyn_cur[0],53),"E7 control: a fighter's Damage Health 5 for 2 s takes 10 (63 to 53)");
        /* E8 Damage Fatigue 10 for 2 s on a fighter (no swing here: its fatigue comes back only by its fight's think) */
        clear();AW_EffectsReset();place(10,200,0);a=rec(10);AW_CombatTestEngage(&edicts[10],0);
        AW_EffectsLand(a,25,AW_EFFECT_NO_ARG,10,2,AW_EFFECT_NO_SOURCE);landed(10);effect_frames(10,2.5f);
        show("E8 Damage Fatigue 10 for 2 s in a fight",10);s=sheet_of(10);
        CHECK(s && about(s->fatigue,130) && about(a->dyn_cur[2],130),"E8 a fighter's Damage Fatigue 10 for 2 s takes 20 (150 to 130)");
        AW_EffectsReset();
    }

    /* R (REST-HOURS-NPC-EFFECTS-NOT-RUN-75): the hours of a rest, a wait, a training, a paid ride or a jail stay, as
     * aw_wait.c AW_RestPass runs them: one AW_MwscriptEffectsAdvance an hour, 3600 / timescale 30 = 120 s. OpenMW 0.53
     * Actors::rest (actors.cpp 1903-1935) ages every actor within the actors processing range (7168 original units,
     * 1792 here) by the same seconds, a dead one whatever its distance. The case is the dev9 run's: Qorwynn (a sorcerer,
     * Fight 90) calmed by a Calm Humanoid of 20 s with his Summon Skeletal Minion of 60 s fighting on, then a training's
     * two hours. */
    printf("=== R: the hours of a rest age the effects of every actor near the player ===\n");
    {   int h;uint32_t me=AW_ACTOR_PLAYER_REF;
        clear();AW_EffectsReset();
        p->v.origin[0]=0;p->v.origin[1]=0;
        memset(&player_rec,0,sizeof(player_rec));player_rec.reference=me;player_rec.flags=AWL_USED;
        place(3,200,0);    /* the summoner, calmed, beside the player */
        place(4,2000,0);   /* another, beyond the processing range */
        place(5,300,0);    /* one under a long Calm */
        place(6,250,0);rec(6)->flags|=AWL_DEAD;rec(6)->dyn_cur[0]=0;   /* a body with an effect left on it */
        AW_EffectsLand(&player_rec,41,AW_EFFECT_NO_ARG,10,20,AW_EFFECT_NO_SOURCE);    /* Light 20 s */
        AW_EffectsLand(&player_rec,43,AW_EFFECT_NO_ARG,10,300,AW_EFFECT_NO_SOURCE);   /* Night Eye 300 s */
        AW_EffectsLand(rec(3),49,AW_EFFECT_NO_ARG,50,20,AW_EFFECT_NO_SOURCE);         /* Calm Humanoid 20 s */
        AW_EffectsLand(rec(3),107,AW_EFFECT_NO_ARG,1,60,AW_EFFECT_NO_SOURCE);         /* Summon Skeletal Minion 60 s */
        AW_EffectsLand(rec(4),49,AW_EFFECT_NO_ARG,50,20,AW_EFFECT_NO_SOURCE);
        AW_EffectsLand(rec(5),49,AW_EFFECT_NO_ARG,50,600,AW_EFFECT_NO_SOURCE);
        AW_EffectsLand(rec(6),49,AW_EFFECT_NO_ARG,50,20,AW_EFFECT_NO_SOURCE);
        printf("  R before: player Light %d Night Eye %d; 1003 Calm %d Summon %d; 1004 Calm %d; 1005 Calm %d; 1006 effects %d\n",
               AW_EffectsHasOn(me,41),AW_EffectsHasOn(me,43),AW_EffectsHasOn(1003,49),AW_EffectsHasOn(1003,107),
               AW_EffectsHasOn(1004,49),AW_EffectsHasOn(1005,49),AW_EffectsCountOn(1006));
        for(h=0;h<2;h++)AW_MwscriptEffectsAdvance(3600.0f/30);   /* the training's two hours (aw_dialwin.c AW_RestPass(2,0)) */
        printf("  R after two hours: player Light %d Night Eye %d; 1003 Calm %d Summon %d; 1004 Calm %d; 1005 Calm %d; "
               "1006 effects %d\n",AW_EffectsHasOn(me,41),AW_EffectsHasOn(me,43),AW_EffectsHasOn(1003,49),
               AW_EffectsHasOn(1003,107),AW_EffectsHasOn(1004,49),AW_EffectsHasOn(1005,49),AW_EffectsCountOn(1006));
        CHECK(!AW_EffectsHasOn(me,41) && AW_EffectsHasOn(me,43),
              "R1 control: the player's own effects age once by the two hours (Light 20 s ended, Night Eye 300 s runs on)");
        CHECK(!AW_EffectsHasOn(1003,49),"R2 the summoner beside the player: his Calm Humanoid 20 s has ended with the training's two hours");
        CHECK(!AW_EffectsHasOn(1003,107),"R3 his Summon Skeletal Minion 60 s has ended too (the summon goes at the next frame)");
        CHECK(AW_EffectsHasOn(1004,49),"R4 an actor beyond the actors processing range keeps its Calm (not aged)");
        {   int on_after_two=AW_EffectsHasOn(1005,49);
            for(h=0;h<3;h++)AW_MwscriptEffectsAdvance(3600.0f/30);
            printf("  R5: the 600 s Calm on after two hours %d, after five %d\n",on_after_two,AW_EffectsHasOn(1005,49));
            CHECK(on_after_two && !AW_EffectsHasOn(1005,49),
                  "R5 a Calm of 600 s runs on after the two hours (240 s) and ends after three hours more (360 s)");
        }
        CHECK(!AW_EffectsCountOn(1006),"R6 a dead actor's effects go with the hours");
        memset(&player_rec,0,sizeof(player_rec));AW_EffectsReset();
    }
    clear();
    for(k=3;k<=10;k++)edicts[k].free=1;

    printf("VERDICT: %d passed, %d failed\n",passes,failures);
    return failures?1:0;
}
