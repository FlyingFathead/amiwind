/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg animkit (aw_animkit, docs/ANIMKIT.md): the animation kit's debug
 * console. on/off switches the walk/run/swim selection by speed (off: movers
 * play their idle frames, the previous method); list shows the groups of the
 * actor under the crosshair and Morrowind's whole group table; play forces one
 * group on that actor until stop; speed scales every kit playback rate.
 * The animation stage (SKEL-ANIM-STAGE-52): play also takes any group of a
 * skeletal actor's shared table by name (AW_SkelGroup), groups lists them,
 * cycle plays every group one after another, stage lines a cast of skeletal
 * actors up in front of the player (a man, a woman, a beast, a guard with his
 * torch, an armed actor) for cycle all.
 * Not saved (the cvar aw_animkit is archived; the forced groups are not).
 */
#include "quakedef.h"
#include "aw_anim.h"
#include "aw_animkit.h"
#include "aw_skel.h"
#include "aw_items.h"
#include "aw_animpick.h"
#include "aw_combat.h"
#include "aw_weather.h"
#include "aw_hand_models.h"
#include "aw_format.h"
#include "aw_cycleitems.h"   /* the item tester's steps after each server frame (DBG-CYCLEITEMS-67) */
#include "aw_roll.h"         /* the idle and variant rolls (REST-CUT-TOO-OFTEN-67) */

static cvar_t animkit={"aw_animkit","1",true};
void AW_SkelCastSound(edict_t *e,const aw_skel_table_t *t,int group,int from,int to);    /* aw_halloween.c */
/* A forced actor: an engine group of its layout (kit >= 0), or a group of its shared table (table, group). While
 * forced its think is held (the resident idle would step the frame) and a staged actor stands where the stage put
 * it, with its carried items shown; stop gives everything back. */
typedef struct {
    edict_t *e;int kit;aw_anim_play_t play;
    const aw_skel_table_t *table;int group;float t;
    int staged;vec3_t home,home_angles;float home_nextthink;
    edict_t *items[AW_ITEMS_KINDS];
    /* a spell cast (AW_AnimKitCast): the spellcast group from its variant's start to stop frame, once, then back to
     * the group it had (prev_group, -1 none) or, when it was taken only for the cast, given back whole; it steps at its
     * table's rate (cast_rate), read when it started, so it plays on to its stop while its table is away (the slot
     * given to another table, AW_AnimkitTableForget: ANIM-TABLE-RELEASE-KEEPS-ACTOR-STATE-76) */
    int casting,cast_group,cast_to,prev_group,cast_only;float prev_t,cast_rate;
} forced_t;
static forced_t forced[AW_ANIMKIT_STAGE_MAX];
static int forced_count;
/* combat: the combat playground's cycle (AW_AnimKitCombatCycle): only the combat groups, over and over; on a baked
 * actor (no table) its layout's engine groups, each for its clip or at least KIT_SECONDS. */
static struct {int on,index,played,combat;double started;} cycle;
#define KIT_SECONDS 1.5f
static double last;
static model_t *forced_world;
/* LOOT-WINDOW-GAME-NOT-PAUSED-72: the forced groups and the picks at the send are timed by the world's clock (aw_ui.c,
 * declared here: realtime less the time a window held the world), so nothing an actor plays steps behind an open
 * window, the container window and the console included, and it goes on where it stood once the window closes.
 * pick_now: that clock at this send. */
double AW_WorldClock(void);
static double pick_now;

static edict_t *player(void) {
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return NULL;
    return svs.clients[0].edict;
}
static edict_t *target(void) {
    edict_t *p=player();
    return p?AW_NPCTargetReach(p,cl.viewangles,1024):NULL;
}
static void sync(void) {aw_anim_kit_enabled=animkit.value!=0;}

/* The shared animation table of an actor's model, or NULL (a baked model). */
static const aw_skel_table_t *table_of(edict_t *e) {
    int i=e?(int)e->v.modelindex:0;model_t *m;const aliashdr_t *h;
    if(i<=0 || i>=MAX_MODELS || !(m=sv.models[i]) || m->type!=mod_alias)return NULL;
    h=(const aliashdr_t *)Mod_Extradata(m);
    return h && h->aw_skel?(const aw_skel_table_t *)h->aw_skel_table:NULL;
}
/* MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75: the send's look at every actor's model, seen or not. zone.c
 * Cache_Resident (declared here, not in zone.h: a header a world stage keys) and, at aw_cache_peek 1, the table read
 * from the header in memory at once: nothing made the most recently used, nothing loaded. At 0 the send asks as before
 * (Cache_Check, then table_of's Mod_Extradata: twice the most recently used). */
void *Cache_Resident(cache_user_t *c);
extern cvar_t aw_cache_peek;
static const aw_skel_table_t *resident_table(const model_t *m) {
    const aliashdr_t *h=(const aliashdr_t *)m->cache.data;
    return h && h->aw_skel?(const aw_skel_table_t *)h->aw_skel_table:NULL;
}
static const char *table_name(const aw_skel_table_t *t) {
    if(t && t->prefix[0] && t->prefix[0]!='f')return "own animation";  /* progs/humanoid.awsk|d(|f): DANCER-OWN-ANIM-IGNORED-53 */
    if(t && t->prefix[0]=='f')return "female";        /* the view progs/humanoid.awsk|f */
    if(t && t==AW_SkelTableFor("progs/humanoid_kna.awsk"))return "beast";
    if(t && t==AW_SkelTableFor("progs/humanoid.awsk"))return "common";
    return t?"other":"baked";
}
static const char *name_of(edict_t *e) {return e && e->v.netname?pr_strings+e->v.netname:"?";}

static void release(forced_t *f) {
    edict_t *e=f->e;
    if(e && !e->free){
        if(f->staged){VectorCopy(f->home,e->v.origin);VectorCopy(f->home_angles,e->v.angles);SV_LinkEdict(e,false);}
        e->v.nextthink=f->home_nextthink>0?(float)sv.time+.1f:0;
    }
    AW_ItemsHide(f->items);
    memset(f,0,sizeof(*f));
}
static void release_all(void) {
    int i;
    for(i=0;i<forced_count;i++)release(&forced[i]);
    forced_count=0;cycle.on=0;cycle.combat=0;
}
static forced_t *take(edict_t *e) {
    int i;forced_t *f;
    for(i=0;i<forced_count;i++)if(forced[i].e==e)return &forced[i];
    if(forced_count>=AW_ANIMKIT_STAGE_MAX)return NULL;
    forced_world=sv.worldmodel;
    f=&forced[forced_count++];memset(f,0,sizeof(*f));
    f->e=e;f->kit=-1;f->group=-1;f->home_nextthink=e->v.nextthink;
    e->v.nextthink=0;          /* the resident idle think would step the frame (engine/aga/qc/world.qc aw_npc_idle) */
    return f;
}
/* Starts a table group by name on a forced actor (its idle when its table has no such group: OpenMW falls back). */
static int start_group(forced_t *f,const char *name) {
    int g=f->table?AW_SkelGroup(f->table,name):-1;
    if(g<0 && f->table)g=AW_SkelGroup(f->table,"idle");
    f->kit=-1;f->group=g;f->t=0;
    return g;
}
static void group_at(const forced_t *f,aw_skel_group_t *out) {
    memset(out,0,sizeof(*out));
    if(f->table && f->group>=0 && f->group<f->table->groups)AW_SkelGroupAt(f->table,f->group,out);
}

static void list(edict_t *e) {
    const aw_anim_t *a=e?AW_AnimOf(e):NULL;int i,wired=0,unwired=0;const aw_skel_table_t *t=table_of(e);
    if(a)Con_Printf("Animation kit groups of the target (%s; %s table%s):\n",a->from_layout?"layout":"no layout: idle only",
                    table_name(t),t?": every group plays by name, dbg animkit groups":"");
    else Con_Printf("Animation kit: no NPC under the crosshair; Morrowind's group table:\n");
    for(i=0;a && i<AW_ANIM_GROUPS;i++)
        if(a->g[i].present)Con_Printf("  %-9s %2d frames%s\n",aw_anim_group_names[i],a->g[i].count,
                                      a->mover[0] && !AW_AnimMoving(e)?" (standing model)":"");
    for(i=0;i<aw_animkit_group_count;i++){
        int g=aw_animkit_groups[i].engine;
        if(g<0){unwired++;continue;}
        wired++;
        Con_Printf("  %-22s -> %s%s\n",aw_animkit_groups[i].name,aw_anim_group_names[g],
                   a && !a->g[g].present?" (not in this model)":"");
    }
    Con_Printf("Present in data, not wired to the game logic yet (%d; a skeletal actor plays them by name):",unwired);
    for(i=0;i<aw_animkit_group_count;i++)if(aw_animkit_groups[i].engine<0)Con_Printf(" %s",aw_animkit_groups[i].name);
    Con_Printf("\n%d groups wired, %d not wired.\n",wired,unwired);
}
static void groups(edict_t *e) {
    const aw_skel_table_t *t=table_of(e);aw_skel_group_t g;int i;
    if(!t){Con_Printf("Animation kit: %s.\n",e?"the target is not a skeletal actor (no shared table)":"no NPC under the crosshair");return;}
    Con_Printf("%s: %s table, %d groups, %d frames at %.0f a second:\n",name_of(e),table_name(t),t->groups,t->frames,t->rate);
    for(i=0;i<t->groups;i++){AW_SkelGroupAt(t,i,&g);Con_Printf(" %d %s %u-%u",i+1,g.name,g.first,g.last);}
    Con_Printf("\n");
}

/* The stage's cast: the nearest skeletal actor of each kind first (a guard with a carried light, a beast, a woman,
 * an armed actor, a common-skeleton actor without a weapon), then the nearest others; lined up in a row in front of
 * the player, facing the same way as the player turned about (they face local +Y: yaw + 90). */
#define STAGE_KINDS 5
static int kind_of(edict_t *e,const aw_skel_table_t *t) {
    int items=AW_ItemsKinds(e);const char *n=table_name(t);
    if(items&AW_ITEMS_LIGHT)return 0;
    if(!strcmp(n,"beast"))return 1;
    if(!strcmp(n,"female"))return 2;
    if(items&1)return 3;
    return 4;
}
static void stage(int n) {
    static const char *const kinds[STAGE_KINDS]={"guard with a carried light","beast","woman","armed","common, unarmed"};
    edict_t *p=player(),*pick[AW_ANIMKIT_STAGE_MAX],*e;float best[AW_ANIMKIT_STAGE_MAX],d;int i,k,count=0,used;
    vec3_t forward,right,up,spot,low,delta;trace_t tr;
    if(!p){Con_Printf("Animation stage: no game running.\n");return;}
    release_all();
    for(k=0;k<STAGE_KINDS+AW_ANIMKIT_STAGE_MAX && count<n;k++){
        edict_t *found=NULL;float near=1e30f;
        for(i=1;i<sv.num_edicts;i++){
            const aw_skel_table_t *t;int j,dup=0;
            e=EDICT_NUM(i);
            if(e->free || !e->v.modelindex || strcmp(pr_strings+e->v.classname,"aw_npc") || !(t=table_of(e)))continue;
            for(j=0;j<count;j++)if(pick[j]==e)dup=1;
            if(dup || (k<STAGE_KINDS && kind_of(e,t)!=k))continue;
            VectorSubtract(e->v.origin,p->v.origin,delta);d=DotProduct(delta,delta);
            if(d<near){near=d;found=e;}
        }
        if(found){pick[count]=found;best[count]=near;count++;}
        else if(k<STAGE_KINDS)Con_Printf("Animation stage: no %s skeletal actor on this map.\n",kinds[k]);
    }
    (void)best;
    if(!count){Con_Printf("Animation stage: no skeletal actors on this map (built with --npc-anim-type 1?).\n");return;}
    {vec3_t view;VectorCopy(cl.viewangles,view);view[0]=view[2]=0;AngleVectors(view,forward,right,up);}
    for(i=0,used=0;i<count;i++){
        forced_t *f;e=pick[i];
        if(!(f=take(e)))break;
        f->table=table_of(e);f->staged=1;
        VectorCopy(e->v.origin,f->home);VectorCopy(e->v.angles,f->home_angles);
        /* on the ground near the player's feet (a ledge or stairs: not the street far below), else at his feet */
        /* map units: an actor is about 33 tall (world.qc aw_npc_floor's box; the map scale is a quarter) */
        VectorMA(p->v.origin,80,forward,spot);VectorMA(spot,((float)i-(float)(count-1)*.5f)*16,right,spot);
        spot[2]=p->v.origin[2]+p->v.mins[2];
        VectorCopy(spot,low);spot[2]+=16;low[2]-=32;
        tr=SV_Move(spot,vec3_origin,vec3_origin,low,MOVE_NOMONSTERS,e);
        if(!tr.startsolid && !tr.allsolid && tr.fraction<1){VectorCopy(tr.endpos,e->v.origin);}
        else{spot[2]-=48;VectorCopy(spot,e->v.origin);}
        /* facing the player: a converted character faces its local +Y, Quake's yaw 0 is +X (world.qc aw_npc_idle) */
        e->v.angles[0]=e->v.angles[2]=0;e->v.angles[1]=anglemod(cl.viewangles[1]+90);
        SV_LinkEdict(e,false);
        AW_ItemsShow(e,f->items);
        start_group(f,"idle");
        k=AW_ItemsKinds(e);
        Con_Printf("Stage %d: %s (%s table%s%s%s)\n",i+1,name_of(e),table_name(f->table),k&1?", weapon":"",k&2?", shield":"",
                   k&AW_ITEMS_LIGHT?", carried light":"");
        used++;
    }
    Con_Printf("Animation stage: %d skeletal actors (dbg animkit cycle all; dbg guardtorch on for the torch; dbg animkit stop).\n",used);
}

static void begin_cycle(int all) {
    edict_t *e;const aw_skel_table_t *t;int i;
    if(!all || !forced_count){
        if(!(e=target()) || !(t=table_of(e))){Con_Printf("Animation kit: %s.\n",all?"no stage and no skeletal NPC under the crosshair (dbg animkit stage)":"no skeletal NPC under the crosshair");return;}
        if(!all){int staged=0;for(i=0;i<forced_count;i++)if(forced[i].e==e)staged=1;if(!staged)release_all();}
        {forced_t *f=take(e);if(!f)return;f->table=t;}
    }
    for(i=0;i<forced_count;i++){if(!forced[i].table)forced[i].table=table_of(forced[i].e);start_group(&forced[i],"idle");}
    cycle.on=1;cycle.index=-1;cycle.played=0;cycle.started=realtime;
    Con_Printf("Animation cycle: %d groups of the %s table on %d actor%s, every group once (dbg animkit stop).\n",
               forced[0].table?forced[0].table->groups:0,table_name(forced[0].table),forced_count,forced_count==1?"":"s");
}
/* The lead (the first forced actor) plays each group of its table once; the others play the same group by name
 * (their own table's frames) and loop it until the lead goes on. */
/* The groups a fight plays (the original's group names; docs/COMBAT.md "Combat playground"): stance, movement,
 * the attack groups of every weapon class, the shield block, hits, knockdowns and deaths. A table view's own
 * groups ("f:", "d:") are left out: the lead plays the table's. */
static int combat_group(const char *name) {
    static const char *const exact[]={"idle","walkforward","runforward","handtohand","weapononehand","weapontwohand",
        "weapontwowide","bowandarrow","crossbow","throwweapon","shield","knockdown","knockout",0};
    static const char *const prefix[]={"hit","death",0};
    int i;
    if(strchr(name,':'))return 0;
    for(i=0;exact[i];i++)if(!Q_strcasecmp((char *)name,(char *)exact[i]))return 1;
    for(i=0;prefix[i];i++)if(!Q_strncasecmp((char *)name,(char *)prefix[i],strlen(prefix[i])))return 1;
    return 0;
}
static void kit_next(void) {
    forced_t *lead=&forced[0];const aw_anim_t *a=AW_AnimOf(lead->e);int tries;
    for(tries=0;tries<AW_ANIM_GROUPS;tries++){
        if(++cycle.index>=AW_ANIM_GROUPS){cycle.index=0;}
        if(a->g[cycle.index].present)break;
    }
    lead->kit=cycle.index;memset(&lead->play,0,sizeof(lead->play));lead->play.group=255;lead->t=0;
    cycle.played++;
    Con_Printf("%d %s (%d frames) at %.1f s\n",cycle.index+1,aw_anim_group_names[cycle.index],a->g[cycle.index].count,
               (float)(realtime-cycle.started));
}
static void cycle_next(void) {
    aw_skel_group_t g;int i;forced_t *lead=&forced[0];
    if(!lead->table){if(cycle.combat){kit_next();return;}cycle.on=0;return;}
    if(cycle.combat){
        /* the next combat group; past the last one the cycle starts again */
        for(i=0;i<lead->table->groups;i++){
            if(++cycle.index>=lead->table->groups)cycle.index=0;
            AW_SkelGroupAt(lead->table,cycle.index,&g);
            if(combat_group(g.name))break;
        }
        lead->group=cycle.index;lead->kit=-1;lead->t=0;cycle.played++;
        Con_Printf("%d/%d %s (%u frames) at %.1f s\n",cycle.index+1,lead->table->groups,g.name,g.last-g.first+1,
                   (float)(realtime-cycle.started));
        return;
    }
    if(++cycle.index>=lead->table->groups){
        Con_Printf("Animation cycle done: %d groups in %.0f s.\n",cycle.played,(float)(realtime-cycle.started));
        cycle.on=0;
        for(i=0;i<forced_count;i++)start_group(&forced[i],"idle");
        return;
    }
    AW_SkelGroupAt(lead->table,cycle.index,&g);
    for(i=0;i<forced_count;i++){
        if(i==0){lead->group=cycle.index;lead->kit=-1;lead->t=0;}
        else start_group(&forced[i],g.name);
    }
    cycle.played++;
    /* the time into the cycle: a recording of it is cut and labelled by these lines */
    Con_Printf("%d/%d %s (%u frames) at %.1f s\n",cycle.index+1,lead->table->groups,g.name,g.last-g.first+1,
               (float)(realtime-cycle.started));
}

static void pick_command(void);
static void modes_command(void);
static void command(void) {
    const char *argv[4];int i,argc=Cmd_Argc();aw_animkit_cmd_t c;edict_t *e;forced_t *f;
    if(argc>4)argc=4;
    for(i=0;i<argc;i++)argv[i]=Cmd_Argv(i);
    if(argc>=2 && !strcmp(argv[1],"pick")){pick_command();return;}   /* every group by state (below) */
    if(argc>=2 && !strcmp(argv[1],"modes")){modes_command();return;} /* every mode of the original (below) */
    if(argc>=2 && !strcmp(argv[1],"tables")){
        /* WALK-CYCLES-57: the tables' frames paged (only the groups played held) or whole; the next table loaded */
        unsigned long held,disk,index;
        if(argc>=3)aw_skel_paged=strcmp(argv[2],"whole")!=0;
        AW_SkelTablesBytes(&held,&disk,&index);
        Con_Printf("Animation tables %s: %lu KB in blocks, frames %lu KB held of %lu KB paged on disk.\n",
                   aw_skel_paged?"paged":"whole",index/1024,held/1024,disk/1024);
        return;
    }
    if(!AW_AnimKitParse(argc,argv,&c)){
        Con_Printf("dbg animkit: %s\n",c.name);
        Con_Printf("dbg animkit [on/off / list / groups / play <group> / cycle [all] / stage [1..8] / stop / speed <0.1..4> / pick ... / modes ...]\n");
        return;
    }
    switch(c.kind){
    case AW_ANIMKIT_ON:case AW_ANIMKIT_OFF:
        Cvar_SetValue(animkit.name,c.kind==AW_ANIMKIT_ON);sync();
        Con_Printf("Animation kit %s.\n",aw_anim_kit_enabled?"on: walk, run and swim by speed":"off: movers play idle");
        return;
    case AW_ANIMKIT_LIST:list(target());return;
    case AW_ANIMKIT_GROUPS:groups(target());return;
    case AW_ANIMKIT_STOP:release_all();Con_Printf("Animation kit: no forced group.\n");return;
    case AW_ANIMKIT_SPEED:aw_anim_kit_speed=c.speed;Con_Printf("Animation kit playback speed x%.2f.\n",c.speed);return;
    case AW_ANIMKIT_STAGE:stage(c.count);return;
    case AW_ANIMKIT_CYCLE:begin_cycle(c.count);return;
    case AW_ANIMKIT_PLAY:{
        const aw_skel_table_t *t;
        if(!(e=target())){Con_Printf("Animation kit: no NPC under the crosshair.\n");return;}
        t=table_of(e);
        cycle.on=0;
        if(t && AW_SkelGroup(t,c.name)>=0){
            /* a skeletal actor: straight from its table, every group by its own name */
            if(!(f=take(e))){Con_Printf("Animation kit: %d actors forced already (dbg animkit stop).\n",AW_ANIMKIT_STAGE_MAX);return;}
            f->table=t;start_group(f,c.name);
            {aw_skel_group_t g;group_at(f,&g);
             Con_Printf("Animation kit: playing %s (table frames %u-%u) on %s (dbg animkit stop).\n",g.name,g.first,g.last,name_of(e));}
            return;
        }
        if(c.group<0){Con_Printf("Animation kit: %s.\n",t?"no such group in the target's table":
                                 AW_AnimKitFind(c.name)<0?"unknown group":"not wired yet (a baked actor plays only the wired groups)");return;}
        if(!AW_AnimOf(e)->g[c.group].present){Con_Printf("Animation kit: the target has no %s group.\n",aw_anim_group_names[c.group]);return;}
        if(!(f=take(e))){Con_Printf("Animation kit: %d actors forced already (dbg animkit stop).\n",AW_ANIMKIT_STAGE_MAX);return;}
        f->kit=c.group;memset(&f->play,0,sizeof(f->play));f->play.group=255;
        Con_Printf("Animation kit: playing %s on the NPC under the crosshair (dbg animkit stop).\n",aw_anim_group_names[c.group]);
        return;}
    default:
        Con_Printf("Animation kit %s, playback speed x%.2f, %d forced actor%s%s.\n",aw_anim_kit_enabled?"on":"off",aw_anim_kit_speed,
                   forced_count,forced_count==1?"":"s",cycle.on?", cycling":"");
    }
}

/* ---- Every humanoid animation group hooked up (aw_animpick.h, ANIM-GROUPS-NOT-HOOKED-54) ----
 * The drivers (combat, the companion, the residents' idle think, the walk) set each actor's frame inside the kit's
 * engine groups. Just before the server sends the frames (SV_SendClientMessages), a skeletal actor's frame is moved
 * into the group OpenMW would play in its state (AW_AnimPick): one-shots and gaits keep the driver's progress
 * through its group (its timing, the attack's hit, the feet's speed), standing groups play on their own clock; equip,
 * unequip and a cast play over the source as their own one-shot. After the send the driver's frame comes back, so
 * no driver sees a changed frame. dbg animkit pick off: the previous method (the engine groups only). Cost: per drawn
 * skeletal actor a few compares a frame; a table lookup by name only when its state changes. */
static int pick_on=1;         /* dbg animkit pick on/off (not saved) */
/* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71 (v0.0.71): one picker for each actor the send drives; 48 until v0.0.71-dev6, which a
 * town's people and creatures passed once Seyda Neen's empty levelled points rolled again (more than 48 driven in a
 * send there from v0.0.71-dev2). About 300 bytes each on the 68k (dbg animkit pick: the table's use, the most actors
 * driven in one send, the actors past it). */
#define PICKERS 96
#define TURN_DEGREES 30.f              /* yaw per second that counts as turning on the spot (AmiWind threshold) */
#define TURN_HOLD .5                   /* seconds a turn keeps playing after the yaw stops changing */
#define TURN_WINDOW .125f              /* seconds of sends the turn is read over: the idle think (STANDING-NPC-
                                        * RAPID-SHAKE-73) */
/* STANDING-NPC-RAPID-SHAKE-73 (aw_animkit_rules.c; declared here and in the host test, not in aw_animkit.h): the
 * turn on the spot read from the yaw over a window of sends: 1 left, -1 right, 0 none, 2 the window still open */
int AW_AnimKitTurnRead(float *sum,float *span,float dyaw,float dt,float window,float rate);
#define IDLE_CHANCE_MULT 75            /* fIdleChanceMultiplier 0.75 (the original's GMST) x 100 */
typedef struct {
    edict_t *e;double seen,last_time,idle_until,turn_until;
    vec3_t last_origin,vel;float last_yaw,turn_sum,turn_span;   /* turn_*: STANDING-NPC-RAPID-SHAKE-73 */
    int fighting,weapon,knocked,turn;
    unsigned char sneak,has_chances,idle,roll,chances[8];
    int over_from,over_to;float over_t;     /* equip, unequip, cast: a one-shot over the source (-1 none) */
    int over_loops;                         /* a script's PlayGroup/LoopGroup: further plays of the same span */
    /* HEART-OF-LORKHAN-LOOK-62: a script's group that does not loop holds its last frame when its plays are done
     * (AW_AnimKitScriptHolds), and the last frame whose 'sound: ID' keys were played (over_sounds) */
    unsigned char over_hold;int over_said;
    /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: the over's event (AW_PE_EQUIP, AW_PE_UNEQUIP; 0 a cast or a script's group),
     * the frame of its "equip attach" / "unequip detach" key (-1 none: at its start, as the original), and whether the
     * fight was told the weapon is in the hand or put away (over_items) */
    int over_event,over_key;unsigned char over_told;
    /* ACTOR-DRAW-STOPS-LEGS-69: a draw or put-away played over the walk: its frame on the torso (root bone, -1 none),
     * the legs on the movement's pick; valid for the send it was set in (torso_send == pick_sends), entity torso_num */
    int torso_root,torso_frame,torso_num;unsigned long torso_send;
    aw_pick_state_t last;int picked,gi,from,to,lfrom,lto,loop,inner;float t;
    char group[AW_PICK_NAME];const char *rule;
    float saved;int applied;
    const aw_skel_table_t *table;           /* the table the picks are on (the werewolf's for a turned NPC) */
    /* ANIM-TABLE-RELEASE-KEEPS-ACTOR-STATE-76: whose table that is (the model index, -1 the werewolf's), and whether
     * its slot was given to another table since (AW_AnimkitTableForget): the same file back on the same body goes on */
    short src;unsigned char forgot;
    unsigned char hit_rolled;               /* ACTOR-ATTACK-ONE-CLOCK-69: roll is the hit the fight timed (AW_AnimKitHitTiming) */
    unsigned char rearm;                    /* ARENA-RANGED-NO-AMMO-69: the fists' draw comes after the put-away playing */
    /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: the stance's standing group held on the torso over a gait that serves the legs
     * only (the pick's upper group: its index, -1 none, its span and clock; set with every pick) */
    int ugi,ufrom,uto;float ut;
    unsigned char own_only;                 /* CREATURE-NIXHOUND-HUMAN-MOVES-67: a creature not two-legged: own groups only */
    /* ACTOR-SWING-STRENGTH-NOT-SHOWN-69: the swing's three sections by its strength (swing_plan), kept for the group,
     * attack type and strength they were read for (plan_ok 0: none, the one span) */
    float plan[6],plan_strength;short plan_gi;unsigned char plan_attack,plan_ok;
    /* ACTOR-STORM-POSE-51 (v0.0.70): the storm pose's clock (aw_weather.h AW_WeatherStormPoseStep), the real time of its
     * last step, and its frame at the send it was set in (storm_send == pick_sends; -1 none) for entity storm_num */
    aw_storm_pose_t storm;double storm_time;int storm_frame,storm_num;unsigned long storm_send;
    /* ACTOR-KNOCKOUT-NO-GET-UP-69: the picked knockout plays by its own clock (kclock), and has played on to its stop key
     * after the fight let it go (kdone); both start afresh with every pick */
    unsigned char kclock,kdone;
    /* CORPSE-SINKS-INTO-GROUND-70: the death this send showed: its group's first frame and the frame (death_first -1:
     * the last pick was no death), for the body's rest (AW_AnimKitDeathPose) */
    int death_first,death_frame;
    /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: the same for a knockdown or a knockout (knock_first -1: the last pick was neither),
     * for the knocked actor's rest and its get-up (AW_AnimKitKnockPose) */
    int knock_first,knock_frame;
    /* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: the send it was last driven in, or made in (pick_sends): a picker driven in this
     * send or the one before is in use and is never given to another actor (picker_of, AW_AnimKitPickerSlot) */
    unsigned long send;
} picker_t;
/* NPC-WEREWOLF-NO-MODEL-66 (v0.0.68): an NPC a script turned into a werewolf is drawn with the player's werewolf set
 * (aw_view.c: one body model and one table for all of them and the player), so its frames are picked on the
 * werewolf's table by the same rules, whatever its own model, and named at each send: the renderer draws the werewolf
 * body for exactly the entities named (aw_npc_lod.c AW_NpcLodModel). Rules from OpenMW 0.51 (read, not copied):
 * mwrender/npcanimation.cpp updateNpcBase 469-531 (the werewolf's skeleton and animation for any NPC),
 * mwmechanics/aicombataction.cpp prepareNextAction 170-174 and character.cpp updateWeaponState 1283-1288 (a werewolf
 * fights hand to hand). A death keeps the form (the reference stays turned: its death group, then its last frame). */
extern void AW_ViewWereNpcSend(int what,int entity);                    /* aw_view.c */
extern const aw_skel_table_t *AW_ViewWereNpcTable(void);               /* aw_view.c */
int AW_MwscriptWerewolfNpcs(void);                                      /* aw_mwhost.c */
int AW_MwscriptWerewolfNpc(struct edict_s *e);                          /* aw_mwhost.c */
int AW_MwscriptCreatureNotBiped(struct edict_s *e);                     /* aw_mwhost.c */
int AW_MwscriptForcedSneak(struct edict_s *e);                          /* aw_mwhost.c */
static picker_t pickers[PICKERS];
static model_t *pick_world;
static unsigned long pick_driven,pick_changes;
/* ACTOR-DRAW-STOPS-LEGS-69: the sends (AW_AnimPickPreSend), the torso layers set in this one, all of them */
static unsigned long pick_sends,torso_layered;static int torso_now;
static unsigned long upper_layered;   /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: sends of a stance's standing group over legs-only gaits */
/* ACTOR-STORM-POSE-51: the storm poses set in this send (nothing is looked up while none is), all of them */
static int storm_now;static unsigned long storm_posed;
static void storm_step(picker_t *p,edict_t *e,const aw_skel_table_t *t,int were);
int AW_ItemsTorsoRoot(const model_t *m,const void *skel_table);   /* aw_items.c, declared there */
extern int (*R_AliasTorsoLayer)(const entity_t *e,float *layer_frame,int *root);   /* r_alias.c */
extern int (*aw_items_torso_layer)(edict_t *actor,float *layer_frame,int *root);    /* aw_items.c */
extern void (*aw_items_spawned)(edict_t *actor);                                    /* aw_items.c AW_ItemsPrep */

/* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: which picker a new actor takes (aw_animkit_rules.c; declared here and in the host
 * test, not in aw_animkit.h): a free one, else one not driven in this send or the one before, else for a fighter a
 * resident's; none: the actor is sent on its own engine groups this send. Before, the least recently seen picker was
 * taken whatever its age; every actor of a send is seen at the same moment, so with more actors in a send than the
 * table holds the last ones of every send took a picker made afresh, each send: a fighting actor among them started its
 * weapon draw again each send, and the fight starts no swing under a draw (aw_combat.c think, AW_AnimKitDrawing). The
 * opening journey's summoned guard, the scene's last edict, so never struck in Seyda Neen from v0.0.71-dev2. Counted for
 * dbg animkit pick: the pickers a fighter took from a resident, the actors sent without one (all, this send), the most
 * actors driven in one send (and in this one). */
int AW_AnimKitPickerSlot(int count,const unsigned char *used,const unsigned long *last,const unsigned char *fighting,
                         unsigned long send,int fighter);
static unsigned long pick_taken,pick_past,pick_full_send;static int pick_past_now,pick_drove_now,pick_most;
/* REGRESSION JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: broke in v0.0.71-dev2 by a35cdbc94, dd138dedd; fixed in v0.0.71-dev7 (7ecd96890, 598f3f4a5); guarded by tests/test_pick_spawn_reset.py::PickerTableTests.test_a_new_actor_takes_the_slot_the_rule_gives; a change here must keep that test passing */
static picker_t *picker_of(edict_t *e,int create) {
    static unsigned char used[PICKERS],fighting[PICKERS];static unsigned long sent[PICKERS];
    int i,old,fighter;const aw_fighter_t *f;
    for(i=0;i<PICKERS;i++)if(pickers[i].e==e)return &pickers[i];
    if(!create)return NULL;
    f=AW_CombatFighter(e);fighter=create>1 || (f && !f->dead);   /* CREATE 2: asks as a fighter (a turned person) */
    /* a resident finds the table as full as the one before it in this send did: nothing is freed during a send */
    if(!fighter && pick_sends && pick_full_send==pick_sends)return NULL;
    for(i=0;i<PICKERS;i++){
        used[i]=(unsigned char)(pickers[i].e && !pickers[i].e->free);sent[i]=pickers[i].send;
        fighting[i]=(unsigned char)(pickers[i].fighting!=0);
    }
    if((old=AW_AnimKitPickerSlot(PICKERS,used,sent,fighting,pick_sends,fighter))<0){
        if(!fighter)pick_full_send=pick_sends;
        return NULL;
    }
    if(used[old] && sent[old]+1>=pick_sends)pick_taken++;   /* a resident's still in use, given to a fighter */
    memset(&pickers[old],0,sizeof(pickers[old]));
    pickers[old].e=e;pickers[old].over_from=-1;pickers[old].gi=-1;pickers[old].torso_root=-1;pickers[old].death_first=-1;
    pickers[old].knock_first=-1;pickers[old].send=pick_sends;
    VectorCopy(e->v.origin,pickers[old].last_origin);pickers[old].last_yaw=e->v.angles[1];
    return &pickers[old];
}
/* REGRESSION JOURNEY-STEP7-FIGHT-NO-DAMAGE-71 end */
/* CREATURE-SHIELD-ON-STRIKING-HAND-69, CREATURE-ARMED-SWINGS-HANDTOHAND-69: a picker names an edict, and a new actor in
 * that edict is not the actor whose picks it kept (its stance, its draw, whether it fights). A new server (sv_main.c
 * SV_SpawnServer: a map change, or the same map spawned again, which keeps its world model, so pick_world alone never
 * saw it) drops them all, the forced groups too (they name edicts as well); an actor's spawn (aw_items.c AW_ItemsPrep,
 * the one call every spawn makes: a placed actor's spawn function, a script's PlaceAtPC, the combat playground, a
 * summoned copy) drops its edict's. Before, the combat playground's second group on the same pit found its first
 * fighter's picker in the same edict: the skeleton champion (silver war axe, one-handed, and an iron shield) kept the
 * stance of the skeleton before it (iron warhammer, two-handed close; both on the skeleton's one model), marked as
 * fighting, so it never played its own draw: the two-handed group's grip put its left hand, with the shield on it, on
 * the striking hands, hid the axe behind the shield, and every attack was the two-handed chop. The original keeps
 * this state per actor (OpenMW apps/openmw/mwmechanics/character.cpp, one CharacterController per actor, made when
 * the actor is added to the scene; read, not copied). Counted for dbg animkit pick. */
static unsigned long pick_resets,pick_spawn_drops;
static void pick_drop(picker_t *p) {memset(p,0,sizeof(*p));p->over_from=-1;p->gi=-1;p->torso_root=-1;p->death_first=-1;
                                    pick_full_send=0;}   /* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: a picker free again */
void AW_AnimPickServerReset(void);    /* declared where it is called (sv_main.c), not in a header a build stage keys */
void AW_AnimPickServerReset(void) {
    int i;
    for(i=0;i<PICKERS;i++)pick_drop(&pickers[i]);
    pick_world=NULL;torso_now=0;pick_resets++;
    memset(forced,0,sizeof(forced));forced_count=0;forced_world=NULL;cycle.on=0;cycle.combat=0;
}
static void pick_spawned(edict_t *e) {
    picker_t *p=e?picker_of(e,0):NULL;
    if(p){pick_drop(p);pick_spawn_drops++;}
}
static int table_has(void *context,const char *name) {return AW_SkelGroup((const aw_skel_table_t *)context,name)>=0;}
/* CREATURE-NIXHOUND-HUMAN-MOVES-67: the groups of a creature that is not two-legged: its own files' only. The original
 * gives the shared humanoid animations (xbase_anim.kf) to a two-legged creature alone, so a creature that is not one
 * has no weapon stance, no draw and no weapon swing unless its own files have them: it attacks with a random one of its
 * own attack1..3, also when it carries a weapon (rule from OpenMW apps/openmw/mwrender/creatureanimation.cpp, the base
 * animations added only for a Bipedal creature, and mwmechanics/character.cpp getWeaponAnimation, getWeaponShortGroup
 * and the "Randomize attacks for non-bipedal creatures" step; read, not copied). A creature on the humanoid skeleton
 * has its own groups appended to the shared humanoid table (CREATURE-APPENDED-TABLE-54), whose groups the lookup also
 * finds: a goblin swung the humanoid one-handed chop and an ash zombie punched and walked with raised fists. */
static int own_groups_only(void *context,const char *name) {
    const aw_skel_table_t *t=(const aw_skel_table_t *)context;int g=AW_SkelGroup(t,name);
    return g>=0 && !(t->more && g>=t->own_groups);
}
/* the group lookup E's picks use: its own groups only for a creature that is not two-legged, read once per picker
 * (P's own_only, set with its table at a send) or now for an actor no send has picked yet */
static aw_pick_has_t has_of(const picker_t *p,edict_t *e) {
    return (p && p->table?p->own_only:AW_MwscriptCreatureNotBiped(e))?own_groups_only:table_has;
}
/* A group's text key, else the same key of the group's later places (spellcast_2: the beast file's second spellcast,
 * tools/skeletal_actor.py), else -1. "start" / "stop" are the group's own ends. */
static int key_frame(const aw_skel_table_t *t,int g,const char *key) {
    aw_skel_group_t gg;char name[AW_SKEL_NAME+4];int k,i,n;
    AW_SkelGroupAt(t,g,&gg);
    if(!strcmp(key,"start"))return (int)gg.first;
    if(!strcmp(key,"stop"))return (int)gg.last;
    if((k=AW_SkelKeyFrame(t,g,key))>=0)return k;
    for(i=2;i<=4;i++){
        n=snprintf(name,sizeof(name),"%s_%d",gg.name,i);
        if(n<0 || n>=(int)sizeof(name) || (n=AW_SkelGroup(t,name))<0)break;
        if((k=AW_SkelKeyFrame(t,n,key))>=0)return k;
    }
    return -1;
}
/* the engine group the driver shows (a group the layout names whose frames hold FRAME), -1 none */
static int engine_group_of(const aw_anim_t *a,int frame) {
    static const unsigned char order[]={AW_ANIM_DEATH,AW_ANIM_KNOCK,AW_ANIM_HIT,AW_ANIM_ATTACK,AW_ANIM_BLOCK,AW_ANIM_DODGEL,
        AW_ANIM_DODGER,AW_ANIM_RUN,AW_ANIM_WALK,AW_ANIM_SWIM,AW_ANIM_SWIMIDLE,AW_ANIM_IDLE};
    int i;
    for(i=0;i<(int)sizeof(order);i++){
        const aw_anim_group_t *g=&a->g[order[i]];
        if(g->present && frame>=g->base && frame<g->base+g->count)return order[i];
    }
    return -1;
}
static int forced_now(edict_t *e) {int i;for(i=0;i<forced_count;i++)if(forced[i].e==e)return 1;return 0;}
/* ACTOR-ATTACK-ONE-CLOCK-69: E's swing clock (aw_combat.c; declared here, not in aw_combat.h: the CHIM world stage
 * keys that header): 0 no fight slot or no swing yet, 1 its layout's attack group, 2 its table's keys; the swing's
 * seconds (the weapon's speed in), the share of it at which the blow lands, the share played now (-1 after it) */
int AW_CombatSwingClock(edict_t *e,float *seconds,float *hit,float *progress);
/* the same for E's hit recovery (aw_combat.c): 0 none yet, 1 its layout's hit group, 2 its table's hitN; its seconds
 * and the share played now (-1 after it) */
int AW_CombatHitClock(edict_t *e,float *seconds,float *progress);
/* ACTOR-KNOCKOUT-NO-GET-UP-69: E's knock state (aw_combat.c, declared here as above): 0 no fight slot or standing, 1
 * knocked down, 2 knocked out, 3 getting up from a knockout (its knockout group let go, played on to its stop key) */
int AW_CombatKnockState(edict_t *e);
/* the state of a weapon attack of type ATTACK (AW_PA_*) over the stance's weapon in S: the one place drive and the
 * fight's clock (AW_AnimKitAttackTiming) set it, so the group, the keys and the time cannot disagree. The span's follow
 * is the large one; a melee swing of a known strength is shown and timed by its three sections instead (swing_plan,
 * ACTOR-SWING-STRENGTH-NOT-SHOWN-69), the small or medium follow-through included. */
static void attack_state(aw_pick_state_t *s,int attack) {
    s->event=AW_PE_ATTACK;s->attack=(unsigned char)(attack>=0 && attack<3?attack:0);s->follow=AW_PF_LARGE;
}
/* ACTOR-SWING-STRENGTH-NOT-SHOWN-69: E's swing strength (aw_combat.c, the roll its blow's damage takes; declared here,
 * not in aw_combat.h: the CHIM world stage keys that header), -1 with no fight slot */
float AW_CombatSwingStrength(edict_t *e);
/* the three sections (AW_PickSwingPlan) of a melee swing of type ATTACK and STRENGTH in group G of table T: the
 * type's start, min attack, max attack, min hit and hit keys and the strength's follow section ("chop small follow
 * start" .. "stop": in the original's files the small and medium sections lie after the large one, so the one span
 * "<type> start" .. "<type> large follow stop" cannot hold them). 0 when the group lacks a key (the one span plays). */
static int swing_plan(const aw_skel_table_t *t,int g,int attack,float strength,float plan[6]) {
    static const char *const types[3]={"chop","slash","thrust"},*const sizes[3]={"small","medium","large"},
        *const parts[5]={"start","min attack","max attack","min hit","hit"};
    char name[48];int k[7],i;const char *type=types[attack>=0 && attack<3?attack:0],*size=sizes[AW_PickFollow(strength)];
    for(i=0;i<5;i++){snprintf(name,sizeof(name),"%s %s",type,parts[i]);k[i]=key_frame(t,g,name);}
    snprintf(name,sizeof(name),"%s %s follow start",type,size);k[5]=key_frame(t,g,name);
    snprintf(name,sizeof(name),"%s %s follow stop",type,size);k[6]=key_frame(t,g,name);
    return AW_PickSwingPlan(k,strength,plan);
}
static unsigned long plans_read,plans_refused;   /* dbg animkit pick */
/* P's plan for its picked group, of type ATTACK and STRENGTH: read once per swing (a new group, type or strength);
 * plan_gi is the group + 1 (0: none read, as a picker starts and as a change of table leaves it) */
static int plan_of(picker_t *p,const aw_skel_table_t *t,int attack,float strength) {
    if(p->gi<0)return 0;
    if(p->plan_gi==p->gi+1 && p->plan_attack==(unsigned char)attack && p->plan_strength==strength)return p->plan_ok;
    p->plan_gi=(short)(p->gi+1);p->plan_attack=(unsigned char)attack;p->plan_strength=strength;
    p->plan_ok=(unsigned char)swing_plan(t,p->gi,attack,strength,p->plan);
    if(p->plan_ok)plans_read++;else plans_refused++;
    return p->plan_ok;
}
/* the drawn weapon: the actor record's (OpenMW getActiveWeapon), a carried weapon of unknown type plays the long
 * blade's groups (getWeaponAnimation's fallback), nothing in the hand hand-to-hand */
static int weapon_of(edict_t *e) {
    int w=AW_MwscriptWeaponType(e);
    if(w>=0 && w<=AW_PW_LAST)return w;
    return AW_ItemsKinds(e)&1?1:AW_PW_HANDTOHAND;
}
static void over_items(picker_t *p,int frame,int ending);
static void over(picker_t *p,const aw_skel_table_t *t,aw_pick_state_t s) {
    aw_pick_t o;int g;
    if(!AW_AnimPick(&s,has_of(p,p->e),(void *)t,&o) || (g=AW_SkelGroup(t,o.group))<0)return;
    if(p->over_from>=0)over_items(p,0,1);        /* a draw or put-away played over by this one ends here */
    p->over_from=key_frame(t,g,o.start);p->over_to=key_frame(t,g,o.stop);p->over_t=0;p->over_loops=0;
    p->over_hold=0;p->over_said=1<<30;     /* a draw, a put-away or a cast: no hold, no sound keys of its own here */
    if(p->over_from<0 || p->over_to<p->over_from)p->over_from=-1;
    else{memcpy(p->group,o.group,sizeof(p->group));p->rule=o.rule;}   /* both AW_PICK_NAME, NUL-terminated */
    /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: the moment the weapon goes into the hand or leaves it (OpenMW 0.53
     * character.cpp handleTextKey 1069-1082, updateWeaponState 1409-1411 and 1466-1470: shown at "equip attach",
     * hidden at "unequip detach", at the group's start when it has no such key; read, not copied) */
    p->over_event=s.event==AW_PE_EQUIP || s.event==AW_PE_UNEQUIP?s.event:0;p->over_told=0;p->over_key=-1;
    if(p->over_from>=0 && p->over_event){
        p->over_key=key_frame(t,g,p->over_event==AW_PE_EQUIP?"equip attach":"unequip detach");
        if(p->over_key<p->over_from || p->over_key>p->over_to)p->over_key=-1;
    }
}
/* the fight's side of the draw and the put-away (aw_combat.c; declared here, not in aw_combat.h: the CHIM world stage
 * keys that header): E's drawn weapon and shield held out of the hand (0) or in it (1); E's put-away set gone */
void AW_CombatItemsInHand(edict_t *e,int in_hand);
void AW_CombatSheathed(edict_t *e);
/* ARENA-RANGED-NO-AMMO-69 (aw_combat.c): the weapon type E's fight holds once it changed weapons (0..11, -3 hand to
 * hand), -100 when it never did */
int AW_CombatWieldType(edict_t *e);
/* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76 (aw_combat.c): 1 while E's fight has a spell or a magic item as its action or casts
 * one (the spell stance); the weapon out of E's hand for the stance (0) and back for the next draw (1) */
int AW_CombatSpellStance(edict_t *e);
void AW_CombatSpellHand(edict_t *e,int in_hand);
/* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: the over at FRAME (ENDING: it ends or is cut off now) tells the fight, once, when
 * its key has passed: a draw puts the weapon in the hand, a put-away takes it out */
static void over_items(picker_t *p,int frame,int ending) {
    if(!p->over_event || p->over_told || !p->e || (!ending && p->over_key>=0 && frame<p->over_key))return;
    p->over_told=1;
    if(p->over_event==AW_PE_EQUIP)AW_CombatItemsInHand(p->e,1);else AW_CombatSheathed(p->e);
    /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: a put-away into the spell stance takes the weapon out of the hand here */
    if(p->over_event==AW_PE_UNEQUIP && p->weapon==AW_PW_SPELL)AW_CombatSpellHand(p->e,0);
}
/* HEART-OF-LORKHAN-LOOK-62: the 'sound: ID' text keys of the over's frames after over_said up to FRAME, each played
 * once at the actor (rule from OpenMW 0.53 character.cpp handleTextKey: playSound3D of the SOUN record at the actor;
 * read, not copied): the Heart's hearthit1 to 4 at its idle2 to idle5, heartdead at its death1 (aw_mwhost.c
 * AW_MwscriptKeySound; declared here, as the fight's hooks are: aw_mwhost.h is keyed by the script stage) */
int AW_MwscriptKeySound(edict_t *e,const char *id);
static void over_sounds(picker_t *p,edict_t *e,const aw_skel_table_t *t,int frame) {
    int k;
    if(!t || !t->key_data || frame<=p->over_said)return;
    for(k=0;k<t->keys_count;k++){
        const unsigned char *r=t->key_data+(unsigned long)k*AW_SKEL_KEY_BYTES;
        int f=(int)(((unsigned long)r[36]<<24)|((unsigned long)r[37]<<16)|((unsigned long)r[38]<<8)|r[39]);
        char id[AW_SKEL_KEY_BYTES];int i,j;
        if(f<=p->over_said || f>frame || f<p->over_from || f>p->over_to || Q_strncasecmp((char *)r,"sound:",6))continue;
        for(i=6;i<32 && r[i]==' ';i++);
        for(j=0;i<32 && r[i];i++)id[j++]=(char)r[i];
        id[j]=0;
        if(j)AW_MwscriptKeySound(e,id);
    }
    p->over_said=frame;
}
/* WERE: a turned NPC on the werewolf's table (NPC-WEREWOLF-NO-MODEL-66): its weapon is its claws (hand to hand), a
 * sidestep walks sideways, and a state its table has no group for stands on its idle: never the own frame on the
 * werewolf's body */
static void drive(picker_t *p,edict_t *e,const aw_skel_table_t *t,const aw_anim_t *a,int g,int storm,int were) {
    aw_pick_state_t s;aw_pick_t o;const aw_fighter_t *f=AW_CombatFighter(e);
    int frame=(int)e->v.frame,fighting=f && !f->dead,out=frame,planned=0,rising=0,turn_read=2;
    float dt=(float)(pick_now-p->last_time),progress;
    const aw_anim_group_t *src=&a->g[g];
    if(p->last_time<=0 || dt<0 || dt>3)dt=0;
    if(dt>0){
        vec3_t d;float yaw=e->v.angles[1]-p->last_yaw;
        VectorSubtract(e->v.origin,p->last_origin,d);VectorScale(d,1.f/dt,p->vel);
        while(yaw>180)yaw-=360;
        while(yaw<-180)yaw+=360;
        turn_read=AW_AnimKitTurnRead(&p->turn_sum,&p->turn_span,yaw,dt,TURN_WINDOW,TURN_DEGREES);
    }
    VectorCopy(e->v.origin,p->last_origin);p->last_yaw=e->v.angles[1];p->last_time=pick_now;p->seen=realtime;
    p->send=pick_sends;   /* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: in use (picker_of) */
    memset(&s,0,sizeof(s));s.weapon=AW_PW_NONE;
    /* drawing and putting away (updateWeaponState: equip start .. equip stop, unequip ...) */
    if(fighting && !p->fighting){
        p->weapon=were?AW_PW_HANDTOHAND:weapon_of(e);s.weapon=(signed char)p->weapon;s.event=AW_PE_EQUIP;over(p,t,s);
        /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: the weapon out of the hand until the draw's attach key (over_items) */
        if(p->over_from>=0 && p->over_event==AW_PE_EQUIP)AW_CombatItemsInHand(e,0);
        p->rearm=0;   /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: no draw left over from a stance change of a fight before */
    }else if(!fighting && p->fighting && !(f && f->dead)){
        p->rearm=0;
        s.weapon=(signed char)p->weapon;s.event=AW_PE_UNEQUIP;over(p,t,s);
        /* the set the fight left in the hand goes at the put-away's detach key; with no put-away to play, now */
        if(p->over_from<0 || p->over_event!=AW_PE_UNEQUIP)AW_CombatSheathed(e);
    }else if(fighting && p->fighting && !were && p->over_from<0){
        /* ARENA-RANGED-NO-AMMO-69: the fight changed its weapon (its rounds ran out, or came back): from weapon to weapon
         * the new stance at once, no draw (OpenMW 0.53 character.cpp updateWeaponState 1359-1360, 1426-1442); into the
         * fists the weapon's put-away first, the fists' draw after it (1381-1412, 1442-1480); from the fists the new
         * weapon's draw, which holds it out of the hand to its attach key (read, not copied).
         * ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: the spell stance while the fight's action is a spell or a magic item
         * (AW_CombatSpellStance; OpenMW 0.53 aicombataction.cpp ActionSpell::prepare and ActionEnchantedItem::prepare
         * set the Spell draw state): the weapon's or the fists' put-away first, then the spell readied (spellcast
         * equip); out of it the spell lowered (spellcast unequip), then the weapon the fight holds drawn, its record's
         * when the fight never changed it (the same updateWeaponState rules for every change of stance). The weapon is
         * out of the hand from its put-away's detach key to its next draw's attach key (AW_CombatSpellHand); standing
         * the stance plays idlespell, turning spellturnleft and spellturnright (the pick); the cast itself is the
         * fight's (AW_AnimKitCast: spellcast by the range of the first effect). */
        int w=AW_CombatWieldType(e);
        int drew=p->rearm;
        if(AW_CombatSpellStance(e))w=AW_PW_SPELL;
        else if(w==-100 && p->weapon==AW_PW_SPELL)w=weapon_of(e);
        if(p->rearm){p->rearm=0;s.weapon=(signed char)p->weapon;s.event=AW_PE_EQUIP;over(p,t,s);}
        else if(w!=-100 && w!=p->weapon && (w==AW_PW_SPELL || p->weapon==AW_PW_SPELL)){
            s.weapon=(signed char)p->weapon;s.event=AW_PE_UNEQUIP;over(p,t,s);
            p->weapon=w;
            if(p->over_from>=0 && p->over_event==AW_PE_UNEQUIP)p->rearm=1;   /* the next stance's draw once it played */
            else{
                if(w==AW_PW_SPELL)AW_CombatSpellHand(e,0);else AW_CombatSheathed(e);   /* none to play: now */
                s.weapon=(signed char)w;s.event=AW_PE_EQUIP;over(p,t,s);drew=1;
            }
        }
        else if(w!=-100 && w!=p->weapon && (w==AW_PW_HANDTOHAND || (w>=0 && w<=AW_PW_LAST))){
            if(w>=0 && p->weapon>=0)p->weapon=w;
            else if(w==AW_PW_HANDTOHAND){
                s.weapon=(signed char)p->weapon;s.event=AW_PE_UNEQUIP;over(p,t,s);
                if(p->over_from<0 || p->over_event!=AW_PE_UNEQUIP)AW_CombatSheathed(e);   /* none to play: now */
                else p->rearm=1;
                p->weapon=w;
                if(!p->rearm){s.weapon=(signed char)w;s.event=AW_PE_EQUIP;over(p,t,s);}
            }else{
                p->weapon=w;s.weapon=(signed char)w;s.event=AW_PE_EQUIP;over(p,t,s);
                if(p->over_from>=0 && p->over_event==AW_PE_EQUIP)AW_CombatItemsInHand(e,0);
            }
        }
        /* a weapon drawn after the spell stance: out of the hand to its attach key, back now when it has no draw */
        if(drew && p->weapon>=0){
            if(p->over_from>=0 && p->over_event==AW_PE_EQUIP)AW_CombatItemsInHand(e,0);else AW_CombatSpellHand(e,1);
        }
    }
    p->fighting=fighting;
    memset(&s,0,sizeof(s));s.weapon=(signed char)(fighting?p->weapon:AW_PW_NONE);
    s.swim=g==AW_ANIM_SWIM || g==AW_ANIM_SWIMIDLE;s.storm=(unsigned char)storm;
    /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: a script's ForceSneak sneaks it, never in water (OpenMW 0.53 character.cpp
     * 2011-2012: the sneak stance and not flying, not swimming; read, not copied); dbg animkit pick sneak as before */
    s.sneak=(unsigned char)(p->sneak || (!s.swim && AW_MwscriptForcedSneak(e)));
    switch(g){
    case AW_ANIM_IDLE:case AW_ANIM_SWIMIDLE:
        /* turning on the spot (Quake's yaw grows to the left), held a moment past the last turning frame (OpenMW holds
         * it 0.05 s; an actor here snaps its yaw in one think, so the hold is longer: TURN_HOLD). STANDING-NPC-RAPID-
         * SHAKE-73: read over TURN_WINDOW of sends (AW_AnimKitTurnRead), never over one send: a yaw set to and fro by a
         * fraction of a degree is no turn at any frame time */
        if(turn_read==1 || turn_read==-1){p->turn=turn_read>0?AW_PM_TURNLEFT:AW_PM_TURNRIGHT;p->turn_until=pick_now+TURN_HOLD;}
        if(p->turn && pick_now<p->turn_until)s.move=(unsigned char)p->turn;
        else if(!fighting && p->has_chances){
            if(pick_now>=p->idle_until){
                unsigned char rolls[8];int i;
                for(i=0;i<8;i++)rolls[i]=(unsigned char)AW_Roll(101);
                p->idle=(unsigned char)AW_PickWanderIdle(p->chances,IDLE_CHANCE_MULT,AW_Roll(101),rolls);
                p->idle_until=pick_now+5+AW_Roll(5);    /* the wander package's next choice (AmiWind pacing) */
            }
            s.idle=p->idle;
        }
        break;
    case AW_ANIM_WALK:case AW_ANIM_RUN:case AW_ANIM_SWIM:{
        /* the motion against the facing (a converted character faces its local +Y: yaw + 90) */
        float yaw=(e->v.angles[1]+90)*(float)M_PI/180,fx=Q_CosRad(yaw),fy=Q_SinRad(yaw);
        float fwd=p->vel[0]*fx+p->vel[1]*fy,side=p->vel[0]*fy-p->vel[1]*fx;
        s.run=g==AW_ANIM_RUN;
        if(side*side>fwd*fwd)s.move=side>0?AW_PM_RIGHT:AW_PM_LEFT;
        else s.move=fwd>=0?AW_PM_FORWARD:AW_PM_BACK;
        break;}
    case AW_ANIM_HIT:s.event=AW_PE_HIT;break;
    case AW_ANIM_KNOCK:
        /* ACTOR-KNOCKOUT-NO-GET-UP-69: a fighter getting up from its knockout still plays the knockout group, let go */
        rising=f && f->knocked!=2 && AW_CombatKnockState(e)==3;
        s.event=f && (f->knocked==2 || rising)?AW_PE_KNOCKOUT:AW_PE_KNOCKDOWN;p->knocked=s.event==AW_PE_KNOCKOUT?2:1;break;
    case AW_ANIM_DEATH:s.event=AW_PE_DEATH;s.knocked=(unsigned char)p->knocked;break;
    case AW_ANIM_ATTACK:attack_state(&s,AW_CombatAttackType(e));break;
    case AW_ANIM_BLOCK:s.event=AW_PE_BLOCK;break;
    case AW_ANIM_DODGEL:case AW_ANIM_DODGER:
        /* ACTOR-SIDE-STEP-NO-STANCE-69: the AmiWind sidestep (the miss style's dodge) is the original's combat side step,
         * the move to the left or right with the run flag a fight sets, in the drawn weapon's stance: runleft1h,
         * walkright2w, runlefthh (OpenMW 0.53 aicombat.cpp attack 245 Flag_Run and startCombatMove 572-591, character.cpp
         * refreshMovementAnims with the weapon's short group, its run to walk fallback; read, not copied). It played the
         * layout's own walkleft or walkright frames, with no stance; a werewolf walked sideways on its table, and now
         * runs there as every fighter (its table's walk when it has no run group). */
        s.move=g==AW_ANIM_DODGEL?AW_PM_LEFT:AW_PM_RIGHT;s.run=1;break;
    default:return;
    }
    if(g!=AW_ANIM_KNOCK && g!=AW_ANIM_DEATH)p->knocked=0;
    /* ACTOR-ATTACK-ONE-CLOCK-69: a hit the fight timed (AW_AnimKitHitTiming) keeps the roll its time was read for */
    if((s.event!=p->last.event || !p->picked) && !(s.event==AW_PE_HIT && p->hit_rolled))p->roll=(unsigned char)AW_Roll(256);
    if(s.event==AW_PE_HIT)p->hit_rolled=0;
    s.roll=p->roll;
    /* a hit, a fall or a death ends a draw or a cast at once */
    if(s.event==AW_PE_HIT || s.event==AW_PE_KNOCKDOWN || s.event==AW_PE_KNOCKOUT || s.event==AW_PE_DEATH){
        if(p->over_from>=0)over_items(p,0,1);     /* a draw cut off: the weapon in the hand (OpenMW refreshHitRecoilAnims) */
        p->over_from=-1;
    }
    p->torso_root=-1;
    if(p->over_from>=0){
        int done=0,root=-1;
        out=AW_AnimKitSpanFrame((unsigned)p->over_from,(unsigned)p->over_to,t->rate,&p->over_t,dt*aw_anim_kit_speed,0,&done);
        over_items(p,out,done && p->over_loops<=0);
        over_sounds(p,e,t,out);
        /* HEART-OF-LORKHAN-LOOK-62: a script's group that does not loop stays on its last frame (over_hold) */
        if(done){if(p->over_loops>0){p->over_loops--;p->over_t=0;p->over_said=p->over_from-1;}
                 else if(!p->over_hold)p->over_from=-1;}
        /* ACTOR-DRAW-STOPS-LEGS-69: a draw or put-away while the actor moves (or turns) plays on its torso and arms; its
         * legs keep the movement's pick below, as the original's weapon groups sit under the movement on the lower body
         * of a two-legged actor (OpenMW 0.53 character.cpp: Priority_WeaponLowerBody, refreshMovementAnims; the upper
         * body's blend mask from Bip01 Spine1; read, not copied). Standing, the draw poses the whole body as before. */
        if(p->over_event && !were && s.event==AW_PE_NONE && s.move!=AW_PM_NONE &&
           (root=AW_ItemsTorsoRoot(sv.models[(int)e->v.modelindex],t))>=0){
            p->torso_root=root;p->torso_frame=out;p->torso_num=NUM_FOR_EDICT(e);p->torso_send=pick_sends;
            torso_now++;torso_layered++;
        }else{
            p->saved=e->v.frame;e->v.frame=(float)out;p->applied=1;pick_driven++;
            return;
        }
    }
    if(!p->picked || memcmp(&s,&p->last,sizeof(s))){
        int gi=-1;
        p->last=s;p->picked=1;p->ugi=-1;
        if(AW_AnimPick(&s,has_of(p,e),(void *)t,&o) && (gi=AW_SkelGroup(t,o.group))>=0){
            int from=key_frame(t,gi,o.start),to=key_frame(t,gi,o.stop);
            if(from<0 || to<from){aw_skel_group_t gg;AW_SkelGroupAt(t,gi,&gg);from=(int)gg.first;to=(int)gg.last;}
            if(gi!=p->gi || from!=p->from)p->t=0;
            p->from=from;p->to=to;p->loop=o.loop;
            p->lfrom=o.loop_start[0]?key_frame(t,gi,o.loop_start):-1;p->lto=o.loop_stop[0]?key_frame(t,gi,o.loop_stop):-1;
            if(p->lto<p->lfrom)p->lfrom=p->lto=-1;
            p->inner=0;memcpy(p->group,o.group,sizeof(p->group));p->rule=o.rule;pick_changes++;
            if(o.upper[0] && (p->ugi=AW_SkelGroup(t,o.upper))>=0){
                aw_skel_group_t ug;int uf=key_frame(t,p->ugi,"start"),ue=key_frame(t,p->ugi,"stop");
                AW_SkelGroupAt(t,p->ugi,&ug);
                p->ufrom=uf>=0?uf:(int)ug.first;p->uto=uf>=0 && ue>=uf?ue:(int)ug.last;p->ut=0;
            }
        }
        p->gi=gi;p->kclock=p->kdone=0;
    }
    if(p->gi<0){
        int gi;aw_skel_group_t gg;
        if(p->torso_root>=0){          /* no movement group for the legs: the draw on the whole body, as before */
            out=p->torso_frame;p->torso_root=-1;torso_now--;
            p->saved=e->v.frame;e->v.frame=(float)out;p->applied=1;pick_driven++;
            return;
        }
        if(!were)return;               /* nothing fits: the driver's frame stays (OpenMW keeps what plays) */
        gi=AW_SkelGroup(t,"idle");     /* the werewolf: its idle's first frame, never the own frame on its body */
        if(gi>=0){AW_SkelGroupAt(t,gi,&gg);out=(int)gg.first;}else out=0;
        p->saved=e->v.frame;e->v.frame=(float)out;p->applied=1;pick_driven++;
        return;
    }
    progress=src->count>1?(float)(frame-src->base)/(float)(src->count-1):0;
    if(progress<0)progress=0;
    if(progress>1)progress=1;
    /* ACTOR-ATTACK-ONE-CLOCK-69: a swing timed by this span's own keys (AW_AnimKitAttackTiming) is shown by the fight's
     * own clock, never stepped by the engine group's frames: the hit key's frame is on screen when the blow lands */
    if(g==AW_ANIM_ATTACK){float q,x;
        if(AW_CombatSwingClock(e,NULL,NULL,&q)==2 && q>=0){
            progress=q;
            /* ACTOR-SWING-STRENGTH-NOT-SHOWN-69: a melee swing shows its wind-up, release and follow-through by its
             * strength, on the same plan the fight's clock was read from (AW_AnimKitAttackTiming) */
            /* a creature's own attackN has no sections (CREATURE-ATTACK-PICTURE-DAMAGE-APART-69): its clock alone */
            if(strncmp(p->group,"attack",6) && strncmp(p->group,"swimattack",10) && (x=AW_CombatSwingStrength(e))>=0 &&
               plan_of(p,t,s.attack,x))planned=1;
        }}
    if(g==AW_ANIM_HIT){float q;if(AW_CombatHitClock(e,NULL,&q)==2 && q>=0)progress=q;}   /* the hitN's own time */
    if(g==AW_ANIM_IDLE || g==AW_ANIM_SWIMIDLE ||
       (s.event==AW_PE_KNOCKOUT && p->lfrom>=0 && progress>=.5f && (!rising || p->kclock))){
        /* standing (and a knockout held down): the group's own clock; an inner loop (idlestorm, knockout) once in */
        if(s.event==AW_PE_KNOCKOUT){
            /* ACTOR-KNOCKOUT-NO-GET-UP-69: round its loop while out; let go, on to its stop key (the get-up), which
             * the fight waits for (AW_AnimKitKnockoutDone). A knockout let go before this clock started keeps the
             * driver's progress through the layout's knock group to its end (the condition above). */
            int done=0;
            out=AW_AnimKitKnockoutFrame(p->from,p->to,p->lfrom,p->lto,t->rate,&p->t,&p->inner,dt*aw_anim_kit_speed,!rising,
                                        &done);
            p->kclock=1;if(done)p->kdone=1;
        }else if(p->lfrom>=0 && p->inner)
            out=AW_AnimKitSpanFrame((unsigned)p->lfrom,(unsigned)p->lto,t->rate,&p->t,dt*aw_anim_kit_speed,1,NULL);
        else{
            out=AW_AnimKitSpanFrame((unsigned)p->from,(unsigned)(p->lfrom>=0?p->lto:p->to),t->rate,&p->t,dt*aw_anim_kit_speed,
                                    p->lfrom<0 && p->loop,NULL);
            if(p->lfrom>=0 && out>=p->lto){p->inner=1;p->t=0;}
        }
    }else if(planned)out=(int)(AW_PickSwingFrame(p->plan,progress)+.5f);   /* the swing's own three sections */
    else out=p->from+(int)(progress*(float)(p->to-p->from)+.5f);   /* the driver's progress through its group */
    if(s.event==AW_PE_DEATH){p->death_first=p->from;p->death_frame=out;}else p->death_first=-1;   /* CORPSE-SINKS-INTO-GROUND-70 */
    /* ACTOR-KNOCKOUT-DRAWN-AWAY-71: the knockdown or knockout this send shows, from its group's start key */
    if(s.event==AW_PE_KNOCKOUT || s.event==AW_PE_KNOCKDOWN){p->knock_first=p->from;p->knock_frame=out;}else p->knock_first=-1;
    /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: a gait that serves the legs only (the spell stance's walk and run, the
     * crossbow's) keeps the stance's standing group on the torso and arms (OpenMW 0.53 character.cpp
     * refreshMovementAnims 683-688 and fallbackShortWeaponGroup 597-632: the lower-body mask, the idle over the upper
     * body; read, not copied), as the player's body does (PLAYER-READY-MOVEMENT-39). Before, the NPC walked with the
     * whole body's walk, its arms swinging in the stance. */
    if(p->ugi>=0 && p->torso_root<0 && !were && s.move!=AW_PM_NONE && s.event==AW_PE_NONE){
        int root=AW_ItemsTorsoRoot(sv.models[(int)e->v.modelindex],t);
        if(root>=0){
            p->torso_frame=AW_AnimKitSpanFrame((unsigned)p->ufrom,(unsigned)p->uto,t->rate,&p->ut,dt*aw_anim_kit_speed,1,NULL);
            p->torso_root=root;p->torso_num=NUM_FOR_EDICT(e);p->torso_send=pick_sends;torso_now++;torso_layered++;
            upper_layered++;
        }
    }
    p->saved=e->v.frame;e->v.frame=(float)out;p->applied=1;pick_driven++;
}
/* CORPSE-SINKS-INTO-GROUND-70 (aw_corpse_rest.c, which declares it): the death pose E was last sent in: its table, its
 * death group's first frame and the frame shown. 0 when its last pick was no death (a baked actor, no table, the kit or
 * the picks off, its model out of the cache at the send): the fight's own frame is drawn then. */
int AW_AnimKitDeathPose(edict_t *e,const void **table,int *first,int *frame);
int AW_AnimKitDeathPose(edict_t *e,const void **table,int *first,int *frame) {
    picker_t *p=e?picker_of(e,0):NULL;
    if(!p || !p->table || p->death_first<0 || p->gi<0 || !p->picked)return 0;
    *table=p->table;*first=p->death_first;*frame=p->death_frame;
    return 1;
}
/* ACTOR-KNOCKOUT-DRAWN-AWAY-71 (aw_corpse_rest.c, which declares it): the knockdown or knockout pose E was last sent in:
 * its table, its group's start key frame and the frame shown. 0 when its last pick was neither or is older than half a
 * second (no table, the kit or the picks off, not sent): the fight's own knock frame is used then. Cost: one lookup. */
int AW_AnimKitKnockPose(edict_t *e,const void **table,int *first,int *frame);
int AW_AnimKitKnockPose(edict_t *e,const void **table,int *first,int *frame) {
    picker_t *p=e?picker_of(e,0):NULL;
    if(!p || !p->table || p->knock_first<0 || p->gi<0 || !p->picked || realtime-p->seen>.5)return 0;
    *table=p->table;*first=p->knock_first;*frame=p->knock_frame;
    return 1;
}
void AW_AnimPickPreSend(void) {
    /* the storm pose is a layer over the pick (ACTOR-STORM-POSE-51: idlestorm on the torso and the right arm facing
     * into the storm, as OpenMW plays it over the upper body; storm_step after the pick), so the whole-body pick leaves
     * it out here */
    int i,storm=0,weres=0,picking;const aw_skel_table_t *wt=NULL;
    pick_now=AW_WorldClock();   /* LOOT-WINDOW-GAME-NOT-PAUSED-72: the world's clock, standing behind an open window */
    pick_sends++;torso_now=0;   /* ACTOR-DRAW-STOPS-LEGS-69: this send's torso layers start empty */
    storm_now=0;                /* ACTOR-STORM-POSE-51: and its storm poses */
    pick_past_now=pick_drove_now=0;   /* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: this send's counts */
    if(pick_world!=sv.worldmodel){
        memset(pickers,0,sizeof(pickers));pick_world=sv.worldmodel;pick_full_send=0;
        for(i=0;i<PICKERS;i++){pickers[i].torso_root=-1;pickers[i].death_first=-1;pickers[i].knock_first=-1;}
    }
    /* NPC-WEREWOLF-NO-MODEL-66: the send's turned NPCs named for the renderer (0 begins, 1 on the map, 2 drawn as the
     * werewolf, 3 ends: the werewolf set let go when none is on the map and the player does not draw it); their frames
     * on the werewolf's table whatever dbg animkit pick says (the werewolf's body is drawn at them) */
    AW_ViewWereNpcSend(0,0);
    if(AW_ANIMKIT && sv.active)weres=AW_MwscriptWerewolfNpcs();
    picking=AW_ANIMKIT && sv.active && pick_on && aw_anim_kit_enabled;
    if(!picking && !weres){AW_ViewWereNpcSend(3,0);return;}
    for(i=1+svs.maxclients;i<sv.num_edicts;i++){
        edict_t *e=EDICT_NUM(i);const aw_skel_table_t *t;const aw_anim_t *a;picker_t *p;int g,mi,were;model_t *m;
        if(e->free || (mi=(int)e->v.modelindex)<=0 || mi>=MAX_MODELS)continue;
        if(strcmp(pr_strings+e->v.classname,"aw_npc") && !AW_CombatFighter(e))continue;   /* residents and fighters */
        were=weres && AW_MwscriptWerewolfNpc(e);
        if(were){
            AW_ViewWereNpcSend(1,i);
            /* the set comes in with the first turned NPC on the map (one recipe read, one model lookup); an image
             * without it keeps their own bodies (said once) */
            if(!wt && !(wt=AW_ViewWereNpcTable())){weres=were=0;}
        }
        if(were)t=wt;   /* its own model is not drawn now: no cache check, no forced group (the werewolf plays on) */
        else{
            if(!picking)continue;
            /* only a model already in the cache: Mod_Extradata would load an evicted one from disk, every frame, for
             * every actor (a stall on a loaded scene); the renderer brings it back when it draws it. Looked at without
             * making it the most recently used (aw_cache_peek 1, MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75): an
             * actor behind a wall no longer keeps its model ahead of the ones the view draws */
            if(!(m=sv.models[mi]) || m->type!=mod_alias || !Cache_Resident(&m->cache))continue;
            if(!(t=aw_cache_peek.value>0?resident_table(m):table_of(e)) || forced_now(e))continue;
        }
        a=AW_AnimOf(e);
        g=a->from_layout?engine_group_of(a,(int)e->v.frame):-1;
        if(g<0){if(!were)continue;g=AW_ANIM_IDLE;}   /* a scripted or own group plays; the werewolf stands */
        /* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: past a full table the actor is sent on its own engine groups this send; a
         * turned person asks as a fighter does (its werewolf body is drawn by its picks) */
        if(!(p=picker_of(e,were?2:1))){pick_past++;pick_past_now++;continue;}
        pick_drove_now++;
        if(p->table!=t){
            /* ANIM-TABLE-RELEASE-KEEPS-ACTOR-STATE-76: the same table file back on the same body after its slot held
             * another table (the actor out of view meanwhile, AW_AnimkitTableForget): the picks go on as if it had
             * never left (a script's PlayGroup or LoopGroup, a draw or put-away, the fight's stance); its groups and
             * frames are the same file's. Walking or running is the actor's driver's either way (drive: s.run) */
            if(p->forgot && p->src==(short)(were?-1:mi))p->table=t;
            else{   /* into or out of the werewolf: the picks start again on the other table */
            if(p->over_from>=0)over_items(p,0,1);   /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: a draw or put-away ends */
            p->table=t;p->picked=0;p->gi=-1;p->over_from=-1;p->over_loops=0;p->t=0;p->inner=0;p->fighting=0;
            p->plan_gi=0;                          /* ACTOR-SWING-STRENGTH-NOT-SHOWN-69: no plan of the other table */
            p->own_only=(unsigned char)(!were && AW_MwscriptCreatureNotBiped(e));   /* read once: a record lookup */
            }
            p->src=(short)(were?-1:mi);p->forgot=0;
        }
        drive(p,e,t,a,g,storm,were);
        storm_step(p,e,t,were);   /* ACTOR-STORM-POSE-51: on the frame the pick sends */
        if(were && p->applied)AW_ViewWereNpcSend(2,i);
    }
    if(pick_drove_now+pick_past_now>pick_most)pick_most=pick_drove_now+pick_past_now;
    AW_ViewWereNpcSend(3,0);
}
/* ACTOR-DRAW-STOPS-LEGS-69: the torso layer of entity N at this send (the draw's frame, the root bone): asked by the
 * renderer for every skeletal entity it draws (r_alias.c R_AliasTorsoLayer) and by the held items (aw_items.c); nothing
 * is looked up while no actor of the send has one, else a pass over the pickers. */
static int torso_of_number(int n,float *layer_frame,int *root) {
    int i;
    if(!torso_now)return 0;
    for(i=0;i<PICKERS;i++){
        const picker_t *p=&pickers[i];
        if(p->torso_root>=0 && p->torso_send==pick_sends && p->torso_num==n && p->e && !p->e->free){
            *layer_frame=(float)p->torso_frame;*root=p->torso_root;return 1;
        }
    }
    return 0;
}
/* PLAYER-READY-MOVEMENT-39: the player's assembled body and its parts, drawn from entities of their own (aw_view.c
 * player_torso_layer; NULL: none): their upper body on its own frame while a draw, swing or put-away plays over the legs'
 * gait, or a stance's standing group over a legs-only gait */
int (*aw_animkit_player_torso)(const entity_t *e,float *layer_frame,int *root);
static int torso_render(const entity_t *ce,float *layer_frame,int *root) {
    if(aw_animkit_player_torso && aw_animkit_player_torso(ce,layer_frame,root))return 1;
    if(!ce || ce<cl_entities || ce>=cl_entities+MAX_EDICTS)return 0;
    return torso_of_number((int)(ce-cl_entities),layer_frame,root);
}
static int torso_items(edict_t *actor,float *layer_frame,int *root) {
    return torso_now && actor && !actor->free && torso_of_number(NUM_FOR_EDICT(actor),layer_frame,root);
}
/* ACTOR-STORM-POSE-51 (v0.0.70; aw_weather.h AW_WeatherStormPoseStep): one step of P's storm pose at this send, after
 * its pick (E's frame is the one sent). Every person on a table with the idlestorm group (actors without it skip it, as
 * in OpenMW) facing into the storm at the player (a converted character faces its local +Y: the entity's yaw + 90; the
 * drawn yaw was taken before, so the pose came side-on to the wind) while its frame is free of upper-body work
 * (aw_items.c AW_ItemsStormFrame: no weapon stance, cast, hit, fall, swim or death; a scripted group never reaches here,
 * as OpenMW's scripted priority is above the storm's) plays it; the drawn pose and the held items take its frame from
 * storm_of_number. A turned werewolf and a creature that is not two-legged have no such group of their own. */
int AW_ItemsStormFrame(const void *skel_table,int frame);   /* aw_items.c, declared there */
/* the idlestorm group's four keys of table T (start, loop start, loop stop, stop), looked up once a table: a few
 * tables (the humanoid, the beast, the views of their women's and the NPCs' own files) in a cache of STORM_KEY_TABLES
 * (a table past it is looked up again); 0 when the table has no such group */
#define STORM_KEY_TABLES 8
/* at file scope since v0.0.76: a table's keys forgotten when its slot is given to another table (AW_AnimkitTableForget) */
static struct {const aw_skel_table_t *t;int k[4];} cache[STORM_KEY_TABLES];static int storm_next;
static int storm_keys(const aw_skel_table_t *t,int k[4]) {
    int i,g;
    for(i=0;i<STORM_KEY_TABLES;i++)if(cache[i].t==t){memcpy(k,cache[i].k,sizeof(cache[i].k));return k[0]>=0;}
    i=storm_next;storm_next=(storm_next+1)%STORM_KEY_TABLES;cache[i].t=t;
    if((g=AW_SkelGroup(t,"idlestorm"))<0)cache[i].k[0]=-1;
    else{
        cache[i].k[0]=key_frame(t,g,"start");cache[i].k[1]=key_frame(t,g,"loop start");
        cache[i].k[2]=key_frame(t,g,"loop stop");cache[i].k[3]=key_frame(t,g,"stop");
        if(cache[i].k[1]<0)cache[i].k[1]=cache[i].k[0];
        if(cache[i].k[2]<0)cache[i].k[2]=cache[i].k[3];
    }
    memcpy(k,cache[i].k,sizeof(cache[i].k));
    return k[0]>=0;
}
/* the animation table store's slot T about to hold another table (aw_skel_release.c AW_SkelRebound, v0.0.76; NULL every
 * slot): its storm keys, the picks made on it and a stage's group on it are not the new table's. The picks wait for
 * the actor's own table: the same file back on the same body goes on with them, another table starts them again
 * (AW_AnimPickPreSend). A cast plays on to its stop by its own rate and gives the actor back (ANIM-TABLE-RELEASE-KEEPS-
 * ACTOR-STATE-76, the register's ANIM-TABLE-REUSE-FREEZES-CASTER-76: before, the cast stopped here and its entry
 * stayed, so the caster stood on its cast's first frame with its think held until the next map change, and a script's
 * loop ended). */
void AW_AnimkitTableForget(const void *t);
void AW_AnimkitTableForget(const void *t) {
    int i;
    for(i=0;i<STORM_KEY_TABLES;i++)if(!t || (const void *)cache[i].t==t)cache[i].t=NULL;
    for(i=0;i<PICKERS;i++)if(!t || (const void *)pickers[i].table==t){pickers[i].table=NULL;pickers[i].forgot=1;}
    for(i=0;i<forced_count;i++)if(!t || (const void *)forced[i].table==t){
        forced[i].table=NULL;forced[i].group=-1;forced[i].prev_group=-1;
    }
}
/* ANIM-TABLE-RELEASE-KEEPS-ACTOR-STATE-76: the table E's picks were last made on (NULL none, or its slot given to
 * another table since), for the store's make-room while E's model is out of the cache (aw_skel_release.c) */
const void *AW_AnimkitTableOf(edict_t *e);
const void *AW_AnimkitTableOf(edict_t *e) {
    const picker_t *p=e && pick_world==sv.worldmodel?picker_of(e,0):NULL;
    return p?(const void *)p->table:NULL;
}
static void storm_step(picker_t *p,edict_t *e,const aw_skel_table_t *t,int were) {
    float dir[2],dt;int want,k[4],storm;
    dt=p->storm_time>0 && pick_now>p->storm_time?(float)(pick_now-p->storm_time):0;
    p->storm_time=pick_now;p->storm_frame=-1;
    storm=AW_WeatherStorm(dir);
    if(!storm && !p->storm.on)return;   /* no storm and no pose to finish: nothing looked up (the usual send) */
    if(were || p->own_only || !t || !storm_keys(t,k)){p->storm.on=0;return;}
    want=!AW_ItemsStormFrame(t,(int)e->v.frame)?AW_STORM_POSE_CUT:
         storm && AW_WeatherFacesStorm(e->v.angles[1]+90,dir)?AW_STORM_POSE_PLAY:AW_STORM_POSE_END;
    p->storm_frame=AW_WeatherStormPoseStep(&p->storm,want,dt*aw_anim_kit_speed,k[0],k[1],k[2],k[3],t->rate);
    if(p->storm_frame>=0){p->storm_num=NUM_FOR_EDICT(e);p->storm_send=pick_sends;storm_now++;storm_posed++;}
}
static int storm_of_number(int n,float *frame) {
    int i;
    if(!storm_now)return 0;
    for(i=0;i<PICKERS;i++){
        const picker_t *p=&pickers[i];
        if(p->storm_frame>=0 && p->storm_send==pick_sends && p->storm_num==n && p->e && !p->e->free){
            *frame=(float)p->storm_frame;return 1;
        }
    }
    return 0;
}
extern int (*aw_items_storm_frame)(int entity,float *frame);   /* aw_items.c */
void AW_AnimPickPostSend(void) {
    int i;
    for(i=0;i<PICKERS;i++){
        picker_t *p=&pickers[i];
        if(!p->applied)continue;
        p->applied=0;
        if(p->e && !p->e->free)p->e->v.frame=p->saved;
    }
}
/* the table E's picks are on: a turned NPC's is the werewolf's once its picker drove it (NPC-WEREWOLF-NO-MODEL-66; a
 * werewolf casts nothing: its table has no spellcast group), every other actor's its own */
static const aw_skel_table_t *pick_table(edict_t *e) {
    picker_t *p=picker_of(e,0);
    if(p && p->table && AW_MwscriptWerewolfNpc(e))return p->table;
    return table_of(e);
}
/* ACTOR-ATTACK-ONE-CLOCK-69 (aw_animkit.h): the clock of E's swing or shot, asked by the fight when it starts. Every
 * swing ran on one engine attack group of the layout (the hand-to-hand chop, about 1 s with the blow at 0.714 of it)
 * while the pick above showed the weapon's own group stretched onto it: the blow landed off the shown hit key (a
 * one-handed thrust two table frames after it) and every class and type took the same time. Here the span the pick
 * will show (the same state as drive sets: the stance's weapon, the attack type, the large follow; the same rules,
 * AW_AnimPick, and the same key lookup, key_frame) gives its own time at the table's rate and the share of it where
 * its hit key lies; drive then shows that span by the fight's own clock. The rule from OpenMW 0.53
 * mwmechanics/character.cpp (read, not copied): the weapon group's own sections at its key times scaled by the
 * weapon's speed (1716-1717, 1785-1786, 1805-1806), the damage at the group's "<type> hit" key (1083-1109), a shot at
 * "shoot release" (1150-1157). 0 (the fight keeps its layout's clock) whenever the send would not pick that span: no
 * table (a baked actor), the pick or the kit off, a forced actor, a layout without its attack group, a model not in
 * the cache (no load for a timing), a turned NPC before its picker has the werewolf's table, or a group or key missing.
 * A creature's own attackN is timed too since v0.0.70-dev6 (its "hit" key, else its start), the group being the one of
 * the fight's attack type (CREATURE-ATTACK-PICTURE-DAMAGE-APART-69; it was rolled at the send). Cost: once per swing, a
 * few lookups of the table's groups and keys by name; nothing read from disk, nothing kept. */
/* the table E's next pick of engine group GROUP is made on, as the send makes it (NULL: the send would not pick it, so
 * the fight keeps its layout's clock), and E's picker (NULL before its first send) and werewolf form */
static const aw_skel_table_t *timing_table(edict_t *e,int group,picker_t **pp,int *were_out) {
    const aw_skel_table_t *t;const aw_anim_t *a;picker_t *p;model_t *m;int mi,were;
    if(!AW_ANIMKIT || !e || e->free || !sv.active || !pick_on || !aw_anim_kit_enabled || forced_now(e))return NULL;
    if((mi=(int)e->v.modelindex)<=0 || mi>=MAX_MODELS || !(m=sv.models[mi]) || m->type!=mod_alias)return NULL;
    p=picker_of(e,0);were=AW_MwscriptWerewolfNpc(e);
    if(were)t=p?p->table:NULL;                        /* posed on the werewolf's table once its picker drove it */
    else t=Cache_Check(&m->cache)?table_of(e):NULL;
    a=AW_AnimOf(e);
    if(!t || !(t->rate>0) || !a->from_layout || !a->g[group].present)return NULL;
    *pp=p;*were_out=were;
    return t;
}
int AW_AnimKitAttackTiming(edict_t *e,int attack,float *seconds,float *hit_fraction) {
    aw_pick_state_t s;aw_pick_t o;const aw_skel_table_t *t;picker_t *p=NULL;int g,were=0;
    if(!(t=timing_table(e,AW_ANIM_ATTACK,&p,&were)))return 0;
    memset(&s,0,sizeof(s));
    s.weapon=(signed char)(p && p->fighting?p->weapon:were?AW_PW_HANDTOHAND:weapon_of(e));   /* drive's draw */
    attack_state(&s,attack);
    if(!AW_AnimPick(&s,has_of(p,e),(void *)t,&o) || !o.hit[0] || (g=AW_SkelGroup(t,o.group))<0)return 0;
    /* ACTOR-SWING-STRENGTH-NOT-SHOWN-69: a melee swing of a known strength takes the time of its three sections, the
     * blow at the end of the release (the same plan drive shows: swing_plan); a shot, or a group without the keys, the
     * one span as before */
    {float x=AW_CombatSwingStrength(e),plan[6];
     if(x>=0 && strncmp(o.start,"shoot",5) && swing_plan(t,g,s.attack,x,plan))return AW_PickSwingClock(plan,t->rate,1,seconds,hit_fraction);}
    /* CREATURE-ATTACK-PICTURE-DAMAGE-APART-69: a creature's own attackN without a "hit" key lands its blow at its start
     * (OpenMW 0.53 character.cpp handleTextKey 1110-1146) */
    {int from=key_frame(t,g,o.start),hit=key_frame(t,g,o.hit);
     if(hit<0 && !strcmp(o.hit,"hit"))hit=from;
     return AW_PickAttackClock(from,hit,key_frame(t,g,o.stop),t->rate,1,seconds,hit_fraction);}
}
/* CREATURE-ATTACK-PICTURE-DAMAGE-APART-69 (aw_animkit.h): how many of its own attack groups (attack1, attack2 ...) the
 * pick chooses E's attack from: a creature whose table has no group for its weapon stance (a creature that is not
 * two-legged, OpenMW's "randomize attacks for non-bipedal creatures"); 0 for an actor whose attack is a weapon's group,
 * and under the conditions AW_AnimKitAttackTiming gives 0 for. The fight rolls its attack type among them at the swing's
 * start, so the group shown and the damage dealt are one roll (OpenMW 0.53 character.cpp chooseRandomAttackAnimation
 * 894-907, the damage type by the group's number in handleTextKey 1083-1146; read, not copied). At most three (the
 * attack types). Cost: once per swing, a few lookups of the table's groups by name. */
int AW_AnimKitOwnAttacks(edict_t *e) {
    aw_pick_state_t s;aw_pick_t o;const aw_skel_table_t *t;picker_t *p=NULL;int were=0,n;char name[16];aw_pick_has_t h;
    if(!(t=timing_table(e,AW_ANIM_ATTACK,&p,&were)) || were)return 0;
    memset(&s,0,sizeof(s));
    s.weapon=(signed char)(p && p->fighting?p->weapon:weapon_of(e));
    attack_state(&s,0);
    h=has_of(p,e);
    if(!AW_AnimPick(&s,has_of(p,e),(void *)t,&o) || strncmp(o.group,"attack",6))return 0;   /* a weapon's group: none */
    for(n=0;n<3;n++){snprintf(name,sizeof(name),"attack%d",n+1);if(!h((void *)t,name))break;}
    return n;
}
/* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70 (aw_combat.c aw_combat_shot_release, declared there; bound in AW_AnimPickInit):
 * the share of the player's first-person swing with ranged WEAPON (the sheet's 10 bow, 11 crossbow, 12 thrown) at which
 * his shot leaves, by the group's own "shoot release" key (aw_combat_rules.c AW_CombatShotReleaseShare, the hands'
 * 10 poses). The keys are read from the common humanoid table (progs/humanoid.awsk, the original's base_anim.nif, whose
 * ranged groups put the release where its first-person file does) only while it is in memory (the people about hold
 * it): never loaded for this; each weapon's share kept once read (the game's data does not change). -1 while unknown:
 * the shot leaves at the punch's hit moment, as before. Cost: once per swing, a look at a kept number; the first time,
 * three key lookups by name. */
const aw_skel_table_t *AW_SkelTableLoaded(const char *name);                 /* aw_skel_load.c, declared there */
float AW_CombatShotReleaseShare(int from,int release,int to,int frames);    /* aw_combat_rules.c, declared there */
extern float (*aw_combat_shot_release)(int weapon);                         /* aw_combat.c, declared there */
#define HAND_SWING_POSES 10   /* the first-person swing's poses (tools/prepare_hands.py stance_clips: punch 10) */
static float shot_shares[3]={-1,-1,-1};
static float shot_release(int weapon) {
    static const char *const groups[3]={"bowandarrow","crossbow","throwweapon"};
    const aw_skel_table_t *t;int i=weapon-10,g;float r;
    if(i<0 || i>2)return -1;
    if(shot_shares[i]>0)return shot_shares[i];
    if(!(t=AW_SkelTableLoaded("progs/humanoid.awsk")) || (g=AW_SkelGroup(t,groups[i]))<0)return -1;
    r=AW_CombatShotReleaseShare(key_frame(t,g,"shoot start"),key_frame(t,g,"shoot release"),
                                key_frame(t,g,"shoot follow stop"),HAND_SWING_POSES);
    if(r>0)shot_shares[i]=r;
    return r;
}
/* ACTOR-ATTACK-ONE-CLOCK-69 (aw_animkit.h): the time of E's hit recovery that starts now. Every hit played a random
 * hit1..hitN stretched onto the layout's one hit group (hit1's length) and ended with it. Here the roll is made now and
 * kept for the send (drive: hit_rolled), the pick names the same hitN, and its own span ("start" .. "stop") at the
 * table's rate is the time the fight holds the recovery, shown by the fight's own clock. Rule from OpenMW 0.53
 * mwmechanics/character.cpp refreshHitRecoilAnims (read, not copied): a random hitN, the hit state ends when that
 * group stops playing (407-423, 455-462). 0 (the layout's hit group times it) under the same conditions as above. */
int AW_AnimKitHitTiming(edict_t *e,float *seconds) {
    aw_pick_state_t s;aw_pick_t o;const aw_skel_table_t *t;picker_t *p=NULL;int g,from,to,were=0;
    if(!(t=timing_table(e,AW_ANIM_HIT,&p,&were)) || (!p && !(p=picker_of(e,1))))return 0;
    memset(&s,0,sizeof(s));
    s.weapon=(signed char)(p->fighting?p->weapon:were?AW_PW_HANDTOHAND:weapon_of(e));s.event=AW_PE_HIT;
    p->roll=(unsigned char)AW_Roll(256);p->hit_rolled=1;s.roll=p->roll;   /* the send picks the same hitN */
    if(!AW_AnimPick(&s,has_of(p,e),(void *)t,&o) || (g=AW_SkelGroup(t,o.group))<0)return 0;
    from=key_frame(t,g,o.start);to=key_frame(t,g,o.stop);
    if(from<0 || to<=from)return 0;
    *seconds=(float)(to-from)/t->rate;
    return 1;
}
/* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69 (aw_animkit.h): 1 while E plays its draw; the fight starts no swing or shot under
 * it (OpenMW 0.53 character.cpp updateWeaponState: an attack starts only once the weapon is equipped, read, not
 * copied). A first swing used to start under the draw's pose, its blow landing while the draw was shown. */
/* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: only a draw the send still plays (driven in this send or the one before): one it
 * stopped playing (the actor's model out of the cache, its picker past the table) no longer holds the fight for good;
 * the fight's own limit puts the set in the hand then (aw_combat.c items_hold_until) */
/* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76 (aw_combat.c action_turn and the fight frame, which declare it): 1 while the send
 * has not yet brought E's stance round to the one its fight's action needs (SPELL: the spell stance, else the weapon's
 * or the fists'): a put-away whose next draw is still to come, a draw that plays, or the other stance still up. No
 * attack or cast starts under it (OpenMW 0.53 character.cpp readyToStartAttack 3034-3040: only with the weapon or
 * the spell equipped; read, not copied). 0 when the send does not drive E (a baked actor, the kit off, out of the
 * cache, a turned NPC on the werewolf's table, a script's group held): the fight goes on as before. Cost: one picker
 * lookup a reaction. */
int AW_AnimKitStanceWaits(edict_t *e,int spell);
int AW_AnimKitStanceWaits(edict_t *e,int spell) {
    picker_t *p=e?picker_of(e,0):NULL;
    if(!p || !p->fighting || p->send+1<pick_sends || p->src<0 || p->over_hold)return 0;
    return p->rearm || (p->over_from>=0 && p->over_event==AW_PE_EQUIP) || (p->weapon==AW_PW_SPELL)!=(spell!=0);
}
int AW_AnimKitDrawing(edict_t *e) {
    picker_t *p=e?picker_of(e,0):NULL;
    return p && p->over_from>=0 && p->over_event==AW_PE_EQUIP && p->send+1>=pick_sends;
}
/* ACTOR-KNOCKOUT-NO-GET-UP-69 (aw_animkit.h): the get-up's end as the send plays it. The original ends the knockout's hit
 * state when its group stops playing (OpenMW 0.53 character.cpp refreshHitRecoilAnims 407-419; read, not copied); the
 * fight asks this each think while its fighter gets up. Cost: one picker lookup. */
int AW_AnimKitKnockoutDone(edict_t *e) {
    picker_t *p=e?picker_of(e,0):NULL;
    if(!p || !p->kclock || p->last.event!=AW_PE_KNOCKOUT || p->gi<0 || realtime-p->seen>.5)return -1;
    return p->kdone;
}
/* 1 when the send will play E's put-away once its fight slot is let go: a resident (driven without a slot) on a table
 * the pick drives, its stance's group with an unequip span. The fight then leaves its weapon and shield in the hand
 * until that put-away's detach key (AW_CombatSheathed), as the original hides them only there. */
int AW_AnimKitSheathes(edict_t *e) {
    aw_pick_state_t s;aw_pick_t o;const aw_skel_table_t *t;picker_t *p=NULL;int were=0;
    if(!e || e->free || strcmp(pr_strings+e->v.classname,"aw_npc") || !(t=timing_table(e,AW_ANIM_IDLE,&p,&were)) || were ||
       !p || !p->fighting)return 0;
    memset(&s,0,sizeof(s));s.weapon=(signed char)p->weapon;s.event=AW_PE_UNEQUIP;
    return AW_AnimPick(&s,has_of(p,e),(void *)t,&o) && AW_SkelGroup(t,o.group)>=0;
}
void AW_AnimPickCast(edict_t *e,int range) {
    picker_t *p;const aw_skel_table_t *t=pick_table(e);aw_pick_state_t s;
    if(!t || !(p=picker_of(e,1)))return;
    memset(&s,0,sizeof(s));s.weapon=AW_PW_SPELL;s.event=AW_PE_CAST;s.range=(unsigned char)(range>=0 && range<3?range:0);
    over(p,t,s);
}
/* MWScript PlayGroup / LoopGroup (rule from OpenMW apps/openmw/mwscript/animationextensions.cpp OpPlayAnim and
 * OpLoopAnim, mwmechanics/character.cpp playGroup: the group once, or COUNT more times, then back to what the state
 * plays): the group's whole span over the source, as a cast plays; a hit, a fall or a death ends it. 0: the actor
 * has no skeletal table or no such group. */
int AW_AnimPickScripted(edict_t *e,const char *group,int count) {
    picker_t *p;const aw_skel_table_t *t=e?pick_table(e):NULL;int g;aw_skel_group_t gg;
    if(!t || !group || (g=AW_SkelGroup(t,group))<0 || !(p=picker_of(e,1)))return 0;
    AW_SkelGroupAt(t,g,&gg);
    if(p->over_from>=0)over_items(p,0,1);        /* ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69: a draw or put-away ends */
    p->over_event=0;
    p->over_from=(int)gg.first;p->over_to=(int)gg.last;p->over_t=0;p->over_loops=count>0?count:0;
    /* HEART-OF-LORKHAN-LOOK-62: a group that does not loop stays (the Heart's death1), and its sound keys play from its
     * first frame on */
    p->over_hold=(unsigned char)AW_AnimKitScriptHolds(gg.name,AW_SkelKeyFrame(t,g,"loop start")>=0);
    p->over_said=p->over_from-1;
    strncpy(p->group,gg.name,sizeof(p->group)-1);p->group[sizeof(p->group)-1]=0;p->rule="script PlayGroup";
    return 1;
}
/* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: a turned NPC's wander idle (aw_ambient.c play_idle and idle_over, which declare
 * both). OpenMW 0.53 aiwander.cpp playIdle and checkIdle 719-745 (read, not copied): playAnimationGroup(actor,
 * "idleN", 0, 1), once, then checkAnimationPlaying, on the body the actor has; an NPC in werewolf form has the
 * werewolf's skeleton and animation (npcanimation.cpp updateNpcBase). The package plays the idle's frames of the
 * actor's own table, which the send leaves alone for a person; a turned NPC is drawn at its picks on the werewolf's
 * table, where the send stood it on the werewolf's idle whatever the package played, so the werewolf's idle2 to
 * idle9 never showed. Here the werewolf's own idleN, once, over what its state plays, as a script's PlayGroup plays
 * it (AW_AnimPickScripted). Returns the seconds it plays (its frames at its table's rate and the kit's speed); 0 when
 * the werewolf has no such group (a bad idle, aiwander.cpp mBadIdles); -1 when no send has picked the actor on the
 * werewolf's table yet (the first frames after the change): the package chooses again at its next think. Cost: a
 * picker lookup and a group lookup by name per idle chosen; nothing for a person. */
static const char were_idle_rule[]="wander idle (aiwander.cpp playIdle)";
static unsigned long were_idles;
float AW_AnimPickWereIdle(edict_t *e,const char *group);
float AW_AnimPickWereIdle(edict_t *e,const char *group) {
    picker_t *p=e?picker_of(e,0):NULL;const aw_skel_table_t *t;aw_skel_group_t gg;int g;
    if(!p || !(t=p->table) || p->src!=-1 || !(t->rate>0) || !AW_MwscriptWerewolfNpc(e))return -1;
    if(!group || (g=AW_SkelGroup(t,group))<0 || !AW_AnimPickScripted(e,group,0))return 0;
    AW_SkelGroupAt(t,g,&gg);
    p->rule=were_idle_rule;were_idles++;
    return (float)(gg.last-gg.first+1)/t->rate/(aw_anim_kit_speed>.05f?aw_anim_kit_speed:.05f);
}
/* aiwander.cpp checkIdle: 1 while the idle AW_AnimPickWereIdle started still plays over the turned NPC (a hit, a fall,
 * a death, a script's group, a cast or the change back end it) */
int AW_AnimPickWereIdlePlaying(edict_t *e);
int AW_AnimPickWereIdlePlaying(edict_t *e) {
    picker_t *p=e?picker_of(e,0):NULL;
    return p && p->over_from>=0 && p->rule==were_idle_rule;
}
void AW_AnimPickSneak(edict_t *e,int on) {picker_t *p=picker_of(e,1);if(p)p->sneak=(unsigned char)(on!=0);}
void AW_AnimPickIdleChances(edict_t *e,const unsigned char chances[8]) {
    picker_t *p=picker_of(e,1);int i,any=0;
    if(!p)return;
    for(i=0;i<8;i++){p->chances[i]=chances[i];if(chances[i])any=1;}
    p->has_chances=(unsigned char)any;p->idle_until=0;
}
int AW_AnimPickGroup(edict_t *e,char *out,int size) {
    picker_t *p=picker_of(e,0);
    if(!p || !p->group[0] || size<1)return 0;
    strncpy(out,p->group,(size_t)size-1);out[size-1]=0;
    return 1;
}
/* dbg animkit pick ... (the animation kit's command: no command record or setting of its own, the resident registry
 * budget unchanged). ARG(n): the word after "pick". */
#define ARG(n) Cmd_Argv((n)+1)
static void pick_command(void) {
    int argc=Cmd_Argc()-1;const char *w=argc>1?ARG(1):"";edict_t *e=target();picker_t *p;
    if(!strcmp(w,"on") || !strcmp(w,"off")){
        pick_on=!strcmp(w,"on");
        Con_Printf("Animation groups by state %s.\n",pick_on?"on: every group by OpenMW's rules":"off: the kit's engine groups only");
        return;
    }
    if(argc==1){
        Con_Printf("Animation groups by state %s: %lu frames placed, %lu group changes.\n",pick_on?"on":"off",pick_driven,pick_changes);
        /* ACTOR-DRAW-STOPS-LEGS-69 */
        Con_Printf("Draws and put-aways over the walk: %lu frames sent with the torso on the draw (%d this send).\n",
                   torso_layered,torso_now);
        /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: a stance without its own gait (the spell stance, the crossbow) */
        Con_Printf("Stances on the torso over a gait for the legs only: %lu frames sent (the spell stance's idlespell, "
                   "the crossbow's).\n",upper_layered);
        /* CREATURE-SHIELD-ON-STRIKING-HAND-69: the picks dropped with the old server's edicts and at an actor's spawn */
        Con_Printf("Picks started afresh: %lu new servers, %lu spawns into an edict that had picks.\n",pick_resets,
                   pick_spawn_drops);
        /* ACTOR-ANIM-GROUPS-NEVER-PLAYED-76: the turned NPCs' wander idles played on the werewolf's table */
        Con_Printf("Wander idles of turned NPCs on the werewolf's table: %lu.\n",were_idles);
        {   /* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: the picker table */
            int i,used=0;
            for(i=0;i<PICKERS;i++)used+=pickers[i].e && !pickers[i].e->free && pickers[i].send+1>=pick_sends;
            Con_Printf("Picker table: %d of %d in use; this send %d actors driven, %d past the table; most in one send %d; "
                       "past the table in all %lu (sent on their own engine groups); a resident's picker given to a "
                       "fighter %lu times.\n",used,PICKERS,pick_drove_now,pick_past_now,pick_most,pick_past,pick_taken);
        }
        /* ACTOR-SWING-STRENGTH-NOT-SHOWN-69 */
        Con_Printf("Swings by strength: %lu plans read (wind-up, release, follow-through), %lu groups without the keys "
                   "(one span).\n",plans_read,plans_refused);
        {   /* NPC-WEAPON-GRIP-WRONG-69: the held items posed again at the frame sent (aw_items.c AW_ItemsPreSend) */
            void AW_ItemsPreSendCount(unsigned long *sets,unsigned long *lights,float *far_units,int *shown_now);
            unsigned long sets,lights;float far_units;int shown_now;
            AW_ItemsPreSendCount(&sets,&lights,&far_units,&shown_now);
            Con_Printf("Held items at the sent frame: %d sets shown; posed again %lu sets, %lu carried lights; largest "
                       "move %ld.%ld units.\n",shown_now,sets,lights,(long)far_units,(long)(far_units*10)%10);
        }
        {   /* ACTOR-HELD-ITEM-NOT-RACE-SCALED-69: held items drawn at their actor's race size (aw_items.c held_scale) */
            unsigned long AW_ItemsHeldScaled(void);
            Con_Printf("Held items drawn at their actor's race size: %lu.\n",AW_ItemsHeldScaled());
        }
        {   /* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 (v0.0.72): held items its record no longer has (aw_items.c) */
            void AW_ItemsOwnCounts(unsigned long out[3]);
            unsigned long c[3];
            AW_ItemsOwnCounts(c);
            Con_Printf("Held items taken from their actor: %lu out of a hand shown, %lu lights let go, %lu actors spawned "
                       "without one.\n",c[0],c[1],c[2]);
        }
        {   /* GUARD-WEAPON-INVISIBLE-65: the level's item tag tables, and the one of the NPC under the crosshair */
            int AW_ItemsTables(edict_t *actor,int counts[11],const char **model,int info[3]);
            int counts[11],info[3];const char *model="";
            int has=AW_ItemsTables(e,counts,&model,info);
            Con_Printf("Item tag tables: %d of %d this level, %d read with the tag's own frame count, %d given on "
                       "from a model nobody used (%d scans), %d tagged spawns found them all in use.\n",counts[0],
                       counts[1],counts[2],counts[4],counts[5],counts[3]);
            Con_Printf("Held items by the actors' own records: %d spawns, %d by their model's tag; %d of %d item model "
                       "names in use, %d refused.\n",counts[6],counts[7],counts[8],counts[9],counts[10]);
            {   /* ACTOR-RANGED-WEAPON-NOT-HELD-69: models without a tag that hold their record's weapon or shield */
                unsigned long AW_ItemsStickArmed(void);
                Con_Printf("Held items on models without a tag (the stick figure's bones): %lu models.\n",
                           AW_ItemsStickArmed());
            }
            if(has)Con_Printf("%s: item tags of %s: %d frames, the model %d now (read against %d).\n",name_of(e),model,
                              info[0],info[1],info[2]);
        }
        if(e && (p=picker_of(e,0))!=NULL){
            Con_Printf("%s: %s (%s), stance %d, sneak %d%s, wander idle %d%s.\n",name_of(e),p->group[0]?p->group:"-",p->rule?p->rule:"-",
                       p->fighting?p->weapon:AW_PW_NONE,p->sneak || AW_MwscriptForcedSneak(e),
                       AW_MwscriptForcedSneak(e)?" (a script's ForceSneak)":"",p->idle,p->has_chances?"":" (no chances given)");
            /* ACTOR-STORM-POSE-51: its storm pose now, and how many were posed in this send */
            Con_Printf("%s: storm pose %s (frame %d); %d people shield their eyes now, %lu poses since the start.\n",
                       name_of(e),p->storm_frame>=0 && p->storm_send==pick_sends?(p->storm.tail?"lowering":"on"):"off",
                       p->storm_frame,storm_now,storm_posed);
        }
        {   /* ACTOR-ATTACK-ONE-CLOCK-69: the clock of its swing under way, else of its last one */
            float swing_s=0,swing_h=0,swing_q=-1;int k=e?AW_CombatSwingClock(e,&swing_s,&swing_h,&swing_q):0;
            if(k)Con_Printf("%s: swing clock %.3f s, the blow at %.3f of it, from %s (%s).\n",name_of(e),swing_s,swing_h,
                            k==2?"its table's keys":"its layout's attack group",swing_q>=0?"swinging now":"its last swing");
            /* ACTOR-SWING-STRENGTH-NOT-SHOWN-69: its swing's sections by strength, when its group has the keys */
            {picker_t *pp=k==2 && e?picker_of(e,0):NULL;
             if(pp && pp->plan_ok && pp->plan_gi)
                Con_Printf("%s: strength %.2f: wind-up frames %.1f-%.1f, release %.1f-%.1f, follow-through %.0f-%.0f.\n",
                           name_of(e),pp->plan_strength,pp->plan[0],pp->plan[1],pp->plan[2],pp->plan[3],pp->plan[4],
                           pp->plan[5]);}
            if((k=e?AW_CombatHitClock(e,&swing_s,&swing_q):0)!=0)
                Con_Printf("%s: hit recovery %.3f s, from %s (%s).\n",name_of(e),swing_s,
                           k==2?"its table's hit group":"its layout's hit group",swing_q>=0?"recovering now":"its last hit");
        }
        return;
    }
    if(!e || !table_of(e)){Con_Printf("dbg animkit pick: no skeletal NPC under the crosshair.\n");return;}
    if(!strcmp(w,"cast") && argc==3){
        const char *r=ARG(2);int range=!strcmp(r,"touch")?AW_PR_TOUCH:!strcmp(r,"target")?AW_PR_TARGET:AW_PR_SELF;
        AW_AnimPickCast(e,range);Con_Printf("%s casts (%s).\n",name_of(e),r);return;
    }
    if(!strcmp(w,"sneak") && argc==3){AW_AnimPickSneak(e,!strcmp(ARG(2),"on"));Con_Printf("%s sneaks: %s.\n",name_of(e),ARG(2));return;}
    if(!strcmp(w,"idle") && argc==10){
        unsigned char c[8];int i;
        for(i=0;i<8;i++){int v=Q_atoi(ARG(2+i));c[i]=(unsigned char)(v<0?0:v>100?100:v);}
        AW_AnimPickIdleChances(e,c);Con_Printf("%s: wander idle chances set.\n",name_of(e));return;
    }
    Con_Printf("dbg animkit pick [on/off / cast self/touch/target / sneak on/off / idle C2 .. C9]\n");
}
#undef ARG

/* ANIM-ALL-CHARACTERS-57: dbg animkit modes [all / play / player / 1p] (the kit's command: no command record or setting
 * of its own, the resident registry budget unchanged). Every animation mode the original has (aw_animpick_rules.inc
 * AW_PickModes) checked against the table of the actor under the crosshair (a creature that is not two-legged: a
 * creature's states, by its own groups only), else of the player's third-person body (player: that body always), each
 * mode by the group choice the game plays it with (AW_PickModeVerdict): present, falls back to another group, its group
 * without the section's key, or missing. One line per mode that is not present (all: every mode), the counts by family,
 * then "Animation modes: ..." in all. 1p: the first-person hands, each mode of the original's first-person file by the
 * hands' stance poses (AW_PickHandsPose). play: then the target's every group in turn (as cycle). Cost: only while
 * typed; nothing a frame, nothing allocated (docs/performance/DEBUG_COST.md). */
const aw_skel_table_t *AW_ViewBodyTable(void);    /* aw_view.c: the player's third-person body's table, NULL none */
const aw_skel_table_t *AW_ViewHandsTable(void);   /* aw_view.c: the first-person hands' table, NULL none */
typedef struct {const aw_skel_table_t *t;aw_pick_has_t has;int all,hands,count[AW_PV_COUNT],family[AW_PFAM_COUNT][AW_PV_COUNT];} modes_ctx_t;
static int modes_key(void *c,const char *group,const char *key) {
    const aw_skel_table_t *t=(const aw_skel_table_t *)c;int g=AW_SkelGroup(t,group);
    return g>=0 && key_frame(t,g,key)>=0;
}
static void modes_visit(const aw_pick_mode_t *m,void *v) {
    static const char *const words[AW_PV_COUNT]={"present","falls back to ","its group without the key","missing"};
    static const char *const parts[4]={"idle","draw","lower","swing"};
    modes_ctx_t *c=(modes_ctx_t *)v;char played[AW_PICK_NAME],stance[AW_PICK_STANCE];int r,part=0;
    const char *sep=m->variant[0]?" ":"";
    if(c->hands){
        if(!(m->flags&AW_PMF_FP))return;    /* not in the original's first-person file */
        r=AW_PickHandsPose(m,stance,&part) && AW_SkelGroup(c->t,stance)>=0?AW_PV_PRESENT:AW_PV_MISSING;
        c->count[r]++;c->family[m->family][r]++;
        if(r==AW_PV_PRESENT && c->all)Con_Printf("  %s%s%s: the hands' %s %s\n",m->group,sep,m->variant,stance,parts[part&3]);
        else if(r!=AW_PV_PRESENT)Con_Printf("  %s%s%s: no first-person pose\n",m->group,sep,m->variant);
        return;
    }
    r=AW_PickModeVerdict(m,c->has,modes_key,(void *)c->t,played);
    c->count[r]++;c->family[m->family][r]++;
    if(r!=AW_PV_PRESENT || c->all)
        Con_Printf("  %s%s%s: %s%s\n",m->group,sep,m->variant,words[r],r==AW_PV_FALLBACK?played:"");
}
static void modes_command(void) {
    const char *w=Cmd_Argc()>2?Cmd_Argv(2):"",*who="the player";edict_t *e=NULL;modes_ctx_t c;int kind=AW_PK_HUMANOID,i,n;
    memset(&c,0,sizeof(c));c.all=!strcmp(w,"all");c.hands=!strcmp(w,"1p");c.has=table_has;
    if(c.hands){c.t=AW_ViewHandsTable();who="the player's first-person hands";}
    else if(strcmp(w,"player") && (e=target())!=NULL && (c.t=table_of(e))!=NULL){
        who=name_of(e);c.has=has_of(NULL,e);
        if(AW_MwscriptCreatureNotBiped(e))kind=AW_PK_CREATURE;
    }else{e=NULL;c.t=AW_ViewBodyTable();}
    if(!c.t){
        Con_Printf("dbg animkit modes: %s.\n",c.hands?"no first-person hands loaded":
                   "no skeletal actor under the crosshair and no third-person body loaded");
        return;
    }
    Con_Printf("Animation modes of %s (%s table, %d groups; %s): %s.\n",who,c.hands?"hands":table_name(c.t),c.t->groups,
               kind==AW_PK_CREATURE?"a creature's states":c.hands?"the original's first-person file":"the original's humanoid file",
               c.all?"every mode":"the modes not present");
    n=AW_PickModes(kind,modes_visit,&c);
    if(c.hands)n=c.count[AW_PV_PRESENT]+c.count[AW_PV_MISSING];
    for(i=0;i<AW_PFAM_COUNT;i++){
        const int *f=c.family[i];
        if(f[0]+f[1]+f[2]+f[3])Con_Printf("  %s: %d present, %d fall back, %d without the key, %d missing.\n",
                                          AW_PickFamilyName(i),f[0],f[1],f[2],f[3]);
    }
    Con_Printf("Animation modes: %d present, %d fall back, %d without the key, %d missing, of %d.\n",
               c.count[AW_PV_PRESENT],c.count[AW_PV_FALLBACK],c.count[AW_PV_NO_KEY],c.count[AW_PV_MISSING],n);
    if(!strcmp(w,"play")){if(e)begin_cycle(0);else Con_Printf("dbg animkit modes play: no skeletal actor under the crosshair.\n");}
}
void AW_AnimPickInit(void) {
    pick_on=1;R_AliasTorsoLayer=torso_render;aw_items_torso_layer=torso_items;
    aw_items_spawned=pick_spawned;   /* CREATURE-SHIELD-ON-STRIKING-HAND-69: an actor's spawn drops its edict's picks */
    aw_items_storm_frame=storm_of_number;   /* ACTOR-STORM-POSE-51: the drawn pose and the held items */
    aw_combat_shot_release=shot_release;    /* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70: the player's shot at its key */
    /* zone.c's setting (MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75), registered by its first user: the cache itself
     * starts before the zone the cvar system copies its strings into. Until then its value is 0: Cache_Check, as before */
    Cvar_RegisterVariable(&aw_cache_peek);
}

/* ---- the combat playground (aw_arena.c animation mode; aw_animkit.h) ---- */
int AW_AnimKitSkeletal(int modelindex) {
    edict_t probe;memset(&probe,0,sizeof(probe));probe.v.modelindex=(float)modelindex;
    return table_of(&probe)!=NULL;
}
int AW_AnimKitCombatCycle(edict_t *e) {
    forced_t *f;const aw_anim_t *a;int g,any=0;
    release_all();
    if(!e || e->free || !(f=take(e)))return 0;
    f->table=table_of(e);
    if(!f->table){
        a=AW_AnimOf(e);
        for(g=0;g<AW_ANIM_GROUPS;g++)if(a->g[g].present)any=1;
        if(!any){release_all();return 0;}
    }
    cycle.on=1;cycle.combat=1;cycle.index=-1;cycle.played=0;cycle.started=realtime;
    cycle_next();
    Con_Printf("Combat animation cycle on %s: %s, every combat group in turn (dbg animkit stop).\n",name_of(e),
               f->table?table_name(f->table):"baked layout");
    return f->table?1:2;
}
void AW_AnimKitStop(void) {release_all();cycle.combat=0;}
/* NPC-FACE-GALLERY-RANKED-73 (aw_gallery.c, dbg npcgallery view): E stands still in its idle pose for a still. It is
 * forced as the kit forces an actor (its think held, so the resident idle steps nothing; the send's pick leaves a forced
 * actor alone) but plays no group: the tick leaves its frame where this puts it, the first frame of its table's idle
 * group, or of its baked layout's idle group (*IDLE 1; 0: no idle group, the frame it has). Every other forced actor is
 * given back first. Returns the frame, -1 when E cannot be held. AW_AnimKitStop gives it back. */
int AW_AnimKitHold(edict_t *e,int *idle) {
    forced_t *f;const aw_anim_t *a;aw_skel_group_t g;int group;
    *idle=0;
    if(!e || e->free)return -1;
    release_all();
    if(!(f=take(e)))return -1;
    f->table=table_of(e);
    if(f->table && (group=AW_SkelGroup(f->table,"idle"))>=0){AW_SkelGroupAt(f->table,group,&g);e->v.frame=(float)g.first;*idle=1;}
    else if(!f->table && (a=AW_AnimOf(e))!=NULL && a->g[AW_ANIM_IDLE].present){e->v.frame=(float)a->g[AW_ANIM_IDLE].base;*idle=1;}
    return (int)e->v.frame;
}
/* "weapononehand: slash" for the lead of the combat cycle: its group and, inside an attack group, the phase the
 * frame is in (the latest of the phase start keys at or before it, AW_SkelKeyFrame). */
int AW_AnimKitLabel(char *out,int size) {
    static const char *const phases[]={"equip","chop","slash","thrust","shoot","block","unequip",0};
    forced_t *lead=&forced[0];aw_skel_group_t g;char key[32];int i,best=-1,best_at=-1,at,frame;
    if(!cycle.on || !cycle.combat || !forced_count || size<8 || !lead->e || lead->e->free)return 0;
    if(!lead->table){
        if(lead->kit<0)return 0;
        Q_snprintf(out,size,"%s (baked)",aw_anim_group_names[lead->kit]);return 1;
    }
    if(lead->group<0)return 0;
    group_at(lead,&g);frame=(int)lead->e->v.frame;
    for(i=0;phases[i];i++){
        Q_snprintf(key,sizeof(key),"%s start",phases[i]);
        at=AW_SkelKeyFrame(lead->table,lead->group,key);
        if(at>=0 && at<=frame && at>=best_at){best=i;best_at=at;}
    }
    if(best>=0)Q_snprintf(out,size,"%s: %s",g.name,phases[best]);
    else Q_snprintf(out,size,"%s",g.name);
    return 1;
}

/* STATS-GYM-73 (aw_gym.c sets it only while a workout runs or its log is on; NULL otherwise): the gym's workout step
 * and log flush after each server frame */
void (*aw_gym_frame)(void);
#if !AW_ANIMKIT
static void compiled_out(void) {Con_Printf("dbg animkit: this engine was built without the animation kit (AW_ANIMKIT=0).\n");}
void AW_AnimKitInit(void) {Cmd_AddCommand("aw_animkit_cmd",compiled_out);aw_anim_kit_enabled=0;AW_SkelReleaseInit();AW_AnimPickInit();}
void AW_AnimKitTick(void) {AW_HandsTick();AW_CycleItemsFrame();if(aw_gym_frame)aw_gym_frame();}
float AW_AnimKitCast(edict_t *e,const char *variant) {(void)e;(void)variant;return -1;}
#else
/* aw_magic.c: E plays its table's spellcast group for VARIANT ("self", "touch", "target"), from the variant's start
 * key to its stop key, once (rule from OpenMW mwmechanics/character.cpp: the spell is cast on the group's "<variant>
 * release" key; nothing copied). Returns the seconds from the start key to the release key, or -1 when E has no
 * table, no spellcast group or no such keys (the caller then times the cast itself). */
float AW_AnimKitCast(edict_t *e,const char *variant) {
    const aw_skel_table_t *t=table_of(e);int g,start,rel,stop,i;forced_t *f=NULL;char key[40];
    if(!aw_anim_kit_enabled || !t || !(t->rate>0) || !variant || strlen(variant)>16)return -1;
    if((g=AW_SkelGroup(t,"spellcast"))<0)return -1;
    sprintf(key,"%s start",variant);start=AW_SkelKeyFrame(t,g,key);
    sprintf(key,"%s release",variant);rel=AW_SkelKeyFrame(t,g,key);
    sprintf(key,"%s stop",variant);stop=AW_SkelKeyFrame(t,g,key);
    if(start<0 || rel<start || stop<rel)return -1;
    for(i=0;i<forced_count;i++)if(forced[i].e==e)f=&forced[i];
    if(!f){
        if(!(f=take(e)))return -1;
        f->table=t;f->cast_only=1;f->prev_group=-1;
    }else if(!f->casting){f->prev_group=f->group;f->prev_t=f->t;}
    f->casting=1;f->cast_group=g;f->cast_to=stop;f->cast_rate=t->rate;
    e->v.frame=(float)start;
    return (rel-start)/t->rate;
}
#endif
#if AW_ANIMKIT
/* After the server frame: a forced group wins over every other driver of its actor's frame. */
void AW_AnimKitTick(void) {
    float dt;int i,done;
    AW_HandsTick();       /* the first-person hands (aw_hand_models.c; was world.qc aw_hands_update) */
    AW_CycleItemsFrame(); /* dbg cycleitems: one check while it runs, nothing otherwise */
    if(aw_gym_frame)aw_gym_frame();   /* dbg gym: a workout's step while one runs (STATS-GYM-73) */
    sync();
    {double now=AW_WorldClock();dt=(float)(now-last);last=now;}   /* LOOT-WINDOW-GAME-NOT-PAUSED-72: stands behind a window */
    /* a load or a stall stands still; a slow machine's long frames still play (SKEL-RUNTIME-COST-52: on the
     * slow-CPU preset, about 1.6 s a frame, the old 0.5 s cut left every forced group on its first frame) */
    if(dt<0 || dt>3.0f)dt=0;
    if(aw_player_steps)aw_player_steps();   /* the player's own footsteps (aw_glut.c; off by default) */
    if(!forced_count)return;
    if(!sv.active || forced_world!=sv.worldmodel){
        if(forced_world!=sv.worldmodel){memset(forced,0,sizeof(forced));forced_count=0;cycle.on=0;}  /* a new map: its edicts are gone */
        forced_world=sv.worldmodel;
        if(!sv.active)return;
    }
    for(i=0;i<forced_count;i++){
        forced_t *f=&forced[i];edict_t *e=f->e;
        if(!e || e->free){if(i==0)cycle.on=0;continue;}
        if(f->kit>=0){
            unsigned long crossed=0;
            e->v.frame=(float)AW_AnimAdvance(AW_AnimOf(e),&f->play,f->kit,dt,aw_anim_kit_speed,&crossed);
            /* the forced group's own sound keys: a creature's roar in its attack, scream in its hit (CREATURE-ANIM-SOUND-54) */
            AW_AnimSounds(e,AW_AnimOf(e),f->kit,crossed,AW_AnimMedium(e));
            if(cycle.on && cycle.combat && i==0){
                const aw_anim_group_t *k=&AW_AnimOf(e)->g[f->kit];float clip=k->count*k->step;
                f->t+=dt*aw_anim_kit_speed;
                if(f->t>=(clip>KIT_SECONDS?clip:KIT_SECONDS))cycle_next();
            }
        }else if(f->casting){
            /* the cast: start to stop of the variant, once (aw_magic.c plays the effect and its sounds) */
            float to=(float)f->cast_to;
            e->v.frame+=dt*aw_anim_kit_speed*f->cast_rate;
            if(e->v.frame>=to){
                f->casting=0;
                if(f->cast_only){release(f);memmove(f,f+1,(size_t)(forced_count-1-i)*sizeof(*f));forced_count--;i--;continue;}
                f->group=f->prev_group;f->t=f->prev_t;
            }
        }else if(f->table && f->group>=0){
            aw_skel_group_t g;int was=(int)e->v.frame;group_at(f,&g);
            /* the cycle's lead plays its group once; every other forced group loops */
            e->v.frame=(float)AW_AnimKitSpanFrame(g.first,g.last,f->table->rate,&f->t,dt*aw_anim_kit_speed,!(cycle.on && i==0),&done);
            /* a cast plays its whoosh on its own release keys (aw_halloween.c) */
            AW_SkelCastSound(e,f->table,f->group,was,(int)e->v.frame);
            if(cycle.on && i==0 && done)cycle_next();
        }else if(cycle.on && i==0)cycle_next();
        if(f->staged)AW_ItemsUpdate(e,f->items);
    }
    if(cycle.on && forced[0].group<0 && forced[0].table)cycle_next();
}

void AW_AnimKitInit(void) {
    AW_AnimPickInit();
    Cvar_RegisterVariable(&animkit);
    Cmd_AddCommand("aw_animkit_cmd",command);   /* not "aw_animkit": its cvar would shadow it (CONSOLE-COMMAND-SHADOWED-BY-CVAR-36) */
    sync();
    AW_SkelReleaseInit();   /* a room short of Fast RAM gets the tables and posed frames back first (aw_skel_release.c) */
}
#endif
