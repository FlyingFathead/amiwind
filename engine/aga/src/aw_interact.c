/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_interact.c: dbg goto and dbg interact (DBG-INTERACT-ROUTES-73, DBGSCRIPT-GOTO-NPC-INTERACT-73), the engine's half
 * of aw_interact.h (its rules: aw_interact_rules.c). The commands aw_goto and aw_goto_use take the words, find the one
 * placed reference (id1/tp-ids.lut, as dbg tp id), and leave the rest to a frame function that runs from the move hook
 * (aw_debug.c walkto_move, every frame the client sends a move, a window over the game and the paused world included);
 * the hook's pointer is NULL while nothing runs, so off the frame costs that one test.
 * The stages: KEYS (the console closed, the scene in play; the target checked: in this scene, in the game now), WALK
 * (the player's own forward key and view turned to it, a straight line, judged each frame: arrived, stalled, too long),
 * TP (dbg tp id's teleport to that placement; its end awaited: AW_TpIdBusy), FACE (the view on its aim point a few
 * frames, so the frame's focus is computed from it), then for goto the end, for interact the focus checked and the use
 * key's own command (+aw_use), USED (what the use changed, AW_InteractChanges, until a window opens, another scene is
 * in play, the changes settle, or AW_IX_WATCH_SECONDS pass). A debug aid: no game state is written but what the
 * player's own keys write (and the teleport, said so in every line of a teleport-assisted run).
 * With the word path (DBG-PATHFIND-73) the walk follows the scene's path grids (aw_pathfind.h, aw_pathfind.c): the
 * route is planned at the KEYS stage, ROUTE walks its points one by one by the same keys (the view turned to each,
 * the strafe keys' move aside for a person or creature in the way, once round a blocked link), then the WALK stage
 * takes the last stretch straight to the target. No grid in the player's or the target's cell or room: no route,
 * named (auto: the teleport). Every done line ends with the route's kind: straight, grid (the points walked), teleport
 * or teleport fallback.
 * ORBIT (DBG-INTERACT-PLACE-POINT-CROUCH-74; interact, and goto ... auto, on an object the use key's focus can hold,
 * unless the word noorbit): when the face's focus is not the object after its aim points, the run goes round it as a
 * player does (aw_interact.h "the orbit"): on rings round its middle, a stand every AW_IX_ORBIT_STEP degrees, reached by
 * the strafe keys with the view held on it (turned and tilted, up as well as down) and the focus read on the way; at
 * each stand the crosshair over its box and a little round its middle (AW_InteractSweepPoint), standing and, where it
 * lies lower than the eye, crouched by the player's own sneak key (the use key's focus looks from the drawn eye, lower
 * while sneaking: aw_move.h AW_MoveEyeDrop). Every try is a line; where the focus is it, the FACE stage holds the view
 * there and uses it. The stance he had is put back at every end. */
#include <stdarg.h>
#include "quakedef.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_listbox.h"
#include "aw_world.h"
#include "aw_reset.h"
#include "aw_activate.h"
#include "aw_state.h"
#include "aw_hinged_door.h"
#include "aw_actor_clip.h"
#include "aw_exec.h"
#include "aw_security.h"      /* the focused door's reference: AW_SceneAimedLoadDoor, AW_HingedDoorAimed */
#include "aw_interact.h"
#include "aw_aimpoint.h"     /* the one aim point of the automated aims (AIM-LEVEL-WALK-CENTRE-MASS-74) */
#include "aw_pathfind.h"     /* the path grid route (DBG-PATHFIND-73) */
#include "aw_move.h"         /* the sneak stance and its drawn eye (DBG-INTERACT-PLACE-POINT-CROUCH-74) */
#include "aw_effects.h"      /* the player's active magic effects (DBG-INTERACT-NOTICE-READS-NOTHING-74) */
#include "aw_statswin.h"     /* the attribute and skill names an effect's words take */

int AW_SceneStarting(void);                                   /* aw_scene.c */
/* aw_ui.c: the count of notice lines shown so far and the newest one's text (DBG-INTERACT-NOTICE-READS-NOTHING-74) */
const char *AW_UINoticeLatest(unsigned long *count);
float AW_ActivateDistance(void);                              /* aw_inventory.c: the activation reach of a thing */
extern float (*aw_room_ray)(unsigned reference,const float *eye,const float *dir);   /* aw_placed.c */
int AW_CombatSlotState(edict_t *e,float *health);             /* aw_combat.c: 2 dead */
int AW_DialWindowActive(void);
int AW_WorldContains(const char *name,const float *local);   /* aw_world.c: inside the map's terrain */
int AW_TpIdBusy(unsigned long *runs);                         /* aw_tpplaces.c: dbg tp id has not arrived yet */
unsigned AW_PlacedAimReference(void);                         /* aw_inventory.c: the aimed placed row's reference */
float AW_PlacedRayRef(unsigned reference,const float *eye,const float *dir);   /* aw_inventory.c: a placed-list item */
int AW_PlacedBoxRef(unsigned reference,float centre[3],float axis[3][3]);      /* aw_inventory.c: the focus's own box */
const char *AW_PlacedAimName(void);                           /* aw_inventory.c: the aimed placed row's name */
int AW_DoorFocus(unsigned reference,int *level);              /* aw_hinged_door.c: bit 1 locked */
int AW_MwscriptSpeakerDisposition(const char *record,unsigned long reference,int fallback);   /* aw_mwhost.c */
int AW_PlacedFocusHolds(unsigned reference);                  /* aw_inventory.c: the use key's focus can hold it */
/* aw_scene.c: the focus as the use key would find it from another spot (the player put back) */
int AW_SceneFocusFrom(const float *origin,const float *angles,unsigned *reference,edict_t **actor);
extern int con_asked_reply;                                   /* console.c: printed with the debug text off too */
extern int (*aw_combat_input_locked)(void);   /* aw_intro.c, set by aw_combat.c: knocked down or out, or paralysed */
void (*aw_interact_frame)(usercmd_t *cmd);                    /* aw_debug.c walkto_move calls it; NULL: nothing runs */

static const char ids_path[]="tp-ids.lut";
#define IX_TALK_REACH 72      /* a person's or creature's use reach (aw_scene.c AW_NPCTarget) */
#define IX_TALK_STOP 48       /* the walk to a person or creature stops this close (eye to its box) */
#define IX_THING_STOP 56      /* ... to an object, at most (and within its use reach) */
#define IX_KEYS_WAIT 60.0     /* seconds the run waits for the game to get the keys */
#define IX_JOIN_WAIT 3.0      /* seconds a person or creature of this scene may take to join it (aw_actors.c) */
#define IX_TP_WAIT 120.0      /* seconds the teleport may take, its load included */
#define IX_SETTLE 0.5         /* seconds after the teleport before the target is looked at */
#define IX_FACE_FRAMES 3      /* frames the view rests on the aim point before the focus is read */
#define IX_FACE_SECONDS 0.25
#define IX_PICK_MAX 512       /* an id's placements looked through for the one in this scene */
#define IX_DOWN_WAIT 60.0     /* seconds the run waits for the player to get up (knocked down or out, or paralysed) */
enum {IX_OFF,IX_KEYS,IX_WALK,IX_TP,IX_FACE,IX_USED,IX_ROUTE,IX_ORBIT};
static const char *const stage_words[]={"off","waiting for the game","walking","teleporting","facing it","watching the use",
                                         "walking the path grid route","going round it for the use key's focus"};
/* the orbit's own steps: the strafe to a stand, the crosshair positions there, the sneak key's change of stance */
enum {ORB_NONE,ORB_MOVE,ORB_SWEEP,ORB_STANCE,ORB_DONE};
#define IX_STANCE_WAIT 1.5    /* seconds the sneak key may take to change the stance */
#define IX_STANCE_EASE 0.25   /* then the drawn eye's ease (view.c SNEAK_EASE, .2 s) */
#define IX_ORBIT_QUIET 0.5    /* seconds the strafe reads no focus after the face found it was not it there */
/* the way a run took, for its done line: straight (the walk), grid (the path grid route), none (a path run with no
 * route), the teleport asked for, or the teleport after the walk could not get there (auto) */
enum {IX_RK_STRAIGHT,IX_RK_GRID,IX_RK_NONE};
static const char *const kind_words[AW_TPI_KINDS]={"thing","person","creature","container","door","activator","light",
                                                  "item","levelled spawn point"};
static const char *const layer_words[4]={"base game","Tribunal","Bloodmoon","another master"};
static const char *const focus_words[AW_FOCUS_KINDS]={"nothing","a person or creature","an item, plant or object",
                                                       "a load door","a hinged door"};
static struct {
    int stage,use,how,kind,layer,being,teleported,run_held,measured,frames,locked,lock_level,disposition;
    long copy,copies;
    unsigned long reference,tp_runs;
    char id[AW_TP_ID],label[AW_TP_NAME],map[AW_TP_MAP];
    float point[3];                  /* the placement: the room's units, or the original's global units outdoors */
    int edict;                       /* a being's live edict number, 0 none yet */
    double started,stage_at,first_change,cell_at;
    double watched,watch_last;       /* the watch's game time since the use, the clock at its last frame */
    aw_ix_walk_t walk;
    float walked,last[3],aim[3],half,yaw,pitch;
    float lo[3],hi[3];               /* an object's measured box (ix.measured), upright round it */
    /* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74: that box as measured (its middle and half axes, aw_listbox.h AW_BoxAim),
     * what it was read from (IX_BOX_*), its half width on the level, and how far the aim point lies inside it */
    float box_centre[3],box_axis[3][3],box_half,inside;
    int box_from;
    int aim_try,backing;             /* the aim point tried (AW_InteractAimTry); stepping back (AW_IX_STAND_BACK) */
    aw_aimpoint_t aimed;             /* a being's aim point and its words (AIM-LEVEL-WALK-CENTRE-MASS-74) */
    long cell[2];int cell_known;
    aw_ix_seen_t before;unsigned bits;int used_frame;
    char notice[AW_IX_NOTICE_TEXT+1];  /* the first notice's text after the use (DBG-INTERACT-NOTICE-READS-NOTHING-74) */
    char effects[200];int fx_told;     /* the words of the magic effects new on the player since the use, how many */
    char scene[64];                  /* the scene the stage began in */
    char aim_scene[64];              /* an object's aim point is measured once a scene (its placement does not move) */
    int path,route,leg,legs,seams,points_walked,sidesteps,retries,retried,evade_side,avoiding;
    double evade_until,walk_began;
    /* ROUTE-POINT-REACH-CUTS-CORNER-74: the route point held (its leg + 1, 0 none) because the way on to the next one
     * was not in sight within the reach; the least distance to it so far and when it last came nearer */
    int hold_leg;float hold_best;double hold_at;
    char route_why[192];             /* why there is no route, or why the walk gave way to the teleport */
    /* DBG-TP-DOOR-REACH-MISMATCH-74: when the player went down (0 up) and how often in this run */
    double down_at;int downs;
    /* the orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74): its rings and stands (aw_interact.h), its step (ORB_*), the stand
     * walked to, the crosshair position, the stance asked for and the step after it, its middle and box, the degrees
     * gone round from the ring's start, positions tried; the sneak key held (aw_sneak_toggle 0) and the toggled sneak
     * before it, put back at the end; what it found or why it ended, for the done line */
    int noorbit;
    aw_ix_orbit_t orbit;
    int orb,orb_step,orb_k,orb_want,orb_after,orb_tries,orb_stuck,orb_crouched,sneak_held,sneak_was,sneak_used;
    float orb_mid[3],orb_lo[3],orb_hi[3],orb_theta,orb_last[2];
    double orb_began,orb_at,orb_settled,orb_quiet;
    char orb_found[96],orb_why[192];
} ix;

static edict_t *player(void){
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return NULL;
    return svs.clients[0].edict;
}
static const char *verb(void){return ix.use?"interact":"goto";}
static const char *run_kind(void){
    return ix.teleported?"teleport-assisted":ix.route==IX_RK_GRID?"waypoint-assisted":"full gameplay";
}
static const char *kind_word(int k){return k>=0 && k<AW_TPI_KINDS?kind_words[k]:kind_words[0];}
static const char *layer_word(int l){return l>=0 && l<4?layer_words[l]:layer_words[3];}
static const char *focus_word(int k){return k>=0 && k<AW_FOCUS_KINDS?focus_words[k]:"unknown";}
/* a line a script asked for: printed with the debug text off too (console.c, DEBUG-TEXT-STREAM-SWITCH-73) */
static void say(const char *fmt,...){
    char text[1280];va_list ap;
    va_start(ap,fmt);vsnprintf(text,sizeof(text),fmt,ap);va_end(ap);
    con_asked_reply++;Con_Printf("%s\n",text);con_asked_reply--;
}
/* a view as the debug HUD writes it (aw_hud.c: +Y north, yaw 0 east, the tilt P positive looking down): "W 270 P:19"
 * (aw_interact_rules.c AW_InteractViewWords, which the orbit's lines use too) */
static void view_words(const float *angles,char *out,int size){AW_InteractViewWords(angles[1],angles[0],out,size);}
/* where the player stands, as the debug HUD says it: map, Interior or Exterior, the cell, the points, the facing */
static void place_words(edict_t *p,char *out,int size){
    long cx=0,cy=0;char cell[64],view[24];const char *region=NULL;vec3_t g;int where;
    view_words(cl.viewangles,view,sizeof(view));
    where=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
    /* the word "map" passed apart: a format that starts "map %s" reads as a raw map command to the load checks
     * (tests/test_load_fallbacks.py), and this is a place, never a command */
    if(where==1 && AW_WorldToSource(sv.name,p->v.origin,g))
        Q_snprintf(out,size,"%s %s, Exterior, cell %ld,%ld (%s), local %ld %ld %ld, global %ld %ld %ld, facing %s","map",
                   sv.name,cx,cy,region?region:"region unknown",(long)p->v.origin[0],(long)p->v.origin[1],
                   (long)p->v.origin[2],(long)g[0],(long)g[1],(long)g[2],view);
    else
        Q_snprintf(out,size,"%s %s, Interior, cell \"%s\", local %ld %ld %ld, facing %s","map",sv.name,
                   where==2?cell:"unknown",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],view);
}
/* PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74 (aw_interact.h): the same words for the rest's end line and dbg events */
int AW_InteractPlaceWords(char *out,int size){
    edict_t *p=player();
    if(!out || size<1)return 0;
    if(!p){Q_snprintf(out,size,"no game");return 0;}
    place_words(p,out,size);
    return 1;
}
static void stop_run_key(void){if(ix.run_held){Cbuf_AddText("-speed\n");ix.run_held=0;}}
/* DBG-INTERACT-PLACE-POINT-CROUCH-74: the sneak key as the player presses it (cl_input.c IN_SneakDown): once to change
 * the stance (aw_sneak_toggle 1, the default), held down or let go (0) */
static void sneak_key(int down){
    ix.sneak_used=1;
    if(Cvar_VariableValue("aw_sneak_toggle"))Cbuf_AddText("+aw_sneak\n-aw_sneak\n");
    else if(down && !ix.sneak_held){Cbuf_AddText("+aw_sneak\n");ix.sneak_held=1;}
    else if(!down && ix.sneak_held){Cbuf_AddText("-aw_sneak\n");ix.sneak_held=0;}
}
/* at every end of a run whose orbit pressed the sneak key: the key let go, the toggled sneak as it was before */
static void stop_sneak_key(void){
    if(ix.sneak_held){Cbuf_AddText("-aw_sneak\n");ix.sneak_held=0;}
    if(ix.sneak_used && Cvar_VariableValue("aw_sneak_toggle") && AW_MoveSneakOn()!=ix.sneak_was)
        AW_MoveSneakSet(ix.sneak_was);
    ix.sneak_used=0;
}
/* the way the run took: straight, grid (its points walked), teleport or teleport fallback (and why) */
static void route_words(char *out,int size){
    if(ix.teleported && ix.how==AW_IX_TP)Q_snprintf(out,size,"teleport");
    else if(ix.teleported)Q_snprintf(out,size,"teleport fallback (%s%s)",ix.route==IX_RK_GRID?"after the grid route: ":"",
                                     ix.route_why[0]?ix.route_why:"the walk could not get there");
    else if(ix.route==IX_RK_NONE)Q_snprintf(out,size,"none");
    else if(ix.route==IX_RK_GRID)
        Q_snprintf(out,size,"grid, %d of %d points walked, %d seam%s, %d side step%s, %d time%s round",
                   ix.points_walked,ix.legs,ix.seams,ix.seams==1?"":"s",ix.sidesteps,ix.sidesteps==1?"":"s",
                   ix.retries,ix.retries==1?"":"s");
    else Q_snprintf(out,size,"straight%s%s%s",ix.path?" (":"",ix.path?ix.route_why[0]?ix.route_why:
                    "the target nearer than the path grid":"",ix.path?")":"");
    if(ix.path && ix.route!=IX_RK_GRID && ix.sidesteps)
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", %d side step%s",ix.sidesteps,ix.sidesteps==1?"":"s");
    /* the orbit round it (DBG-INTERACT-PLACE-POINT-CROUCH-74): where it found the focus, or how far it went */
    if(ix.orb && ix.orb_found[0])
        Q_snprintf(out+strlen(out),size-(int)strlen(out),", orbit: the focus at %s after %d crosshair position%s",
                   ix.orb_found,ix.orb_tries,ix.orb_tries==1?"":"s");
    else if(ix.orb && ix.orb_why[0])Q_snprintf(out+strlen(out),size-(int)strlen(out),", orbit: %s",ix.orb_why);
}
/* the end of a run: its one done line (OUTCOME "failed: REASON" or what it did), then nothing runs */
static void finish(const char *outcome,const char *detail){
    edict_t *p=player();char place[256],route[448];
    if(p)place_words(p,place,sizeof(place));else Q_snprintf(place,sizeof(place),"no game");
    stop_run_key();
    stop_sneak_key();
    route_words(route,sizeof(route));
    say("%s: done: %s: %s %s; at %s; %s; route %s",verb(),outcome,ix.label,detail,place,run_kind(),route);
    ix.stage=IX_OFF;aw_interact_frame=NULL;
    AW_PathfindFree();
}
static void fail(const char *reason,const char *fmt,...){
    char detail[640],outcome[64];va_list ap;
    va_start(ap,fmt);vsnprintf(detail,sizeof(detail),fmt,ap);va_end(ap);
    Q_snprintf(outcome,sizeof(outcome),"failed: %s",reason);
    finish(outcome,detail);
}
static void stage(int s){ix.stage=s;ix.stage_at=realtime;ix.frames=0;Q_snprintf(ix.scene,sizeof(ix.scene),"%s",sv.name);}

/* ---- the target ---- */
static const char *edict_id(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_source_id");
    return v && v->string?pr_strings+v->string:"";
}
static unsigned long edict_ref(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_ref");
    return v && v->_float>0?(unsigned long)v->_float:0;
}
/* a person or creature of the scene that is alive (aw_actorhealth.c: its fight, else its record) */
static int live_actor(edict_t *e){
    const char *c;
    if(e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))return 0;
    return !AW_ActorIsDead(e);
}
/* the placement in this scene's units: 1 when its scene is the one in play */
static int here(float *local){
    if(ix.map[0]){
        if(strcmp(ix.map,sv.name))return 0;
        VectorCopy(ix.point,local);return 1;
    }
    return AW_SourceToWorld(sv.name,ix.point,local) && AW_WorldContains(sv.name,local);
}
/* the being's live edict: the one with its reference, else the nearest with its id within 2048 units of its place */
static edict_t *being_now(const float *near){
    int i;edict_t *e,*best=NULL;float d,bd=0;vec3_t delta;unsigned long other=AW_InteractRefOther(ix.reference),r;
    if(ix.edict>0 && ix.edict<sv.num_edicts){
        e=EDICT_NUM(ix.edict);
        if(live_actor(e) && !Q_strcasecmp((char *)edict_id(e),ix.id))return e;
    }
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(!live_actor(e))continue;
        if((r=edict_ref(e))!=0 && (r==ix.reference || r==other)){ix.edict=i;return e;}
        if(Q_strcasecmp((char *)edict_id(e),ix.id))continue;
        VectorSubtract(e->v.origin,near,delta);delta[2]=0;d=DotProduct(delta,delta);
        if(d<2048.0f*2048.0f && (!best || d<bd)){best=e;bd=d;}
    }
    if(best)ix.edict=NUM_FOR_EDICT(best);
    return best;
}
/* where a ray meets the target's drawn shape: PLACED 0 its room's placement box (aw_room_ray, as dbg tp id), 1 the model
 * the placed list draws for it (LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: an item its room leaves to that list, as the
 * lighthouse's skill book, the box the use key's focus aims at, aw_inventory.c placed_target); -1 a miss */
static float target_ray(int placed,const float *eye,const float *dir){
    float d;
    if(!placed)return aw_room_ray((unsigned)ix.reference,eye,dir);
    if((d=AW_PlacedRayRef((unsigned)ix.reference,eye,dir))<0 && AW_InteractRefOther(ix.reference)!=ix.reference)
        d=AW_PlacedRayRef((unsigned)AW_InteractRefOther(ix.reference),eye,dir);
    return d;
}
/* an object measured by its drawn shape (target_ray, rays along the axes through POINT): its corners LO and HI */
static int measure_by(int placed,const float *point,float *lo,float *hi){
    static const int axes[3]={2,0,1};
    vec3_t eye,dir,at;float d;int a,k,s;
    VectorCopy(point,at);
    for(a=0;a<3;a++){
        k=axes[a];
        for(s=0;s<2;s++){
            VectorCopy(at,eye);dir[0]=dir[1]=dir[2]=0;
            eye[k]+=s?256:-256;dir[k]=s?-1.0f:1.0f;
            if((d=target_ray(placed,eye,dir))<0)return 0;
            if(s)hi[k]=eye[k]-d;else lo[k]=eye[k]+d;
        }
        if(hi[k]<lo[k])return 0;
        at[k]=(lo[k]+hi[k])*.5f;
    }
    return 1;
}
/* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, BAR-FLAP-MELDOR-NO-FOCUS-74: an object's box (ix.box_*, ix.lo, ix.hi), in
 * this order: the box the use key's focus itself tests (a named activator's, in a room as outdoors; an exterior
 * container's: aw_inventory.c AW_PlacedBoxRef), its room's placement box, the model the placed list draws for it. 0
 * none: it is aimed at its placed point. Before, nothing outdoors was measured (a stone, a signpost, a stump aimed at
 * its placed point), and a room's mover by the box its room grows round its hinge to hold every pose (chim_room.c), so
 * the bar's flap was aimed at its hinge while the focus meets only the flap's own board. A load door: its door bank
 * row's box, the one the use key tests for it (aw_scene.c AW_SceneLoadDoorBox, door_hit); before, its placed point, and
 * outside Andrano Ancestral Tomb the doorway held the walk 42 from that point (the reach less its margin is 40) while
 * the use key took the door 50 from it, so auto gave way to the teleport. */
enum {IX_BOX_NONE,IX_BOX_FOCUS,IX_BOX_ROOM,IX_BOX_PLACED,IX_BOX_DOOR,IX_BOX_KINDS};
static const char *const box_words[IX_BOX_KINDS]={"no box","the use key's own box","its room placement",
                                                  "its drawn model","its load door's use box"};
static int measure(const float *point){
    float lo[3],hi[3];unsigned long other=AW_InteractRefOther(ix.reference);
    ix.box_from=IX_BOX_NONE;
    if(!ix.reference)return 0;
    if(AW_PlacedBoxRef((unsigned)ix.reference,ix.box_centre,ix.box_axis) ||
       (other!=ix.reference && AW_PlacedBoxRef((unsigned)other,ix.box_centre,ix.box_axis)))ix.box_from=IX_BOX_FOCUS;
    else if(AW_SceneLoadDoorBox((unsigned)ix.reference,lo,hi) ||
            (other!=ix.reference && AW_SceneLoadDoorBox((unsigned)other,lo,hi)))ix.box_from=IX_BOX_DOOR;
    else if(ix.map[0] && aw_room_ray && measure_by(0,point,lo,hi))ix.box_from=IX_BOX_ROOM;
    else if(measure_by(1,point,lo,hi))ix.box_from=IX_BOX_PLACED;
    else return 0;
    if(ix.box_from!=IX_BOX_FOCUS)AW_BoxFromBounds(lo,hi,ix.box_centre,ix.box_axis);
    AW_BoxBounds(ix.box_centre,(const float (*)[3])ix.box_axis,ix.lo,ix.hi);   /* the aim tries' upright box */
    AW_BoxExtent((const float (*)[3])ix.box_axis,&ix.box_half,NULL);
    return 1;
}
/* the aim point on the box from the eye now (aw_listbox.h AW_BoxAim: its point nearest the eye, a small object's
 * middle): ix.aim; ix.half the level distance from it back to where the line from the eye enters the box (a small
 * object, aimed at its middle: its half width, as before), ix.inside that line's length inside the box */
static void box_aim(void){
    edict_t *p=player();float eye[3],seg[3],in,length,flat;
    if(!p)return;
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2]-AW_MoveEyeDrop(p);
    in=AW_BoxAim(eye,ix.box_centre,(const float (*)[3])ix.box_axis,ix.aim);
    VectorSubtract(ix.aim,ix.box_centre,seg);
    if(DotProduct(seg,seg)<1e-4f){ix.half=ix.box_half;ix.inside=0;return;}
    VectorSubtract(ix.aim,eye,seg);
    length=(float)sqrt(DotProduct(seg,seg));flat=(float)sqrt(seg[0]*seg[0]+seg[1]*seg[1]);
    ix.inside=length-in;
    ix.half=length>1e-3f?flat*ix.inside/length:0;
}
/* the aim point now (ix.aim, ix.half): a being's by the one aim rule of the automated aims (aw_aimpoint.c AW_AimPointOf,
 * AIM-LEVEL-WALK-CENTRE-MASS-74: a person's upper chest at three quarters of its drawn height, a creature's drawn body's
 * middle), its half width from its own box for a creature, else its box, else its model's; an object's box's point
 * nearest the eye (box_aim: a small object's middle), else its placed point; 0 when it is not in this scene now */
static int aim_now(void){
    float local[3];
    if(!here(local))return 0;
    if(ix.being){
        edict_t *e=being_now(local);float lo[3],hi[3];int index;
        if(!e)return 0;
        if(!AW_CreatureOwnBox(e,lo,hi)){
            VectorCopy(e->v.mins,lo);VectorCopy(e->v.maxs,hi);
            index=(int)e->v.modelindex;
            if(hi[2]-lo[2]<1 && index>0 && index<MAX_MODELS && sv.models[index]){
                VectorCopy(sv.models[index]->mins,lo);VectorCopy(sv.models[index]->maxs,hi);
            }
        }
        AW_AimPointOf(e,&ix.aimed);VectorCopy(ix.aimed.point,ix.aim);
        ix.half=hi[0]>hi[1]?hi[0]:hi[1];
        if(ix.half<1)ix.half=AW_PERSON_HALF_X;
        ix.measured=1;
        return 1;
    }
    if(!(ix.aim_scene[0] && !strcmp(ix.aim_scene,sv.name))){   /* its box measured once a scene */
        ix.half=0;ix.inside=0;
        if(!(ix.measured=measure(local)))VectorCopy(local,ix.aim);
        Q_snprintf(ix.aim_scene,sizeof(ix.aim_scene),"%s",sv.name);
    }
    /* the point nearest the eye as the player moves, until the face moves the crosshair over the box (aim tries) */
    if(ix.measured && !ix.aim_try)box_aim();
    return 1;
}
/* the eye the view is drawn from and the use key's focus looks from: lower while sneaking (aw_move.h AW_MoveEyeDrop) */
static void eye_of(edict_t *p,float *eye){VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2]-AW_MoveEyeDrop(p);}
static float use_reach(void){return ix.being?(float)IX_TALK_REACH:AW_ActivateDistance();}
/* DBG-TP-DOOR-REACH-MISMATCH-74: how far it is from EYE, the one measure of the walk, the face and their lines, and the
 * one dbg tp id gives (aw_tpplaces.c tpid_aim): a measured object's box where the line from the eye to its point nearest
 * the eye enters it (aw_listbox.h AW_BoxAim), whichever crosshair point the face is trying; else the aim point less its
 * half width (AW_TpReach). Before, the face measured to the crosshair point it tried last: a door 16 from the eye was
 * called 49 away, out of reach. */
static float reach_of(const float *eye){
    float nearest[3];
    if(!ix.being && ix.measured)return AW_BoxAim(eye,ix.box_centre,(const float (*)[3])ix.box_axis,nearest);
    return AW_TpReach(eye,ix.aim,ix.half);
}
/* the player knocked down or out, or paralysed (aw_combat.c input_locked): his controls locked, his eye near the floor
 * while down */
static int player_down(void){return aw_combat_input_locked && aw_combat_input_locked();}
static float stop_distance(void){
    float r;
    if(ix.being)return IX_TALK_STOP;
    r=AW_ActivateDistance()-16;
    return r>IX_THING_STOP?IX_THING_STOP:r<24?24:r;
}
/* what stands in the line from the eye to the aim point: NULL clear (a hit on the target itself, or within its own
 * box, is the target), else the words for it; *SHORT how far short of it */
static const char *line_blocker(edict_t *p,float *short_by){
    vec3_t eye,to;trace_t t;float dist,allow;edict_t *e;
    eye_of(p,eye);VectorCopy(ix.aim,to);
    t=SV_Move(eye,vec3_origin,vec3_origin,to,ix.being?MOVE_NORMAL:MOVE_NOMONSTERS,p);
    VectorSubtract(to,eye,to);dist=(float)sqrt(DotProduct(to,to));
    allow=ix.measured?(ix.inside>ix.half?ix.inside:ix.half)+6:12;   /* the aim lies that far inside its box */
    if(ix.being)allow=ix.half+4;
    if(t.fraction>=1 || (1-t.fraction)*dist<=allow)return NULL;
    e=t.ent;
    if(ix.being && e && ix.edict>0 && e==EDICT_NUM(ix.edict))return NULL;
    *short_by=(1-t.fraction)*dist;
    if(!e || e==sv.edicts)return "the map (a wall, a floor or a fixed shape)";
    if(e->v.netname && pr_strings[e->v.netname])return pr_strings+e->v.netname;
    return e->v.classname?pr_strings+e->v.classname:"an entity";
}
/* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74: whether the player may use it from where he stands (aw_interact.h
 * AW_InteractStand): the level distance from the eye to the aim point, its half width and its height over the eye */
static int stand_now(edict_t *p){
    float eye[3],x,y;
    eye_of(p,eye);x=ix.aim[0]-eye[0];y=ix.aim[1]-eye[1];
    return AW_InteractStand((float)sqrt(x*x+y*y),ix.half,ix.aim[2]-eye[2],use_reach(),stop_distance());
}
static void to_teleport(void);
/* no place on the player's level to use it from (AW_IX_STAND_OUT): named, or the teleport for auto */
static void no_stand(edict_t *p){
    float eye[3];long by;
    eye_of(p,eye);by=(long)(ix.aim[2]-eye[2]);
    stop_run_key();
    if(ix.how==AW_IX_AUTO){
        Q_snprintf(ix.route_why,sizeof(ix.route_why),"no place on the player's level is within its use reach");
        say("%s: its aim point is %ld %s the eye, no place on this level is within the use reach %ld of it; "
            "teleport-assisted",verb(),by<0?-by:by,by<0?"below":"above",(long)use_reach());
        to_teleport();return;
    }
    fail("out of reach","its aim point is %ld %s the eye: no place on this level is within the use reach %ld of it with "
         "the view tilted at most %d down or %d up",by<0?-by:by,by<0?"below":"above",(long)use_reach(),AW_IX_TILT_DOWN,
         AW_IX_TILT_UP);
}
/* what the player's box meets right ahead on the way to TO (the walk's stall) */
static const char *walk_blocker(edict_t *p,const float *to){
    vec3_t end,d;trace_t t;float len;edict_t *e;
    VectorSubtract(to,p->v.origin,d);d[2]=0;len=(float)sqrt(DotProduct(d,d));
    if(len<1)return "nothing (it is overhead or underfoot)";
    VectorCopy(p->v.origin,end);end[0]+=d[0]/len*24;end[1]+=d[1]/len*24;
    t=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);
    if(t.fraction>=1)return "nothing in the box's way (a step too high, a slope, or the controls held)";
    e=t.ent;
    if(!e || e==sv.edicts)return "the map (a wall or a fixed shape)";
    if(e->v.netname && pr_strings[e->v.netname])return pr_strings+e->v.netname;
    return e->v.classname?pr_strings+e->v.classname:"an entity";
}
static int game_has_keys(void){
    return key_dest==key_game && cls.signon==SIGNONS && !AW_SceneStarting() && !strcmp(AW_RemoteScreen(),"game");
}
static void set_view(edict_t *p,int tell_server){
    float eye[3],yaw=cl.viewangles[1],pitch;
    eye_of(p,eye);
    AW_InteractView(eye,ix.aim,&yaw,&pitch);
    ix.yaw=yaw;ix.pitch=pitch;
    V_StopPitchDrift();cl.viewangles[0]=pitch;cl.viewangles[1]=yaw;cl.viewangles[2]=0;
    if(tell_server){p->v.angles[0]=pitch;p->v.angles[1]=yaw;p->v.angles[2]=0;VectorCopy(p->v.angles,p->v.v_angle);p->v.fixangle=1;}
}

/* one look at what a use can change (aw_interact.h aw_ix_seen_t) */
static void look(aw_ix_seen_t *s){
    int carried=ix.kind==AW_TPI_ITEM || ix.kind==AW_TPI_LIGHT;
    s->screen=AW_InteractScreen(AW_RemoteScreen());
    s->scene=AW_InteractHash(sv.name);
    s->loading=AW_SceneStarting() || cls.signon!=SIGNONS;
    s->items=carried?(long)AW_StateGet(&aw_state,AW_ITEM,ix.id):-1;   /* the id's key is folded there (aw_state.c) */
    s->gone=carried && (AW_ObjectDisabled((unsigned)ix.reference) ||
                        AW_ObjectDisabled((unsigned)AW_InteractRefOther(ix.reference)));
    s->movers=AW_MoverMoved();
    s->door=ix.kind==AW_TPI_DOOR && aw_door_open && AW_HingedDoorRow((unsigned)ix.reference)>=0?
            aw_door_open((unsigned)ix.reference,-1):-1;
    /* DBG-INTERACT-NOTICE-READS-NOTHING-74: the notice lines shown so far (a script's MessageBox without buttons is a
     * fading notice, not a window: the Stone of Erlendr's gift) and the player's active magic effects (its cast) */
    (void)AW_UINoticeLatest(&s->notices);
    {aw_effect_info_t fx[AW_IX_FX];int i,n=AW_EffectsList(AW_ACTOR_PLAYER_REF,fx,AW_IX_FX);
     s->fx_count=n<0?0:n>AW_IX_FX?AW_IX_FX:n;
     for(i=0;i<s->fx_count;i++){
         /* info_of gives arg -1 for none; a worn item's, a script's or an always-active spell's (kind 1, 2) never
          * ends on the clock: -1 */
         s->fx[i].effect=(short)fx[i].effect;s->fx[i].arg=(short)fx[i].arg;
         s->fx[i].source=fx[i].source;s->fx[i].magnitude=fx[i].magnitude;s->fx[i].left=fx[i].kind?-1.f:fx[i].left;
     }}
}
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: the words of the player's magic effect FX for the done line ("Fortify Speed 10
 * for 180 s"): the effect record's name (the actor table's AMGE row) with the attribute or skill it names, by the
 * original's fixed flags of the effect (aw_effects.h AW_EffectFixedFlags), as the stats window names them */
static void effect_words(const aw_ix_fx_t *fx,char *out,int size){
    aw_mgef_t m;const char *arg=NULL;unsigned flags=AW_EffectFixedFlags(fx->effect);
    if(!AW_ActorMagicEffect(fx->effect,&m))m.name[0]=0;
    if(fx->arg>=0 && (flags&AW_EFFECT_FIXED_ATTRIBUTE))arg=AW_StatsAttributeName(fx->arg);
    else if(fx->arg>=0 && (flags&AW_EFFECT_FIXED_SKILL))arg=AW_StatsSkillName(fx->arg);
    AW_InteractEffectWords(fx->effect,m.name,arg,(flags&AW_EFFECT_FIXED_NO_MAGNITUDE)?0.f:fx->magnitude,fx->left,out,
                           size);
}

/* ---- the stages ---- */
static void to_face(edict_t *p,const char *how){
    char place[256],at[192];float eye[3];
    if(!aim_now()){
        if(ix.being)fail("missing reference","is not alive in its scene now (dead, disabled or not placed)");
        else fail("not reached","the scene in play is not its scene (%s)",ix.map[0]?ix.map:"outdoors");
        return;
    }
    if(ix.kind==AW_TPI_PERSON && ix.disposition<0)ix.disposition=AW_MwscriptSpeakerDisposition(ix.id,ix.reference,-1);
    ix.aim_try=0;ix.backing=0;
    set_view(p,1);
    eye_of(p,eye);
    place_words(p,place,sizeof(place));
    /* a being: the aim rule's words ("the person, 3/4 of its height: ...", "the creature, the middle of its drawn body,
     * ..."); an object: the box it was measured by, a load door's use box among them (IX_BOX_DOOR, the fifth kind, so
     * the index is bounded by IX_BOX_KINDS, never masked) */
    if(ix.being){strcpy(at,"the ");AW_AimPointWords(&ix.aimed,at+4,(int)sizeof(at)-4);}
    else Q_snprintf(at,sizeof(at),"its %s%s%s",!ix.measured?"placed point (no box of it in this scene: not the use "
                    "key's own box, a "
                    "load door's use box, a room placement or a drawn model)":ix.inside>0?
                    "box's point nearest the eye":"measured middle",!ix.measured?"":", the box: ",
                    !ix.measured?"":box_words[ix.box_from<IX_BOX_KINDS?ix.box_from:IX_BOX_NONE]);
    say("%s: reached %s %s: %s; %ld from the eye (use reach %ld), aimed at %s; %s",verb(),kind_word(ix.kind),
        ix.label,how,(long)reach_of(eye),(long)use_reach(),at,place);
    stage(IX_FACE);
}
static void to_teleport(void){
    char line[160];
    stop_run_key();
    if(strchr(ix.id,'"')){fail("not reached","has a quote in its id; the teleport cannot name it");return;}
    Q_snprintf(line,sizeof(line),"aw_tp_id \"%s\" %ld\n",ix.id,ix.copy);
    AW_TpIdBusy(&ix.tp_runs);   /* the count of dbg tp id runs now: its run is the next one */
    Cbuf_AddText(line);
    ix.teleported=1;
    stage(IX_TP);
}
static void start_walk(edict_t *p){
    char place[256];
    place_words(p,place,sizeof(place));
    AW_InteractWalkStart(&ix.walk,realtime);
    VectorCopy(p->v.origin,ix.last);ix.walked=0;ix.cell_known=0;ix.cell_at=0;ix.walk_began=realtime;
    if(ix.how==AW_IX_RUN){Cbuf_AddText("+speed\n");ix.run_held=1;}
    say("%s: walk%s to %s from %s",verb(),ix.how==AW_IX_RUN?" (running)":"",ix.label,place);
    stage(IX_WALK);
}

/* ---- the path run (DBG-PATHFIND-73) ---- */
/* the way walked so far and the cell it is in, twice a second: a line when the cell changes */
static void track(edict_t *p){
    float d[3];
    VectorSubtract(p->v.origin,ix.last,d);d[2]=0;ix.walked+=(float)sqrt(DotProduct(d,d));VectorCopy(p->v.origin,ix.last);
    if(realtime>=ix.cell_at){
        long cx=0,cy=0;char cell[64];const char *region=NULL;
        ix.cell_at=realtime+0.5;
        if(AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region)==1){
            if(ix.cell_known && (cx!=ix.cell[0] || cy!=ix.cell[1]))
                say("%s: cell %ld,%ld to %ld,%ld at local %ld %ld %ld",verb(),ix.cell[0],ix.cell[1],cx,cy,
                    (long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);
            ix.cell[0]=cx;ix.cell[1]=cy;ix.cell_known=1;
        }
    }
}
static void feet_of(edict_t *p,float *feet){VectorCopy(p->v.origin,feet);feet[2]+=p->v.mins[2];}
static float flat_to(edict_t *p,const float *to){
    float x=to[0]-p->v.origin[0],y=to[1]-p->v.origin[1];
    return (float)sqrt(x*x+y*y);
}
static void face_way(edict_t *p,const float *to){
    cl.viewangles[1]=(float)(Q_atan2(to[1]-p->v.origin[1],to[0]-p->v.origin[0])*180/M_PI);
    cl.viewangles[0]=0;cl.viewangles[2]=0;
}
static float walk_speed(void){return cl_forwardspeed.value*(ix.run_held?cl_movespeedkey.value:1);}
/* a stalled stretch of a path run, once: forward and to the open side for AW_PF_EVADE_SECONDS (OpenMW obstacle.cpp's
 * evasion, the side the player's box can move to, the right first); 0 when it already went round (then it is
 * blocked) or the run walks no path */
static int go_round(edict_t *p,const float *to,const char *what){
    int right,left;char place[256];
    if(!ix.path || ix.retried)return 0;
    right=AW_PathfindSideOpen(p,to,1);left=AW_PathfindSideOpen(p,to,-1);
    ix.evade_side=AW_RouteEvadeSide(right,left);
    ix.evade_until=realtime+AW_PF_EVADE_SECONDS;ix.retried=1;ix.retries++;
    place_words(p,place,sizeof(place));
    say("%s: no nearer for a second and a half, in the way: %s; once round it to the %s (right %s, left %s); at %s",
        verb(),what,ix.evade_side>0?"right":"left",right?"open":"shut",left?"open":"shut",place);
    return 1;
}
/* while going round: the forward and strafe keys, the view on the way; its end starts the stall's count again */
static int going_round(edict_t *p,const float *to,usercmd_t *cmd){
    float speed;
    if(!ix.evade_until)return 0;
    if(realtime>=ix.evade_until){ix.evade_until=0;ix.walk.judged=0;ix.walk.best_at=realtime;return 0;}
    face_way(p,to);
    speed=walk_speed();
    cmd->forwardmove=speed*.7071f;cmd->sidemove=speed*.7071f*(float)ix.evade_side;cmd->upmove=0;
    return 1;
}
/* aside for a person or creature in the way (OpenMW's look ahead, aw_pathfind_rules.c AW_RouteAvoid): the forward and
 * strafe moves turned, the speed kept; a line for each one passed */
static void steer(edict_t *p,const float *to,float goal_distance,usercmd_t *cmd){
    float move[2],speed=cmd->forwardmove;char who[64],place[256];int e;
    e=AW_PathfindAvoid(p,to,goal_distance,ix.being?ix.edict:0,move,who,sizeof(who));
    if(e<0){ix.avoiding=0;return;}
    if(e!=ix.avoiding){
        ix.avoiding=e;ix.sidesteps++;
        place_words(p,place,sizeof(place));
        say("%s: side step to the %s round %s in the way; at %s",verb(),move[0]<0?"left":"right",who,place);
    }
    cmd->forwardmove=speed*move[1];cmd->sidemove=speed*move[0];
}
/* KEYS of a path run: the route over the scene's path grids (aw_pathfind.c); none (no grid in the player's or the
 * target's cell or room) is a named failure, or the teleport for auto; straight when the target is nearer than the
 * grid (OpenMW's rule); the first point left out when the player already stands past it and the way to the second
 * is clear (the same) */
static void plan_route(edict_t *p){
    float feet[3],goal[3],global[3],*goal_global=NULL;aw_pf_plan_t plan;char about[192],first[48],last[48];int kind;
    const aw_pf_step_t *a,*b;
    feet_of(p,feet);
    if(!here(goal)){fail("missing reference","is not in this scene now");return;}
    if(ix.being){
        edict_t *e=being_now(goal);
        if(e){VectorCopy(e->v.origin,goal);goal[2]+=e->v.mins[2];}
    }
    if(!ix.map[0] && AW_WorldToSource(sv.name,goal,global))goal_global=global;
    kind=AW_PathfindPlan(feet,goal,goal_global,&plan,ix.route_why,sizeof(ix.route_why),about,sizeof(about));
    if(kind==AW_PF_ROUTE_NONE){
        stop_run_key();ix.route=IX_RK_NONE;
        if(ix.how==AW_IX_AUTO){say("%s: no route: %s; teleport-assisted",verb(),ix.route_why);to_teleport();return;}
        fail("no route","%s",ix.route_why);return;
    }
    if(kind==AW_PF_ROUTE_STRAIGHT){
        Q_snprintf(ix.route_why,sizeof(ix.route_why),"the target nearer than the path grid's points");
        say("%s: path: straight, the target is nearer than the path grid's points (%s)",verb(),about);return;
    }
    ix.route=IX_RK_GRID;ix.legs=plan.count;ix.seams=plan.seams;ix.leg=0;ix.points_walked=0;ix.hold_leg=0;
    a=AW_PathfindStep(0);b=AW_PathfindStep(1);
    if(a && b && AW_RoutePastFirst(feet,a->at,b->at) && AW_PathfindLineClear(p,b->at))ix.leg=1;
    AW_PathfindStepName(0,first,sizeof(first));AW_PathfindStepName(plan.count-1,last,sizeof(last));
    a=AW_PathfindStep(0);b=AW_PathfindStep(plan.count-1);
    say("%s: path: grid route, %d points over %s, %ld units of grid from %s (%ld from the player) to %s (%ld from the "
        "target)%s%s",verb(),plan.count,about,(long)plan.length,first,(long)flat_to(p,a->at),last,
        (long)sqrt((b->at[0]-goal[0])*(b->at[0]-goal[0])+(b->at[1]-goal[1])*(b->at[1]-goal[1])),
        ix.leg?"; the first point is behind the player and the second in sight: left out":"",
        plan.end_nearest?"":"; the grid point nearest the target is not reached from here: the route ends at the "
        "nearest one it reaches");
    stage(IX_ROUTE);
}
/* every point walked: the last stretch straight to the target, by the WALK stage */
static void last_leg(edict_t *p){
    char place[256];
    place_words(p,place,sizeof(place));
    say("%s: route walked, %d of %d points; straight to %s from %s",verb(),ix.points_walked,ix.legs,ix.label,place);
    AW_InteractWalkStart(&ix.walk,realtime);ix.retried=0;ix.evade_until=0;ix.avoiding=0;
    stage(IX_WALK);
}
/* ROUTE: the route's points one by one, each by the player's own forward key with the view turned to it, judged as the
 * walk is (reached within AW_RoutePointReach, stalled, too long): aside for the people in the way, once round a
 * stalled stretch, then blocked by name (auto: the teleport) */
static void route_frame(edict_t *p,usercmd_t *cmd){
    const aw_pf_step_t *s;float distance,reach;int verdict;char name[48],from[48],place[256];
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the route was stopped: %s",AW_PlayerDead()?"the player died":strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){fail("missing reference","left the scene or died during the walk");return;}
    track(p);
    if(!(s=AW_PathfindStep(ix.leg))){last_leg(p);return;}
    distance=flat_to(p,s->at);
    reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime);
    if(distance<=reach){
        /* ROUTE-POINT-REACH-CUTS-CORNER-74: within the reach, the point counts only when the way on is in sight;
         * otherwise on to the point itself (held: no nearer, then it counts as before) */
        const aw_pf_step_t *n=AW_PathfindStep(ix.leg+1);
        int fresh=ix.hold_leg!=ix.leg+1;
        if(fresh){ix.hold_leg=ix.leg+1;ix.hold_best=distance;ix.hold_at=realtime;}
        else{
            if(distance<ix.hold_best-AW_PF_PASSED)ix.hold_at=realtime;
            if(distance<ix.hold_best)ix.hold_best=distance;
        }
        if(!AW_RoutePointDone(distance,reach,!n || AW_PathfindLineClear(p,n->at),ix.hold_best,realtime-ix.hold_at)){
            if(fresh){
                AW_PathfindStepName(ix.leg,name,sizeof(name));
                place_words(p,place,sizeof(place));
                say("%s: point %d of %d (%s) %ld away, within reach, but the way on to the next point is not in sight "
                    "from here: on to the point itself; at %s",verb(),ix.leg+1,ix.legs,name,(long)distance,place);
            }
            face_way(p,s->at);
            cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;
            steer(p,s->at,flat_to(p,ix.aim),cmd);
            return;
        }
        AW_PathfindStepName(ix.leg,name,sizeof(name));
        say("%s: point %d of %d (%s%s) at local %ld %ld %ld",verb(),ix.leg+1,ix.legs,name,
            s->seam?", over the cell border":"",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);
        ix.leg++;ix.points_walked++;ix.retried=0;ix.evade_until=0;
        AW_InteractWalkStart(&ix.walk,realtime);
        if(!AW_PathfindStep(ix.leg))last_leg(p);
        return;
    }
    if(going_round(p,s->at,cmd))return;
    verdict=AW_InteractWalkJudge(&ix.walk,distance,reach,1,realtime);
    if(verdict!=AW_IX_GOING){
        const char *what=walk_blocker(p,s->at);
        if(verdict==AW_IX_STALLED && go_round(p,s->at,what))return;
        AW_PathfindStepName(ix.leg,name,sizeof(name));
        if(ix.leg)AW_PathfindStepName(ix.leg-1,from,sizeof(from));else Q_snprintf(from,sizeof(from),"the player's place");
        stop_run_key();
        place_words(p,place,sizeof(place));
        say("%s: route stopped %ld from point %d of %d (%s) after %ld units in %ld s: %s, in the way: %s; at %s",verb(),
            (long)distance,ix.leg+1,ix.legs,name,(long)ix.walked,(long)(realtime-ix.walk_began),
            verdict==AW_IX_TOO_LONG?"too long":"no nearer after going round once",what,place);
        if(ix.how==AW_IX_AUTO){
            Q_snprintf(ix.route_why,sizeof(ix.route_why),"the link from %s to %s was blocked by %s",from,name,what);
            say("%s: teleport-assisted from here",verb());to_teleport();return;
        }
        if(verdict==AW_IX_TOO_LONG)fail("not reached","point %d of %d (%s) still %ld away after %ld s",ix.leg+1,ix.legs,
                                       name,(long)distance,(long)AW_IX_WALK_SECONDS);
        else fail("blocked","the link from %s to %s is blocked, %ld short of it, in the way: %s",from,name,
                  (long)distance,what);
        return;
    }
    face_way(p,s->at);
    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;
    steer(p,s->at,flat_to(p,ix.aim),cmd);
}
/* KEYS: the game has the keys and the scene is in play; then the target is checked and the way chosen */
static void keys_frame(edict_t *p){
    float local[3],short_by=0;int is_here,stand;
    if(!game_has_keys()){
        if(realtime>ix.stage_at+IX_KEYS_WAIT)fail("interrupted","the game never got the keys (the console or a window "
                                                 "stayed open %ld s)",(long)IX_KEYS_WAIT);
        return;
    }
    is_here=here(local);
    if(is_here && ix.being && !being_now(local)){
        if(realtime<ix.stage_at+IX_JOIN_WAIT)return;   /* the scene's actors join after its load, a few a tick */
        fail("missing reference","is not alive in this scene now (dead, disabled or not placed)");return;
    }
    if(is_here && !ix.being && (AW_ObjectDisabled((unsigned)ix.reference) ||
                                AW_ObjectDisabled((unsigned)AW_InteractRefOther(ix.reference)))){
        fail("missing reference","is taken or disabled now");return;
    }
    if(ix.how==AW_IX_TP){to_teleport();return;}
    if(!is_here){
        if(ix.how==AW_IX_AUTO){say("%s: %s is not in the scene in play (%s); teleport-assisted",verb(),ix.label,sv.name);
                               Q_snprintf(ix.route_why,sizeof(ix.route_why),"not in the scene in play");
                               to_teleport();return;}
        fail("not reached","is in another scene (%s), the player in %s; a walk does not go through doors (tp or auto "
             "teleports)",ix.map[0]?ix.map:"outdoors, another map",sv.name);
        return;
    }
    if(!aim_now()){fail("missing reference","is not in this scene now");return;}
    /* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74: already in reach with a clear line and the view within its tilt: no walk
     * (the walk went on to the target's own place: onto a bench to the book under it, over the bar's flap); no place
     * on this level: named (a path run first walks its route: the grid may climb to it) */
    stand=stand_now(p);
    if(stand==AW_IX_STAND_OK && !line_blocker(p,&short_by)){to_face(p,"(in reach where the player stands: no walk)");return;}
    if(stand==AW_IX_STAND_OUT && !ix.path){no_stand(p);return;}
    start_walk(p);
    if(ix.path)plan_route(p);
}
/* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74, AW_IX_STAND_BACK: the view to it tilts past its limit from here (over it, or
 * right under it): the player's own back key, the view turned to it and level, until the place is good (walk_frame);
 * no gain for a second and a half (a wall behind) or too long: blocked, named (auto: the teleport) */
static void step_back(edict_t *p,const float *eye,usercmd_t *cmd){
    float x=ix.aim[0]-eye[0],y=ix.aim[1]-eye[1],flat=(float)sqrt(x*x+y*y),behind[3];int verdict;long by;
    const char *what;char place[256];
    by=(long)(ix.aim[2]-eye[2]);
    if(ix.backing!=1){
        ix.backing=1;AW_InteractWalkStart(&ix.walk,realtime);
        place_words(p,place,sizeof(place));
        say("%s: a step back from %s: from here the view to it tilts past %d down or %d up (%ld from it on the level, its "
            "aim point %ld %s the eye); at %s",verb(),ix.label,AW_IX_TILT_DOWN,AW_IX_TILT_UP,(long)flat,by<0?-by:by,
            by<0?"below":"above",place);
    }
    verdict=AW_InteractWalkJudge(&ix.walk,-flat,-1e30f,1,realtime);   /* the gain: further from it on the level */
    if(verdict!=AW_IX_GOING){
        behind[0]=2*p->v.origin[0]-ix.aim[0];behind[1]=2*p->v.origin[1]-ix.aim[1];behind[2]=p->v.origin[2];
        what=walk_blocker(p,behind);
        stop_run_key();
        place_words(p,place,sizeof(place));
        say("%s: step back stopped %ld from %s on the level after %ld s: %s, in the way: %s; at %s",verb(),(long)flat,
            ix.label,(long)(realtime-ix.walk.started),verdict==AW_IX_TOO_LONG?"too long":"no further for a second and a "
            "half",what,place);
        if(ix.how==AW_IX_AUTO){
            Q_snprintf(ix.route_why,sizeof(ix.route_why),"no room to step back from it, in the way: %s",what);
            say("%s: teleport-assisted from here",verb());to_teleport();return;
        }
        fail("blocked","no room to step back from it to a view within the tilt, %ld from it on the level, in the way: %s",
             (long)flat,what);
        return;
    }
    cl.viewangles[1]=(float)(Q_atan2(y,x)*180/M_PI);
    cl.viewangles[0]=0;cl.viewangles[2]=0;
    cmd->forwardmove=-walk_speed();cmd->sidemove=0;cmd->upmove=0;
}
/* WALK: the forward key held and the view turned to it, judged each frame */
static void walk_frame(edict_t *p,usercmd_t *cmd){
    float eye[3],distance,short_by=0;int verdict,stand;const char *blocker;char place[256];
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the walk was stopped: %s",AW_PlayerDead()?"the player died":strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){fail("missing reference","left the scene or died during the walk");return;}
    track(p);
    if(going_round(p,ix.aim,cmd))return;
    eye_of(p,eye);
    distance=reach_of(eye);
    blocker=line_blocker(p,&short_by);
    /* INTERACT-ROUTE-WALKS-ONTO-LOW-TARGET-74: there when the place is good (aw_interact.h AW_InteractStand: within the
     * reach, the stop on the level, the view's tilt), never by the eye's distance alone: for a low target that was met
     * only standing on it. Too steep: a step back; no place on this level: named. */
    stand=stand_now(p);
    if(stand==AW_IX_STAND_OUT){no_stand(p);return;}
    if(stand==AW_IX_STAND_BACK){step_back(p,eye,cmd);return;}
    if(ix.backing==1){ix.backing=2;AW_InteractWalkStart(&ix.walk,realtime);}   /* stepped back: judged afresh */
    if(stand==AW_IX_STAND_OK && (!blocker || ix.backing))verdict=AW_IX_ARRIVED;   /* stepped back: the face decides */
    else verdict=AW_InteractWalkJudge(&ix.walk,distance,-1,blocker==NULL,realtime);
    /* stopped against something (a counter, a table) but within the use reach with a clear line: there */
    if(verdict==AW_IX_STALLED && !blocker && distance<=use_reach()-AW_IX_REACH_MARGIN)verdict=AW_IX_ARRIVED;
    if(verdict==AW_IX_ARRIVED){
        char how[96];
        stop_run_key();
        Q_snprintf(how,sizeof(how),"(walked %ld units in %ld s%s)",(long)ix.walked,(long)(realtime-ix.walk_began),
                   ix.backing?", after a step back":"");
        to_face(p,how);
        return;
    }
    if(verdict!=AW_IX_GOING){
        const char *what=walk_blocker(p,ix.aim);
        if(verdict==AW_IX_STALLED && go_round(p,ix.aim,what))return;   /* a path run: once round it first */
        stop_run_key();
        place_words(p,place,sizeof(place));
        say("%s: walk stopped %ld from %s after %ld units in %ld s: %s, in the way: %s; at %s",verb(),(long)distance,
            ix.label,(long)ix.walked,(long)(realtime-ix.walk_began),verdict==AW_IX_TOO_LONG?"too long":
            "no nearer for a second and a half",what,place);
        if(ix.how==AW_IX_AUTO){
            say("%s: teleport-assisted from here",verb());
            Q_snprintf(ix.route_why,sizeof(ix.route_why),"the walk stopped %ld from it, in the way: %s",(long)distance,what);
            to_teleport();return;
        }
        if(verdict==AW_IX_TOO_LONG)fail("not reached","%ld from it after %ld s of walking",(long)distance,
                                       (long)AW_IX_WALK_SECONDS);
        else fail("blocked","the straight walk stopped %ld from it, in the way: %s",(long)distance,what);
        return;
    }
    /* the player's own forward key (and Shift for run, +speed), the view turned to it, level */
    cl.viewangles[1]=(float)(Q_atan2(ix.aim[1]-p->v.origin[1],ix.aim[0]-p->v.origin[0])*180/M_PI);
    cl.viewangles[0]=0;cl.viewangles[2]=0;
    cmd->forwardmove=cl_forwardspeed.value*(ix.run_held?cl_movespeedkey.value:1);cmd->sidemove=0;cmd->upmove=0;
    if(ix.path)steer(p,ix.aim,distance,cmd);   /* a path run: aside for a person or creature in the way */
}
/* TP: dbg tp id runs (the command is in the buffer), its arrival awaited */
static void tp_frame(edict_t *p){
    float local[3];unsigned long runs=0;int busy=AW_TpIdBusy(&runs);
    if(runs==ix.tp_runs || busy || AW_SceneStarting() || cls.signon!=SIGNONS){   /* not run yet, or not arrived */
        if(realtime>ix.stage_at+IX_TP_WAIT)fail("not reached","the teleport did not end in %ld s",(long)IX_TP_WAIT);
        else ix.frames=0;
        return;
    }
    if(!ix.frames++){ix.first_change=realtime;return;}   /* settle from the first quiet frame */
    if(realtime<ix.first_change+IX_SETTLE)return;
    if(!here(local)){fail("not reached","the teleport ended in %s, not in its scene",sv.name);return;}
    if(ix.being && !being_now(local)){
        if(realtime<ix.first_change+IX_SETTLE+IX_JOIN_WAIT)return;
        fail("missing reference","is not alive in its scene now (dead, disabled or not placed)");return;
    }
    to_face(p,"(dbg tp id's teleport)");
}
/* the aim points the face tried over its box, and the orbit's end, for a failure's words ("" when only the middle) */
static const char *tried_words(void){
    static char text[256];
    text[0]=0;
    if(ix.aim_try)Q_snprintf(text,sizeof(text),"; %d aim points over its box tried",ix.aim_try+1);
    if(ix.orb && ix.orb_why[0])Q_snprintf(text+strlen(text),(int)(sizeof(text)-strlen(text)),"; the orbit: %s",ix.orb_why);
    return text;
}

/* ---- the orbit (DBG-INTERACT-PLACE-POINT-CROUCH-74, aw_interact.h) ---- */
/* an object the run goes round when the face's focus is not it: interact's, and goto ... auto's, unless noorbit; one
 * the use key's focus can hold here (aw_inventory.c AW_PlacedFocusHolds: not taken, hidden or an actor's own) */
static int orbit_wanted(void){
    unsigned long other=AW_InteractRefOther(ix.reference);
    if(ix.being || ix.kind==AW_TPI_DOOR || ix.noorbit || !(ix.use || ix.how==AW_IX_AUTO) || !ix.reference)return 0;
    return AW_PlacedFocusHolds((unsigned)ix.reference) || (other!=ix.reference && AW_PlacedFocusHolds((unsigned)other));
}
static int is_it(unsigned aimed){return aimed && (aimed==ix.reference || aimed==AW_InteractRefOther(ix.reference));}
/* the use key's focus now: 1 when it is the object; else WORDS say what it is and what the line to the aim point meets */
static int focus_now(edict_t *p,char *words,int size){
    int focus=AW_SceneFocusKind();const char *name,*blocker;float short_by=0;
    if(focus==AW_FOCUS_THING && is_it(AW_PlacedAimReference())){Q_snprintf(words,size,"it");return 1;}
    name=AW_SceneTargetName();
    if((!name || !*name) && focus==AW_FOCUS_THING)name=AW_PlacedAimName();
    Q_snprintf(words,size,"%s%s%s%s",focus_word(focus),name && *name?" (":"",name && *name?name:"",name && *name?")":"");
    if((blocker=line_blocker(p,&short_by))!=NULL)
        Q_snprintf(words+strlen(words),size-(int)strlen(words),", the line meets %s %ld short of it",blocker,
                   (long)short_by);
    return 0;
}
/* one try of the orbit, as its line says it (aw_interact.h AW_InteractTryWords): POSITION the crosshair's (-1 while
 * strafing), FOCUS what the focus was */
static void try_say(int position,const char *focus,aw_ix_try_t *t){
    char words[640];
    t->stand=ix.orbit.stands+(ix.orb==ORB_MOVE);   /* while strafing: the stand walked to */
    t->ring=ix.orbit.ring+1;t->step=ix.orb_step;t->radius=ix.orbit.radius[ix.orbit.ring];
    t->crouched=AW_MoveSneaking();t->position=position;t->yaw=cl.viewangles[1];t->pitch=cl.viewangles[0];t->focus=focus;
    AW_InteractTryWords(t,words,sizeof(words));
    say("%s: %s",verb(),words);
}
/* the focus is it here: the face holds the view and uses it (or finds it is not, and the orbit goes on: orbit_on) */
static void orbit_found(int position){
    aw_ix_try_t t;
    try_say(position,"it",&t);
    Q_snprintf(ix.orb_found,sizeof(ix.orb_found),"stand %d of ring %d, %s, %s",t.stand,t.ring,
               t.crouched?"crouched":"standing",position<0?"strafing round it":AW_InteractSweepName(position));
    stage(IX_FACE);
}
/* the orbit ended without the focus: WHY (NULL every stand tried); the face looks once more from here, then fails with
 * its words and these */
static void orbit_done(const char *why){
    int rings=ix.orbit.ring+1;
    Q_snprintf(ix.orb_why,sizeof(ix.orb_why),"%d stand%s on %d ring%s, %d crosshair position%s, %s, none with the focus "
               "on it%s%s",ix.orbit.stands,ix.orbit.stands==1?"":"s",rings,rings==1?"":"s",ix.orb_tries,
               ix.orb_tries==1?"":"s",ix.orb_crouched?"standing and crouched":"standing",why?" (":"",why?why:"");
    if(why)Q_snprintf(ix.orb_why+strlen(ix.orb_why),(int)(sizeof(ix.orb_why)-strlen(ix.orb_why)),")");
    ix.orb=ORB_DONE;ix.orb_found[0]=0;
    VectorCopy(ix.orb_mid,ix.aim);
    stage(IX_FACE);
}
/* the next stand to strafe to: on this ring, else the next ring (from where he stands), else the orbit is done */
static void orbit_next(edict_t *p){
    float from[2];
    while(!AW_InteractOrbitNext(&ix.orbit,&ix.orb_step)){
        from[0]=p->v.origin[0];from[1]=p->v.origin[1];
        if(!AW_InteractOrbitNextRing(&ix.orbit,from)){orbit_done(NULL);return;}
        ix.orb_theta=0;
        say("%s: orbit ring %d of %d, %ld from its middle",verb(),ix.orbit.ring+1,ix.orbit.rings,
            (long)ix.orbit.radius[ix.orbit.ring]);
    }
    ix.orb=ORB_MOVE;ix.frames=0;ix.orb_quiet=0;
    AW_InteractWalkStart(&ix.walk,realtime);
}
/* the crosshair position ix.orb_k from the eye now (aw_interact.h AW_InteractSweepPoint), held a few frames */
static void sweep_aim(edict_t *p){
    float eye[3];
    eye_of(p,eye);
    if(!AW_InteractSweepPoint(ix.orb_lo,ix.orb_hi,eye,ix.orb_k,ix.aim))VectorCopy(ix.orb_mid,ix.aim);
    ix.frames=0;ix.orb_at=realtime;
}
static void sweep_start(edict_t *p){ix.orb=ORB_SWEEP;ix.orb_k=0;sweep_aim(p);}
/* the sneak key for the stance WANT (1 crouched), then AFTER (ORB_SWEEP the positions again, ORB_MOVE the next stand) */
static void stance(int want,int after){
    ix.orb=ORB_STANCE;ix.orb_want=want;ix.orb_after=after;ix.orb_at=realtime;ix.orb_settled=0;
    if(AW_MoveSneaking()!=want && !ix.orb_stuck)sneak_key(want);
}
static void stance_frame(edict_t *p){
    if(AW_MoveSneaking()==ix.orb_want || ix.orb_stuck){
        if(!ix.orb_settled)ix.orb_settled=realtime;
        if(realtime<ix.orb_settled+IX_STANCE_EASE)return;   /* the drawn eye eases down or up */
    }else if(realtime<ix.orb_at+IX_STANCE_WAIT)return;
    else{
        ix.orb_stuck=1;
        say("%s: orbit: the sneak key did not change the stance in %.1f s (sneaking now: %s); the orbit goes on as it "
            "stands",verb(),IX_STANCE_WAIT,AW_MoveSneaking()?"yes":"no");
    }
    if(ix.orb_after==ORB_SWEEP){ix.orb_crouched|=AW_MoveSneaking();sweep_start(p);}
    else orbit_next(p);
}
/* the next crosshair position; after the last: crouched where it lies lower than the standing eye, then up again for
 * the strafe to the next stand */
static void sweep_next(edict_t *p){
    float eye_z=p->v.origin[2]+p->v.view_ofs[2];
    if(++ix.orb_k<AW_IX_SWEEP){sweep_aim(p);return;}
    if(!ix.orb_stuck && !AW_MoveSneaking() && AW_InteractCrouchHelps(ix.orb_mid[2],eye_z)){stance(1,ORB_SWEEP);return;}
    if(!ix.orb_stuck && AW_MoveSneaking()){stance(0,ORB_MOVE);return;}
    orbit_next(p);
}
static void sweep_frame(edict_t *p){
    char focus[384];aw_ix_try_t t;
    set_view(p,0);
    if(++ix.frames<IX_FACE_FRAMES || realtime<ix.orb_at+IX_FACE_SECONDS)return;
    ix.orb_tries++;
    if(focus_now(p,focus,sizeof(focus))){orbit_found(ix.orb_k);return;}
    try_say(ix.orb_k,focus,&t);
    sweep_next(p);
}
/* "where the ring starts" or "30 degrees to the left of where the ring starts" */
static void round_words(int step,char *out,int size){
    if(!step)Q_snprintf(out,size,"where the ring starts");
    else Q_snprintf(out,size,"%d degrees to the %s of where the ring starts",(step<0?-step:step)*AW_IX_ORBIT_STEP,
                    step<0?"left":"right");
}
/* ORBIT: the strafe to the stand (the view held on its middle, the focus read on the way), the positions there, the
 * stance; it ends when the focus is it (the face uses it), every stand was tried, or AW_IX_ORBIT_SECONDS passed */
static void orbit_frame(edict_t *p,usercmd_t *cmd){
    float pos[2],facing[2],fwd=0,side=0,left,remaining,speed,to[3];int verdict;char focus[384],place[256],round[64];
    if(!game_has_keys() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){
        fail("interrupted","the orbit was stopped: %s",AW_PlayerDead()?"the player died":strcmp(sv.name,ix.scene)?
             "the scene changed":"a window or the console opened");
        return;
    }
    if(!aim_now()){fail("missing reference","left the scene during the orbit");return;}
    pos[0]=p->v.origin[0];pos[1]=p->v.origin[1];
    ix.orb_theta+=AW_InteractTurned(ix.orb_mid,ix.orb_last,pos);ix.orb_last[0]=pos[0];ix.orb_last[1]=pos[1];
    if(realtime>ix.orb_began+AW_IX_ORBIT_SECONDS){orbit_done("its time ran out");return;}
    if(ix.orb==ORB_STANCE){stance_frame(p);return;}
    if(ix.orb==ORB_SWEEP){sweep_frame(p);return;}
    left=(float)(ix.orb_step*AW_IX_ORBIT_STEP)-ix.orb_theta;
    facing[0]=ix.orb_mid[0]-pos[0];facing[1]=ix.orb_mid[1]-pos[1];
    remaining=AW_InteractOrbitKeys(ix.orb_mid,ix.orbit.radius[ix.orbit.ring],pos,facing,left,&fwd,&side);
    verdict=AW_InteractWalkJudge(&ix.walk,remaining,AW_IX_ORBIT_REACHED,1,realtime);
    if(verdict!=AW_IX_GOING){
        AW_InteractOrbitMoved(&ix.orbit,verdict==AW_IX_ARRIVED);
        round_words(ix.orb_step,round,sizeof(round));
        place_words(p,place,sizeof(place));
        if(verdict==AW_IX_ARRIVED){
            say("%s: orbit stand %d of ring %d (%s, %ld from its middle) reached, at %s",verb(),ix.orbit.stands,
                ix.orbit.ring+1,round,(long)ix.orbit.radius[ix.orbit.ring],place);
            sweep_start(p);return;
        }
        AW_InteractOrbitStandAt(&ix.orbit,ix.orb_step,to);to[2]=p->v.origin[2];
        say("%s: orbit: the strafe to the stand %s of ring %d stopped %ld short of it after %ld s: %s, in the way: %s; that "
            "way round is given up; at %s",verb(),round,ix.orbit.ring+1,(long)remaining,(long)(realtime-ix.walk.started),
            verdict==AW_IX_TOO_LONG?"too long":"no nearer for a second and a half",walk_blocker(p,to),place);
        orbit_next(p);return;
    }
    /* the view held on its middle; the focus as it goes round: on it, the face holds the view there and uses it */
    VectorCopy(ix.orb_mid,ix.aim);set_view(p,0);
    if(++ix.frames>=IX_FACE_FRAMES && realtime>=ix.orb_quiet && focus_now(p,focus,sizeof(focus))){
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;orbit_found(-1);return;
    }
    /* the player's own forward and strafe keys */
    speed=walk_speed();
    cmd->forwardmove=fwd*speed;cmd->sidemove=side*speed;cmd->upmove=0;
}
/* the orbit begins where the face stands (FOCUS, NAME: its focus there): the rings in the use band on this level, the
 * first side by the focus from its two first stands (or the line from their eyes to its middle), standing first.
 * 0 when it cannot (ix.orb_why says why) */
static int orbit_begin(edict_t *p,int focus,const char *name){
    float eye[3],e[3],stand[3],angles[3],least,most,half,flat,x,y,nearest,shorts[2],radius[AW_IX_ORBIT_RINGS],from[2],
          d[3];
    int s,rings,side;unsigned r;trace_t t;char rings_words[64];
    ix.orb=ORB_DONE;ix.orb_found[0]=0;ix.orb_tries=0;ix.orb_crouched=0;ix.orb_stuck=0;ix.sneak_was=AW_MoveSneakOn();
    if(ix.measured){
        VectorCopy(ix.box_centre,ix.orb_mid);VectorCopy(ix.lo,ix.orb_lo);VectorCopy(ix.hi,ix.orb_hi);
        ix.aim_try=AW_IX_AIM_TRIES-1;
    }else{VectorCopy(ix.aim,ix.orb_mid);VectorCopy(ix.aim,ix.orb_lo);VectorCopy(ix.aim,ix.orb_hi);}
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];          /* the standing eye */
    x=ix.orb_mid[0]-p->v.origin[0];y=ix.orb_mid[1]-p->v.origin[1];flat=(float)sqrt(x*x+y*y);
    half=ix.measured?ix.box_half:0;
    nearest=(p->v.maxs[0]>8?p->v.maxs[0]:16)+half+2;               /* the player's box beside its box */
    if(!AW_InteractStandBand(half,ix.orb_mid[2]-eye[2],use_reach(),stop_distance(),&least,&most)){
        Q_snprintf(ix.orb_why,sizeof(ix.orb_why),"it could not begin: no place on this level is within its use reach");
        return 0;
    }
    if(!(rings=AW_InteractOrbitRings(flat,least,most,nearest,radius))){
        Q_snprintf(ix.orb_why,sizeof(ix.orb_why),"it could not begin: on this level its use reach ends %ld from its middle, "
                   "nearer than the player's box beside it allows (%ld)",(long)most,(long)nearest);
        return 0;
    }
    from[0]=p->v.origin[0];from[1]=p->v.origin[1];
    AW_InteractOrbitStart(&ix.orbit,ix.orb_mid,from,radius,rings,1);
    for(s=0;s<2;s++){
        AW_InteractOrbitStandAt(&ix.orbit,s?-1:1,stand);stand[2]=p->v.origin[2];
        VectorCopy(stand,e);e[2]+=p->v.view_ofs[2];
        angles[1]=cl.viewangles[1];angles[2]=0;AW_InteractView(e,ix.orb_mid,&angles[1],&angles[0]);
        if(AW_SceneFocusFrom(stand,angles,&r,NULL)==AW_FOCUS_THING && is_it(r)){shorts[s]=0;continue;}
        t=SV_Move(e,vec3_origin,vec3_origin,ix.orb_mid,MOVE_NOMONSTERS,p);
        VectorSubtract(ix.orb_mid,e,d);
        shorts[s]=(1-t.fraction)*(float)sqrt(DotProduct(d,d))-half;
        if(shorts[s]<.5f)shorts[s]=.5f;
    }
    side=AW_InteractOrbitFirstSide(shorts[0],shorts[1]);
    AW_InteractOrbitStart(&ix.orbit,ix.orb_mid,from,radius,rings,side);
    Q_snprintf(rings_words,sizeof(rings_words),"%ld",(long)radius[0]);
    for(s=1;s<rings;s++)Q_snprintf(rings_words+strlen(rings_words),(int)(sizeof(rings_words)-strlen(rings_words)),
                                   ", %ld",(long)radius[s]);
    ix.orb_began=realtime;ix.orb_theta=0;ix.orb_last[0]=from[0];ix.orb_last[1]=from[1];
    say("%s: orbit: the focus where the face stands is %s%s%s%s, not it; round it on %d ring%s (%s from its middle; its "
        "use reach on this level %ld to %ld), a stand every %d degrees, the %s first (from its first stand there the "
        "focus is %s), the crosshair on %d positions at each, standing%s",verb(),focus_word(focus),
        name && *name?" (":"",name && *name?name:"",name && *name?")":"",rings,rings==1?"":"s",rings_words,(long)least,
        (long)most,AW_IX_ORBIT_STEP,side>0?"right":"left",shorts[side>0?0:1]<=0?"it":"not it",AW_IX_SWEEP,
        AW_InteractCrouchHelps(ix.orb_mid[2],eye[2])?" and crouched (it lies lower than the eye)":"");
    stage(IX_ORBIT);
    if(AW_MoveSneaking())stance(0,ORB_MOVE);else orbit_next(p);
    return 1;
}
/* after the face's aim points: 1 when the orbit runs (begun now, or on after a position where the face found the focus
 * was not it after all), 0 when it is not for this run, could not begin, or is done */
static int orbit_on(edict_t *p,int focus,const char *name){
    if(ix.orb==ORB_DONE || !orbit_wanted())return 0;
    if(ix.orb==ORB_NONE)return orbit_begin(p,focus,name);
    say("%s: orbit: the focus did not hold there (it is %s); on round it",verb(),focus_word(focus));
    ix.orb_found[0]=0;
    stage(IX_ORBIT);
    if(ix.orb==ORB_SWEEP){sweep_next(p);return 1;}
    ix.orb=ORB_MOVE;ix.frames=0;ix.orb_quiet=realtime+IX_ORBIT_QUIET;AW_InteractWalkStart(&ix.walk,realtime);
    return 1;
}
/* goto's end at the face: faced, MORE after the distance */
static void faced(float distance,const char *more){
    char detail[512];
    if(ix.disposition>=0)Q_snprintf(detail,sizeof(detail),"faced, %ld from the eye (use reach %ld), disposition %d%s",
                                    (long)distance,(long)use_reach(),ix.disposition,more);
    else Q_snprintf(detail,sizeof(detail),"faced, %ld from the eye (use reach %ld)%s",(long)distance,(long)use_reach(),
                    more);
    finish("reached",detail);
}
/* FACE: the view on the aim point; then goto ends, interact uses it */
static void face_frame(edict_t *p){
    float eye[3],short_by=0,distance;int focus,orbit;const char *blocker,*name;edict_t *actor;unsigned aimed;
    char more[384];
    if(cls.signon!=SIGNONS || strcmp(sv.name,ix.scene)){fail("interrupted","the scene changed while facing it");return;}
    if(!aim_now()){fail("missing reference","left the scene or died");return;}
    set_view(p,0);
    if(++ix.frames<IX_FACE_FRAMES || realtime<ix.stage_at+IX_FACE_SECONDS)return;
    eye_of(p,eye);distance=reach_of(eye);
    /* goto ends here; goto ... auto on an object the focus can hold first finds the focus on it, as interact does
     * (the orbit, DBG-INTERACT-PLACE-POINT-CROUCH-74) */
    orbit=orbit_wanted();
    if(!ix.use && !orbit){faced(distance,"");return;}
    if(!game_has_keys()){
        if(realtime>ix.stage_at+IX_KEYS_WAIT)fail("interrupted","the game never got the keys for the use");
        return;
    }
    /* the frame's focus (aw_scene.c focus_kind, from this view) must be the target */
    focus=AW_SceneFocusKind();
    name=AW_SceneTargetName();
    /* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74: a placed row's name too (a sign board's), AW_SceneTargetName names none */
    if((!name || !*name) && focus==AW_FOCUS_THING)name=AW_PlacedAimName();
    if(ix.being){
        actor=focus==AW_FOCUS_ACTOR?AW_ActivateActor(p,cl.viewangles):NULL;
        if(actor && ix.edict>0 && actor==EDICT_NUM(ix.edict))focus=-1;   /* the target has it */
    }else if(ix.kind==AW_TPI_DOOR){
        /* that door, by the reference the focus holds (a load door's link, a hinged door's row) */
        aimed=0;
        if(focus==AW_FOCUS_DOOR)AW_SceneAimedLoadDoor(&aimed,NULL,NULL,0);
        else if(focus==AW_FOCUS_HINGED)AW_HingedDoorAimed(&aimed,NULL,NULL,0,NULL,NULL,NULL);
        if(aimed && (aimed==ix.reference || aimed==AW_InteractRefOther(ix.reference)))focus=-1;
    }else if(focus==AW_FOCUS_THING){
        aimed=AW_PlacedAimReference();
        if(aimed && (aimed==ix.reference || aimed==AW_InteractRefOther(ix.reference)))focus=-1;
    }
    if(focus>=0){
        /* LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: the crosshair moved over what shows of it, as a player does (an object's
         * measured box, aw_interact.h AW_InteractAimTry), before the focus is called another's */
        if(!ix.being && ix.measured && ix.aim_try+1<AW_IX_AIM_TRIES &&
           AW_InteractAimTry(ix.lo,ix.hi,eye,ix.aim_try+1,ix.aim)){
            ix.aim_try++;stage(IX_FACE);return;
        }
        /* DBG-INTERACT-PLACE-POINT-CROUCH-74: round it, the crosshair over it, crouched where it lies low (the orbit) */
        if(orbit && orbit_on(p,focus,name))return;
        if(!ix.use){
            Q_snprintf(more,sizeof(more),"; the use key's focus is %s, not it%s",focus_word(focus),tried_words());
            faced(distance,more);return;
        }
        if(distance>use_reach())fail("out of reach","is %ld from the eye, the use reach %ld; the focus is %s%s",
                                     (long)distance,(long)use_reach(),focus_word(focus),tried_words());
        else if((blocker=line_blocker(p,&short_by))!=NULL)
            fail("blocked","the line from the eye meets %s %ld short of it; the focus is %s%s",blocker,(long)short_by,
                 focus_word(focus),tried_words());
        else fail("refused","the use key's focus is %s%s%s%s, not it (%ld from the eye%s)",focus_word(focus),
                  name && *name?" (":"",name && *name?name:"",name && *name?")":"",(long)distance,tried_words());
        return;
    }
    if(!ix.use){
        Q_snprintf(more,sizeof(more),"; the use key's focus is it%s%s",ix.orb_found[0]?", found by the orbit at ":"",
                   ix.orb_found);
        faced(distance,more);return;
    }
    if(ix.kind==AW_TPI_DOOR)ix.locked=AW_DoorFocus((unsigned)ix.reference,&ix.lock_level)&1;
    /* what the game looks like before the use, then the activate key's own command, pressed and released */
    look(&ix.before);
    say("%s: use on %s: the focus is it (%s), %ld from the eye%s%s; the use key's command",verb(),ix.label,
        ix.being?"a person or creature":focus_word(AW_SceneFocusKind()),(long)distance,
        ix.orb_found[0]?", found by the orbit at ":ix.aim_try?", aimed at its ":"",
        ix.orb_found[0]?ix.orb_found:ix.aim_try?AW_InteractAimTryName(ix.aim_try):"");
    Cbuf_AddText("+aw_use\n-aw_use\n");
    ix.bits=0;ix.first_change=0;ix.used_frame=host_framecount;
    ix.notice[0]=0;ix.effects[0]=0;ix.fx_told=0;
    stage(IX_USED);
    ix.watched=0;ix.watch_last=realtime;
}
/* DBG-INTERACT-NOTICE-READS-NOTHING-74: the quiet changes' words: the notice's text, read in the frame a notice is first
 * seen after the use (the newest notice line then, as aw_ui.c keeps it apart from the box), and the words of the magic
 * effects new on the player since the use (the first three, then how many more), read again while more come */
static void quiet_words(const aw_ix_seen_t *now){
    int which[AW_IX_FX],n,i;size_t at;char one[64];unsigned long count;const char *text;
    if((ix.bits&AW_IX_NOTICE) && !ix.notice[0]){
        text=AW_UINoticeLatest(&count);
        AW_InteractNoticeWords(text,ix.notice,(int)sizeof(ix.notice));
    }
    if(!(ix.bits&AW_IX_EFFECT))return;
    n=AW_InteractNewEffects(&ix.before,now,which,AW_IX_FX);
    if(n<=ix.fx_told)return;
    ix.fx_told=n;ix.effects[0]=0;
    for(i=0;i<n && i<AW_IX_FX;i++){
        at=strlen(ix.effects);
        if(i==3){Q_snprintf(ix.effects+at,(int)(sizeof(ix.effects)-at)," and %d more",n-3);break;}
        effect_words(&now->fx[which[i]],one,(int)sizeof(one));
        Q_snprintf(ix.effects+at,(int)(sizeof(ix.effects)-at),"%s%s",i?", ":"",one);
    }
}
/* the words after a quiet change's outcome: the notice's text, the effects' words ("" for the others) */
static const char *quiet_text(unsigned bit){
    if(bit==AW_IX_NOTICE)return ix.notice;
    if(bit==AW_IX_EFFECT)return ix.effects;
    return "";
}
/* USED: what the use changed, read each frame until it is told */
static void used_frame(edict_t *p){
    aw_ix_seen_t now;unsigned main,rest;char detail[512],outcome[256];const char *words;int k,done;size_t n;
    (void)p;
    /* INTERACT-DOOR-WINDOW-LONG-FRAME-74: each frame's time counted at most AW_IX_FRAME_CAP, the use's own frame
     * included however long its scripts ran; before, the clock's 4 s were spent by one 4.3 s frame and the door
     * whose load started after it was reported as nothing happened */
    ix.watched+=AW_InteractWatchStep(realtime-ix.watch_last);ix.watch_last=realtime;ix.frames++;
    if(host_framecount<ix.used_frame+2)return;          /* the command runs in the next frame's buffer */
    look(&now);
    /* a door's load: the watch starts again once it is in play */
    if(now.loading){ix.stage_at=realtime;ix.watched=0;ix.frames=0;return;}
    ix.bits|=AW_InteractChanges(&ix.before,&now);
    quiet_words(&now);
    /* DBG-INTERACT-NOTICE-READS-NOTHING-74: a notice or a magic effect alone starts no settling (AW_IX_QUIET): the watch
     * goes on its whole time, so a window, a load or an item that comes after it is still the outcome */
    if((ix.bits&~AW_IX_QUIET) && !ix.first_change)ix.first_change=realtime;
    /* a window or another scene ends it at once (the new scene once it has settled a moment), other changes once
     * they have settled, none after the watch's time */
    done=(AW_InteractFinal(ix.bits) && !(ix.bits&AW_IX_DOOR_USED)) ||
         (ix.first_change && realtime>=ix.first_change+AW_IX_SETTLE_SECONDS) ||
         (!ix.first_change && ix.watched>=AW_IX_WATCH_SECONDS);
    if(!done)return;
    main=AW_InteractMain(ix.bits);
    /* a locked door that stayed shut is refused, a notice or an effect with it told after "also" */
    if(ix.locked && !(ix.bits&~AW_IX_QUIET))main=0;
    if(!main){
        detail[0]=0;
        for(k=0;k<AW_IX_OUTCOMES;k++){
            if(!(ix.bits&AW_IX_QUIET&(1u<<k)))continue;
            n=strlen(detail);words=quiet_text(1u<<k);
            Q_snprintf(detail+n,(int)(sizeof(detail)-n),"%s%s%s%s",n?", ":"; also ",AW_InteractOutcome(1u<<k),
                       *words?": ":"",words);
        }
        if(ix.locked)fail("refused","is locked (level %d) and stayed shut; nothing else changed in %ld s (the game's "
                          "time: %d frames, each at most %.1f s of it; %.1f s by the clock)%s",ix.lock_level,
                          (long)AW_IX_WATCH_SECONDS,ix.frames,AW_IX_FRAME_CAP,realtime-ix.stage_at,detail);
        else fail("nothing happened","no window, other scene, item, mover, door, notice or magic effect on the player "
                  "changed in %ld s after the use (the game's time: %d frames, each at most %.1f s of it; %.1f s by the "
                  "clock)",
                  (long)AW_IX_WATCH_SECONDS,ix.frames,AW_IX_FRAME_CAP,realtime-ix.stage_at);
        return;
    }
    if(main==AW_IX_DIALOGUE && ix.being && ix.edict>0 && ix.edict<sv.num_edicts){
        edict_t *e=EDICT_NUM(ix.edict);
        int disposition=ix.kind==AW_TPI_PERSON?AW_MwscriptSpeakerDisposition(ix.id,ix.reference,-1):-1;
        Q_snprintf(detail,sizeof(detail),"(with %s, reference %lu",e->v.netname?pr_strings+e->v.netname:"?",ix.reference);
        n=strlen(detail);
        if(disposition>=0)Q_snprintf(detail+n,(int)(sizeof(detail)-n),", disposition %d, was %d)",disposition,
                                     ix.disposition);
        else Q_snprintf(detail+n,(int)(sizeof(detail)-n),")");
    }else if(main==AW_IX_ITEM)
        Q_snprintf(detail,sizeof(detail),"(%s carried %ld, was %ld)",ix.id,now.items,ix.before.items);
    else if(main==AW_IX_LEVER)
        Q_snprintf(detail,sizeof(detail),"(scripted movers away from their start: %d, were %d)",now.movers,ix.before.movers);
    else Q_snprintf(detail,sizeof(detail),"(reference %lu)",ix.reference);
    /* the other changes seen with it; a notice with its text, a magic effect with its words */
    rest=ix.bits&~main;
    for(k=0;k<AW_IX_OUTCOMES;k++){
        if(!(rest&(1u<<k)))continue;
        n=strlen(detail);
        if(n+24>=sizeof(detail))break;
        words=quiet_text(1u<<k);
        Q_snprintf(detail+n,(int)(sizeof(detail)-n),"%s%s%s%s",rest==(ix.bits&~main)?"; also ":", ",
                   AW_InteractOutcome(1u<<k),*words?": ":"",words);
        rest&=~(1u<<k);
    }
    /* DBG-INTERACT-NOTICE-READS-NOTHING-74: a notice told is "notice: TEXT", a magic effect "magic effect on the player:
     * WORDS" ("interact: done: notice: You have been granted the gift of Erlendr's speed.: ..."); every other outcome
     * by its words alone, as before */
    words=quiet_text(main);
    Q_snprintf(outcome,sizeof(outcome),"%s%s%s",AW_InteractOutcome(main),*words?": ":"",words);
    finish(outcome,detail);
}
/* DBG-TP-DOOR-REACH-MISMATCH-74: the player down (player_down) while the run walks, faces or goes round: the stage holds,
 * nothing judged and no aim point tried from the eye near the floor, until he is up (IX_DOWN_WAIT at most); then the
 * stage judges afresh: the walk's and the strafe's stall timers, the face's aim points from the first. 1 while it holds. */
static int down_hold(usercmd_t *cmd){
    double down;
    if(ix.stage!=IX_WALK && ix.stage!=IX_ROUTE && ix.stage!=IX_FACE && ix.stage!=IX_ORBIT)return 0;
    if(player_down()){
        if(!ix.down_at){
            ix.down_at=realtime;ix.downs++;
            say("%s: the player is down (knocked down or paralysed) while %s: the run waits till he is up",verb(),
                stage_words[ix.stage]);
        }else if(realtime>ix.down_at+IX_DOWN_WAIT){
            fail("interrupted","the player was down (knocked down or paralysed) for %.0f s while %s",IX_DOWN_WAIT,
                 stage_words[ix.stage]);
            return 1;
        }
        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;
        return 1;
    }
    if(!ix.down_at)return 0;
    down=realtime-ix.down_at;ix.down_at=0;
    say("%s: the player is up again after %.1f s: %s afresh",verb(),down,stage_words[ix.stage]);
    if(ix.stage==IX_FACE){ix.aim_try=0;stage(IX_FACE);return 1;}   /* the aim points again, from the standing eye */
    ix.stage_at+=down;ix.frames=0;
    AW_InteractWalkStart(&ix.walk,realtime);
    if(ix.stage==IX_ORBIT){ix.orb_began+=down;ix.orb_at=realtime;ix.orb_settled=0;}
    return 1;
}
/* every frame while a run is on (aw_debug.c walkto_move, before the move is sent) */
static void ix_frame(usercmd_t *cmd){
    edict_t *p=player();
    if(!p){if(ix.stage)fail("interrupted","the game ended");return;}
    if(down_hold(cmd))return;
    switch(ix.stage){
    case IX_KEYS:keys_frame(p);break;
    case IX_WALK:walk_frame(p,cmd);break;
    case IX_TP:tp_frame(p);break;
    case IX_FACE:face_frame(p);break;
    case IX_USED:used_frame(p);break;
    case IX_ROUTE:route_frame(p,cmd);break;
    case IX_ORBIT:orbit_frame(p,cmd);break;
    default:aw_interact_frame=NULL;break;
    }
}

/* ---- the commands ---- */
/* the copy of ID in the scene in play nearest the player, among the first IX_PICK_MAX; 0 none here */
static long pick_here(FILE *f,long base,long size,long first,long count,const char *id,const float *from){
    long k,best=0;aw_tp_place_t r;float local[3],d,bd=0;
    if(count>IX_PICK_MAX)count=IX_PICK_MAX;
    for(k=0;k<count;k++){
        if(!AW_TpIdsPlace(f,base,size,first+k,id,&r))break;
        if(r.map[0]){
            if(strcmp(r.map,sv.name))continue;
            local[0]=(float)r.x;local[1]=(float)r.y;local[2]=(float)r.z;
        }else{
            float g[3];g[0]=(float)r.x;g[1]=(float)r.y;g[2]=(float)r.z;
            if(!AW_SourceToWorld(sv.name,g,local) || !AW_WorldContains(sv.name,local))continue;
        }
        d=(local[0]-from[0])*(local[0]-from[0])+(local[1]-from[1])*(local[1]-from[1])+(local[2]-from[2])*(local[2]-from[2]);
        if(!best || d<bd){best=k+1;bd=d;}
    }
    return best;
}
/* the words name no placement: the run's one done line, with where the player stands */
static void not_found(int use,const char *fmt,...){
    char detail[256],place[256];va_list ap;edict_t *p=player();
    va_start(ap,fmt);vsnprintf(detail,sizeof(detail),fmt,ap);va_end(ap);
    if(p)place_words(p,place,sizeof(place));else Q_snprintf(place,sizeof(place),"no game");
    say("%s: done: failed: not found: %s; at %s",use?"interact":"goto",detail,place);
}
static void usage(int use){
    say("Usage: dbg %s <record id> [N] [walk|run|tp|auto] [path] [noorbit] | ref <reference> [walk|run|tp|auto] [path] "
        "[noorbit] | stop | status",use?"interact":"goto");
}
static void status(void){
    if(!ix.stage){say("%s: nothing runs",verb());return;}
    say("%s: %s, %s (%s, reference %lu), %ld s since it started (%s%s%s)",verb(),stage_words[ix.stage],ix.label,
        kind_word(ix.kind),ix.reference,(long)(realtime-ix.started),AW_InteractHowName(ix.how),ix.path?", path":"",
        ix.noorbit?", noorbit":"");
    if(ix.stage==IX_ROUTE)say("%s: route point %d of %d, %d side step%s, %d time%s round",verb(),ix.leg+1,ix.legs,
                              ix.sidesteps,ix.sidesteps==1?"":"s",ix.retries,ix.retries==1?"":"s");
    if(ix.stage==IX_ORBIT)say("%s: orbit ring %d of %d, %d stand%s reached, %d crosshair position%s tried, %ld of %ld s",
                              verb(),ix.orbit.ring+1,ix.orbit.rings,ix.orbit.stands,ix.orbit.stands==1?"":"s",ix.orb_tries,
                              ix.orb_tries==1?"":"s",(long)(realtime-ix.orb_began),(long)AW_IX_ORBIT_SECONDS);
}
static void command(int use){
    char *words[16],named[AW_TP_ID];FILE *f=NULL;long size,base,first=-1,count=0,n;int k;aw_ix_args_t a;
    aw_tp_place_t row;edict_t *p=player();
    for(k=0;k+1<Cmd_Argc() && k<16;k++)words[k]=Cmd_Argv(k+1);
    if(!AW_InteractArgs(k,words,&a)){usage(use);return;}
    if(a.verb==AW_IX_STATUS){status();return;}
    if(a.verb==AW_IX_STOP){
        if(ix.stage)fail("interrupted","stopped by dbg %s stop",use?"interact":"goto");
        else say("%s: nothing runs",use?"interact":"goto");
        return;
    }
    if(!p){say("%s: start a game first",use?"interact":"goto");return;}
    if(ix.stage)fail("interrupted","a new dbg %s took its place",use?"interact":"goto");
    size=COM_FOpenFile((char *)ids_path,&f);
    if(size<AW_TPI_HEADER || !f){if(f)fclose(f);not_found(use,"%s is not on this disk",ids_path);return;}
    base=ftell(f);
    if(a.reference){
        n=AW_InteractRefFind(f,base,size,a.reference,named,&first,&count);
        if(n<0 && AW_InteractRefOther(a.reference)!=a.reference)
            n=AW_InteractRefFind(f,base,size,AW_InteractRefOther(a.reference),named,&first,&count);
        if(n<0){fclose(f);not_found(use,"reference %lu is no placement of %s",a.reference,ids_path);return;}
        a.copy=n-first+1;
    }else{
        first=AW_TpIdsFind(f,base,size,a.id,&count,named);
        if(first<0){fclose(f);not_found(use,"no placed %s",a.id);return;}
        if(a.copy>count){fclose(f);not_found(use,"%s has %ld placements, not %ld",named,count,a.copy);return;}
        if(!a.copy && count>1){
            float from[3];VectorCopy(p->v.origin,from);
            if(!(a.copy=pick_here(f,base,size,first,count,named,from))){
                fclose(f);
                not_found(use,"%s has %ld placements, none in the scene in play; give N (dbg tp id %s lists them)",named,
                          count,named);
                return;
            }
        }
        if(!a.copy)a.copy=1;
    }
    k=AW_TpIdsPlace(f,base,size,first+a.copy-1,named,&row);
    fclose(f);
    if(!k){not_found(use,"%s is unreadable",ids_path);return;}
    memset(&ix,0,sizeof(ix));
    ix.use=use;ix.how=a.how;ix.kind=row.kind;ix.layer=row.layer;ix.reference=row.reference;ix.path=a.path;
    ix.noorbit=a.noorbit;
    ix.being=row.kind==AW_TPI_PERSON || row.kind==AW_TPI_CREATURE;
    ix.copy=a.copy;ix.copies=count;ix.disposition=-1;
    memcpy(ix.id,row.id,sizeof(ix.id));memcpy(ix.map,row.map,sizeof(ix.map));
    ix.point[0]=(float)row.x;ix.point[1]=(float)row.y;ix.point[2]=(float)row.z;
    if(count>1)Q_snprintf(ix.label,sizeof(ix.label),"%s (%ld of %ld)",row.id,ix.copy,count);
    else Q_snprintf(ix.label,sizeof(ix.label),"%s",row.id);
    ix.started=realtime;
    if(ix.map[0])say("%s: start: %s %s, reference %lu, %s, map %s (Interior) at %ld %ld %ld; by %s",verb(),
                     kind_word(ix.kind),ix.label,ix.reference,layer_word(ix.layer),ix.map,row.x,row.y,row.z,
                     ix.path?ix.how==AW_IX_RUN?"run over the path grid":ix.how==AW_IX_AUTO?
                     "auto, over the path grid":"walk over the path grid":AW_InteractHowName(ix.how));
    else say("%s: start: %s %s, reference %lu, %s, Exterior cell %ld,%ld at global %ld %ld %ld; by %s",verb(),
             kind_word(ix.kind),ix.label,ix.reference,layer_word(ix.layer),(long)floor(row.x/8192.0),
             (long)floor(row.y/8192.0),row.x,row.y,row.z,ix.path?ix.how==AW_IX_RUN?"run over the path grid":
             ix.how==AW_IX_AUTO?"auto, over the path grid":"walk over the path grid":AW_InteractHowName(ix.how));
    stage(IX_KEYS);
    aw_interact_frame=ix_frame;
}
static void goto_command(void){command(0);}
static void use_command(void){command(1);}
/* New Game and dbg restartgame: nothing runs (aw_reset.h) */
static void interact_reset(int new_game){
    (void)new_game;
    if(ix.run_held)Cbuf_AddText("-speed\n");
    if(ix.sneak_held)Cbuf_AddText("-aw_sneak\n");   /* the toggled sneak: New Game's own reset (aw_loadfail.c) */
    memset(&ix,0,sizeof(ix));aw_interact_frame=NULL;
    AW_PathfindFree();
}
static unsigned long interact_digest(void){return AW_ResetHash(AW_RESET_SEED,&ix.stage,sizeof(ix.stage));}
void AW_InteractInit(void){
    Cmd_AddCommand("aw_goto",goto_command);         /* dbg goto */
    Cmd_AddCommand("aw_goto_use",use_command);      /* dbg interact */
    AW_ResetRegister("dbg goto and interact",interact_reset,interact_digest);
    aw_interact_frame=NULL;
}
