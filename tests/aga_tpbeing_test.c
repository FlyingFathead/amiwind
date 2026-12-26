/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg tp to a being (aw_tpplaces.c, DBG-TP-BEING-RESIDENT-NOT-FOUND-69) with a synthetic server: the being route finds
 * a placed person or creature whose edict health is 0 (every living placed actor's: world.qc aw_npc sets none) and
 * stands the player on a free spot beside it, on its floor, facing it.
 *  - dbg tp lordvivec: Vivec, a creature resident of his palace room (an aw_npc edict, health 0), placed 1.375 units
 *    inside the floor, a wall 30 units east of him: the player stands on the floor beside him, clear of the wall and
 *    of the Ordinator beside him, facing him; the console says "beside".
 *  - another creature resident of the list (Dagoth Ur in the Facility Cavern), the same route.
 *  - a dead being (its fight says dead) and an authored body of the same id are no being: the arrival waits its few
 *    seconds, then says the being is not in the scene, once, and the player stays where the teleport put him.
 *  - a person outdoors who joins the scene after the arrival (the CHIM exterior's actors spawn over the next ticks):
 *    the frame tick finds him and the player stands beside him.
 *  - a wait ends without a word when the player leaves the scene, and New Game drops it.
 * Before the fix the route skipped every edict whose health was 0 or less (nobody was ever found) and its standing box
 * stood 32 units in the floor (no spot was ever free): every case here fails on that code.
 * dbg tp id (DBG-TP-TARGET-SCRIPT-73), the same server with the id table id1/tp-ids.lut:
 *  - the command's words: an id of several words, the copy number, the option words; a bad line is refused.
 *  - an id the table does not hold: "not found", nothing moves or loads.
 *  - Fargoth outdoors and Caius Cosades in his room: beside each, within the talk reach, facing AND tilted to the middle
 *    of his box; the console names the map, Interior or Exterior, the layer, the cell, the points, facing and tilt.
 *  - an id with three placements: their list (map, cell, point), nothing moves; N picks one; an N past them refused.
 *  - a container in a room: measured by its drawn box, a spot on the floor whose eye is within the activation reach of
 *    the box's middle with a clear line, facing and tilted to the middle; a barrel outdoors: its placed point, said so.
 *  - god and vanish on arrival; use once the client's view is the one given and the game has the keys (it waits while
 *    the console is open), through the activate key's own command, and its result a second later; photo last.
 *  - a creature that is not in its scene: after the wait, in reach of its placed point.
 *  - a being with no spot anywhere (beside it or in reach of its middle): the spots' refusals counted, the player turned
 *    and tilted to its middle from where he stands (before: the view was left as it was).
 *  - the facing as the debug HUD writes it (compass point and heading of 90 - yaw, tilt P).
 *  - an image without the id table: the teleport list's beings. */
#include "quakedef.h"
#include <assert.h>
#include <stdarg.h>
#include "aw_listbox.h"
#include "aw_world.h"
#include "aw_reset.h"
#include "aw_activate.h"      /* the frame's focus kinds (AW_FOCUS_*), as aw_tpplaces.c reads them */
#include "aw_interact.h"      /* a reference in the other numbering (AW_InteractRefOther) */
#include "aw_inspect.h"       /* the loaded map's own placement of a reference (aw_chim_place_find) */

server_t sv;server_static_t svs;char *pr_strings;
vec3_t vec3_origin={0,0,0};
void (*aw_tp_being_arrive)(void);
void (*aw_tp_being_tick)(void);

/* ---- the strings and the edicts: 1 the player, then the scene's actors */
static char strings[512];static int strings_used=1;
static int str_at(const char *s){
    int at=strings_used;assert(at+(int)strlen(s)+1<=(int)sizeof(strings));
    strcpy(strings+at,s);strings_used+=(int)strlen(s)+1;return at;
}
static int same3(const float *a,const float *b){return a[0]==b[0] && a[1]==b[1] && a[2]==b[2];}
#define EDICTS 16
static edict_t edicts[EDICTS];static eval_t source_id[EDICTS];static client_t client;
static eval_t aw_ref_of[EDICTS];    /* world.qc aw_ref: a placed actor's reference (0 none) */
edict_t *EDICT_NUM(int n){assert(n>=0 && n<EDICTS);return &edicts[n];}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    if(!strcmp(name,"aw_source_id"))return &source_id[e-edicts];
    if(!strcmp(name,"aw_ref"))return &aw_ref_of[e-edicts];
    return NULL;
}
static int dead[EDICTS];            /* the fight says dead (aw_combat.c) */
static int record_dead[EDICTS];     /* its record says dead (aw_actorstate.c AWL_DEAD: a script's kill, no body) */
int AW_CombatSlotState(edict_t *e,float *health){if(health)*health=0;return dead[e-edicts]?2:0;}
/* the one reading of an actor's death (aw_actorhealth.c AW_ActorIsDead, ACTOR-HEALTH-STATES-74): its fight's body,
 * else its record; never the entity's health field */
int AW_ActorIsDead(edict_t *e){return dead[e-edicts] || record_dead[e-edicts];}
/* an actor as the room's entity text spawns it: classname, record id, the person box (world.qc aw_npc_floor) */
static edict_t *actor(const char *classname,const char *id,float x,float y,float z){
    edict_t *e=&edicts[sv.num_edicts];int n=sv.num_edicts++;
    assert(sv.num_edicts<=EDICTS);
    memset(e,0,sizeof(*e));dead[n]=0;record_dead[n]=0;
    e->v.classname=str_at(classname);source_id[n].string=str_at(id);
    e->v.origin[0]=x;e->v.origin[1]=y;e->v.origin[2]=z;
    e->v.mins[0]=-7.32f;e->v.mins[1]=-7.12f;e->v.mins[2]=0;e->v.maxs[0]=7.32f;e->v.maxs[1]=7.12f;e->v.maxs[2]=33.25f;
    e->v.solid=SOLID_SLIDEBOX;
    assert(e->v.health==0);          /* a living placed actor's edict health */
    return e;
}
static edict_t *player;
static void scene(const char *name,float x,float y,float z){
    memset(edicts,0,sizeof(edicts));memset(source_id,0,sizeof(source_id));memset(dead,0,sizeof(dead));
    memset(aw_ref_of,0,sizeof(aw_ref_of));
    strings_used=1;sv.num_edicts=2;sv.active=1;
    snprintf(sv.name,sizeof(sv.name),"%s",name);
    player=&edicts[1];player->v.classname=str_at("player");source_id[1].string=str_at("");
    player->v.health=100;player->v.solid=SOLID_SLIDEBOX;
    player->v.mins[0]=-7.32f;player->v.mins[1]=-7.12f;player->v.mins[2]=-16.625f;
    player->v.maxs[0]=7.32f;player->v.maxs[1]=7.12f;player->v.maxs[2]=16.625f;
    player->v.origin[0]=x;player->v.origin[1]=y;player->v.origin[2]=z;
    player->v.view_ofs[2]=13.3f;                        /* the eye over the origin (only dbg tp id asks it) */
}

/* ---- the world: a floor (solid under FLOOR_Z) and a wall (solid east of WALL_X); actors by their boxes; with SLAB_ON
 * a solid slab of the map from SLAB_LO to SLAB_HI (a table top, a raised floor) */
static float floor_z,wall_x;static int moves;
static int slab_on;static float slab_lo[3],slab_hi[3];
static int in_slab(const float *o,const float *mi,const float *ma){
    int k;
    if(!slab_on)return 0;
    for(k=0;k<3;k++)if(o[k]+ma[k]<=slab_lo[k] || o[k]+mi[k]>=slab_hi[k])return 0;
    return 1;
}
/* DBG-TP-ID-NO-FLOOR-STAIRS-73: with GROUND_RADIUS over 0 the floor is solid only that far round the player, as an
 * exterior's collision is linked near him only (chim_chunks.c Linkable) */
static float ground_radius;
static int grounded(const float *o){
    float dx,dy;
    if(!(ground_radius>0))return 1;
    dx=o[0]-player->v.origin[0];dy=o[1]-player->v.origin[1];
    return dx*dx+dy*dy<=ground_radius*ground_radius;
}
static int in_world(const float *o,const float *mi,const float *ma){
    return (o[2]+mi[2]<floor_z-.001f && grounded(o)) || o[0]+ma[0]>wall_x || in_slab(o,mi,ma);
}
/* where the line from START along SEG (0 to 1) enters the box LO..HI: its fraction, -1 a miss; 0 a start inside */
static float seg_box(const float *start,const float *seg,const float *lo,const float *hi){
    float t0=0,t1=1,a,b,tmp;int k;
    for(k=0;k<3;k++){
        if(fabs(seg[k])<1e-9f){if(start[k]<lo[k] || start[k]>hi[k])return -1;continue;}
        a=(lo[k]-start[k])/seg[k];b=(hi[k]-start[k])/seg[k];
        if(a>b){tmp=a;a=b;b=tmp;}
        if(a>t0)t0=a;
        if(b<t1)t1=b;
        if(t0>t1)return -1;
    }
    return t0;
}
static int on_actor(const float *o,const float *mi,const float *ma,edict_t *pass){
    int i,k;edict_t *e;
    for(i=1;i<sv.num_edicts;i++){
        e=&edicts[i];
        if(e==pass || e->free || e->v.solid!=SOLID_SLIDEBOX)continue;
        for(k=0;k<3;k++)if(o[k]+ma[k]<=e->v.origin[k]+e->v.mins[k] || o[k]+mi[k]>=e->v.origin[k]+e->v.maxs[k])break;
        if(k==3)return 1;
    }
    return 0;
}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t t;memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(end,t.endpos);moves++;
    if(same3(start,end)){                               /* a position test */
        if(in_world(start,mins,maxs) || (type!=MOVE_NOMONSTERS && on_actor(start,mins,maxs,pass)))t.startsolid=t.allsolid=1;
        return t;
    }
    if(!mins[0] && !maxs[0]){                           /* the line from the being: the wall stops it (a start a little
                                                         * in the floor leaves it, as a hull trace does), and the slab */
        float seg[3],f;
        assert(type==MOVE_NOMONSTERS);
        if(end[0]>wall_x){t.fraction=(wall_x-start[0])/(end[0]-start[0]);t.endpos[0]=wall_x;}
        VectorSubtract(end,start,seg);
        if(slab_on && (f=seg_box(start,seg,slab_lo,slab_hi))>=0 && f<t.fraction){
            int k;t.fraction=f;for(k=0;k<3;k++)t.endpos[k]=start[k]+f*seg[k];}
        return t;
    }
    assert(start[0]==end[0] && start[1]==end[1] && end[2]<start[2]);   /* a drop straight down */
    if(in_world(start,mins,maxs)){t.startsolid=t.allsolid=1;t.fraction=0;VectorCopy(start,t.endpos);return t;}
    if(type!=MOVE_NOMONSTERS){                          /* the top of an actor under the dropping box (PASS excepted) */
        int i;edict_t *e,*hit=NULL;float top,best=-1e9f;
        for(i=1;i<sv.num_edicts;i++){
            e=&edicts[i];
            if(e==pass || e->free || e->v.solid!=SOLID_SLIDEBOX)continue;
            if(start[0]+maxs[0]<=e->v.origin[0]+e->v.mins[0] || start[0]+mins[0]>=e->v.origin[0]+e->v.maxs[0] ||
               start[1]+maxs[1]<=e->v.origin[1]+e->v.mins[1] || start[1]+mins[1]>=e->v.origin[1]+e->v.maxs[1])continue;
            top=e->v.origin[2]+e->v.maxs[2];
            if(top<=start[2]+mins[2]+.001f && top>=end[2]+mins[2] && top>best){best=top;hit=e;}
        }
        if(hit && best>=floor_z){
            t.fraction=(start[2]+mins[2]-best)/(start[2]-end[2]);t.endpos[2]=best-mins[2];t.plane.normal[2]=1;t.ent=hit;
            return t;
        }
    }
    /* the slab's top under the dropping box: the map's floor there (the world, as the floor below) */
    if(slab_on && start[0]+maxs[0]>slab_lo[0] && start[0]+mins[0]<slab_hi[0] && start[1]+maxs[1]>slab_lo[1] &&
       start[1]+mins[1]<slab_hi[1] && slab_hi[2]<=start[2]+mins[2]+.001f && slab_hi[2]>=end[2]+mins[2]){
        t.fraction=(start[2]+mins[2]-slab_hi[2])/(start[2]-end[2]);t.endpos[2]=slab_hi[2]-mins[2];t.plane.normal[2]=1;
        return t;
    }
    if(end[2]+mins[2]<floor_z && grounded(start)){
        t.fraction=(start[2]+mins[2]-floor_z)/(start[2]-end[2]);t.endpos[2]=floor_z-mins[2];t.plane.normal[2]=1;
    }
    return t;
}
static int links;
void SV_LinkEdict(edict_t *e,qboolean touch){(void)e;(void)touch;links++;}

/* ---- the scene's loads, the console, the commands */
static int pending,room_loads,map_teleports;static char room_asked[32];static float room_arrival[3];
int AW_SceneStarting(void){return pending;}
int AW_SceneLoadRoom(const char *map,const float *arrival,float yaw){
    (void)yaw;room_loads++;snprintf(room_asked,sizeof(room_asked),"%s",map);VectorCopy(arrival,room_arrival);pending=1;
    return 1;
}
/* outdoors: the global point is the loaded map's local one; the teleport moves the player there, no load */
int AW_WorldToSource(const char *name,const float *local,float *world){(void)name;VectorCopy(local,world);return 1;}
int AW_MapTeleportAt(const float *point,int use_height){
    (void)use_height;map_teleports++;VectorCopy(point,player->v.origin);player->v.origin[2]-=player->v.mins[2];return 1;
}
static char console[8192];
void Con_Printf(char *f,...){va_list v;size_t n=strlen(console);va_start(v,f);
    if(n<sizeof(console)-256)vsnprintf(console+n,sizeof(console)-n,f,v);
    va_end(v);}
void Con_DPrintf(char *f,...){(void)f;}
static int count(const char *text){int n=0;const char *p=console;while((p=strstr(p,text))!=NULL){n++;p++;}return n;}
static char queued[512];
void Cbuf_AddText(char *s){snprintf(queued+strlen(queued),sizeof(queued)-strlen(queued),"%s",s);}
static xcommand_t arrive_command,tp_id_command,tp_id_report;
void Cmd_AddCommand(char *name,xcommand_t f){
    if(!strcmp(name,"aw_tp_being_arrive"))arrive_command=f;
    if(!strcmp(name,"aw_tp_id"))tp_id_command=f;
    if(!strcmp(name,"aw_tp_id_report"))tp_id_report=f;
}
/* the command line's words (Cmd_TokenizeString's view): split at spaces, "quoted words" one word */
static char line[160];static char *argv_[16];static int argc_;
int Cmd_Argc(void){return argc_;}
char *Cmd_Argv(int i){static char empty[1];return i>=0 && i<argc_?argv_[i]:empty;}
static void command(const char *text){
    char *s;argc_=0;snprintf(line,sizeof(line),"%s",text);
    for(s=line;*s && argc_<16;){
        while(*s==' ')*s++=0;
        if(!*s)break;
        if(*s=='"'){argv_[argc_++]=++s;while(*s && *s!='"')s++;if(*s)*s++=0;continue;}
        argv_[argc_++]=s;while(*s && *s!=' ')s++;
    }
}
/* ---- what dbg tp id asks of the rest of the engine */
client_state_t cl;keydest_t key_dest=key_game;double realtime;int (*aw_cstrip_open_now)(void);
int AW_SourceToWorld(const char *name,const float *world,float *local){(void)name;VectorCopy(world,local);return 1;}
static char room_cell[64];
int AW_HudPlayerCell(long *x,long *y,char *id,int size,const char **region){
    *region=NULL;if(size>0)id[0]=0;
    if(strstr(sv.name,"-chim")){*x=(long)floor(player->v.origin[0]/8192);*y=(long)floor(player->v.origin[1]/8192);
        *region="Bitter Coast Region";return 1;}
    snprintf(id,size,"%s",room_cell);return 2;
}
float AW_ActivateDistance(void){return 48;}
/* the drawn box of one room placement (chim_room.c ChimRoom_RayRef): reference BOX_REF, BOX_LO..BOX_HI */
static unsigned box_ref;static float box_lo[3],box_hi[3];static int box_rays;
static float room_ray(unsigned reference,const float *eye,const float *dir){
    float lo=0,hi=1e9f,t0,t1,tmp;int k;
    box_rays++;
    if(reference!=box_ref)return -1;
    for(k=0;k<3;k++){
        if(fabs(dir[k])<1e-9f){if(eye[k]<box_lo[k] || eye[k]>box_hi[k])return -1;continue;}
        t0=(box_lo[k]-eye[k])/dir[k];t1=(box_hi[k]-eye[k])/dir[k];
        if(t0>t1){tmp=t0;t0=t1;t1=tmp;}
        if(t0>lo)lo=t0;
        if(t1<hi)hi=t1;
        if(lo>hi)return -1;
    }
    return lo;
}
float (*aw_room_ray)(unsigned reference,const float *eye,const float *dir)=room_ray;
static int focus_now;static const char *target_now;
int AW_SceneFocusKind(void){return focus_now;}
const char *AW_SceneTargetName(void){return target_now;}
/* aw_inventory.c (INTERACT-AIMS-UNMEASURED-PLACED-POINT-74): the box the use key's focus itself tests for placement
 * FOCUS_REF (an oriented box: its middle and three half axes, as focus_board_axis holds them), no model drawn by the
 * placed list, and the name of the placed row the focus aims at */
static unsigned focus_ref;static float focus_centre[3],focus_axis[3][3];static int focus_asks;
int AW_PlacedBoxRef(unsigned reference,float centre[3],float axis[3][3]){
    focus_asks++;
    if(!focus_ref || reference!=focus_ref)return 0;
    memcpy(centre,focus_centre,sizeof(focus_centre));memcpy(axis,focus_axis,sizeof(focus_axis));
    return 1;
}
/* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74 (aw_hinged_door.c AW_HingedDoorBox): hinged door LEAF_REF of this map by its
 * leaf as it stands now (an oriented box, as AW_PlacedBoxRef's); 0 for every other reference */
static unsigned leaf_ref;static float leaf_centre[3],leaf_axis[3][3];static int leaf_asks;
int AW_HingedDoorBox(unsigned reference,float centre[3],float axis[3][3]){
    leaf_asks++;
    if(!leaf_ref || reference!=leaf_ref)return 0;
    memcpy(centre,leaf_centre,sizeof(leaf_centre));memcpy(axis,leaf_axis,sizeof(leaf_axis));
    return 1;
}
/* where the ray from EYE along the unit DIR enters the box LO..HI (map units), -1 a miss, 0 the eye inside it */
static float ray_box(const float *eye,const float *dir,const float *lo,const float *hi){
    float seg[3],f;int k;
    for(k=0;k<3;k++)seg[k]=dir[k]*4096;
    return (f=seg_box(eye,seg,lo,hi))<0?-1:f*4096;
}
/* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74: the scene's placements as boxes LO..HI with their references: an item the
 * placed list draws (DRAWN 1: its model, which AW_PlacedRayRef measures) or a room's container (an urn: aimed at by its
 * placement box); neither stops a line of the map (SV_Move) */
typedef struct {unsigned ref;float lo[3],hi[3];int drawn;} thing_t;
static thing_t things[4];static int thing_count;
static void thing(unsigned ref,float x0,float y0,float z0,float x1,float y1,float z1,int drawn){
    thing_t *t=&things[thing_count++];
    assert(thing_count<=4);
    t->ref=ref;t->lo[0]=x0;t->lo[1]=y0;t->lo[2]=z0;t->hi[0]=x1;t->hi[1]=y1;t->hi[2]=z1;t->drawn=drawn;
}
float AW_PlacedRayRef(unsigned reference,const float *eye,const float *dir){
    int i;
    for(i=0;i<thing_count;i++)if(things[i].drawn && things[i].ref==reference)return ray_box(eye,dir,things[i].lo,things[i].hi);
    return -1;
}
static const char *aim_name="";
const char *AW_PlacedAimName(void){return aim_name;}
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: the loaded map's own placements (chim_room.c ChimPlace_Find through
 * aw_inspect.h aw_chim_place_find): with MAP_ON the map has placements to look through, MAP_CHUNKS of them read; MAP_AT
 * the one it holds (its reference either numbering), in the session's units (identity with the global ones here) */
static int map_on,map_finds;static long map_chunks;static aw_chim_found_t map_at;
static int place_find(unsigned reference,aw_chim_found_t *out){
    map_finds++;
    memset(out,0,sizeof(*out));
    if(!map_on)return 0;
    out->searched=1;out->room=map_at.room;out->chunks=map_chunks;out->reads=2*map_chunks;
    if(!map_at.ref || (reference!=map_at.ref && AW_InteractRefOther(reference)!=map_at.ref))return 0;
    *out=map_at;out->searched=1;out->chunks=map_chunks;out->reads=2*map_chunks;
    return 1;
}
int (*aw_chim_place_find)(unsigned reference,aw_chim_found_t *out)=place_find;
static void map_holds(unsigned ref,unsigned pid,const char *name,int room,float x0,float y0,float z0,float x1,float y1,
                      float z1){
    memset(&map_at,0,sizeof(map_at));map_on=1;map_chunks=room?0:9;
    map_at.ref=ref;map_at.pid=pid;map_at.model=5;map_at.room=room;snprintf(map_at.name,sizeof(map_at.name),"%s",name);
    map_at.mins[0]=x0;map_at.mins[1]=y0;map_at.mins[2]=z0;map_at.maxs[0]=x1;map_at.maxs[1]=y1;map_at.maxs[2]=z1;
    map_at.origin[0]=(x0+x1)*.5f;map_at.origin[1]=(y0+y1)*.5f;map_at.origin[2]=z0;
}
/* the focus box: its middle, its half extents, turned DEGREES about the vertical (the image's quaternion of a placement
 * turned about z) */
static void set_box(float x,float y,float z,float hx,float hy,float hz,float degrees){
    float a=degrees*3.14159265358979f/180,c=(float)cos(a),s=(float)sin(a);
    focus_centre[0]=x;focus_centre[1]=y;focus_centre[2]=z;
    focus_axis[0][0]=c*hx;focus_axis[0][1]=s*hx;focus_axis[0][2]=0;
    focus_axis[1][0]=-s*hy;focus_axis[1][1]=c*hy;focus_axis[1][2]=0;
    focus_axis[2][0]=0;focus_axis[2][1]=0;focus_axis[2][2]=hz;
}
static int dialogue_open;
int AW_DialWindowActive(void){return dialogue_open;}
int AW_MsgBoxActive(void){return 0;}
int AW_WorldUIActive(void){return 0;}
const char *AW_WorldUIName(void){return "";}
int AW_ReaderActive(void){return 0;}
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);}
static aw_reset_fn reset;
int AW_ResetRegister(const char *name,aw_reset_fn fn,aw_reset_digest_fn digest){(void)name;(void)digest;reset=fn;return 1;}
int AW_ListBoxActive(void){return 0;}
int AW_ListBoxOpen(const aw_listbox_spec_t *s){(void)s;return 0;}
void Sys_Error(char *f,...){(void)f;abort();}

/* ---- the use key's focus (aw_scene.c AW_SceneFocusFrom, DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74), modelled here
 * apart from aw_tpplaces.c: from the eye of a player standing at ORIGIN, along the view ANGLES, the placement whose box
 * the ray meets first within the use reach (48), the eye outside it; the map met more than 6 units before it hides it
 * (the focus's own clear line, aw_inventory.c placed_target). The boxes: the scene's things, and when ROWS_HOLD the use
 * key's own box (focus_ref), else the room placement box (box_ref). FOCUS_READ 0: no focus to read now (-1). */
static int rows_hold,focus_read=1,focus_from_asks;
/* Quake's forward of a view (pitch positive down, yaw 0 east) */
static void forward_of(const float *angles,float *f){
    float pitch=angles[0]*3.14159265358979f/180,yaw=angles[1]*3.14159265358979f/180;
    f[0]=(float)(cos(pitch)*cos(yaw));f[1]=(float)(cos(pitch)*sin(yaw));f[2]=(float)-sin(pitch);
}
/* where the ray from EYE along F enters the use key's own box (focus_centre, focus_axis): -1 a miss, 0 the eye inside */
static float ray_focus_box(const float *eye,const float *f){
    float d[3],u[3],lo=0,hi=1e9f,len,o,v,t0,t1,tmp;int k,a;
    for(a=0;a<3;a++)d[a]=eye[a]-focus_centre[a];
    for(k=0;k<3;k++){
        len=(float)sqrt(focus_axis[k][0]*focus_axis[k][0]+focus_axis[k][1]*focus_axis[k][1]+focus_axis[k][2]*focus_axis[k][2]);
        for(a=0;a<3;a++)u[a]=focus_axis[k][a]/len;
        o=d[0]*u[0]+d[1]*u[1]+d[2]*u[2];v=f[0]*u[0]+f[1]*u[1]+f[2]*u[2];
        if(fabs(v)<1e-9f){if(o<-len || o>len)return -1;continue;}
        t0=(-len-o)/v;t1=(len-o)/v;
        if(t0>t1){tmp=t0;t0=t1;t1=tmp;}
        if(t0>lo)lo=t0;
        if(t1<hi)hi=t1;
        if(lo>hi)return -1;
    }
    return lo;
}
/* the map along the ray from EYE along F within REACH: the floor, the wall, the slab (REACH + 1 none) */
static float map_hit(const float *eye,const float *f,float reach){
    float best=reach+1,t,seg[3];int k;
    if(f[2]<0 && (t=(floor_z-eye[2])/f[2])>=0 && t<best)best=t;
    if(f[0]>0 && (t=(wall_x-eye[0])/f[0])>=0 && t<best)best=t;
    for(k=0;k<3;k++)seg[k]=f[k]*reach;
    if(slab_on && (t=seg_box(eye,seg,slab_lo,slab_hi))>=0 && t*reach<best)best=t*reach;
    return best;
}
static void focus_take(float d,unsigned ref,float wall,float *best,unsigned *aimed){
    if(d>0 && d<*best && !(wall<d-6)){*best=d;*aimed=ref;}
}
int AW_SceneFocusFrom(const float *origin,const float *angles,unsigned *reference,edict_t **actor);
int AW_SceneFocusFrom(const float *origin,const float *angles,unsigned *reference,edict_t **actor){
    float eye[3],f[3],wall,best=48;unsigned aimed=0;int i;
    focus_from_asks++;
    if(reference)*reference=0;
    if(actor)*actor=NULL;
    if(!focus_read)return -1;
    VectorCopy(origin,eye);eye[2]+=player->v.view_ofs[2];forward_of(angles,f);
    wall=map_hit(eye,f,48);
    for(i=0;i<thing_count;i++)focus_take(ray_box(eye,f,things[i].lo,things[i].hi),things[i].ref,wall,&best,&aimed);
    if(rows_hold && focus_ref)focus_take(ray_focus_box(eye,f),focus_ref,wall,&best,&aimed);   /* its own box first */
    else if(rows_hold && box_ref)focus_take(ray_box(eye,f,box_lo,box_hi),box_ref,wall,&best,&aimed);
    if(reference)*reference=aimed;
    return aimed?AW_FOCUS_THING:AW_FOCUS_NONE;
}
/* aw_inventory.c: the scene's focus rows hold REFERENCE (its things; with ROWS_HOLD the measured boxes' too) */
int AW_PlacedFocusHolds(unsigned reference);
int AW_PlacedFocusHolds(unsigned reference){
    int i;
    for(i=0;i<thing_count;i++)if(things[i].ref==reference)return 1;
    return rows_hold && reference && (reference==focus_ref || reference==box_ref);
}
/* the placement the use key's focus holds from where the player stands, with his view: 0 none */
static unsigned focus_here(void){
    unsigned ref=0;
    return AW_SceneFocusFrom(player->v.origin,player->v.v_angle,&ref,NULL)==AW_FOCUS_THING?ref:0;
}

/* ---- the image's table (id1/tp-places.lut, version 3) with the list's creature rows */
static unsigned char table[AW_TP_HEADER+3*AW_TP_ROW3];
static void put32(unsigned char *p,long v){unsigned long u=(unsigned long)v;p[0]=(unsigned char)(u>>24);p[1]=(unsigned char)(u>>16);p[2]=(unsigned char)(u>>8);p[3]=(unsigned char)u;}
static void row(int i,const char *name,const char *map,const char *id,long x,long y,long z){
    unsigned char *r=table+AW_TP_HEADER+i*AW_TP_ROW3;
    strcpy((char *)r,name);put32(r+AW_TP_NAME,x);put32(r+AW_TP_NAME+4,y);put32(r+AW_TP_NAME+8,z);
    r[AW_TP_NAME+12]=(id[0]?AW_TP_BEING:0)|AW_TP_HAS_Z|AW_TP_ROOM;
    strcpy((char *)r+AW_TP_NAME+16,map);strcpy((char *)r+AW_TP_NAME+16+AW_TP_MAP,id);
}
/* ---- the id table (id1/tp-ids.lut, AWTI 1: tools/tp_places_lut.py id_table), its ids in the A-Z folded order */
typedef struct {const char *id;int kind,layer;const char *map;long x,y,z;unsigned long ref;} placed_t;
static const placed_t placed[]={
    {"barrel_01",AW_TPI_CONTAINER,0,"",400,-300,120,7001},
    /* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74: the Seyda Neen lighthouse's skill book (its reference in the game),
     * the Veloth Ancestral Tomb's scroll of the First Barrier */
    {"bookskill_unarmored1",AW_TPI_ITEM,0,"lighthouse",44,44,-40,483473},
    {"Caius Cosades",AW_TPI_PERSON,0,"bmcaius",-9,-48,18,7002},
    {"chest_small_01",AW_TPI_CONTAINER,0,"bmcaius",60,-20,18,7003},
    {"fargoth",AW_TPI_PERSON,0,"",-200,-300,120,7004},
    {"imperial guard",AW_TPI_PERSON,0,"",9000,-16500,120,7005},     /* three copies: two outdoors, one in a room */
    {"imperial guard",AW_TPI_PERSON,0,"",-9500,2000,120,7006},
    {"imperial guard",AW_TPI_PERSON,0,"bmcaius",40,40,18,7007},
    /* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: Andrano Ancestral Tomb's hinged door, placed at its hinge */
    {"in_velothismall_ndoor_01",AW_TPI_DOOR,0,"ri8c361151ce",656,1217,3312,332329},
    {"mudcrab",AW_TPI_CREATURE,2,"",600,-200,120,7008},
    /* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, BAR-FLAP-MELDOR-NO-FOCUS-74: a bar's flap in the room (its placed point
     * its hinge), a tall stone outdoors (its placed point its middle), a stump outdoors (its placed point under the
     * ground) */
    {"pub_flap",AW_TPI_ACTIVATOR,0,"bmcaius",38,73,23,7011},
    {"sc_firstbarrier",AW_TPI_ITEM,0,"ri39b6e74785",63,-1456,435,388910},
    {"stone_erlendr",AW_TPI_ACTIVATOR,2,"",63,185,316,7013},
    {"stump_hollow",AW_TPI_CONTAINER,0,"",-370,176,-53,7014},
};
#define PLACED ((int)(sizeof(placed)/sizeof(placed[0])))
#define IDS 12
static const char *const maps[]={"","bmcaius","lighthouse","ri39b6e74785","ri8c361151ce"};   /* map 0 is "": outdoors */
#define MAPS ((int)(sizeof(maps)/sizeof(maps[0])))
static unsigned char ids[AW_TPI_HEADER+IDS*AW_TPI_ID_ROW+MAPS*AW_TPI_MAP_ROW+PLACED*AW_TPI_PLACE_ROW];static int ids_on;
static int map_index(const char *map){int m;for(m=0;m<MAPS && strcmp(maps[m],map);m++){}assert(m<MAPS);return m;}
static void make_ids(void){
    unsigned char *at=ids+AW_TPI_HEADER;int i,n=0,first;
    memset(ids,0,sizeof(ids));memcpy(ids,"AWTI\0\1\0\0",8);
    for(i=0;i<PLACED;i=first){
        for(first=i;first<PLACED && !Q_strcasecmp((char *)placed[first].id,(char *)placed[i].id);first++){}
        strcpy((char *)at,placed[i].id);put32(at+AW_TP_ID,i);put32(at+AW_TP_ID+4,first-i);at+=AW_TPI_ID_ROW;n++;
    }
    assert(n==IDS);
    put32(ids+8,n);put32(ids+12,PLACED);put32(ids+16,MAPS);
    for(i=0;i<MAPS;i++,at+=AW_TPI_MAP_ROW)strcpy((char *)at,maps[i]);
    for(i=0;i<PLACED;i++,at+=AW_TPI_PLACE_ROW){
        at[1]=(unsigned char)map_index(placed[i].map);at[2]=(unsigned char)placed[i].kind;at[3]=(unsigned char)placed[i].layer;
        put32(at+4,placed[i].x);put32(at+8,placed[i].y);put32(at+12,placed[i].z);put32(at+16,(long)placed[i].ref);
    }
    assert(at==ids+sizeof(ids));
}
int COM_FOpenFile(char *name,FILE **f){
    *f=NULL;
    if(!strcmp(name,"tp-ids.lut") && ids_on){
        *f=tmpfile();assert(*f);fwrite(ids,1,sizeof(ids),*f);rewind(*f);
        return (int)sizeof(ids);
    }
    if(strcmp(name,"tp-places.lut"))return -1;
    *f=tmpfile();assert(*f);fwrite(table,1,sizeof(table),*f);rewind(*f);
    return (int)sizeof(table);
}

/* ---- the checks */
static void arrive_room(void){pending=0;aw_tp_being_arrive();}   /* AW_SceneSpawn: the room has arrived */
static void tick(double seconds){sv.time+=seconds;aw_tp_being_tick();}
static float flat(const float *a,const float *b){float dx=a[0]-b[0],dy=a[1]-b[1];return (float)sqrt(dx*dx+dy*dy);}
/* the player beside BEING: 40 to 88 units off it, his box's bottom on the floor, clear of the map and every actor,
 * facing it */
static void beside(edict_t *being){
    float d=flat(player->v.origin,being->v.origin);
    assert(d>=39.9f && d<=88.1f);
    assert(fabs(player->v.origin[2]+player->v.mins[2]-floor_z)<.01f);
    assert(!in_world(player->v.origin,player->v.mins,player->v.maxs));
    assert(!on_actor(player->v.origin,player->v.mins,player->v.maxs,player));
    assert(fabs(player->v.angles[1]-AW_TpFacingYaw(player->v.origin,being->v.origin))<.01f);
    assert(player->v.angles[0]==0 && player->v.angles[2]==0 && player->v.fixangle==1);
    assert(player->v.v_angle[1]==player->v.angles[1]);
    assert(same3(player->v.origin,player->v.oldorigin));
}

/* a scene without the being (where a teleport starts from) */
static void elsewhere(void){scene("seyda-chim",100,200,300);floor_z=0;wall_x=1e9f;}

/* ---- dbg tp id */
static void tp_id(const char *words){char text[160];snprintf(text,sizeof(text),"aw_tp_id %s",words);command(text);tp_id_command();}
static float eye_z(void){return player->v.origin[2]+player->v.view_ofs[2];}
/* beside BEING as beside() says, within the talk reach of the middle of its box, the view tilted to that middle */
static void beside_tilted(edict_t *being){
    float eye[3],middle[3],half=being->v.maxs[0]>being->v.maxs[1]?being->v.maxs[0]:being->v.maxs[1];
    float d=flat(player->v.origin,being->v.origin);
    VectorCopy(player->v.origin,eye);eye[2]=eye_z();
    VectorCopy(being->v.origin,middle);middle[2]+=(being->v.mins[2]+being->v.maxs[2])*.5f;
    assert(d>=39.9f && d<=88.1f);
    assert(fabs(player->v.origin[2]+player->v.mins[2]-floor_z)<.01f);
    assert(!in_world(player->v.origin,player->v.mins,player->v.maxs));
    assert(!on_actor(player->v.origin,player->v.mins,player->v.maxs,player));
    assert(AW_TpReach(eye,middle,half)<=72-4);
    assert(fabs(player->v.angles[1]-AW_TpFacingYaw(eye,middle))<.01f);
    assert(fabs(player->v.angles[0]-AW_TpPitch(eye,middle))<.01f && player->v.angles[0]>5);   /* looks down to him */
    assert(player->v.angles[2]==0 && player->v.fixangle==1 && player->v.v_angle[0]==player->v.angles[0]);
}
/* the view as the debug HUD's LOCAL XYZ row writes it (aw_hud.c compass_heading: the compass point of 90 - yaw, the
 * heading, the tilt), as the arrival line ends: "facing W 270 P:19" */
static const char *hud_view(const float *angles){
    static char out[40];static const char *const words[8]={"N","NE","E","SE","S","SW","W","NW"};
    float y=90-angles[1];long h;
    while(y<0)y+=360;
    while(y>=360)y-=360;
    h=(long)y;
    snprintf(out,sizeof(out),", facing %s %03ld P:%ld\n",words[((h+22)/45)&7],h,(long)angles[0]);
    return out;
}
/* within the activation reach (48) of CENTRE, on the floor, clear of the map, facing and tilted to CENTRE */
static void in_reach(const float *centre,float half_width){
    float eye[3];
    VectorCopy(player->v.origin,eye);eye[2]=eye_z();
    assert(AW_TpReach(eye,centre,half_width)<=48-4);
    assert(flat(player->v.origin,centre)>=half_width+player->v.maxs[0]);      /* not standing in it */
    assert(fabs(player->v.origin[2]+player->v.mins[2]-floor_z)<.01f);
    assert(!in_world(player->v.origin,player->v.mins,player->v.maxs));
    assert(fabs(player->v.angles[1]-AW_TpFacingYaw(eye,centre))<.01f);
    assert(fabs(player->v.angles[0]-AW_TpPitch(eye,centre))<.01f);
    assert(player->v.fixangle==1 && player->v.v_angle[1]==player->v.angles[1]);
}
int AW_TpIdBusy(unsigned long *runs);   /* aw_tpplaces.c, for dbg goto and interact (DBG-INTERACT-ROUTES-73) */
/* an object with no box of it in the scene: the arrival line's words */
#define NO_BOX "; no box of it in this scene (not the use key's own box, a room placement or a drawn model): aimed at " \
               "its placed point\n"
/* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74: where the view from the player's eye along his view angles enters the focus
 * box (focus_centre, focus_axis): the ray the use key's focus casts against a named activator's or an exterior
 * container's box (aw_inventory.c placed_target, focus_board_ray: the eye outside it, within the reach). -1 a miss, 0
 * the eye inside it. Worked out here apart from aw_listbox_rules.c AW_BoxAim. */
static float view_meets_box(void){
    float eye[3],f[3],d[3],u[3],lo=0,hi=1e9f,len,o,v,t0,t1,tmp,pitch,yaw;int k,a;
    VectorCopy(player->v.origin,eye);eye[2]=eye_z();
    pitch=player->v.angles[0]*3.14159265358979f/180;yaw=player->v.angles[1]*3.14159265358979f/180;
    f[0]=(float)(cos(pitch)*cos(yaw));f[1]=(float)(cos(pitch)*sin(yaw));f[2]=(float)-sin(pitch);   /* Quake's forward */
    for(a=0;a<3;a++)d[a]=eye[a]-focus_centre[a];
    for(k=0;k<3;k++){
        len=(float)sqrt(focus_axis[k][0]*focus_axis[k][0]+focus_axis[k][1]*focus_axis[k][1]+focus_axis[k][2]*focus_axis[k][2]);
        for(a=0;a<3;a++)u[a]=focus_axis[k][a]/len;
        o=d[0]*u[0]+d[1]*u[1]+d[2]*u[2];v=f[0]*u[0]+f[1]*u[1]+f[2]*u[2];
        if(fabs(v)<1e-9f){if(o<-len || o>len)return -1;continue;}
        t0=(-len-o)/v;t1=(len-o)/v;
        if(t0>t1){tmp=t0;t0=t1;t1=tmp;}
        if(t0>lo)lo=t0;
        if(t1<hi)hi=t1;
        if(lo>hi)return -1;
    }
    return lo;
}
/* the player on the floor, clear of the map, his eye outside the focus box and the view meeting it within the use
 * reach less 4 (the spot's own margin) */
static void faces_box(void){
    float hit=view_meets_box();
    assert(fabs(player->v.origin[2]+player->v.mins[2]-floor_z)<.01f);
    assert(!in_world(player->v.origin,player->v.mins,player->v.maxs));
    assert(hit>0 && hit<=48-4);
    assert(player->v.fixangle==1 && player->v.v_angle[0]==player->v.angles[0] && player->v.v_angle[1]==player->v.angles[1]);
}
/* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, BAR-FLAP-MELDOR-NO-FOCUS-74: an object measured by the box the use key's
 * focus itself tests (aw_inventory.c AW_PlacedBoxRef), in a room as outdoors, and faced at that box's point nearest the
 * eye. Before the fix, outdoors nothing was measured (each was aimed at its placed point) and a room's object by its
 * room placement box: every check here fails on that code. */
static void focus_box_checks(void){
    int n;
    /* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74: the scene's use key rows hold each of these, so each spot taken is
     * also one whose use key focus is the object (nothing stands in front of them here) */
    rows_hold=1;focus_from_asks=0;
    /* Balmora, Meldor: Armorer (map bmmeldor, Interior, base game): the bar's flap (Active_De_Bar_Door 2 of 11,
     * reference 41661). A mover: its room placement box is the cube round its hinge (its placed point, 38 73) that
     * holds every pose (chim_room.c TurnPlace), so the old measure's middle was the hinge, which the flap only touches;
     * the focus meets the flap's own board, the image's box (152 251 70 of the original, a quarter: 38 62.75; 16 by 20.6
     * by 1.25 units, lying flat), here at a counter's height over the floor */
    console[0]=0;queued[0]=0;elsewhere();n=room_loads;
    box_ref=7011;box_lo[0]=38-22;box_lo[1]=73-22;box_lo[2]=23-22;box_hi[0]=38+22;box_hi[1]=73+22;box_hi[2]=23+22;
    focus_ref=7011;set_box(38,62.75f,23.5f,8.01f,10.3f,.625f,0);
    tp_id("pub_flap use");
    assert(room_loads==n+1 && !strcmp(room_asked,"bmcaius"));
    scene("bmcaius",80,110,40);floor_z=0;wall_x=1e9f;realtime=400;key_dest=key_game;
    focus_asks=0;box_rays=0;arrive_room();
    assert(focus_asks>=1 && box_rays==0);           /* the focus's own box first: the room's cube never asked */
    assert(count("Teleport: in reach of pub_flap (")==1);
    assert(count("dbg tp id: facing activator pub_flap (reference 7011, its box measured) at 38 62 23,"));   /* not 38 73 */
    assert(count("(use reach 48); the box: the use key's own box\n")==1);
    faces_box();
    /* the use: the focus a thing with no target name (a placed row's): its words name the placed row */
    realtime=400.6;cl.viewangles[0]=player->v.v_angle[0];cl.viewangles[1]=player->v.v_angle[1];
    focus_now=AW_FOCUS_THING;target_now="";aim_name="Bar Door";
    tick(0);
    assert(count("): the focus is an item, plant or object (Bar Door)\n")==1);
    realtime=401.7;tp_id_report();
    assert(count("dbg tp id: used activator pub_flap (reference 7011): now the game, no window, map bmcaius; the focus an "
                 "item, plant or object (Bar Door)\n")==1);
    aim_name="";box_ref=0;
    /* Solstheim, Brodir Grove (map sl0066, Exterior, Bloodmoon): the Stone of Erlendr (Act_BM_stone_erlendr, reference
     * 2111068), its image box 50.8 by 26 by 232 units round 63 185 316, turned 34.4 degrees; its placed point that
     * middle, 43 over the eye of a player on the ground beside it (243.4): the old aim, its placed point, had no spot in
     * reach; now the eye's height on its near face */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,300);floor_z=243.4f;wall_x=1e9f;
    focus_ref=7013;set_box(63,185,316,25.4f,13.0f,116.1f,-34.4f);
    tp_id("stone_erlendr");arrive_command();
    assert(count("Teleport: in reach of stone_erlendr (")==1 && !count("no standing spot"));
    assert(count("dbg tp id: facing activator stone_erlendr (reference 7013, its box measured) at "));
    assert(count("(use reach 48); the box: the use key's own box\n")==1);
    faces_box();
    assert(fabs(player->v.angles[0])<1);           /* level: the eye's height, not its middle 43 over the eye */
    /* Seyda Neen (map seyda, Exterior, base game): the Hollow Treestump (flora_treestump_unique, reference 479183), its
     * image box 134.7 by 69.2 by 140.6 units round -370.25 177 -50.25, turned 103 degrees, its top 20 over the ground
     * (0); its placed point -53, under the ground: the old aim found no spot in reach of it (and the sweep's player
     * stood on the stump, turned down to that point) */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,300);floor_z=0;wall_x=1e9f;
    focus_ref=7014;set_box(-370.25f,177,-50.25f,67.36f,34.58f,70.28f,103.0f);
    tp_id("stump_hollow");arrive_command();
    assert(count("Teleport: in reach of stump_hollow (")==1 && !count("no standing spot"));
    assert(count("dbg tp id: facing container stump_hollow (reference 7014, its box measured) at "));
    assert(count("(use reach 48); the box: the use key's own box\n")==1);
    faces_box();
    assert(player->v.angles[0]>0);                  /* down to its rim */
    assert(focus_here()==7014);
    /* one ask for each of the flap, the stone and the stump (the first spot with a clear line gives its focus), and the
     * one just above */
    assert(focus_from_asks==4 && !count("passed over"));
    focus_ref=0;rows_hold=0;
}
/* DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: a hinged door measured by its leaf as it stands now (aw_hinged_door.c
 * AW_HingedDoorBox), never by its room placement's box: the square the room grows round its hinge to hold every pose,
 * on both sides of the doorway. Andrano Ancestral Tomb (map ri8c361151ce, Interior, base game): the door 332329
 * (in_velothismall_ndoor_01), its hinge at local 656 1217 3312, closed at yaw 90: its leaf x 624..656, y 1215..1217,
 * z 3312..3360, the square x 624..688, y 1185..1249. On the code before, dbg tp id measured the square ("its room
 * placement") and these checks fail on it. */
static void hinged_leaf_checks(void){
    int n;float hit;
    console[0]=0;queued[0]=0;elsewhere();n=room_loads;
    box_ref=332329;box_lo[0]=624;box_lo[1]=1185;box_lo[2]=3312;box_hi[0]=688;box_hi[1]=1249;box_hi[2]=3360;
    leaf_ref=332329;
    leaf_centre[0]=640;leaf_centre[1]=1216;leaf_centre[2]=3336;   /* the hinge plus the turned middle of the model */
    memset(leaf_axis,0,sizeof(leaf_axis));
    leaf_axis[0][1]=1;leaf_axis[1][0]=-16;leaf_axis[2][2]=24;     /* its x (2 thick) along y, its y (32 wide) along -x */
    tp_id("in_velothismall_ndoor_01");
    assert(room_loads==n+1 && !strcmp(room_asked,"ri8c361151ce"));
    scene("ri8c361151ce",700,1300,3340);floor_z=3312;wall_x=1e9f;
    snprintf(room_cell,sizeof(room_cell),"Andrano Ancestral Tomb");
    leaf_asks=0;box_rays=0;arrive_room();
    assert(leaf_asks>=1 && box_rays==0);              /* the leaf first: the room's square never asked */
    assert(count("Teleport: in reach of in_velothismall_ndoor_01 (")==1 && !count("no standing spot"));
    assert(count("(use reach 56); the box: its leaf as it stands now\n")==1);
    assert(!count("the box: its room placement"));
    /* the view from where he stands meets the leaf itself within the door's reach less the spot's margin */
    memcpy(focus_centre,leaf_centre,sizeof(focus_centre));memcpy(focus_axis,leaf_axis,sizeof(focus_axis));
    hit=view_meets_box();
    printf("hinged leaf: player at %.1f %.1f %.1f, facing %.1f tilt %.1f, the leaf %.1f off%c",player->v.origin[0],
           player->v.origin[1],player->v.origin[2],player->v.angles[1],player->v.angles[0],hit,10);
    assert(hit>0 && hit<=56-4);
    assert(fabs(player->v.origin[2]+player->v.mins[2]-floor_z)<.01f);
    leaf_ref=0;box_ref=0;memset(focus_centre,0,sizeof(focus_centre));memset(focus_axis,0,sizeof(focus_axis));
    printf("dbg tp id a hinged door's leaf: ok%c",10);
}
/* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74: an object the use key can aim at gets a standing spot only where the use
 * key's focus, from that spot's eye turned and tilted to the aim point, is the object (aw_scene.c AW_SceneFocusFrom,
 * modelled above). The line test alone let the map or another placement stand within the object's box size before the
 * aim point. On the code before (7b698c2c0) the player stood on the first spot in both places below, the focus there
 * nothing or the urn, and with no spot at all he was stood on the first one too: these checks fail on it. */
static void focus_spot_checks(void){
    int n,asks;float before[3];
    /* Seyda Neen, Lighthouse (map lighthouse, Interior, base game): the skill book bookskill_unarmored1 (reference
     * 483473), measured by its drawn model, at local 44 44 -40 on the slab whose underside the session's still shows;
     * dbg tp id stood the player under its edge on the floor below, local 71 44 -82, facing W 270 P:-44, the book 35
     * from the eye, and dbg interact found the use key's focus nothing there. Here: the slab 8 thick, its top under the
     * book (lying flat, 18 by 12 by 3), its edge 3 units past the book's, the floor 57 under its top; the player comes
     * from the east, so the first spot (73 44 -82) is on the floor below the edge, and the line from its eye to the
     * book's middle meets the slab 13.5 before it, within the box's size (15): the line test passes it */
    console[0]=0;queued[0]=0;elsewhere();n=room_loads;
    thing_count=0;thing(483473,35,38,-41.5f,53,50,-38.5f,1);
    tp_id("bookskill_unarmored1");
    assert(room_loads==n+1 && !strcmp(room_asked,"lighthouse"));
    scene("lighthouse",120,44,-82);floor_z=-98.625f;wall_x=1e9f;
    snprintf(room_cell,sizeof(room_cell),"Seyda Neen, Lighthouse");
    slab_on=1;slab_lo[0]=-100;slab_lo[1]=-100;slab_lo[2]=-49.5f;slab_hi[0]=56;slab_hi[1]=150;slab_hi[2]=-41.5f;
    focus_from_asks=0;arrive_room();asks=focus_from_asks;
    assert(count("Teleport: in reach of bookskill_unarmored1 (")==1 && !count("no standing spot"));
    assert(focus_here()==483473);                   /* the use key's focus from where he stands, with his view: the book */
    assert(fabs(player->v.origin[2]+player->v.mins[2]-slab_hi[2])<.01f);   /* on the slab, over the book's top */
    assert(asks==11);   /* the 5 spots on the floor below it, each from its box's two heights, then the one taken */
    assert(count("dbg tp id: 5 spots in reach with a clear line passed over: the use key's focus there is not "
                 "bookskill_unarmored1 (the last: nothing)\n")==1);
    assert(count("dbg tp id: facing item bookskill_unarmored1 (reference 483473, its box measured)"));
    assert(count("(use reach 48); the box: its drawn model\n")==1);
    assert(count("dbg tp id: at bookskill_unarmored1: map lighthouse, Interior, base game, cell \"Seyda Neen, Lighthouse\""));
    slab_on=0;
    /* Veloth Ancestral Tomb (map ri39b6e74785, Interior, base game): the scroll sc_firstbarrier (reference 388910),
     * measured by its drawn model, at local 63 -1456 435 beside an urn; dbg tp id stood the player at local 89 -1467 451,
     * facing W 292 P:49, and dbg interact found the use key's focus the urn (Urn, E: Open), 37 from the eye. Here: the
     * scroll 8 by 3 by 2 on the floor, an urn (a room's container: its placement box, 10 by 10 by 13.6, which stops no
     * line of the map; its reference made up) beside it on the side the player comes from (east-south-east), on the line
     * from the first spot's eye (85 -1465 451) to the scroll */
    console[0]=0;queued[0]=0;elsewhere();n=room_loads;
    thing_count=0;thing(388910,59,-1457.5f,434.5f,67,-1454.5f,436.5f,1);thing(388911,67.5f,-1465,434.375f,77.5f,-1455,448,0);
    tp_id("sc_firstbarrier");
    assert(room_loads==n+1 && !strcmp(room_asked,"ri39b6e74785"));
    scene("ri39b6e74785",150,-1492,451);floor_z=434.375f;wall_x=1e9f;
    snprintf(room_cell,sizeof(room_cell),"Veloth Ancestral Tomb");
    focus_from_asks=0;arrive_room();asks=focus_from_asks;
    assert(count("Teleport: in reach of sc_firstbarrier (")==1 && !count("no standing spot"));
    assert(focus_here()==388910);                   /* the scroll, not the urn */
    assert(fabs(player->v.origin[2]+player->v.mins[2]-floor_z)<.01f);
    assert(asks==7);    /* the 3 spots the urn stands in front of, each from its box's two heights, then the one taken */
    assert(count("dbg tp id: 3 spots in reach with a clear line passed over: the use key's focus there is not "
                 "sc_firstbarrier (the last: an item, plant or object)\n")==1);
    assert(count("dbg tp id: facing item sc_firstbarrier (reference 388910, its box measured)"));
    /* no spot gives the focus (a case round the scroll whose box every view meets first): nothing moves; the counts say
     * so, the new one included, and the last focus met; the view turned to it from where he stands */
    console[0]=0;queued[0]=0;
    thing_count=0;thing(388910,59,-1457.5f,434.5f,67,-1454.5f,436.5f,1);thing(388911,45,-1475,434.375f,81,-1437,450,0);
    scene("ri39b6e74785",150,-1492,451);floor_z=434.375f;wall_x=1e9f;VectorCopy(player->v.origin,before);
    tp_id("sc_firstbarrier");                       /* in its loaded room: at once, from where he stands */
    assert(same3(player->v.origin,before) && !count("Teleport: in reach of"));
    assert(count("dbg tp id: no standing spot within reach of sc_firstbarrier with a clear line to it (of 48 tried: 0 in "
                 "a wall or a thing, 0 with no floor to stand on, 0 out of reach, 0 with something between, 48 where the "
                 "use key's focus is something else); turned to it from where you stand.\n")==1);
    assert(count("dbg tp id: the use key's focus from the last spot passed over: an item, plant or object\n")==1);
    /* no focus to read now (no game client): the line test alone, said so; the first spot (the urn in front) */
    console[0]=0;queued[0]=0;focus_read=0;
    thing_count=0;thing(388910,59,-1457.5f,434.5f,67,-1454.5f,436.5f,1);thing(388911,67.5f,-1465,434.375f,77.5f,-1455,448,0);
    scene("ri39b6e74785",150,-1492,451);floor_z=434.375f;wall_x=1e9f;
    tp_id("sc_firstbarrier");
    assert(count("Teleport: in reach of sc_firstbarrier (85 -1465 451)\n")==1);
    assert(count("dbg tp id: the use key's focus could not be read now; the spot is taken by the line test alone\n")==1);
    focus_read=1;thing_count=0;
}
static void tp_id_checks(void){
    edict_t *fargoth,*caius;char id[64];long copy;int options,n;float before[3],centre[3];
    char *words[8];unsigned long runs0=0,runs=0;
    make_ids();ids_on=1;
    /* the words */
    {
        static char w0[]="caius",w1[]="Cosades",w2[]="2",w3[]="use",w4[]="GOD",w5[]="0",w6[]="3",w7[]="bogus";
        words[0]=w0;words[1]=w1;words[2]=w2;words[3]=w3;words[4]=w4;
        assert(AW_TpIdArgs(5,words,id,sizeof(id),&copy,&options)==1);
        assert(!strcmp(id,"caius Cosades") && copy==2 && options==(AW_TPID_USE|AW_TPID_GOD));
        assert(AW_TpIdArgs(2,words,id,sizeof(id),&copy,&options)==1 && copy==0 && !options);
        words[2]=w5;assert(!AW_TpIdArgs(3,words,id,sizeof(id),&copy,&options));            /* copy 0 */
        words[2]=w2;words[3]=w6;assert(!AW_TpIdArgs(4,words,id,sizeof(id),&copy,&options)); /* two numbers */
        words[2]=w3;words[3]=w7;assert(!AW_TpIdArgs(4,words,id,sizeof(id),&copy,&options)); /* a word after use */
        words[0]=w3;assert(!AW_TpIdArgs(1,words,id,sizeof(id),&copy,&options));             /* no id */
        assert(!AW_TpIdArgs(0,words,id,sizeof(id),&copy,&options));
    }
    /* the table: found by any case, its copies counted; an id it does not hold */
    {
        FILE *f=tmpfile();long count;aw_tp_place_t r;char named[AW_TP_ID];
        fwrite(ids,1,sizeof(ids),f);
        assert(AW_TpIdsFind(f,0,sizeof(ids),"IMPERIAL GUARD",&count,named)==5 && count==3);
        assert(!strcmp(named,"imperial guard"));
        assert(AW_TpIdsFind(f,0,sizeof(ids),"caius cosades",&count,named)==2 && !strcmp(named,"Caius Cosades"));
        assert(AW_TpIdsFind(f,0,sizeof(ids),"barrel_01",&count,NULL)==0 && count==1);
        assert(AW_TpIdsFind(f,0,sizeof(ids),"mudcrab",&count,NULL)==9 && count==1);   /* after the tomb's door */
        assert(AW_TpIdsFind(f,0,sizeof(ids),"in_velothismall_ndoor_01",&count,NULL)==8 && count==1);
        assert(AW_TpIdsFind(f,0,sizeof(ids),"imperial",&count,named)==-1 && count==0 && !named[0]);
        assert(AW_TpIdsFind(f,0,sizeof(ids),"zzz",&count,NULL)==-1 && AW_TpIdsFind(f,0,sizeof(ids),"aaa",&count,NULL)==-1);
        assert(AW_TpIdsPlace(f,0,sizeof(ids),7,"imperial guard",&r));
        assert(!strcmp(r.map,"bmcaius") && r.x==40 && r.reference==7007 && r.kind==AW_TPI_PERSON);
        assert(r.flags==(AW_TP_HAS_Z|AW_TP_ROOM|AW_TP_BEING));
        assert(AW_TpIdsFind(f,0,sizeof(ids)-1,"fargoth",&count,NULL)==-1);               /* a size that does not add up */
        /* DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74: where the id table puts a record dbg spawn has no base for */
        {
            int kind;long places,rooms;char map[AW_TP_MAP];
            assert(AW_TpIdsWhere(f,0,sizeof(ids),"caius cosades",&kind,&places,&rooms,map));
            assert(kind==AW_TPI_PERSON && places==1 && rooms==1 && !strcmp(map,"bmcaius"));    /* in a room only */
            assert(AW_TpIdsWhere(f,0,sizeof(ids),"imperial guard",&kind,&places,&rooms,map));
            assert(kind==AW_TPI_PERSON && places==3 && rooms==1 && !strcmp(map,"bmcaius"));    /* outdoors as well */
            assert(AW_TpIdsWhere(f,0,sizeof(ids),"fargoth",&kind,&places,&rooms,map));
            assert(kind==AW_TPI_PERSON && places==1 && rooms==0 && !map[0]);
            assert(AW_TpIdsWhere(f,0,sizeof(ids),"barrel_01",&kind,&places,&rooms,map) && kind==AW_TPI_CONTAINER);
            assert(!AW_TpIdsWhere(f,0,sizeof(ids),"zzz",&kind,&places,&rooms,map) && !places && !rooms && !map[0]);
            assert(!AW_TpIdsWhere(f,0,sizeof(ids)-1,"fargoth",&kind,&places,&rooms,map));
        }
        fclose(f);
    }
    /* not found: nothing moves, nothing loads */
    console[0]=0;queued[0]=0;elsewhere();VectorCopy(player->v.origin,before);n=room_loads;
    assert(!AW_TpIdBusy(&runs0));
    tp_id("nobody");
    assert(count("dbg tp id: not found: nobody\n")==1 && room_loads==n && map_teleports==1 && !queued[0]);
    assert(same3(player->v.origin,before));
    /* dbg goto's teleport (aw_interact.c) waits for its own run: every run is counted, a refused one too, and none of
     * these is on its way */
    assert(!AW_TpIdBusy(&runs) && runs==runs0+1);
    tp_id("");assert(count("Usage: dbg tp id"));
    assert(!AW_TpIdBusy(&runs) && runs==runs0+2 && !AW_TpIdBusy(NULL));
    /* Fargoth outdoors, in the scene: beside him at once, tilted to him; where the player stands */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
    fargoth=actor("aw_npc","fargoth",-190,-300,120);
    tp_id("fargoth");
    assert(count("Teleport: beside fargoth (")==1);
    assert(!AW_TpIdBusy(&runs) && runs==runs0+3);              /* there at once: not on its way */
    beside_tilted(fargoth);
    assert(count("dbg tp id: at fargoth: map seyda-chim, Exterior, base game, cell -1,-1 (Bitter Coast Region), local "));
    assert(count(hud_view(player->v.v_angle))==1 && count("dbg tp id: facing person fargoth (reference 7004, its box measured)"));
    /* the HUD's convention itself: yaw 0 points east, 90 north, 180 west; the tilt as it is */
    {float a[2]={19.6f,180};assert(!strcmp(hud_view(a),", facing W 270 P:19\n"));
     a[1]=0;assert(!strcmp(hud_view(a),", facing E 090 P:19\n"));a[1]=-45;assert(!strcmp(hud_view(a),", facing SE 135 P:19\n"));}
    assert(count("(talk reach 72)"));
    /* Caius Cosades in his room, from outdoors: the room loads, beside him on arrival */
    console[0]=0;queued[0]=0;elsewhere();n=room_loads;
    tp_id("caius cosades");
    assert(room_loads==n+1 && !strcmp(room_asked,"bmcaius"));
    assert(AW_TpIdBusy(&runs) && runs==runs0+4);                /* his room loading: on its way */
    scene("bmcaius",-9,-48,40);floor_z=18;wall_x=1e9f;snprintf(room_cell,sizeof(room_cell),"Balmora, Caius Cosades' House");
    caius=actor("aw_npc","caius cosades",-9,-48,18);
    arrive_room();
    assert(count("Teleport: beside Caius Cosades (")==1);
    assert(!AW_TpIdBusy(&runs) && runs==runs0+4);               /* arrived */
    beside_tilted(caius);
    assert(count("dbg tp id: at Caius Cosades: map bmcaius, Interior, base game, cell \"Balmora, Caius Cosades' House\""));
    /* three copies: their list, nothing moves; N picks one; an N past them is refused */
    console[0]=0;queued[0]=0;VectorCopy(player->v.origin,before);n=room_loads;
    tp_id("imperial guard");
    assert(count("dbg tp id: imperial guard has 3 placements; pick one: dbg tp id imperial guard N\n")==1);
    assert(count("  1. person, Exterior cell 1,-3, global 9000 -16500 120 (base game)\n")==1);
    assert(count("  2. person, Exterior cell -2,0, global -9500 2000 120 (base game)\n")==1);
    assert(count("  3. person, map bmcaius, Interior \"Balmora, Caius Cosades' House (interior)\", 40 40 18 (base game)\n")==1);
    assert(same3(player->v.origin,before) && room_loads==n && !queued[0]);
    tp_id("imperial guard 5");
    assert(count("dbg tp id: imperial guard has 3 placements, not 5.\n")==1 && same3(player->v.origin,before));
    tp_id("imperial guard 3");                                 /* his room, loaded again (he is not in it) */
    assert(count("Teleport: imperial guard (3 of 3)\n")==1 && room_loads==n+1);
    arrive_room();
    assert(!count("is not in this scene now"));
    assert(AW_TpIdBusy(NULL));                                  /* waiting for him to join: still on its way */
    for(n=0;n<40;n++)tick(.1);                                  /* not here: after the wait, at his placed point */
    assert(!AW_TpIdBusy(NULL));
    assert(count("Teleport: imperial guard (3 of 3) is not in this scene now; you stand at its place.")==1);
    assert(count("Teleport: in reach of imperial guard (3 of 3) (")==1);
    centre[0]=40;centre[1]=40;centre[2]=18;in_reach(centre,0);
    assert(count(NO_BOX));
    /* a container in a room: measured by its drawn box, in reach of the box's middle */
    console[0]=0;queued[0]=0;elsewhere();n=room_loads;
    box_ref=7003;box_lo[0]=48;box_lo[1]=-28;box_lo[2]=18;box_hi[0]=72;box_hi[1]=-12;box_hi[2]=38;
    tp_id("chest_small_01");
    assert(room_loads==n+1 && !strcmp(room_asked,"bmcaius") && count("Teleport: chest_small_01\n")==1);
    scene("bmcaius",60,-20,40);floor_z=18;wall_x=1e9f;
    box_rays=0;arrive_room();
    assert(box_rays==6);
    centre[0]=60;centre[1]=-20;centre[2]=28;in_reach(centre,12);
    assert(count("Teleport: in reach of chest_small_01 (")==1);
    assert(count("dbg tp id: facing container chest_small_01 (reference 7003, its box measured) at 60 -20 28,"));
    assert(count("(use reach 48); the box: its room placement\n"));
    /* a barrel outdoors with no box of it (none in the image's focus data, no model the placed list draws): its placed
     * point, said so and why */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
    tp_id("barrel_01");
    assert(map_teleports==2 && !strcmp(queued,"aw_tp_being_arrive\n"));
    assert(AW_TpIdBusy(NULL));                                  /* its arrival command still queued */
    arrive_command();
    assert(!AW_TpIdBusy(NULL));
    centre[0]=400;centre[1]=-300;centre[2]=120;in_reach(centre,0);
    assert(count(NO_BOX));
    /* the words: god and vanish on arrival; use when the view is the client's and the game has the keys (it waits
     * while the console is open), through the activate key's own command; its result a second later; photo last */
    console[0]=0;queued[0]=0;elsewhere();realtime=100;key_dest=key_console;
    tp_id("chest_small_01 god vanish use photo");
    scene("bmcaius",60,-20,40);floor_z=18;wall_x=1e9f;
    arrive_room();
    assert(!strcmp(queued,"aw_godmode on\naw_godmode vanish on\n"));
    assert(!AW_TpIdBusy(NULL));                                  /* arrived; its use waits, the teleport does not */
    queued[0]=0;
    tick(0);assert(!queued[0]);                                 /* the settle: nothing yet */
    realtime=100.6;cl.viewangles[0]=player->v.angles[0]+1.2f;cl.viewangles[1]=player->v.angles[1]-360+0.7f;
    tick(0);assert(!queued[0]);                                 /* the console is open: the use waits */
    key_dest=key_game;focus_now=AW_FOCUS_THING;target_now="Small Chest";
    tick(0);
    assert(!strcmp(queued,"+aw_use\n-aw_use\naw_tp_id_report\n"));
    {char text[96];float client_view[2];client_view[0]=cl.viewangles[0];client_view[1]=cl.viewangles[1];
     snprintf(text,sizeof(text),"dbg tp id: use on chest_small_01 (the client's view %s",hud_view(client_view)+9);
     text[strlen(text)-1]=0;assert(count(text)==1);}
    assert(count("): the focus is an item, plant or object (Small Chest)\n")==1);
    queued[0]=0;tick(0);assert(!queued[0]);                     /* used once */
    realtime=101.2;tp_id_report();
    assert(!strcmp(queued,"wait\naw_tp_id_report\n"));          /* read a second after the use, frame by frame */
    queued[0]=0;realtime=101.7;
    tp_id_report();
    assert(count("dbg tp id: used container chest_small_01 (reference 7003): now the game, no window, map bmcaius; "
                 "the focus an item, plant or object (Small Chest)\n")==1);
    /* photo with vanish: the one switch of both, dbg vanish photo (no idle orbit camera, one off; DBG-VANISH-PHOTO-MODE-72) */
    assert(!strcmp(queued,"aw_godmode vanish photo on\n"));
    queued[0]=0;realtime=110;tick(0);tp_id_report();assert(!queued[0]);   /* done: nothing more */
    /* a view that never reaches the client: the use is not run, said so */
    console[0]=0;queued[0]=0;elsewhere();realtime=200;
    tp_id("chest_small_01 use");
    scene("bmcaius",60,-20,40);floor_z=18;wall_x=1e9f;arrive_room();
    cl.viewangles[0]=player->v.angles[0]+30;cl.viewangles[1]=player->v.angles[1];
    realtime=201;tick(0);assert(!queued[0]);
    realtime=203.5;tick(0);
    assert(count("dbg tp id: use not run: the client's view is ")==1 && count(", not the arrival's ")==1 && !queued[0]);
    /* a creature that is not in its scene: after the wait, in reach of its placed point */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
    tp_id("mudcrab");
    arrive_command();
    for(n=0;n<40;n++)tick(.1);
    assert(count("Teleport: mudcrab is not in this scene now; you stand at its place.")==1);
    centre[0]=600;centre[1]=-200;centre[2]=120;in_reach(centre,0);
    assert(count("dbg tp id: at mudcrab: map seyda-chim, Exterior, Bloodmoon, cell "));
    /* no spot anywhere (the being sunk in a floor that rises over it): no free spot beside it, none in reach of its
     * middle either, each spot's refusal counted; the player stays where the teleport put him, turned and tilted to
     * the middle of its box (session r1-g17420: mudcrab 9 left the view as it was). Asked from 300 units off it (a far
     * being with no spot from where he stands is teleported to first: far_being_checks) */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",110,-300,200);floor_z=200;wall_x=1e9f;
    fargoth=actor("aw_npc","fargoth",-190,-300,120);
    focus_from_asks=0;
    tp_id("fargoth");                                           /* in the loaded map: beside him at once, no teleport */
    assert(!queued[0]);
    assert(!focus_from_asks);   /* a being keeps the talk reach rule: the use key's focus is not asked of its spots */
    {float eye[3],middle[3];
     assert(player->v.origin[0]==110 && player->v.origin[1]==-300 && player->v.origin[2]==200);
     VectorCopy(player->v.origin,eye);eye[2]=eye_z();VectorCopy(fargoth->v.origin,middle);middle[2]+=33.25f*.5f;
     assert(fabs(player->v.angles[1]-AW_TpFacingYaw(eye,middle))<.01f && fabs(player->v.angles[0]-AW_TpPitch(eye,middle))<.01f);
     assert(player->v.fixangle==1 && player->v.v_angle[0]==player->v.angles[0] && player->v.v_angle[1]==player->v.angles[1]);}
    assert(count("Teleport: no free spot beside fargoth; you stand where the teleport put you.\n")==1);
    assert(count("dbg tp id: no standing spot within reach of fargoth with a clear line to it (of 48 tried: 48 in a wall "
                 "or a thing, 0 with no floor to stand on, 0 out of reach, 0 with something between); turned to it from "
                 "where you stand.\n")==1);
    assert(count(hud_view(player->v.v_angle))==1 && count("dbg tp id: facing person fargoth (reference 7004, its box measured)"));
    assert(count("(talk reach 72)\n")==1);
    /* a creature in deep water (its square box 100 over the bottom, no floor within reach beside it): a spot over its
     * shell is no floor to stand on (session r2-g17421: mudcrab 9, the player set down on its back at local z 60, in
     * the water at 26 when it moved); none other is in reach, so he stays, turned to it (asked from 300 units off) */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",900,-200,200);floor_z=0;wall_x=1e9f;
    {edict_t *crab=actor("aw_npc","mudcrab",600,-200,100);float eye[3],middle[3];
     crab->v.mins[0]=crab->v.mins[1]=-20;crab->v.maxs[0]=crab->v.maxs[1]=20;crab->v.maxs[2]=20;
     tp_id("mudcrab");
     assert(!queued[0]);
     assert(player->v.origin[0]==900 && player->v.origin[1]==-200 && player->v.origin[2]==200);
     assert(count("Teleport: no free spot beside mudcrab; you stand where the teleport put you.\n")==1);
     assert(!count("Teleport: in reach of mudcrab"));
     /* the four diagonal spots of the nearest ring (radius 32) stand over its shell: no floor; every other one is on the
      * bottom, 80 under its middle: out of reach */
     assert(count("dbg tp id: no standing spot within reach of mudcrab with a clear line to it (of 48 tried: 0 in a wall "
                  "or a thing, 4 with no floor to stand on, 44 out of reach, 0 with something between); turned to it "
                  "from where you stand.\n")==1);
     VectorCopy(player->v.origin,eye);eye[2]=eye_z();VectorCopy(crab->v.origin,middle);middle[2]+=10;
     assert(fabs(player->v.angles[1]-AW_TpFacingYaw(eye,middle))<.01f && fabs(player->v.angles[0]-AW_TpPitch(eye,middle))<.01f);
     assert(count("dbg tp id: facing creature mudcrab (reference 7008, its box measured)"));}
    focus_box_checks();
    hinged_leaf_checks();
    focus_spot_checks();
    /* the list or dbg tp NAME after a dbg tp id: no tilt left over */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
    tp_id("chest_small_01 use");                                /* waits for its room ... */
    fargoth=actor("aw_npc","fargoth",-180,-310,120);
    {aw_tp_place_t r;memset(&r,0,sizeof(r));strcpy(r.name,"Fargoth");strcpy(r.id,"fargoth");
     r.x=-200;r.y=-300;r.z=120;r.flags=AW_TP_BEING|AW_TP_HAS_Z;AW_TpBeingGo(&r);}
    beside(fargoth);assert(!count("dbg tp id: at"));
    pending=0;
    /* an image without the id table: the teleport list's beings */
    ids_on=0;console[0]=0;elsewhere();n=room_loads;
    tp_id("vivec_god");
    assert(room_loads==n+1 && !strcmp(room_asked,"vpi015"));
    tp_id("chest_small_01");
    assert(count("dbg tp id: not found: chest_small_01 (tp-ids.lut is not on this disk; the list's beings only)\n")==1);
    ids_on=1;
}

/* the player within the use reach (48, less the spot's margin 4) of the box LO..HI, on the floor, clear of the map and
 * outside the box, facing and tilted to its point nearest the eye (aw_listbox_rules.c AW_BoxAim, as tpid_aim takes it) */
static void in_reach_of_box(const float *lo,const float *hi){
    float eye[3],centre[3],axis[3][3],aim[3],in;
    AW_BoxFromBounds(lo,hi,centre,axis);
    VectorCopy(player->v.origin,eye);eye[2]=eye_z();
    in=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);
    assert(in>0 && in<=48-4);
    assert(player->v.origin[0]+player->v.maxs[0]<=lo[0] || player->v.origin[0]+player->v.mins[0]>=hi[0] ||
           player->v.origin[1]+player->v.maxs[1]<=lo[1] || player->v.origin[1]+player->v.mins[1]>=hi[1]);
    assert(fabs(player->v.origin[2]+player->v.mins[2]-floor_z)<.01f);
    assert(!in_world(player->v.origin,player->v.mins,player->v.maxs));
    assert(fabs(player->v.angles[1]-AW_TpFacingYaw(eye,aim))<.01f && fabs(player->v.angles[0]-AW_TpPitch(eye,aim))<.01f);
    assert(player->v.fixangle==1 && player->v.v_angle[1]==player->v.angles[1]);
}
/* DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: dbg tp id ref <reference> (and dbg goto ref's teleport, aw_interact.c): the id
 * table's placement of the reference (either numbering), else the loaded map's own: a live person or creature of the
 * scene with it, else the map's CHIM placement of it (a static the table leaves out: a tree of Solstheim, florasweep76's
 * reference 2098595 on sl0104). Before, dbg goto ref said "no placement of tp-ids.lut" for every static, and dbg tp id
 * took no reference at all: every check below fails on that code. */
static void ref_checks(void){
    char *words[8];unsigned long reference;int options,n,finds;float before[3],lo[3],hi[3];char stem[24];
    make_ids();ids_on=1;
    pending=0;reset(1);                                         /* the last room load done, its wait dropped */
    /* the words: ref, the reference (at most 8 digits, 1 to 2^24 - 1), the option words */
    {
        static char w0[]="ref",w1[]="2098595",w2[]="GOD",w3[]="use",w4[]="bogus",w5[]="0",w6[]="123456789",
                    w7[]="16777216",w8[]="12a",w9[]="REF",w10[]="fargoth",w11[]="16777215";
        words[0]=w0;words[1]=w1;
        assert(AW_TpIdRefArgs(2,words,&reference,&options)==1 && reference==2098595 && !options);
        words[0]=w9;words[2]=w2;words[3]=w3;
        assert(AW_TpIdRefArgs(4,words,&reference,&options)==1 && reference==2098595 &&
               options==(AW_TPID_GOD|AW_TPID_USE));
        words[3]=w4;assert(!AW_TpIdRefArgs(4,words,&reference,&options) && !reference);   /* a word that is no option */
        words[1]=w5;assert(!AW_TpIdRefArgs(2,words,&reference,&options));                  /* 0 */
        words[1]=w6;assert(!AW_TpIdRefArgs(2,words,&reference,&options));                  /* 9 digits */
        words[1]=w7;assert(!AW_TpIdRefArgs(2,words,&reference,&options));                  /* past 2^24 - 1 */
        words[1]=w8;assert(!AW_TpIdRefArgs(2,words,&reference,&options));                  /* no number */
        words[1]=w11;assert(AW_TpIdRefArgs(2,words,&reference,&options) && reference==16777215);
        assert(!AW_TpIdRefArgs(1,words,&reference,&options));                             /* no reference */
        words[0]=w10;words[1]=w1;assert(!AW_TpIdRefArgs(2,words,&reference,&options));    /* an id, not ref */
    }
    /* a model's label from its index name; the layer of a reference, either numbering */
    AW_TpModelStem("f/flora_tree_bm_07@s1",stem,sizeof(stem));assert(!strcmp(stem,"flora_tree_bm_07"));
    AW_TpModelStem("f/flora_tree_ac_01@s1#collision_only",stem,sizeof(stem));assert(!strcmp(stem,"flora_tree_ac_01"));
    AW_TpModelStem("i\\in_v_arena_01@s1@tile5,0",stem,sizeof(stem));assert(!strcmp(stem,"in_v_arena_01"));
    AW_TpModelStem("ex_common_rock.nif",stem,sizeof(stem));assert(!strcmp(stem,"ex_common_rock"));
    AW_TpModelStem("f/flora_tree_bm_07@s1",stem,6);assert(!strcmp(stem,"flora"));
    AW_TpModelStem("",stem,sizeof(stem));assert(!stem[0]);
    AW_TpModelStem(NULL,stem,sizeof(stem));assert(!stem[0]);
    assert(AW_TpRefLayer(1001)==0 && AW_TpRefLayer((1ul<<20)|5)==1 && AW_TpRefLayer(2098595)==2);
    assert(AW_TpRefLayer((2ul<<22)|1443)==2 && AW_TpRefLayer((1ul<<22)|7)==1);
    assert(AW_TpRefLayer((3ul<<20)|1)==3 && AW_TpRefLayer((3ul<<22)|1)==3);    /* a fourth master */
    /* a placement of the table by its reference: as by its id (Fargoth outdoors, in the scene: beside him); the map's
     * own placements never asked */
    console[0]=0;queued[0]=0;map_on=1;memset(&map_at,0,sizeof(map_at));map_finds=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
    {edict_t *fargoth=actor("aw_npc","fargoth",-190,-300,120);
     tp_id("ref 7004");
     assert(count("Teleport: beside fargoth (")==1 && !map_finds && !count("no placement"));
     beside_tilted(fargoth);}
    /* a copy of an id of several: its copy by the reference (imperial guard 2 of 3, outdoors) */
    console[0]=0;queued[0]=0;n=map_teleports;
    tp_id("ref 7006");
    assert(count("Teleport: imperial guard (2 of 3)\n")==1 && map_teleports==n+1 && !map_finds);
    reset(1);queued[0]=0;
    /* a tree of the map in play that the table leaves out (a static): florasweep76's flora_tree_bm_07 (Bloodmoon,
     * reference 2098595), here its drawn box 20 by 20 by 180 at 500 500 on the ground; teleported to its place, then in
     * reach of its box's point nearest the eye, facing it, its words as a table row's */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;VectorCopy(player->v.origin,before);n=map_teleports;
    map_holds(2098595,77,"f/flora_tree_bm_07@s1",0,490,490,120,510,510,300);
    tp_id("ref 2098595");
    assert(count("dbg tp id: reference 2098595 is no placement of tp-ids.lut: the map in play's own placement 77, model "
                 "f/flora_tree_bm_07@s1 (its frames read: 9 chunks, 18 reads)\n")==1);
    assert(count("Teleport: flora_tree_bm_07\n")==1 && map_teleports==n+1 && !strcmp(queued,"aw_tp_being_arrive\n"));
    assert(AW_TpIdBusy(NULL));
    finds=map_finds;arrive_command();
    assert(!AW_TpIdBusy(NULL) && map_finds==finds+1);           /* its box asked once, on the arrival */
    assert(count("Teleport: in reach of flora_tree_bm_07 (")==1 && !count("no standing spot"));
    assert(count("dbg tp id: at flora_tree_bm_07: map seyda-chim, Exterior, Bloodmoon, cell ")==1);
    assert(count("dbg tp id: facing thing flora_tree_bm_07 (reference 2098595, its box measured) at ")==1);
    assert(count("(use reach 48); the box: its map placement's drawn box\n")==1);
    VectorCopy(map_at.mins,lo);VectorCopy(map_at.maxs,hi);in_reach_of_box(lo,hi);
    /* the merged master's number of the same tree (2 x 2^22 + 1443): the same placement, the same layer */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
    tp_id("ref 8390051");
    assert(count("dbg tp id: reference 8390051 is no placement of tp-ids.lut: the map in play's own placement 77")==1);
    arrive_command();
    assert(count("dbg tp id: at flora_tree_bm_07: map seyda-chim, Exterior, Bloodmoon, cell ")==1);
    assert(count("dbg tp id: facing thing flora_tree_bm_07 (reference 8390051, its box measured) at ")==1);
    in_reach_of_box(lo,hi);
    /* a reference neither the table nor the map in play holds: said, with what was looked through; nothing moves */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;VectorCopy(player->v.origin,before);n=map_teleports;
    tp_id("ref 4242");
    assert(count("dbg tp id: not found: reference 4242 is no placement of tp-ids.lut, nor of the map in play, "
                 "seyda-chim (9 chunks of its frames read)\n")==1);
    assert(same3(player->v.origin,before) && map_teleports==n && !queued[0] && !AW_TpIdBusy(NULL));
    map_on=0;
    tp_id("ref 4242");
    assert(count("dbg tp id: not found: reference 4242 is no placement of tp-ids.lut, nor of the map in play, "
                 "seyda-chim (no placements of its own to look through)\n")==1);
    assert(same3(player->v.origin,before) && map_teleports==n && !queued[0]);
    /* a placement of the room in play (a table the room places; its record's box; the room's own ray misses it here):
     * at once, no load, its point in the room's units */
    console[0]=0;queued[0]=0;
    scene("bmcaius",60,-20,40);floor_z=18;wall_x=1e9f;snprintf(room_cell,sizeof(room_cell),"Balmora, Caius Cosades' House");
    n=room_loads;
    map_holds(9200,12,"o/furn_de_table_01@s1",1,-60,40,18,-20,70,40);
    tp_id("ref 9200");
    assert(count("dbg tp id: reference 9200 is no placement of tp-ids.lut: the room's own placement 12, model "
                 "o/furn_de_table_01@s1\n")==1);
    assert(room_loads==n && !queued[0] && count("Teleport: in reach of furn_de_table_01 (")==1);
    assert(count("dbg tp id: at furn_de_table_01: map bmcaius, Interior, base game, cell \"Balmora, Caius Cosades' House\"")==1);
    assert(count("(use reach 48); the box: its map placement's drawn box\n")==1);
    VectorCopy(map_at.mins,lo);VectorCopy(map_at.maxs,hi);in_reach_of_box(lo,hi);
    /* a creature of the scene whose reference the table does not hold (a levelled list's): beside it, the map's
     * placements never asked */
    console[0]=0;queued[0]=0;map_finds=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
    {edict_t *rat=actor("aw_creature","rat",700,700,120);
     aw_ref_of[rat-edicts]._float=9300;
     tp_id("ref 9300");
     assert(count("dbg tp id: reference 9300 is no placement of tp-ids.lut: a creature of the scene in play, rat (edict 2)\n")==1);
     assert(count("Teleport: beside rat (")==1 && !map_finds);
     beside_tilted(rat);}
    map_on=0;memset(&map_at,0,sizeof(map_at));
    printf("dbg tp id ref: ok\n");
}

/* DBG-TP-ID-NO-FLOOR-STAIRS-73: a person of the loaded exterior 1,820 units off (1,823 from the eye), where its
 * collision is linked near the player only (the v0.0.73-dev6 run: dbg tp id dralcea arethi by the Balmora canal stairs,
 * map balmora, Exterior, cell -3,-3, from local -209 -1486 287 to her at 1229 -371 116): no spot beside her has a floor
 * from where he stands. Before the fix he stayed there ("no free spot beside her", then 48 spots "with no floor"); now
 * he is teleported to where she stands and stood beside her on that arrival, by the list's row as by dbg tp id (on
 * its way until then). Near her the shortcut stays. Every check here fails on the old code. */
static void far_being_checks(void){
    aw_tp_place_t dralcea_row;edict_t *dralcea,*fargoth;int teleports=map_teleports;unsigned long runs=0;
    console[0]=0;queued[0]=0;
    scene("balmora-chim",-209,-1486,287);floor_z=116;wall_x=1e9f;ground_radius=1024;
    dralcea=actor("aw_npc","dralcea arethi",1229,-371,116);
    memset(&dralcea_row,0,sizeof(dralcea_row));
    strcpy(dralcea_row.name,"Dralsea Arethi");strcpy(dralcea_row.id,"dralcea arethi");
    dralcea_row.x=1229;dralcea_row.y=-371;dralcea_row.z=116;dralcea_row.flags=AW_TP_BEING|AW_TP_HAS_Z;
    AW_TpBeingGo(&dralcea_row);
    assert(map_teleports==teleports+1 && !strcmp(queued,"aw_tp_being_arrive\n"));
    assert(count("Teleport: Dralsea Arethi stands 1820 units off, past the ground loaded round you: to where it "
                 "stands now\n")==1 && !count("no free spot"));
    assert(AW_TpIdBusy(NULL)==0);                              /* not a dbg tp id run: nothing for it to wait on */
    arrive_command();                                          /* the in-map teleport's arrival */
    assert(count("Teleport: beside Dralsea Arethi (")==1);
    beside(dralcea);
    /* asked again from 300 units off her (within the ground): beside her at once, no teleport */
    console[0]=0;queued[0]=0;
    player->v.origin[0]=1229+300;player->v.origin[1]=-371;player->v.origin[2]=116-player->v.mins[2];
    AW_TpBeingGo(&dralcea_row);
    assert(map_teleports==teleports+1 && !queued[0] && count("Teleport: beside Dralsea Arethi (")==1);
    beside(dralcea);
    /* dbg tp id fargoth (the id table's outdoor placement) from 4,500 units off, in the loaded exterior: on its way
     * until the arrival, then beside him, tilted to him, his place said */
    console[0]=0;queued[0]=0;make_ids();ids_on=1;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
    fargoth=actor("aw_npc","fargoth",-190,-300,120);
    tp_id("fargoth");
    assert(map_teleports==teleports+2 && !strcmp(queued,"aw_tp_being_arrive\n") && count("units off, past the ground"));
    assert(AW_TpIdBusy(&runs));
    arrive_command();
    assert(!AW_TpIdBusy(NULL) && count("Teleport: beside fargoth (")==1);
    beside_tilted(fargoth);
    assert(count("dbg tp id: at fargoth: map seyda-chim, Exterior, base game, cell -1,-1 (Bitter Coast Region), local "));
    ground_radius=0;
    printf("dbg tp a far being: ok\n");
}

int main(void){
    edict_t *vivec,*ordinator,*dagoth,*body,*fargoth;float before[3];int i;
    setvbuf(stdout,NULL,_IONBF,0);
    pr_strings=strings;svs.maxclients=1;svs.clients=&client;client.edict=&edicts[1];
    memcpy(table,"AWTP\0\3\0\200\0\0\0\3\0\0\0\0",AW_TP_HEADER);
    row(0,"Vivec","vpi015","vivec_god",0,4,-98);                       /* the dev6 image's row of him */
    row(1,"Dagoth Ur, Facility Cavern","facility","dagoth_ur_1",10,20,0);
    row(2,"Balmora, Caius Cosades' House (interior)","bmcaius","",0,0,0);   /* a room row (dbg tp id's list names it) */
    elsewhere();
    AW_TpPlacesInit();
    assert(aw_tp_being_arrive && aw_tp_being_tick && arrive_command && reset);

    /* dbg tp lordvivec (AW_TpBeingByIdGo, the list's row of his id): his room loads at a door arrival's height over
     * his feet; on arrival the player stands beside him */
    assert(AW_TpBeingByIdGo("vivec_god")==1);
    assert(room_loads==1 && !strcmp(room_asked,"vpi015"));
    assert(room_arrival[0]==0 && room_arrival[1]==4 && fabs(room_arrival[2]-(-98+16.625f+.25f))<.001f);
    scene("vpi015",0,4,-80);floor_z=-96.625f;wall_x=30;
    vivec=actor("aw_npc","Vivec_God",0,4,-98);                         /* the id as the room's text writes it */
    /* an Ordinator on the first spot the wall leaves free (67.5 degrees round, 40 units out) */
    ordinator=actor("aw_npc","ordinator_vivec",15,41,-96.625f);
    tick(.1);assert(!count("Teleport: beside"));                       /* the load is on: the tick waits for it */
    arrive_room();
    assert(count("Teleport: beside Vivec (")==1 && !count("is not in this scene now"));
    beside(vivec);
    assert(player->v.origin[0]+player->v.maxs[0]<=wall_x);
    assert(flat(player->v.origin,ordinator->v.origin)>14.6f);         /* not on the Ordinator */
    VectorCopy(player->v.origin,before);
    for(i=0;i<40;i++)tick(.1);                                         /* nothing more happens */
    assert(same3(player->v.origin,before) && count("Teleport:")==2);  /* "Teleport: Vivec", then beside him */

    /* another creature resident of the list: Dagoth Ur in the Facility Cavern, the same route */
    console[0]=0;elsewhere();
    assert(AW_TpBeingByIdGo("DAGOTH_UR_1")==1 && room_loads==2 && !strcmp(room_asked,"facility"));
    scene("facility",10,20,17);floor_z=0;wall_x=1e9f;
    dagoth=actor("aw_npc","dagoth_ur_1",10,20,0);
    arrive_room();
    assert(count("Teleport: beside Dagoth Ur, Facility Cavern (")==1);
    beside(dagoth);
    /* asked again in his loaded room: beside him at once, no load */
    console[0]=0;player->v.origin[0]=200;player->v.origin[1]=200;
    assert(AW_TpBeingByIdGo("dagoth_ur_1")==1 && room_loads==2);
    assert(count("Teleport: beside Dagoth Ur, Facility Cavern (")==1);
    beside(dagoth);

    /* dead (the fight says so) and an authored body of the same id: no being. The arrival waits BEING_WAIT seconds
     * (it may join), then says so once; the player stays where the teleport put him */
    console[0]=0;elsewhere();
    assert(AW_TpBeingByIdGo("dagoth_ur_1")==1 && room_loads==3);
    scene("facility",10,20,17);floor_z=0;wall_x=1e9f;
    dagoth=actor("aw_npc","dagoth_ur_1",10,20,0);dead[dagoth-edicts]=1;
    body=actor("aw_corpse","dagoth_ur_1",-10,20,0);body->v.solid=SOLID_NOT;
    arrive_room();
    assert(!count("Teleport: beside") && !count("is not in this scene now"));
    VectorCopy(player->v.origin,before);
    tick(1);tick(1);assert(!count("is not in this scene now"));
    tick(1.1);
    assert(count("Teleport: Dagoth Ur, Facility Cavern is not in this scene now; you stand at its place.")==1);
    tick(1);arrive_command();aw_tp_being_arrive();
    assert(count("Teleport:")==2 && same3(player->v.origin,before));

    /* dead by its record with no fight (a script's kill), its entity's health field still 0: dead too
     * (ACTOR-HEALTH-STATES-74; before it, a negative entity health was read, which nothing sets on an actor) */
    console[0]=0;elsewhere();
    assert(AW_TpBeingByIdGo("dagoth_ur_1")==1 && room_loads==4);
    scene("facility",10,20,17);floor_z=0;wall_x=1e9f;
    dagoth=actor("aw_npc","dagoth_ur_1",10,20,0);record_dead[dagoth-edicts]=1;
    arrive_room();tick(3.1);
    assert(count("is not in this scene now")==1 && !count("beside"));

    /* a person outdoors who joins the scene after the arrival (aw_actors.c SpawnQueued, the next ticks): the frame
     * tick finds him; the in-map teleport's arrival comes through the console command (no spawn follows) */
    {
        aw_tp_place_t fargoth_row;
        console[0]=0;queued[0]=0;
        scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
        memset(&fargoth_row,0,sizeof(fargoth_row));
        strcpy(fargoth_row.name,"Fargoth");strcpy(fargoth_row.id,"fargoth");
        fargoth_row.x=-200;fargoth_row.y=-300;fargoth_row.z=120;fargoth_row.flags=AW_TP_BEING|AW_TP_HAS_Z;
        AW_TpBeingGo(&fargoth_row);
        assert(map_teleports==1 && !strcmp(queued,"aw_tp_being_arrive\n"));
        arrive_command();                                              /* the next frame: not there yet */
        assert(!count("beside") && !count("not in this scene"));
        tick(.1);tick(.1);assert(!count("beside"));
        fargoth=actor("aw_npc","fargoth",-190,-300,120);               /* joins on a later tick */
        tick(.1);
        assert(count("Teleport: beside Fargoth (")==1);
        beside(fargoth);
        tick(5);assert(count("Teleport:")==2);                         /* "Teleport: Fargoth", then beside him */
    }

    /* the loaded scene holds him already: beside him at once, no teleport, no wait */
    {
        aw_tp_place_t fargoth_row;
        console[0]=0;queued[0]=0;
        scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
        fargoth=actor("aw_npc","fargoth",-180,-310,120);
        memset(&fargoth_row,0,sizeof(fargoth_row));
        strcpy(fargoth_row.name,"Fargoth");strcpy(fargoth_row.id,"fargoth");
        fargoth_row.x=-200;fargoth_row.y=-300;fargoth_row.z=120;fargoth_row.flags=AW_TP_BEING|AW_TP_HAS_Z;
        AW_TpBeingGo(&fargoth_row);
        assert(map_teleports==1 && !queued[0] && count("Teleport: beside Fargoth (")==1);
        beside(fargoth);
    }

    /* a wait ends without a word when the player leaves the scene (a door, a load) */
    console[0]=0;elsewhere();
    assert(AW_TpBeingByIdGo("vivec_god")==1 && room_loads==5);
    scene("vpi015",0,4,-80);floor_z=-96.625f;wall_x=30;
    arrive_room();                                                     /* Vivec is not there: waiting */
    pending=1;tick(.1);pending=0;
    scene("vivec-chim",0,0,0);floor_z=-16.625f;
    vivec=actor("aw_npc","vivec_god",50,0,-16.625f);                   /* the same id in the next scene: not taken */
    aw_tp_being_arrive();tick(.1);tick(5);
    assert(!count("beside") && !count("not in this scene"));

    /* New Game drops a waiting arrival */
    console[0]=0;elsewhere();
    assert(AW_TpBeingByIdGo("vivec_god")==1 && room_loads==6);
    scene("vpi015",0,4,-80);floor_z=-96.625f;wall_x=30;
    arrive_room();
    reset(1);
    vivec=actor("aw_npc","vivec_god",0,4,-98);
    tick(.1);tick(5);
    assert(!count("beside") && !count("not in this scene"));

    /* an id the table does not hold: nothing moves, nothing loads */
    assert(AW_TpBeingByIdGo("no_such_being")==0 && room_loads==6);
    tp_id_checks();
    ref_checks();
    far_being_checks();
    printf("dbg tp being route: %d moves traced, %d links\n",moves,links);
    return 0;
}
