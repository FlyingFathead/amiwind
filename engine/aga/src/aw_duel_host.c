/* SPDX-License-Identifier: GPL-2.0-or-later
 * Private Pit proof. Tick on the game thread only. The host supplies local
 * fighter sheets, rules and collision. Neither client supplies a position.
 */
#include <math.h>
#include <string.h>
#include "aw_duel_host.h"

#define STEP (1.f/AW_DUEL_HZ)
/* Engine mathlib.c avoids 68040 traps in the library range reduction.
 * One wire turn is 65536 units. Pitch is signed, positive down. */
void Q_SinCosDeg(float degrees,float *s,float *c);
double Q_atan2(double y,double x);
#define DUEL_DEGREES (360.f/65536.f)
#define DIAMETER 14.64f
#define WIND 13      /* .90 s x .71, quantised to 20 Hz */
#define CYCLE 18
#define DOWN 54      /* knock_seconds fallback 2.667 seconds rounded up */

extern float aw_combat_difficulty, aw_combat_unarmoured;
float AW_CombatAttackFatigue(const aw_combat_settings_t *,const aw_fighter_t *,float);

int AW_DuelInputValid(const aw_duel_input_t *in) {
    return in && in->forward>=-127 && in->side>=-127 &&
        in->pitch>=-16384 && in->pitch<=16384 &&
        !(in->held&~(AW_DUEL_ATTACK|AW_DUEL_BLOCK)) && !in->tap;
}

static int valid_pair(const float p[2][3]) {
    float x=p[0][0]-p[1][0],y=p[0][1]-p[1][1];
    int i,j;
    for(i=0;i<2;i++)for(j=0;j<3;j++)
        if(!(p[i][j]>=-32768 && p[i][j]<32768))return 0;
    return x*x+y*y>=DIAMETER*DIAMETER;
}

static void publish(aw_duel_host_t *h) {
    int i;
    for(i=0;i<2;i++){
        aw_duel_player_t *p=&h->state.player[i];
        const aw_fighter_t *f=&h->fighter[i];
        p->health=f->health;p->fatigue=f->fatigue;
        p->knocked=f->knocked;p->dead=f->dead;
        p->attacking=f->attacking;
        p->blocking=!f->block_off && !f->knocked && !f->dead && f->shield && !AW_TWO_HANDED(f->weapon);
    }
}

int AW_DuelHostStart(aw_duel_host_t *h,const char *map,
    const aw_combat_settings_t *s,const aw_fighter_t f[2],
    const float spawn[2][3],const unsigned short yaw[2],const float speed[2],
    unsigned long seed,aw_duel_trace_t trace,void *world) {
    const float zero[2][3]={{0}};
    float out[2][3]={{0}};
    int i,clear=0;
    if(!h)return 0;
    h->state.phase=AW_DUEL_OFF;
    if(!map || strcmp(map,"vai000") || !s || !f || !spawn || !yaw || !speed ||
       !trace || !valid_pair(spawn) || !(s->fCombatDistance>0))return 0;
    for(i=0;i<2;i++)if(f[i].creature || f[i].paralyzed || f[i].dead || f[i].knocked ||
        f[i].weapon>=10 || f[i].weapon_skill>=27 || !(f[i].health>=1) ||
        !(f[i].fatigue>=0) || !(speed[i]>0 && speed[i]<=256))return 0;
    if(!trace(world,spawn,zero,out,&clear) || !valid_pair(out))return 0;
    memset(h,0,sizeof(*h));
    h->rules=s;h->trace=trace;h->world=world;
    AW_CombatSeed(&h->rng,seed);
    for(i=0;i<2;i++){
        h->fighter[i]=f[i];h->fighter[i].aware=1;h->fighter[i].block_off=1;
        h->fighter[i].attacking=h->fighter[i].moving=0;
        h->speed[i]=speed[i];h->state.player[i].yaw=yaw[i];
        memcpy(h->state.player[i].pos,out[i],sizeof(out[i]));
    }
    h->state.phase=AW_DUEL_PLAY;publish(h);
    return 1;
}

/* An early release gives a weaker blow. A held attack strikes at full draw.
 * Both use the same 18-tick minimum period. */
static float wind(aw_duel_host_t *h,int i,unsigned short held) {
    aw_fighter_t *f=&h->fighter[i];
    unsigned short n=h->charge[i];
    f->block_off=!(held&AW_DUEL_BLOCK);f->attacking=0;
    if(f->knocked){h->charge[i]=0;return 0;}
    if(h->cooldown[i]){h->cooldown[i]--;return 0;}
    if(held&AW_DUEL_ATTACK)n++;
    if(!n)return 0;
    f->attacking=1;
    if((held&AW_DUEL_ATTACK) && n<WIND){h->charge[i]=n;return 0;}
    h->charge[i]=0;
    h->cooldown[i]=CYCLE-n-(!(held&AW_DUEL_ATTACK));
    return (float)n/WIND;
}

static void strike(aw_duel_host_t *h,int i,float strength,int clear,
                   const aw_duel_input_t *in,aw_fighter_t *att,aw_fighter_t *victim) {
    const aw_duel_player_t *a=&h->state.player[i],*v=&h->state.player[1-i];
    float sy,cy,sp,cp,dir[3];
    float to[3],gap,angle,reach=AW_CombatReach(h->rules,att)*.25f;
    aw_swing_t hit;
    int j;
    Q_SinCosDeg(a->yaw*DUEL_DEGREES,&sy,&cy);
    Q_SinCosDeg(a->pitch*DUEL_DEGREES,&sp,&cp);
    dir[0]=cy*cp;dir[1]=sy*cp;dir[2]=-sp;
    for(j=0;j<3;j++)to[j]=v->pos[j]-a->pos[j];
    gap=(float)sqrt(to[0]*to[0]+to[1]*to[1])-DIAMETER;
    if(!clear || !AW_CombatContact(h->rules,to,24,33.25f,gap,to[2],reach,0,dir)){
        att->fatigue-=AW_CombatAttackFatigue(h->rules,att,strength);
        return;
    }
    Q_SinCosDeg(v->yaw*DUEL_DEGREES,&sy,&cy);
    angle=(float)(Q_atan2(to[1]*cy-to[0]*sy,-to[0]*cy-to[1]*sy)*57.29577951308232);
    /* The movement rule expects unit axes, including its 0.2 dead band.
     * Use the fighter's own input here, independent of solo attack assists. */
    AW_CombatSwing(h->rules,att,victim,AW_CombatMovementAttack(in->forward/127.f,in->side/127.f),
                   strength,angle,!victim->moving,&h->rng,&hit);
}

int AW_DuelHostStep(aw_duel_host_t *host,const aw_duel_input_t in[2]) {
    aw_duel_host_t h;
    float from[2][3],delta[2][3]={{0}},out[2][3]={{0}},power[2];
    aw_fighter_t att[2];
    int i,clear=0;
    if(!host || host->state.phase!=AW_DUEL_PLAY || !in ||
       !AW_DuelInputValid(in) || !AW_DuelInputValid(in+1))return 0;
    h=*host;
    for(i=0;i<2;i++){
        aw_fighter_t *f=&h.fighter[i];
        aw_duel_player_t *p=&h.state.player[i];
        double x=in[i].forward,y=in[i].side,n=sqrt(x*x+y*y);
        double scale=h.speed[i]*STEP/(n>127?n:127);
        memcpy(from[i],p->pos,sizeof(from[i]));
        AW_CombatRecover(h.rules,f,STEP);
        if(f->knocked==1 && h.down[i] && !--h.down[i])f->knocked=0;
        p->yaw=in[i].yaw;p->pitch=in[i].pitch;
        if(!f->knocked){
            float sy,cy;
            Q_SinCosDeg(in[i].yaw*DUEL_DEGREES,&sy,&cy);
            delta[i][0]=(float)((cy*x+sy*y)*scale);
            delta[i][1]=(float)((sy*x-cy*y)*scale);
        }
        power[i]=wind(&h,i,in[i].held);
    }
    if(!h.trace(h.world,from,delta,out,&clear) || !valid_pair(out))return 0;
    for(i=0;i<2;i++){
        h.fighter[i].moving=from[i][0]!=out[i][0] || from[i][1]!=out[i][1];
        memcpy(h.state.player[i].pos,out[i],sizeof(out[i]));
        att[i]=h.fighter[i];
    }
    /* Each outgoing attack reads its own pre-hit sheet. Incoming effects
     * accumulate on the target. Merge outgoing weapon wear and fatigue last.
     * The original rules expose three globals. Keep solo state intact. */
    if(power[0] || power[1]){
        int dice=aw_combat_dice;
        float difficulty=aw_combat_difficulty,raw=aw_combat_unarmoured;
        float before[2]={att[0].fatigue,att[1].fatigue};
        aw_combat_dice=1;aw_combat_difficulty=1;
        for(i=0;i<2;i++)if(power[i])strike(&h,i,power[i],clear,in+i,&att[i],&h.fighter[1-i]);
        aw_combat_dice=dice;aw_combat_difficulty=difficulty;aw_combat_unarmoured=raw;
        for(i=0;i<2;i++){
            aw_fighter_t *f=&h.fighter[i];
            f->fatigue+=att[i].fatigue-before[i];
            f->weapon=att[i].weapon;f->weapon_skill=att[i].weapon_skill;f->weapon_health=att[i].weapon_health;
            if(!f->dead && f->fatigue<0)f->knocked=2;
            if(f->knocked==1 && !h.down[i])h.down[i]=DOWN;
            if(f->dead || f->knocked){h.charge[i]=0;f->attacking=0;}
        }
    }
    if(h.fighter[0].dead)h.state.phase=h.fighter[1].dead?AW_DUEL_DRAW:AW_DUEL_P1;
    else if(h.fighter[1].dead)h.state.phase=AW_DUEL_P0;
    h.state.tick++;publish(&h);*host=h;
    return 1;
}
