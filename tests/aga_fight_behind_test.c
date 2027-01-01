/* SPDX-License-Identifier: GPL-2.0-or-later
 * One who stands behind the enemy does not hold an automated fight's swing (FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79). On the
 * v0.0.79-dev2 image (Vivec, Black Shalk Cornerclub, map vqi005, the fighter at local 126 -71, facing W) Felvos Droryn, a
 * guest of the club, stood at a gap of 31 behind Favel Gobor (gap 15.6 to 18.3) and then behind Urven Davor (11.2 to
 * 12.6), within the weapon's reach of 32. The blow takes the nearest body in its way, never him, and no swing started for
 * 14 seconds and for 30: three swings in 94 seconds of fight.
 *
 * Real code: the fight (aw_fight.c and its rules) with the world of tests/aga_fight_camera_test.c. Here the hands swing as
 * the game's do (0.9 s, the blow decided at its hit key, 0.71 of it), the reach is the run's, the blow takes the nearest
 * living body in the view's column, else in the hit cone (aw_combat.c blow_target), and the other one may walk, and may
 * fell the enemy. What must hold as before: a companion before the enemy or beside him holds the swing, and no blow ever
 * lands on one the fight does not strike (FIGHTALL-SWINGS-THROUGH-ALLY-74). */
#define main camera_main
#define AW_CombatBlowTarget camera_blow_target
#define AW_CombatReach camera_reach
#define AW_CombatSlotState camera_slot_state
#define AW_ActorIsDead camera_is_dead
#define AW_ActorIsAlive camera_is_alive
#define AW_ActorHealth camera_health
#define GetEdictFieldValue camera_field_value
#include "aga_fight_camera_test.c"
#undef main
#undef AW_CombatBlowTarget
#undef AW_CombatReach
#undef AW_CombatSlotState
#undef AW_ActorIsDead
#undef AW_ActorIsAlive
#undef AW_ActorHealth
#undef GetEdictFieldValue
#include "aw_hand_models.h"

#define HALF 7.32f
#define REACH 32.0f
#define SWING .9f                       /* seconds: the hands' clip; the blow is decided at .71 of it */
enum {THE_FIGHTER=1,THE_FOE,THE_OTHER};

static int dead[4];
static eval_t field_started;
int AW_ActorIsDead(struct edict_s *e){return dead[NUM_FOR_EDICT(e)];}
int AW_ActorIsAlive(struct edict_s *e){return !dead[NUM_FOR_EDICT(e)];}
float AW_ActorHealth(struct edict_s *e){return dead[NUM_FOR_EDICT(e)]?0:40;}
int AW_CombatSlotState(edict_t *e,float *health){if(health)*health=AW_ActorHealth(e);return e==&ed[THE_FOE] && !dead[THE_FOE];}
float AW_CombatReach(const aw_combat_settings_t *s,const aw_fighter_t *f){(void)s;(void)f;return REACH*4;}
float AW_HandDuration(int clip,float fallback){return clip==AW_HAND_PUNCH?SWING:fallback;}
float Cvar_VariableValue(char *name){return !strcmp(name,"aw_combat_readout")?1:!strcmp(name,"aw_combat_punch_hit")?.71f:0;}
eval_t *GetEdictFieldValue(edict_t *e,char *name){
    if(e==&ed[THE_FIGHTER] && !strcmp(name,"aw_hand_started"))return &field_started;
    return camera_field_value(e,name);
}
/* the blow along the heading YAW: the nearest living body in the column, else in the hit cone; 0 no one */
static int blow_along(float yaw,float *gap){
    float fw[2],best=0;int i,pass,found=0;
    fw[0]=(float)cos(yaw/57.29578);fw[1]=(float)sin(yaw/57.29578);
    for(pass=0;pass<2 && !found;pass++)for(i=THE_FOE;i<sv.num_edicts;i++){
        float x=ed[i].v.origin[0]-ed[1].v.origin[0],y=ed[i].v.origin[1]-ed[1].v.origin[1];
        float f=x*fw[0]+y*fw[1],s=(float)fabs(x*fw[1]-y*fw[0]),d=(float)sqrt(x*x+y*y);
        if(dead[i] || f<=0 || d-2*HALF>REACH || (pass?s>d*60/90:s>HALF) || (found && d>=best))continue;
        best=d;found=i;
    }
    if(gap)*gap=found?best-2*HALF:0;
    return found;
}
edict_t *AW_CombatBlowTarget(edict_t *p,float *gap,const char **how);
edict_t *AW_CombatBlowTarget(edict_t *p,float *gap,const char **how){
    int n=blow_along(cl.viewangles[YAW],gap);(void)p;
    if(how)*how="the crosshair's column";
    return n?&ed[n]:NULL;
}

/* ---- one fight; a press of the attack button swings once, held or not (aw_hands.c AW_HandsTick) */
typedef struct {
    float foe;                          /* the enemy's gap */
    float x,y;                          /* where the other one stands */
    int walks;                          /* he walks at 60 a second to WX WY once the first swing has begun */
    float wx,wy;
    int felled;                         /* the enemy falls to another's blow in the middle of the first swing */
} scene_t;
typedef struct {int swings,foe,other,air,open;} sum_t;   /* the blows by whom they met; OPEN: the other one would have been met
                                                             * had the view stayed on the enemy */
static int pressed,latched;
static void buttons(void){              /* what the fight typed since the last frame */
    char *s=cbuf;
    for(;*s;s++){if(!strncmp(s,"+attack",7))pressed=1;else if(!strncmp(s,"-attack",7))pressed=latched=0;}
    cbuf_n=0;cbuf[0]=0;
}
static sum_t fight(int all,const scene_t *c,float seconds){
    sum_t r;int struck=1,first=1;float straight=0;double begun=-1;
    memset(&r,0,sizeof(r));memset(dead,0,sizeof(dead));pressed=latched=0;field_started._float=-1;
    world(SKELETON,c->foe);bystander(c->x,c->y,0);
    draw(OWN_EYES);typed(all,all?"once":"101");
    for(;seconds>0 && aw_fight_frame;seconds-=(float)host_frametime){
        double now=sv.time+=host_frametime;realtime+=host_frametime;
        aw_fight_frame();draw(OWN_EYES);buttons();
        if(begun>=0 && !struck && now-begun>=.71*SWING){
            int who=blow_along(cl.viewangles[YAW],NULL);struck=1;
            if(who==THE_FOE)r.foe++;else if(who==THE_OTHER)r.other++;else r.air++;
            if(blow_along(straight,NULL)==THE_OTHER)r.open++;
        }
        if(begun>=0 && now-begun>=SWING){begun=-1;field_hand._float=2;}
        if(begun<0 && pressed && !latched && field_hand._float==2){
            begun=now;struck=0;latched=1;r.swings++;field_hand._float=3;field_started._float=(float)now;straight=cl.viewangles[YAW];
        }
        if(begun<0)first=first && !r.swings;
        if(c->felled && first && begun>=0 && now-begun>.3)dead[THE_FOE]=1;
        if(c->walks && r.swings){
            float dx=c->wx-ed[3].v.origin[0],dy=c->wy-ed[3].v.origin[1],d=(float)sqrt(dx*dx+dy*dy),k=(float)(60*host_frametime);
            if(d<=k)k=d;
            if(d>0){ed[3].v.origin[0]+=dx/d*k;ed[3].v.origin[1]+=dy/d*k;VectorCopy(ed[3].v.origin,cl_entities[3].origin);}
        }
    }
    printf("  -> %d swings: %d on the enemy, %d on the other one, %d in the air\n",r.swings,r.foe,r.other,r.air);
    over(all);
    return r;
}

int main(void){
    static const float gobor[5]={15.6f,15.8f,17.5f,17.9f,18.3f},davor[4]={11.2f,11.8f,12.2f,12.6f};
    scene_t c;sum_t r;int all,i;char line[200];const float at=31+2*HALF;
    setvbuf(stdout,NULL,_IONBF,0);
    AW_FightInit();
    aw_combat_settings.fCombatAngleXY=60;
    for(all=1;all>=0;all--){
        const char *name=all?"fightallhostiles":"npcattack";
        printf("-- %s: the guest at a gap of 31 behind the enemy, standing\n",name);
        for(i=0;i<9;i++){
            memset(&c,0,sizeof(c));c.foe=i<5?gobor[i]:davor[i-5];c.x=at;
            r=fight(all,&c,i<5?14:30);
            Q_snprintf(line,sizeof(line),"%s: the enemy at a gap of %.1f: struck, and no one else",name,c.foe);
            check(r.swings>=(i<5?7:15) && r.foe>=r.swings-1 && !r.other,line);
        }
        printf("-- %s: he comes round the enemy into the blow's way after the swing began\n",name);
        memset(&c,0,sizeof(c));c.foe=18.3f;c.x=at;c.y=9;c.walks=1;c.wx=14;c.wy=2;
        r=fight(all,&c,3);
        check(r.swings==1 && r.open==1,"... the swing had begun, and he stood in its way at its hit");
        check(!r.other && r.air==1,"... the view off him: the blow met no one");
        printf("-- %s: another's blow fells the enemy in the middle of the swing\n",name);
        memset(&c,0,sizeof(c));c.foe=15.6f;c.x=at;c.felled=1;
        r=fight(all,&c,3);
        check(r.swings==1 && r.open==1,"... the guest was the next in the blow's way");
        check(!r.other && r.air==1,"... the view off him: the blow met no one");
        printf("-- %s: a companion beside the enemy, in front of him, and close behind him\n",name);
        memset(&c,0,sizeof(c));c.foe=15.6f;c.x=15.6f+2*HALF;c.y=14;
        r=fight(all,&c,1.5f);check(!r.swings,"beside him, at his own distance: no swing");
        c.x=20;c.y=9;
        r=fight(all,&c,1.5f);check(!r.swings,"before him, at the column's edge: no swing");
        c.x=15.6f+2*HALF+7;c.y=4;
        r=fight(all,&c,1.5f);check(!r.swings,"half a body behind him: no swing");
    }
    printf("VERDICT: %d passed, %d failed\n",passed,failed);
    return failed!=0;
}
