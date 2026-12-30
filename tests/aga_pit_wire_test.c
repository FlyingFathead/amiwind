/* SPDX-License-Identifier: GPL-2.0-or-later
 * Two byte streams, one authoritative host, real melee rules, synthetic floor.
 * No engine, emulator, device, game files or network connection.
 */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_pit_wire.h"

enum { HELLO_SIZE=20, INPUT_SIZE=23, VIEW_SIZE=57, ACK_SIZE=20 };
typedef struct { unsigned char b[AW_PIT_FRAME]; int n; } frame_t;
typedef struct { aw_pit_link_t h, c; aw_duel_host_t sim; } pair_t;
static aw_combat_settings_t rules;

static int floor_trace(void *unused, const float from[2][3], const float delta[2][3],
                       float out[2][3], int *clear)
{
    int i, j;
    (void)unused;
    for (i=0;i<2;i++) for (j=0;j<3;j++) out[i][j]=from[i][j]+delta[i][j];
    *clear=1;
    return 1;
}

static void start(pair_t *p)
{
    const float spawn[2][3]={{-10,0,0},{10,0,0}}, speed[2]={60,60};
    const unsigned short yaw[2]={0,32768};
    aw_fighter_t f[2];
    int i;
    memset(f,0,sizeof f);
    rules.fCombatDistance=128;
    rules.fHandToHandReach=1;
    rules.fCombatAngleXY=rules.fCombatAngleZ=45;
    rules.fFatigueBase=rules.fDamageStrengthBase=1;
    rules.fFatigueAttackBase=2;
    rules.fKnockDownMult=100;
    for (i=0;i<2;i++) {
        f[i].weapon=2;
        f[i].weapon_skill=AW_SK_LONG;
        f[i].reach=f[i].speed=1;
        f[i].attributes[AW_AGI]=10;
        f[i].skills[AW_SK_LONG]=100;
        f[i].health=f[i].health_max=10;
        f[i].fatigue=f[i].fatigue_max=50;
        memset(f[i].damage,10,sizeof f[i].damage);
    }
    assert(AW_DuelHostStart(&p->sim,"vai000",&rules,f,spawn,yaw,speed,42,floor_trace,NULL));
    assert(AW_PitStart(&p->h,1,"vai000",0x1200ff00UL,0x34340011UL,0));
    assert(AW_PitStart(&p->c,0,"vai000",0x00c000d9UL,0x34340011UL,0));
}

static frame_t send_frame(aw_pit_link_t *from, const aw_duel_input_t *in,
                          const aw_duel_state_t *view, int expected)
{
    frame_t f;
    f.n=AW_PitSend(from,in,view,f.b);
    assert(f.n==expected && f.n<=AW_PIT_FRAME);
    assert(f.b[f.n-1]==0 && !memchr(f.b,0,f.n-1));
    return f;
}

static void feed(aw_pit_link_t *to, frame_t f, double now)
{
    /* A frame may arrive one byte per read. Require its delimiter. */
    int i;
    double last=to->last;
    for (i=0;i<f.n-1;i++) AW_PitFeed(to,f.b+i,1,now);
    assert(to->last==last);
    AW_PitFeed(to,f.b+i,1,now);
}

static void handshake(pair_t *p)
{
    unsigned char buf[AW_PIT_FRAME];
    frame_t offer, ready;
    start(p);
    assert(!AW_PitSend(&p->c,NULL,NULL,buf));
    /* Lose the first offer, ready and initial snapshot. */
    (void)send_frame(&p->h,NULL,NULL,HELLO_SIZE);
    assert(!p->c.peer);
    offer=send_frame(&p->h,NULL,NULL,HELLO_SIZE);
    feed(&p->c,offer,.1);
    assert(p->c.peer==p->h.local && p->c.status==AW_PIT_WAIT);
    (void)send_frame(&p->c,NULL,NULL,HELLO_SIZE);
    assert(p->h.status==AW_PIT_WAIT);
    ready=send_frame(&p->c,NULL,NULL,HELLO_SIZE);
    feed(&p->h,ready,.2);
    assert(p->h.peer==p->c.local && p->h.status==AW_PIT_PLAY);
    (void)send_frame(&p->h,NULL,&p->sim.state,VIEW_SIZE);
    assert(p->c.status==AW_PIT_WAIT);
    feed(&p->c,send_frame(&p->h,NULL,&p->sim.state,VIEW_SIZE),.3);
    assert(p->c.status==AW_PIT_PLAY && p->c.view.phase==AW_DUEL_PLAY);
    feed(&p->c,offer,.4);
    feed(&p->h,ready,.4);
    assert(p->c.last==.3 && p->h.last==.2);
}

static void setup_checks(void)
{
    pair_t p;
    frame_t offer;
    unsigned char out[AW_PIT_FRAME];
    assert(!AW_PitStart(&p.h,1,"vivec_arena",1,1,0));
    assert(!AW_PitStart(&p.h,1,"vai000",0,1,0));
    assert(!AW_PitStart(&p.h,1,"vai000",1,0,0));
    start(&p);
    assert(AW_PitPoll(&p.h,29.99)==AW_PIT_WAIT);
    assert(AW_PitPoll(&p.h,30)==AW_PIT_LOST);
    start(&p);
    assert(AW_PitStart(&p.c,0,"vai000",42,777,0));
    offer=send_frame(&p.h,NULL,NULL,HELLO_SIZE);
    feed(&p.h,offer,.1);
    assert(!p.h.received && p.h.status==AW_PIT_WAIT);
    feed(&p.c,offer,.1);
    assert(p.c.status==AW_PIT_MISMATCH && !AW_PitSend(&p.c,NULL,NULL,out));
}

static void noise_and_loss(void)
{
    pair_t p;
    aw_pit_link_t foreign;
    aw_duel_input_t in={0}, zero={0};
    frame_t old, current, late, bits;
    unsigned char data[AW_PIT_FRAME*3];
    int n;
    handshake(&p);
    in.tap=1;
    assert(AW_PitSend(&p.c,&in,NULL,data)==-1);
    in.tap=0;
    in.forward=-127; in.side=127; in.yaw=65535; in.pitch=-16384; in.held=AW_DUEL_ATTACK;
    old=send_frame(&p.c,&in,NULL,INPUT_SIZE);
    in.forward=17;
    current=send_frame(&p.c,&in,NULL,INPUT_SIZE);
    bits=current;
    bits.b[3]^=1;
    feed(&p.h,bits,.5);
    memset(data,1,sizeof data);
    data[AW_PIT_FRAME+3]=0;
    AW_PitFeed(&p.h,data,AW_PIT_FRAME+4,.5);
    assert(p.h.last==.2 && !p.h.have_input);
    /* A correct checksum alone cannot identify the previous round or another receiver. */
    foreign=p.c;
    foreign.local++;
    feed(&p.h,send_frame(&foreign,&in,NULL,INPUT_SIZE),.6);
    foreign=p.c;
    foreign.peer++;
    feed(&p.h,send_frame(&foreign,&in,NULL,INPUT_SIZE),.6);
    assert(!p.h.have_input && p.h.last==.2);
    /* Deliver two concatenated frames with the newer command first. */
    memcpy(data,current.b,current.n);
    memcpy(data+current.n,old.b,old.n);
    AW_PitFeed(&p.h,data,current.n+old.n,.7);
    assert(p.h.have_input && p.h.remote.forward==17 && p.h.remote.side==127);
    assert(p.h.remote.yaw==65535 && p.h.remote.pitch==-16384);
    feed(&p.h,current,.9);
    assert(p.h.last==.7 && p.h.remote.held==AW_DUEL_ATTACK);
    /* Cross the 16-bit sequence boundary and ignore a late pre-wrap input. */
    p.h.seen=p.c.sent=65534;
    late=send_frame(&p.c,&in,NULL,INPUT_SIZE);
    in.forward=45;
    feed(&p.h,send_frame(&p.c,&in,NULL,INPUT_SIZE),1);
    feed(&p.h,late,1.1);
    assert(!p.h.seen && p.h.remote.forward==45 && p.h.last==1);
    assert(AW_PitPoll(&p.h,2.99)==AW_PIT_PLAY && AW_PitPoll(&p.h,3)==AW_PIT_LOST);
    assert(!p.h.have_input && !memcmp(&p.h.remote,&zero,sizeof zero));
    n=AW_PitSend(&p.c,&in,NULL,data);
    assert(n==INPUT_SIZE);
    AW_PitFeed(&p.h,data,n,3.1);
    assert(p.h.status==AW_PIT_LOST && !p.h.have_input);
    assert(AW_PitPoll(&p.c,3.1)==AW_PIT_LOST);
}

static void taunts(void)
{
    pair_t p;
    aw_duel_input_t in={0};
    aw_pit_link_t plain,foreign;
    unsigned short voice[2]={19,65535}, heard[2], bad[2]={20,0};
    unsigned char bytes[AW_PIT_FRAME],other[AW_PIT_FRAME];
    int n,i;
    start(&p);
    assert(!AW_PitTaunt(&p.h,voice,0));
    handshake(&p);
    assert(!AW_PitTaunt(&p.h,bad,.5));
    plain=p.h;
    assert(AW_PitTaunt(&p.h,voice,.5));
    assert(!AW_PitTaunt(&p.h,voice,3.5)); /* cannot replace an unsent cue */
    n=AW_PitSend(&p.h,NULL,&p.sim.state,bytes);
    assert(n==VIEW_SIZE+20 && n<=AW_PIT_FRAME);
    assert(AW_PitSend(&plain,NULL,&p.sim.state,other)==VIEW_SIZE);
    assert(!memcmp(bytes,other,VIEW_SIZE) && p.h.sent==plain.sent);
    for(i=0;i<n-1;i++)AW_PitFeed(&p.c,bytes+i,1,.5);
    assert(!AW_PitTakeTaunt(&p.c,heard));
    AW_PitFeed(&p.c,bytes+i,1,.6);
    assert(p.c.last==.5 && p.c.seen==plain.sent && AW_PitTakeTaunt(&p.c,heard));
    assert(heard[0]==19 && heard[1]==65535 && !AW_PitTakeTaunt(&p.c,heard));
    assert(!AW_PitTaunt(&p.h,voice,3.49));
    /* A second, correctly addressed cue cannot bypass the receiver's cooldown. */
    assert(AW_PitTaunt(&plain,voice,.7));
    n=AW_PitSend(&plain,NULL,&p.sim.state,other);
    AW_PitFeed(&p.c,other,n,.7);
    assert(p.c.last==.7 && !AW_PitTakeTaunt(&p.c,heard));
    p.h.sent=plain.sent;
    for(i=1;i<=3;i++)feed(&p.c,send_frame(&p.h,NULL,&p.sim.state,VIEW_SIZE),i);
    AW_PitFeed(&p.c,bytes+VIEW_SIZE,20,3.59);
    assert(!AW_PitTakeTaunt(&p.c,heard)); /* late, wrong sequence */
    assert(AW_PitTaunt(&p.h,voice,3.61));
    n=AW_PitSend(&p.h,NULL,&p.sim.state,bytes);
    AW_PitFeed(&p.c,bytes,n,3.61);
    assert(AW_PitTakeTaunt(&p.c,heard));
    assert(AW_PitPoll(&p.c,5.62)==AW_PIT_LOST && !AW_PitTaunt(&p.c,voice,5.62));

    handshake(&p);
    p.h.seen=p.c.sent=65535;
    in.forward=87;voice[0]=voice[1]=0;
    assert(AW_PitTaunt(&p.c,voice,.5));
    foreign=p.c;foreign.local++;
    n=AW_PitSend(&p.c,&in,NULL,bytes);
    assert(n==INPUT_SIZE+20 && !p.c.sent);
    AW_PitFeed(&p.h,bytes+INPUT_SIZE,20,.5);
    assert(!AW_PitTakeTaunt(&p.h,heard) && !p.h.have_input);
    plain=p.h;
    AW_PitFeed(&plain,bytes,INPUT_SIZE,.5);
    assert(AW_PitSend(&foreign,&in,NULL,other)==n);
    AW_PitFeed(&plain,other+INPUT_SIZE,20,.6);
    assert(!AW_PitTakeTaunt(&plain,heard));
    plain=p.h;bytes[n-2]^=1;
    AW_PitFeed(&plain,bytes,n,.5);
    assert(plain.remote.forward==87 && !AW_PitTakeTaunt(&plain,heard));
    bytes[n-2]^=1;
    AW_PitFeed(&p.h,bytes,n,.5);
    assert(!p.h.seen && p.h.remote.forward==87 && AW_PitTakeTaunt(&p.h,heard));
    assert(!heard[0] && !heard[1]);
    assert(AW_PitTaunt(&p.h,voice,.6));
    p.sim.state.phase=AW_DUEL_DRAW;
    feed(&p.c,send_frame(&p.h,NULL,&p.sim.state,VIEW_SIZE),.6);
    assert(!AW_PitTakeTaunt(&p.c,heard) && !AW_PitTaunt(&p.h,voice,4));
}


static void round_trip(int phase)
{
    pair_t p;
    aw_duel_input_t in[2]={{0}}, control={0};
    frame_t f;
    double now;
    int i;
    handshake(&p);
    in[0].held=phase==AW_DUEL_P1 ? 0 : AW_DUEL_ATTACK;
    control.yaw=32768;
    control.held=phase==AW_DUEL_P0 ? 0 : AW_DUEL_ATTACK;
    for (i=1;i<=13;i++) {
        now=.5+(double)i/AW_DUEL_HZ;
        f=send_frame(&p.c,&control,NULL,INPUT_SIZE);
        if (i!=5) feed(&p.h,f,now); /* lose one held input */
        assert(p.h.have_input);
        in[1]=p.h.remote;
        assert(AW_DuelHostStep(&p.sim,in));
        f=send_frame(&p.h,NULL,&p.sim.state,VIEW_SIZE);
        if (i!=6 && i!=13) feed(&p.c,f,now);
        if (i==6) assert(p.c.view.tick==5);
        if (i==7) assert(p.c.view.tick==7);
    }
    assert(p.h.status==AW_PIT_RESULT && p.h.view.phase==phase && !p.h.confirmed);
    assert(p.c.status==AW_PIT_PLAY && p.c.view.tick==12);
    feed(&p.c,send_frame(&p.h,NULL,&p.sim.state,VIEW_SIZE),1.25);
    assert(p.c.status==AW_PIT_RESULT && p.c.view.phase==phase && p.c.view.tick==13);
    for (i=0;i<2;i++) {
        const aw_duel_player_t *a=&p.h.view.player[i], *b=&p.c.view.player[i];
        assert(a->dead==b->dead && a->health==b->health && a->fatigue==b->fatigue);
        assert(a->pos[0]==b->pos[0] && a->yaw==b->yaw);
    }
    (void)send_frame(&p.c,NULL,NULL,ACK_SIZE); /* lose the first acknowledgement */
    assert(!p.h.confirmed);
    feed(&p.h,send_frame(&p.c,NULL,NULL,ACK_SIZE),1.3);
    assert(p.h.confirmed && p.h.view.tick==p.c.view.tick);
    assert(!AW_DuelHostStep(&p.sim,in));
}

/* An attack tapped between two host steps: the press packet and the release packet both arrive before the host's
 * next step. The latest packet alone has lost the press; the host still draws one tick and releases on the step
 * after, as a local tap does, once, with no movement replayed and nothing applied after the link is lost. */
static void tap_between_steps(void)
{
    pair_t p;
    aw_duel_input_t in[2]={{0}}, press={0}, release={0};
    unsigned short cooldown;
    float health;
    handshake(&p);
    /* Every blow here does 10 and the fighters have 10: give the target room, so a step follows the blow. */
    p.sim.fighter[0].health=p.sim.fighter[0].health_max=1000;
    health=p.sim.fighter[0].health;
    press.yaw=release.yaw=32768;
    press.held=AW_DUEL_ATTACK;
    press.forward=60;                       /* the press packet's movement must not be replayed */
    feed(&p.h,send_frame(&p.c,&press,NULL,INPUT_SIZE),.55);
    feed(&p.h,send_frame(&p.c,&release,NULL,INPUT_SIZE),.56);
    assert(p.h.remote.held==0 && p.h.remote_press);
    {   /* the old path, the latest packet alone: the tap is lost (the fault this test guards) */
        aw_duel_host_t old=p.sim;
        in[1]=p.h.remote;
        assert(AW_DuelHostStep(&old,in) && !old.charge[1] && !old.cooldown[1]);
        assert(AW_DuelHostStep(&old,in) && !old.charge[1] && !old.cooldown[1]);
    }
    assert(!AW_PitTakeInput(&p.c,&in[1]));  /* the guest never takes input */
    assert(AW_PitTakeInput(&p.h,&in[1]) && in[1].held==AW_DUEL_ATTACK && in[1].forward==0);
    assert(!p.h.remote_press);
    assert(AW_DuelHostStep(&p.sim,in));
    assert(p.sim.charge[1]==1 && !p.sim.cooldown[1]);      /* one tick of draw */
    assert(AW_PitTakeInput(&p.h,&in[1]) && in[1].held==0); /* taken once */
    assert(AW_DuelHostStep(&p.sim,in));
    assert(!p.sim.charge[1] && p.sim.cooldown[1]);         /* released: one swing */
    assert(p.sim.fighter[0].health<health);                /* and it landed */
    health=p.sim.fighter[0].health;
    cooldown=p.sim.cooldown[1];
    assert(AW_PitTakeInput(&p.h,&in[1]) && in[1].held==0);
    assert(AW_DuelHostStep(&p.sim,in));
    assert(!p.sim.charge[1] && p.sim.cooldown[1]==cooldown-1); /* no second swing */
    assert(p.sim.fighter[0].health==health);
    /* A press still waiting when the link is lost is dropped with it. */
    feed(&p.h,send_frame(&p.c,&press,NULL,INPUT_SIZE),.6);
    assert(p.h.remote_press);
    assert(AW_PitPoll(&p.h,2.6)==AW_PIT_LOST);
    assert(!p.h.remote_press && !AW_PitTakeInput(&p.h,&in[1]));
}

int main(void)
{
    setup_checks();
    noise_and_loss();
    taunts();
    tap_between_steps();
    round_trip(AW_DUEL_P0);
    round_trip(AW_DUEL_P1);
    round_trip(AW_DUEL_DRAW);
    printf("PASS Pit host win, guest win, draw, each in 13 ticks. "
           "Wire bytes offer/ready %d, control %d, snapshot %d, ACK %d. "
           "Native link %lu, host %lu.\n",HELLO_SIZE,INPUT_SIZE,VIEW_SIZE,ACK_SIZE,
           (unsigned long)sizeof(aw_pit_link_t),(unsigned long)sizeof(aw_duel_host_t));
    return 0;
}
