/* SPDX-License-Identifier: GPL-2.0-or-later
 * Where an automated fight aims from while another camera draws the picture (DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79): dbg
 * fightallhostiles and dbg npcattack strike only once the crosshair's pick holds the target. That ray is the player's
 * own, from his eye along his view as his blow takes them; up to v0.0.79-dev2 it was the drawn view's, so under dbg cam
 * fight (60 degrees off the line between the two, 96 units from its middle) it met a thin enemy only by chance and the
 * fight stood in front of it until the enemy's line gave out.
 *
 * Real code: the fight (aw_fight.c and its rules), the pick (aw_inspect.c), the aim point (aw_aimpoint.c and its rule),
 * the film camera's goal and ease (aw_cam_rules.c) and the player's own eye and view (AW_PlayerBlowView, its text taken
 * out of aw_scene.c by tests/test_fight_camera_aim.py, which builds this with stand-ins for the rest). The world: one
 * player, one enemy in front of him whose drawn box is an actor's of Andrano Ancestral Tomb, a bystander and a post. */
#include "quakedef.h"
#include "aw_combat.h"
#include "aw_fight.h"
#include "aw_aimpoint.h"
#include "aw_inspect.h"
#include "aw_cam.h"
#include <stdarg.h>
#include <ctype.h>

server_t sv;
server_static_t svs;
client_state_t cl;
client_static_t cls;
refdef_t r_refdef;
keydest_t key_dest;
double realtime,host_frametime;
char *pr_strings;
entity_t cl_entities[MAX_EDICTS],cl_static_entities[MAX_STATIC_ENTITIES];
void (*aw_fight_frame)(void);

static edict_t ed[4];                   /* 1 the player, 2 the enemy, 3 the bystander */
static client_t client;
static char strings[128];
static int s_creature,s_npc,s_enemy,s_other,s_enemy_id,s_other_id;
static eval_t field_ref,field_id,field_ref3,field_id3,field_hand,field_goal;
static int add_string(int *at,const char *s){int r=*at;strcpy(strings+*at,s);*at+=(int)strlen(s)+1;return r;}

/* ---- drawn models: one frame each, its box */
typedef struct {aliashdr_t header;mdl_t mdl;} cached_t;
static model_t models[4];static cached_t cached[4];
static void model(int n,float x0,float y0,float z0,float x1,float y1,float z1){
    model_t *m=&models[n];cached_t *c=&cached[n];float lo[3],hi[3];int j;
    lo[0]=x0;lo[1]=y0;lo[2]=z0;hi[0]=x1;hi[1]=y1;hi[2]=z1;
    memset(m,0,sizeof(*m));memset(c,0,sizeof(*c));
    m->type=mod_alias;m->cache.data=c;c->header.model=(int)((byte *)&c->mdl-(byte *)c);c->mdl.numframes=1;
    for(j=0;j<3;j++){
        m->mins[j]=lo[j];m->maxs[j]=hi[j];
        c->mdl.scale[j]=(hi[j]-lo[j])/255;c->mdl.scale_origin[j]=lo[j];c->header.frames[0].bboxmax.v[j]=255;
    }
}
void *Cache_Check(cache_user_t *c){return c->data;}
float R_SpriteEntityScale(const entity_t *e){(void)e;return 1;}

/* ---- what the fight reads of the game ---- */
edict_t *EDICT_NUM(int n){return n>=0 && n<4?&ed[n]:&ed[0];}
int NUM_FOR_EDICT(edict_t *e){return (int)(e-ed);}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    if(e==&ed[2] && !strcmp(name,"aw_ref"))return &field_ref;
    if(e==&ed[2] && !strcmp(name,"aw_source_id"))return &field_id;
    if(e==&ed[3] && !strcmp(name,"aw_ref"))return &field_ref3;
    if(e==&ed[3] && !strcmp(name,"aw_source_id"))return &field_id3;
    if(e==&ed[1] && !strcmp(name,"aw_hand_state"))return &field_hand;
    if(e==&ed[1] && !strcmp(name,"aw_hand_goal"))return &field_goal;
    return NULL;
}
int AW_CombatFighterEdicts(struct edict_s **out,int max){if(max<1)return 0;out[0]=&ed[2];return 1;}
int AW_CombatSlotState(edict_t *e,float *health){if(health)*health=40;return e==&ed[2];}
struct edict_s *AW_CombatTargetOf(struct edict_s *e,int *fights){if(fights)*fights=e==&ed[2];return &ed[1];}
int AW_ActorIsDead(struct edict_s *e){(void)e;return 0;}
int AW_ActorIsAlive(struct edict_s *e){(void)e;return 1;}
float AW_ActorHealth(struct edict_s *e){(void)e;return 40;}
int AW_ActorFind(const char *id){(void)id;return AW_ACTOR_NONE;}
/* the blow's own rule holds the enemy throughout: the pick decides here */
edict_t *AW_CombatBlowTarget(edict_t *p,float *gap,const char **how){(void)p;if(gap)*gap=0;if(how)*how="the cone";return &ed[2];}
float AW_CombatReach(const aw_combat_settings_t *s,const aw_fighter_t *f){(void)s;(void)f;return 160;}   /* 40 map units */
int AW_IntroButtons(int which){(void)which;return 0xffff;}
int AW_ControlAllowed(int controls){(void)controls;return 1;}
int AW_InteractRestMay(void){return 1;}
static float sneaks;                    /* how far his eye sinks (aw_move.h) */
float AW_MoveEyeDrop(edict_t *p){(void)p;return sneaks;}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *passedict){
    trace_t t;(void)start;(void)mins;(void)maxs;(void)type;(void)passedict;
    memset(&t,0,sizeof(t));t.fraction=1;VectorCopy(end,t.endpos);return t;
}
int AW_PathfindLedge(edict_t *p,float x,float y,float *z){(void)p;(void)x;(void)y;*z=0;return 0;}
int Q_strcasecmp(char *s1,char *s2){
    for(;;s1++,s2++){int a=tolower((unsigned char)*s1),b=tolower((unsigned char)*s2);if(a!=b)return a-b;if(!a)return 0;}
}
/* ---- the command buffer, the console, the commands ---- */
static char cbuf[16384];static int cbuf_n;
void Cbuf_AddText(char *text){int n=(int)strlen(text);if(cbuf_n+n<(int)sizeof(cbuf)){memcpy(cbuf+cbuf_n,text,n+1);cbuf_n+=n;}}
void Con_Printf(char *fmt,...){va_list a;printf("  | ");va_start(a,fmt);vprintf(fmt,a);va_end(a);}
void Con_DPrintf(char *fmt,...){(void)fmt;}
static xcommand_t all_command,one_command;static const char *argv_now[4];static int argc_now;
void Cmd_AddCommand(char *name,xcommand_t f){
    if(!strcmp(name,"aw_fightallhostiles"))all_command=f;else if(!strcmp(name,"aw_npcattack"))one_command=f;
}
int Cmd_Argc(void){return argc_now;}
char *Cmd_Argv(int arg){return arg>=0 && arg<argc_now?(char *)argv_now[arg]:"";}
static void typed(int all,const char *word){
    argv_now[0]=all?"aw_fightallhostiles":"aw_npcattack";argv_now[1]=word;argc_now=2;(all?all_command:one_command)();
}

/* ---- the cameras: what the last frame drew ---- */
enum {OWN_EYES,FILM_RIGHT,FILM_LEFT,BEHIND,CAMERAS};
static const char *const camera_names[CAMERAS]={"his own eyes","the film camera on the right","the film camera on the left",
                                                "the third person"};
static aw_cam_fight_t film;static int film_placed;
#define EYE 31.0f
static void middle_of(int n,float *out){
    int j;
    if(n==1){VectorCopy(ed[1].v.origin,out);out[2]+=EYE/2;return;}
    for(j=0;j<3;j++)out[j]=ed[n].v.origin[j];
    out[2]+=(models[2].mins[2]+models[2].maxs[2])/2;
}
static void draw(int camera){
    vec3_t you,them,forward,right,up;aw_cam_fight_t goal;int j;
    if(camera==FILM_RIGHT || camera==FILM_LEFT){        /* aw_view.c fight_frame, fight_camera */
        middle_of(1,you);middle_of(2,them);
        if(!AW_CamFightGoal(you,them,0,EYE/2,17,camera==FILM_RIGHT?1:-1,0,1,.475f,&goal)){printf("no film goal\n");exit(2);}
        if(!film_placed){film=goal;film_placed=1;}else AW_CamFightFollow(&film,&goal,(float)host_frametime);
        r_refdef.viewangles[PITCH]=film.pitch;r_refdef.viewangles[YAW]=film.yaw;r_refdef.viewangles[ROLL]=0;
        AngleVectors(r_refdef.viewangles,forward,right,up);
        for(j=0;j<3;j++)r_refdef.vieworg[j]=film.focal[j]-film.distance*forward[j];
        return;
    }
    VectorCopy(cl.viewangles,r_refdef.viewangles);
    VectorAdd(ed[1].v.origin,ed[1].v.view_ofs,r_refdef.vieworg);r_refdef.vieworg[2]-=sneaks;
    if(camera==BEHIND){
        AngleVectors(cl.viewangles,forward,right,up);
        for(j=0;j<3;j++)r_refdef.vieworg[j]+=-48*forward[j]+10*right[j];
    }
}

static int passed,failed;
static void check(int ok,const char *what){printf("%s  %s\n",ok?"PASS":"FAIL",what);if(ok)passed++;else failed++;}
/* boxes of the drawn bodies (the front along +Y, as the models of the tomb face) */
enum {SKELETON,LOW};
static void world(int body,float gap){
    int at=1,i;
    memset(ed,0,sizeof(ed));memset(&sv,0,sizeof(sv));memset(&svs,0,sizeof(svs));memset(&cl,0,sizeof(cl));
    memset(cl_entities,0,sizeof(cl_entities));memset(cl_static_entities,0,sizeof(cl_static_entities));
    memset(strings,0,sizeof(strings));memset(&r_refdef,0,sizeof(r_refdef));
    s_creature=add_string(&at,"aw_creature");s_npc=add_string(&at,"aw_npc");s_enemy=add_string(&at,"Skeleton");
    s_enemy_id=add_string(&at,"skeleton");s_other=add_string(&at,"Bystander");s_other_id=add_string(&at,"bystander");
    pr_strings=strings;
    if(body==SKELETON)model(2,-5.6f,-13,-.8f,6.6f,9.5f,33.5f);else model(2,-9,-9,0,9,9,7);
    model(3,-4,-4,0,4,4,33);model(1,-2,-2,0,2,2,40);
    sv.active=1;sv.num_edicts=3;cl.num_entities=3;Q_strcpy_bounded(sv.name,"fixture",sizeof(sv.name));
    cls.state=ca_connected;svs.maxclients=1;svs.clients=&client;client.edict=&ed[1];sv.edicts=ed;
    for(i=1;i<4;i++)sv.models[i]=&models[i];
    ed[1].v.maxs[0]=7.32f;ed[1].v.maxs[2]=33.25f;ed[1].v.view_ofs[2]=EYE;ed[1].v.health=100;
    ed[1].v.movetype=MOVETYPE_WALK;ed[1].v.flags=FL_ONGROUND;
    ed[2].v.classname=s_creature;ed[2].v.netname=s_enemy;ed[2].v.origin[0]=gap+14.64f;ed[2].v.modelindex=2;
    ed[2].v.maxs[0]=7.32f;ed[2].v.maxs[2]=models[2].maxs[2];
    ed[3].v.classname=s_npc;ed[3].v.netname=s_other;ed[3].v.maxs[0]=7.32f;ed[3].v.maxs[2]=33;ed[3].v.modelindex=3;
    cl_entities[2].model=&models[2];cl_entities[2].angles[YAW]=180-90;      /* it faces him */
    VectorCopy(ed[2].v.origin,cl_entities[2].origin);
    field_ref._float=101;field_id.string=s_enemy_id;field_ref3._float=102;field_id3.string=s_other_id;
    field_hand._float=2;field_goal._float=1;
    key_dest=key_game;host_frametime=.05;sneaks=0;film_placed=0;cbuf_n=0;cbuf[0]=0;
}
static void bystander(float x,float y,float z){
    sv.num_edicts=cl.num_entities=4;ed[3].v.origin[0]=x;ed[3].v.origin[1]=y;ed[3].v.origin[2]=z;
    cl_entities[3].model=&models[3];VectorCopy(ed[3].v.origin,cl_entities[3].origin);
}
/* FRAMES of the fight under CAMERA; 1 when it pressed the attack */
static int fought(int all,int camera,int frames){
    draw(camera);typed(all,all?"once":"101");
    while(frames-->0 && aw_fight_frame){realtime+=host_frametime;aw_fight_frame();draw(camera);}
    return strstr(cbuf,"+attack")!=NULL;
}
static void over(int all){if(aw_fight_frame)typed(all,"off");if(aw_fight_frame)typed(1,"off");}

int main(void){
    char line[200];int camera,all,n;float focal[3];
    setvbuf(stdout,NULL,_IONBF,0);
    AW_FightInit();
    for(camera=0;camera<CAMERAS;camera++){
        const char *name=camera_names[camera];
        printf("-- drawn from %s\n",name);
        for(all=1;all>=0;all--){
            world(SKELETON,20);
            Q_snprintf(line,sizeof(line),"%s: %s strikes the skeleton in front of him",name,all?"fightallhostiles":"npcattack");
            check(fought(all,camera,40),line);over(all);
        }
        world(LOW,20);
        Q_snprintf(line,sizeof(line),"%s: ... and a body seven high",name);
        check(fought(1,camera,40),line);over(1);
        world(SKELETON,20);sneaks=9;
        Q_snprintf(line,sizeof(line),"%s: ... and the skeleton from the eye of one who sneaks",name);
        check(fought(1,camera,40),line);over(1);
        /* a post on his own line, 10 before him: no blow, whatever the picture shows */
        world(SKELETON,20);cl.num_statics=1;cl_static_entities[0].model=&models[1];cl_static_entities[0].origin[0]=14;
        Q_snprintf(line,sizeof(line),"%s: a post between the two: no blow",name);
        check(!fought(1,camera,40),line);over(1);
    }
    /* one who stands under the picture's crosshair, off his line: named by the HUD's pick, nothing to his blow */
    printf("-- a bystander under the film camera's crosshair\n");
    world(SKELETON,20);draw(FILM_RIGHT);
    {vec3_t f,r,u;AngleVectors(r_refdef.viewangles,f,r,u);bystander(film.focal[0]+26*f[0],film.focal[1]+26*f[1],0);}
    n=0;check(AW_InspectTarget(&n,focal)==1 && n==3,"the picture's crosshair is on the bystander");
    check(fought(1,FILM_RIGHT,40),"the fight strikes the enemy on his own line");over(1);
    n=0;check(AW_InspectTarget(&n,focal)==1 && n==3,"... the picture's crosshair still on the bystander");
    /* and the other way round: the bystander on his own line is no one to strike, though the picture shows none there */
    world(SKELETON,20);bystander(14,0,0);
    check(!fought(1,FILM_LEFT,40),"a bystander on his own line: no blow through her");over(1);
    printf("VERDICT: %d passed, %d failed\n",passed,failed);
    return failed?1:0;
}
