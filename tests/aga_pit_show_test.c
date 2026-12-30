/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_pit_show.c (ARENA-DUEL-NO-ANIMATIONS-78): the acts, frames and events of a cable duel, from its states.
 * First on written states (a wind-up, a blow on its own tick, a miss known by the flag's fall, a wind-up broken by a
 * knockdown, the last blow whose flag never falls, states read twice or several ticks at once), then on the real
 * duel (aw_duel_host.c) played to its end and read every tick, every third tick and four times a tick. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_pit_show.h"

void Sys_Error(char *f,...){(void)f;assert(0);}

/* the shipped fighter's groups (42 frames) */
static const char layout[]="idle:0:8:0.3333 run:8:8:0.1167 attack:16:8:0.1500:0.667 hit:24:4:0.2500 "
    "knock:28:6:0.4444 death:34:8:0.2381 !attack:8888ee5a43c5dd53:rg95 !idle:12854b727904b53f:r=1";
static aw_pit_show_t show;
static aw_duel_state_t duel;
static double now;
static int e[2];

static void begin(void){
    int i;
    assert(AW_PitShowStart(&show,layout,42));
    memset(&duel,0,sizeof(duel));duel.phase=AW_DUEL_PLAY;now=10;
    for(i=0;i<2;i++){duel.player[i].health=90;duel.player[i].fatigue=200;duel.player[i].pos[0]=(float)(i*60);}
    AW_PitShowStep(&show,&duel,now,e);assert(!e[0] && !e[1]);
}
/* N ticks of the state as it stands; the events of the first one stay in e, none may follow */
static void ticks(int n){
    int first[2]={0,0},k;
    for(k=0;k<n;k++){
        duel.tick++;now+=.05;AW_PitShowStep(&show,&duel,now,e);
        if(!k){first[0]=e[0];first[1]=e[1];}else assert(!e[0] && !e[1]);
        AW_PitShowStep(&show,&duel,now+.02,e);assert(!e[0] && !e[1]);   /* the same state again: nothing twice */
    }
    e[0]=first[0];e[1]=first[1];
}
static int frame(int i){return AW_PitShowFrame(&show,i,now);}
static int in(int f,int base,int count){return f>=base && f<base+count;}

static void written(void){
    int k,f,last;
    aw_pit_show_t other;
    /* a layout the model cannot hold, a group missing: refused, the frame stays 0 */
    assert(!AW_PitShowStart(&other,layout,41) && AW_PitShowFrame(&other,0,1)==0);
    assert(!AW_PitShowStart(&other,"idle:0:8:0.3333 run:8:8:0.1167",42) && !AW_PitShowStart(&other,"",42));
    /* no duel yet: nothing happens */
    assert(AW_PitShowStart(&other,layout,42));memset(&duel,0,sizeof(duel));
    AW_PitShowStep(&other,&duel,1,e);assert(!e[0] && !e[1] && !other.seen);

    /* standing: the idle group; walking: the run group, and idle again when it stops */
    begin();ticks(2);assert(in(frame(0),0,8) && in(frame(1),0,8));
    for(k=0;k<10;k++){duel.player[1].pos[0]+=6;ticks(1);assert(in(frame(1),8,8) && in(frame(0),0,8));}
    ticks(5);assert(in(frame(1),0,8));

    /* a full draw: the attack group rises to the frame before the blow and holds there; the blow comes with the other's
     * lost health, the flag still up; no second swing when it falls a tick later */
    begin();duel.player[0].attacking=1;ticks(1);assert(e[0]==AW_PIT_DRAWS && !e[1]);
    for(last=16,k=0;k<11;k++){ticks(1);assert(!e[0] && !e[1]);f=frame(0);assert(in(f,16,5) && f>=last);last=f;}
    assert(last>=19);
    duel.player[1].health-=12;ticks(1);assert(e[0]==AW_PIT_SWUNG && e[1]==AW_PIT_HURT);
    assert(in(frame(0),21,3) && in(frame(1),24,4));
    duel.player[0].attacking=0;ticks(1);assert(!e[0] && !e[1]);
    ticks(5);assert(in(frame(0),0,8));
    ticks(20);assert(in(frame(1),0,8));                                  /* the hit has played out */

    /* a swing that hurt nobody (a miss or a block): known by the flag's fall, once */
    begin();duel.player[1].attacking=1;ticks(14);
    duel.player[1].attacking=0;ticks(1);assert(e[1]==AW_PIT_SWUNG && !e[0] && in(frame(1),21,3));
    /* a tap: up for one tick, then the swing */
    begin();duel.player[0].attacking=1;ticks(1);assert(e[0]==AW_PIT_DRAWS);
    duel.player[0].attacking=0;ticks(1);assert(e[0]==AW_PIT_SWUNG);

    /* a wind-up broken by a knockdown is no swing; it falls, lies, and gets up */
    begin();duel.player[0].attacking=1;ticks(6);
    duel.player[0].attacking=0;duel.player[0].knocked=1;ticks(1);assert(e[0]==AW_PIT_FELL && !e[1]);
    ticks(53);assert(frame(0)==31);
    duel.player[0].knocked=0;ticks(1);assert(!e[0] && in(frame(0),31,3));
    ticks(20);assert(in(frame(0),0,8));

    /* hit during its own wind-up: its swing goes on */
    begin();duel.player[0].attacking=1;ticks(5);
    duel.player[0].health-=5;ticks(1);assert(e[0]==AW_PIT_HURT && in(frame(0),16,5));

    /* both blows in one tick */
    begin();duel.player[0].attacking=duel.player[1].attacking=1;ticks(13);
    duel.player[0].health-=5;duel.player[1].health-=5;ticks(1);
    assert(e[0]==(AW_PIT_SWUNG|AW_PIT_HURT) && e[1]==(AW_PIT_SWUNG|AW_PIT_HURT));

    /* a held attack seen only in part: the pause between two blows was never read. Both blows are heard. */
    begin();duel.player[0].attacking=1;ticks(13);
    duel.player[1].health-=5;ticks(1);assert(e[0]==AW_PIT_SWUNG);
    duel.tick+=17;now+=.85;duel.player[1].health-=5;ticks(1);assert((e[0]&AW_PIT_SWUNG) && (e[1]&AW_PIT_HURT));

    /* the last blow: the flag stays up for good, the loser dies once and lies there */
    begin();duel.player[1].attacking=1;ticks(13);
    duel.player[0].health=0;duel.player[0].dead=1;duel.phase=AW_DUEL_P1;ticks(1);
    assert(e[1]==AW_PIT_SWUNG && e[0]==(AW_PIT_HURT|AW_PIT_DIED));
    assert(in(frame(0),34,8));
    for(last=34,k=0;k<60;k++){
        now+=.05;AW_PitShowStep(&show,&duel,now,e);assert(!e[0] && !e[1]);
        f=frame(0);assert(in(f,34,8) && f>=last);last=f;
    }
    assert(last==41 && in(frame(1),0,8));                                /* the winner stands */
}

/* the real duel on an open floor: a held attack against taps, to the end */
static int open_floor(void *world,const float from[2][3],const float delta[2][3],float out[2][3],int *clear){
    int i,k;(void)world;
    for(i=0;i<2;i++)for(k=0;k<3;k++)out[i][k]=from[i][k]+delta[i][k];
    *clear=1;return 1;
}
/* READ: ticks between two reads; AGAIN: reads of each state. Both fighters' blows counted against the lost health. */
static void played(int read,int again,int *blows,int *swings){
    static aw_duel_host_t host;static aw_combat_settings_t rules;aw_fighter_t f[2];
    static const float spawn[2][3]={{0,0,0},{0,40,0}},speed[2]={120,120};
    static const unsigned short yaw[2]={16384,49152};
    aw_duel_input_t in2[2];float health[2];int i,k,t,deaths=0,draws=0,hurt=0,lost=0;double at=5;
    memset(&rules,0,sizeof(rules));
    rules.fCombatDistance=128;rules.fHandToHandReach=1;rules.fCombatAngleXY=45;rules.fCombatAngleZ=45;
    rules.fFatigueBase=1;rules.fDamageStrengthBase=1;rules.fFatigueAttackBase=2;rules.fKnockDownMult=100;
    memset(f,0,sizeof(f));
    for(i=0;i<2;i++){
        f[i].weapon=2;f[i].weapon_skill=AW_SK_LONG;f[i].reach=1;f[i].speed=1;f[i].attributes[AW_AGI]=10;
        f[i].skills[AW_SK_LONG]=60;f[i].health=f[i].health_max=60;f[i].fatigue=f[i].fatigue_max=500;
        memset(f[i].damage,6,sizeof(f[i].damage));
    }
    assert(AW_DuelHostStart(&host,"vai000",&rules,f,spawn,yaw,speed,7,open_floor,NULL));
    assert(AW_PitShowStart(&show,layout,42));*blows=*swings=0;
    AW_PitShowStep(&show,&host.state,at,e);
    health[0]=health[1]=60;
    for(t=1;t<4000 && host.state.phase==AW_DUEL_PLAY;t++){
        memset(in2,0,sizeof(in2));in2[0].yaw=yaw[0];in2[1].yaw=yaw[1];
        in2[0].held=AW_DUEL_ATTACK;in2[1].held=(t/7)%3?AW_DUEL_ATTACK:0;
        assert(AW_DuelHostStep(&host,in2));at+=.05;
        for(i=0;i<2;i++)if(host.state.player[i].health<health[i]){lost++;health[i]=host.state.player[i].health;}
        if(t%read && host.state.phase==AW_DUEL_PLAY)continue;
        for(k=0;k<again;k++){
            AW_PitShowStep(&show,&host.state,at+k*.01,e);
            for(i=0;i<2;i++){
                if(e[i]&AW_PIT_SWUNG)++*swings;
                if(e[i]&AW_PIT_HURT){hurt++;assert(e[1-i]&AW_PIT_SWUNG);}      /* never a hit without its blow */
                if(e[i]&AW_PIT_DIED)deaths++;
                if(e[i]&AW_PIT_DRAWS)draws++;
                {int fr=AW_PitShowFrame(&show,i,at+k*.01);assert(fr>=0 && fr<42);}
            }
        }
    }
    assert(host.state.phase!=AW_DUEL_PLAY && deaths==1 && draws>0 && hurt==lost);
    *blows=hurt;
}
int main(void){
    int blows,swings,b,s;
    written();
    played(1,1,&blows,&swings);assert(blows>=10 && swings>=blows);
    played(1,4,&b,&s);assert(b==blows && s==swings);                     /* four frames a tick: the same blows */
    played(3,1,&b,&s);assert(b==blows);                                  /* three ticks a frame: every hit is there */
    printf("PASS duel presentation: %d hits, %d swings, frames, falls, no event twice\n",blows,swings);
    return 0;
}
