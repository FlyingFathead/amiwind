/* SPDX-License-Identifier: GPL-2.0-or-later
 * The game's own Mark and Recall as they land (aw_spellmark.h, MARK-RECALL-73). Called by the one landing of every
 * effect (aw_mwhost.c AW_MwscriptLandFrom) after it has played the effect's hit look, so a cast spell, a scroll, an
 * enchanted item and a potion act alike. The mark lives in the saved game's named facts (aw_spellmark_rules.c has
 * their form); nothing of it is held here but the counts dbg mark spell prints and the last travel spell's record
 * (aw_spellmark.h), which its verdict judges the place the player stands now against.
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
#include "aw_ambient.h"

static unsigned long marks_set,recalls,refused,no_mark,elsewhere,not_possible;
/* the last travel spell that landed on the player (aw_spellmark.h): what dbg mark spell judges the place now against;
 * never read back by a landing (the mark is the saved game's, read from its facts each time) */
static aw_spelltrip_t trip;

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
static edict_t *the_player(void) {return sv.active && svs.maxclients==1 && svs.clients?svs.clients[0].edict:NULL;}
/* the place the player stands now: the same place dbg mark takes (aw_dbgmark.c AW_DbgMarkPlace), with the origin in
 * the map's own units and the cell in words for the last travel spell's lines */
static int place_read(aw_spellplace_t *pl) {
    aw_dbgmark_t d;edict_t *p=the_player();aw_spellmark_t *m=&pl->at;
    memset(pl,0,sizeof(*pl));memset(&d,0,sizeof(d));
    if(!p || !AW_DbgMarkPlace(p,&d))return 0;
    Q_strcpy_bounded(m->map,d.map,sizeof(m->map));
    if(d.global){m->kind=AW_SPELLMARK_OUTDOORS;VectorCopy(d.ground,m->point);}
    else{m->kind=AW_SPELLMARK_ROOM;VectorCopy(d.point,m->point);}
    m->yaw=d.yaw;m->pitch=d.pitch;
    VectorCopy(d.point,pl->local);
    Q_strcpy_bounded(pl->words,d.place,sizeof(pl->words));
    return 1;
}
/* the record of a travel spell that landed on the player, standing at FROM */
static void trip_begin(int effect,int result,const aw_spellplace_t *from) {
    memset(&trip,0,sizeof(trip));
    trip.effect=effect;trip.result=result;trip.left_behind=-1;trip.from=*from;
}
/* a spell's travel takes nobody (OpenMW ActionTeleport with teleportFollowers false): the followers it leaves, named */
static void trip_sent(const aw_spellmark_t *to,const char *words,unsigned long marker,const char *name) {
    trip.result=AW_SPELLTRIP_SENT;trip.to=*to;trip.marker=marker;
    Q_strcpy_bounded(trip.to_words,words,sizeof(trip.to_words));
    trip.left_behind=the_player()?AW_AmbientFollowersRead(the_player(),name):-1;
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
    aw_spellmark_t m;aw_spellplace_t here;int has=mark_read(&m)==1;
    if(!on_player || !place_read(&here))memset(&here,0,sizeof(here));   /* the place as it lands, for the record */
    switch(AW_SpellMarkAction(effect,on_player,AW_ControlAllowed(AW_CONTROL_TELEPORTING),has)){
    case AW_SPELLMARK_INVALID:
        elsewhere++;Con_DPrintf("Spell: %s acts on the player alone; nothing happens\n",effect_name(effect));
        return 0;
    case AW_SPELLMARK_REFUSED:
        refused++;trip_begin(effect,AW_SPELLTRIP_REFUSED,&here);
        Con_DPrintf("Spell: %s refused: a script has disabled teleporting%s\n",effect_name(effect),by_player?" (told)":"");
        if(by_player)teleport_disabled_notice();
        return 1;
    case AW_SPELLMARK_DO_MARK:
        m=here.at;
        if(m.kind==AW_SPELLMARK_NONE || !mark_store(&m)){
            not_possible++;trip_begin(effect,AW_SPELLTRIP_NOT_KEPT,&here);
            Con_DPrintf("Spell: Mark could not keep this place (map %s)\n",sv.name);return 1;}
        marks_set++;trip_begin(effect,AW_SPELLTRIP_KEPT,&here);
        Con_DPrintf("Spell: Mark kept: map %s %s %.1f %.1f %.1f, facing %.1f tilt %.1f\n",m.map,
                    m.kind==AW_SPELLMARK_OUTDOORS?"outdoors, original":"room",(double)m.point[0],(double)m.point[1],
                    (double)m.point[2],(double)m.yaw,(double)m.pitch);
        return 1;
    case AW_SPELLMARK_NO_MARK:
        no_mark++;trip_begin(effect,AW_SPELLTRIP_NO_MARK,&here);
        Con_DPrintf("Spell: Recall without a mark; nothing happens\n");
        return 1;
    case AW_SPELLMARK_DO_RECALL:
        trip_begin(effect,AW_SPELLTRIP_NOT_POSSIBLE,&here);
        if(!AW_SceneSpellRecall(m.kind==AW_SPELLMARK_OUTDOORS?m.point:NULL,m.map,m.point,m.yaw,m.pitch)){
            not_possible++;
            Con_DPrintf("Spell: Recall not possible now (a load runs, the story holds the player, or map %s is not on "
                        "this disk)\n",m.map);
            return 1;
        }
        recalls++;trip_sent(&m,"the mark",0,"Recall");
        Con_DPrintf("Spell: Recall to the mark: map %s\n",m.map);
        return 1;
    default:
        return 0;
    }
}
static const char *trip_effect_name(int effect) {
    return effect==AW_EFFECT_MARK?"Mark":effect==AW_EFFECT_RECALL?"Recall":
           effect==AW_EFFECT_DIVINE_INTERVENTION?"Divine Intervention":"Almsivi Intervention";
}
/* a kept place in words: "map M outdoors, original X Y Z" or "map M room X Y Z", with the facing */
static void kept_words(char *out,int size,const aw_spellmark_t *m) {
    snprintf(out,size,"map %s %s %.1f %.1f %.1f, facing %.1f",m->map,
             m->kind==AW_SPELLMARK_OUTDOORS?"outdoors, original":"room",(double)m->point[0],(double)m->point[1],
             (double)m->point[2],(double)m->yaw);
}
/* a place the player stood in words: the kept place, outdoors the map's own units too, the tilt and the cell */
static void place_words(char *out,int size,const aw_spellplace_t *pl) {
    char kept[128];
    if(pl->at.kind==AW_SPELLMARK_NONE){snprintf(out,size,"a place not read");return;}
    kept_words(kept,sizeof(kept),&pl->at);
    if(pl->at.kind==AW_SPELLMARK_OUTDOORS)
        snprintf(out,size,"%s tilt %.1f (local %.1f %.1f %.1f), at %s",kept,(double)pl->at.pitch,(double)pl->local[0],
                 (double)pl->local[1],(double)pl->local[2],pl->words);
    else snprintf(out,size,"%s tilt %.1f, at %s",kept,(double)pl->at.pitch,pl->words);
}
/* dbg mark spell's last lines: the last travel spell, its verdict on the place now, the followers here */
static void trip_report(void) {
    aw_spellplace_t now;aw_spellmark_t mark;float across,up,a,u;int verdict,same,followers;
    char from[256],to[160],at[256];const aw_spellmark_t *goal;
    if(!trip.effect)Con_Printf("Last travel spell: none since the start.\n");
    else{
        place_words(from,sizeof(from),&trip.from);
        if(trip.result==AW_SPELLTRIP_SENT){
            char left[48],marker[32];
            kept_words(to,sizeof(to),&trip.to);
            if(trip.left_behind<0)snprintf(left,sizeof(left),"not read");else snprintf(left,sizeof(left),"%d",trip.left_behind);
            if(trip.marker)snprintf(marker,sizeof(marker)," (marker %lu)",trip.marker);else marker[0]=0;
            Con_Printf("Last travel spell: %s from %s: sent to %s%s, %s; followers left behind: %s.\n",
                       trip_effect_name(trip.effect),from,trip.to_words,marker,to,left);
        }else if(trip.result==AW_SPELLTRIP_KEPT){
            /* the mark now, read from the saved game's facts: the place it kept, unless a later load changed it */
            same=mark_read(&mark)==1 && AW_SpellPlaceApart(&trip.from.at,&mark,&a,&u) && a<0.1f && fabs(u)<0.1f;
            Con_Printf("Last travel spell: Mark from %s: %s; the game's mark is %s.\n",from,
                       AW_SpellTripResultWords(trip.result),same?"that place":"another place now");
        }else if(trip.result==AW_SPELLTRIP_NOT_HELD && trip.marker)
            Con_Printf("Last travel spell: %s from %s: to %s (marker %lu), %s.\n",trip_effect_name(trip.effect),from,
                       trip.to_words,trip.marker,AW_SpellTripResultWords(trip.result));
        else Con_Printf("Last travel spell: %s from %s: %s.\n",trip_effect_name(trip.effect),from,
                        AW_SpellTripResultWords(trip.result));
        place_read(&now);
        verdict=AW_SpellTripVerdict(&trip,&now.at,&across,&up);
        place_words(at,sizeof(at),&now);
        goal=trip.result==AW_SPELLTRIP_SENT?&trip.to:&trip.from.at;
        same=AW_SpellPlaceApart(goal,&now.at,&a,&u);
        if(verdict==AW_SPELLTRIP_V_UNKNOWN)
            Con_Printf("Last travel spell, the place now: %s: verdict: %s.\n",at,AW_SpellTripVerdictWords(verdict));
        else if(!same)
            Con_Printf("Last travel spell, the place now: %s: verdict: %s (another room or land).\n",at,
                       AW_SpellTripVerdictWords(verdict));
        else Con_Printf("Last travel spell, the place now: %s: verdict: %s (%.1f across, %.1f up, within %.0f).\n",at,
                        AW_SpellTripVerdictWords(verdict),(double)across,(double)up,
                        (double)(goal->kind==AW_SPELLMARK_ROOM?AW_SPELLTRIP_REACH_ROOM:AW_SPELLTRIP_REACH_OUTDOORS));
    }
    followers=the_player()?AW_AmbientFollowersRead(the_player(),NULL):-1;
    if(followers<0)Con_Printf("Followers with you on this map: not read (its actors are not set up yet).\n");
    else Con_Printf("Followers with you on this map: %d.\n",followers);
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
    trip_report();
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
    aw_intervention_marker_t m;aw_spellplace_t here;aw_spellmark_t to;int how,found;char where[96];
    const char *name=intervention_name(effect);
    if(!on_player || !place_read(&here))memset(&here,0,sizeof(here));   /* the place as it lands, for the record */
    switch(AW_InterventionAction(effect,on_player,AW_ControlAllowed(AW_CONTROL_TELEPORTING))){
    case AW_INTERVENTION_INVALID:
        interventions_elsewhere++;Con_DPrintf("Spell: %s acts on the player alone; nothing happens\n",name);
        return 0;
    case AW_INTERVENTION_REFUSED:
        interventions_refused++;trip_begin(effect,AW_SPELLTRIP_REFUSED,&here);
        Con_DPrintf("Spell: %s refused: a script has disabled teleporting%s\n",name,by_player?" (told)":"");
        if(by_player)teleport_disabled_notice();
        return 1;
    case AW_INTERVENTION_GO:
        break;
    default:
        return 0;
    }
    trip_begin(effect,AW_SPELLTRIP_NO_MARKER,&here);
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
    trip.marker=m.reference;Q_strcpy_bounded(trip.to_words,m.cell,sizeof(trip.to_words));
    if(!strcmp(m.map,"-")){
        interventions_not_held++;trip.result=AW_SPELLTRIP_NOT_HELD;
        Con_DPrintf("Spell: %s from %s leads to %s (marker %lu), a place this image does not hold; nothing happens\n",
                    name,where,m.cell,m.reference);
        return 1;
    }
    trip.result=AW_SPELLTRIP_NOT_POSSIBLE;
    if(!AW_SceneSpellRecall(strcmp(m.map,"global")?NULL:m.point,m.map,m.point,m.yaw,0)){
        interventions_not_possible++;
        Con_DPrintf("Spell: %s not possible now (a load runs, the story holds the player, or map %s is not on this "
                    "disk)\n",name,m.map);
        return 1;
    }
    interventions++;
    /* the marker as a kept place: outdoors ("global") the original coordinates of the feet, else the room's units */
    memset(&to,0,sizeof(to));to.kind=strcmp(m.map,"global")?AW_SPELLMARK_ROOM:AW_SPELLMARK_OUTDOORS;
    Q_strcpy_bounded(to.map,m.map,sizeof(to.map));VectorCopy(m.point,to.point);to.yaw=m.yaw;
    trip_sent(&to,m.cell,m.reference,name);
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
