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
