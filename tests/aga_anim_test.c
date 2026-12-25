/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_anim.c pure part: layout parsing (groups, events, sounds, unknown words
 * skipped, invalid layouts fall back to the previous frames), group choice by
 * speed with a speed-matched rate, loop and one-shot stepping, and the
 * footstep events crossed. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_anim.h"
#include "aw_animkit.h"

static const char *layout =
    "idle:0:8:0.3333 walk:8:8:0.1250:38.52 run:16:6:0.1556:55.71 swim:22:6:0.2778:26.25 "
    "swimidle:28:4:0.5000 hit:32:3:0.3333 knock:35:4:0.6667 death:39:6:0.3333 attack:45:8:0.1167:0.714 "
    "@walk:1:right @walk:5:left @run:2:right @run:5:left @swim:3:left @swim:5:right "
    "~left:aw/fx/footmedleft.wav:aw/fx/footwaterleft.wav:aw/fx/swimleft.wav "
    "~right:aw/fx/footmedright.wav:aw/fx/footwaterright.wav:aw/fx/swimright.wav future:1:2:3\n";

static int heard[2];
static void emit(void *context,int kind) {(void)context;heard[kind]++;}

/* CENSUS-NPC-NO-ATTACK-ANIM-65: an opening actor's layout (tools/actor_library.py opening_layout) parses against its
 * 21 frames, keeps its own idle and walk and names its full-kit mover, which combat wears */
static void opening_layout(void) {
    aw_anim_t a;
    assert(AW_AnimParse(&a,"idle:0:8:0.1500 walk:13:8:0.1250 >progs/n_67bdae9dfda6bc38.mdl\n",21));
    assert(a.from_layout && a.g[AW_ANIM_IDLE].count==8 && a.g[AW_ANIM_WALK].base==13 && a.g[AW_ANIM_WALK].count==8);
    assert(!strcmp(a.mover,"progs/n_67bdae9dfda6bc38.mdl"));
    assert(!a.g[AW_ANIM_ATTACK].present);     /* the attack comes from the mover's own layout */
}

/* HEART-TABLE-RATE-IDLE-OVER-LAYOUT-72: a group takes up to AW_ANIM_GROUP_FRAMES (255, its unsigned char count) frames,
 * one more is refused (the Heart of Lorkhan at 24 frames a second: idle 102, death 103). Stepping a group past 32
 * frames never shifts the 32-bit crossed mask by 32 or more (undefined on the 68k; a 64-bit host set bit 40 before):
 * frames 32 and on enter no bit, frames below keep theirs, and an event at offset 32 or more does not play. */
static void long_groups(void) {
    aw_anim_t a;aw_anim_play_t p;unsigned long crossed;int i,f;
    assert(AW_ANIM_GROUP_FRAMES==255);
    assert(AW_AnimParse(&a,"idle:0:102:0.125 death:102:103:0.125",205));
    assert(a.g[AW_ANIM_IDLE].count==102 && a.g[AW_ANIM_DEATH].base==102 && a.g[AW_ANIM_DEATH].count==103);
    /* HEART-OF-LORKHAN-LOOK-62: the word naming the model's effects record (aw_actorfx.c) is skipped, the groups kept */
    assert(AW_AnimParse(&a,"idle:0:102:0.0418 death:515:103:0.0418 *progs/c_a30106d862b5_k.afx\n",618));
    assert(a.from_layout && a.g[AW_ANIM_IDLE].count==102 && a.g[AW_ANIM_DEATH].base==515 && !a.mover[0]);
    assert(AW_AnimParse(&a,"idle:0:255:0.125",255) && a.g[AW_ANIM_IDLE].count==255);
    assert(!AW_AnimParse(&a,"idle:0:256:0.125",256) && !a.from_layout && a.g[AW_ANIM_IDLE].count==8);
    assert(!AW_AnimParse(&a,"idle:0:8:0.125 death:8:256:0.125",264) && !a.from_layout);
    assert(AW_AnimParse(&a,"idle:0:102:0.125 death:102:103:0.125 @idle:3:left @idle:40:right",205));
    memset(&p,0,sizeof(p));p.group=255;heard[0]=heard[1]=0;
    f=AW_AnimAdvance(&a,&p,AW_ANIM_IDLE,0,1,&crossed);assert(f==0 && crossed==1);
    for(i=1;i<102;i++){
        f=AW_AnimAdvance(&a,&p,AW_ANIM_IDLE,.125f,1,&crossed);
        assert(f==i && p.index==i);
        assert(crossed==(i<32?1UL<<i:0UL));
        assert(!(crossed>>31>>1));                   /* never a bit past the 32 the 68k holds */
        AW_AnimEvents(&a,AW_ANIM_IDLE,crossed,emit,NULL);
    }
    assert(heard[0]==1 && heard[1]==0);              /* the event at frame 40 is past the mask: not played */
    f=AW_AnimAdvance(&a,&p,AW_ANIM_IDLE,.125f,1,&crossed);assert(f==0 && crossed==1);   /* the loop wraps */
    f=AW_AnimAdvance(&a,&p,AW_ANIM_IDLE,.125f*102,1,&crossed);assert(f==0 && crossed==0xffffffffUL);
    f=AW_AnimAdvance(&a,&p,AW_ANIM_IDLE,.125f*50,1,&crossed);   /* 50 frames from 0: bits 1..31, none past */
    assert(f==50 && crossed==0xfffffffeUL);
    f=AW_AnimAdvance(&a,&p,AW_ANIM_DEATH,0,1,&crossed);assert(f==102 && !AW_AnimDone(&a,&p));
    f=AW_AnimAdvance(&a,&p,AW_ANIM_DEATH,100,1,&crossed);assert(f==204 && AW_AnimDone(&a,&p) && p.index==102);
}

static void player_jump(void) {
    aw_anim_t a;aw_anim_air_t s;int i;
    memset(&s,0,sizeof(s));
    assert(AW_AnimParse(&a,"idle:0:8:0.3 jump:8:4:0.1 land:12:4:0.2",16));
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,.1f)==-1); /* standing never lands */
    assert(AW_AnimAirFrame(&a,&s,1,1,1,0,.1f)==8);  /* takeoff */
    assert(AW_AnimAirFrame(&a,&s,1,1,1,0,.11f)==9);
    assert(AW_AnimAirFrame(&a,&s,1,1,1,0,.11f)==10);
    for(i=0;i<12;i++)assert(AW_AnimAirFrame(&a,&s,1,1,0,0,.11f)==11); /* hold in air */
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,.1f)==12); /* contact starts landing */
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,.21f)==13);
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,.21f)==14);
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,.21f)==15);
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,.21f)==-1); /* locomotion returns */
    assert(AW_AnimAirFrame(&a,&s,1,1,0,0,.1f)==11);  /* step off a ledge: no push-off */
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,.1f)==12);
    assert(AW_AnimAirFrame(&a,&s,1,1,1,0,.1f)==8);   /* re-jump interrupts landing */
    assert(AW_AnimAirFrame(&a,&s,0,1,1,0,.1f)==-1);  /* swimming/noclip/death resets */
    assert(!s.airborne && !s.landing);
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,.1f)==-1);  /* no stale landing on exit */
    aw_anim_kit_enabled=0;
    assert(AW_AnimAirFrame(&a,&s,1,1,1,0,.1f)==-1);
    aw_anim_kit_enabled=1;
    assert(AW_AnimParse(&a,"idle:0:8:0.3",8));
    assert(AW_AnimAirFrame(&a,&s,1,1,1,0,.1f)==-1);  /* old images retain locomotion */
    assert(AW_AnimParse(&a,"idle:0:8:0.3 jump:8:4:0.1",12));
    assert(AW_AnimAirFrame(&a,&s,1,1,1,0,.1f)==-1);  /* incomplete pair refused */
}

static void player_ready(void) {
    aw_anim_t a;aw_anim_air_t s;aw_anim_play_t p;float rate;
    assert(AW_AnimParse(&a,"idle:0:8:0.3 walk:8:4:0.1:30 run:12:4:0.1:90 swim:16:4:0.1:20 "
        "jump:20:4:0.1 land:24:4:0.2 ready:28:4:0.2 readywalk:32:4:0.2:40 readyrun:36:4:0.1:80 "
        "readyjump:40:2:0.3 readyland:42:2:0.6",44));
    assert(AW_AnimPlayerMoveGroup(&a,0,0,1,&rate)==AW_ANIM_READY);
    assert(AW_AnimPlayerMoveGroup(&a,55,0,1,&rate)==AW_ANIM_READYWALK && rate==1.375f);
    assert(AW_AnimPlayerMoveGroup(&a,65,0,1,&rate)==AW_ANIM_READYRUN && rate==.8125f);
    assert(AW_AnimPlayerMoveGroup(&a,0,0,0,&rate)==AW_ANIM_IDLE);
    assert(AW_AnimPlayerMoveGroup(&a,20,1,1,&rate)==AW_ANIM_SWIM && rate==1);
    assert(AW_AnimMoveGroup(&a,55,0,&rate)==AW_ANIM_WALK); /* NPC selector unchanged */
    /* SWIM-BAKED-CLOTHES-60: a body swims on its own layout only with both swim groups (swim without swimidle: no) */
    assert(!AW_AnimSwims(&a) && !AW_AnimSwims(NULL));
    {
        aw_anim_t w;
        assert(AW_AnimParse(&w,"idle:0:8:0.3 walk:8:4:0.1:30 swim:16:4:0.1:20 swimidle:20:4:0.2",24));
        assert(AW_AnimSwims(&w));
        assert(AW_AnimPlayerMoveGroup(&w,0,1,0,&rate)==AW_ANIM_SWIMIDLE && AW_AnimPlayerMoveGroup(&w,20,1,0,&rate)==AW_ANIM_SWIM);
    }
    memset(&p,0,sizeof(p));p.group=AW_ANIM_IDLE;p.phase=6;p.index=6;
    assert(AW_AnimPlayerAdvance(&a,&p,AW_ANIM_READY,0,1)==31);
    assert(p.phase==3); /* 6/8 normal idle becomes 3/4 ready, not frame zero */
    assert(AW_AnimPlayerAdvance(&a,&p,AW_ANIM_IDLE,0,1)==6 && p.phase==6);
    p.group=AW_ANIM_WALK;p.phase=2;p.index=2;
    assert(AW_AnimPlayerAdvance(&a,&p,AW_ANIM_READYWALK,0,1)==34 && p.phase==2);
    assert(AW_AnimPlayerAdvance(&a,&p,AW_ANIM_WALK,0,1)==10 && p.phase==2);
    assert(AW_AnimPlayerAdvance(&a,&p,AW_ANIM_RUN,0,1)==12 && p.phase==0); /* different gait keeps old policy */
    aw_anim_kit_enabled=0;
    assert(AW_AnimPlayerMoveGroup(&a,55,0,1,&rate)==AW_ANIM_IDLE);
    aw_anim_kit_enabled=1;
    memset(&s,0,sizeof(s));
    assert(AW_AnimAirFrame(&a,&s,1,1,1,0,0)==20);
    assert(AW_AnimAirFrame(&a,&s,1,1,1,0,.15f)==21);
    assert(AW_AnimAirFrame(&a,&s,1,1,1,1,0)==40);
    assert(s.play.phase>.49f && s.play.phase<.51f); /* changing stance keeps takeoff progress */
    assert(AW_AnimAirFrame(&a,&s,1,1,0,1,.16f)==41);
    assert(AW_AnimAirFrame(&a,&s,1,1,0,0,0)==23);    /* lowering aloft cannot restart takeoff */
    assert(AW_AnimAirFrame(&a,&s,1,0,0,1,0)==42);
    assert(AW_AnimAirFrame(&a,&s,1,0,0,1,.31f)==42);
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,0)==25);    /* likewise part-way through landing */
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,.3f)==27);
    assert(AW_AnimAirFrame(&a,&s,1,0,0,0,0)==-1);
    assert(AW_AnimAirFrame(&a,&s,1,1,0,1,0)==41);    /* ready ledge fall starts held pose */
    a.g[AW_ANIM_READYRUN].present=0;
    assert(AW_AnimPlayerMoveGroup(&a,55,0,1,&rate)==AW_ANIM_WALK); /* incomplete old kit */
    a.g[AW_ANIM_READYLAND].present=0;
    assert(AW_AnimAirFrame(&a,&s,1,1,0,1,0)==23);    /* incomplete pair uses normal jump */
}

int main(void) {
    aw_anim_t a;aw_anim_play_t p;float rate;unsigned long crossed;int g,f,i;
    /* parsing */
    assert(AW_AnimParse(&a,layout,53));
    assert(a.from_layout && a.events==6);
    assert(a.g[AW_ANIM_WALK].base==8 && a.g[AW_ANIM_WALK].count==8);
    assert(a.g[AW_ANIM_WALK].x>38.5f && a.g[AW_ANIM_WALK].x<38.53f);
    assert(a.g[AW_ANIM_ATTACK].x>.713f && a.g[AW_ANIM_ATTACK].x<.715f);
    assert(a.g[AW_ANIM_DEATH].base==39 && a.g[AW_ANIM_DEATH].count==6);
    assert(!strcmp(a.sound[AW_ANIM_LEFT][AW_ANIM_DRY],"aw/fx/footmedleft.wav"));
    assert(!strcmp(a.sound[AW_ANIM_RIGHT][AW_ANIM_SWIMMING],"aw/fx/swimright.wav"));
    /* a group beyond the model's frames, or no idle: the previous layout */
    assert(!AW_AnimParse(&a,layout,40) && !a.from_layout && a.g[AW_ANIM_IDLE].count==8 && a.g[AW_ANIM_WALK].present==0);
    assert(!AW_AnimParse(&a,"walk:8:8:0.125",21) && a.g[AW_ANIM_WALK].base==13);
    assert(!AW_AnimParse(&a,NULL,1) && a.g[AW_ANIM_IDLE].count==1);
    assert(!AW_AnimParse(&a,"idle:0:8:0.3 @walk:1:left",16));   /* event on a missing group */
    /* only one sound given: every medium uses it */
    assert(AW_AnimParse(&a,"idle:0:8:0.3 walk:8:8:0.125:38 @walk:1:left ~left:a.wav",16));
    assert(!strcmp(a.sound[AW_ANIM_LEFT][AW_ANIM_SWIMMING],"a.wav"));

    /* block and the dodge extension are groups like any other; dodgel does not match dodger */
    assert(AW_AnimParse(&a,"idle:0:8:0.3 block:8:5:0.2:0.4 dodgel:13:3:0.3:20 dodger:16:3:0.3:20",19));
    assert(a.g[AW_ANIM_BLOCK].base==8 && a.g[AW_ANIM_BLOCK].x>.39f && a.g[AW_ANIM_DODGEL].base==13 && a.g[AW_ANIM_DODGER].base==16);
    memset(&p,0,sizeof(p));p.group=255;
    AW_AnimAdvance(&a,&p,AW_ANIM_DODGEL,0,1,&crossed);f=AW_AnimAdvance(&a,&p,AW_ANIM_DODGEL,5,1,&crossed);
    assert(f==15 && AW_AnimDone(&a,&p));                     /* one-shot: holds its last frame */

    /* voice lines: first match (OpenMW Filter::search), conditions on Random100 and health */
    assert(AW_AnimParse(&a,"idle:0:8:0.3 !attack:0123456789abcdef:rg75 !attack:fedcba9876543210:rg25 "
                         "!attack:00112233445566ff !hit:aaaaaaaaaaaaaaaa:hl30 !hit:bbbbbbbbbbbbbbbb !flee:XYZ",8));
    assert(a.voices[AW_VOICE_ATTACK_LINE]==3 && a.voices[AW_VOICE_HIT_LINE]==2 && a.voices[AW_VOICE_FLEE_LINE]==0);
    assert(a.voice[0][0].hash[0]==0x01 && a.voice[0][0].hash[7]==0xef && a.voice[0][0].kind[0]=='r' && a.voice[0][0].value[0]==75);
    assert(AW_VoicePick(&a,AW_VOICE_ATTACK_LINE,100,100,90,0,0)==0);          /* Random100 90 >= 75 */
    assert(AW_VoicePick(&a,AW_VOICE_ATTACK_LINE,100,100,50,0,0)==1);
    assert(AW_VoicePick(&a,AW_VOICE_ATTACK_LINE,100,100,10,0,0)==2);          /* the unconditional line */
    assert(AW_VoicePick(&a,AW_VOICE_HIT_LINE,20,100,0,0,0)==0);               /* health 20 <= 30 */
    assert(AW_VoicePick(&a,AW_VOICE_HIT_LINE,80,100,0,0,0)==1);
    assert(AW_VoicePick(&a,AW_VOICE_FLEE_LINE,100,100,0,0,0)==-1);
    assert(AW_VoicePick(&a,AW_VOICE_ATTACK_LINE,100,100,90,1,1)==1);          /* random among the 3 matches */
    {int seen[3]={0,0,0};for(i=0;i<30;i++)seen[AW_VoicePick(&a,AW_VOICE_ATTACK_LINE,100,100,90,1,i)]++;
     assert(seen[0] && seen[1] && seen[2]);}

    /* the mover model token */
    assert(AW_AnimParse(&a,"idle:0:8:0.3 hit:8:3:0.33 >progs/a_0123456789ab_m.mdl",16));
    assert(!strcmp(a.mover,"progs/a_0123456789ab_m.mdl"));
    assert(AW_AnimParse(&a,"idle:0:8:0.3 >progs/not-a-model.txt",16) && !a.mover[0]);
    assert(AW_AnimParse(&a,layout,53) && !a.mover[0]);

    /* group choice and rate */
    assert(AW_AnimParse(&a,layout,53));
    assert(AW_AnimMoveGroup(&a,0,0,&rate)==AW_ANIM_IDLE && rate==1);
    g=AW_AnimMoveGroup(&a,38.52f,0,&rate);assert(g==AW_ANIM_WALK && rate>.99f && rate<1.01f);
    g=AW_AnimMoveGroup(&a,46,0,&rate);assert(g==AW_ANIM_WALK);          /* below the midpoint 47.1 */
    g=AW_AnimMoveGroup(&a,60,0,&rate);assert(g==AW_ANIM_RUN && rate>1.07f && rate<1.08f);
    g=AW_AnimMoveGroup(&a,1000,0,&rate);assert(g==AW_ANIM_RUN && rate==10);   /* the original's cap (WALK-CYCLES-57) */
    g=AW_AnimMoveGroup(&a,300,0,&rate);assert(g==AW_ANIM_RUN && rate>5.38f && rate<5.39f);   /* past the old cap of 4 */
    g=AW_AnimMoveGroup(&a,2,0,&rate);assert(g==AW_ANIM_WALK && rate==.25f);
    assert(AW_AnimMoveGroup(&a,0,1,&rate)==AW_ANIM_SWIMIDLE);
    assert(AW_AnimMoveGroup(&a,26.25f,1,&rate)==AW_ANIM_SWIM && rate>.99f);

    /* stepping: walk at rate 1, 0.125 s per frame */
    memset(&p,0,sizeof(p));p.group=255;
    f=AW_AnimAdvance(&a,&p,AW_ANIM_WALK,.1f,1,&crossed);assert(f==8 && crossed==1);
    f=AW_AnimAdvance(&a,&p,AW_ANIM_WALK,.125f,1,&crossed);assert(f==9 && crossed==(1UL<<1));
    heard[0]=heard[1]=0;AW_AnimEvents(&a,AW_ANIM_WALK,crossed,emit,NULL);assert(heard[1]==1 && heard[0]==0);
    /* a long step crosses several frames, wrapping the loop */
    f=AW_AnimAdvance(&a,&p,AW_ANIM_WALK,.125f*8,1,&crossed);assert(f==9 && crossed==0xff);
    heard[0]=heard[1]=0;AW_AnimEvents(&a,AW_ANIM_WALK,crossed,emit,NULL);assert(heard[0]==1 && heard[1]==1);
    for(i=0,heard[0]=heard[1]=0;i<80;i++){AW_AnimAdvance(&a,&p,AW_ANIM_WALK,.1f,1,&crossed);AW_AnimEvents(&a,AW_ANIM_WALK,crossed,emit,NULL);}
    assert(heard[0]==8 && heard[1]==8);     /* 8 s, one cycle per second, one step per foot */
    /* double rate: twice the steps */
    for(i=0,heard[0]=heard[1]=0;i<80;i++){AW_AnimAdvance(&a,&p,AW_ANIM_WALK,.1f,2,&crossed);AW_AnimEvents(&a,AW_ANIM_WALK,crossed,emit,NULL);}
    assert(heard[0]==16 && heard[1]==16);
    /* death holds its final pose */
    f=AW_AnimAdvance(&a,&p,AW_ANIM_DEATH,0,1,&crossed);assert(f==39 && !AW_AnimDone(&a,&p));
    f=AW_AnimAdvance(&a,&p,AW_ANIM_DEATH,10,1,&crossed);assert(f==44 && AW_AnimDone(&a,&p));
    f=AW_AnimAdvance(&a,&p,AW_ANIM_DEATH,10,1,&crossed);assert(f==44 && crossed==0);
    /* a missing group plays idle */
    assert(AW_AnimParse(&a,"idle:0:8:0.3",8));
    f=AW_AnimAdvance(&a,&p,AW_ANIM_RUN,.1f,1,&crossed);assert(f==0 && p.group==AW_ANIM_IDLE);
    player_jump();
    long_groups();
    opening_layout();
    player_ready();
    puts("aga_anim_test: ok");
    return 0;
}
