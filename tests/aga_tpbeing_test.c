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
edict_t *EDICT_NUM(int n){assert(n>=0 && n<EDICTS);return &edicts[n];}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    if(!strcmp(name,"aw_source_id"))return &source_id[e-edicts];
    return NULL;
}
static int dead[EDICTS];            /* the fight says dead (aw_combat.c) */
int AW_CombatSlotState(edict_t *e,float *health){if(health)*health=0;return dead[e-edicts]?2:0;}
/* an actor as the room's entity text spawns it: classname, record id, the person box (world.qc aw_npc_floor) */
static edict_t *actor(const char *classname,const char *id,float x,float y,float z){
    edict_t *e=&edicts[sv.num_edicts];int n=sv.num_edicts++;
    assert(sv.num_edicts<=EDICTS);
    memset(e,0,sizeof(*e));dead[n]=0;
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
    strings_used=1;sv.num_edicts=2;sv.active=1;
    snprintf(sv.name,sizeof(sv.name),"%s",name);
    player=&edicts[1];player->v.classname=str_at("player");source_id[1].string=str_at("");
    player->v.health=100;player->v.solid=SOLID_SLIDEBOX;
    player->v.mins[0]=-7.32f;player->v.mins[1]=-7.12f;player->v.mins[2]=-16.625f;
    player->v.maxs[0]=7.32f;player->v.maxs[1]=7.12f;player->v.maxs[2]=16.625f;
    player->v.origin[0]=x;player->v.origin[1]=y;player->v.origin[2]=z;
    player->v.view_ofs[2]=13.3f;                        /* the eye over the origin (only dbg tp id asks it) */
}

/* ---- the world: a floor (solid under FLOOR_Z) and a wall (solid east of WALL_X); actors by their boxes */
static float floor_z,wall_x;static int moves;
static int in_world(const float *o,const float *mi,const float *ma){
    return o[2]+mi[2]<floor_z-.001f || o[0]+ma[0]>wall_x;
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
                                                         * in the floor leaves it, as a hull trace does) */
        assert(type==MOVE_NOMONSTERS);
        if(end[0]>wall_x){t.fraction=(wall_x-start[0])/(end[0]-start[0]);t.endpos[0]=wall_x;}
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
    if(end[2]+mins[2]<floor_z){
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
    {"Caius Cosades",AW_TPI_PERSON,0,"bmcaius",-9,-48,18,7002},
    {"chest_small_01",AW_TPI_CONTAINER,0,"bmcaius",60,-20,18,7003},
    {"fargoth",AW_TPI_PERSON,0,"",-200,-300,120,7004},
    {"imperial guard",AW_TPI_PERSON,0,"",9000,-16500,120,7005},     /* three copies: two outdoors, one in a room */
    {"imperial guard",AW_TPI_PERSON,0,"",-9500,2000,120,7006},
    {"imperial guard",AW_TPI_PERSON,0,"bmcaius",40,40,18,7007},
    {"mudcrab",AW_TPI_CREATURE,2,"",600,-200,120,7008},
};
#define PLACED ((int)(sizeof(placed)/sizeof(placed[0])))
static unsigned char ids[AW_TPI_HEADER+6*AW_TPI_ID_ROW+2*AW_TPI_MAP_ROW+PLACED*AW_TPI_PLACE_ROW];static int ids_on;
static void make_ids(void){
    unsigned char *at=ids+AW_TPI_HEADER;int i,n=0,first;
    memset(ids,0,sizeof(ids));memcpy(ids,"AWTI\0\1\0\0",8);
    for(i=0;i<PLACED;i=first){
        for(first=i;first<PLACED && !Q_strcasecmp((char *)placed[first].id,(char *)placed[i].id);first++){}
        strcpy((char *)at,placed[i].id);put32(at+AW_TP_ID,i);put32(at+AW_TP_ID+4,first-i);at+=AW_TPI_ID_ROW;n++;
    }
    assert(n==6);
    put32(ids+8,n);put32(ids+12,PLACED);put32(ids+16,2);
    strcpy((char *)at+AW_TPI_MAP_ROW,"bmcaius");at+=2*AW_TPI_MAP_ROW;   /* map 0 is "": outdoors */
    for(i=0;i<PLACED;i++,at+=AW_TPI_PLACE_ROW){
        at[1]=placed[i].map[0]?1:0;at[2]=(unsigned char)placed[i].kind;at[3]=(unsigned char)placed[i].layer;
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
        assert(AW_TpIdsFind(f,0,sizeof(ids),"IMPERIAL GUARD",&count,named)==4 && count==3);
        assert(!strcmp(named,"imperial guard"));
        assert(AW_TpIdsFind(f,0,sizeof(ids),"caius cosades",&count,named)==1 && !strcmp(named,"Caius Cosades"));
        assert(AW_TpIdsFind(f,0,sizeof(ids),"barrel_01",&count,NULL)==0 && count==1);
        assert(AW_TpIdsFind(f,0,sizeof(ids),"mudcrab",&count,NULL)==7 && count==1);
        assert(AW_TpIdsFind(f,0,sizeof(ids),"imperial",&count,named)==-1 && count==0 && !named[0]);
        assert(AW_TpIdsFind(f,0,sizeof(ids),"zzz",&count,NULL)==-1 && AW_TpIdsFind(f,0,sizeof(ids),"aaa",&count,NULL)==-1);
        assert(AW_TpIdsPlace(f,0,sizeof(ids),6,"imperial guard",&r));
        assert(!strcmp(r.map,"bmcaius") && r.x==40 && r.reference==7007 && r.kind==AW_TPI_PERSON);
        assert(r.flags==(AW_TP_HAS_Z|AW_TP_ROOM|AW_TP_BEING));
        assert(AW_TpIdsFind(f,0,sizeof(ids)-1,"fargoth",&count,NULL)==-1);               /* a size that does not add up */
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
    assert(count("its height not measured: aimed at its placed point"));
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
    assert(count("(use reach 48)\n"));
    /* a barrel outdoors: its placed point, said so */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=120;wall_x=1e9f;
    tp_id("barrel_01");
    assert(map_teleports==2 && !strcmp(queued,"aw_tp_being_arrive\n"));
    assert(AW_TpIdBusy(NULL));                                  /* its arrival command still queued */
    arrive_command();
    assert(!AW_TpIdBusy(NULL));
    centre[0]=400;centre[1]=-300;centre[2]=120;in_reach(centre,0);
    assert(count("its height not measured: aimed at its placed point"));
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
    assert(count("): the focus is an item or plant (Small Chest)\n")==1);
    queued[0]=0;tick(0);assert(!queued[0]);                     /* used once */
    realtime=101.2;tp_id_report();
    assert(!strcmp(queued,"wait\naw_tp_id_report\n"));          /* read a second after the use, frame by frame */
    queued[0]=0;realtime=101.7;
    tp_id_report();
    assert(count("dbg tp id: used container chest_small_01 (reference 7003): now the game, no window, map bmcaius; "
                 "the focus an item or plant (Small Chest)\n")==1);
    assert(!strcmp(queued,"aw_photomode on\n"));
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
     * the middle of its box (session r1-g17420: mudcrab 9 left the view as it was) */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=200;wall_x=1e9f;
    fargoth=actor("aw_npc","fargoth",-190,-300,120);
    tp_id("fargoth");                                           /* in the loaded map: beside him at once, no teleport */
    assert(!queued[0]);
    {float eye[3],middle[3];
     assert(player->v.origin[0]==3000 && player->v.origin[1]==3000 && player->v.origin[2]==200);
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
     * the water at 26 when it moved); none other is in reach, so he stays, turned to it */
    console[0]=0;queued[0]=0;
    scene("seyda-chim",3000,3000,200);floor_z=0;wall_x=1e9f;
    {edict_t *crab=actor("aw_npc","mudcrab",600,-200,100);float eye[3],middle[3];
     crab->v.mins[0]=crab->v.mins[1]=-20;crab->v.maxs[0]=crab->v.maxs[1]=20;crab->v.maxs[2]=20;
     tp_id("mudcrab");
     assert(!queued[0]);
     assert(player->v.origin[0]==3000 && player->v.origin[1]==3000 && player->v.origin[2]==200);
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

    /* a negative edict health is dead too (the script host's) */
    console[0]=0;elsewhere();
    assert(AW_TpBeingByIdGo("dagoth_ur_1")==1 && room_loads==4);
    scene("facility",10,20,17);floor_z=0;wall_x=1e9f;
    dagoth=actor("aw_npc","dagoth_ur_1",10,20,0);dagoth->v.health=-1;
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
    printf("dbg tp being route: %d moves traced, %d links\n",moves,links);
    return 0;
}
