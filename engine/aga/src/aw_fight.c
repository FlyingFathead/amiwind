/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_fight.c: the debug fight controller and autoheal in the game (aw_fight.h; DBG-NPC-ATTACK-LOOT-73,
 * DBG-FIGHTALLHOSTILES-73, DBG-AUTOHEAL-73; docs/COMBAT.md "Automated fights").
 *
 * The player is played through his own inputs: the commands the keys are bound to, queued before the frame's commands
 * (the executor's frame, aw_exec.c), and the view turned toward the target as the mouse turns it (the client's view
 * angles, at AW_FIGHT_TURN_RATE). Each swing, block, hit and death is the combat layer's (aw_combat.c), the body's
 * search the use key's (aw_corpse.c) and its window's own keys (aw_cstrip.c); a potion is drunk with the inventory
 * window's own keys, as dbg inventory use drinks it (aw_winkeys.c AW_WinKeysRun: the window opened with the key the player
 * bound to it, after its opening's checks, and the potion's row used with its use key; since v0.0.75,
 * MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: up to then the window's Use was called without the window, dbg consume's route) and
 * a spell cast by the magic stance and the attack button (aw_cast.c). Nothing here sets a health, a hit or a death.
 *
 * Off (the default): no frame hook, nothing allocated. On: one pass a frame over the fight slots and the player's
 * numbers; the potion list is read from the inventory only when a heal is due, and again only when the carried items
 * change. New Game ends every run (AW_ResetRegister).
 * dbg autorest (PLAYTHROUGH-HEALTH-CHECK-REST-77) is here too: after a fight of the player's, the rest window's own
 * Until Healed (aw_wait.c AW_RestHealedBegin); and the fight back of an attacked dbg goto walk (aw_interact.c) starts
 * dbg fightallhostiles once from here (AW_FightBackStart). */
#include <stdlib.h>
#include <string.h>
#include "quakedef.h"
#include "aw_combat.h"   /* before aw_fight.h: the weapon rating takes its sheets (AW_FightArmRating) */
#include "aw_fight.h"
#include "aw_inventory.h"
#include "aw_actorstate.h"
#include "aw_cast.h"
#include "aw_effects.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_actors.h"
#include "aw_cstrip.h"
#include "aw_hand_models.h"
#include "aw_character.h"
#include "aw_listbox.h"
#include "aw_reset.h"
#include "aw_vanish.h"
#include "aw_world.h"
#include "aw_inspect.h"
#include "aw_aimpoint.h"     /* the one aim point of the automated aims (AIM-LEVEL-WALK-CENTRE-MASS-74) */
#include "aw_story.h"
#include "aw_interact.h"   /* the debug HUD's facing words */
#include "aw_log.h"
#include "aw_move.h"
#include "aw_winkeys.h"   /* the potion drunk with the inventory window's own keys (dbg inventory use) */
#include "aw_statswin.h"  /* the count box over the body's window (npcloot count N ITEM) */
#include "aw_activate.h"  /* the frame's one focus, by kind (the body's search, DBG-NPCLOOT-BODY-NOT-OPENED-76) */
#include "aw_localroute.h"
#include "aw_pathfind.h"  /* the walks' own floor probe (DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78) */
#include "aw_rest.h"      /* dbg autorest: the rest window's Until Healed (PLAYTHROUGH-HEALTH-CHECK-REST-77) */

/* declared where they are used, not in aw_combat.h (the CHIM world stage keys that header) */
int AW_CombatSwingClock(edict_t *e,float *seconds,float *hit,float *progress);
int AW_CombatActorFromAfar(edict_t *e);
int AW_CombatGuardReady(void);

#define KEYS_WAIT 60.0          /* seconds a run waits for the game to have the keys (the console, a window) */
#define NOT_REACHED 10.0f       /* seconds the walk may fail to close in before "not reached" */
#define FLEE_CHASE 15.0         /* seconds a fleeing target is followed without closing in before "fled" */
#define BODY_SETTLE 1.5         /* seconds after the death before the body is searched (its fall) */
#define OPEN_WAIT 2.0           /* seconds the window gets to open after the use key */
#define OPEN_TRIES 3
#define WINDOW_PACE .4          /* seconds between two actions in the window (each one seen in a clip) */
#define SKIPPED 8              /* fightallhostiles: targets that failed, not chosen again in the run */
#define MET 16                 /* fightallhostiles: the enemies met, by reference, each keeping its number */
#define IDLE_LOOK .5            /* seconds between two looks for a new hostile (fightallhostiles on) */
#define MAP_UNITS .25f          /* original units to map units (aw_combat.c SCALE) */

enum {ST_FIGHT=1,ST_BODY,ST_OPEN,ST_TAKE,ST_IDLE};
enum {HOLD_FORWARD=1,HOLD_BACK=2,HOLD_LEFT=4,HOLD_RIGHT=8,HOLD_ATTACK=16,HOLD_BLOCK=32,HOLD_RUN=64};
#define HOLDS 7
static const char *const hold_down[HOLDS]={"+forward\n","+back\n","+moveleft\n","+moveright\n","+attack\n","+aw_alt\n",
                                          "+speed\n"};
static const char *const hold_up[HOLDS]={"-forward\n","-back\n","-moveleft\n","-moveright\n","-attack\n","-aw_alt\n",
                                        "-speed\n"};
static const char *const command_words[4]={"","npcattack","npcloot","fightallhostiles"};
static const char *const command_names[4]={"dbg","dbg npcattack","dbg npcloot","dbg fightallhostiles"};

static struct {
    int on,stage,phase,held,swinging,open_tries,take_step,missing;
    int sub;char typed[8];   /* npcloot's count N ITEM: 1 after its Enter, 2 + the digits typed so far; N's digits */
    aw_fight_args_t a;
    edict_t *target;unsigned long ref;char name[48];
    char map[64];
    double started,target_from,stage_at,swing_end,keys_from,reach_at,flee_from;
    float reach,best_gap,stalled;
    /* DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78: seconds at an edge with the target no nearer, how far ahead the floor is
     * looked for this frame and how far this frame goes, the presses the edge took (AW_FIGHT_KEPT_...), said for this target */
    float edge_for,edge_look,edge_step,edge_fall;int kept,edge_said,edge_down;
    /* DBG-NPCATTACK-NO-SWINGS-73: the weapon stance asked of the stance function; the attack presses toward a swing
     * that has not come and since when; the crosshair's last pick (-1 not read) and how long it has been off the target;
     * the next trace line */
    int asked_stance,unanswered,pick;
    double unanswered_from,trace_at,down_from;   /* down_from: the real time the player went down, 0 while he is up */
    aw_fight_line_t line;   /* FIGHTALL-ALLY-IN-LINE-STALL-74: the line to the target, its clock in real time */
    int line_by;            /* what held it last: an edict, 0 the world or nothing read, -1 the blow finding no one */
    int blow,blow_said;   /* the blow's rule this frame (0 the target, an edict, -1 no one) and the last one said */
    int first;            /* the foe the blow takes this frame (the target, or another on the way), 0 none or not read */
    /* FIGHTALL-SWINGS-THROUGH-ALLY-74: the actors near the fight that it never strikes, each one's velocity measured over
     * at least 0.1 s of play (TRACK of them, the oldest replaced); the one last said near the blow's way; the swing
     * whose view is turned off one, and who */
    struct {int e;float at[2],vel[2];double t;} track[8];
    int track_next,ally_said,turn_swing,turn_e;
    int swings;                                   /* started on this target */
    aw_fight_counts_t sum,last,target_sum,target_last;
    int heals_from,target_heals_from,enemies,kills,fails,skips;   /* autoheal's uses at the run's and the target's start */
    unsigned long skipped[SKIPPED];
    /* FIGHTALL-ALLY-IN-LINE-STALL-74: the target's number among the enemies met (the order they were met in) and its health at
     * the last frame (the line starts afresh when it goes down) */
    int number,mets;unsigned long met[MET];float target_health;
    int before_count,before_kinds,looted,kinds;
    /* DBG-NPCLOOT-BODY-NOT-OPENED-76: the body's search (aw_fight.h aw_fight_body_t); its last phase and the walk round
     * said; the aim point, its distances from the eye and flat; the next trace line. What the focus holds and what
     * stands in the way are read again for each line that names them, never kept here. */
    aw_fight_body_t body;int body_phase,body_said;float body_at[3],body_dist,body_flat;double body_trace;
    /* DBG-FIGHT-FISTS-WEAPON-CARRIED-76: the right hand looked at (once a run): 0 not yet, 1 looked at, 2 its best
     * carried weapon being equipped and readied */
    int armed;
    /* the run's number (one a run started, never 0) and whether a walk's fight back started it (aw_fight.h
     * AW_FightBackStart, AW_FightBackEnd): only such a run is the walk's to end */
    unsigned serial;int walk;
} fight;
static unsigned fight_serials;   /* the last run's number (kept through New Game: a number is never given twice) */

static struct {
    int on,percent,how,uses,out_said,busy,stage,pressed,prev_kind,prev_index,was_stance;
    double tried,stage_at;
    float last_health,hp_before,mp_before;
    unsigned long carried;                        /* the carried items' mark when nothing heals (0: look again) */
    char last[160],prev_item[64],spell[32];
    int cost;
} heal;

/* DBG-READY-STANCE-73 (aw_fight.h "the stance"): one request at a time (the latest wins) and the stance lines */
static struct {
    int on,want,presses,result,lines;   /* a request going, its stance, its presses, how the last one ended; lines on */
    const char *who;                    /* who asked ("dbg ready", "dbg npcattack", "dbg autoheal" ...) */
    double asked,acted,line_at;         /* realtime: the request, its last press or equip, the last stance line */
    float waited;                       /* seconds of play since the request */
    int last;                           /* the stance the last line named, + 1 (0: none yet) */
    unsigned long presses_seen;         /* aw_hand_presses at the last line (a press since then is the player's) */
    char kept[64];                      /* the weapon dbg ready fists took off (dbg ready weapon puts it back on), or */
    int chosen;                         /* 1: the one a fight chose to equip (DBG-FIGHT-FISTS-WEAPON-CARRIED-76) */
    char right[64],left[64];            /* the hands' ids the last line named */
} stance;
static int stance_csv;                  /* stance.csv's header written (kept through New Game: one file a session) */

/* ---- reading the game ---- */
static edict_t *player(void){
    edict_t *p;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict) || p->free)return NULL;
    return p;
}
static float field(edict_t *e,const char *name,float fallback){
    eval_t *v=GetEdictFieldValue(e,(char *)name);
    return v?v->_float:fallback;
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
static int actor(edict_t *e){
    const char *c;
    if(e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    return !strcmp(c,"aw_npc") || !strcmp(c,"aw_creature") || !strcmp(c,"aw_corpse");
}
static int dead(edict_t *e){return AW_ActorIsDead(e);}   /* aw_actorhealth.c, ACTOR-HEALTH-STATES-74 */
/* the flat distance between the two bodies' sides (aw_combat.c gap_to), or how far B's head is under A's feet when that is
 * more: a foe on the floor below a landing is not in reach (DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78). The blow's own rule
 * takes no one whose feet are more than the reach below (aw_combat_rules.c AW_CombatContact); a foe above, a flyer, is
 * measured flat as before */
static float gap_between(edict_t *a,edict_t *b){
    float dx=b->v.origin[0]-a->v.origin[0],dy=b->v.origin[1]-a->v.origin[1];
    float r=(a->v.maxs[0]>8?a->v.maxs[0]:7.32f)+(b->v.maxs[0]>8?b->v.maxs[0]:7.32f);
    float flat=(float)sqrt(dx*dx+dy*dy)-r,down=a->v.origin[2]+a->v.mins[2]-b->v.origin[2]-b->v.maxs[2];
    return down>0 && down>flat?down:flat;
}
/* DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78 (aw_fight.h AW_FightKeepOff): the walks' own rule of a ledge, from the next step on;
 * DOWN 0: a floor he could not climb back from is one too, how far down in *FALL (0: no floor within the rule's own) */
static int edge_on(edict_t *p,float x,float y,float look,float step,int down,float *fall){
    float d,z,was=p->v.origin[2],at=0;int k,is,n=(int)(look/AW_LR_LEDGE_RUN+.99f);
    *fall=0;
    if(n>AW_FIGHT_EDGE_PLACES)n=AW_FIGHT_EDGE_PLACES;
    for(k=0;k<=n;k++){
        d=AW_FightEdgePlace(look,step,k,n);
        if(!(d>0))continue;
        is=AW_PathfindLedge(p,p->v.origin[0]+x*d,p->v.origin[1]+y*d,&z);
        if(is>0)return 1;
        if(is<0){at=-1;continue;}   /* a wall or water: the floor past it is judged from there on */
        if(!down && at>=0 && AW_LocalOneWay(was,z,d-at)){*fall=was-z;return 1;}
        was=z;at=d;
    }
    return 0;
}
static int edge_that_way(void *context,int forward,int side){
    edict_t *p=(edict_t *)context;float yaw=cl.viewangles[YAW]*(float)(M_PI/180),c=Q_CosRad(yaw),s=Q_SinRad(yaw);
    float x=c*forward+s*side,y=s*forward-c*side;
    if(forward && side){x*=.70710678f;y*=.70710678f;}
    return edge_on(p,x,y,fight.edge_look,fight.edge_step,fight.edge_down,&fight.edge_fall);
}
/* whether an edge is asked for at all: he stands on a floor, not in water */
static int edge_asked(edict_t *p){return ((int)p->v.flags&FL_ONGROUND) && p->v.waterlevel<2;}
int AW_FightEdgeAhead(edict_t *p,float x,float y,float most){
    float *v=p->v.velocity,speed=(float)sqrt(v[0]*v[0]+v[1]*v[1]),look=AW_FightEdgeLook(speed,(float)host_frametime),fall;
    return edge_asked(p) && edge_on(p,x,y,look<most?look:most,speed*(float)host_frametime,1,&fall);
}
static void counts_now(aw_fight_counts_t *c){
    const aw_combat_stats_t *s=AW_CombatStats();
    memset(c,0,sizeof(*c));
    if(!s)return;
    c->swings=s->player_swings;c->hits=s->player_hits;c->misses=s->player_misses;c->blocks=(int)s->player_blocks;
    c->dealt=s->dealt_health;c->taken=s->taken_health;
}
/* "normal play", or "assisted: " with each aid on now */
static void mode_words(edict_t *p,char *out,int size){
    char aids[64];int f=AW_VanishFlags(p);
    aids[0]=0;
    if(AW_Vanished(p))Q_strcpy_bounded(aids,"vanish",sizeof(aids));
    else{
        if(f&FL_GODMODE)Q_strcpy_bounded(aids,"god mode",sizeof(aids));
        if(f&FL_NOTARGET)Q_snprintf(aids+strlen(aids),sizeof(aids)-strlen(aids),"%snotarget",aids[0]?", ":"");
        if((int)p->v.movetype==MOVETYPE_NOCLIP)Q_snprintf(aids+strlen(aids),sizeof(aids)-strlen(aids),"%snoclip",aids[0]?", ":"");
    }
    /* ROUTE-WALK-DEBUG-ASSIST-77: dbg smite kills who fights the player in its radius (aw_smite.c), not this fight */
    if(AW_SmiteOn())Q_snprintf(aids+strlen(aids),sizeof(aids)-strlen(aids),"%ssmite",aids[0]?", ":"");
    if(aids[0])Q_snprintf(out,size,"assisted: %s",aids);
    else Q_strcpy_bounded(out,"normal play",(size_t)size);
}
/* where the player stands, as dbg tp id says it, and where T stands */
static void place_line(const char *command,edict_t *p,edict_t *t){
    long cx=0,cy=0;char cell[64],view[24],at[64],global[64];const char *region=NULL;vec3_t g;int where;
    cell[0]=at[0]=0;
    AW_FightViewWords(p->v.v_angle,view,sizeof(view));
    if(t && !t->free)Q_snprintf(at,sizeof(at),"; %s at %ld %ld %ld",name_of(t),(long)t->v.origin[0],(long)t->v.origin[1],
                                (long)t->v.origin[2]);
    if(AW_WorldToSource(sv.name,p->v.origin,g))Q_snprintf(global,sizeof(global),"global %ld %ld %ld",(long)g[0],(long)g[1],
                                                         (long)g[2]);
    else Q_strcpy_bounded(global,"global not known here",sizeof(global));
    where=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
    if(where==1)
        Con_Printf("dbg %s: at map %s, Exterior, cell %ld,%ld (%s), local %ld %ld %ld, %s, facing %s%s\n",command,sv.name,cx,
                   cy,region?region:"region unknown",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],global,
                   view,at);
    else
        Con_Printf("dbg %s: at map %s, %s, cell \"%s\", local %ld %ld %ld, %s, facing %s%s\n",command,sv.name,
                   where==2?"Interior":"Interior or Exterior not known",where==2?cell:"unknown",(long)p->v.origin[0],
                   (long)p->v.origin[1],(long)p->v.origin[2],global,view,at);
}

/* ---- the player's inputs ---- */
static void fight_hold(int want){
    int k;
    for(k=0;k<HOLDS;k++){
        int bit=1<<k;
        if((want&bit) && !(fight.held&bit))Cbuf_AddText((char *)hold_down[k]);
        else if(!(want&bit) && (fight.held&bit))Cbuf_AddText((char *)hold_up[k]);
    }
    fight.held=want;
}
/* TOOLKIT-LIVE-TEST-VIEW-73: dbg watchpace (aw_watchpace.c) sets the watchable turn rate here while it is on (degrees a
 * second, below the mouse's); 0 (off, the default): the view turns at AW_FIGHT_TURN_RATE, as the quick mouse */
float aw_fight_watch_rate;
static float turn_step(void){
    float step=AW_FIGHT_TURN_RATE*(float)host_frametime;
    if(aw_fight_watch_rate>0 && aw_fight_watch_rate<AW_FIGHT_TURN_RATE)step=aw_fight_watch_rate*(float)host_frametime;
    return step;
}
/* the view turned toward AT as the mouse turns it; what is left to turn into *YAW_LEFT and *PITCH_LEFT */
static void face(edict_t *p,const float *at,float *yaw_left,float *pitch_left){
    vec3_t eye;float yaw,pitch,step=turn_step();
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];
    yaw=AW_TpFacingYaw(eye,at);pitch=AW_TpPitch(eye,at);
    cl.viewangles[YAW]=AW_FightTurn(cl.viewangles[YAW],yaw,step);
    {float e=pitch-cl.viewangles[PITCH];
     if(e>step)e=step;
     if(e<-step)e=-step;
     cl.viewangles[PITCH]+=e;}
    cl.viewangles[ROLL]=0;
    if(yaw_left)*yaw_left=AW_FightAngleError(yaw,cl.viewangles[YAW]);
    if(pitch_left)*pitch_left=pitch-cl.viewangles[PITCH];
}
static void middle(edict_t *e,float *out){
    VectorCopy(e->v.origin,out);
    if(dead(e))out[2]+=AW_BODY_TOP*.5f;           /* a body lying: half its lying use box over its origin */
    else out[2]+=(e->v.mins[2]+e->v.maxs[2])*.5f;
}
/* DBG-NPCATTACK-NO-SWINGS-73, AIM-LEVEL-WALK-CENTRE-MASS-74: the point aimed at on a living target, as it stands this
 * frame: the one aim point of the automated aims (aw_aimpoint.c AW_AimPointOf, the same as dbg interact's face and
 * aw_aim's): a person at three quarters of its drawn height above its feet (its race's height and its own scale: the
 * upper body with the head in the view), a creature at the middle of its drawn body (the centre of its drawn frame's
 * box, the box the crosshair's pick tests, aw_inspect.c AW_InspectFrameCentre), else of its own box or its box. Before
 * v0.0.73 every living target was aimed at its box's middle (an NPC's belly, 16.6 over a mudcrab's feet whatever its
 * body); until v0.0.74 an NPC at 70 % of its box, 33.25 high whatever its race. *AIMED: the point and its words. */
static void aim_point(edict_t *e,float *out,aw_aimpoint_t *aimed){
    AW_AimPointOf(e,aimed);
    VectorCopy(aimed->point,out);
}
static void held_words(int held,char *out,int size){
    static const char *const names[HOLDS]={"forward","back","left","right","attack","block","run"};int k,n;
    out[0]=0;
    for(k=0;k<HOLDS;k++)if(held&(1<<k)){n=(int)strlen(out);Q_snprintf(out+n,size-n,"%s%s",n?" ":"",names[k]);}
    if(!out[0])Q_strcpy_bounded(out,"none",(size_t)size);
}
static void read_reach(void){
    const aw_fighter_t *f=AW_CombatPlayer();aw_fighter_t sheet;
    if(!f){AW_CombatPlayerSheet(&sheet);f=&sheet;}
    fight.reach=AW_CombatReach(&aw_combat_settings,f)*MAP_UNITS;
    fight.reach_at=realtime;
}

/* ---- the stance (DBG-READY-STANCE-73; aw_fight.h "the stance") ---- */
static void arm(void);
extern int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out);   /* aw_inventory.c: a loadout's item, else his own */
extern int AW_InventoryLoadoutOn(void);
static int right_weapon(void){
    aw_inventory_item_t it;
    return AW_InventoryHeldItem(AW_SLOT_RIGHT,&it) && it.category==AW_INV_WEAPON;
}
static int stance_now(edict_t *p){
    return AW_StanceOf((int)field(p,"aw_hand_state",0),field(p,"aw_hand_goal",0)!=0,AW_CastReady(),right_weapon());
}
static const char *item_kind(const aw_inventory_item_t *it){
    if(it->flags&AW_INV_LIGHT)return "light";
    if(it->flags&AW_INV_TOOL)return it->tool_kind==AW_TOOL_PICK?"lockpick":it->tool_kind==AW_TOOL_PROBE?"probe":"tool";
    if(it->category==AW_INV_WEAPON)return "weapon";
    if(it->category==AW_INV_ARMOUR)return "shield";
    return "item";
}
/* what a hand holds: "weapon Iron Saber (iron saber)", or "nothing"; its id into ID */
static void hand_words(int slot,char *id,int id_size,char *out,int size){
    aw_inventory_item_t it;
    if(!AW_InventoryHeldItem(slot,&it) || !it.id[0]){id[0]=0;Q_strcpy_bounded(out,"nothing",(size_t)size);return;}
    Q_strcpy_bounded(id,it.id,(size_t)id_size);
    Q_snprintf(out,size,"%s %s (%s)",item_kind(&it),it.name[0]?it.name:it.id,it.id);
}
/* the magic selected (the maintainer: what, if anything, is readied): the spell by its name and record id, a made spell
 * by its name, the enchanted item by its name and record id, or "nothing selected" */
static void magic_words(char *out,int size){
    int kind,index=AW_CastSelected(&kind),type,cost;char name[32],id[40];aw_inventory_item_t it;
    if(index>=0 && kind==0 && AW_ActorSpellInfo(index,&type,name,sizeof(name),&cost)){
        if(!AW_ActorSpellId(index,id,sizeof(id)))Q_strcpy_bounded(id,"no record id",sizeof(id));
        Q_snprintf(out,size,"spell %s (%s)",name,id);return;
    }
    if(index>=0 && kind==1 && AW_MadeSpellAt(index)){
        Q_snprintf(out,size,"made spell %s (no record id)",AW_MadeSpellAt(index)->name);return;
    }
    if(aw_state.magic.selected[0]){
        if(AW_InventoryRead(aw_state.magic.selected,&it))
            Q_snprintf(out,size,"enchanted item %s (%s)",it.name[0]?it.name:it.id,it.id);
        else Q_snprintf(out,size,"enchanted item (%s)",aw_state.magic.selected);
        return;
    }
    Q_strcpy_bounded(out,"nothing selected",(size_t)size);
}
/* what the stance S readies: the weapon, "fists: no weapon equipped", the magic selected, or nothing */
static void readied_words(int s,char *out,int size){
    char id[64],what[200];
    if(s==AW_STANCE_MAGIC){magic_words(what,sizeof(what));Q_snprintf(out,size,"magic: %s",what);return;}
    if(s==AW_STANCE_WEAPON){hand_words(AW_SLOT_RIGHT,id,sizeof(id),what,sizeof(what));Q_snprintf(out,size,"%s",what);return;}
    if(s==AW_STANCE_FISTS){Q_strcpy_bounded(out,"fists: no weapon equipped",(size_t)size);return;}
    Q_strcpy_bounded(out,s==AW_STANCE_NONE?"nothing: all put away":"nothing yet: the hands move",(size_t)size);
}
/* who made the change: the request that pressed or equipped since the last line, else a press of F or R it did not make
 * (the player's keys), else the game or a script (a change of form, a bound weapon, a restore) */
static const char *stance_who(void){
    if(stance.who && stance.acted>stance.line_at && realtime-stance.acted<3)return stance.who;
    if(aw_hand_presses!=stance.presses_seen)return "the player (F or R)";
    return "the game or a script";
}
/* a CSV field: no comma or line end in it */
static void csv_field(const char *in,char *out,int size){
    int i;
    for(i=0;in[i] && i<size-1;i++)out[i]=in[i]==',' || in[i]=='\n' || in[i]=='\r'?';':in[i];
    out[i]=0;
}
/* One line for a stance change: the console (the run log with it), and stance.csv (aw_log.c, written as it happens with
 * dbg logs live on, else kept for Exit game and dbg savelogs). Nothing when the stance and the hands are as the last
 * line said. */
static void stance_line(int now){
    char rid[64],lid[64],right[200],left[200],readied[220],magic[200],c[4][220];const char *who,*from;
    hand_words(AW_SLOT_RIGHT,rid,sizeof(rid),right,sizeof(right));
    hand_words(AW_SLOT_LEFT,lid,sizeof(lid),left,sizeof(left));
    if(stance.last==now+1 && !strcmp(rid,stance.right) && !strcmp(lid,stance.left))return;   /* nothing changed */
    readied_words(now,readied,sizeof(readied));magic_words(magic,sizeof(magic));
    who=stance.last?stance_who():"none known (the first line: the stance as found)";
    from=stance.last?AW_StanceWord(stance.last-1):"unknown";
    Con_Printf("Stance: %s -> %s at %.1f s, by %s; readied: %s; right hand: %s; left hand: %s; magic selected: %s\n",from,
               AW_StanceWord(now),realtime,who,readied,right,left,magic);
    if(!stance_csv){AW_LogHeader(AW_LOG_STANCE,"time_s,from,to,readied,right_hand,left_hand,magic_selected,by\n");stance_csv=1;}
    csv_field(readied,c[0],sizeof(c[0]));csv_field(right,c[1],sizeof(c[1]));csv_field(left,c[2],sizeof(c[2]));
    csv_field(magic,c[3],sizeof(c[3]));
    AW_LogPrintf(AW_LOG_STANCE,"%.2f,%s,%s,%s,%s,%s,%s,%s\n",realtime,from,AW_StanceWord(now),c[0],c[1],c[2],c[3],who);
    stance.last=now+1;Q_strcpy_bounded(stance.right,rid,sizeof(stance.right));
    Q_strcpy_bounded(stance.left,lid,sizeof(stance.left));
    stance.presses_seen=aw_hand_presses;stance.line_at=realtime;
}
/* aw_hands.c: the hands came to rest in another stance. A line while the lines are wanted (dbg ready log on, any dbg
 * ready command since, a fight or autoheal running, a request going, dbg logs live on); else only remembered */
static void stance_note(int settled){
    int now=settled==AW_HAND_SETTLED_DOWN?AW_STANCE_NONE:settled==AW_HAND_SETTLED_MAGIC?AW_STANCE_MAGIC:
            right_weapon()?AW_STANCE_WEAPON:AW_STANCE_FISTS;
    if(!stance.lines && !stance.on && !fight.on && !heal.on && !AW_LogLive()){
        aw_inventory_item_t it;   /* remembered with the hands' ids, so a later line says only a real change */
        stance.last=now+1;stance.presses_seen=aw_hand_presses;
        Q_strcpy_bounded(stance.right,AW_InventoryHeldItem(AW_SLOT_RIGHT,&it)?it.id:"",sizeof(stance.right));
        Q_strcpy_bounded(stance.left,AW_InventoryHeldItem(AW_SLOT_LEFT,&it)?it.id:"",sizeof(stance.left));
        return;
    }
    stance_line(now);
}
/* the inventory window's E on a hand's item (aw_worldui.c inventory_action 1): its script around it (PCSkipEquip,
 * OnPCEquip), the combat sheet told, its up or down sound (SOUND PARITY: OpenMW's ActionEquip and the window's unequip).
 * 0 when it did not take, with why into WHY (SIZE bytes; may be NULL) */
static int wear(const aw_inventory_item_t *it,int on,char *why,int size){
    const char *sound=AW_InventoryItemSound(it,on),*key;int ok;
    if(on && !AW_InventoryCanEquip(it)){
        key=AW_InventoryEquipRefusal();
        if(why && key)Q_snprintf(why,size,"the inventory refuses it now (the game's message %s)",key);
        else if(why)Q_strcpy_bounded(why,"the inventory refuses it now",(size_t)size);
        return 0;
    }
    AW_CombatEquipmentStore();
    if(!on){
        ok=AW_InventoryUnequip(&aw_state,it->id);
        if(ok && aw_inventory_equip_script)aw_inventory_equip_script(it,2);
    }else if(aw_inventory_equip_script && aw_inventory_equip_script(it,0)){   /* its script took the equipping */
        if(why)Q_strcpy_bounded(why,"its script took the equipping (OnPCEquip, PCSkipEquip)",(size_t)size);
        return 0;
    }else{
        ok=AW_InventoryEquip(&aw_state,it);
        if(ok && aw_inventory_equip_script)aw_inventory_equip_script(it,1);
    }
    if(!ok){if(why)Q_strcpy_bounded(why,on?"the inventory did not equip it":"the inventory did not take it off",(size_t)size);
            return 0;}
    AW_CombatEquipmentChanged();
    if(sound && aw_worldui_sound)aw_worldui_sound(sound);
    return 1;
}
static void stance_ask(int want,const char *who){
    stance.on=1;stance.want=want;stance.who=who;stance.asked=realtime;stance.acted=-100;stance.waited=0;
    stance.presses=0;stance.result=AW_STANCE_WAIT;
    arm();
}
/* what holds the hands back, added to WHY */
static void stance_blocked(char *why,int size){
    int n=(int)strlen(why),magic=stance.want==AW_STANCE_MAGIC;
    if(aw_combat_input_locked && aw_combat_input_locked())Q_snprintf(why+n,size-n,"; the player is knocked down or paralysed");
    /* no fixed key letter in a player-facing text (test_tutorial_texts KeyHintCheck): the keys are the player's own */
    else if(magic && aw_move_werewolf)Q_snprintf(why+n,size-n,"; a werewolf casts nothing: readying magic is refused");
    else if(magic && !AW_ControlAllowed(AW_CONTROL_PLAYER|AW_CONTROL_MAGIC))
        Q_snprintf(why+n,size-n,"; magic is switched off by a script: readying magic does nothing");
    else if(!magic && !AW_IntroImpulse(202))
        Q_snprintf(why+n,size-n,"; fighting is switched off (the story or a script's controls): readying the hands does nothing");
}
static void stance_end(int result,const char *why){
    char readied[220];edict_t *p=player();int now=p?stance_now(p):AW_STANCE_MOVING;
    stance.on=0;stance.result=result;
    if(result==AW_STANCE_DONE){
        if(p)stance_line(now);   /* an equip alone moves no hand: its line here */
        readied_words(now,readied,sizeof(readied));
        Con_Printf("%s: %s: OK in %.1f s (%d step%s): %s\n",stance.who,AW_StanceWord(stance.want),realtime-stance.asked,
                   stance.presses,stance.presses==1?"":"s",readied);
    }else Con_Printf("%s: %s: FAILED: %s\n",stance.who,AW_StanceWord(stance.want),why?why:"unknown");
    arm();
}
static void stance_view_now(edict_t *p,aw_stance_view_t *v){
    memset(v,0,sizeof(*v));
    v->want=stance.want;v->state=(int)field(p,"aw_hand_state",0);v->goal=field(p,"aw_hand_goal",0)!=0;
    v->magic=AW_CastReady();v->weapon=right_weapon();v->loadout=AW_InventoryLoadoutOn();
    v->kept=stance.kept[0] && AW_StateGet(&aw_state,AW_ITEM,stance.kept)>0;
    v->presses=stance.presses;v->since_press=(float)(realtime-stance.acted);v->waited=stance.waited;
}
/* one step a frame while a request is going: only while the game runs (the hands move only then) */
static void stance_frame(void){
    edict_t *p=player();aw_stance_view_t v;aw_inventory_item_t it;char why[240];int r;
    if(!p){stance_end(AW_STANCE_FAILED,"no game");return;}
    if(sv.paused || key_dest!=key_game || AW_ModalWorldFrozen()){
        if(realtime-stance.asked>KEYS_WAIT)stance_end(AW_STANCE_FAILED,"the game never had the keys (the console or a window stayed open)");
        return;
    }
    if(AW_PlayerDead()){stance_end(AW_STANCE_FAILED,"the player is dead");return;}
    stance.waited+=(float)host_frametime;
    stance_view_now(p,&v);
    r=AW_StanceStep(&v,why,sizeof(why));
    switch(r){
    case AW_STANCE_WAIT:return;
    case AW_STANCE_DONE:stance_end(AW_STANCE_DONE,NULL);return;
    case AW_STANCE_FAILED:stance_blocked(why,sizeof(why));stance_end(AW_STANCE_FAILED,why);return;
    case AW_STANCE_PRESS_F:
        if(!AW_IntroImpulse(202)){
            Q_strcpy_bounded(why,"readying the hands is held back",sizeof(why));stance_blocked(why,sizeof(why));
            stance_end(AW_STANCE_FAILED,why);return;
        }
        Cbuf_AddText("impulse 202\n");                /* F: the player's Hands key */
        break;
    case AW_STANCE_PRESS_R:
        Cbuf_AddText("aw_magicfx ready\n");           /* R: the player's Magic key */
        break;
    case AW_STANCE_TAKE_OFF:
        if(!AW_InventoryEquippedItem(AW_SLOT_RIGHT,&it) || !wear(&it,0,NULL,0)){
            stance_end(AW_STANCE_FAILED,"the weapon in the right hand could not be taken off (the inventory's rules or its script)");
            return;
        }
        Q_strcpy_bounded(stance.kept,it.id,sizeof(stance.kept));stance.chosen=0;
        break;
    case AW_STANCE_PUT_ON:{
        /* the weapon dbg ready fists took off, or the one a fight chose (DBG-FIGHT-FISTS-WEAPON-CARRIED-76): a refusal
         * goes to the rule, which fails the request at once with it (never the fists instead) */
        char refused[120],put_on[180];
        refused[0]=0;
        if(!AW_InventoryRead(stance.kept,&it)){
            Q_strcpy_bounded(put_on,stance.kept,sizeof(put_on));Q_strcpy_bounded(refused,"it is not carried",sizeof(refused));
        }else{
            Q_snprintf(put_on,sizeof(put_on),"%s (%s)",it.name[0]?it.name:it.id,it.id);
            if(wear(&it,1,refused,sizeof(refused)) && !right_weapon())
                Q_strcpy_bounded(refused,"its script took it off again: the right hand holds no weapon",sizeof(refused));
        }
        if(refused[0]){
            v.refused=refused;v.put_on=put_on;v.chosen=stance.chosen;
            AW_StanceStep(&v,why,sizeof(why));
            stance.kept[0]=0;stance.chosen=0;stance_end(AW_STANCE_FAILED,why);return;
        }
        stance.kept[0]=0;stance.chosen=0;
        break;
    }
    }
    stance.presses++;stance.acted=realtime;
}
void AW_FightStanceAsk(int s,const char *who){
    if(s>=AW_STANCE_NONE && s<=AW_STANCE_MAGIC)stance_ask(s,who?who:"a caller");
}

/* ---- the weapon a fight readies (DBG-FIGHT-FISTS-WEAPON-CARRIED-76; aw_fight.h) ---- */
float AW_InventoryNextCopyCondition(aw_state_t *s,const char *id);   /* aw_inventory.c: the copy an equip would take */
/* one pass over the carried kinds: the player's sheet, the pick, the best's id, words and skill, the next one's id */
typedef struct {const aw_fighter_t *f;aw_fight_pick_t k;char best[64],next[64],words[180];int skill;} arm_pass_t;
static void arm_row(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row){
    arm_pass_t *a=(arm_pass_t *)ctx;aw_fight_arm_t w;int i,r;
    (void)state_row;(void)file_row;
    if(!it || it->category!=AW_INV_WEAPON || it->weapon<1)return;
    w.weapon=it->weapon;w.speed=it->speed;w.condition=AW_InventoryNextCopyCondition(&aw_state,it->id);
    for(i=0;i<6;i++)w.damage[i]=it->damage[i];
    r=AW_FightArmPick(&a->k,AW_FightArmRating(&aw_combat_settings,a->f,&w));
    if(r==1){
        memcpy(a->next,a->best,sizeof(a->next));Q_strcpy_bounded(a->best,it->id,sizeof(a->best));
        Q_snprintf(a->words,sizeof(a->words),"%s (%s)",it->name[0]?it->name:it->id,it->id);a->skill=it->weapon_skill;
    }else if(r==2)Q_strcpy_bounded(a->next,it->id,sizeof(a->next));
}
/* nothing in the right hand: the carried weapons rated by the original's rule on the player's sheet, the weapon line
 * said; 1 when the best is to be equipped (its id in stance.kept: the stance function puts it on, then readies it) */
static int arm_best(void){
    arm_pass_t a;aw_fighter_t sheet;char line[480];const char *named=NULL;int loaded=AW_CombatSettingsLoad(),n=-1,r;
    memset(&a,0,sizeof(a));
    if(!(a.f=AW_CombatPlayer())){AW_CombatPlayerSheet(&sheet);a.f=&sheet;}
    if(loaded)n=AW_InventoryCarried(arm_row,&a);
    if(n<0){
        Con_Printf("dbg %s: weapon: nothing in the right hand; %s could not be read: the fists (hand to hand)\n",
                   command_words[fight.a.command],loaded?"the carried items":"the combat settings");
        return 0;
    }
    if(a.skill>=0 && a.skill<27)named=AW_StatsSkillName(a.skill);
    r=AW_FightArmLine(line,sizeof(line),command_words[fight.a.command],&a.k,a.words,named?named:"its skill",
                      a.skill>=0 && a.skill<27?a.f->skills[a.skill]:0,a.next);
    Con_Printf("%s\n",line);
    if(!r)return 0;
    Q_strcpy_bounded(stance.kept,a.best,sizeof(stance.kept));stance.chosen=1;
    return 1;
}
int AW_FightStanceNow(void){edict_t *p=player();return p?stance_now(p):AW_STANCE_MOVING;}

/* ---- a run's start and end ---- */
static void frame(void);
static void body_begin(double at);
/* DBG-NPCATTACK-NO-SWINGS-73: the attack button is the automated fight's or autoheal's while either plays it (the inspect
 * HUD passes it, aw_inspect.h). GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74: it takes and lets go of its own name only; a
 * stance request (dbg ready), a fight's end or a reset with nothing of its own running leaves another player of the
 * button alone (in v0.0.74-dev2 the strike ring's own dbg ready wrote "no owner" over the ring's name) */
static const char heal_owner[]="dbg autoheal";
static const char *button_owner;   /* the name it holds the button by, NULL when none */
static void owner_now(void){
    AW_InspectAttackSwap(&button_owner,fight.on?command_names[fight.a.command]:heal.busy?heal_owner:NULL);
}
static int autorest_on(void);   /* dbg autorest (PLAYTHROUGH-HEALTH-CHECK-REST-77), below */
static void arm(void){owner_now();aw_fight_frame=fight.on || heal.on || stance.on || autorest_on()?frame:NULL;}
/* the presses of M that would walk the player off the floor he stands on taken away, said once for each target with the
 * place (DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78) */
static void keep_off(edict_t *p,aw_fight_move_t *m){
    char facing[24],what[96];float *v=p->v.velocity,below;edict_t *t=fight.target;
    fight.kept=0;
    if(!edge_asked(p) || (!m->forward && !m->side))return;
    fight.edge_step=(float)sqrt(v[0]*v[0]+v[1]*v[1]);
    fight.edge_look=AW_FightEdgeLook(fight.edge_step,(float)host_frametime);
    fight.edge_step*=(float)host_frametime;
    below=t && !t->free?p->v.origin[2]+p->v.mins[2]-t->v.origin[2]-t->v.mins[2]:0;
    fight.edge_down=below>AW_LR_STEP_HEIGHT && below<=AW_LR_LEDGE_DROP;   /* the target is down there: down to it */
    fight.kept=AW_FightKeepOff(m,edge_that_way,p);
    if(!fight.kept || fight.edge_said)return;
    fight.edge_said=1;
    AW_InteractViewWords(cl.viewangles[YAW],cl.viewangles[PITCH],facing,sizeof(facing));
    if(fight.edge_fall>0)Q_snprintf(what,sizeof(what),"a floor %.0f down he could not climb back from",fight.edge_fall);
    else Q_snprintf(what,sizeof(what),"no floor within %.0f",AW_LR_LEDGE_DROP);
    Con_Printf("dbg %s: %s under the next step (%.0f ahead): not stepped off toward %s; at map %s, "
               "local %ld %ld %ld, facing %s\n",command_words[fight.a.command],what,fight.edge_look,
               fight.name,sv.name,(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],facing);
}
static void target_set(edict_t *t){
    fight.target=t;fight.ref=ref_of(t);Q_strcpy_bounded(fight.name,name_of(t),sizeof(fight.name));
    fight.target_from=realtime;fight.swings=0;fight.swing_end=-100;fight.best_gap=1e9f;fight.stalled=0;fight.flee_from=0;
    fight.edge_for=0;fight.kept=fight.edge_said=0;
    fight.unanswered=0;memset(&fight.line,0,sizeof(fight.line));fight.line_by=0;fight.pick=-1;fight.trace_at=realtime;fight.blow=fight.blow_said=0;
    memset(&fight.target_sum,0,sizeof(fight.target_sum));counts_now(&fight.target_last);fight.target_heals_from=heal.uses;
    fight.stage=ST_FIGHT;fight.stage_at=realtime;fight.reach=0;
    fight.target_health=AW_ActorHealth(t);
    fight.ally_said=fight.turn_swing=fight.turn_e=0;
}
static void finish(int end){
    char line[400],mode[80];edict_t *p=player();
    const char *word=command_words[fight.a.command];
    fight_hold(0);
    fight.sum.heals=heal.uses-fight.heals_from;
    if(p)mode_words(p,mode,sizeof(mode));else Q_strcpy_bounded(mode,"no game",sizeof(mode));
    if(fight.a.command==AW_FIGHT_CMD_ALL)
        AW_FightSummaryLine(line,sizeof(line),end,(float)(realtime-fight.started),fight.enemies,fight.kills,fight.fails,
                            &fight.sum,mode);
    else
        AW_FightResultLine(line,sizeof(line),word,fight.name[0]?fight.name:fight.a.id,fight.ref,end,
                           (float)(realtime-fight.started),&fight.sum,fight.stage>=ST_OPEN?fight.looted:-1,fight.kinds,mode);
    Con_Printf("%s\n",line);
    if(p)place_line(word,p,fight.a.command==AW_FIGHT_CMD_ALL?NULL:fight.target);
    fight.on=0;fight.target=NULL;arm();
}
/* one enemy of fightallhostiles ended: its line, then the next */
static void enemy_done(int end){
    char line[400],what[48],mode[80];edict_t *p=player();
    fight.target_sum.heals=heal.uses-fight.target_heals_from;
    if(end==AW_FIGHT_KILLED)fight.kills++;
    else{fight.fails++;if(fight.skips<SKIPPED)fight.skipped[fight.skips++]=fight.ref;}
    if(p)mode_words(p,mode,sizeof(mode));else mode[0]=0;
    Q_snprintf(what,sizeof(what),"fightallhostiles: enemy %d",fight.number);
    AW_FightResultLine(line,sizeof(line),what,fight.name,fight.ref,end,(float)(realtime-fight.target_from),
                       &fight.target_sum,-1,0,mode);
    Con_Printf("%s\n",line);
    fight.target=NULL;fight.stage=ST_IDLE;fight.stage_at=realtime-IDLE_LOOK;fight_hold(0);
}
static int skipped(unsigned long ref){
    int i;
    for(i=0;i<fight.skips;i++)if(fight.skipped[i]==ref)return 1;
    return fight.walk && AW_InteractFightKeeps(ref);   /* the walk that started this fight fights that one no more */
}
/* the nearest actor in combat with the player by the combat layer's own state (alive, its target the player, not
 * passive), within RADIUS; never a scan of every actor loaded */
static edict_t *nearest_hostile(edict_t *p,float radius){
    edict_t *list[16],*best=NULL;int n=AW_CombatFighterEdicts(list,16),i,fights;float d,nearest=1e30f;
    for(i=0;i<n;i++){
        edict_t *e=list[i];
        if(AW_CombatSlotState(e,NULL)!=1)continue;
        fights=0;AW_CombatTargetOf(e,&fights);
        if(!fights || skipped(ref_of(e)))continue;
        if((d=gap_between(p,e))>radius || d>=nearest)continue;
        nearest=d;best=e;
    }
    return best;
}
/* fightallhostiles takes T on: its number (FIGHTALL-ALLY-IN-LINE-STALL-74: an enemy met before keeps its number, so the
 * summary counts each enemy once, an enemy set aside for another in its line and chosen again included), its line */
static void enemy_take(edict_t *p,edict_t *t){
    unsigned long ref=ref_of(t);int i;
    for(i=0;i<fight.mets && fight.met[i]!=ref;i++){}
    if(i<fight.mets)fight.number=i+1;
    else{fight.number=++fight.enemies;if(fight.mets<MET)fight.met[fight.mets++]=ref;}
    target_set(t);
    Con_Printf("dbg fightallhostiles: enemy %d: %s (reference %lu, %s), %.0f units away\n",fight.number,fight.name,
               fight.ref,id_of(t),gap_between(p,t));
}
/* npcattack's and npcloot's target: the nearest actor here of the id (or the reference), alive (WANT_DEAD 0) or dead;
 * *OTHER 1 when one is here only in the other state */
static edict_t *named(edict_t *p,const aw_fight_args_t *a,int want_dead,int *other){
    edict_t *best=NULL,*e;int i;float d,nearest=1e30f;vec3_t delta;
    *other=0;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(!actor(e))continue;
        if(a->reference?ref_of(e)!=a->reference:Q_strcasecmp((char *)id_of(e),(char *)a->id))continue;
        if(dead(e)!=want_dead){*other=1;continue;}
        VectorSubtract(e->v.origin,p->v.origin,delta);d=DotProduct(delta,delta);
        if(d<nearest){nearest=d;best=e;}
    }
    return best;
}
static void start(const aw_fight_args_t *a){
    edict_t *p=player(),*t=NULL;int other=0;const char *word=command_words[a->command];
    if(fight.on){Con_Printf("dbg %s: the run going (dbg %s) stops for this one.\n",word,command_words[fight.a.command]);
                 finish(AW_FIGHT_STOPPED);}
    if(!p){Con_Printf("dbg %s: REFUSED: start or load a game first\n",word);return;}
    if(AW_PlayerDead()){Con_Printf("dbg %s: REFUSED: the player is dead\n",word);return;}
    if(a->command!=AW_FIGHT_CMD_ALL){
        t=named(p,a,a->command==AW_FIGHT_CMD_LOOT,&other);
        if(!t){
            if(a->reference)Con_Printf("dbg %s: REFUSED: reference %lu is %s\n",word,a->reference,
                                       other?(a->command==AW_FIGHT_CMD_LOOT?"not dead":"dead already (dbg npcloot searches it)"):
                                       "not here (dbg tp id takes you to a record id)");
            else Con_Printf("dbg %s: REFUSED: %s is %s\n",word,a->id,
                            other?(a->command==AW_FIGHT_CMD_LOOT?"here but not dead":"here but dead already (dbg npcloot searches it)"):
                            "not here (dbg tp id takes you to it)");
            return;
        }
    }
    memset(&fight,0,sizeof(fight));
    fight.a=*a;fight.on=1;fight.started=realtime;fight.heals_from=heal.uses;fight.pick=-1;
    if(!++fight_serials)fight_serials=1;
    fight.serial=fight_serials;   /* a typed run is nobody's: fight.walk 0 (AW_FightBackStart sets it) */
    Q_strcpy_bounded(fight.map,sv.name,sizeof(fight.map));
    counts_now(&fight.last);
    if(t){
        target_set(t);
        if(a->command==AW_FIGHT_CMD_LOOT)body_begin(realtime-BODY_SETTLE);
        Con_Printf("dbg %s: %s (reference %lu, %s), %.0f units away; the limit %.0f s\n",word,fight.name,fight.ref,id_of(t),
                   gap_between(p,t),fight.a.limit);
    }else{
        fight.stage=ST_IDLE;fight.stage_at=realtime-IDLE_LOOK;
        Con_Printf("dbg fightallhostiles: %s within %.0f units%s\n",a->mode==AW_FIGHT_ALL_ON?"on: every hostile, newcomers too,":
                   "once: the hostiles",a->radius,a->limit>0?"":", no limit");
    }
    arm();
}

/* ---- the fight ---- */
/* this target's end: fightallhostiles goes on to the next one */
static void stop(int end){if(fight.a.command==AW_FIGHT_CMD_ALL)enemy_done(end);else finish(end);}
/* DBG-NPCATTACK-NO-SWINGS-73: why the attack button gave no swing, said before the result line */
static void no_swing_reason(edict_t *p){
    const char *why;
    if(aw_combat_input_locked && aw_combat_input_locked())why="the player is knocked down or paralysed";
    else if(!(AW_IntroButtons(1)&1))why="fighting is switched off (the story or a script's controls): the button is held back";
    else if(AW_InspectEnabled() && !AW_InspectAttackOwner())why="the inspect HUD (dbg hud on) takes the button as its pin";
    else if((int)field(p,"aw_hand_state",0)!=2)why="the hands were not ready";
    else why="not known here (the trace lines above say what the fight saw)";
    Con_Printf("dbg %s: %d presses of the attack button in %.1f s and no swing: %s\n",command_words[fight.a.command],
               fight.unanswered,realtime-fight.unanswered_from,why);
}
/* the name of the actor that holds the line, NULL none */
static const char *held_by(void){
    edict_t *e=fight.line_by>0 && fight.line_by<sv.num_edicts?EDICT_NUM(fight.line_by):NULL;
    return e && !e->free && e->v.netname?pr_strings+e->v.netname:NULL;
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74: the line that stayed blocked, said with what held it last, the walk round the target
 * (its last way, its turns back, its seconds of play) and the place (the debug HUD's words for the facing) */
static void line_end(edict_t *p,edict_t *t,float seconds){
    char facing[24],by[80],round[96];
    AW_InteractViewWords(cl.viewangles[YAW],cl.viewangles[PITCH],facing,sizeof(facing));
    if(fight.line_by>0 && fight.line_by<sv.num_edicts){
        edict_t *e=EDICT_NUM(fight.line_by);
        Q_snprintf(by,sizeof(by),"%s (entity %d)",e->v.netname?pr_strings+e->v.netname:"an actor",fight.line_by);
    }else Q_strcpy_bounded(by,fight.line_by<0?"the blow finding no one":"the world, or nothing the crosshair read",sizeof(by));
    AW_FightRoundWords(round,sizeof(round),&fight.line);   /* the body's reason line says it so too */
    Con_Printf("dbg %s: the line to %s (entity %d) stayed blocked %.1f s of real time, last by %s; %s; "
               "at map %s, the fighter local %ld %ld %ld, facing %s; the target local %ld %ld %ld\n",
               command_words[fight.a.command],fight.name,NUM_FOR_EDICT(t),seconds,by,round,
               sv.name,(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],facing,
               (long)t->v.origin[0],(long)t->v.origin[1],(long)t->v.origin[2]);
}
/* aw_combat.c: the actor the player's blow would take now (the hit mode's rule, as a swing's hit: the cone, the
 * crosshair's column, its ray, the hit cone), NULL none; *GAP its distance to the reach, *HOW the rule's words. No
 * count, no line. */
edict_t *AW_CombatBlowTarget(edict_t *p,float *gap,const char **how);
/* FIGHTALL-CORPSE-HOLDS-CROSSHAIR-74: a body the crosshair's confirmation looks through (aw_inspect.c AW_InspectTargetPast):
 * any dead actor but the target. The original's blow never meets the dead (OpenMW 0.53 mwmechanics/combat.cpp
 * getHitContact 713 skips them; its line of sight, mwphysics/mtphysics.cpp hasLineOfSight 754-772, the world, the ground
 * and doors only) and the blow's own rule here passes them (aw_combat.c melee_body). Before, a body lying in front of the
 * target held the pick: dbg fightallhostiles stood 10 s at Urven Davor with the dead Favel Gobor in the view ("crosshair
 * on entity 4, not it"), no swing, the step FAILED (Vivec, Black Shalk Cornerclub, the v0.0.74-dev9 ladder rung 10). */
static int body_in_line(edict_t *e){return e!=fight.target && dead(e);}
/* FIGHTALL-ALLY-IN-LINE-STALL-74: what an actor the crosshair or the blow holds is to the line (aw_fight.h
 * AW_FightLineVerdict): the target; another living actor that fights the player, by the combat layer's own state as
 * nearest_hostile reads it (alive, its target the player, not passive); anything else (an ally such as a follower who
 * fights the player's enemy, a bystander, an object) */
static int line_kind(edict_t *e){
    int fights=0;
    if(!e)return AW_FIGHT_HOLDS_NONE;
    if(e==fight.target)return AW_FIGHT_HOLDS_TARGET;
    if(AW_CombatSlotState(e,NULL)!=1)return AW_FIGHT_HOLDS_OTHER;
    AW_CombatTargetOf(e,&fights);
    return fights?AW_FIGHT_HOLDS_FOE:AW_FIGHT_HOLDS_OTHER;
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74: another enemy of the player holds the line to the target, nearer than it: fightallhostiles
 * fights it first, as the player's own blow would take it. The target is set aside, neither killed nor failed: when it
 * is the nearest again it is chosen again, under its own number */
static void foe_first(edict_t *p,edict_t *foe){
    Con_Printf("dbg fightallhostiles: enemy %d: %s (reference %lu) set aside after %.1f s: %s (reference %lu), who fights "
               "the player too, holds the line to it; fought first\n",fight.number,fight.name,fight.ref,
               realtime-fight.target_from,name_of(foe),ref_of(foe));
    enemy_take(p,foe);
}
/* FIGHTALL-SWINGS-THROUGH-ALLY-74: the time from a swing's start to its hit key, where the game decides the blow
 * (aw_combat.c watch_punch: the punch's length times aw_combat_punch_hit) */
static float hit_time(void){
    float share=Cvar_VariableValue("aw_combat_punch_hit");
    return AW_HandDuration(AW_HAND_PUNCH,.9f)*(share>0 && share<1?share:.71f);
}
/* FIGHTALL-SWINGS-THROUGH-ALLY-74: E's velocity in the play's time (flat), measured over at least 0.1 s; 0 when first seen */
static void velocity_of(edict_t *e,float *vel){
    int i,n=NUM_FOR_EDICT(e);
    for(i=0;i<8 && fight.track[i].e!=n;i++);
    if(i==8){
        i=fight.track_next;fight.track_next=(fight.track_next+1)%8;
        fight.track[i].e=n;fight.track[i].at[0]=e->v.origin[0];fight.track[i].at[1]=e->v.origin[1];
        fight.track[i].vel[0]=fight.track[i].vel[1]=0;fight.track[i].t=sv.time;
    }else if(sv.time-fight.track[i].t>=.1){
        float dt=(float)(sv.time-fight.track[i].t);
        fight.track[i].vel[0]=(e->v.origin[0]-fight.track[i].at[0])/dt;
        fight.track[i].vel[1]=(e->v.origin[1]-fight.track[i].at[1])/dt;
        fight.track[i].at[0]=e->v.origin[0];fight.track[i].at[1]=e->v.origin[1];fight.track[i].t=sv.time;
    }
    vel[0]=fight.track[i].vel[0];vel[1]=fight.track[i].vel[1];
}
/* FIGHTALL-SWINGS-THROUGH-ALLY-74: the nearest living actor the fight never strikes (not the player, not the target, not
 * fighting the player: line_kind's other) that could be in the blow's way at its hit, LEFT seconds of play from now, by
 * aw_fight_rules.c AW_FightAllyNear along the heading YAW to the target; NULL none. *AHEAD: where she will be at the
 * hit from the player (flat), by her velocity; *GAP her gap now. One who stands behind the foe the blow takes and cannot
 * come nearer than that foe before the hit is passed over (AW_FightBehindFoe) */
static edict_t *ally_near(edict_t *p,float yaw,float left,float *ahead,float *gap_out){
    int i;edict_t *e,*foe=NULL,*best=NULL;float fw[2],to[2],vel[2],speed,gap,best_gap=0,d,foe_gap=0,foe_back=0,radius,
        half=p->v.maxs[0]>8?p->v.maxs[0]:7.32f,far=fight.reach+AW_FIGHT_ALLY_MARGIN+64;
    if(!(left>0))left=0;
    if(fight.first>0 && fight.first<sv.num_edicts && !EDICT_NUM(fight.first)->free){
        foe=EDICT_NUM(fight.first);foe_gap=gap_between(p,foe);velocity_of(foe,vel);
        to[0]=foe->v.origin[0]-p->v.origin[0];to[1]=foe->v.origin[1]-p->v.origin[1];
        d=(float)sqrt(to[0]*to[0]+to[1]*to[1]);
        if(d>0)foe_back=(vel[0]*to[0]+vel[1]*to[1])/d*left;   /* his way back from the player before the hit */
    }
    Q_SinCosDeg(yaw,&fw[1],&fw[0]);   /* mathlib.c's FPU-safe form: the libm sin reached __ieee754_rem_pio2 (gate 18121) */
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e==p || e==fight.target || e->free)continue;
        to[0]=e->v.origin[0]-p->v.origin[0];to[1]=e->v.origin[1]-p->v.origin[1];
        if(fabs(to[0])>far || fabs(to[1])>far)continue;      /* far off: nothing more read */
        if(!AW_ActorIsAlive(e) || line_kind(e)!=AW_FIGHT_HOLDS_OTHER)continue;
        velocity_of(e,vel);speed=(float)sqrt(vel[0]*vel[0]+vel[1]*vel[1]);
        radius=e->v.maxs[0]>8?e->v.maxs[0]:7.32f;
        if(!AW_FightAllyNear(to,fw,radius,half,fight.reach,speed*left))continue;
        gap=gap_between(p,e);
        if(foe && AW_FightBehindFoe(gap,speed*left,foe_gap,foe_back))continue;
        if(best && gap>=best_gap)continue;
        best=e;best_gap=gap;
        if(ahead){ahead[0]=to[0]+vel[0]*left;ahead[1]=to[1]+vel[1]*left;}
    }
    if(gap_out)*gap_out=best_gap;
    return best;
}
/* FIGHTALL-SWINGS-THROUGH-ALLY-74: during a swing, one the fight never strikes who comes near the blow's way after all
 * (the time left to the hit key) along the heading YAW: the view turned off where she will be at the hit, out of the hit
 * cone (aw_fight_rules.c AW_FightTurnOff), from YAW0, until the hit; the blow then finds no one rather than her. The
 * game's hit rule, the hands and their clip are as they are. 1 while the view is turned off one */
static int swing_off(edict_t *p,float yaw,float yaw0){
    float left=(float)(field(p,"aw_hand_started",-1)+hit_time()-sv.time),gap,vel[2],ahead[2],c,cone;edict_t *e;
    if(!(left>0))return 0;
    if((fight.turn_swing!=fight.swings || !fight.turn_e) && (e=ally_near(p,yaw,left,NULL,&gap))!=NULL){
        fight.turn_swing=fight.swings;fight.turn_e=NUM_FOR_EDICT(e);
        Con_Printf("dbg %s: %s (entity %d), whom the fight never strikes, comes near the blow's way %.2f s before its "
                   "hit (gap %.0f): the view turned off her\n",command_words[fight.a.command],
                   e->v.netname?pr_strings+e->v.netname:"an actor",fight.turn_e,left,gap);
    }
    if(fight.turn_swing!=fight.swings || fight.turn_e<=0 || fight.turn_e>=sv.num_edicts || EDICT_NUM(fight.turn_e)->free)
        return 0;
    e=EDICT_NUM(fight.turn_e);c=aw_combat_settings.fCombatAngleXY/90.0f;
    cone=c>=1?90:c<=0?0:AW_FightAsinDeg(c);
    velocity_of(e,vel);
    ahead[0]=e->v.origin[0]-p->v.origin[0]+vel[0]*left;ahead[1]=e->v.origin[1]-p->v.origin[1]+vel[1]*left;
    cl.viewangles[YAW]=AW_FightTurn(yaw0,AW_FightTurnOff(ahead,yaw0,e->v.maxs[0]>8?e->v.maxs[0]:7.32f,cone),
                                    turn_step());
    return 1;
}
static void fight_step(edict_t *p){
    edict_t *t=fight.target;aw_fight_view_t v;aw_fight_move_t m;vec3_t mid,eye;float seconds,hit,progress,gap,health=0;
    int want=0,clock,s,looked,blocked,verdict;aw_fight_counts_t now;aw_aimpoint_t aimed;edict_t *holder,*foe,*ally;
    float yaw0=cl.viewangles[YAW],aim_yaw,ally_gap;
    if(!t || t->free || ref_of(t)!=fight.ref){stop(AW_FIGHT_GONE);return;}
    counts_now(&now);
    AW_FightCountsAdd(&fight.target_sum,&fight.target_last,&now);
    if(dead(t)){
        /* FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79: another's blow felled him while the player's own swing is on its way: the
         * blow passes the body by and would take the one behind it. The view off that one until the hit, then the end */
        fight.first=0;
        if(field(p,"aw_hand_state",0)==3 && swing_off(p,yaw0,yaw0))return;
        Con_Printf("dbg %s: %s (reference %lu) is dead after %.1f s\n",command_words[fight.a.command],fight.name,fight.ref,
                   realtime-fight.target_from);
        if(fight.a.command==AW_FIGHT_CMD_ALL){enemy_done(AW_FIGHT_KILLED);return;}
        fight_hold(0);
        if(fight.a.loot==AW_FIGHT_LOOT_NONE){finish(AW_FIGHT_KILLED);return;}
        body_begin(realtime);return;
    }
    if(aw_combat_player_ranged && aw_combat_player_ranged()){finish(AW_FIGHT_RANGED);return;}
    /* the weapon's reach: the fight's sheet every 2 s (a weapon changed); before the fight, the character's once */
    if(!fight.reach || (realtime-fight.reach_at>2 && AW_CombatPlayer()))read_reach();
    gap=gap_between(p,t);
    /* a fleeing target is followed; one that keeps getting away is let go */
    if(AW_CombatActorFleeing(t)){
        if(!fight.flee_from || gap<fight.best_gap-8){fight.flee_from=realtime;if(gap<fight.best_gap)fight.best_gap=gap;}
        if(realtime-fight.flee_from>FLEE_CHASE ||
           (fight.a.command==AW_FIGHT_CMD_ALL && gap>fight.a.radius)){stop(AW_FIGHT_FLED);return;}
    }else fight.flee_from=0;
    /* the aim: the target's aim point where it is this frame (a person's upper chest at its race's height, a creature's
     * body middle), the view turned AND tilted to it */
    aim_point(t,mid,&aimed);
    memset(&v,0,sizeof(v));
    face(p,mid,&v.yaw_error,&v.pitch_error);
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];aim_yaw=AW_TpFacingYaw(eye,mid);   /* the column to the target */
    v.gap=gap;v.reach=fight.reach;
    v.hands=(int)field(p,"aw_hand_state",0);v.hands_up=field(p,"aw_hand_goal",0)!=0;v.magic_ready=AW_CastReady();
    v.attack_held=(fight.held&HOLD_ATTACK)!=0;v.swings=fight.swings;
    v.since_swing=(float)(realtime-fight.swing_end);v.stalled=fight.stalled;v.from_afar=AW_CombatActorFromAfar(t);
    clock=AW_CombatSwingClock(t,&seconds,&hit,&progress);
    v.enemy_winding=clock && progress>=0 && progress<(hit>0 && hit<1?hit:.5f);
    v.shield=v.enemy_winding && AW_CombatGuardReady();     /* the combat code's own answer, asked only under a blow */
    /* knocked down or paralysed (the combat layer's input lock): the decide waits with nothing held (aw_fight.h down),
     * the presses toward a swing count again from nothing once he is up, and the line is not read from the floor.
     * Before, the presses while he lay knocked down ended the foe after 2 s, "the attack button gave no swing"
     * (fightallhostiles and npcattack alike). A wait without a break of AW_FIGHT_DOWN_LIMIT ends the run, and says so */
    v.down=aw_combat_input_locked && aw_combat_input_locked();
    if(!v.down)fight.down_from=0;
    else{
        fight.unanswered=0;
        if(!fight.down_from)fight.down_from=realtime;
        if(AW_FightDownTooLong((float)(realtime-fight.down_from))){
            Con_Printf("dbg %s: the player knocked down or paralysed for %.1f s of real time without getting up (the "
                       "fight waits up to %.0f s for him): ended\n",command_words[fight.a.command],
                       realtime-fight.down_from,AW_FIGHT_DOWN_LIMIT);
            fight.down_from=0;stop(AW_FIGHT_HELD_DOWN);return;
        }
    }
    /* DBG-FIGHT-FISTS-WEAPON-CARRIED-76: once a run, nothing in the right hand: the best carried weapon by the original's
     * rating, said in the weapon line, equipped with the inventory window's equip and readied by the stance function.
     * Then the weapon stance by the stance function (DBG-READY-STANCE-73): asked when the hands rest in another stance
     * and confirmed before any strike (the decide strikes only from the hands ready with the magic down); never Hands
     * pressed while they move */
    if(!fight.armed && !stance.on){
        fight.armed=1;
        if(!right_weapon() && arm_best()){
            fight.armed=2;stance_ask(AW_STANCE_WEAPON,command_names[fight.a.command]);fight.asked_stance=1;
        }
    }
    if(fight.asked_stance && !stance.on){
        fight.asked_stance=0;
        /* its own request failed (autoheal's or a dbg ready command's request in between is theirs to report); the best
         * carried weapon not equipped ends the whole run at once, its place said, never its limit of punches */
        if(stance.result==AW_STANCE_FAILED && stance.who==command_names[fight.a.command]){
            if(fight.armed==2)finish(AW_FIGHT_NOT_ARMED);else stop(AW_FIGHT_NO_STANCE);
            return;
        }
        fight.armed=1;
    }
    if(fight.armed==2){fight_hold(0);return;}   /* the weapon being equipped and readied: nothing held, no blow */
    s=AW_StanceOf(v.hands,v.hands_up,v.magic_ready,1);
    if((s==AW_STANCE_NONE || s==AW_STANCE_MAGIC) && !stance.on){
        stance_ask(AW_STANCE_WEAPON,command_names[fight.a.command]);fight.asked_stance=1;
    }
    /* the crosshair: turned to the aim point in reach, the pick the inspect HUD uses (aw_inspect.c: a ray against the
     * drawn frames, walls and brushes in front) must hold the target before a strike. The ray is the player's own, from
     * his eye along his view as his blow takes them, never the camera's that draws the picture
     * (DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79: under dbg cam fight that one met a thin enemy only by chance, and the fight
     * stood). Another live actor, a static, the world, nothing within its reach or an eye in collision is no
     * confirmation; a body is looked through (body_in_line, FIGHTALL-CORPSE-HOLDS-CROSSHAIR-74) */
    fight.pick=-1;fight.blow=fight.first=0;looked=blocked=0;holder=foe=ally=NULL;verdict=AW_FIGHT_LINE_CLEAR;
    if(!v.down && v.gap<=v.reach*AW_FIGHT_IN_REACH && fabs(v.yaw_error)<=AW_FIGHT_FACE_STRIKE &&
       fabs(v.pitch_error)<=2*AW_FIGHT_FACE_STRIKE){
        int n=0;float focal[3],blow_gap;const char *way;edict_t *blow,*picked;
        if(AW_InspectTargetPast(&n,focal,body_in_line)>0)fight.pick=n;
        /* the blow's own rule (aw_combat.c AW_CombatBlowTarget, the one a swing's hit uses): the crosshair can hold
         * the target while the blow takes a nearer actor in the crosshair's column, an ally beside it; no swing then,
         * the aim's sidestep for a clear line, said once per actor in the way */
        blow=AW_CombatBlowTarget(p,&blow_gap,&way);
        fight.blow=blow==t?0:blow?NUM_FOR_EDICT(blow):-1;
        fight.first=blow && line_kind(blow)!=AW_FIGHT_HOLDS_OTHER?NUM_FOR_EDICT(blow):0;
        /* FIGHTALL-ALLY-IN-LINE-STALL-74: the line's verdict from what each holds (aw_fight_rules.c AW_FightLineVerdict): an
         * enemy of the player in front of the target is fought, never walked round */
        picked=fight.pick>0 && fight.pick<sv.num_edicts?EDICT_NUM(fight.pick):NULL;
        verdict=AW_FightLineVerdict(line_kind(picked),line_kind(blow));
        if(verdict==AW_FIGHT_LINE_FOE)foe=line_kind(blow)==AW_FIGHT_HOLDS_FOE?blow:picked;
        if(fight.blow && fight.blow!=fight.blow_said){
            if(verdict==AW_FIGHT_LINE_FOE && blow)
                Con_Printf("dbg %s: the blow would find %s (entity %d) first, by %s (gap %.0f), not %s (entity %d): it "
                           "fights the player too; %s\n",command_words[fight.a.command],
                           blow->v.netname?pr_strings+blow->v.netname:"an actor",fight.blow,way,blow_gap,fight.name,
                           NUM_FOR_EDICT(t),fight.a.command==AW_FIGHT_CMD_ALL?"fought first":"struck on the way");
            else if(blow)Con_Printf("dbg %s: no swing: the blow would find %s (entity %d) first, by %s (gap %.0f), not %s "
                               "(entity %d); a step aside\n",command_words[fight.a.command],
                               blow->v.netname?pr_strings+blow->v.netname:"an actor",fight.blow,way,blow_gap,fight.name,
                               NUM_FOR_EDICT(t));
            else Con_Printf("dbg %s: no swing: the blow would find no one, not %s (entity %d); a step aside\n",
                            command_words[fight.a.command],fight.name,NUM_FOR_EDICT(t));
            /* FIGHTALL-SWINGS-THROUGH-ALLY-74: the place in the frame of the no-swing, in the debug log only
             * (developer 1): the fighter's map, local XYZ and facing as the debug HUD words it, the target's
             * local XYZ and the actor in the way's */
            if(developer.value){
                char facing[24],in_way[48]="no one";
                AW_InteractViewWords(cl.viewangles[YAW],cl.viewangles[PITCH],facing,sizeof(facing));
                if(blow)Q_snprintf(in_way,sizeof(in_way),"entity %d, local %ld %ld %ld",fight.blow,
                                   (long)blow->v.origin[0],(long)blow->v.origin[1],(long)blow->v.origin[2]);
                Con_DPrintf("dbg %s: no swing at: %s %s, the fighter local %ld %ld %ld, facing %s; the target local "
                            "%ld %ld %ld; in the way %s\n",command_words[fight.a.command],"map",sv.name,
                            (long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],facing,
                            (long)t->v.origin[0],(long)t->v.origin[1],(long)t->v.origin[2],in_way);
            }
        }
        fight.blow_said=fight.blow;
        /* FIGHTALL-SWINGS-THROUGH-ALLY-74: no swing starts while one the fight never strikes could be in the blow's way
         * at its hit key (her speed times the time to it, aw_fight_rules.c AW_FightAllyNear): the line held by her, the
         * step aside and the walk round as for her in the line. Before, a swing started on the one frame whose blow read
         * clear, and she stepped into it. One behind the foe the blow takes does not hold it
         * (FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79, AW_FightBehindFoe) */
        if(v.hands!=3 && (verdict==AW_FIGHT_LINE_CLEAR || (verdict==AW_FIGHT_LINE_FOE && fight.a.command!=AW_FIGHT_CMD_ALL)) &&
           (ally=ally_near(p,aim_yaw,hit_time(),NULL,&ally_gap))!=NULL){
            verdict=AW_FIGHT_LINE_BLOCKED;foe=NULL;
            if(NUM_FOR_EDICT(ally)!=fight.ally_said){
                fight.ally_said=NUM_FOR_EDICT(ally);
                Con_Printf("dbg %s: no swing: %s (entity %d), whom the fight never strikes, is near the blow's way (gap "
                           "%.0f) and could step into it before the hit; a step aside\n",command_words[fight.a.command],
                           ally->v.netname?pr_strings+ally->v.netname:"an actor",fight.ally_said,ally_gap);
            }
        }
        looked=1;
        if(verdict==AW_FIGHT_LINE_BLOCKED){   /* not confirmed: no strike this frame */
            blocked=1;
            /* what holds the line: one the fight never strikes near the blow's way, the actor the blow would take, else
             * what the crosshair is on */
            if(ally)holder=ally;
            else if(blow && blow!=t)holder=blow;
            else if(fight.pick>0 && fight.pick<sv.num_edicts && fight.pick!=NUM_FOR_EDICT(t))holder=EDICT_NUM(fight.pick);
            fight.line_by=holder?NUM_FOR_EDICT(holder):fight.blow<0?-1:0;
        }
    }
    /* FIGHTALL-ALLY-IN-LINE-STALL-74: fightallhostiles takes the enemy in the line as its target (one that failed before in
     * this run is struck on the way, never chosen again); dbg npcattack strikes it on the way to its own (the line clear
     * for the swing, the blow lands on it) */
    if(foe && fight.a.command==AW_FIGHT_CMD_ALL && !skipped(ref_of(foe))){foe_first(p,foe);return;}
    /* FIGHTALL-ALLY-IN-LINE-STALL-74: the target hurt since the last frame (by anyone): the fight gets on, the line starts
     * afresh (aw_fight.h AW_FightLineHurt) */
    health=AW_ActorHealth(t);
    if(health<fight.target_health)AW_FightLineHurt(&fight.line);
    fight.target_health=health;
    /* FIGHTALL-ALLY-IN-LINE-STALL-74: the line's clock in real time (aw_fight.h aw_fight_line_t), which the fight's own
     * walk round the target does not restart, and that walk's first way, away from what holds the line. Before, the count
     * was the frame time, which the host caps at 0.1 s a frame, set back to 0 by every frame not turned to the aim point
     * within the strike's share of the reach, and the sidestep went right and left in turn: a run stood 58.7 s in front
     * of an enemy with an ally in the line, and its end never came. */
    v.off_target=AW_FightLineStep(&fight.line,realtime,looked,blocked,
                                  holder?AW_FightLineAway(p->v.origin,t->v.origin,holder->v.origin):0,t->v.origin,
                                  fight.reach);
    /* FIGHTALL-ALLY-IN-LINE-STALL-74 (come back in v0.0.75-dev1): blocked that long, the walk round the target at its
     * striking reach (aw_fight.h AW_FightArcStep), its way turned back when it gets no further round or a follower keeps
     * walking into the line; judged in the frame's time of play, the movement's own (the host caps a frame at 0.1 s),
     * by the step to the side held through the frame that made it. A follower is never moved or asked: the player walks
     * round as a player does. Its tries used, or AW_FIGHT_OFF_TARGET of real time in all: the run ends, said */
    if(v.off_target>=AW_FIGHT_STALL &&
       !AW_FightArcStep(&fight.line,p->v.origin,t->v.origin,(float)host_frametime,
                        (fight.held&(HOLD_LEFT|HOLD_RIGHT))!=0 || (fight.kept&AW_FIGHT_KEPT_SIDE))){   /* an edge that way: no further round */
        line_end(p,t,v.off_target);stop(AW_FIGHT_OFF_TARGET_END);return;
    }
    v.line_way=fight.line.way;
    if(v.off_target>AW_FIGHT_OFF_TARGET){line_end(p,t,v.off_target);stop(AW_FIGHT_OFF_TARGET_END);return;}
    /* the swings: one started each time the hands go into the punch */
    if(v.hands==3 && !fight.swinging){fight.swinging=1;fight.swings++;fight.unanswered=0;}
    else if(v.hands!=3 && fight.swinging){fight.swinging=0;fight.swing_end=realtime;v.since_swing=0;}
    AW_FightDecide(&v,&m);
    /* FIGHTALL-SWINGS-THROUGH-ALLY-74: the swing under way (the decide holds its button to the hit) never lands on one the
     * fight never strikes */
    if(v.hands==3)swing_off(p,aim_yaw,yaw0);
    keep_off(p,&m);
    /* the walk that does not close in: a sidestep, then "not reached"; each walk is judged from where it began. At an edge
     * (DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78) the target is waited for, a shorter while */
    if(m.phase==AW_FIGHT_PHASE_APPROACH || m.phase==AW_FIGHT_PHASE_UNSTICK || m.phase==AW_FIGHT_PHASE_EDGE){
        if(fight.phase!=AW_FIGHT_PHASE_APPROACH && fight.phase!=AW_FIGHT_PHASE_UNSTICK && fight.phase!=AW_FIGHT_PHASE_EDGE){
            fight.best_gap=gap;fight.stalled=fight.edge_for=0;
        }else if(gap<fight.best_gap-8){fight.best_gap=gap;fight.stalled=fight.edge_for=0;}
        else{
            fight.stalled+=(float)host_frametime;
            if(fight.kept&AW_FIGHT_KEPT_FORWARD)fight.edge_for+=(float)host_frametime;
        }
        fight.phase=m.phase;
        if(fight.stalled>NOT_REACHED || fight.edge_for>AW_FIGHT_EDGE_WAIT){stop(AW_FIGHT_NOT_REACHED);return;}
    }else{
        /* walking on while the weapon comes up is still the same walk */
        int walking=m.forward>0 && (fight.phase==AW_FIGHT_PHASE_APPROACH || fight.phase==AW_FIGHT_PHASE_UNSTICK);
        if(m.phase!=AW_FIGHT_PHASE_READY && m.phase!=AW_FIGHT_PHASE_TURN)fight.stalled=0;
        if(!walking)fight.phase=m.phase;
    }
    /* DBG-NPCATTACK-NO-SWINGS-73: a press toward a swing is counted until the hands go into the punch; presses that
     * give none end the run with the reason (before, 80 s of presses went to the inspect HUD's pin unseen) */
    if(m.attack && m.phase==AW_FIGHT_PHASE_STRIKE && !(fight.held&HOLD_ATTACK)){
        if(!fight.unanswered)fight.unanswered_from=realtime;
        fight.unanswered++;
    }
    if(fight.unanswered && AW_FightNoSwing(fight.unanswered,(float)(realtime-fight.unanswered_from))){
        no_swing_reason(p);stop(AW_FIGHT_NO_SWING);return;
    }
    if(m.forward>0)want|=HOLD_FORWARD;
    if(m.forward<0)want|=HOLD_BACK;
    if(m.side<0)want|=HOLD_LEFT;
    if(m.side>0)want|=HOLD_RIGHT;
    if(m.attack)want|=HOLD_ATTACK;
    if(m.block)want|=HOLD_BLOCK;
    if(m.run && m.forward>0)want|=HOLD_RUN;
    /* one trace line a second while the combat readout is on (aw_combat_readout, on by default) */
    if(realtime>=fight.trace_at && Cvar_VariableValue("aw_combat_readout")){
        aw_fight_trace_t tr;char line[640],held[64],aim_words[160];
        fight.trace_at=realtime+1;
        memset(&tr,0,sizeof(tr));
        AW_AimPointWords(&aimed,aim_words,sizeof(aim_words));
        VectorCopy(t->v.origin,tr.target);VectorCopy(mid,tr.aim);tr.aim_kind=aim_words;
        tr.pick=fight.pick;tr.target_edict=NUM_FOR_EDICT(t);held_words(want,held,sizeof(held));tr.held=held;
        tr.presses=fight.unanswered;tr.blow=fight.blow;tr.by=fight.line_by;tr.by_name=held_by();
        AW_FightTraceLine(line,sizeof(line),command_words[fight.a.command],(float)(realtime-fight.target_from),m.phase,&v,&tr);
        Con_Printf("%s\n",line);
    }
    fight_hold(want);
}
/* the counts of a run: the combat layer's totals across its encounters */
static void count(void){
    aw_fight_counts_t now;
    counts_now(&now);
    AW_FightCountsAdd(&fight.sum,&fight.last,&now);
}

/* ---- the body: walk to it, the use key, its window ---- */
/* DBG-NPCLOOT-BODY-NOT-OPENED-76 (aw_fight.h "the body's search"): the body searched as the player searches it. Declared
 * here and where they are made, not in a header a CHIM stage keys. */
int AW_SceneActorAimMiddle(edict_t *e,float *out);   /* aw_scene.c: the middle of the use key's box of an actor */
unsigned AW_PlacedAimReference(void);                /* aw_inventory.c: the aimed placed row's reference */
const char *AW_PlacedAimName(void);                  /* aw_inventory.c: the aimed placed row's name */
edict_t *AW_DialWindowSpeaker(void);                 /* aw_dialwin.c: the dialogue window's speaker, NULL when shut */
unsigned AW_CStripReference(void);                   /* aw_cstrip.c: the reference whose strip is open, 0 none */
edict_t *AW_AmbientLeaderOf(edict_t *e);             /* aw_ambient.h: the one E follows or escorts, NULL none */
void AW_PathfindBlockerName(int blocker,char *out,int size);   /* aw_pathfind.h: the walk's words for what blocks it */
/* the body's search begins (again): from the death (AT the real time) or a try that did not open */
static void body_begin(double at){
    memset(&fight.body,0,sizeof(fight.body));fight.body_said=0;
    fight.stage=ST_BODY;fight.stage_at=at;fight.body_trace=realtime;
}
/* an actor in words: its name, entity, reference and record id, and what it is (a body, the player's companion or
 * follower, alive) */
static void actor_words(edict_t *p,edict_t *e,char *out,int size){
    const char *what=dead(e)?"a body":AW_CompanionEdict(e)?"the player's companion":
                     AW_AmbientLeaderOf(e)==p?"a follower of the player":"alive";
    Q_snprintf(out,size,"%s (entity %d, reference %lu, %s; %s)",name_of(e),NUM_FOR_EDICT(e),ref_of(e),id_of(e),what);
}
/* what the frame's one focus holds (the use key's own, aw_scene.c focus_kind, with the view as this frame turned it):
 * AW_FIGHT_FOCUS_*, its words into W (SIZE bytes), *ACTOR the person or creature it holds (NULL none). Nothing kept:
 * a line that names it reads it again (debug tools keep the least memory). */
static int body_focus(edict_t *p,edict_t *t,edict_t **actor,char *w,int size){
    edict_t *e=AW_ActivateActor(p,p->v.v_angle);int kind=AW_SceneFocusKind(),focus=AW_FIGHT_FOCUS_NONE,n;
    *actor=e;
    if(e==t)focus=AW_FIGHT_FOCUS_BODY;
    else if(kind==AW_FOCUS_ACTOR && e)focus=AW_FIGHT_FOCUS_ACTOR;
    else if(kind==AW_FOCUS_THING)focus=AW_FIGHT_FOCUS_THING;
    else if(kind==AW_FOCUS_DOOR || kind==AW_FOCUS_HINGED)focus=AW_FIGHT_FOCUS_DOOR;
    /* the rules' words (AW_FightBodyFocusWord), then who or what: the person by entity, reference and record id */
    Q_strcpy_bounded(w,AW_FightBodyFocusWord(focus),(size_t)size);
    n=(int)strlen(w);
    if(focus==AW_FIGHT_FOCUS_ACTOR){Q_strcpy_bounded(w+n,": ",(size_t)(size-n));actor_words(p,e,w+n+2,size-n-2);}
    else if(focus==AW_FIGHT_FOCUS_THING){
        const char *s=AW_PlacedAimName();
        Q_snprintf(w+n,size-n,": %s (placement reference %u)",s && s[0]?s:"no name",AW_PlacedAimReference());
    }else if(focus==AW_FIGHT_FOCUS_DOOR)
        Q_strcpy_bounded(w+n,kind==AW_FOCUS_DOOR?" that loads a place":" on hinges",(size_t)(size-n));
    return focus;
}
/* what stands in the walk's way: the player's own box moved 16 units toward the aim point (flat), as his walk moves
 * it, into W (SIZE bytes); 0 when nothing does, and *E the entity met (NULL: the world) */
static int body_blocker(edict_t *p,const float *aim,edict_t **e,char *w,int size){
    vec3_t end;trace_t tr;float dx=aim[0]-p->v.origin[0],dy=aim[1]-p->v.origin[1],len=(float)sqrt(dx*dx+dy*dy);
    *e=NULL;
    Q_strcpy_bounded(w,"nothing within 16 units ahead",(size_t)size);
    if(len<.001f)return 0;
    VectorCopy(p->v.origin,end);end[0]+=dx/len*(len<16?len:16);end[1]+=dy/len*(len<16?len:16);
    tr=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
    if(tr.fraction>=1 && !tr.startsolid && !tr.allsolid)return 0;
    if(tr.ent && tr.ent!=sv.edicts && !tr.ent->free){
        *e=tr.ent;
        if(actor(tr.ent))actor_words(p,tr.ent,w,size);
        else AW_PathfindBlockerName(NUM_FOR_EDICT(tr.ent),w,size);   /* as the walk's own lines name it */
    }else Q_snprintf(w,size,"the world (a wall, a counter, a post), met at %ld %ld %ld",(long)tr.endpos[0],
                     (long)tr.endpos[1],(long)tr.endpos[2]);
    return 1;
}
/* the body step's reason line (aw_fight_rules.c AW_FightBodyWhyLine): REASON, the place in the walk's own words
 * (aw_interact.c AW_InteractPlaceWords, as dbg goto's lines and dbg events say it), the aim and the distances */
static void body_why(const char *reason){
    aw_fight_body_why_t w;char line[768],place[160];
    memset(&w,0,sizeof(w));
    AW_InteractPlaceWords(place,sizeof(place));
    w.command=command_words[fight.a.command];w.who=fight.name;w.reference=fight.ref;w.reason=reason;w.place=place;
    VectorCopy(fight.body_at,w.aim);
    w.dist=fight.body_dist;w.flat=fight.body_flat;w.reach=AW_FIGHT_BODY_REACH;w.round=&fight.body.round;
    AW_FightBodyWhyLine(line,sizeof(line),&w);
    Con_Printf("%s\n",line);
}
static void body_step(edict_t *p){
    edict_t *t=fight.target,*in_way=NULL,*held=NULL;aw_fight_body_view_t v;aw_fight_move_t m;vec3_t eye,d;
    int want=0,phase;char reason[400],focus[160],way[160];
    if(!t || t->free || ref_of(t)!=fight.ref){finish(AW_FIGHT_GONE);return;}
    if(realtime-fight.stage_at<BODY_SETTLE){fight_hold(0);return;}
    /* the aim: the middle of the box the use key's ray meets the body in, the view turned and tilted to it */
    if(!AW_SceneActorAimMiddle(t,fight.body_at))middle(t,fight.body_at);
    memset(&v,0,sizeof(v));
    face(p,fight.body_at,&v.yaw_error,&v.pitch_error);
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];
    VectorSubtract(fight.body_at,eye,d);v.dist=fight.body_dist=(float)sqrt(DotProduct(d,d));
    d[0]=fight.body_at[0]-p->v.origin[0];d[1]=fight.body_at[1]-p->v.origin[1];
    v.flat=fight.body_flat=(float)sqrt(d[0]*d[0]+d[1]*d[1]);
    v.reach=AW_FIGHT_BODY_REACH;
    v.focus=body_focus(p,t,&held,focus,sizeof(focus));
    Q_strcpy_bounded(way,"not read this frame",sizeof(way));
    v.dt=(float)host_frametime;v.walked=(fight.held&(HOLD_FORWARD|HOLD_LEFT|HOLD_RIGHT))!=0 || fight.kept;
    v.fighter[0]=p->v.origin[0];v.fighter[1]=p->v.origin[1];v.body[0]=fight.body_at[0];v.body[1]=fight.body_at[1];
    /* the walk round's first way: away from what stands in the way, else from the actor the focus holds */
    if(!fight.body.round.on && v.focus!=AW_FIGHT_FOCUS_BODY){
        edict_t *e=v.focus==AW_FIGHT_FOCUS_ACTOR?held:NULL;
        if(body_blocker(p,fight.body_at,&in_way,way,sizeof(way)) && in_way)e=in_way;
        if(e)v.away=AW_FightLineAway(p->v.origin,fight.body_at,e->v.origin);
    }
    phase=fight.body_phase=AW_FightBodyStep(&fight.body,&v,&m);
    /* one line a second while the combat readout is on (aw_combat_readout, on by default) */
    if(realtime>=fight.body_trace && Cvar_VariableValue("aw_combat_readout")){
        fight.body_trace=realtime+1;
        Q_snprintf(reason,sizeof(reason),"trace %.1f s: %s; the use key's focus: %s; yaw error %.1f, pitch error %.1f",
                   realtime-fight.stage_at-BODY_SETTLE,AW_FightBodyWord(phase),focus,v.yaw_error,
                   v.pitch_error);
        body_why(reason);
    }
    /* the walk round begins: said once, with what stands in the way and what the focus holds */
    if(phase==AW_FIGHT_BODY_ROUND && fight.body.rounds!=fight.body_said){
        fight.body_said=fight.body.rounds;
        Q_snprintf(reason,sizeof(reason),"%s: walking round it, first to the %s; in the way: %s; the use key's focus: %s",
                   v.flat<=AW_FIGHT_BODY_OVER?"standing over it, the use key's focus elsewhere":
                   "the walk does not close in",m.side<0?"left":"right",way,focus);
        body_why(reason);
    }
    if(phase==AW_FIGHT_BODY_UNREACHED || phase==AW_FIGHT_BODY_UNAIMED){
        if(phase==AW_FIGHT_BODY_UNREACHED){
            body_blocker(p,fight.body_at,&in_way,way,sizeof(way));
            Q_snprintf(reason,sizeof(reason),"not reached: the walk round used its tries out of the use key's reach; in "
                       "the way: %s; the use key's focus: %s",way,focus);
        }else Q_snprintf(reason,sizeof(reason),"no aim on the body: in the use key's reach the walk round used its "
                         "tries and the use key's focus stayed on %s",focus);
        body_why(reason);
        finish(phase==AW_FIGHT_BODY_UNREACHED?AW_FIGHT_BODY_NOT_REACHED:AW_FIGHT_BODY_NO_AIM);
        return;
    }
    if(phase==AW_FIGHT_BODY_USE){
        /* the use key, as the player presses it with "Search" shown (aw_corpse.c corpse_target: the same focus) */
        fight_hold(0);
        Cbuf_AddText("+aw_use\n-aw_use\n");
        fight.open_tries++;fight.stage=ST_OPEN;fight.stage_at=realtime;
        return;
    }
    keep_off(p,&m);   /* a body that fell to the floor below is not walked off the edge to */
    if(m.forward>0)want|=HOLD_FORWARD;
    if(m.side<0)want|=HOLD_LEFT;
    if(m.side>0)want|=HOLD_RIGHT;
    fight_hold(want);
}
static void list_sums(const aw_cstrip_list_t *l,int *count,int *kinds){
    int i;
    *count=0;*kinds=l->count[AW_CSTRIP_CONTAINER];
    for(i=0;i<*kinds;i++)*count+=l->row[AW_CSTRIP_CONTAINER][i].count;
}
/* what came up after the use key instead of the body's strip, into OUT; 1 when something did (the run ends: no
 * window but the body's is worked) */
static int use_outcome(char *out,int size){
    edict_t *s=AW_DialWindowSpeaker(),*p=player();unsigned r=AW_CStripActive()?AW_CStripReference():0;
    char who[160];
    if(s && p){
        actor_words(p,s,who,sizeof(who));
        Q_snprintf(out,size,"the use key found something else: the dialogue window of %s opened",who);return 1;}
    if(r && r!=fight.ref){
        Q_snprintf(out,size,"the use key found something else: the strip of reference %u opened, not its body's",r);
        return 1;
    }
    if(key_dest!=key_game){
        Q_snprintf(out,size,"the use key found something else: another window or the console has the keys");return 1;}
    Q_snprintf(out,size,"its window did not open: nothing came up %.1f s after the use key, with the use key's focus "
               "on its body (a script that reads OnActivate takes a body's use; the werewolf form refuses it)",OPEN_WAIT);
    return 0;
}
static void open_step(void){
    const aw_cstrip_list_t *l;char why[400],reason[440];int other;
    if(AW_CStripActive() && (l=AW_CStripList())!=NULL && AW_CStripReference()==fight.ref){
        list_sums(l,&fight.before_count,&fight.before_kinds);
        Con_Printf("dbg %s: %s's body is open: %d items (%d kinds)\n",command_words[fight.a.command],fight.name,
                   fight.before_count,fight.before_kinds);
        fight.stage=ST_TAKE;fight.stage_at=realtime;fight.take_step=0;fight.missing=0;fight.sub=0;return;
    }
    /* another window than the body's: said at once, never worked; the strip of another is shut with its own key */
    other=use_outcome(why,sizeof(why));
    if(!other && realtime-fight.stage_at<OPEN_WAIT)return;
    Q_snprintf(reason,sizeof(reason),"the use key, try %d of %d: %s",fight.open_tries,OPEN_TRIES,why);
    body_why(reason);
    if(other){
        if(AW_CStripActive() && AW_CStripReference()!=fight.ref)AW_CStripKey(K_ESCAPE);
        finish(AW_FIGHT_NOT_OPENED);return;
    }
    if(fight.open_tries>=OPEN_TRIES){finish(AW_FIGHT_NOT_OPENED);return;}
    body_begin(realtime-BODY_SETTLE);
}
/* DBG-NPCLOOT-BODY-NOT-OPENED-76: the limit reached during the body's search: what it was doing, said before the line
 * (what the use key's focus held is in the trace line of each second, what stood in the way in the walk round's line;
 * neither is kept for this one) */
static void body_limit_why(void){
    char reason[160];
    Q_snprintf(reason,sizeof(reason),"at the limit the body step was %s",fight.stage==ST_BODY?
               AW_FightBodyWord(fight.body_phase):fight.stage==ST_OPEN?"waiting for its window after the use key":
               "working its window");
    body_why(reason);
}
static int entry_of(const aw_cstrip_list_t *l,const char *id){
    int i;
    for(i=0;i<l->count[AW_CSTRIP_CONTAINER];i++)if(!Q_strcasecmp(l->row[AW_CSTRIP_CONTAINER][i].id,(char *)id))return i;
    return -1;
}
/* LOOT-STACK-TAKEN-ONE-BY-ONE-76: count N ITEM, after its Enter: the count box over the strip takes N's digits a step
 * each (the first replaces the whole stack it starts at), then Enter is its OK; no box (a single one, taken by the Enter
 * itself, or a refusal the strip showed) goes on to the next item */
static void count_step(const char *id,long want){
    int now=AW_WorldUICountBoxOverCount();
    if(fight.sub==1){
        if(!now){
            Con_Printf("dbg %s: %s: no count box (a single one, or refused)\n",command_words[fight.a.command],id);
            fight.sub=0;fight.take_step++;return;
        }
        Q_snprintf(fight.typed,sizeof(fight.typed),"%ld",want);
        Con_Printf("dbg %s: %s: the count box is open at %d\n",command_words[fight.a.command],id,now);
        fight.sub=2;
    }
    if(!now){fight.sub=0;fight.take_step++;return;}   /* closed under the run (Esc, the strip gone) */
    if(fight.sub-2<(int)strlen(fight.typed)){AW_CStripKey(fight.typed[fight.sub-2]);fight.sub++;return;}
    Con_Printf("dbg %s: %s: %d of it (OK)\n",command_words[fight.a.command],id,now);
    AW_CStripKey(K_ENTER);
    fight.sub=0;fight.take_step++;
}
/* CORPSE-DISPOSE-MISSING-65: after the Dispose of Corpse key: gone (the strip shut and the body freed) or kept (the
 * strip still open with the refusal under it, or the body still here) */
#define TAKE_DISPOSED 200
static void dispose_outcome(const aw_cstrip_list_t *l){
    edict_t *t=fight.target;int count,kinds;
    if(realtime-fight.stage_at<WINDOW_PACE)return;
    if(l){
        list_sums(l,&count,&kinds);
        fight.looted=fight.before_count-count;fight.kinds=fight.before_kinds-kinds;
        Con_Printf("dbg %s: %s's body stays, keeping %d items\n",command_words[fight.a.command],fight.name,count);
        AW_CStripKey(K_ESCAPE);
        finish(AW_FIGHT_DISPOSE_REFUSED);return;
    }
    if(t && !t->free && ref_of(t)==fight.ref){
        Con_Printf("dbg %s: %s's body stays\n",command_words[fight.a.command],fight.name);
        finish(AW_FIGHT_DISPOSE_REFUSED);return;
    }
    fight.looted=fight.before_count;fight.kinds=fight.before_kinds;   /* all of it taken first, as Take All does */
    fight.target=NULL;                                                /* its edict is free: the place line is the player's */
    finish(AW_FIGHT_DISPOSED);
}
/* one action of the window a step (WINDOW_PACE apart): its container side, Take All or each named item's stack (Q) or
 * count (count_step), then Esc, or with dispose the body's Dispose of Corpse key (which takes what is left itself) */
static void take_step(void){
    const aw_cstrip_list_t *l=AW_CStripList();int count,kinds,k;
    if(fight.take_step==TAKE_DISPOSED){dispose_outcome(l);return;}
    if(!l){finish(fight.looted>0 || !fight.missing?AW_FIGHT_LOOTED:AW_FIGHT_ITEM_NOT_ON);return;}
    if(realtime-fight.stage_at<WINDOW_PACE)return;
    fight.stage_at=realtime;
    if(!fight.take_step){AW_CStripKey('1');fight.take_step=1;return;}
    if(fight.a.loot==AW_FIGHT_LOOT_ALL && fight.take_step==1){
        fight.take_step=99;
        if(!fight.a.dispose){AW_CStripKey('t');return;}   /* with dispose, its own Take All */
    }
    if(fight.a.loot==AW_FIGHT_LOOT_NAMED && fight.take_step<=fight.a.items){
        const char *id=fight.a.item[fight.take_step-1];long want=fight.a.count[fight.take_step-1];
        if(fight.sub){count_step(id,want);return;}
        if((k=entry_of(l,id))<0){
            Con_Printf("dbg %s: %s is not on %s's body\n",command_words[fight.a.command],id,fight.name);
            fight.missing++;fight.take_step++;return;
        }
        /* the selection moved to it a cell a step (D, A), then Q takes its stack, or Enter asks how many */
        if(l->selected[AW_CSTRIP_CONTAINER]<k){AW_CStripKey('d');return;}
        if(l->selected[AW_CSTRIP_CONTAINER]>k){AW_CStripKey('a');return;}
        if(want){AW_CStripKey(K_ENTER);fight.sub=1;return;}
        AW_CStripKey('q');fight.take_step++;return;
    }
    list_sums(l,&count,&kinds);
    fight.looted=fight.before_count-count;fight.kinds=fight.before_kinds-kinds;
    if(fight.a.dispose){
        Con_Printf("dbg %s: %s's body: Dispose of Corpse, %d items on it\n",command_words[fight.a.command],fight.name,count);
        AW_CStripKey(AW_CSTRIP_DISPOSE_KEY);
        fight.take_step=TAKE_DISPOSED;fight.stage_at=realtime;return;
    }
    if(count)Con_Printf("dbg %s: %s's body keeps %d items\n",command_words[fight.a.command],fight.name,count);
    AW_CStripKey(K_ESCAPE);
    finish(fight.missing?AW_FIGHT_ITEM_NOT_ON:AW_FIGHT_LOOTED);
}

/* ---- fightallhostiles between enemies ---- */
static void idle_step(edict_t *p){
    edict_t *t;
    fight_hold(0);
    if(realtime-fight.stage_at<IDLE_LOOK)return;
    fight.stage_at=realtime;
    if((t=nearest_hostile(p,fight.a.radius))!=NULL){enemy_take(p,t);return;}
    if(fight.a.mode!=AW_FIGHT_ALL_ON)finish(AW_FIGHT_DONE);
}

/* ---- autoheal ---- */
#define POTIONS 8
typedef struct {int n;char id[POTIONS][AW_FIGHT_ID];float total[POTIONS];int count[POTIONS],magnitude[POTIONS],
                duration[POTIONS];} potions_t;
static void potion_row(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row){
    potions_t *c=(potions_t *)ctx;int k,count,mag=0,dur=0,at;float total=0;
    (void)file_row;
    if(!it || it->alchemy_kind!=AW_ALCHEMY_POTION || !AW_INV_USABLE_KIND(it) || strlen(it->id)>=AW_FIGHT_ID)return;
    if((count=(int)AW_ITEM_ROW(&aw_state,state_row)->value)<1)return;
    for(k=0;k<it->alchemy_count && k<AW_INV_ALCHEMY_EFFECTS;k++)
        if(it->alchemy[k].effect==AW_FIGHT_RESTORE_HEALTH){
            total+=AW_FightHealTotal(it->alchemy[k].magnitude,it->alchemy[k].magnitude,it->alchemy[k].duration);
            if(!mag){mag=it->alchemy[k].magnitude;dur=it->alchemy[k].duration;}
        }
    if(!(total>0))return;
    if(c->n<POTIONS)at=c->n++;
    else{   /* full: the weakest gives way to a stronger one */
        for(at=0,k=1;k<POTIONS;k++)if(c->total[k]<c->total[at])at=k;
        if(c->total[at]>=total)return;
    }
    strcpy(c->id[at],it->id);c->total[at]=total;c->count[at]=count;c->magnitude[at]=mag;c->duration[at]=dur;
}
/* what decides whether anything heals: the carried counts and the magicka (a spell it now pays for) */
static unsigned long carried_mark(void){
    unsigned long m=1;int i,n=AW_ItemCount(&aw_state);
    for(i=0;i<n;i++)m=m*31+(unsigned long)(AW_ITEM_ROW(&aw_state,i)->value>0?AW_ITEM_ROW(&aw_state,i)->value:0)+(unsigned long)i;
    m=m*31+(unsigned long)(aw_character.current[1]>0?aw_character.current[1]:0);
    return m?m:1;
}
/* the inventory window's lines of the drink, each as autoheal's own */
static void heal_say(void *ctx,const char *line){(void)ctx;Con_Printf("dbg autoheal: %s",line);}
/* the potion AW_FightHealPick picks, drunk as the player drinks it (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the inventory
 * window opened with the key the player bound to it and the potion's row used with the window's use key, the word dbg
 * inventory use runs (aw_winkeys.c AW_WinKeysRun), so the drink asks what the window asks (in play, the story allowing
 * the inventory, the player's controls, alive, not a werewolf: aw_worldui.c AW_InventoryOpen) and the window's own code
 * drinks it (inventory_action). 1 drunk; 0 not, *LATER set when the window could not be worked now (another window or
 * the console had the keys: tried again at the next heal due, the carried items unchanged) */
static int drink(float hp,float max,float line,int *later){
    potions_t c;int k,before,after,r;aw_inventory_item_t it;edict_t *p;
    memset(&c,0,sizeof(c));
    if(AW_InventoryCarried(potion_row,&c)<0 || !c.n)return 0;
    k=AW_FightHealPick(c.total,c.n,max-hp);
    if(k<0 || !AW_InventoryRead(c.id[k],&it))return 0;
    before=(int)AW_StateGet(&aw_state,AW_ITEM,it.id);
    /* the window's opening and closing let go of every held button (aw_worldui.c opened, close_panel:
     * IN_AWClearButtons), as a player's own do: a fight's held keys are let go first, so its next step presses what it
     * wants again (fight_hold sends only the changes) */
    if(fight.held)fight_hold(0);
    if((r=AW_WinKeysRun(AW_WINKEYS_USE,it.id,1,heal_say))!=AW_WINKEYS_DONE){
        Con_Printf("dbg autoheal: %s (%s) not drunk: the inventory window's line above says why\n",it.name,it.id);
        if(r==AW_WINKEYS_FAILED)*later=1;
        return 0;
    }
    after=(int)AW_StateGet(&aw_state,AW_ITEM,it.id);p=player();
    heal.uses++;
    Q_snprintf(heal.last,sizeof(heal.last),"drank %s (%s) at health %.0f of %.0f",it.name,it.id,hp,max);
    Con_Printf("dbg autoheal: health %.0f/%.0f at or below the line %.0f (%d %%): drank %s (%s), carried %d -> %d; Restore "
               "Health %d a second for %d s (%.0f in all); health now %.0f/%.0f\n",hp,max,line,heal.percent,it.name,it.id,
               before,after,c.magnitude[k],c.duration[k]<1?1:c.duration[k],c.total[k],p?p->v.health:0,max);
    return 1;
}
typedef struct {int n,kind[POTIONS],index[POTIONS],cost[POTIONS];float total[POTIONS];char name[POTIONS][32];} spells_t;
static void spell_add(spells_t *s,int kind,int index,int cost,float total,const char *name){
    if(s->n>=POTIONS || !(total>0))return;
    s->kind[s->n]=kind;s->index[s->n]=index;s->cost[s->n]=cost;s->total[s->n]=total;
    Q_strcpy_bounded(s->name[s->n],name,sizeof(s->name[0]));s->n++;
}
/* the known spells (and made spells) with a Self Restore Health the magicka now pays for */
static void spells_known(spells_t *s,float magicka){
    aw_actor_t *a=AW_ActorPlayer();int known[64],n=a?AW_ActorSpells(a,known,64):0,i,k,ne,type,cost;char name[32];
    aw_spell_effect_t e[AW_MADE_EFFECTS];float total;
    s->n=0;
    for(i=0;i<n;i++){
        if(!AW_ActorSpellInfo(known[i],&type,name,sizeof(name),&cost) || type!=AW_SPELL_TYPE_SPELL || cost>magicka)continue;
        ne=AW_ActorSpellEffects(known[i],e,AW_MADE_EFFECTS);
        for(total=0,k=0;k<ne;k++)if(e[k].effect==AW_FIGHT_RESTORE_HEALTH && e[k].range==AW_RANGE_SELF)
            total+=AW_FightHealTotal(e[k].magnitude_min,e[k].magnitude_max,e[k].duration);
        spell_add(s,0,known[i],cost,total,name);
    }
    for(i=0;i<AW_MadeSpellCount();i++){
        const aw_made_spell_t *m=AW_MadeSpellAt(i);
        if(!m)continue;
        ne=m->effects>AW_MADE_EFFECTS?AW_MADE_EFFECTS:m->effects;
        for(total=0,k=0;k<ne;k++)if(m->effect[k].effect==AW_FIGHT_RESTORE_HEALTH && m->effect[k].range==AW_RANGE_SELF)
            total+=AW_FightHealTotal(m->effect[k].magnitude_min,m->effect[k].magnitude_max,m->effect[k].duration);
        if(!(total>0) || (cost=AW_DialwinMadeSpellCost(m->effect,ne))<0 || cost>magicka)continue;
        spell_add(s,1,i,cost,total,m->name);
    }
}
enum {CAST_READY=1,CAST_PRESS,CAST_SWING};
static int cast_start(edict_t *p,float hp,float max){
    spells_t s;int k;
    spells_known(&s,aw_character.current[1]);
    if(!s.n)return 0;
    k=AW_FightHealPick(s.total,s.n,max-hp);
    heal.prev_index=AW_CastSelected(&heal.prev_kind);
    Q_strcpy_bounded(heal.prev_item,aw_state.magic.selected,sizeof(heal.prev_item));
    /* the stance to come back to (the hands moving: up = the weapon or the fists, else none) */
    heal.was_stance=stance_now(p);
    if(heal.was_stance==AW_STANCE_MOVING)heal.was_stance=field(p,"aw_hand_goal",0)!=0?AW_STANCE_WEAPON:AW_STANCE_NONE;
    AW_CastSelect(s.kind[k],s.index[k]);
    Q_strcpy_bounded(heal.spell,s.name[k],sizeof(heal.spell));heal.cost=s.cost[k];
    heal.hp_before=hp;heal.mp_before=aw_character.current[1];
    stance_ask(AW_STANCE_MAGIC,"dbg autoheal");               /* R: the spell stance, by the stance function */
    heal.busy=1;heal.pressed=0;heal.stage=CAST_READY;heal.stage_at=realtime;
    Con_Printf("dbg autoheal: health %.0f/%.0f at or below the line (%d %%): casting %s (cost %d, magicka %.0f)\n",hp,max,
               heal.percent,heal.spell,heal.cost,heal.mp_before);
    return 1;
}
static void cast_end(edict_t *p,const char *how){
    float max=aw_character.maximum[0];int landed=AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_FIGHT_RESTORE_HEALTH,AW_EFFECT_NO_ARG)>0;
    if(heal.pressed)Cbuf_AddText("-attack\n");
    /* the stance and the selection as they were: the stance function back to the weapon, the fists or none, the spell
     * or item selected */
    if(heal.was_stance!=AW_STANCE_MAGIC)stance_ask(heal.was_stance,"dbg autoheal");
    if(heal.prev_index>=0)AW_CastSelect(heal.prev_kind,heal.prev_index);
    else if(heal.prev_item[0]){char line[96];Q_snprintf(line,sizeof(line),"aw_magic select \"%s\"\n",heal.prev_item);Cbuf_AddText(line);}
    else AW_CastSelect(0,-1);
    heal.uses++;heal.busy=0;
    Q_snprintf(heal.last,sizeof(heal.last),"cast %s at health %.0f of %.0f: %s",heal.spell,heal.hp_before,max,how?how:
               landed?"landed":"failed");
    Con_Printf("dbg autoheal: cast %s: %s; magicka %.0f -> %.0f, health %.0f -> %.0f of %.0f\n",heal.spell,how?how:
               landed?"Restore Health landed":"the cast failed (its roll)",heal.mp_before,aw_character.current[1],
               heal.hp_before,p?p->v.health:0,max);
}
static void cast_step(edict_t *p){
    int hands=(int)field(p,"aw_hand_state",0);
    if(heal.stage==CAST_READY && !stance.on && stance.result==AW_STANCE_FAILED){
        cast_end(p,"did not go (the magic stance did not come: the line above)");return;
    }
    if(realtime-heal.stage_at>(heal.stage==CAST_READY?AW_STANCE_GIVE_UP+1:4)){
        cast_end(p,"did not go (the stance or the cast never came)");return;
    }
    if(heal.stage==CAST_READY){
        if(!AW_CastReady() || hands!=2)return;
        Cbuf_AddText("+attack\n");heal.pressed=1;heal.stage=CAST_PRESS;heal.stage_at=realtime;return;
    }
    if(heal.stage==CAST_PRESS){
        if(hands==3 || aw_character.current[1]<heal.mp_before){heal.stage=CAST_SWING;heal.stage_at=realtime;}
        return;
    }
    if(hands!=3)cast_end(p,NULL);
}
static void heal_frame(void){
    edict_t *p=player();float hp,max,line;int running,falling,used=0,later=0;unsigned long mark;
    if(!p){heal.busy=0;return;}
    if(heal.busy){
        if(AW_PlayerDead()){heal.busy=0;return;}
        if(key_dest==key_game && !AW_ModalWorldFrozen())cast_step(p);
        return;
    }
    if(sv.paused || key_dest!=key_game || AW_ModalWorldFrozen() || AW_PlayerDead())return;
    hp=p->v.health;max=aw_character.maximum[0];line=max*(float)heal.percent/100.0f;
    falling=hp<heal.last_health-.01f;heal.last_health=hp;
    if(hp>line)return;                                        /* the cheap test first: above the line, nothing */
    running=AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,AW_FIGHT_RESTORE_HEALTH,AW_EFFECT_NO_ARG)>0;
    if(!AW_FightHealDue(hp,max,heal.percent,running,falling,(float)(realtime-heal.tried)))return;
    heal.tried=realtime;
    mark=carried_mark();
    if(heal.carried && heal.carried==mark)return;             /* nothing heals and nothing carried changed */
    if((heal.how&AW_HEAL_POTION) && drink(hp,max,line,&later))used=1;
    else if((heal.how&AW_HEAL_SPELL) && cast_start(p,hp,max))used=1;
    if(used){
        if(heal.out_said)Con_Printf("dbg autoheal: healing found again\n");
        heal.out_said=0;heal.carried=0;return;
    }
    if(later)return;                                          /* the window not workable now: tried at the next due */
    heal.carried=mark;
    if(!heal.out_said){
        Con_Printf("dbg autoheal: health %.0f/%.0f at or below the line %.0f (%d %%): no %s left\n",hp,max,line,heal.percent,
                   heal.how==AW_HEAL_POTION?"Restore Health potion":heal.how==AW_HEAL_SPELL?
                   "known Restore Health spell the magicka pays for":"Restore Health potion or spell");
        heal.out_said=1;
    }
}

/* ---- dbg autorest (PLAYTHROUGH-HEALTH-CHECK-REST-77; aw_fight.h) ----
 * After the player's fight, the rest window's Until Healed, its own code (aw_wait.c AW_RestHealedBegin), never a stat
 * restored here. The state's step is the pure rule (aw_fight_rules.c AW_AutorestStep); here what the frame reads and
 * the lines. Off (the default): nothing (the frame hook as before). On: one pass over the fight slots a frame
 * (AW_PlayerInCombat), and once a second while it waits for enemies near to go, the rest window's own enemies-near test.
 * Round 2 (the review of ec750c5199): healed is his live health against its current maximum (AW_AutorestStep), and how
 * a fight's recovery ended (ar.end) is kept apart from its number (ar.owe), for the walks (AW_AutorestRecovery) */
#define AR_LOOK 1.0   /* seconds between two enemies-near tests while it waits */
int AW_RestEnemiesNear(edict_t *p,char *first,int size);   /* aw_wait.c (not in aw_rest.h, which host.c reads) */
const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,unsigned long *reference);   /* aw_combat.c */
static struct {
    int on,state,tries,fighting,near;
    int end;                                     /* how the last fight's recovery ended (AW_AUTOREST_END_*) */
    int failed;                                  /* a walk gave up on it (round 3: AW_AutorestWalkFailed), still hurt */
    unsigned long fights,rests,healed,refused;   /* since it was turned on: fights seen, rests made, healed, no rest */
    unsigned long owe;                           /* the fight's number: a new one each fight (a walk holds once each) */
    double quiet_from,waiting_from,near_at;      /* WAITING_FROM: the fight's first refusal for enemies near (0 none) */
    float health_at_ask;                         /* his health when the last rest was asked */
    char last[200];                              /* how the last rest after a fight ended */
} ar;
static int autorest_on(void){return ar.on;}
/* a fight of the player's now: an actor alive and fighting him within the actors processing range (7168 of the
 * original's units, as the rest window's enemies test and the walk's fight back count it; a pure water creature only
 * while he is in the water, which the rest refuses for no such creature), or a fight of the controller's running */
#define AR_RANGE 7168.0f
static int ar_fighting(edict_t *p){
    float d;int n,water;
    if(fight.on && fight.stage!=ST_IDLE)return 1;
    for(n=0;AW_CombatPlayerFighter(n,&d,&water,NULL)!=NULL;n++)
        if(d<=AR_RANGE && (!water || p->v.waterlevel>=1))return 1;
    return 0;
}
static void ar_body(edict_t *p,char *out,int size){
    float fmax=0,f=AW_CombatPlayerFatigue(&fmax);
    Q_snprintf(out,size,"health %.0f/%.0f, magicka %.0f/%.0f, fatigue %.0f/%.0f",p->v.health,aw_character.maximum[0],
               aw_character.current[1],aw_character.maximum[1],f,fmax);
}
/* the nearest fighter of the player's, for the fight's first line */
static void ar_fighter(char *out,int size){
    const char *name,*best=NULL;float d,bd=0;unsigned long r,br=0;int n;
    for(n=0;(name=AW_CombatPlayerFighter(n,&d,NULL,&r))!=NULL;n++)if(!best || d<bd){best=name;bd=d;br=r;}
    if(best)Q_snprintf(out,size,"%s (reference %lu) fights the player %.0f units away (the original's units)",best,br,
                       (double)bd);
    else Q_snprintf(out,size,"dbg %s fights",command_words[fight.a.command]);
}
/* his live health below its current maximum: healed or not, by the numbers, never by the hours */
static int ar_injured(edict_t *p){return p->v.health<aw_character.maximum[0];}
/* the rest asked now: the rest window opened from code, its Until Healed begun, or its refusal said; the state and how
 * the recovery stands from what it gave (aw_fight_rules.c AW_AutorestAsked) */
static void ar_ask(edict_t *p){
    char why[200],body[120];int r=AW_RestHealedBegin(why,sizeof(why));
    ar.state=AW_AutorestAsked(r,&ar.end);
    switch(r){
    case AW_REST_HEALED_STARTED:
        ar.tries++;ar.rests++;ar.health_at_ask=p->v.health;   /* its line is the rest's own ("dbg autorest: resting ...") */
        return;
    case AW_REST_HEALED_FULL:
        ar_body(p,body,sizeof(body));
        Con_Printf("dbg autorest: nothing to heal: %s (%s); no rest\n",why,body);
        Q_snprintf(ar.last,sizeof(ar.last),"nothing to heal (%s)",body);
        return;
    case AW_REST_HEALED_ENEMIES:
        if(!ar.waiting_from)ar.waiting_from=realtime;   /* the fight's whole wait counts from its first refusal */
        ar.near_at=realtime;ar.near=1;
        Con_Printf("dbg autorest: rest refused: %s: asked again once no enemy is near (out of the actors processing range "
                   "or dead), %.0f s at most since the first refusal after this fight\n",why,(double)AW_AUTOREST_WAIT);
        Q_snprintf(ar.last,sizeof(ar.last),"waiting for the enemies near to go (%s)",why);
        return;
    case AW_REST_HEALED_WAIT_ONLY:
        ar.refused++;ar_body(p,body,sizeof(body));
        Con_Printf("dbg autorest: no rest here: %s (the window offers only Wait here; no wait stands in for the rest); %s\n",
                   why,body);
        Q_snprintf(ar.last,sizeof(ar.last),"no rest: only Wait offered (%s)",why);
        return;
    default:
        ar.refused++;ar_body(p,body,sizeof(body));
        Con_Printf("dbg autorest: no rest: %s; %s\n",why,body);
        Q_snprintf(ar.last,sizeof(ar.last),"no rest: %s",why);
        return;
    }
}
static void autorest_frame(void){
    edict_t *p=player();aw_autorest_view_t v;int act;char body[120],who[160];
    if(!p)return;
    memset(&v,0,sizeof(v));
    v.dead=AW_PlayerDead();
    v.fighting=!v.dead && ar_fighting(p);
    ar.fighting=v.fighting;
    if(v.fighting || !ar.quiet_from)ar.quiet_from=realtime;
    v.quiet=(float)(realtime-ar.quiet_from);
    /* as a player presses T: in the game with the keys, no autoheal cast under way, and no walk going on that does not
     * hold for the rest (aw_interact.h AW_InteractRestMay); the rest that ended is judged with the keys in the game (the
     * level-up box closed) */
    v.keys=!sv.paused && key_dest==key_game && !AW_ModalWorldFrozen();
    v.ready=v.keys && !heal.busy && AW_InteractRestMay();
    v.resting=AW_RestHealedBusy();
    v.full=AW_RestHealedAllHours();
    v.tries=ar.tries;
    v.injured=ar_injured(p);v.health_now=p->v.health;v.health_at_ask=ar.health_at_ask;v.end=ar.end;
    if(ar.state==AW_AUTOREST_WAITING){
        if(realtime-ar.near_at>=AR_LOOK){ar.near=AW_RestEnemiesNear(p,NULL,0)>0;ar.near_at=realtime;}
        v.near=ar.near;v.waited=(float)(realtime-ar.waiting_from);
    }
    ar.state=AW_AutorestStep(ar.state,&v,&act);
    ar.end=AW_AutorestEnd(ar.end,act);
    /* round 3: a recovery a walk gave up on stays given up till he is healed, a new fight or his death */
    if(ar.failed && !(ar.failed=AW_AutorestFailedKept(ar.failed,act,v.injured && !v.dead))){
        ar_body(p,body,sizeof(body));
        Con_Printf("dbg autorest: the recovery a walk gave up on is let go: %s (%s)\n",act==AW_AUTOREST_FOUGHT?"a new fight":
                   v.dead?"the player died":"health at its maximum",body);
    }
    switch(act){
    case AW_AUTOREST_FOUGHT:
        ar.fights++;ar.owe++;ar.tries=0;ar.waiting_from=0;
        ar_fighter(who,sizeof(who));
        Con_Printf("dbg autorest: a fight: %s; the rest waits till it is over\n",who);
        Q_snprintf(ar.last,sizeof(ar.last),"a fight: the rest follows its end");
        break;
    case AW_AUTOREST_OVER:
        ar_body(p,body,sizeof(body));
        Con_Printf("dbg autorest: the fight is over: %s: rest until healed (the rest window's Until Healed) once the game "
                   "has the keys\n",body);
        place_line("autorest",p,NULL);
        if(v.ready)ar_ask(p);
        break;
    case AW_AUTOREST_ASK:ar_ask(p);break;
    case AW_AUTOREST_AGAIN:
        ar_body(p,body,sizeof(body));
        Con_Printf("dbg autorest: the rest ended with the player still hurt (%s): rest again, %d of %d after the fight\n",
                   body,ar.tries+1,AW_AUTOREST_TRIES);
        Q_snprintf(ar.last,sizeof(ar.last),"still hurt after a rest (%s): rest again",body);
        if(v.ready)ar_ask(p);
        break;
    case AW_AUTOREST_HEALED:
        ar.healed++;
        ar_body(p,body,sizeof(body));
        Con_Printf("dbg autorest: healed: %s (health at its maximum), after %d rest%s since the fight\n",body,ar.tries,
                   ar.tries==1?"":"s");
        place_line("autorest",p,NULL);
        Q_snprintf(ar.last,sizeof(ar.last),"healed (%s)",body);
        break;
    case AW_AUTOREST_NO_PROGRESS:
        ar.refused++;
        ar_body(p,body,sizeof(body));
        Con_Printf("dbg autorest: no progress: every hour of the rest passed and health did not rise (%s; by the rest "
                   "window's own rules an hour restores a tenth of the modified Endurance); no rest again after this "
                   "fight\n",body);
        Q_snprintf(ar.last,sizeof(ar.last),"no rest heals: no progress, its hours restored no health (%s)",body);
        break;
    case AW_AUTOREST_GIVE_UP:
        ar.refused++;
        ar_body(p,body,sizeof(body));
        if(v.waited>AW_AUTOREST_WAIT){
            Con_Printf("dbg autorest: no rest: enemies stayed near for %.0f s (%s)\n",(double)AW_AUTOREST_WAIT,body);
            Q_snprintf(ar.last,sizeof(ar.last),"no rest: enemies stayed near for %.0f s (%s)",(double)AW_AUTOREST_WAIT,
                       body);
        }else{
            Con_Printf("dbg autorest: no rest: %d rests after the fight left the player hurt (%s)\n",AW_AUTOREST_TRIES,
                       body);
            Q_snprintf(ar.last,sizeof(ar.last),"no rest: %d rests left the player hurt (%s)",AW_AUTOREST_TRIES,body);
        }
        break;
    case AW_AUTOREST_RECOVERED:
        ar_body(p,body,sizeof(body));
        Con_Printf("dbg autorest: healed otherwise: %s (health at its maximum after the recovery that could not heal)\n",
                   body);
        Q_snprintf(ar.last,sizeof(ar.last),"healed otherwise (%s)",body);
        break;
    case AW_AUTOREST_DIED:
        Con_Printf("dbg autorest: the player is dead: no rest\n");
        Q_snprintf(ar.last,sizeof(ar.last),"no rest: the player died");
        break;
    }
}
/* the walk's side (aw_fight.h): the recovery now, the number of the fight it is for, and whether he is hurt; its
 * numbers are the walk's (aw_interact.h AW_IX_RECOVERY_*): a build that changes one and not the other stops here */
typedef char ar_recovery_numbers_agree[((int)AW_AUTOREST_RECOVERY_NONE==(int)AW_IX_RECOVERY_NONE &&
                                        (int)AW_AUTOREST_RECOVERY_FIGHTING==(int)AW_IX_RECOVERY_FIGHTING &&
                                        (int)AW_AUTOREST_RECOVERY_PENDING==(int)AW_IX_RECOVERY_PENDING &&
                                        (int)AW_AUTOREST_RECOVERY_HEALED==(int)AW_IX_RECOVERY_HEALED &&
                                        (int)AW_AUTOREST_RECOVERY_BLOCKED==(int)AW_IX_RECOVERY_BLOCKED)?1:-1];
int AW_AutorestRecovery(unsigned long *request,int *injured,char *why,int size){
    edict_t *p=player();int r=AW_AutorestOutcome(ar.on,ar.state,ar.fighting,ar.end);
    if(request)*request=ar.on?(ar.owe?ar.owe:1):0;
    if(injured)*injured=p && !AW_PlayerDead() && ar_injured(p);
    if(why && size>0){
        char body[120];
        if(p)ar_body(p,body,sizeof(body));else Q_snprintf(body,sizeof(body),"no game");
        Q_snprintf(why,size,"%s%s; now %s",ar.last[0]?ar.last:AW_AutorestStateWord(ar.state),
                   ar.on && ar.failed?"; a walk gave up on it":"",body);
    }
    return r;
}
/* round 3 (aw_fight.h): a walk gave up on the recovery now; it stays given up while he is hurt (autorest_frame) */
void AW_AutorestWalkFailed(void){if(ar.on)ar.failed=1;}
int AW_AutorestFailed(void){return ar.on && ar.failed;}
int AW_FightBackStart(char *why,int size,unsigned *owned){
    char once[]="once",said[96];char *argv[1];aw_fight_args_t a;
    if(why && size>0)why[0]=0;
    if(owned)*owned=0;
    if(fight.on)return 1;   /* a fight of the controller's runs already (fightallhostiles on takes the foe): not the walk's */
    argv[0]=once;
    if(!AW_FightArgs(AW_FIGHT_CMD_ALL,1,argv,&a,said,sizeof(said))){
        if(why && size>0)Q_snprintf(why,size,"dbg fightallhostiles once: %s",said);
        return 0;
    }
    start(&a);
    if(!fight.on){
        if(why && size>0)Q_snprintf(why,size,"dbg fightallhostiles once did not start (no game, or the player is dead)");
        return 0;
    }
    fight.walk=1;
    if(owned)*owned=fight.serial;
    return 1;
}
/* the walk that started run OWNED ended: that run only, its keys let go (finish), said */
void AW_FightBackEnd(unsigned owned){
    if(!owned || !fight.on || !fight.walk || fight.serial!=owned)return;
    Con_Printf("dbg fightallhostiles: the walk that started it ended: stopped\n");
    finish(AW_FIGHT_STOPPED);
}
int AW_FightBackRunning(void){
    edict_t *p=player();
    if(!fight.on)return 0;
    if(fight.a.command!=AW_FIGHT_CMD_ALL || fight.a.mode!=AW_FIGHT_ALL_ON)return 1;
    /* fightallhostiles on keeps running: its fight is on while it has an enemy, or one it takes at its next look */
    return fight.stage!=ST_IDLE || (p && nearest_hostile(p,fight.a.radius)!=NULL);
}
void AW_FightBackCounts(int *enemies,int *kills,int *fails){
    if(enemies)*enemies=fight.enemies;
    if(kills)*kills=fight.kills;
    if(fails)*fails=fight.fails;
}

/* ---- every frame while something is on ---- */
static void fight_frame(void){
    edict_t *p=player();
    /* a walk's fight back lives only while its walk holds for it (aw_fight.h AW_FightBackEnd): a walk that ended
     * any way (stopped, failed, finished, a new run) leaves no fighter driving the player's keys */
    if(fight.walk && !AW_InteractFightBack()){
        Con_Printf("dbg fightallhostiles: no walk holds for the fight back it started now: stopped\n");
        finish(AW_FIGHT_STOPPED);return;
    }
    if(!p || strcmp(sv.name,fight.map)){finish(AW_FIGHT_PLACE_CHANGED);return;}
    if(AW_PlayerDead()){finish(AW_FIGHT_PLAYER_DIED);return;}
    if(fight.a.limit>0 && realtime-fight.started>fight.a.limit){
        if(fight.stage==ST_BODY || fight.stage==ST_OPEN || fight.stage==ST_TAKE)body_limit_why();
        finish(AW_FIGHT_LIMIT);return;
    }
    /* autoheal casts: the fight holds still, and its count of presses without a swing starts again after */
    if(heal.busy){fight_hold(0);fight.unanswered=0;return;}
    count();
    /* the body's window runs while it holds the world */
    if(fight.stage==ST_OPEN){open_step();return;}
    if(fight.stage==ST_TAKE){take_step();return;}
    if(sv.paused || key_dest!=key_game || AW_ModalWorldFrozen()){
        fight_hold(0);fight.unanswered=0;
        if(!fight.keys_from){
            fight.keys_from=realtime;
            Con_Printf("dbg %s: waiting for the game to have the keys (close the console or the window)\n",
                       command_words[fight.a.command]);
        }else if(realtime-fight.keys_from>KEYS_WAIT && fight.a.mode!=AW_FIGHT_ALL_ON)finish(AW_FIGHT_NO_KEYS);
        return;
    }
    fight.keys_from=0;
    switch(fight.stage){
    case ST_FIGHT:fight_step(p);break;
    case ST_BODY:body_step(p);break;
    case ST_IDLE:idle_step(p);break;
    }
}
static void frame(void){
    if(stance.on)stance_frame();
    if(heal.on)heal_frame();
    if(fight.on)fight_frame();
    if(ar.on)autorest_frame();   /* after the fight's frame: a fight that ended in it is seen ended */
    arm();
}

/* ---- the commands ---- */
static int words(char **argv,int max){
    int n,i;
    for(n=0,i=1;i<Cmd_Argc() && n<max;i++)argv[n++]=Cmd_Argv(i);
    return n;
}
static void status(const char *word){
    edict_t *p=player();char doing[112];
    if(!fight.on){Con_Printf("dbg %s: off (no fight running)\n",word);return;}
    count();
    Con_Printf("dbg %s: running dbg %s for %.1f s (limit %.0f s, 0 none); %s%s%s, %s, %.0f units, reach %.0f; stance %s; "
               "%d enemies, %d killed, %d failed; %d swings, %d hits, %d misses, %.0f dealt, %.0f taken\n",word,
               command_words[fight.a.command],realtime-fight.started,fight.a.limit,fight.target?"target ":"no target",
               fight.target?fight.name:"",fight.stage==ST_IDLE?" (looking for hostiles)":"",
               AW_FightPhaseText(doing,sizeof(doing),fight.phase,fight.line_by,held_by()),
               p && fight.target && !fight.target->free?gap_between(p,fight.target):0,fight.reach,
               AW_StanceWord(p?stance_now(p):AW_STANCE_MOVING),fight.enemies,fight.kills,fight.fails,fight.sum.swings,
               fight.sum.hits,fight.sum.misses,fight.sum.dealt,fight.sum.taken);
}
/* off / status, for any of the three fight commands (one controller) */
static int common(const char *word,int argc,char **argv){
    if(argc!=1)return 0;
    if(!Q_strcasecmp(argv[0],"off")){
        if(fight.on)finish(AW_FIGHT_STOPPED);else Con_Printf("dbg %s: off (no fight running)\n",word);
        return 1;
    }
    if(!Q_strcasecmp(argv[0],"status")){status(word);return 1;}
    return 0;
}
static void run_command(int command){
    char *argv[16],why[96];int argc=words(argv,16);aw_fight_args_t a;const char *word=command_words[command];
    if(common(word,argc,argv))return;
    if(!AW_FightArgs(command,argc,argv,&a,why,sizeof(why))){
        Con_Printf("dbg %s: REFUSED: %s\n",word,why);
        if(command==AW_FIGHT_CMD_ATTACK)Con_Printf("Usage: dbg npcattack <ID / REF> [take ITEM ... / noloot] [limit SECONDS]\n");
        else if(command==AW_FIGHT_CMD_LOOT)Con_Printf("Usage: dbg npcloot <ID / REF> [ITEM / count N ITEM ...] [dispose]\n");
        else Con_Printf("Usage: dbg fightallhostiles [once / on] [RADIUS] [LIMIT] / off / status\n");
        return;
    }
    start(&a);
}
static void attack_command(void){run_command(AW_FIGHT_CMD_ATTACK);}
static void loot_command(void){run_command(AW_FIGHT_CMD_LOOT);}
static void all_command(void){run_command(AW_FIGHT_CMD_ALL);}
static void heal_status(void){
    potions_t c;int i;edict_t *p=player();float max=aw_character.maximum[0];
    if(!heal.on){Con_Printf("dbg autoheal: off\n");return;}
    Con_Printf("dbg autoheal: on at %d %% (%s): the line %.0f of %.0f, health now %.0f; %d uses; last: %s\n",heal.percent,
               AW_FightHealHowWord(heal.how),max*(float)heal.percent/100.0f,max,p?p->v.health:0,heal.uses,
               heal.last[0]?heal.last:"none");
    if(!p)return;
    memset(&c,0,sizeof(c));
    if(AW_InventoryCarried(potion_row,&c)<0){Con_Printf("dbg autoheal: the potions held are not read now (memory)\n");return;}
    if(!c.n)Con_Printf("dbg autoheal: no Restore Health potion held\n");
    for(i=0;i<c.n;i++)Con_Printf("dbg autoheal: held: %s x %d (Restore Health %d for %d s, %.0f in all)\n",c.id[i],c.count[i],
                                 c.magnitude[i],c.duration[i]<1?1:c.duration[i],c.total[i]);
}
static void heal_command(void){
    char *argv[4],why[96];int argc=words(argv,4),percent=0,how=AW_HEAL_POTION,r;
    r=AW_FightHealArgs(argc,argv,&percent,&how,why,sizeof(why));
    if(r<0){Con_Printf("dbg autoheal: REFUSED: %s\nUsage: dbg autoheal <PERCENT> [potion / spell / any] / off / status\n",why);
            return;}
    if(r==AW_HEAL_CMD_STATUS){heal_status();return;}
    if(r==AW_HEAL_CMD_OFF){
        if(heal.busy)cast_end(player(),"stopped (off)");
        heal.on=0;heal.busy=0;arm();Con_Printf("dbg autoheal: off (%d uses)\n",heal.uses);return;
    }
    heal.on=1;heal.percent=percent;heal.how=how;heal.carried=0;heal.out_said=0;heal.tried=-100;
    heal.last_health=player()?player()->v.health:0;
    arm();
    Con_Printf("dbg autoheal: on: at or below %d %% of the maximum health, a %s\n",percent,how==AW_HEAL_POTION?
               "carried Restore Health potion":how==AW_HEAL_SPELL?"known Restore Health spell":
               "carried Restore Health potion, else a known Restore Health spell");
}
/* dbg autorest on / off / status (PLAYTHROUGH-HEALTH-CHECK-REST-77) */
static void autorest_status(void){
    edict_t *p=player();char body[120];
    if(!ar.on){Con_Printf("dbg autorest: off\n");return;}
    if(p)ar_body(p,body,sizeof(body));else Q_strcpy_bounded(body,"no game",sizeof(body));
    Con_Printf("dbg autorest: on: %s; the last fight's recovery: %s; %s; since it was turned on: %lu fight%s, %lu rest%s "
               "until healed asked, %lu healed, %lu without a rest; last: %s\n",AW_AutorestStateWord(ar.state),
               AW_AutorestRecoveryWord(AW_AutorestOutcome(ar.on,ar.state,ar.fighting,ar.end)),body,ar.fights,
               ar.fights==1?"":"s",ar.rests,ar.rests==1?"":"s",ar.healed,ar.refused,ar.last[0]?ar.last:"none");
}
static void autorest_command(void){
    char *argv[4],why[96];int argc=words(argv,4),r;edict_t *p;
    r=AW_AutorestArgs(argc,argv,why,sizeof(why));
    if(r<0){Con_Printf("dbg autorest: REFUSED: %s\nUsage: dbg autorest on / off / status\n",why);return;}
    if(r==AW_AUTOREST_CMD_STATUS){autorest_status();return;}
    if(r==AW_AUTOREST_CMD_OFF){
        Con_Printf("dbg autorest: off (%lu rest%s until healed asked, %lu healed)%s\n",ar.rests,ar.rests==1?"":"s",
                   ar.healed,AW_RestHealedBusy()?"; the rest under way ends as the window's own does":"");
        memset(&ar,0,sizeof(ar));arm();return;
    }
    if(ar.on){autorest_status();return;}
    memset(&ar,0,sizeof(ar));ar.on=1;ar.quiet_from=realtime;
    p=player();
    if(p && !AW_PlayerDead() && ar_fighting(p)){
        ar.state=AW_AUTOREST_FIGHT;ar.fights=ar.owe=1;ar.fighting=1;ar.end=AW_AUTOREST_END_OPEN;
    }
    arm();
    Con_Printf("dbg autorest: on: after each fight of the player's, a rest until healed by the rest window's own Until "
               "Healed (its refusals, its wilderness interruption and its level-up kept; enemies near: asked again once "
               "none is near, %.0f s at most); nothing restored by it%s\n",(double)AW_AUTOREST_WAIT,
               ar.state==AW_AUTOREST_FIGHT?"; a fight runs now: the rest follows its end":"");
}

/* ---- dbg ready, dbg readycombat, dbg readymagic (DBG-READY-STANCE-73) ---- */
/* the stance now, as a stance line says it, and the request going */
static void stance_status(const char *word){
    edict_t *p=player();char rid[64],lid[64],right[200],left[200],readied[220],magic[200];int now,state;
    if(!p){Con_Printf("%s: status: no game\n",word);return;}
    now=stance_now(p);state=(int)field(p,"aw_hand_state",0);
    hand_words(AW_SLOT_RIGHT,rid,sizeof(rid),right,sizeof(right));hand_words(AW_SLOT_LEFT,lid,sizeof(lid),left,sizeof(left));
    readied_words(now,readied,sizeof(readied));magic_words(magic,sizeof(magic));
    Con_Printf("%s: status: %s at %.1f s; readied: %s; right hand: %s; left hand: %s; magic selected: %s; hands %s, goal "
               "%s; stance lines %s%s%s\n",word,AW_StanceWord(now),realtime,readied,right,left,magic,AW_FightHandsWord(state),
               field(p,"aw_hand_goal",0)!=0?"up":"down",stance.lines?"on":"off",stance.on?"; asked: ":"",
               stance.on?AW_StanceWord(stance.want):"");
}
static void stance_command(int command,const char *word){
    char *argv[4],why[96];int argc=words(argv,4),want=AW_STANCE_NONE,r;edict_t *p;aw_stance_view_t v;
    r=AW_StanceArgs(command,argc,argv,&want,why,sizeof(why));
    if(r<0){
        Con_Printf("%s: REFUSED: %s\n",word,why);
        if(command==AW_STANCE_CMD_READY)Con_Printf("Usage: dbg ready weapon / fists / magic / none / status / log on|off\n");
        else Con_Printf("Usage: %s on / off / status\n",word);
        return;
    }
    if(r==AW_STANCE_ARG_STATUS){stance_status(word);return;}
    if(r==AW_STANCE_ARG_LOG_ON || r==AW_STANCE_ARG_LOG_OFF){
        stance.lines=r==AW_STANCE_ARG_LOG_ON;
        Con_Printf("%s: stance lines %s\n",word,stance.lines?"on: every change, whoever made it":
                   "off: the commands' and the fights' own changes only (dbg logs live on: every change)");
        return;
    }
    if(!(p=player())){Con_Printf("%s: REFUSED: start or load a game first\n",word);return;}
    stance.lines=1;                                          /* from the first stance command on: every change */
    stance_ask(want,word);
    /* the same stance again changes nothing and says so at once (a macro need not know where the hands are) */
    stance_view_now(p,&v);
    if(AW_StanceStep(&v,why,sizeof(why))==AW_STANCE_DONE){stance_end(AW_STANCE_DONE,NULL);return;}
    Con_Printf("%s: %s asked (%s now)%s\n",word,AW_StanceWord(want),AW_StanceWord(stance_now(p)),
               key_dest!=key_game?"; it goes once the game has the keys":"");
}
static void ready_command(void){stance_command(AW_STANCE_CMD_READY,"dbg ready");}
static void readycombat_command(void){stance_command(AW_STANCE_CMD_COMBAT,"dbg readycombat");}
static void readymagic_command(void){stance_command(AW_STANCE_CMD_MAGIC,"dbg readymagic");}

/* New Game and dbg restartgame end every run, autoheal and the stance request (debug state: a fresh start has none) */
static void fight_reset(int new_game){
    (void)new_game;
    fight_hold(0);
    memset(&fight,0,sizeof(fight));memset(&heal,0,sizeof(heal));
    memset(&stance,0,sizeof(stance));
    memset(&ar,0,sizeof(ar));   /* dbg autorest (PLAYTHROUGH-HEALTH-CHECK-REST-77): off again */
    AW_InspectAttackSwap(&button_owner,NULL);   /* its own name only: the gym lets go of the ring's */
    aw_fight_frame=NULL;
}
static unsigned long fight_digest(void){
    unsigned char s[7];
    s[0]=(unsigned char)fight.on;s[1]=(unsigned char)heal.on;s[2]=(unsigned char)heal.percent;s[3]=(unsigned char)heal.how;
    s[4]=(unsigned char)stance.on;s[5]=(unsigned char)stance.lines;s[6]=(unsigned char)ar.on;
    return AW_ResetHash(AW_RESET_SEED,s,sizeof(s));
}
void AW_FightInit(void){
    Cmd_AddCommand("aw_npcattack",attack_command);           /* dbg npcattack (DBG-NPC-ATTACK-LOOT-73) */
    Cmd_AddCommand("aw_npcloot",loot_command);               /* dbg npcloot */
    Cmd_AddCommand("aw_fightallhostiles",all_command);       /* dbg fightallhostiles (DBG-FIGHTALLHOSTILES-73) */
    Cmd_AddCommand("aw_autoheal",heal_command);              /* dbg autoheal (DBG-AUTOHEAL-73) */
    Cmd_AddCommand("aw_autorest",autorest_command);          /* dbg autorest (PLAYTHROUGH-HEALTH-CHECK-REST-77) */
    Cmd_AddCommand("aw_ready",ready_command);                /* dbg ready (DBG-READY-STANCE-73) */
    Cmd_AddCommand("aw_readycombat",readycombat_command);    /* dbg readycombat */
    Cmd_AddCommand("aw_readymagic",readymagic_command);      /* dbg readymagic */
    aw_hand_stance_note=stance_note;                         /* the stance lines (aw_hands.c) */
    AW_ResetRegister("automated fights and autoheal",fight_reset,fight_digest);
}
