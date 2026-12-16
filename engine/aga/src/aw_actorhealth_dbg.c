/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg actorstate (ACTOR-HEALTH-STATES-74): an actor's health, magicka, fatigue and death as each store holds them, read
 * directly: its live record (aw_actorstate.c AW_ActorGet, nothing made), its fight slot's sheet (aw_combat.c
 * AW_CombatFighter and AW_CombatSlotState), and its entity's own health field and deadflag (the player's stores, never
 * filled for an actor); then what the one reading answers (aw_actorhealth.c: only the reads that make no record) and the
 * AI package a script reads (the ambient tables' answer, none for a dead actor, as aw_mwhost.c host_ai_package). The
 * counts: the frame number (two counts apart give the cost per frame), the reading's reads and searches, the fight
 * sheet's loads and stores, and the records a read made (a script's
 * actor function, AW_ActorVitals). The trace: every load and every store of a fight sheet, with its reason.
 *
 * Nothing here writes a record or a sheet. Off by default: the readout runs only when asked; the trace hook is NULL
 * until `trace on`, then one call per load and store: a line per load, per store but the frame's, and per frame's store
 * that changed the record or is the first after a load. Its memory: MAX_EDICTS bytes (the first-store marks). */
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"

/* declared by their callers: aw_combat.h and aw_actorstate.h are keyed by the CHIM world stage */
void AW_CombatSheetCounts(unsigned long out[3]);
void AW_MwscriptActorsMade(unsigned long out[2]);
int AW_CombatSlotState(edict_t *e,float *health);
void AW_ActorHealthDbgInit(void);
int AW_AmbientAiPackage(struct edict_s *e,int *done);   /* aw_ambient.h */

static unsigned long ref_of(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_ref");
    return v && v->_float>=1 && v->_float<=16777215.0f?(unsigned long)v->_float:0;
}
static const char *class_of(const edict_t *e){return e->v.classname?pr_strings+e->v.classname:"-";}
static int is_being(const edict_t *e){
    const char *c=class_of(e);
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature") || !strcmp(c,"aw_corpse");
}
static int number(const char *s,unsigned long *out){
    unsigned long n=0;
    if(!*s)return 0;
    for(;*s;s++){if(*s<'0' || *s>'9' || n>16777215UL)return 0;n=n*10+(unsigned long)(*s-'0');}
    *out=n;return 1;
}

/* ---- the readout ---- */
static void record_line(unsigned long ref){
    aw_actor_t *a=AW_ActorStateReady()?AW_ActorGet((uint32_t)ref,AW_ACTOR_NONE,0):NULL;
    if(!AW_ActorStateReady()){Con_Printf("actorstate %lu record none (no actor table)\n",ref);return;}
    if(!a){Con_Printf("actorstate %lu record none (unchanged since the game data)\n",ref);return;}
    Con_Printf("actorstate %lu record health %.1f of %.1f magicka %.1f of %.1f fatigue %.1f of %.1f dead %d died %d "
               "changed %d combat %d\n",ref,a->dyn_cur[0],a->dyn_base[0],a->dyn_cur[1],a->dyn_base[1],a->dyn_cur[2],
               a->dyn_base[2],(a->flags&AWL_DEAD)!=0,(a->flags&AWL_DIED)!=0,(a->flags&AWL_CHANGED)!=0,
               (a->flags&AWL_COMBAT)!=0);
}
static void entity_lines(edict_t *e,unsigned long ref){
    const aw_fighter_t *f=AW_CombatFighter(e);int state=AW_CombatSlotState(e,NULL);
    eval_t *id=GetEdictFieldValue(e,"aw_source_id");
    Con_Printf("actorstate %lu entity %d %s %s \"%s\" at %.0f %.0f %.0f health field %.1f deadflag %.0f\n",ref,
               NUM_FOR_EDICT(e),class_of(e),id && id->string?pr_strings+id->string:"-",
               e->v.netname?pr_strings+e->v.netname:"-",e->v.origin[0],e->v.origin[1],e->v.origin[2],e->v.health,
               e->v.deadflag);
    if(!f)Con_Printf("actorstate %lu slot %d none (not fighting)\n",ref,state);
    else Con_Printf("actorstate %lu slot %d sheet health %.1f of %.1f magicka %.1f fatigue %.1f of %.1f dead %d\n",ref,
                    state,f->health,f->health_max,f->magicka,f->fatigue,f->fatigue_max,f->dead?1:0);
    /* the one reading's answer: only its reads that make no record (AW_ActorVitals would make one) */
    Con_Printf("actorstate %lu reading dead %d alive %d hurt %d share %d\n",ref,AW_ActorIsDead(e),AW_ActorIsAlive(e),
               AW_ActorHurt(e),AW_ActorHealthPercent(e));
    {   /* the AI package a script's GetCurrentAIPackage and GetAIPackageDone read (aw_mwhost.c host_ai_package): the
         * ambient tables' answer, and none (-1) for a dead actor by the one reading
         * (NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74) */
        int done=0,current=e==sv_player?-1:AW_AmbientAiPackage(e,&done);
        Con_Printf("actorstate %lu package %d done %d, a script reads %d\n",ref,current,done,
                   e==sv_player || AW_ActorIsDead(e)?-1:current);
    }
}
static void show(edict_t *e,unsigned long ref){
    record_line(ref);
    if(e)entity_lines(e,ref);
    else Con_Printf("actorstate %lu entity none (not loaded here)\n",ref);
}
extern int host_framecount;   /* host.c: the frames so far, for the counts per frame */
static void counts(void){
    unsigned long r[5],m[2],s[5],c[3],w[2];
    AW_ActorHealthCounts(r);AW_ActorHealthMadeCounts(m);AW_ActorSheetCounts(s);AW_CombatSheetCounts(c);
    AW_MwscriptActorsMade(w);
    Con_Printf("actorstate counts frame %d | reads %lu hits %lu searches %lu notable %lu | records made by the reading "
               "%lu (by a "
               "read %lu, by a fight %lu) by the scripts %lu (by a read %lu) | sheets loaded %lu none %lu dead %lu "
               "stored %lu changed %lu | fights loaded %lu stored %lu refused %lu\n",host_framecount,r[0],r[1],r[2],r[4],r[3],m[0],m[1],
               w[0],w[1],s[0],s[1],s[2],s[3],s[4],c[0],c[1],c[2]);
}

/* ---- the trace ---- */
static unsigned char fresh[MAX_EDICTS];   /* 1: loaded, its first frame's store not shown yet */
static void trace(int what,struct edict_s *e,const aw_actor_t *a,const float before[4],const aw_fighter_t *f,
                  const char *why){
    int n=NUM_FOR_EDICT(e),in=n>0 && n<MAX_EDICTS;unsigned long ref=ref_of(e);
    if(what==AW_SHEET_TRACE_STORE){
        int dead=a && (a->flags&AWL_DEAD)!=0,frame=!strcmp(why,"frame"),first=frame && in && fresh[n];
        int changed=a && (a->dyn_cur[0]!=before[0] || a->dyn_cur[1]!=before[1] || a->dyn_cur[2]!=before[2] ||
                          dead!=(before[3]!=0));
        if(frame && !changed && !first)return;
        if(first)fresh[n]=0;
        Con_Printf("actorstate trace %lu t %.2f store %s%s: sheet %.1f of %.1f magicka %.1f fatigue %.1f dead %d | record "
                   "%.1f %.1f %.1f dead %d -> %.1f %.1f %.1f dead %d\n",ref,sv.time,why,first?" (the first after its load)":"",
                   f->health,f->health_max,f->magicka,f->fatigue,f->dead?1:0,before[0],before[1],before[2],before[3]!=0,
                   a?a->dyn_cur[0]:0,a?a->dyn_cur[1]:0,a?a->dyn_cur[2]:0,dead);
        return;
    }
    if(in)fresh[n]=what==AW_SHEET_TRACE_LOAD;
    if(what==AW_SHEET_TRACE_NONE){
        Con_Printf("actorstate trace %lu t %.2f load: no record, the caller's sheet stands (health %.1f magicka %.1f "
                   "fatigue %.1f)\n",ref,sv.time,before[0],before[1],before[2]);
        return;
    }
    Con_Printf("actorstate trace %lu t %.2f load%s: incoming sheet %.1f %.1f %.1f | record %.1f of %.1f magicka %.1f "
               "fatigue %.1f of %.1f -> sheet %.1f of %.1f magicka %.1f fatigue %.1f of %.1f\n",ref,sv.time,
               what==AW_SHEET_TRACE_DEAD?" refused (the record is dead)":"",before[0],before[1],before[2],a->dyn_cur[0],
               a->dyn_base[0],a->dyn_cur[1],a->dyn_cur[2],a->dyn_base[2],f->health,f->health_max,f->magicka,f->fatigue,
               f->fatigue_max);
}

static void usage(void){
    Con_Printf("dbg actorstate [REF / fights / counts / trace on/off]: an actor's health, magicka, fatigue and death in "
               "its record, its fight sheet and its entity, and the AI package a script reads, read directly (nothing "
               "written); no argument: the actor under the crosshair\n");
}
static void command(void){
    char *w=Cmd_Argc()>1?Cmd_Argv(1):"";unsigned long ref;int i;edict_t *e;
    if(!Q_strcasecmp(w,"counts")){counts();return;}
    if(!Q_strcasecmp(w,"trace")){
        char *v=Cmd_Argc()>2?Cmd_Argv(2):"";
        if(!Q_strcasecmp(v,"on") || (!*v && !aw_actorhealth_trace)){memset(fresh,0,sizeof(fresh));aw_actorhealth_trace=trace;}
        else if(!Q_strcasecmp(v,"off") || !*v)aw_actorhealth_trace=NULL;
        else{usage();return;}
        Con_Printf("actorstate trace %s\n",aw_actorhealth_trace?"on":"off");
        return;
    }
    if(!sv.active || !sv_player){Con_Printf("actorstate: no game running\n");return;}
    if(!Q_strcasecmp(w,"fights")){
        edict_t *fighting[AW_COMBAT_FIGHTERS_MAX];int n=AW_CombatFighterEdicts(fighting,AW_COMBAT_FIGHTERS_MAX);
        Con_Printf("actorstate fights %d\n",n);
        for(i=0;i<n;i++)if(!fighting[i]->free)show(fighting[i],ref_of(fighting[i]));
        return;
    }
    if(!*w){
        if(!(e=AW_NPCTargetReach(sv_player,sv_player->v.v_angle,4096)) || !is_being(e)){
            Con_Printf("actorstate: no actor under the crosshair\n");usage();return;
        }
        show(e,ref_of(e));
        return;
    }
    if(!number(w,&ref) || !ref){usage();return;}
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(!e->free && is_being(e) && ref_of(e)==ref){show(e,ref);return;}
    }
    show(NULL,ref);
}
void AW_ActorHealthDbgInit(void){
    Cmd_AddCommand("aw_actorstate",command);
}
