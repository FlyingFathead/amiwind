/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_smite.c: dbg smite on [RADIUS] / off / status (aw_fight.h; ROUTE-WALK-DEBUG-ASSIST-77; docs/COMBAT.md "Automated
 * fights", docs/WAYPOINT_PATHS.md "From a drawn route to a verified one").
 *
 * Debug help for a route walk, never play: while it is on, every actor that fights the player within the radius (the
 * flat distance between the two bodies' sides, as dbg fightallhostiles measures it) dies at once by the game's own
 * death, as by the player's killing blow: aw_combat.c AW_CombatSpellHit at health 0, the player's (OnPCHitMe, its body
 * lying down with what it carries, the fall and the death voice, OnDeath and the dead count, an essential character's
 * message, the crime rules for the player's kill, the fight's end when no enemy is left). Nothing of the body, its loot
 * or the crime rules is its own. Turning it on is a world change made by a command: the save's debug-use mark is set
 * then, once, by the command (SAVE-ANCESTRY-75; never by the frame), and the console says who died, where and how far
 * from the player.
 *
 * COST: off (the default), the executor's frame tests one pointer (aw_exec.c aw_smite_frame, NULL); on, one pass a
 * frame over the fight slots (16 at most), one distance each. A dozen bytes of static state, nothing allocated
 * (docs/performance/DEBUG_COST.md). New Game turns it off (AW_ResetRegister); it is never saved. */
#include <string.h>
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_fight.h"
#include "aw_actors.h"      /* AW_CombatSlotState */
#include "aw_debuguse.h"    /* SAVE-ANCESTRY-75: the debug-use mark */
#include "aw_reset.h"
#include "aw_world.h"

#define SMITE_SLOTS 16      /* the combat layer's fight slots (aw_combat.c FIGHTS) */

static struct {
    int on;
    float radius;            /* map units */
    unsigned long kills;     /* since it was last turned on */
} smite;

static edict_t *player(void){
    edict_t *p;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict) || p->free)return NULL;
    return p;
}
static unsigned long ref_of(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_ref");
    return v && v->_float>=1 && v->_float<=16777215.0f?(unsigned long)v->_float:0;
}
static const char *id_of(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_source_id");
    return v && v->string?pr_strings+v->string:"";
}
static const char *name_of(edict_t *e){
    const char *n=e->v.netname?pr_strings+e->v.netname:"";
    return n[0]?n:id_of(e);
}
/* the flat distance between the two bodies' sides (aw_fight.c gap_between, fightallhostiles' radius) */
static float gap_between(edict_t *a,edict_t *b){
    float dx=b->v.origin[0]-a->v.origin[0],dy=b->v.origin[1]-a->v.origin[1];
    float r=(a->v.maxs[0]>8?a->v.maxs[0]:7.32f)+(b->v.maxs[0]>8?b->v.maxs[0]:7.32f);
    return (float)sqrt(dx*dx+dy*dy)-r;
}
/* where the player stands, as the debug HUD says it: the map, Exterior and its cell and region or Interior and its
 * cell, the local and global XYZ, the facing and tilt; and where the one who died lay */
static void place_words(edict_t *p,edict_t *e,char *out,int size){
    long cx=0,cy=0;char cell[64],view[24],global[64];const char *region=NULL;vec3_t g;int where;
    cell[0]=0;
    AW_FightViewWords(p->v.v_angle,view,sizeof(view));
    if(AW_WorldToSource(sv.name,p->v.origin,g))Q_snprintf(global,sizeof(global),"global %ld %ld %ld",(long)g[0],(long)g[1],
                                                         (long)g[2]);
    else Q_strcpy_bounded(global,"global not known here",sizeof(global));
    where=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
    if(where==1)
        Q_snprintf(out,size,"map %s, Exterior, cell %ld,%ld (%s), the player at local %ld %ld %ld, %s, facing %s; it at "
                   "local %ld %ld %ld",sv.name,cx,cy,region?region:"region unknown",(long)p->v.origin[0],
                   (long)p->v.origin[1],(long)p->v.origin[2],global,view,(long)e->v.origin[0],(long)e->v.origin[1],
                   (long)e->v.origin[2]);
    else
        Q_snprintf(out,size,"map %s, %s, cell \"%s\", the player at local %ld %ld %ld, %s, facing %s; it at local %ld %ld "
                   "%ld",sv.name,where==2?"Interior":"Interior or Exterior not known",where==2?cell:"unknown",
                   (long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],global,view,(long)e->v.origin[0],
                   (long)e->v.origin[1],(long)e->v.origin[2]);
}

/* one pass a frame while on: each living fighter of the player within the radius dies by the game's own death; only
 * while the world runs (not paused, no window holding it), a living player in a game */
static void frame(void){
    edict_t *list[SMITE_SLOTS],*p=player(),*e;int n,i,fights;float gap;char who[64],place[320];unsigned long ref;
    if(!p || sv.paused || AW_PlayerDead() || AW_ModalWorldFrozen())return;
    n=AW_CombatFighterEdicts(list,SMITE_SLOTS);
    for(i=0;i<n;i++){
        e=list[i];
        if(!e || e->free)continue;
        fights=0;AW_CombatTargetOf(e,&fights);
        gap=gap_between(p,e);
        if(!AW_SmiteDue(AW_CombatSlotState(e,NULL),fights,gap,smite.radius))continue;
        Q_strcpy_bounded(who,name_of(e),sizeof(who));ref=ref_of(e);
        if(!AW_CombatSpellHit(e,0.0f,1)){
            Con_Printf("dbg smite: %s (%s, reference %lu) fights the player %.0f away but has no fight sheet: left alive\n",
                       who,id_of(e),ref,gap);
            continue;
        }
        smite.kills++;
        place_words(p,e,place,sizeof(place));
        Con_Printf("dbg smite: %s (%s, reference %lu) fought the player %.0f away: dead by the game's own death (%lu since "
                   "on); at %s\n",who,id_of(e),ref,gap,smite.kills,place);
    }
}
static void arm(void){aw_smite_frame=smite.on?frame:NULL;}
int AW_SmiteOn(void){return smite.on;}

static void smite_command(void){
    char *argv[4],why[96];int argc=0,i,r;float radius=AW_SMITE_RADIUS;
    for(i=1;i<Cmd_Argc() && argc<4;i++)argv[argc++]=Cmd_Argv(i);
    r=AW_SmiteArgs(argc,argv,&radius,why,sizeof(why));
    if(r<0){Con_Printf("dbg smite: REFUSED: %s\nUsage: dbg smite on [RADIUS] / off / status\n",why);return;}
    if(r==AW_SMITE_STATUS){
        if(smite.on)Con_Printf("dbg smite: on: every actor that fights the player within %.0f map units dies at once; %lu "
                               "killed since on\n",smite.radius,smite.kills);
        else Con_Printf("dbg smite: off\n");
        return;
    }
    if(r==AW_SMITE_OFF){
        if(smite.on)Con_Printf("dbg smite: off (%lu killed while on)\n",smite.kills);else Con_Printf("dbg smite: off\n");
        smite.on=0;arm();return;
    }
    if(!smite.on)smite.kills=0;
    AW_DebugUse(AW_DEBUG_USE_WORLD);   /* SAVE-ANCESTRY-75: the debug-use mark: deaths by a command from here on */
    smite.on=1;smite.radius=radius;arm();
    Con_Printf("dbg smite: on: every actor that fights the player within %.0f map units dies at once by the game's own "
               "death (debug help: a walk with it verifies the path, never the play)\n",radius);
}

/* New Game and dbg restartgame turn it off (debug state: a fresh start has none) */
static void smite_reset(int new_game){
    (void)new_game;
    memset(&smite,0,sizeof(smite));
    aw_smite_frame=NULL;
}
static unsigned long smite_digest(void){
    unsigned char s[1];
    s[0]=(unsigned char)smite.on;
    return AW_ResetHash(AW_RESET_SEED,s,sizeof(s));
}
void AW_SmiteInit(void){
    Cmd_AddCommand("aw_smite",smite_command);   /* dbg smite (ROUTE-WALK-DEBUG-ASSIST-77) */
    AW_ResetRegister("debug smite (dbg smite)",smite_reset,smite_digest);
}
