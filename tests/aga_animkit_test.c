/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg animkit parser and group table (aw_animkit_rules.c), and the kit switch and speed in the
 * walk/run selection (aw_anim.c AW_AnimMoveGroup). */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_anim.h"
#include "aw_animkit.h"
/* ACTOR-KNOCKOUT-NO-GET-UP-69: weak, so this file also builds on the rules before it and fails there by a check */
int AW_AnimKitKnockoutFrame(int from,int to,int lfrom,int lto,float rate,float *t,int *inner,float dt,int out,int *done)
    __attribute__((weak));
/* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71 (aw_animkit.c picker_of): weak as above; on the rules before it this file fails by a
 * check */
int AW_AnimKitPickerSlot(int count,const unsigned char *used,const unsigned long *last,const unsigned char *fighting,
                         unsigned long send,int fighter) __attribute__((weak));

/* STANDING-NPC-RAPID-SHAKE-73 (aw_animkit.c drive): weak as above; on the rules before it this file fails by a check */
int AW_AnimKitTurnRead(float *sum,float *span,float dyaw,float dt,float window,float rate) __attribute__((weak));

static int parse(const char *a,const char *b,const char *c,aw_animkit_cmd_t *out) {
    const char *argv[3]={a,b,c};
    return AW_AnimKitParse(c?3:b?2:1,argv,out);
}

/* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: a picker table of N as aw_animkit.c AW_AnimPickPreSend drives it: one send over
 * ACTORS actors in edict order, the last FIGHTERS of them fighting. An actor found again keeps its picker; a new one
 * takes the slot RULE gives (-1: none, it is sent on its own engine groups). OLD: the rule before v0.0.71-dev7, the
 * least recently seen picker whatever its age. Returns the pickers made afresh in the send; *LAST_FRESH counts the
 * last actor's. */
#define SIM_MAX 16
typedef struct {int actor;unsigned long send;unsigned char fighting;} sim_slot_t;
static int sim_old_rule(int n,const sim_slot_t *tab) {
    int i,old=-1;
    for(i=0;i<n;i++){if(!tab[i].actor){old=i;break;}if(old<0 || tab[i].send<tab[old].send)old=i;}
    return old;
}
static int sim_send(sim_slot_t *tab,int n,int actors,int fighters,unsigned long send,int old_rule,int *last_fresh) {
    unsigned char used[SIM_MAX],fighting[SIM_MAX];unsigned long last[SIM_MAX];int a,i,k,fresh=0;
    for(a=0;a<actors;a++){
        int fighter=a>=actors-fighters;
        for(i=0;i<n && tab[i].actor!=a+1;i++){}
        if(i==n){
            for(k=0;k<n;k++){used[k]=(unsigned char)(tab[k].actor!=0);last[k]=tab[k].send;fighting[k]=tab[k].fighting;}
            i=old_rule?sim_old_rule(n,tab):AW_AnimKitPickerSlot(n,used,last,fighting,send,fighter);
            if(i<0)continue;
            memset(&tab[i],0,sizeof(tab[i]));tab[i].actor=a+1;fresh++;
            if(a==actors-1)(*last_fresh)++;
        }
        tab[i].send=send;tab[i].fighting=(unsigned char)fighter;
    }
    return fresh;
}

/* STANDING-NPC-RAPID-SHAKE-73: the picker's turn on the spot as aw_animkit.c drive plays it in the idle case, one send a
 * frame of DT seconds for SECONDS: the turn read (NEW_RULE: AW_AnimKitTurnRead over 0.125 s; else the rule before it,
 * the yaw's change over one send against 30 degrees a second), held 0.5 s past the last read (TURN_HOLD). YAW_AT gives
 * the yaw the writers leave at send I. Returns the turns picked (a turn begun, or its side changed: each one starts its
 * group from the first frame); *LEFT and *RIGHT the sends that played each side, *LAST the side of the last send. */
static int sim_old_turn(float dyaw,float dt) {float r=dyaw/dt;return r>30?1:r<-30?-1:0;}
static double sim_time(int i,float dt) {return i*(double)dt;}
/* the greeting's think (world.qc aw_npc_idle, every 0.125 s) runs in the frame of send I */
static int sim_think(int i,float dt) {return i==0 || (int)(sim_time(i,dt)/.125+1e-6)>(int)(sim_time(i-1,dt)/.125+1e-6);}
static int sim_thinks(int i,float dt) {return (int)(sim_time(i,dt)/.125+1e-6);}
/* the census clerk: the think's whole-degree turn (vectoyaw: 37 for a bearing of 37.9) sent in its frame, the opening's
 * exact facing set after the send (aw_opening.c, census 10) and sent in every other frame */
static float yaw_two_writers(int i,float dt) {return sim_think(i,dt)?37.f:37.9f;}
/* one writer whose whole-degree target flips at each think (a bearing on a whole degree's edge) */
static float yaw_degree_flip(int i,float dt) {return sim_thinks(i,dt)&1?38.f:37.f;}
/* real turns: the greeting's 22.5 degrees a think to 90 left; the fight's 900 degrees a second (aw_combat.c turn_frame)
 * to 90 right; the dock guard's 90 a second at his post (aw_opening.c AW_PIER_GUARD_TURN) to 90 left */
static float yaw_greeting_turn(int i,float dt) {float y=22.5f*(float)sim_thinks(i,dt);return y<90?y:90;}
static float yaw_fight_turn(int i,float dt) {float y=-900*(float)sim_time(i,dt);return y>-90?y:-90;}
static float yaw_slow_turn(int i,float dt) {float y=90*(float)sim_time(i,dt);return y<90?y:90;}
static int sim_turns(float (*yaw_at)(int,float),float dt,float seconds,int new_rule,int *left,int *right,int *last) {
    float sum=0,span=0,prev=yaw_at(0,dt);double until=-1;int turn=0,shown=0,picks=0,i,n=(int)(seconds/dt+.5f);
    *left=*right=0;
    for(i=1;i<=n;i++){
        float y=yaw_at(i,dt),d=y-prev;int read,move;double now=sim_time(i,dt);
        while(d>180)d-=360;
        while(d<-180)d+=360;
        prev=y;
        read=new_rule?AW_AnimKitTurnRead(&sum,&span,d,dt,.125f,30):sim_old_turn(d,dt);
        if(read==1 || read==-1){turn=read;until=now+.5;}
        move=turn && now<until?turn:0;
        if(move && move!=shown)picks++;
        shown=move;
        if(move>0)(*left)++;else if(move<0)(*right)++;
    }
    *last=shown;
    return picks;
}

int main(void) {
    aw_animkit_cmd_t c;aw_anim_t a;float rate;int i,wired=0;
    /* A scripted group that does not loop holds its last frame (OpenMW isLoopingAnimation and updateAnimQueue;
       HEART-OF-LORKHAN-LOOK-62): the Heart's death1 holds, its idle2 loops (a loop start key), a walk loops by its
       name with the weapon short-group suffix cut, a NULL name holds. */
    assert(AW_AnimKitScriptHolds("death1",0)==1);
    assert(AW_AnimKitScriptHolds("idle2",1)==0);
    assert(AW_AnimKitScriptHolds("idle2",0)==0);
    assert(AW_AnimKitScriptHolds("Idle",0)==0);
    assert(AW_AnimKitScriptHolds("walkforward1h",0)==0);
    assert(AW_AnimKitScriptHolds("runforwardcrossbow",0)==0);
    assert(AW_AnimKitScriptHolds("knockout",0)==1);
    assert(AW_AnimKitScriptHolds("death1",1)==0);
    assert(AW_AnimKitScriptHolds(NULL,0)==1);
    assert(parse("aw_animkit",NULL,NULL,&c) && c.kind==AW_ANIMKIT_STATUS);
    assert(parse("aw_animkit","on",NULL,&c) && c.kind==AW_ANIMKIT_ON);
    assert(parse("aw_animkit","OFF",NULL,&c) && c.kind==AW_ANIMKIT_OFF);
    assert(parse("aw_animkit","list",NULL,&c) && c.kind==AW_ANIMKIT_LIST);
    assert(parse("aw_animkit","stop",NULL,&c) && c.kind==AW_ANIMKIT_STOP);
    assert(parse("aw_animkit","play","run",&c) && c.kind==AW_ANIMKIT_PLAY && c.group==AW_ANIM_RUN);
    assert(parse("aw_animkit","play","runforward",&c) && c.group==AW_ANIM_RUN);
    assert(parse("aw_animkit","play","death1",&c) && c.group==AW_ANIM_DEATH);
    /* Any other name is played from a skeletal actor's table by name (SKEL-ANIM-STAGE-52): group -1. */
    assert(parse("aw_animkit","play","sneakforward",&c) && c.kind==AW_ANIMKIT_PLAY && c.group==-1 && !strcmp(c.name,"sneakforward"));
    assert(parse("aw_animkit","play","idle2",&c) && c.group==-1);
    assert(parse("aw_animkit","play","dodgel",&c) && c.group==AW_ANIM_DODGEL);   /* an engine group name */
    assert(parse("aw_animkit","play","moonwalk",&c) && c.group==-1);
    assert(!parse("aw_animkit","play","a_group_name_far_longer_than_any_table",&c) && !strcmp(c.name,"unknown group"));
    /* The animation stage: groups, cycle [all], stage [1..8]. */
    assert(parse("aw_animkit","groups",NULL,&c) && c.kind==AW_ANIMKIT_GROUPS);
    assert(parse("aw_animkit","cycle",NULL,&c) && c.kind==AW_ANIMKIT_CYCLE && c.count==0);
    assert(parse("aw_animkit","cycle","all",&c) && c.kind==AW_ANIMKIT_CYCLE && c.count==1);
    assert(!parse("aw_animkit","cycle","some",&c));
    assert(parse("aw_animkit","stage",NULL,&c) && c.kind==AW_ANIMKIT_STAGE && c.count==AW_ANIMKIT_STAGE_MAX);
    assert(parse("aw_animkit","stage","5",&c) && c.count==5);
    assert(!parse("aw_animkit","stage","0",&c) && !parse("aw_animkit","stage","9",&c) && !parse("aw_animkit","stage","x",&c));
    /* A table group played from its first to its last frame: loops wrap, one-shots hold the last and end. */
    {float t=0;int done=0,f;
     assert(AW_AnimKitSpanFrame(100,103,8,&t,0,1,&done)==100 && !done);
     assert(AW_AnimKitSpanFrame(100,103,8,&t,.25f,1,&done)==102 && !done);
     assert(AW_AnimKitSpanFrame(100,103,8,&t,.25f,1,&done)==100 && !done);   /* 4 frames = .5 s: wrapped */
     t=0;f=AW_AnimKitSpanFrame(100,103,8,&t,.49f,0,&done);assert(f==103 && !done);
     f=AW_AnimKitSpanFrame(100,103,8,&t,.02f,0,&done);assert(f==103 && done);
     t=0;assert(AW_AnimKitSpanFrame(7,7,8,&t,1,0,&done)==7 && done);           /* a one-frame group */
     t=0;assert(AW_AnimKitSpanFrame(2000,2729,8,&t,90,1,&done)==2000+720 && !done);   /* past frame 255 */
     t=0;assert(AW_AnimKitSpanFrame(5,9,0,&t,-1,1,&done)==5);                    /* no rate, no time: the first */
    }
    /* ACTOR-KNOCKOUT-NO-GET-UP-69 (OpenMW 0.53 character.cpp refreshHitRecoilAnims 407-423): a knockout group 200..231 at
     * 8 frames a second (4 s), its loop 208..215 ("loop start", "loop stop", 1 s). While out: from its start into the
     * loop and round it. Let go: on from where it is through the loop's stop to the group's stop key, then done. */
    {float t=0;int inner=0,done=0,f;
     if(!AW_AnimKitKnockoutFrame){printf("FAIL: no knockout frame (AW_AnimKitKnockoutFrame)\n");return 1;}
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,0,1,&done);assert(f==200 && !inner && !done);
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,1,1,&done);assert(f==208 && !inner);
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,.875f,1,&done);assert(f==215 && inner && t==0);   /* in */
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,.5f,1,&done);assert(f==212 && inner);
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,.75f,1,&done);assert(f==210 && inner && !done);  /* round */
     /* let go at frame 210: 208..231 is 3 s, a quarter of a second of it played */
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,.5f,0,&done);assert(f==214 && !done);
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,2,0,&done);assert(f==230 && !done);   /* past the loop */
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,.5f,0,&done);assert(f==231 && done);
     /* let go before the loop was reached (half a second in): the whole group once, never round the loop */
     t=0;inner=0;
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,.5f,1,&done);assert(f==204 && !inner);
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,1.75f,0,&done);assert(f==218 && !inner && !done);
     f=AW_AnimKitKnockoutFrame(200,231,208,215,8,&t,&inner,2,0,&done);assert(f==231 && done);
     /* no loop keys (out of order): the group once, held at its end while out, done once let go */
     t=0;inner=0;
     f=AW_AnimKitKnockoutFrame(200,231,-1,-1,8,&t,&inner,5,1,&done);assert(f==231 && !done && !inner);
     f=AW_AnimKitKnockoutFrame(200,231,-1,-1,8,&t,&inner,0,0,&done);assert(f==231 && done);
     t=0;f=AW_AnimKitKnockoutFrame(200,231,220,210,8,&t,&inner,1,1,&done);assert(f==208 && !inner);
     printf("knockout frames ok: round its loop while out, on to its stop key once let go\n");}
    /* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: the picker a new actor takes. A free one first; else the oldest not driven in
     * this send or the one before (ties: the lowest index); else for a fighter the oldest resident's; else none. */
    {unsigned char used[4]={1,0,1,1},fighting[4]={0,0,0,0};unsigned long last[4]={9,10,9,10};
     if(!AW_AnimKitPickerSlot){printf("FAIL: no picker rule (AW_AnimKitPickerSlot)\n");return 1;}
     assert(AW_AnimKitPickerSlot(4,used,last,fighting,10,0)==1);                 /* the free one */
     used[1]=1;last[0]=9;last[1]=7;last[2]=8;last[3]=10;
     assert(AW_AnimKitPickerSlot(4,used,last,fighting,10,0)==1);                 /* not driven since send 7 */
     last[1]=8;assert(AW_AnimKitPickerSlot(4,used,last,fighting,10,0)==1);      /* a tie: the lowest index */
     last[0]=9;last[1]=10;last[2]=9;last[3]=10;                                   /* every one in use */
     assert(AW_AnimKitPickerSlot(4,used,last,fighting,10,0)==-1);                /* a resident: none */
     fighting[0]=1;
     assert(AW_AnimKitPickerSlot(4,used,last,fighting,10,1)==2);                 /* a fighter: the oldest resident's */
     fighting[1]=fighting[2]=fighting[3]=1;
     assert(AW_AnimKitPickerSlot(4,used,last,fighting,10,1)==-1);                /* never another fighter's */
     assert(AW_AnimKitPickerSlot(4,used,last,fighting,0,0)==-1 && AW_AnimKitPickerSlot(4,used,last,fighting,1,1)==-1);
    }
    /* The journey's fight (v0.0.71-dev2 to dev6): the summoned guard is the scene's last edict, and Seyda Neen's empty
     * levelled points rolling again (a35cdbc94) put more actors in a send than the table holds. A table of 8 here: up
     * to 8 actors every one keeps its picker; past 8, by the rule before, the last actor took a picker made afresh in
     * every send (its weapon draw again each send, no swing under it); now no actor driven in the send before loses its
     * picker, the fighter keeps its own from its first send, and the actors past the table are the same each send. */
    {sim_slot_t tab[SIM_MAX];int actors,k,fresh,last_fresh;
     for(actors=2;actors<=SIM_MAX;actors++){
         memset(tab,0,sizeof(tab));last_fresh=0;
         for(k=1;k<=3;k++)(void)sim_send(tab,8,actors,1,(unsigned long)k,1,&last_fresh);
         last_fresh=0;
         for(;k<=12;k++)(void)sim_send(tab,8,actors,1,(unsigned long)k,1,&last_fresh);
         assert(actors<=8?last_fresh==0:last_fresh==9);   /* the old rule: afresh in every send past the table */
         memset(tab,0,sizeof(tab));last_fresh=0;
         fresh=sim_send(tab,8,actors,1,1,0,&last_fresh);
         /* the first send: a free picker each while they last; past them the fighter takes the oldest resident's */
         assert(fresh==(actors<=8?actors:9) && last_fresh==1);
         for(k=2,last_fresh=0;k<=12;k++){
             fresh=sim_send(tab,8,actors,1,(unsigned long)k,0,&last_fresh);
             assert(fresh==0);                              /* nobody's picker is made afresh again */
         }
         assert(last_fresh==0);
         for(k=0;k<8 && tab[k].actor!=actors;k++){}
         assert(k<8 && tab[k].fighting && tab[k].send==12);   /* the fighter holds one, driven in the last send */
     }
     /* two fighters past a full table of residents: each takes a resident's and keeps it */
     memset(tab,0,sizeof(tab));last_fresh=0;
     (void)sim_send(tab,8,12,2,1,0,&last_fresh);
     for(k=2;k<=6;k++)assert(sim_send(tab,8,12,2,(unsigned long)k,0,&last_fresh)==0);
     {int held=0;for(k=0;k<8;k++)held+=tab[k].actor==11 || tab[k].actor==12;assert(held==2);}
     printf("picker table ok: no picker in use is taken; a fighter past a full table takes a resident's and keeps it\n");}
    /* STANDING-NPC-RAPID-SHAKE-73: the turn on the spot read over 0.125 s of sends, at frame times 1/60 to 1/10 s */
    {static const float dts[]={1.f/60,1.f/50,1.f/30,1.f/20,1.f/10};int k,left,right,last,picks;
     float sum=0,span=0;
     assert(AW_AnimKitTurnRead!=NULL);
     /* the window: open (2) until 0.125 s of sends, then its side by the rate; a send of no time reads nothing */
     assert(AW_AnimKitTurnRead(&sum,&span,5,.1f,.125f,30)==2 && AW_AnimKitTurnRead(&sum,&span,0,0,.125f,30)==2);
     assert(AW_AnimKitTurnRead(&sum,&span,0,.05f,.125f,30)==1 && sum==0 && span==0);    /* 5 degrees in 0.15 s: left */
     assert(AW_AnimKitTurnRead(&sum,&span,-4,.125f,.125f,30)==-1);                     /* 32 a second: right */
     assert(AW_AnimKitTurnRead(&sum,&span,3.5f,.125f,.125f,30)==0);                    /* 28 a second: none */
     assert(AW_AnimKitTurnRead(&sum,&span,.9f,1.f/60,.125f,30)==2);                    /* one send is no reading */
     /* the base: a fraction of a degree to and fro at each think read as turns, left and right in turn, each from the
      * first frame, several a second (the standing clerk shook) */
     picks=sim_turns(yaw_two_writers,1.f/60,3,0,&left,&right,&last);
     assert(picks>=12 && left>0 && right>0);
     picks=sim_turns(yaw_degree_flip,1.f/60,3,0,&left,&right,&last);
     assert(picks>=12 && left>0 && right>0);
     for(k=0;k<(int)(sizeof(dts)/sizeof(dts[0]));k++){
         float dt=dts[k];
         /* the rule now: no turn at all from either to and fro, at any frame time */
         assert(sim_turns(yaw_two_writers,dt,3,1,&left,&right,&last)==0 && !left && !right);
         assert(sim_turns(yaw_degree_flip,dt,3,1,&left,&right,&last)==0 && !left && !right);
         /* a real turn still plays, once, on its own side only, for its hold at least (0.45 s: a count of sends
          * times the frame time), and ends after it */
         assert(sim_turns(yaw_greeting_turn,dt,3,1,&left,&right,&last)==1 && left*dt>=.45f && !right && !last);
         assert(sim_turns(yaw_fight_turn,dt,3,1,&left,&right,&last)==1 && right*dt>=.45f && !left && !last);
         assert(sim_turns(yaw_slow_turn,dt,3,1,&left,&right,&last)==1 && left*dt>=.95f && !right && !last);
         /* and the rule before read the same real turns (nothing a real turn played is lost) */
         assert(sim_turns(yaw_fight_turn,dt,3,0,&left,&right,&last)==1 && right>0);
         assert(sim_turns(yaw_slow_turn,dt,3,0,&left,&right,&last)==1 && left>0);
     }
     printf("turn read ok: a fraction of a degree to and fro is no turn at 1/60 to 1/10 s; real turns play once each\n");}
    assert(parse("aw_animkit","speed","0.5",&c) && c.kind==AW_ANIMKIT_SPEED && c.speed==.5f);
    assert(!parse("aw_animkit","speed","9",&c) && !parse("aw_animkit","speed","x",&c));
    assert(!parse("aw_animkit","dance",NULL,&c) && c.kind==AW_ANIMKIT_HELP);
    assert(parse("aw_animkit","play","jump",&c) && c.group==AW_ANIM_JUMP);
    assert(parse("aw_animkit","play","land",&c) && c.group==AW_ANIM_LAND);
    assert(parse("aw_animkit","play","idlehh",&c) && c.group==AW_ANIM_READY);
    assert(parse("aw_animkit","play","walkforwardhh",&c) && c.group==AW_ANIM_READYWALK);
    assert(parse("aw_animkit","play","runforwardhh",&c) && c.group==AW_ANIM_READYRUN);
    assert(parse("aw_animkit","play","jumphh",&c) && c.group==AW_ANIM_READYJUMP);
    /* Dodge is an extension; land/readyland are second sections of jump/jumphh; cast is a creature layout's own
     * group (its .anm), the kit plays spellcast by name (DAGOTH-UR-NO-ANIMATIONS-65). */
    for(i=0;i<aw_animkit_group_count;i++)if(aw_animkit_groups[i].engine>=0)wired++;
    assert(wired==AW_ANIM_GROUPS-5 && aw_animkit_group_count>70);
    assert(AW_AnimKitFind("WalkForward")>=0 && AW_AnimKitFind("dodgel")<0);
    /* The kit switch: off = idle (the previous method); speed scales the rate. */
    memset(&a,0,sizeof(a));
    a.g[AW_ANIM_IDLE].present=a.g[AW_ANIM_WALK].present=a.g[AW_ANIM_RUN].present=1;
    a.g[AW_ANIM_WALK].x=40;a.g[AW_ANIM_RUN].x=60;
#if !AW_ANIMKIT
    /* Built without the kit: movers play idle whatever the switch says. */
    assert(AW_AnimMoveGroup(&a,60,0,&rate)==AW_ANIM_IDLE && AW_AnimMoveGroup(&a,40,0,&rate)==AW_ANIM_IDLE);
    return 0;
#endif
    assert(AW_AnimMoveGroup(&a,60,0,&rate)==AW_ANIM_RUN && rate==1);
    assert(AW_AnimMoveGroup(&a,40,0,&rate)==AW_ANIM_WALK);
    aw_anim_kit_speed=2;assert(AW_AnimMoveGroup(&a,60,0,&rate)==AW_ANIM_RUN && rate==2);aw_anim_kit_speed=1;
    aw_anim_kit_enabled=0;assert(AW_AnimMoveGroup(&a,60,0,&rate)==AW_ANIM_IDLE);aw_anim_kit_enabled=1;
    return 0;
}
