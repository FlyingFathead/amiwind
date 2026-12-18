/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_fight_rules.c alone, with the combat layer's movement rule (aw_combat_rules.c): the debug fight controller's and
 * autoheal's rules (dbg npcattack, npcloot, fightallhostiles, autoheal; DBG-NPC-ATTACK-LOOT-73, DBG-FIGHTALLHOSTILES-73,
 * DBG-AUTOHEAL-73, docs/COMBAT.md "Automated fights"). The words read and refused, the pick of a potion, when a heal is
 * due, the view's turn, the moves the controller makes in each case, that its swings come as all three of the
 * original's attacks by the player's own movement rule, the counts across encounters, and the result lines. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_fight.h"
#include "aw_combat.h"

static int near(float a,float b){return fabsf(a-b)<.001f;}
static int starts(const char *s,const char *prefix){return !strncmp(s,prefix,strlen(prefix));}
static int args(int command,const char *line,aw_fight_args_t *o,char *why){
    char copy[256],*argv[16],*p;int argc=0;
    strcpy(copy,line);
    for(p=strtok(copy," ");p && argc<16;p=strtok(NULL," "))argv[argc++]=p;
    return AW_FightArgs(command,argc,argv,o,why,96);
}
static int heal(const char *line,int *percent,int *how,char *why){
    char copy[128],*argv[8],*p;int argc=0;
    strcpy(copy,line);
    for(p=strtok(copy," ");p && argc<8;p=strtok(NULL," "))argv[argc++]=p;
    return AW_FightHealArgs(argc,argv,percent,how,why,96);
}

static void attack_words(void){
    aw_fight_args_t a;char why[96];
    assert(args(AW_FIGHT_CMD_ATTACK,"mudcrab",&a,why)==1);
    assert(!strcmp(a.id,"mudcrab") && !a.reference && a.loot==AW_FIGHT_LOOT_ALL && near(a.limit,AW_FIGHT_LIMIT_ATTACK));
    assert(args(AW_FIGHT_CMD_ATTACK,"112233",&a,why)==1 && a.reference==112233 && !a.id[0]);   /* digits: a reference */
    assert(args(AW_FIGHT_CMD_ATTACK,"mudcrab noloot limit 30",&a,why)==1 && a.loot==AW_FIGHT_LOOT_NONE &&
           near(a.limit,30));
    assert(args(AW_FIGHT_CMD_ATTACK,"fargoth take ring_keley gold_001 limit 90",&a,why)==1);
    assert(a.loot==AW_FIGHT_LOOT_NAMED && a.items==2 && !strcmp(a.item[0],"ring_keley") && !strcmp(a.item[1],"gold_001")
           && near(a.limit,90));
    /* refused, each with its reason */
    assert(!args(AW_FIGHT_CMD_ATTACK,"",&a,why) && strstr(why,"record id"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"0",&a,why) && strstr(why,"reference"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"16777216",&a,why) && strstr(why,"reference"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"mudcrab take",&a,why) && strstr(why,"at least one item"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"mudcrab noloot take x",&a,why) && strstr(why,"cannot go together"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"mudcrab limit 2",&a,why) && strstr(why,"5 to 3600"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"mudcrab limit",&a,why) && strstr(why,"5 to 3600"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"mudcrab quickly",&a,why) && strstr(why,"quickly: expected"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"mudcrab take a b c d e",&a,why) && strstr(why,"at most 4"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"an_id_that_is_far_longer_than_any_record_id_x",&a,why) && strstr(why,"longer"));
}
static void loot_words(void){
    aw_fight_args_t a;char why[96];
    assert(args(AW_FIGHT_CMD_LOOT,"mudcrab",&a,why)==1 && a.loot==AW_FIGHT_LOOT_ALL && near(a.limit,AW_FIGHT_LIMIT_LOOT));
    assert(args(AW_FIGHT_CMD_LOOT,"fargoth ring_keley",&a,why)==1 && a.loot==AW_FIGHT_LOOT_NAMED && a.items==1);
    assert(!args(AW_FIGHT_CMD_LOOT,"",&a,why));
}
static void all_words(void){
    aw_fight_args_t a;char why[96];
    assert(args(AW_FIGHT_CMD_ALL,"",&a,why)==1);
    assert(a.mode==AW_FIGHT_ALL_ONCE && near(a.radius,AW_FIGHT_RADIUS) && near(a.limit,AW_FIGHT_LIMIT_ALL));
    assert(args(AW_FIGHT_CMD_ALL,"1024 60",&a,why)==1 && near(a.radius,1024) && near(a.limit,60));
    assert(args(AW_FIGHT_CMD_ALL,"once 512",&a,why)==1 && a.mode==AW_FIGHT_ALL_ONCE && near(a.radius,512));
    assert(args(AW_FIGHT_CMD_ALL,"on",&a,why)==1 && a.mode==AW_FIGHT_ALL_ON && near(a.limit,0));   /* on: no limit */
    assert(args(AW_FIGHT_CMD_ALL,"on 900 600",&a,why)==1 && a.mode==AW_FIGHT_ALL_ON && near(a.limit,600));
    assert(args(AW_FIGHT_CMD_ALL,"off",&a,why)==1 && a.mode==AW_FIGHT_ALL_OFF);
    assert(args(AW_FIGHT_CMD_ALL,"STATUS",&a,why)==1 && a.mode==AW_FIGHT_ALL_STATUS);
    assert(!args(AW_FIGHT_CMD_ALL,"off 100",&a,why));
    assert(!args(AW_FIGHT_CMD_ALL,"32",&a,why) && strstr(why,"64 to 16384"));
    assert(!args(AW_FIGHT_CMD_ALL,"100 4",&a,why) && strstr(why,"5 to 3600"));
    assert(!args(AW_FIGHT_CMD_ALL,"100 10 10",&a,why));
    assert(!args(AW_FIGHT_CMD_ALL,"everyone",&a,why) && strstr(why,"expected once"));
}
static void heal_words(void){
    int percent=0,how=0;char why[96];
    assert(heal("",&percent,&how,why)==AW_HEAL_CMD_STATUS);
    assert(heal("status",&percent,&how,why)==AW_HEAL_CMD_STATUS);
    assert(heal("off",&percent,&how,why)==AW_HEAL_CMD_OFF);
    assert(heal("50",&percent,&how,why)==AW_HEAL_CMD_SET && percent==50 && how==AW_HEAL_POTION);   /* default potion */
    assert(heal("35% spell",&percent,&how,why)==AW_HEAL_CMD_SET && percent==35 && how==AW_HEAL_SPELL);
    assert(heal("100 any",&percent,&how,why)==AW_HEAL_CMD_SET && how==AW_HEAL_ANY);
    assert(heal("0",&percent,&how,why)==-1 && strstr(why,"1 to 100"));
    assert(heal("101",&percent,&how,why)==-1);
    assert(heal("50 scroll",&percent,&how,why)==-1 && strstr(why,"scroll: expected"));
    assert(heal("50 potion extra",&percent,&how,why)==-1);
    assert(heal("off now",&percent,&how,why)==-1);
    assert(!strcmp(AW_FightHealHowWord(AW_HEAL_ANY),"any") && !strcmp(AW_FightHealHowWord(AW_HEAL_POTION),"potion"));
}
static void heal_pick(void){
    /* Restore Health 10 for 1 s, 5 a second for 5 s, 20 for 1 s, 8 a second for 10 s */
    float t[4];
    t[0]=AW_FightHealTotal(10,10,0);t[1]=AW_FightHealTotal(5,5,5);t[2]=AW_FightHealTotal(20,20,1);
    t[3]=AW_FightHealTotal(4,12,10);
    assert(near(t[0],10) && near(t[1],25) && near(t[2],20) && near(t[3],80));
    assert(AW_FightHealPick(t,4,8)==0);     /* the weakest that covers it */
    assert(AW_FightHealPick(t,4,18)==2);
    assert(AW_FightHealPick(t,4,21)==1);
    assert(AW_FightHealPick(t,4,500)==3);   /* nothing covers it: the strongest */
    assert(AW_FightHealPick(t,0,5)==-1);
    /* due: at or below the line, a second after the last, no restore running unless health still falls */
    assert(AW_FightHealDue(50,100,50,0,0,5));
    assert(!AW_FightHealDue(51,100,50,0,0,5));
    assert(!AW_FightHealDue(40,100,50,0,0,.5f));
    assert(!AW_FightHealDue(40,100,50,1,0,5));
    assert(AW_FightHealDue(40,100,50,1,1,5));
    assert(!AW_FightHealDue(0,100,50,0,1,5));     /* dead: nothing */
    assert(!AW_FightHealDue(40,0,50,0,1,5));
}
static void turning(void){
    assert(near(AW_FightAngleError(10,350),20) && near(AW_FightAngleError(350,10),-20) && near(AW_FightAngleError(90,90),0));
    assert(near(AW_FightTurn(350,10,5),355));    /* the short way, by at most the step */
    assert(near(AW_FightTurn(355,10,30),10));
    assert(near(AW_FightTurn(10,300,15),355));
    assert(near(AW_FightTurn(0,180,0),0));
}
/* the three attacks come in turn by the player's own movement rule (OpenMW getMovementBasedAttackType) */
static void swings(void){
    int i,seen[3]={0,0,0},left=0,right=0;signed char f,s;
    for(i=0;i<12;i++){
        int k=AW_FightSwingMove(i,&f,&s);
        assert(AW_CombatMovementAttack((float)f,(float)s)==k);
        seen[k]++;
        if(s<0)left++;
        if(s>0)right++;
    }
    assert(seen[AW_ATTACK_CHOP]==4 && seen[AW_ATTACK_SLASH]==4 && seen[AW_ATTACK_THRUST]==4);
    assert(left==2 && right==2);
}
static void base(aw_fight_view_t *v){
    memset(v,0,sizeof(*v));
    v->gap=20;v->reach=40;v->hands=2;v->hands_up=1;v->since_swing=100;
}
static void decide(void){
    aw_fight_view_t v;aw_fight_move_t m;
    base(&v);AW_FightDecide(&v,&m);                                    /* in reach, facing, ready: a swing */
    assert(m.attack && m.phase==AW_FIGHT_PHASE_STRIKE && !m.block && !m.ready);
    v.attack_held=1;AW_FightDecide(&v,&m);                             /* the button let go once after it */
    assert(!m.attack && m.phase==AW_FIGHT_PHASE_WAIT);
    base(&v);v.hands=3;v.attack_held=1;AW_FightDecide(&v,&m);          /* swinging: held to its hit */
    assert(m.attack && m.phase==AW_FIGHT_PHASE_SWING && !m.forward);
    v.gap=60;AW_FightDecide(&v,&m);assert(m.attack && m.forward==1);   /* it steps away: followed */
    base(&v);v.hands_up=0;v.hands=0;AW_FightDecide(&v,&m);             /* weapon down: Hands */
    assert(m.ready && m.phase==AW_FIGHT_PHASE_READY && !m.attack);
    base(&v);v.magic_ready=1;AW_FightDecide(&v,&m);assert(m.ready && !m.attack);   /* magic up: back to the weapon */
    base(&v);v.hands=1;AW_FightDecide(&v,&m);assert(!m.ready && !m.attack && m.phase==AW_FIGHT_PHASE_READY);
    base(&v);v.yaw_error=-90;AW_FightDecide(&v,&m);                    /* behind: turn only */
    assert(!m.attack && !m.forward && m.phase==AW_FIGHT_PHASE_TURN);
    base(&v);v.yaw_error=20;AW_FightDecide(&v,&m);assert(!m.attack && m.phase==AW_FIGHT_PHASE_TURN);
    base(&v);v.pitch_error=30;AW_FightDecide(&v,&m);assert(!m.attack && m.phase==AW_FIGHT_PHASE_TURN);
    base(&v);v.gap=200;AW_FightDecide(&v,&m);                          /* far: approach */
    assert(m.forward==1 && !m.side && !m.attack && m.phase==AW_FIGHT_PHASE_APPROACH);
    v.stalled=2.5f;AW_FightDecide(&v,&m);                              /* stuck: a sidestep, then the other way */
    assert(m.forward==1 && m.side==1 && m.phase==AW_FIGHT_PHASE_UNSTICK);
    v.stalled=4.5f;AW_FightDecide(&v,&m);assert(m.side==-1);
    base(&v);v.hands=0;v.hands_up=0;v.gap=200;AW_FightDecide(&v,&m);   /* walking while the weapon comes up */
    assert(m.forward==1 && m.ready);
    base(&v);v.enemy_winding=1;v.shield=1;AW_FightDecide(&v,&m);       /* its blow coming, a shield: Block */
    assert(m.block && !m.attack && m.phase==AW_FIGHT_PHASE_BLOCK);
    v.shield=0;AW_FightDecide(&v,&m);assert(!m.block && m.attack);     /* no shield: no Block */
    base(&v);v.swings=3;v.since_swing=.2f;AW_FightDecide(&v,&m);       /* after the third swing: a step back */
    assert(m.forward==-1 && !m.attack && m.phase==AW_FIGHT_PHASE_BACK);
    v.since_swing=.6f;AW_FightDecide(&v,&m);assert(m.attack);
    base(&v);v.swings=1;AW_FightDecide(&v,&m);assert(m.attack && m.side==-1);   /* the second swing: a slash */
    base(&v);v.swings=2;AW_FightDecide(&v,&m);assert(m.attack && m.forward==1); /* the third: a thrust */
    assert(!strcmp(AW_FightPhaseWord(AW_FIGHT_PHASE_STRIKE),"striking") && !strcmp(AW_FightPhaseWord(99),"unknown"));
    /* DBG-NPCATTACK-NO-SWINGS-73: turned to it, but the crosshair's pick holds something else: no swing into it; a
     * sidestep each AW_FIGHT_STALL for a clear line */
    base(&v);v.off_target=.5f;AW_FightDecide(&v,&m);
    assert(!m.attack && m.phase==AW_FIGHT_PHASE_AIM && !m.side && !m.forward);
    v.off_target=2.5f;AW_FightDecide(&v,&m);assert(!m.attack && m.side==1);
    /* FIGHTALL-ALLY-IN-LINE-STALL-74: the walk round the target, the line's way (AW_FightArcStep turns it back), the
     * gap kept between AW_FIGHT_ROUND_NEAR and AW_FIGHT_ROUND_FAR of the reach (here 14 to 28) */
    v.off_target=4.5f;AW_FightDecide(&v,&m);assert(!m.attack && m.side==1 && m.phase==AW_FIGHT_PHASE_ROUND);
    v.off_target=58.5f;AW_FightDecide(&v,&m);assert(!m.attack && m.side==1 && !m.forward);
    v.line_way=-1;AW_FightDecide(&v,&m);assert(!m.attack && m.side==-1 && !m.forward && m.phase==AW_FIGHT_PHASE_ROUND);
    v.gap=30;AW_FightDecide(&v,&m);assert(!m.attack && m.side==-1 && m.forward==1 && m.phase==AW_FIGHT_PHASE_ROUND);
    v.gap=10;AW_FightDecide(&v,&m);assert(!m.attack && m.side==-1 && m.forward==-1 && m.phase==AW_FIGHT_PHASE_ROUND);
    v.gap=30;v.yaw_error=20;AW_FightDecide(&v,&m);assert(m.phase==AW_FIGHT_PHASE_TURN && m.side==-1 && !m.attack);
    assert(strstr(AW_FightPhaseWord(AW_FIGHT_PHASE_ROUND),"walking round it"));
    /* its own sidestep took the target past the strike's share: the walk in goes on the same way, not the stall's */
    base(&v);v.gap=36;v.off_target=3;v.line_way=-1;v.stalled=4.5f;AW_FightDecide(&v,&m);
    assert(m.forward==1 && m.side==-1 && m.phase==AW_FIGHT_PHASE_UNSTICK && !m.attack);
    base(&v);v.off_target=1;v.yaw_error=20;AW_FightDecide(&v,&m);assert(m.phase==AW_FIGHT_PHASE_TURN);  /* turning first */
    assert(strstr(AW_FightPhaseWord(AW_FIGHT_PHASE_AIM),"crosshair"));
}
/* the aim point (the maintainer: aim at the enemy, tilting the view to it; the chest of an NPC; the coordinator's test: it
 * fails when a tall NPC is aimed at its box's middle). AIM-LEVEL-WALK-CENTRE-MASS-74: the one aim rule (aw_aimpoint_rules.c)
 * with the box alone: an NPC three quarters of a person's height above its feet (race height 1, scale 1: 24.9; until
 * v0.0.74 70 % of its box, 23.3), whatever its box */
static void aim(void){
    float feet=18,top=18+33.25f,h;
    h=AW_FightAimHeight(0,feet,top,0,0);                      /* an NPC (world.qc aw_npc: 0..33.25 over its feet) */
    assert(near(h,feet+.75f*33.25f) && !near(h,(feet+top)*.5f) && h>(feet+top)*.5f+6);
    assert(near(AW_FightAimHeight(0,0,50,0,0),.75f*33.25f));  /* a taller box: still a person's height, not the box's */
    assert(near(AW_FightAimHeight(0,top,feet,0,0),h));        /* the box's ends either way round */
    assert(near(AW_FightAimHeight(0,feet,top,1,22),h));       /* an NPC: the chest, whatever its drawn frame */
    /* a creature: its drawn body's middle (a mudcrab is a low body in a box as tall as an NPC's), else its box's */
    assert(near(AW_FightAimHeight(1,feet,top,1,22),22));
    assert(near(AW_FightAimHeight(1,feet,top,0,0),(feet+top)*.5f));
    /* no swing from the button: three presses over two seconds without the punch */
    assert(!AW_FightNoSwing(2,9) && !AW_FightNoSwing(3,1.9f) && AW_FightNoSwing(3,2) && AW_FightNoSwing(9,4));
}
static void trace(void){
    aw_fight_view_t v;aw_fight_trace_t t;char out[600];
    base(&v);v.yaw_error=3.2f;v.pitch_error=-1.5f;
    memset(&t,0,sizeof(t));
    t.target[0]=-947;t.target[1]=339;t.target[2]=18;t.aim[0]=-947;t.aim[1]=339;t.aim[2]=22;t.aim_kind="body middle";
    t.pick=6;t.target_edict=6;t.held="attack";t.presses=1;
    assert(AW_FightTraceLine(out,sizeof(out),"npcattack",12,AW_FIGHT_PHASE_STRIKE,&v,&t)<(int)sizeof(out));
    assert(starts(out,"dbg npcattack: trace 12.0 s: striking; gap 20.0, reach 40.0; target at -947.0 339.0 18.0, aim "
                      "-947.0 339.0 22.0 (body middle); yaw error 3.2, pitch error -1.5; crosshair on it (entity 6); "));
    assert(strstr(out,"hands ready, goal up, magic down; held attack; swings 0, presses without a swing 1"));
    t.pick=3;AW_FightTraceLine(out,sizeof(out),"npcattack",1,AW_FIGHT_PHASE_AIM,&v,&t);
    assert(strstr(out,"crosshair on entity 3, not it") && strstr(out,"aiming"));
    t.pick=0;t.held=NULL;AW_FightTraceLine(out,sizeof(out),"npcattack",1,AW_FIGHT_PHASE_TURN,&v,&t);
    assert(strstr(out,"crosshair on the world") && strstr(out,"held none"));
    t.pick=-1;AW_FightTraceLine(out,sizeof(out),"npcattack",1,AW_FIGHT_PHASE_TURN,&v,&t);
    assert(strstr(out,"crosshair not read"));
    /* the crosshair on the target, the blow's rule on a nearer actor in its column: said, and no strike (aiming) */
    t.pick=6;t.blow=3;AW_FightTraceLine(out,sizeof(out),"fightallhostiles",1,AW_FIGHT_PHASE_AIM,&v,&t);
    assert(strstr(out,"crosshair on it (entity 6), but the blow finds entity 3 first") && strstr(out,"aiming"));
    t.blow=-1;AW_FightTraceLine(out,sizeof(out),"fightallhostiles",1,AW_FIGHT_PHASE_AIM,&v,&t);
    assert(strstr(out,"crosshair on it (entity 6), but the blow finds no one") && strstr(out,"aiming"));
    t.blow=0;
    assert(!strcmp(AW_FightHandsWord(4),"lowering") && !strcmp(AW_FightHandsWord(7),"unknown"));
}
/* DBG-READY-STANCE-73: the stance the hands show, the steps toward one, and the commands' words */
static void stance_view(aw_stance_view_t *s,int want,int state,int goal,int magic,int weapon){
    memset(s,0,sizeof(*s));
    s->want=want;s->state=state;s->goal=goal;s->magic=magic;s->weapon=weapon;s->since_press=100;
}
static void stance(void){
    aw_stance_view_t s;char why[160];
    assert(AW_StanceOf(0,0,0,1)==AW_STANCE_NONE && AW_StanceOf(2,1,0,1)==AW_STANCE_WEAPON);
    assert(AW_StanceOf(2,1,0,0)==AW_STANCE_FISTS && AW_StanceOf(2,1,1,1)==AW_STANCE_MAGIC);
    assert(AW_StanceOf(1,1,0,1)==AW_STANCE_MOVING && AW_StanceOf(0,1,0,0)==AW_STANCE_MOVING);   /* drawing; about to */
    assert(AW_StanceOf(2,0,0,0)==AW_STANCE_MOVING && AW_StanceOf(4,0,0,0)==AW_STANCE_MOVING);   /* about to lower; lowering */
    assert(AW_StanceOf(3,1,0,1)==AW_STANCE_MOVING);                                            /* swinging */
    assert(!strcmp(AW_StanceWord(AW_STANCE_FISTS),"fists") && !strcmp(AW_StanceWord(9),"unknown"));
    /* the weapon: F from down or from the magic; reached once ready; fists when none is equipped */
    stance_view(&s,AW_STANCE_WEAPON,0,0,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_PRESS_F);
    stance_view(&s,AW_STANCE_WEAPON,2,1,1,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_PRESS_F);
    stance_view(&s,AW_STANCE_WEAPON,2,1,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_DONE);
    stance_view(&s,AW_STANCE_WEAPON,2,1,0,0);assert(AW_StanceStep(&s,why,160)==AW_STANCE_DONE);
    s.kept=1;assert(AW_StanceStep(&s,why,160)==AW_STANCE_PUT_ON);       /* the weapon dbg ready fists took off */
    /* never a press while the hands move, nor before the last press had its time */
    stance_view(&s,AW_STANCE_WEAPON,1,1,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_WAIT);
    stance_view(&s,AW_STANCE_WEAPON,4,0,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_WAIT);
    stance_view(&s,AW_STANCE_WEAPON,3,1,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_WAIT);
    stance_view(&s,AW_STANCE_WEAPON,0,0,0,1);s.since_press=.2f;assert(AW_StanceStep(&s,why,160)==AW_STANCE_WAIT);
    /* the fists: the weapon taken off first, then F */
    stance_view(&s,AW_STANCE_FISTS,2,1,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_TAKE_OFF);
    stance_view(&s,AW_STANCE_FISTS,0,0,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_TAKE_OFF);
    stance_view(&s,AW_STANCE_FISTS,0,0,0,0);assert(AW_StanceStep(&s,why,160)==AW_STANCE_PRESS_F);
    stance_view(&s,AW_STANCE_FISTS,2,1,0,0);assert(AW_StanceStep(&s,why,160)==AW_STANCE_DONE);
    /* the magic: R from down or from the weapon (the weapon goes away); none: the stance's own key */
    stance_view(&s,AW_STANCE_MAGIC,0,0,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_PRESS_R);
    stance_view(&s,AW_STANCE_MAGIC,2,1,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_PRESS_R);
    stance_view(&s,AW_STANCE_MAGIC,2,1,1,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_DONE);
    stance_view(&s,AW_STANCE_NONE,2,1,1,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_PRESS_R);
    stance_view(&s,AW_STANCE_NONE,2,1,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_PRESS_F);
    stance_view(&s,AW_STANCE_NONE,0,0,1,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_DONE);
    /* bounded: given up after its seconds of play, or its presses, with the reason */
    stance_view(&s,AW_STANCE_WEAPON,1,1,0,1);s.waited=AW_STANCE_GIVE_UP;
    assert(AW_StanceStep(&s,why,160)==AW_STANCE_FAILED && strstr(why,"did not come to weapon") && strstr(why,"moving now"));
    stance_view(&s,AW_STANCE_WEAPON,0,0,0,1);s.presses=AW_STANCE_PRESSES;
    assert(AW_StanceStep(&s,why,160)==AW_STANCE_FAILED && strstr(why,"presses") && strstr(why,"none"));
    stance_view(&s,AW_STANCE_MOVING,0,0,0,1);assert(AW_StanceStep(&s,why,160)==AW_STANCE_FAILED);
}
static int ready_args(int command,const char *line,int *want,char *why){
    char copy[128],*argv[8],*p;int argc=0;
    strcpy(copy,line);
    for(p=strtok(copy," ");p && argc<8;p=strtok(NULL," "))argv[argc++]=p;
    return AW_StanceArgs(command,argc,argv,want,why,96);
}
static void ready_words(void){
    int want=-1;char why[96];
    assert(ready_args(AW_STANCE_CMD_READY,"weapon",&want,why)==AW_STANCE_ARG_ASK && want==AW_STANCE_WEAPON);
    assert(ready_args(AW_STANCE_CMD_READY,"FISTS",&want,why)==AW_STANCE_ARG_ASK && want==AW_STANCE_FISTS);
    assert(ready_args(AW_STANCE_CMD_READY,"magic",&want,why)==AW_STANCE_ARG_ASK && want==AW_STANCE_MAGIC);
    assert(ready_args(AW_STANCE_CMD_READY,"none",&want,why)==AW_STANCE_ARG_ASK && want==AW_STANCE_NONE);
    assert(ready_args(AW_STANCE_CMD_READY,"",&want,why)==AW_STANCE_ARG_STATUS);
    assert(ready_args(AW_STANCE_CMD_READY,"status",&want,why)==AW_STANCE_ARG_STATUS);
    assert(ready_args(AW_STANCE_CMD_READY,"log on",&want,why)==AW_STANCE_ARG_LOG_ON);
    assert(ready_args(AW_STANCE_CMD_READY,"log off",&want,why)==AW_STANCE_ARG_LOG_OFF);
    assert(ready_args(AW_STANCE_CMD_READY,"log maybe",&want,why)==-1 && strstr(why,"on or off"));
    assert(ready_args(AW_STANCE_CMD_READY,"sword",&want,why)==-1 && strstr(why,"sword: expected weapon"));
    assert(ready_args(AW_STANCE_CMD_READY,"weapon now",&want,why)==-1);
    assert(ready_args(AW_STANCE_CMD_COMBAT,"on",&want,why)==AW_STANCE_ARG_ASK && want==AW_STANCE_WEAPON);
    assert(ready_args(AW_STANCE_CMD_COMBAT,"off",&want,why)==AW_STANCE_ARG_ASK && want==AW_STANCE_NONE);
    assert(ready_args(AW_STANCE_CMD_MAGIC,"on",&want,why)==AW_STANCE_ARG_ASK && want==AW_STANCE_MAGIC);
    assert(ready_args(AW_STANCE_CMD_MAGIC,"OFF",&want,why)==AW_STANCE_ARG_ASK && want==AW_STANCE_NONE);
    assert(ready_args(AW_STANCE_CMD_MAGIC,"",&want,why)==AW_STANCE_ARG_STATUS);
    assert(ready_args(AW_STANCE_CMD_MAGIC,"weapon",&want,why)==-1 && strstr(why,"expected on, off"));
    assert(ready_args(AW_STANCE_CMD_COMBAT,"log on",&want,why)==-1);
}
static void counts(void){
    aw_fight_counts_t sum,last,now;
    memset(&sum,0,sizeof(sum));memset(&last,0,sizeof(last));memset(&now,0,sizeof(now));
    now.swings=3;now.hits=2;now.misses=1;now.dealt=12;now.taken=4;
    AW_FightCountsAdd(&sum,&last,&now);
    AW_FightCountsAdd(&sum,&last,&now);   /* the same totals again: nothing added */
    assert(sum.swings==3 && sum.hits==2 && near(sum.dealt,12));
    now.swings=1;now.hits=1;now.misses=0;now.dealt=5;now.taken=0;      /* a new encounter: its totals start again */
    AW_FightCountsAdd(&sum,&last,&now);
    assert(sum.swings==4 && sum.hits==3 && sum.misses==1 && near(sum.dealt,17) && near(sum.taken,4));
}
static void lines(void){
    char out[400];aw_fight_counts_t c;float view[3]={19,180,0};
    memset(&c,0,sizeof(c));c.swings=7;c.hits=5;c.misses=2;c.dealt=31;c.taken=6;c.blocks=1;c.heals=1;
    AW_FightResultLine(out,sizeof(out),"npcattack","mudcrab",4321,AW_FIGHT_LOOTED,12.34f,&c,3,2,"normal play");
    assert(!strcmp(out,"dbg npcattack: OK: mudcrab (reference 4321) looted after 12.3 s: 7 swings, 5 hits, 2 misses, 31 "
                       "health dealt, 6 taken, 1 blocked, 1 heals; looted 3 items (2 kinds); normal play"));
    AW_FightResultLine(out,sizeof(out),"npcattack","mudcrab",0,AW_FIGHT_PLAYER_DIED,5,&c,-1,0,"assisted: god mode");
    assert(starts(out,"dbg npcattack: FAILED: mudcrab player died after 5.0 s: ") && !strstr(out,"looted") &&
           strstr(out,"; assisted: god mode"));
    AW_FightSummaryLine(out,sizeof(out),AW_FIGHT_DONE,40.2f,3,3,0,&c,"normal play");
    assert(starts(out,"dbg fightallhostiles: OK: done after 40.2 s: 3 enemies, 3 killed, 0 failed: 7 swings, "));
    AW_FightSummaryLine(out,sizeof(out),AW_FIGHT_LIMIT,300,1,0,1,&c,"normal play");
    assert(strstr(out,"FAILED: stopped at the limit") && strstr(out,"1 enemy,"));
    assert(AW_FightEndOk(AW_FIGHT_KILLED) && AW_FightEndOk(AW_FIGHT_LOOTED) && AW_FightEndOk(AW_FIGHT_DONE));
    assert(!AW_FightEndOk(AW_FIGHT_FLED) && !AW_FightEndOk(AW_FIGHT_NOT_REACHED) && !AW_FightEndOk(AW_FIGHT_LIMIT));
    assert(!strcmp(AW_FightEndWords(AW_FIGHT_NOT_DEAD),"not dead") && !strcmp(AW_FightEndWords(-1),"unknown"));
    /* the view as the HUD writes it: yaw 180 = west, yaw 90 = north, yaw 0 = east, yaw 270 = south */
    AW_FightViewWords(view,out,sizeof(out));assert(!strcmp(out,"W 270 P:19"));
    view[1]=90;view[0]=-5;AW_FightViewWords(view,out,sizeof(out));assert(!strcmp(out,"N 000 P:-5"));
    view[1]=0;view[0]=0;AW_FightViewWords(view,out,sizeof(out));assert(!strcmp(out,"E 090 P:0"));
    view[1]=270;AW_FightViewWords(view,out,sizeof(out));assert(!strcmp(out,"S 180 P:0"));
    view[1]=45;AW_FightViewWords(view,out,sizeof(out));assert(!strcmp(out,"NE 045 P:0"));
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74: an ally held in the line of the blow and the fighter going nowhere. In a try of a
 * quest run on v0.0.74-dev7 a fight stood 58.7 s in front of an enemy with an ally in the line: its frames took 0.35 to
 * 0.9 s of real time; the count was the frame time, which the host caps at 0.1 s a frame, and every frame in which its
 * own sidestep had taken the target out of the strike's share of the reach set it back to 0, so its end never came. On
 * the v0.0.75-dev1 image (Vivec, Black Shalk Cornerclub, map vqi005) the fighter held its one way 10 s without moving
 * at all (the gap 16.0 every trace second). Here frames of 0.5 s of real time (0.1 s of play each, the host's cap), the
 * line read blocked whenever it is read and every third frame not read, and the steps the fight holds take it nowhere:
 * no swing, the walk round turned back each way in turn as each gets no further round, and the end when its tries are
 * used, long before the 60 s of real time. */
static void line_held(void){
    aw_fight_line_t l;aw_fight_view_t v;aw_fight_move_t m;float spot[2]={100,0},at[2]={70,0},seconds,ended=-1;
    int i,side=0,turns=0,walks=0,held=0;
    memset(&l,0,sizeof(l));
    for(i=0;i<120 && ended<0;i++){
        int read=i%3!=2;double now=i*.5;
        seconds=AW_FightLineStep(&l,now,read,read,-1,spot,32);   /* the ally on the right: a step to the left first */
        assert(seconds>0 && seconds>=(float)now-.001f);           /* from the first frame on, never set back */
        if(seconds>=AW_FIGHT_STALL && !AW_FightArcStep(&l,at,spot,.1f,held)){ended=(float)now;break;}
        base(&v);v.reach=32;v.gap=read?24:28;v.off_target=seconds;v.line_way=l.way;
        AW_FightDecide(&v,&m);
        assert(!m.attack);                                        /* never a swing into the ally */
        if(m.side){if(side && m.side!=side)turns++;else if(!side)assert(m.side==-1);side=m.side;}
        if(m.forward>0)walks++;
        held=m.side!=0;
    }
    assert(turns==AW_FIGHT_ROUND_TURNS && l.turns==AW_FIGHT_ROUND_TURNS && walks>0);   /* each way in turn, then over */
    /* the end: 2 s blocked before the walk starts, then each way AW_FIGHT_ROUND_STUCK of play (0.1 a frame) */
    assert(ended>AW_FIGHT_STALL && ended<AW_FIGHT_STALL+(AW_FIGHT_ROUND_TURNS+1)*(AW_FIGHT_ROUND_STUCK/.1f+2)*.5f+.01f);
    assert(ended<AW_FIGHT_OFF_TARGET);
}
/* the walk round's own rule (AW_FightArcStep): getting further round each way, turned back when a way gets nowhere
 * for AW_FIGHT_ROUND_STUCK s of play or has gone AW_FIGHT_ROUND_SPAN degrees round, over after its turns */
static void round_rule(void){
    aw_fight_line_t l;float t[2]={0,0},f[2];int i,way;double a;
    memset(&l,0,sizeof(l));
    f[0]=30;f[1]=0;
    assert(AW_FightArcStep(&l,f,t,.1f,1)==0);                 /* no blocked line: no walk */
    l.on=1;l.way=1;
    assert(AW_FightArcStep(&l,f,t,.1f,1)==1 && l.round && !l.turns);   /* it starts, the line's way */
    /* to the right with the view on the target is anticlockwise: further round each frame, the way kept */
    for(i=1;i<=10;i++){a=i*.1;f[0]=(float)(30*cos(a));f[1]=(float)(30*sin(a));assert(AW_FightArcStep(&l,f,t,.1f,1)==1);}
    assert(near(l.walked,57.2958f) && !l.turns && l.still<.001f);
    /* a frame not walking round (a swing) is not judged; then nowhere for AW_FIGHT_ROUND_STUCK: the other way */
    for(i=0;i<20;i++)assert(AW_FightArcStep(&l,f,t,.1f,0)==1);
    for(i=0;i<5;i++)assert(AW_FightArcStep(&l,f,t,.1f,1)==1);
    assert(AW_FightArcStep(&l,f,t,.1f,1)==-1 && l.turns==1 && l.walked==0);
    /* the other way, going round: AW_FIGHT_ROUND_SPAN degrees with the line still blocked, then back again */
    for(i=1,way=-1;way==-1 && i<100;i++){
        a=1-i*.1;f[0]=(float)(30*cos(a));f[1]=(float)(30*sin(a));way=AW_FightArcStep(&l,f,t,.1f,1);
    }
    assert(way==1 && l.turns==2 && i>=27 && i<=28);           /* 150 degrees is 26.2 frames of 0.1 rad */
    /* its tries used: nowhere twice more, then 0 */
    for(i=0;i<7;i++)way=AW_FightArcStep(&l,f,t,.1f,1);
    assert(way==-1 && l.turns==3);
    for(i=0;i<6;i++)way=AW_FightArcStep(&l,f,t,.1f,1);
    assert(way==0);
    /* and AW_FIGHT_ROUND_TIME of play walking round in all, getting on all along */
    memset(&l,0,sizeof(l));l.on=1;l.way=-1;
    for(i=0,way=-1;way && i<1000;i++){a=-i*.01;f[0]=(float)(30*cos(a));f[1]=(float)(30*sin(a));way=AW_FightArcStep(&l,f,t,.1f,1);}
    assert(!way && l.turns==0 && i>=150 && i<=152);
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74, come back on the v0.0.75-dev1 image (Vivec, Black Shalk Cornerclub, map vqi005; the
 * main quest's rung 10 and the check fightall_ally_in_line): the follower Huleeya stood in the line to the last thug
 * for 10.1 to 10.4 s, the one-way sidestep ran, and no blow was struck at him. A small world on the floor, map units:
 * the target stands still at 0 0; the fighter walks as the player's keys walk him (36 units a second, the view turned
 * at most 36 degrees a frame toward the target, frames of 0.1 s of play and of real time); bodies are 7.32 across the
 * middle and never overlap; the follower keeps to the player as the follow package does (when its middle is more than
 * 24 from his it walks at his speed straight for him and stops at 20), so as he walks round the target it walks
 * after him and comes back between them. The line is read as the fight reads it (within 85 % of the reach, turned to
 * the aim) and is blocked while the follower's drawn frame, 12 either side of its middle, meets the line from the
 * fighter to the target nearer than the target's front; a swing hits, 0.6 s after it starts, whatever holds the line
 * then (the follower, else the target in reach). In both runs in play the fighter did not move at all while it held its
 * one way (the gap 16.0 every trace second for 7 s): that way was closed. Here a wall (WALL 1) closes the line's first
 * way, 8 units to the target's side of it, as a bar counter or a wall the target stands by. With the walk round the
 * line clears and the target is struck within ROUND_BOUND s, the follower never; with only the line's first way (the
 * rule up to v0.0.75-dev1, ONE_WAY 1) the fighter presses into the wall with the follower in the line and no blow ever
 * lands. */
#define ROUND_BOUND 12.0f
/* the follower: it walks after him once its middle is ROUND_LEAD from his, at ROUND_PACE times his speed, and stops
 * at ROUND_STOP; its drawn frame ROUND_WIDE either side of its middle */
static float round_lead=24,round_stop=20,round_pace=1,round_wide=12;
static int round_blocked(const float *f,const float *t,const float *a){
    float fx=t[0]-f[0],fy=t[1]-f[1],len=sqrtf(fx*fx+fy*fy),gx=a[0]-f[0],gy=a[1]-f[1],along,perp;
    fx/=len;fy/=len;along=gx*fx+gy*fy;perp=fabsf(gx*fy-gy*fx);
    return along>0 && along<len-7.32f && perp<round_wide;
}
static void round_apart(float *mover,const float *other){
    float dx=mover[0]-other[0],dy=mover[1]-other[1],d=sqrtf(dx*dx+dy*dy);
    if(d<14.64f && d>0){mover[0]=other[0]+dx/d*14.64f;mover[1]=other[1]+dy/d*14.64f;}
}
/* one fight of up to SECONDS; ONE_WAY: the walk round never turned back (the line's first way, as up to v0.0.75-dev1);
 * WALL: the line's first way closed (no middle beyond y 0.68). Returns the seconds to the blow on the target (-1 none);
 * *ALLY the blows on the follower */
static float round_fight(int one_way,int wall,float seconds,int *ally){
    float t[2]={0,0},f[2]={30,0},a[2]={15,-2},yaw=180,reach=32,swing=-1,dt=.1f,struck=-1,off;
    aw_fight_line_t l;aw_fight_view_t v;aw_fight_move_t m;int i,held=0,attack=0,read,blocked,swings=0;
    memset(&l,0,sizeof(l));*ally=0;
    for(i=0;i*dt<seconds && struck<0;i++){
        float now=i*dt,want=(float)(atan2(t[1]-f[1],t[0]-f[0])*57.29577951308232),err,gap,dx,dy,d;
        yaw=AW_FightTurn(yaw,want,AW_FIGHT_TURN_RATE*dt);err=AW_FightAngleError(want,yaw);
        gap=sqrtf((t[0]-f[0])*(t[0]-f[0])+(t[1]-f[1])*(t[1]-f[1]))-14.64f;
        read=gap<=reach*AW_FIGHT_IN_REACH && fabsf(err)<=AW_FIGHT_FACE_STRIKE;
        blocked=read && round_blocked(f,t,a);
        {float holder[2]={a[0],a[1]};
         off=AW_FightLineStep(&l,now,read,blocked,blocked?AW_FightLineAway(f,t,holder):0,t,reach);}
        if(off>=AW_FIGHT_STALL && !one_way && !AW_FightArcStep(&l,f,t,dt,held))break;   /* its tries used */
        if(off>AW_FIGHT_OFF_TARGET)break;
        if(one_way && l.on && !l.way)l.way=1;
        /* the swing under way: its hit 0.6 s after it started, on what holds the line then */
        if(swing>=0 && now-swing>=.6f){
            if(round_blocked(f,t,a))(*ally)++;
            else if(gap<=reach)struck=now;
            swing=-1;
        }
        base(&v);v.reach=reach;v.gap=gap;v.yaw_error=err;v.off_target=off;v.line_way=l.way;v.swings=swings;
        v.hands=swing>=0?3:2;v.attack_held=attack;
        AW_FightDecide(&v,&m);
        if(m.attack && m.phase==AW_FIGHT_PHASE_STRIKE && swing<0 && !attack){
            assert(!blocked && read);                       /* a swing only on a clear line */
            swing=now;swings++;
        }
        attack=m.attack;held=m.side!=0;
        /* the keys walk him: forward along the view, the side to its right (sin yaw, -cos yaw) */
        dx=(float)(m.forward*cos(yaw/57.29577951308232)+m.side*sin(yaw/57.29577951308232));
        dy=(float)(m.forward*sin(yaw/57.29577951308232)-m.side*cos(yaw/57.29577951308232));
        d=sqrtf(dx*dx+dy*dy);
        if(d>0){f[0]+=dx/d*36*dt;f[1]+=dy/d*36*dt;}
        round_apart(f,t);round_apart(f,a);
        if(wall && f[1]>.68f)f[1]=.68f;
        /* the follower: after him once more than 24 from him, at his speed, stopping at 20; never into a body */
        dx=f[0]-a[0];dy=f[1]-a[1];d=sqrtf(dx*dx+dy*dy);
        if(d>round_lead){
            float go=36*round_pace*dt<d-round_stop?36*round_pace*dt:d-round_stop;
            a[0]+=dx/d*go;a[1]+=dy/d*go;round_apart(a,t);round_apart(a,f);
            if(wall && a[1]>.68f)a[1]=.68f;
        }
    }
    return struck;
}
static float round_world(const char *what,int one_way,int wall,float lead,float wide,int *ally){
    float at;
    round_lead=lead;round_stop=lead-4;round_pace=1;round_wide=wide;
    at=round_fight(one_way,wall,60,ally);
    printf("aga_fight_test: %s: %s %.1f s, the follower struck %d times\n",what,
           at<0?"no blow on the target in":"the target struck after",at<0?60:at,*ally);
    return at;
}
static void round_follower(void){
    int ally;float at;
    /* the first way closed, the follower after him (24, stopping at 20), its frame 12 either side: turned back */
    at=round_world("walk round, the first way closed",0,1,24,12,&ally);
    assert(at>AW_FIGHT_STALL && at<=ROUND_BOUND && !ally);
    at=round_world("one way only, the first way closed",1,1,24,12,&ally);
    assert(at<0 && !ally);
    /* open floor, the follower close after him (16, stopping at 12), its frame 14 either side: it walks back into the
     * line as he goes round. The rule up to v0.0.75-dev1 (one way, walking in to half the reach) found no clear line
     * here in its 10 s; the walk round at its band of the reach does */
    at=round_world("walk round, open floor, a close follower",0,0,16,14,&ally);
    assert(at>AW_FIGHT_STALL && at<=ROUND_BOUND && !ally);
    at=round_world("walk round, open floor",0,0,24,12,&ally);
    assert(at>AW_FIGHT_STALL && at<=ROUND_BOUND && !ally);
    round_lead=24;round_stop=20;round_pace=1;round_wide=12;
}
/* the line's clock: started by the first blocked read, kept through the frames not read (the fight's own sidestep or
 * walk in), counted in real time whatever the frames, its way chosen once; set back only by a clear read or the
 * target gone off past the reach */
static void line_clock(void){
    aw_fight_line_t l;float at[2]={0,0};
    memset(&l,0,sizeof(l));
    assert(AW_FightLineStep(&l,5,0,0,0,at,32)==0 && !l.on);                    /* not read, never blocked: clear */
    assert(AW_FightLineStep(&l,10,1,0,0,at,32)==0 && !l.on);                   /* read clear */
    assert(near(AW_FightLineStep(&l,10,1,1,0,at,32),.001f) && l.on && l.way==1);   /* the first blocked read */
    assert(near(AW_FightLineStep(&l,10.9,0,0,-1,at,32),.9f));                  /* a frame of 0.9 s not read: on */
    assert(near(AW_FightLineStep(&l,11.8,0,0,-1,at,32),1.8f) && l.way==1);
    assert(near(AW_FightLineStep(&l,12.2,1,1,-1,at,32),2.2f) && l.way==1);     /* read blocked again: the same way */
    at[0]=20;assert(near(AW_FightLineStep(&l,13,0,0,0,at,32),3));              /* the target stepped 20: the same line */
    at[0]=40;assert(AW_FightLineStep(&l,14,0,0,0,at,32)==0 && !l.on);          /* gone off past the reach: a new line */
    assert(near(AW_FightLineStep(&l,15,1,1,-1,at,32),.001f) && l.way==-1);
    assert(AW_FightLineStep(&l,16,1,0,0,at,32)==0 && !l.on);                   /* read clear: over */
    /* the way from what holds the line: facing +x, an actor at -y (on the right) is stepped from to the left */
    {float from[3]={0,0,0},to[3]={40,0,0},right[3]={20,-6,0},left[3]={20,6,0};
     assert(AW_FightLineAway(from,to,right)==-1 && AW_FightLineAway(from,to,left)==1 && AW_FightLineAway(from,to,NULL)==0);}
}
int main(void){
    line_held();line_clock();round_rule();round_follower();
    attack_words();loot_words();all_words();heal_words();heal_pick();turning();swings();decide();counts();lines();
    aim();trace();stance();ready_words();
    printf("aga_fight_test: ok\n");
    return 0;
}
