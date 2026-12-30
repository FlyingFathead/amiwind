/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Synthetic level only. No map, actor, save or networking side effects. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_duel_host.h"

extern float aw_combat_difficulty,aw_combat_unarmoured;
typedef struct { int avail,visible; } room_t;
static int floor_trace(void *ptr,const float from[2][3],const float delta[2][3],
                       float out[2][3],int *clear){
    const room_t *r=ptr;
    int i,j;
    if(!r || !r->avail)return 0;
    for(i=0;i<2;i++)for(j=0;j<3;j++){
        float p=from[i][j]+delta[i][j];
        out[i][j]=p>64?64:p<-64?-64:p;
    }
    if(out[0][0]+14.64f>out[1][0])memcpy(out,from,6*sizeof(float));
    *clear=r->visible;
    return 1;
}
static aw_combat_settings_t rules;
static aw_fighter_t fighter[2];
static const float spawn[2][3]={{-10,0,0},{10,0,0}};
static const float speed[2]={60,60};
static const unsigned short yaw[2]={0,32768};
static room_t room={1,1};
static aw_duel_host_t h;
static aw_duel_input_t in[2];

static int begin(const char *map) {
    memset(in,0,sizeof(in));in[1].yaw=32768;
    return AW_DuelHostStart(&h,map,&rules,fighter,spawn,yaw,speed,42,floor_trace,&room);
}

static void step(int n) {
    while(n--)assert(AW_DuelHostStep(&h,in));
}

/* No solo "Always use best attack" assist in the Pit. Charge standing still,
 * then change movement on the strike tick. Each requested blow is weaker
 * than the best attack of that weapon. Check the published damage. */
static void movement_attacks(void) {
    static const struct {int forward,side,damage;} cases[]={
        {0,0,3}, {0,-127,5}, {0,127,5}, {-127,0,7}, {127,0,7},
        /* 0.2 of 127 is 25.4. Compare absolute axis magnitudes. */
        {1,0,3}, {0,-25,3}, {0,26,5}, {-25,0,3}, {-26,0,7},
        {-105,80,3}, {-106,80,7}, {80,-105,3}, {80,-106,5}
    };
    int i;
    unsigned int j;
    for(i=0;i<2;i++)for(j=0;j<sizeof(cases)/sizeof(cases[0]);j++){
        aw_fighter_t *f=&fighter[i];
        int best=cases[j].damage==7?AW_ATTACK_SLASH:AW_ATTACK_THRUST;
        f->damage[AW_ATTACK_CHOP][0]=f->damage[AW_ATTACK_CHOP][1]=3;
        f->damage[AW_ATTACK_SLASH][0]=f->damage[AW_ATTACK_SLASH][1]=5;
        f->damage[AW_ATTACK_THRUST][0]=f->damage[AW_ATTACK_THRUST][1]=7;
        f->damage[best][0]=f->damage[best][1]=9;
        assert(AW_CombatBestAttackPlayer(f)==best);
        assert(begin("vai000"));
        in[i].held=AW_DUEL_ATTACK;step(12);
        in[i].forward=cases[j].forward;in[i].side=cases[j].side;
        step(1);
        assert(h.state.player[1-i].health==10-cases[j].damage);
        assert(h.state.player[i].health==10 && h.state.phase==AW_DUEL_PLAY);
        memset(f->damage,10,sizeof(f->damage));
    }
}


int main(void) {
    int i;
    aw_duel_host_t saved;
    rules.fCombatDistance=128;rules.fHandToHandReach=1;
    rules.fCombatAngleXY=45;rules.fCombatAngleZ=45;
    rules.fFatigueBase=1;rules.fDamageStrengthBase=1;
    rules.fFatigueAttackBase=2;rules.fKnockDownMult=100;
    rules.fCombatBlockLeftAngle=-40;rules.fCombatBlockRightAngle=40;
    rules.iBlockMinChance=rules.iBlockMaxChance=100;
    for(i=0;i<2;i++){
        aw_fighter_t *f=fighter+i;
        f->weapon=2;f->weapon_skill=AW_SK_LONG;f->reach=1;f->speed=1;
        f->attributes[AW_AGI]=10;f->skills[AW_SK_LONG]=100;
        f->health=f->health_max=10;f->fatigue=f->fatigue_max=50;
        memset(f->damage,10,sizeof(f->damage));
    }
    movement_attacks();
    assert(!begin("charplane"));assert(!begin("vivec_arena"));assert(!begin("vai000t0"));
    room.avail=0;assert(!begin("vai000"));room.avail=1;
    fighter[0].weapon=11;assert(!begin("vai000"));fighter[0].weapon=2;
    assert(begin("vai000"));assert(h.state.phase==AW_DUEL_PLAY);
    saved=h;
    in[1].tap=1;assert(!AW_DuelHostStep(&h,in));in[1].tap=0;
    in[0].forward=-128;assert(!AW_DuelHostStep(&h,in));in[0].forward=0;
    in[0].pitch=16385;assert(!AW_DuelHostStep(&h,in));in[0].pitch=0;
    in[1].held=4;assert(!AW_DuelHostStep(&h,in));in[1].held=0;
    room.avail=0;assert(!AW_DuelHostStep(&h,in));room.avail=1;
    assert(!memcmp(&saved,&h,sizeof(h)));
    in[0].forward=127;in[0].side=127;in[1].forward=64;
    step(1);
    assert(fabs(hypot(h.state.player[0].pos[0]+10,h.state.player[0].pos[1])-3)<.0001);
    assert(h.state.player[1].pos[0]<10 && h.state.tick==1);
    step(1);assert(h.state.player[1].pos[0]-h.state.player[0].pos[0]>=14.64f);
    assert(begin("vai000"));
    in[0].held=in[1].held=AW_DUEL_ATTACK;
    aw_combat_dice=0;aw_combat_difficulty=2;aw_combat_unarmoured=99;
    step(12);assert(h.state.phase==AW_DUEL_PLAY && h.state.player[1].attacking);
    step(1);assert(h.state.phase==AW_DUEL_DRAW && h.state.player[0].dead && h.state.player[1].dead);
    assert(h.state.player[0].fatigue==48 && h.state.player[1].fatigue==48);
    assert(!AW_DuelHostStep(&h,in) && h.state.tick==13);
    assert(aw_combat_dice==0 && aw_combat_difficulty==2 && aw_combat_unarmoured==99);
    assert(begin("vai000"));in[1].held=AW_DUEL_ATTACK;step(13);assert(h.state.phase==AW_DUEL_P1);
    assert(begin("vai000"));room.visible=0;in[0].held=AW_DUEL_ATTACK;step(13);
    assert(h.state.player[1].health==10 && h.state.player[0].fatigue==48);
    room.visible=1;step(17);assert(h.state.phase==AW_DUEL_PLAY);step(1);assert(h.state.phase==AW_DUEL_P0);
    assert(begin("vai000"));in[0].yaw=32768;in[0].held=AW_DUEL_ATTACK;step(13);
    assert(h.state.player[1].health==10);
    fighter[1].shield=1;assert(begin("vai000"));
    in[1].held=AW_DUEL_BLOCK;in[0].held=AW_DUEL_ATTACK;step(13);
    assert(h.state.player[1].blocking && h.state.player[1].health==10);
    in[1].yaw=0;step(18);assert(h.state.phase==AW_DUEL_P0);
    assert(begin("vai000"));in[0].held=AW_DUEL_ATTACK;step(1);in[0].held=0;step(1);
    assert(h.state.phase==AW_DUEL_P0);
    puts("PASS private 20 Hz host / real combat rules / synthetic paired trace");
    return 0;
}
