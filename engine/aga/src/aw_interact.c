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
 * or teleport fallback. */
#include <stdarg.h>
#include "quakedef.h"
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
#include "aw_pathfind.h"     /* the path grid route (DBG-PATHFIND-73) */

int AW_SceneStarting(void);                                   /* aw_scene.c */
float AW_ActivateDistance(void);                              /* aw_inventory.c: the activation reach of a thing */
extern float (*aw_room_ray)(unsigned reference,const float *eye,const float *dir);   /* aw_placed.c */
int AW_CombatSlotState(edict_t *e,float *health);             /* aw_combat.c: 2 dead */
int AW_DialWindowActive(void);
int AW_WorldContains(const char *name,const float *local);   /* aw_world.c: inside the map's terrain */
int AW_TpIdBusy(unsigned long *runs);                         /* aw_tpplaces.c: dbg tp id has not arrived yet */
unsigned AW_PlacedAimReference(void);                         /* aw_inventory.c: the aimed placed row's reference */
float AW_PlacedRayRef(unsigned reference,const float *eye,const float *dir);   /* aw_inventory.c: a placed-list item */
int AW_DoorFocus(unsigned reference,int *level);              /* aw_hinged_door.c: bit 1 locked */
int AW_MwscriptSpeakerDisposition(const char *record,unsigned long reference,int fallback);   /* aw_mwhost.c */
extern int con_asked_reply;                                   /* console.c: printed with the debug text off too */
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
enum {IX_OFF,IX_KEYS,IX_WALK,IX_TP,IX_FACE,IX_USED,IX_ROUTE};
static const char *const stage_words[]={"off","waiting for the game","walking","teleporting","facing it","watching the use",
                                         "walking the path grid route"};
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
    aw_ix_walk_t walk;
    float walked,last[3],aim[3],half,yaw,pitch;
    float lo[3],hi[3];               /* an object's measured box (ix.measured) */
    int aim_try,backing;             /* the aim point tried (AW_InteractAimTry); stepping back (AW_IX_STAND_BACK) */
    long cell[2];int cell_known;
    aw_ix_seen_t before;unsigned bits;int used_frame;
    char scene[64];                  /* the scene the stage began in */
    char aim_scene[64];              /* an object's aim point is measured once a scene (its placement does not move) */
    int path,route,leg,legs,seams,points_walked,sidesteps,retries,retried,evade_side,avoiding;
    double evade_until,walk_began;
    char route_why[192];             /* why there is no route, or why the walk gave way to the teleport */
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
    char text[896];va_list ap;
    va_start(ap,fmt);vsnprintf(text,sizeof(text),fmt,ap);va_end(ap);
    con_asked_reply++;Con_Printf("%s\n",text);con_asked_reply--;
}
/* a view as the debug HUD writes it (aw_hud.c: +Y north, yaw 0 east, the tilt P positive looking down): "W 270 P:19" */
static void view_words(const float *angles,char *out,int size){
    static const char *const compass[8]={"N","NE","E","SE","S","SW","W","NW"};
    long heading=(long)(90-angles[1]);
    while(heading<0)heading+=360;
    while(heading>=360)heading-=360;
    Q_snprintf(out,size,"%s %03ld P:%ld",compass[((heading+22)/45)&7],heading,(long)angles[0]);
}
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
static void stop_run_key(void){if(ix.run_held){Cbuf_AddText("-speed\n");ix.run_held=0;}}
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
}
/* the end of a run: its one done line (OUTCOME "failed: REASON" or what it did), then nothing runs */
static void finish(const char *outcome,const char *detail){
    edict_t *p=player();char place[256],route[224];
    if(p)place_words(p,place,sizeof(place));else Q_snprintf(place,sizeof(place),"no game");
    stop_run_key();
    route_words(route,sizeof(route));
    say("%s: done: %s: %s %s; at %s; %s; route %s",verb(),outcome,ix.label,detail,place,run_kind(),route);
    ix.stage=IX_OFF;aw_interact_frame=NULL;
    AW_PathfindFree();
}
static void fail(const char *reason,const char *fmt,...){
    char detail[384],outcome[64];va_list ap;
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
/* a person or creature of the scene that is alive (aw_tpplaces.c live_actor: the fight sheet holds its health) */
static int live_actor(edict_t *e){
    const char *c;
    if(e->free || !e->v.classname)return 0;
    c=pr_strings+e->v.classname;
    if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))return 0;
    return e->v.health>=0 && AW_CombatSlotState(e,NULL)!=2;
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
/* an object measured by its drawn shape (target_ray, rays along the axes through POINT): the middle, the half width and
 * its box (ix.lo, ix.hi) */
static int measure_by(int placed,const float *point,float *centre,float *half){
    static const int axes[3]={2,0,1};
    vec3_t eye,dir,at;float d,lo[3],hi[3];int a,k,s;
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
    VectorCopy(at,centre);VectorCopy(lo,ix.lo);VectorCopy(hi,ix.hi);
    *half=(hi[0]-lo[0]>hi[1]-lo[1]?hi[0]-lo[0]:hi[1]-lo[1])*.5f;
    return 1;
}
static int measure(const float *point,float *centre,float *half){
    if(!ix.reference)return 0;
    if(ix.map[0] && aw_room_ray && measure_by(0,point,centre,half))return 1;
    return measure_by(1,point,centre,half);
}
/* the aim point now (ix.aim, ix.half): a being's upper chest (its own box for a creature), an object's middle (its
 * measured box in a room, else its placed point); 0 when it is not in this scene now */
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
        AW_InteractAimPoint(e->v.origin,lo[2],hi[2],1,ix.aim);
        ix.half=hi[0]>hi[1]?hi[0]:hi[1];
        if(ix.half<1)ix.half=AW_PERSON_HALF_X;
        ix.measured=1;
        return 1;
    }
    if(ix.aim_scene[0] && !strcmp(ix.aim_scene,sv.name))return 1;
    ix.half=0;
    if(!(ix.measured=measure(local,ix.aim,&ix.half)))VectorCopy(local,ix.aim);
    Q_snprintf(ix.aim_scene,sizeof(ix.aim_scene),"%s",sv.name);
    return 1;
}
static void eye_of(edict_t *p,float *eye){VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];}
static float use_reach(void){return ix.being?(float)IX_TALK_REACH:AW_ActivateDistance();}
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
    allow=ix.measured?ix.half+6:12;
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
}

/* ---- the stages ---- */
static void to_face(edict_t *p,const char *how){
    char place[256];float eye[3];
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
    say("%s: reached %s %s: %s; %ld from the eye (use reach %ld), aimed at its %s; %s",verb(),kind_word(ix.kind),
        ix.label,how,(long)AW_TpReach(eye,ix.aim,ix.half),(long)use_reach(),
        ix.being?"upper chest":ix.measured?"measured middle":"placed point (its box not measured)",place);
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
    ix.route=IX_RK_GRID;ix.legs=plan.count;ix.seams=plan.seams;ix.leg=0;ix.points_walked=0;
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
    distance=AW_TpReach(eye,ix.aim,ix.half);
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
/* the aim points the face tried over its box, for a failure's words ("" when only the middle) */
static const char *tried_words(void){
    static char text[48];
    if(!ix.aim_try)return "";
    Q_snprintf(text,sizeof(text),"; %d aim points over its box tried",ix.aim_try+1);
    return text;
}
/* FACE: the view on the aim point; then goto ends, interact uses it */
static void face_frame(edict_t *p){
    float eye[3],short_by=0,distance;int focus;const char *blocker,*name;edict_t *actor;unsigned aimed;
    if(cls.signon!=SIGNONS || strcmp(sv.name,ix.scene)){fail("interrupted","the scene changed while facing it");return;}
    if(!aim_now()){fail("missing reference","left the scene or died");return;}
    set_view(p,0);
    if(++ix.frames<IX_FACE_FRAMES || realtime<ix.stage_at+IX_FACE_SECONDS)return;
    eye_of(p,eye);distance=AW_TpReach(eye,ix.aim,ix.half);
    if(!ix.use){
        char detail[128];
        if(ix.disposition>=0)Q_snprintf(detail,sizeof(detail),"faced, %ld from the eye (use reach %ld), disposition %d",
                                        (long)distance,(long)use_reach(),ix.disposition);
        else Q_snprintf(detail,sizeof(detail),"faced, %ld from the eye (use reach %ld)",(long)distance,(long)use_reach());
        finish("reached",detail);return;
    }
    if(!game_has_keys()){
        if(realtime>ix.stage_at+IX_KEYS_WAIT)fail("interrupted","the game never got the keys for the use");
        return;
    }
    /* the frame's focus (aw_scene.c focus_kind, from this view) must be the target */
    focus=AW_SceneFocusKind();
    name=AW_SceneTargetName();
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
        if(distance>use_reach())fail("out of reach","is %ld from the eye, the use reach %ld; the focus is %s%s",
                                     (long)distance,(long)use_reach(),focus_word(focus),tried_words());
        else if((blocker=line_blocker(p,&short_by))!=NULL)
            fail("blocked","the line from the eye meets %s %ld short of it; the focus is %s%s",blocker,(long)short_by,
                 focus_word(focus),tried_words());
        else fail("refused","the use key's focus is %s%s%s%s, not it (%ld from the eye%s)",focus_word(focus),
                  name && *name?" (":"",name && *name?name:"",name && *name?")":"",(long)distance,tried_words());
        return;
    }
    if(ix.kind==AW_TPI_DOOR)ix.locked=AW_DoorFocus((unsigned)ix.reference,&ix.lock_level)&1;
    /* what the game looks like before the use, then the activate key's own command, pressed and released */
    look(&ix.before);
    say("%s: use on %s: the focus is it (%s), %ld from the eye%s%s; the use key's command",verb(),ix.label,
        ix.being?"a person or creature":focus_word(AW_SceneFocusKind()),(long)distance,ix.aim_try?", aimed at its ":"",
        ix.aim_try?AW_InteractAimTryName(ix.aim_try):"");
    Cbuf_AddText("+aw_use\n-aw_use\n");
    ix.bits=0;ix.first_change=0;ix.used_frame=host_framecount;
    stage(IX_USED);
}
/* USED: what the use changed, read each frame until it is told */
static void used_frame(edict_t *p){
    aw_ix_seen_t now;unsigned main,rest;char detail[256];int k,done;size_t n;
    (void)p;
    if(host_framecount<ix.used_frame+2)return;          /* the command runs in the next frame's buffer */
    look(&now);
    if(now.loading){ix.stage_at=realtime;return;}       /* a door's load: the watch starts again once it is in play */
    ix.bits|=AW_InteractChanges(&ix.before,&now);
    if(ix.bits && !ix.first_change)ix.first_change=realtime;
    /* a window or another scene ends it at once (the new scene once it has settled a moment), other changes once
     * they have settled, none after the watch's time */
    done=(AW_InteractFinal(ix.bits) && !(ix.bits&AW_IX_DOOR_USED)) ||
         (ix.first_change && realtime>=ix.first_change+AW_IX_SETTLE_SECONDS) ||
         (!ix.first_change && realtime>=ix.stage_at+AW_IX_WATCH_SECONDS);
    if(!done)return;
    main=AW_InteractMain(ix.bits);
    if(!main){
        if(ix.locked)fail("refused","is locked (level %d) and stayed shut; nothing else changed in %ld s",ix.lock_level,
                          (long)AW_IX_WATCH_SECONDS);
        else fail("nothing happened","no window, other scene, item, mover or door changed in %ld s after the use",
                  (long)AW_IX_WATCH_SECONDS);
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
    /* the other changes seen with it */
    rest=ix.bits&~main;
    for(k=0;k<AW_IX_OUTCOMES;k++){
        if(!(rest&(1u<<k)))continue;
        n=strlen(detail);
        if(n+24>=sizeof(detail))break;
        Q_snprintf(detail+n,(int)(sizeof(detail)-n),"%s%s",rest==(ix.bits&~main)?"; also ":", ",AW_InteractOutcome(1u<<k));
        rest&=~(1u<<k);
    }
    finish(AW_InteractOutcome(main),detail);
}
/* every frame while a run is on (aw_debug.c walkto_move, before the move is sent) */
static void ix_frame(usercmd_t *cmd){
    edict_t *p=player();
    if(!p){if(ix.stage)fail("interrupted","the game ended");return;}
    switch(ix.stage){
    case IX_KEYS:keys_frame(p);break;
    case IX_WALK:walk_frame(p,cmd);break;
    case IX_TP:tp_frame(p);break;
    case IX_FACE:face_frame(p);break;
    case IX_USED:used_frame(p);break;
    case IX_ROUTE:route_frame(p,cmd);break;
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
    say("Usage: dbg %s <record id> [N] [walk|run|tp|auto] [path] | ref <reference> [walk|run|tp|auto] [path] | stop | "
        "status",use?"interact":"goto");
}
static void status(void){
    if(!ix.stage){say("%s: nothing runs",verb());return;}
    say("%s: %s, %s (%s, reference %lu), %ld s since it started (%s%s)",verb(),stage_words[ix.stage],ix.label,
        kind_word(ix.kind),ix.reference,(long)(realtime-ix.started),AW_InteractHowName(ix.how),ix.path?", path":"");
    if(ix.stage==IX_ROUTE)say("%s: route point %d of %d, %d side step%s, %d time%s round",verb(),ix.leg+1,ix.legs,
                              ix.sidesteps,ix.sidesteps==1?"":"s",ix.retries,ix.retries==1?"":"s");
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
