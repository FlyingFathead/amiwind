/* SPDX-License-Identifier: GPL-2.0-or-later
 * An actor's health, magicka, fatigue and death: the one authority (aw_actorhealth.h, ACTOR-HEALTH-STATES-74). */
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_character.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"

unsigned long AW_ActorStateGeneration(void);   /* aw_actorstate.c: one more each time the pool makes, loads or empties */
int AW_CombatSlotState(edict_t *e,float *health);   /* aw_combat.c: 0 not fighting, 1 fighting, 2 a fight's body */
ddef_t *ED_FindField(char *name);                   /* pr_edict.c */
void AW_MwvmStateChanged(void);                     /* aw_mwvm.c: the scripts' cached reads of actors go */

/* the two fields read on every actor (aw_ref, aw_source_id), found once per loaded game code (aw_mwhost.c field_of) */
#ifdef AW_ACTORHEALTH_HOST_FIELDS
/* a host test whose entities keep these fields apart from the entity (tests/aga_fight_sheet_test.c): by their name */
static eval_t *field_of(edict_t *e,int which){
    return e?GetEdictFieldValue(e,(char *)(which?"aw_source_id":"aw_ref")):NULL;
}
#else
static eval_t *field_of(edict_t *e,int which){
    static const char *names[2]={"aw_ref","aw_source_id"};
    static const void *loaded[2];static int ofs[2];
    if(!e || !progs)return NULL;
    if(loaded[which]!=(const void *)pr_fielddefs){
        ddef_t *d=ED_FindField((char *)names[which]);
        ofs[which]=d?(int)d->ofs:-1;loaded[which]=(const void *)pr_fielddefs;
    }
    return ofs[which]<0?NULL:(eval_t *)((char *)&e->v+ofs[which]*4);
}
#endif
static uint32_t ref_of(edict_t *e){
    eval_t *v=field_of(e,0);
    return v && v->_float>=1 && v->_float<=16777215.0f?(uint32_t)v->_float:0;
}
static int is_player(const edict_t *e){
    return e==sv_player || (svs.clients && svs.maxclients>=1 && e==svs.clients[0].edict);
}
static int is_actor(const edict_t *e){
    const char *c;
    if(!e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature");
}
/* a body the game data places dead (aw_combat.c placed_dead): no being, dead from the start */
static int placed_body(const edict_t *e){
    return e->v.classname && !strcmp(pr_strings+e->v.classname,"aw_corpse");
}

/* ---- the record of an entity, by its number: the pool index found for its reference, checked on every read ---- */
static struct {uint32_t ref;int32_t index;unsigned long generation;} found[MAX_EDICTS];
static unsigned long reads,hits,searches,made,no_table;
void AW_ActorHealthCounts(unsigned long out[5]){out[0]=reads;out[1]=hits;out[2]=searches;out[3]=made;out[4]=no_table;}
static aw_actor_t *record_find(edict_t *e,uint32_t ref){
    int n,i,slots;aw_actor_t *a;unsigned long generation;
    if(!AW_ActorStateReady()){no_table++;return NULL;}
    n=NUM_FOR_EDICT(e);
    if(n<=0 || n>=MAX_EDICTS)return AW_ActorGet(ref,AW_ACTOR_NONE,0);
    generation=AW_ActorStateGeneration();
    if(found[n].ref==ref){
        if(found[n].index>=0){
            a=AW_ActorRecordAt(found[n].index);
            if(a && a->reference==ref){hits++;return a;}
        }else if(found[n].generation==generation){hits++;return NULL;}   /* none, and the pool made none since */
    }
    searches++;
    found[n].ref=ref;found[n].index=-1;found[n].generation=generation;
    slots=AW_ActorRecordSlots();
    for(i=0;i<slots;i++)if((a=AW_ActorRecordAt(i))!=NULL && a->reference==ref){found[n].index=i;return a;}
    return NULL;
}
aw_actor_t *AW_ActorHealthRecord(edict_t *e,int make){
    uint32_t ref;aw_actor_t *a;eval_t *s;int row;
    if(!e || e->free || is_player(e) || !(ref=ref_of(e)))return NULL;
    reads++;
    if((a=record_find(e,ref))!=NULL || !make || !AW_ActorStateReady())return a;
    if(!(s=field_of(e,1)) || !s->string || !*(pr_strings+s->string) ||
       (row=AW_ActorFind(pr_strings+s->string))==AW_ACTOR_NONE)return NULL;
    if((a=AW_ActorGet(ref,row,1))!=NULL)made++;
    return a;
}
static unsigned long made_vitals,made_sheets;
void AW_ActorHealthMadeCounts(unsigned long out[2]){out[0]=made_vitals;out[1]=made_sheets;}

/* ---- the reads ---- */
/* a record's death: marked (AWL_DEAD), or out of a fight its health under 1 (AW_ACTOR_HEALTH_DEAD; OpenMW 0.51
 * creaturestats.cpp setDynamic: under 1 is death). While it fights its sheet holds the newer health, so only the mark. */
static int record_dead(const aw_actor_t *a,int fighting){
    return a && ((a->flags&AWL_DEAD) || (!fighting && AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0])));
}
int AW_ActorIsDead(edict_t *e){
    int state;
    if(!e || e->free)return 0;
    if(is_player(e))return e->v.health<=0;           /* the player's own store */
    if(placed_body(e))return 1;
    if(!is_actor(e))return 0;
    if((state=AW_CombatSlotState(e,NULL))==2)return 1;   /* a fight's body: its sheet's death */
    return record_dead(AW_ActorHealthRecord(e,0),state==1);   /* no record: unchanged since the game data, alive */
}
int AW_ActorIsAlive(edict_t *e){
    if(!e || e->free)return 0;
    if(is_player(e))return e->v.health>0;
    return is_actor(e) && !AW_ActorIsDead(e);
}
int AW_ActorVitals(edict_t *e,aw_vitals_t *out){
    const aw_fighter_t *f;aw_actor_t *a;int k;
    memset(out,0,sizeof(*out));
    if(!e || e->free)return 0;
    if(is_player(e)){
        out->source=AW_VITALS_PLAYER;
        out->current[AW_VITAL_HEALTH]=e->v.health;out->dead=e->v.health<=0;
        if(aw_character.valid){
            out->maximum[AW_VITAL_HEALTH]=aw_character.maximum[0];
            for(k=1;k<3;k++){out->current[k]=aw_character.current[k];out->maximum[k]=aw_character.maximum[k];}
        }
        return 1;
    }
    if(placed_body(e)){out->dead=1;return 1;}
    if(!is_actor(e))return 0;
    {unsigned long was=made;a=AW_ActorHealthRecord(e,1);if(made!=was)made_vitals++;}   /* a read that made a record */
    if((f=AW_CombatFighter(e))!=NULL){
        out->source=AW_VITALS_SHEET;
        out->current[AW_VITAL_HEALTH]=f->health;out->maximum[AW_VITAL_HEALTH]=f->health_max;
        out->current[AW_VITAL_FATIGUE]=f->fatigue;out->maximum[AW_VITAL_FATIGUE]=f->fatigue_max;
        out->current[AW_VITAL_MAGICKA]=f->magicka;out->maximum[AW_VITAL_MAGICKA]=a?a->dyn_base[1]:f->magicka;
        out->dead=AW_CombatSlotState(e,NULL)==2 || record_dead(a,1);
        return 1;
    }
    if(a){
        out->source=AW_VITALS_RECORD;
        for(k=0;k<3;k++){out->current[k]=a->dyn_cur[k];out->maximum[k]=a->dyn_base[k];}
        out->dead=record_dead(a,0);
    }
    return 1;
}
float AW_ActorHealth(edict_t *e){
    aw_vitals_t v;
    return AW_ActorVitals(e,&v)?v.current[AW_VITAL_HEALTH]:0;
}
int AW_ActorHurt(edict_t *e){
    const aw_fighter_t *f;aw_actor_t *a;
    if(!e || e->free)return 0;
    if(is_player(e))return aw_character.valid && e->v.health<aw_character.maximum[0]-0.5f;
    if(!is_actor(e))return 0;
    if((f=AW_CombatFighter(e))!=NULL)return f->health<f->health_max-0.5f;
    a=AW_ActorHealthRecord(e,0);
    return a && a->dyn_cur[0]<a->dyn_base[0]-0.5f;
}
static int percent(float current,float maximum){
    if(!(maximum>0))return -1;
    return current<=0?0:current>=maximum?100:(int)(current*100/maximum);
}
int AW_ActorHealthPercent(edict_t *e){
    const aw_fighter_t *f;aw_actor_t *a;
    if(!e || e->free)return -1;
    if(is_player(e))return aw_character.valid?percent(e->v.health,aw_character.maximum[0]):-1;
    if(!is_actor(e))return -1;
    if((f=AW_CombatFighter(e))!=NULL)return percent(f->health,f->health_max);
    a=AW_ActorHealthRecord(e,0);   /* no record: unchanged since the game data, whole */
    return a?percent(a->dyn_cur[0],a->dyn_base[0]):-1;
}

/* ---- the fight sheet and the record (aw_actorhealth.h "THE FIGHT SHEET") ---- */
static unsigned long loads,loads_none,loads_dead,stores,stores_changed;
void (*aw_actorhealth_trace)(int what,struct edict_s *e,const aw_actor_t *a,const float before[4],
                             const aw_fighter_t *sheet,const char *why);
static const char *sheet_why;
void AW_ActorSheetWhy(const char *why){sheet_why=why;}
static void values_of(const aw_fighter_t *f,float out[4]){
    out[0]=f->health;out[1]=f->magicka;out[2]=f->fatigue;out[3]=f->dead?1.0f:0.0f;
}
void AW_ActorSheetCounts(unsigned long out[5]){
    out[0]=loads;out[1]=loads_none;out[2]=loads_dead;out[3]=stores;out[4]=stores_changed;
}
void AW_ActorRecordToSheet(const aw_actor_t *a,aw_fighter_t *f){
    int i,based=0;
    if(!a || !f)return;
    f->health=a->dyn_cur[0];f->health_max=a->dyn_base[0];
    f->fatigue=a->dyn_cur[2];f->fatigue_max=a->dyn_base[2];
    f->magicka=a->dyn_cur[1];
    /* MAGIC-STAT-EFFECTS-IN-RULES-72: the record's MODIFIED attributes and skills (base + Fortify - Drain - Damage, not
     * below 0, AW_ActorStat), as OpenMW reads them in every combat formula (getModified: combat.cpp getHitChance 343-344,
     * blockMeleeAttack 109-111, the strength's damage 474 and 499, creaturestats.cpp getEvasion 329-330, the weapon skill):
     * a Fortify, Drain or Damage on a fighter counts from its landing, each step and its end (each comes here,
     * aw_mwhost.c record_onto_sheet), a script's SetStrength or ModAgility too, and at the fight's start (the sheet's
     * load). Before, the sheet kept the base it was made with from the stat block for the whole fight. A creature's skills
     * stay the sheet's (its combat, magic and stealth by specialization; no effect moves a creature's skill), and a record
     * with no stats of its own (none read: every attribute 0) leaves the sheet's. A copy at an event, never per frame. */
    for(i=0;i<8 && !based;i++)based=a->attr_base[i]!=0;
    if(!based)return;
    /* MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68 (v0.0.76): the record's Flee, a script's SetFlee or ModFlee or a persuasion's
     * change in it, is the one the fight weighs (OpenMW 0.53 aicombataction.cpp vanillaRateFlee 463: the actor's Flee
     * now, getModified; the Demoralize and Rally on it are added at the decision, aw_combat.c flee_weighs). Before, the
     * sheet kept the game data's Flee (combat/actors.txt, the creature's base) for the whole fight. Its Fight stays the
     * caller's: every Fight decision reads the record itself (aw_ambient.c aggro, aw_mwhost.c ambient_fight_now). */
    f->flee=a->flee;
    for(i=0;i<8;i++){float v=AW_ActorStat(a,AWA_ATTRIBUTE+i);f->attributes[i]=(unsigned char)(v>255?255:v);}
    if(a->kind==0 && !f->creature)
        for(i=0;i<27;i++){float v=AW_ActorStat(a,AWA_SKILL+i);f->skills[i]=(unsigned char)(v>255?255:v);}
}
static void sheet_values(aw_actor_t *a,const aw_fighter_t *f){
    a->dyn_cur[0]=f->health;if(f->health_max>0)a->dyn_base[0]=f->health_max;
    a->dyn_cur[2]=f->fatigue;if(f->fatigue_max>0)a->dyn_base[2]=f->fatigue_max;
    a->dyn_cur[1]=f->magicka;
}
void AW_ActorSheetToRecord(aw_actor_t *a,const aw_fighter_t *f){
    if(!a || !f)return;
    sheet_values(a,f);
    if(f->dead && !(a->flags&AWL_DEAD))AW_ActorKill(a);
}
void AW_ActorSheetView(const aw_actor_t *a,const aw_fighter_t *f,aw_actor_t *view){
    *view=*a;
    if(!f)return;
    sheet_values(view,f);
    if(f->dead){view->flags|=AWL_DEAD;if(view->dyn_cur[0]>0)view->dyn_cur[0]=0;}   /* as AW_ActorKill leaves it */
}
int AW_ActorSheetLoad(edict_t *e,aw_fighter_t *sheet){
    aw_actor_t *a=NULL;float in[4]={0,0,0,0};unsigned long was=made;
    if(sheet)values_of(sheet,in);
    if(!e || e->free || !sheet || is_player(e) || !is_actor(e) || !(a=AW_ActorHealthRecord(e,1))){
        loads_none++;
        if(aw_actorhealth_trace && e && sheet)aw_actorhealth_trace(AW_SHEET_TRACE_NONE,e,NULL,in,sheet,"engage");
        return 0;
    }
    if(made!=was)made_sheets++;
    AW_ActorRecordToSheet(a,sheet);
    /* marked dead: no fight. A health under 1 not marked yet is a death on its way (a spell's landing: the player's
     * harmful spell starts the fight that then gives the death, aw_mwhost.c AW_MwscriptLand), so it loads */
    if(a->flags&AWL_DEAD){
        loads_dead++;
        if(aw_actorhealth_trace)aw_actorhealth_trace(AW_SHEET_TRACE_DEAD,e,a,in,sheet,"engage");
        return -1;
    }
    loads++;
    if(aw_actorhealth_trace)aw_actorhealth_trace(AW_SHEET_TRACE_LOAD,e,a,in,sheet,"engage");
    return 1;
}
int AW_ActorSheetStore(edict_t *e,const aw_fighter_t *sheet){
    aw_actor_t *a;float before[4];int dead;const char *why=sheet_why?sheet_why:"sync";unsigned long was=made;
    sheet_why=NULL;
    if(!e || e->free || !sheet || is_player(e) || !is_actor(e) || !(a=AW_ActorHealthRecord(e,1)))return 0;
    if(made!=was)made_sheets++;
    dead=(a->flags&AWL_DEAD)!=0;
    before[0]=a->dyn_cur[0];before[1]=a->dyn_cur[1];before[2]=a->dyn_cur[2];before[3]=dead?1.0f:0.0f;
    AW_ActorSheetToRecord(a,sheet);stores++;
    if(aw_actorhealth_trace)aw_actorhealth_trace(AW_SHEET_TRACE_STORE,e,a,before,sheet,why);
    if(a->dyn_cur[0]==before[0] && dead==((a->flags&AWL_DEAD)!=0))return 0;
    if(a->dyn_cur[0]!=a->dyn_base[0])AW_ActorMarkChanged(a);   /* kept: a changed record is never dropped */
    AW_MwvmStateChanged();stores_changed++;
    return 1;
}
int AW_ActorSheetSync(edict_t *e){
    const aw_fighter_t *f=e && !e->free?AW_CombatFighter(e):NULL;
    return f?AW_ActorSheetStore(e,f):0;
}
/* MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76 (aw_actorhealth.h): before the body's dead sheet is stored (aw_combat.c
 * actor_died, whose store finds the record dead and kills nothing). Cost: one record read per body laid down. */
int AW_ActorSavedDeath(edict_t *e){
    aw_actor_t *a;unsigned long was=made;
    if(!e || e->free || is_player(e) || !is_actor(e) || !(a=AW_ActorHealthRecord(e,1)))return 0;
    if(made!=was)made_sheets++;   /* the store after it would have made it */
    if(!AW_ActorKillSaved(a))return 0;
    AW_MwvmStateChanged();
    return 1;
}
