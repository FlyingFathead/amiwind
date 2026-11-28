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
 * stood 32 units in the floor (no spot was ever free): every case here fails on that code. */
#include "quakedef.h"
#include <assert.h>
#include <stdarg.h>
#include "aw_listbox.h"
#include "aw_world.h"
#include "aw_reset.h"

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
static char queued[128];
void Cbuf_AddText(char *s){snprintf(queued+strlen(queued),sizeof(queued)-strlen(queued),"%s",s);}
static xcommand_t arrive_command;
void Cmd_AddCommand(char *name,xcommand_t f){if(!strcmp(name,"aw_tp_being_arrive"))arrive_command=f;}
void Cvar_RegisterVariable(cvar_t *v){v->value=(float)atof(v->string);}
static aw_reset_fn reset;
int AW_ResetRegister(const char *name,aw_reset_fn fn,aw_reset_digest_fn digest){(void)name;(void)digest;reset=fn;return 1;}
int AW_ListBoxActive(void){return 0;}
int AW_ListBoxOpen(const aw_listbox_spec_t *s){(void)s;return 0;}
void Sys_Error(char *f,...){(void)f;abort();}

/* ---- the image's table (id1/tp-places.lut, version 3) with the list's creature rows */
static unsigned char table[AW_TP_HEADER+2*AW_TP_ROW3];
static void put32(unsigned char *p,long v){unsigned long u=(unsigned long)v;p[0]=(unsigned char)(u>>24);p[1]=(unsigned char)(u>>16);p[2]=(unsigned char)(u>>8);p[3]=(unsigned char)u;}
static void row(int i,const char *name,const char *map,const char *id,long x,long y,long z){
    unsigned char *r=table+AW_TP_HEADER+i*AW_TP_ROW3;
    strcpy((char *)r,name);put32(r+AW_TP_NAME,x);put32(r+AW_TP_NAME+4,y);put32(r+AW_TP_NAME+8,z);
    r[AW_TP_NAME+12]=AW_TP_BEING|AW_TP_HAS_Z|AW_TP_ROOM;
    strcpy((char *)r+AW_TP_NAME+16,map);strcpy((char *)r+AW_TP_NAME+16+AW_TP_MAP,id);
}
int COM_FOpenFile(char *name,FILE **f){
    *f=NULL;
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

int main(void){
    edict_t *vivec,*ordinator,*dagoth,*body,*fargoth;float before[3];int i;
    setvbuf(stdout,NULL,_IONBF,0);
    pr_strings=strings;svs.maxclients=1;svs.clients=&client;client.edict=&edicts[1];
    memcpy(table,"AWTP\0\3\0\200\0\0\0\2\0\0\0\0",AW_TP_HEADER);
    row(0,"Vivec","vpi015","vivec_god",0,4,-98);                       /* the dev6 image's row of him */
    row(1,"Dagoth Ur, Facility Cavern","facility","dagoth_ur_1",10,20,0);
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
    printf("dbg tp being route: %d moves traced, %d links\n",moves,links);
    return 0;
}
