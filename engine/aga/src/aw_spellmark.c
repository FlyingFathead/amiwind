/* SPDX-License-Identifier: GPL-2.0-or-later
 * The game's own Mark and Recall as they land (aw_spellmark.h, MARK-RECALL-73). Called by the one landing of every
 * effect (aw_mwhost.c AW_MwscriptLandFrom) after it has played the effect's hit look, so a cast spell, a scroll, an
 * enchanted item and a potion act alike. The mark lives in the saved game's named facts (aw_spellmark_rules.c has
 * their form); nothing of it is held here but the counts dbg mark spell prints.
 * DIVINE-ALMSIVI-INTERVENTION-74: Divine and Almsivi Intervention land here too (aw_intervention.h): the same refusal,
 * the same route to the place (AW_SceneSpellRecall); the marker is looked up in the image's table only as one lands. */
#include "quakedef.h"
#include "aw_spellmark.h"
#include "aw_intervention.h"
/* aw_hud.c: the loaded room's stable interior number (_aw_cell_int), 0 when none; declared here, not in quakedef.h,
 * which CHIM world stages key */
long AW_HudRoomNumber(void);
#include "aw_dbgmark.h"
#include "aw_state.h"
#include "aw_story.h"
#include "aw_world.h"
#include "aw_msgbox.h"
#include "aw_levelup.h"

static unsigned long marks_set,recalls,refused,no_mark,elsewhere,not_possible;

static int facts_read(int32_t v[AW_SPELLMARK_FACTS]) {
    int i;
    for(i=0;i<AW_SPELLMARK_FACTS;i++){
        v[i]=0;
        if(!aw_state_fact_get || !aw_state_fact_get(AW_SpellMarkFactName(i),&v[i]))v[i]=0;
    }
    return aw_state_fact_get!=NULL;
}
/* 1 a mark, 0 none, -1 its facts are damaged (read as none) */
static int mark_read(aw_spellmark_t *m) {
    int32_t v[AW_SPELLMARK_FACTS];
    memset(m,0,sizeof(*m));
    if(!facts_read(v))return 0;
    return AW_SpellMarkUnpack(v,m);
}
int AW_SpellMarkGet(aw_spellmark_t *m) {return mark_read(m)==1;}
/* one fact set only when it changes; a fact of 0 that is not there is not made */
static int fact_put(int i,int32_t value) {
    int32_t old;const char *id=AW_SpellMarkFactName(i);
    if(!aw_state_fact_get(id,&old)){if(!value)return 1;}
    else if(old==value)return 1;
    return aw_state_fact_set(id,value);
}
/* the kind goes to 0 first and is set last: a write the named facts cannot hold leaves no mark, never a half one */
static int mark_store(const aw_spellmark_t *m) {
    int32_t v[AW_SPELLMARK_FACTS];int i;
    if(!aw_state_fact_get || !aw_state_fact_set || !AW_SpellMarkPack(m,v))return 0;
    if(!fact_put(0,0))return 0;
    for(i=1;i<AW_SPELLMARK_FACTS;i++)if(!fact_put(i,v[i]))return 0;
    return fact_put(0,v[0]);
}
/* the place the player stands now: the same place dbg mark takes (aw_dbgmark.c AW_DbgMarkPlace) */
static int place_now(aw_spellmark_t *m) {
    aw_dbgmark_t d;edict_t *p=sv.active && svs.maxclients==1 && svs.clients?svs.clients[0].edict:NULL;
    memset(m,0,sizeof(*m));memset(&d,0,sizeof(d));
    if(!p || !AW_DbgMarkPlace(p,&d))return 0;
    Q_strcpy_bounded(m->map,d.map,sizeof(m->map));
    if(d.global){m->kind=AW_SPELLMARK_OUTDOORS;VectorCopy(d.ground,m->point);}
    else{m->kind=AW_SPELLMARK_ROOM;VectorCopy(d.point,m->point);}
    m->yaw=d.yaw;m->pitch=d.pitch;
    return 1;
}
/* the game's line sTeleportDisabled, as a timed notice (OpenMW: messageBox) */
static void teleport_disabled_notice(void) {
    static char line[96];
    /* from the user's own masters (tools/prepare_levelup.py TEXTS): Tribunal and Bloodmoon hold it, Morrowind.esm does
     * not, so a build of the base game alone shows the expansions' wording */
    if(!line[0] && (!AW_LevelupGameText("sTeleportDisabled",line,sizeof(line)) || !line[0]))
        Q_strcpy_bounded(line,"Teleportation magic does not work here.",sizeof(line));
    AW_MsgBoxShow(line,NULL,0);
}
static const char *effect_name(int effect) {return effect==AW_EFFECT_MARK?"Mark":"Recall";}
int AW_SpellMarkLand(int effect,int on_player,int by_player) {
    aw_spellmark_t m;int has=mark_read(&m)==1;
    switch(AW_SpellMarkAction(effect,on_player,AW_ControlAllowed(AW_CONTROL_TELEPORTING),has)){
    case AW_SPELLMARK_INVALID:
        elsewhere++;Con_DPrintf("Spell: %s acts on the player alone; nothing happens\n",effect_name(effect));
        return 0;
    case AW_SPELLMARK_REFUSED:
        refused++;
        Con_DPrintf("Spell: %s refused: a script has disabled teleporting%s\n",effect_name(effect),by_player?" (told)":"");
        if(by_player)teleport_disabled_notice();
        return 1;
    case AW_SPELLMARK_DO_MARK:
        if(!place_now(&m) || !mark_store(&m)){
            not_possible++;Con_DPrintf("Spell: Mark could not keep this place (map %s)\n",sv.name);return 1;}
        marks_set++;
        Con_DPrintf("Spell: Mark kept: map %s %s %.1f %.1f %.1f, facing %.1f tilt %.1f\n",m.map,
                    m.kind==AW_SPELLMARK_OUTDOORS?"outdoors, original":"room",(double)m.point[0],(double)m.point[1],
                    (double)m.point[2],(double)m.yaw,(double)m.pitch);
        return 1;
    case AW_SPELLMARK_NO_MARK:
        no_mark++;Con_DPrintf("Spell: Recall without a mark; nothing happens\n");
        return 1;
    case AW_SPELLMARK_DO_RECALL:
        if(!AW_SceneSpellRecall(m.kind==AW_SPELLMARK_OUTDOORS?m.point:NULL,m.map,m.point,m.yaw,m.pitch)){
            not_possible++;
            Con_DPrintf("Spell: Recall not possible now (a load runs, the story holds the player, or map %s is not on "
                        "this disk)\n",m.map);
            return 1;
        }
        recalls++;Con_DPrintf("Spell: Recall to the mark: map %s\n",m.map);
        return 1;
    default:
        return 0;
    }
}
void AW_SpellMarkReport(void) {
    aw_spellmark_t m;int state=mark_read(&m);
    if(state==1)Con_Printf("The game's mark (the Mark spell): map %s %s %.1f %.1f %.1f, facing %.1f tilt %.1f; kept in the saved game.\n",
                           m.map,m.kind==AW_SPELLMARK_OUTDOORS?"outdoors, original":"room",(double)m.point[0],
                           (double)m.point[1],(double)m.point[2],(double)m.yaw,(double)m.pitch);
    else Con_Printf("The game's mark (the Mark spell): none%s.\n",state<0?" (its saved facts are damaged)":"");
    Con_Printf("Teleporting %s by the scripts. Since the start: %lu marks kept, %lu recalls, %lu refused, %lu recalls "
               "without a mark, %lu on someone else, %lu not possible.\n",
               AW_ControlAllowed(AW_CONTROL_TELEPORTING)?"allowed":"disabled",marks_set,recalls,refused,no_mark,elsewhere,
               not_possible);
    AW_SpellInterventionReport();
}

/* ---- Divine and Almsivi Intervention (aw_intervention.h, DIVINE-ALMSIVI-INTERVENTION-74) ---- */
static unsigned long interventions,interventions_refused,interventions_none,interventions_not_held,
                     interventions_elsewhere,interventions_not_possible;
static const char *intervention_name(int effect) {
    return effect==AW_EFFECT_DIVINE_INTERVENTION?"Divine Intervention":"Almsivi Intervention";
}
/* the marker of KIND ('D' or 'T') from where the player stands now, into M (HOW: by the ring, the room, the district;
 * WHERE: the place searched from, in words, as the debug HUD shows it): its index, -1 none found or the place unknown,
 * -2 no table in this image. The place is the debug HUD's (aw_hud.c AW_HudPlayerCell: an exterior grid cell, a
 * presented district's included, or an interior's stable number, _aw_cell_int). The table is opened, read and closed
 * here: nothing of it is kept. */
static int intervention_find(int kind,aw_intervention_marker_t *m,int *how,char *where,int size) {
    FILE *f=NULL;long base,x=0,y=0,room=0,used=0;int found,cell;char id[64];const char *region;
    memset(m,0,sizeof(*m));*how=0;
    cell=AW_HudPlayerCell(&x,&y,id,sizeof(id),&region);
    if(cell==1)snprintf(where,size,"CELL %ld,%ld",x,y);
    else if(cell==2){room=AW_HudRoomNumber();snprintf(where,size,"INT %ld %s",room,id);}
    else{snprintf(where,size,"an unknown place (map %s)",sv.active?sv.name:"-");return -1;}
    if(COM_FOpenFile(AW_INTERVENTION_FILE,&f)<0 || !f)return -2;
    base=ftell(f);
    found=AW_InterventionFind(f,base,kind,cell==1,x,y,room,m,how,&used);
    fclose(f);
    if(*how==AW_INTERVENTION_BY_DISTRICT)snprintf(where,size,"CELL %ld,%ld (district INT %ld)",x,y,used);
    return found;
}
static const char *intervention_how(int how) {
    return how==AW_INTERVENTION_BY_RING?"the nearest ring of cells":how==AW_INTERVENTION_BY_DISTRICT?
           "the district's doors":how==AW_INTERVENTION_BY_ROOM?"the room's doors":"-";
}
int AW_SpellInterventionLand(int effect,int on_player,int by_player) {
    aw_intervention_marker_t m;int how,found;char where[96];const char *name=intervention_name(effect);
    switch(AW_InterventionAction(effect,on_player,AW_ControlAllowed(AW_CONTROL_TELEPORTING))){
    case AW_INTERVENTION_INVALID:
        interventions_elsewhere++;Con_DPrintf("Spell: %s acts on the player alone; nothing happens\n",name);
        return 0;
    case AW_INTERVENTION_REFUSED:
        interventions_refused++;
        Con_DPrintf("Spell: %s refused: a script has disabled teleporting%s\n",name,by_player?" (told)":"");
        if(by_player)teleport_disabled_notice();
        return 1;
    case AW_INTERVENTION_GO:
        break;
    default:
        return 0;
    }
    found=intervention_find(AW_InterventionKind(effect),&m,&how,where,sizeof(where));
    if(found==-2){
        interventions_none++;
        Con_DPrintf("Spell: %s: this image has no %s (or it is damaged); nothing happens\n",name,AW_INTERVENTION_FILE);
        return 1;
    }
    if(found<0){   /* OpenMW teleportToClosestMarker: no marker found, nothing happens */
        interventions_none++;Con_DPrintf("Spell: %s from %s: no marker reached; nothing happens\n",name,where);
        return 1;
    }
    if(!strcmp(m.map,"-")){
        interventions_not_held++;
        Con_DPrintf("Spell: %s from %s leads to %s (marker %lu), a place this image does not hold; nothing happens\n",
                    name,where,m.cell,m.reference);
        return 1;
    }
    if(!AW_SceneSpellRecall(strcmp(m.map,"global")?NULL:m.point,m.map,m.point,m.yaw,0)){
        interventions_not_possible++;
        Con_DPrintf("Spell: %s not possible now (a load runs, the story holds the player, or map %s is not on this "
                    "disk)\n",name,m.map);
        return 1;
    }
    interventions++;
    AW_MwscriptArrivalFlash();   /* OpenMW's VFX_Summon_end on the player once he is there (aw_mwhost.c) */
    Con_DPrintf("Spell: %s from %s by %s: to %s (marker %lu)\n",name,where,intervention_how(how),m.cell,m.reference);
    return 1;
}
void AW_SpellInterventionReport(void) {
    static const int effects[2]={AW_EFFECT_DIVINE_INTERVENTION,AW_EFFECT_ALMSIVI_INTERVENTION};
    aw_intervention_marker_t m;int how,found,i;char where[96];
    for(i=0;i<2;i++){
        found=intervention_find(AW_InterventionKind(effects[i]),&m,&how,where,sizeof(where));
        if(found==-2)Con_Printf("%s from here: this image has no %s.\n",intervention_name(effects[i]),AW_INTERVENTION_FILE);
        else if(found<0)Con_Printf("%s from %s: no marker reached (nothing would happen).\n",intervention_name(effects[i]),
                                   where);
        else Con_Printf("%s from %s by %s: to %s (marker %lu, map %s %.1f %.1f %.1f, facing %.1f)%s.\n",
                        intervention_name(effects[i]),where,intervention_how(how),m.cell,m.reference,m.map,
                        (double)m.point[0],(double)m.point[1],(double)m.point[2],(double)m.yaw,
                        strcmp(m.map,"-")?"":", a place this image does not hold");
    }
    Con_Printf("Since the start: %lu interventions, %lu refused, %lu with no marker or table, %lu to a place not held, "
               "%lu on someone else, %lu not possible.\n",interventions,interventions_refused,interventions_none,
               interventions_not_held,interventions_elsewhere,interventions_not_possible);
}
