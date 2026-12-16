/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_aimpoint.c: the engine's half of the one aim point (AIM-LEVEL-WALK-CENTRE-MASS-74, aw_aimpoint.h): a target's
 * kind, its record's race and sex, its own scale, its drawn frame and its boxes, read as they are this frame, handed
 * to the rule (aw_aimpoint_rules.c). Its callers: dbg interact's face (aw_interact.c aim_now), the automated fight
 * (aw_fight.c aim_point, every frame), aw_aim actor and follow (aw_aimat.c aimat_view; the stats gym's ring follows
 * its partner through it).
 * A person's race and sex come from its actor record (aw_mwhost.c actor_race, through aw_view_were_race; kept per
 * record there), its race's height from the recipe's race rows (view/parts.txt R, the numbers the parts and the
 * werewolf are drawn at, and the fused models' race height baked in by the builder, tools/npc_geometry.py), read once
 * per race and sex while an aim runs and kept (AIM_RACES rows, about 256 bytes); its scale is the reference's own
 * (the aw_scale field, the scale its model is drawn at, sv_main.c SV_AliasScale). Nothing runs while no automated aim
 * does: no frame hook, no command, no setting. */
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_aimpoint.h"
#include "aw_actor_clip.h"     /* a creature's own box (CREATURE-RACER-BODY-ABOVE-POSITION-69) */
#include "aw_actorstate.h"     /* the actor record's kind */
#include "aw_combat.h"         /* the fight sheet's kind */
#include "aw_inspect.h"        /* the drawn frame's middle (the crosshair's pick box) */
#include "aw_player_parts.h"   /* the recipe's race rows */
#include "aw_tryalloc.h"

/* aw_view.c, set by aw_mwhost.c (actor_race): the race and sex of the record of the actor at an entity; NULL in a
 * fixture without the script host */
extern int (*aw_view_were_race)(int entity,char *race,int capacity,int *female);

static const char *record_id(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_source_id");
    return v && v->string?pr_strings+v->string:"";
}
int AW_AimPointIsCreature(edict_t *e){
    const aw_fighter_t *f;aw_actor_base_t b;int row;
    if(!e)return 0;
    if((f=AW_CombatFighter(e))!=NULL)return f->creature!=0;
    if((row=AW_ActorFind(record_id(e)))!=AW_ACTOR_NONE && AW_ActorBase(row,&b))return b.kind==1;
    return e->v.classname && !strcmp(pr_strings+e->v.classname,"aw_creature");
}

/* the race heights asked so far: race and sex to height (0: no row of it), one read of the recipe per new one */
#define AIM_RACES 8
#define AIM_RACE_ROWS 32
static struct {char race[AW_AIMPOINT_RACE];int female;float height;} aim_races[AIM_RACES];
static int aim_race_count,aim_race_next;
static float race_height_of(const char *race,int female){
    aw_parts_race_scale_t *rows;byte *text;int i,n,mark;float w=1,h=0;
    for(i=0;i<aim_race_count;i++)
        if(aim_races[i].female==(female!=0) && !Q_strcasecmp(aim_races[i].race,(char *)race))return aim_races[i].height;
    if(!(rows=AW_TryMalloc(sizeof(*rows)*AIM_RACE_ROWS)))return 0;   /* nothing kept: asked again */
    mark=Hunk_LowMark();text=COM_LoadHunkFile("view/parts.txt");
    n=text?AW_PartsRaceScales((const char *)text,com_filesize,rows,AIM_RACE_ROWS):0;
    if(!AW_PartsRaceScaleFind(rows,n,race,female,&w,&h))h=0;
    Hunk_FreeToLowMark(mark);free(rows);
    i=aim_race_count<AIM_RACES?aim_race_count++:(aim_race_next++)%AIM_RACES;
    Q_snprintf(aim_races[i].race,sizeof(aim_races[i].race),"%s",race);
    aim_races[i].female=female!=0;aim_races[i].height=h;
    return h;
}

int AW_AimPointOf(edict_t *e,aw_aimpoint_t *out){
    aw_aimpoint_in_t in;float lo[3],hi[3];char race[AW_AIMPOINT_RACE];int n,index,female=0;eval_t *scale;
    memset(&in,0,sizeof(in));
    if(!e || e->free){memset(out,0,sizeof(*out));return 0;}
    n=NUM_FOR_EDICT(e);
    VectorCopy(e->v.origin,in.origin);
    in.kind=AW_AimPointIsCreature(e)?AW_AIMPOINT_CREATURE:AW_AIMPOINT_PERSON;
    in.zmin=e->v.mins[2];in.zmax=e->v.maxs[2];
    if(in.kind==AW_AIMPOINT_CREATURE && AW_CreatureOwnBox(e,lo,hi)){in.zmin=lo[2];in.zmax=hi[2];in.own_box=1;}
    else if(in.zmax-in.zmin<1 && (index=(int)e->v.modelindex)>0 && index<MAX_MODELS && sv.models[index]){
        in.zmin=sv.models[index]->mins[2];in.zmax=sv.models[index]->maxs[2];
    }
    if(in.kind==AW_AIMPOINT_CREATURE){
        if(n<cl.num_entities && AW_InspectFrameCentre(&cl_entities[n],in.frame_centre))in.frame_known=1;
    }else{
        race[0]=0;
        if(aw_view_were_race && aw_view_were_race(n,race,sizeof(race),&female) && race[0]){
            in.race=race;in.female=female;in.race_height=race_height_of(race,female);
        }
        if((scale=GetEdictFieldValue(e,"aw_scale"))!=NULL)in.scale=scale->_float;
    }
    AW_AimPointRule(&in,out);
    return 1;
}
