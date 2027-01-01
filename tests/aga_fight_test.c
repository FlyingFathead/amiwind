/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_fight_rules.c alone, with the combat layer's movement rule (aw_combat_rules.c): the debug fight controller's and
 * autoheal's rules (dbg npcattack, npcloot, fightallhostiles, autoheal; DBG-NPC-ATTACK-LOOT-73, DBG-FIGHTALLHOSTILES-73,
 * DBG-AUTOHEAL-73, docs/COMBAT.md "Automated fights"), and dbg smite's words and who it kills (ROUTE-WALK-DEBUG-ASSIST-77).
 * The words read and refused, the pick of a potion, when a heal is
 * due, the view's turn, the moves the controller makes in each case, that its swings come as all three of the
 * original's attacks by the player's own movement rule, the counts across encounters, and the result lines. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_combat.h"   /* before aw_fight.h: its weapon rating takes the combat sheets (AW_FightArmRating) */
#include "aw_fight.h"
#include "aw_rest.h"     /* what dbg autorest's rest asked gives (AW_REST_HEALED_*) */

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

static int smite_words(const char *line,float *radius,char *why){
    char copy[128],*argv[8],*p;int argc=0;
    strcpy(copy,line);
    for(p=strtok(copy," ");p && argc<8;p=strtok(NULL," "))argv[argc++]=p;
    return AW_SmiteArgs(argc,argv,radius,why,96);
}
/* dbg smite (ROUTE-WALK-DEBUG-ASSIST-77): on [RADIUS] / off / status; who dies: a living fight slot fighting the
 * player within the radius, the gap as fightallhostiles measures it */
static void smite(void){
    float r=0;char why[96];
    assert(smite_words("",&r,why)==AW_SMITE_STATUS && near(r,AW_SMITE_RADIUS));
    assert(smite_words("on",&r,why)==AW_SMITE_ON && near(r,AW_SMITE_RADIUS) && near(AW_SMITE_RADIUS,AW_FIGHT_RADIUS));
    assert(smite_words("ON 512",&r,why)==AW_SMITE_ON && near(r,512));
    assert(smite_words("on 64",&r,why)==AW_SMITE_ON && near(r,64));
    assert(smite_words("on 16384",&r,why)==AW_SMITE_ON && near(r,16384));
    assert(smite_words("off",&r,why)==AW_SMITE_OFF);
    assert(smite_words("Status",&r,why)==AW_SMITE_STATUS);
    /* refused, each with its reason */
    assert(smite_words("on 63",&r,why)==-1 && strstr(why,"64 to 16384"));
    assert(smite_words("on 16385",&r,why)==-1 && strstr(why,"64 to 16384"));
    assert(smite_words("on far",&r,why)==-1 && strstr(why,"64 to 16384"));
    assert(smite_words("on 512 9",&r,why)==-1 && strstr(why,"at most a radius"));
    assert(smite_words("off 512",&r,why)==-1 && strstr(why,"no other word"));
    assert(smite_words("512",&r,why)==-1 && !strcmp(why,"512: expected on, off or status"));
    assert(smite_words("everyone",&r,why)==-1 && strstr(why,"expected on, off or status"));
    /* the rule: fighting (slot state 1), fighting the player, within the radius (equal is within) */
    assert(AW_SmiteDue(1,1,100,2048) && AW_SmiteDue(1,1,2048,2048) && !AW_SmiteDue(1,1,2048.5f,2048));
    assert(AW_SmiteDue(1,1,-12,2048));                     /* the bodies overlapping: the nearest of all */
    assert(!AW_SmiteDue(1,0,100,2048));                    /* fighting another actor, or passive */
    assert(!AW_SmiteDue(2,1,100,2048) && !AW_SmiteDue(0,1,100,2048));   /* dead already; no fight slot */
    printf("aga_fight_test: dbg smite: on 2048 by default, 64 to 16384 given; a fighter of the player within it\n");
}
/* dbg autorest (PLAYTHROUGH-HEALTH-CHECK-REST-77): on / off / status; and its steps after each fight: the fight first,
 * AW_AUTOREST_SETTLE seconds quiet, the rest until healed asked once the game has the keys, again after a short rest
 * (AW_AUTOREST_TRIES rests a fight at most), waited for while enemies are near (AW_AUTOREST_WAIT seconds at most), and
 * a new fight first whenever one starts; the player's death ends it. Fails on the v0.0.77-dev4 code: there was no
 * such switch, so the player walked on from each fight hurt */
static int autorest_words(const char *line,char *why){
    char copy[128],*argv[8],*p;int argc=0;
    strcpy(copy,line);
    for(p=strtok(copy," ");p && argc<8;p=strtok(NULL," "))argv[argc++]=p;
    return AW_AutorestArgs(argc,argv,why,96);
}
static int ar_step(int state,const aw_autorest_view_t *v,int *act){*act=-1;return AW_AutorestStep(state,v,act);}
static void autorest(void){
    char why[96];aw_autorest_view_t v;int s,act;
    assert(autorest_words("",why)==AW_AUTOREST_CMD_STATUS);
    assert(autorest_words("on",why)==AW_AUTOREST_CMD_ON && autorest_words("ON",why)==AW_AUTOREST_CMD_ON);
    assert(autorest_words("off",why)==AW_AUTOREST_CMD_OFF && autorest_words("Status",why)==AW_AUTOREST_CMD_STATUS);
    assert(autorest_words("on now",why)==-1 && strstr(why,"one word"));
    assert(autorest_words("true",why)==-1 && !strcmp(why,"true: expected on, off or status"));
    /* idle: nothing until a fight; a fight starts: FOUGHT, the rest waits for its end */
    memset(&v,0,sizeof(v));v.ready=1;v.near=0;
    assert(ar_step(AW_AUTOREST_IDLE,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_NONE);
    v.fighting=1;assert(ar_step(AW_AUTOREST_IDLE,&v,&act)==AW_AUTOREST_FIGHT && act==AW_AUTOREST_FOUGHT);
    assert(ar_step(AW_AUTOREST_FIGHT,&v,&act)==AW_AUTOREST_FIGHT && act==AW_AUTOREST_NONE);
    /* the fight over: held AW_AUTOREST_SETTLE seconds quiet (a foe between swings is no end), then OVER */
    v.fighting=0;v.quiet=AW_AUTOREST_SETTLE-.1f;
    assert(ar_step(AW_AUTOREST_FIGHT,&v,&act)==AW_AUTOREST_FIGHT && act==AW_AUTOREST_NONE);
    v.quiet=AW_AUTOREST_SETTLE;assert(ar_step(AW_AUTOREST_FIGHT,&v,&act)==AW_AUTOREST_DUE && act==AW_AUTOREST_OVER);
    /* due: asked only once the game has the keys (no window, no console, no pause, no walk's own move) */
    v.ready=0;assert(ar_step(AW_AUTOREST_DUE,&v,&act)==AW_AUTOREST_DUE && act==AW_AUTOREST_NONE);
    v.ready=1;s=ar_step(AW_AUTOREST_DUE,&v,&act);assert(s==AW_AUTOREST_DUE && act==AW_AUTOREST_ASK);
    /* resting: nothing while the rest runs; then, the game's keys back (a level-up box closed), HEALED only by the live
     * health at its maximum; short (a cut, a wake) and still hurt: again, at most 3 */
    v.keys=1;v.health_now=60;v.health_at_ask=60;v.injured=1;
    v.resting=1;v.tries=1;assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_RESTING && act==AW_AUTOREST_NONE);
    v.fighting=1;assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_RESTING);   /* the rest's hours are its own */
    v.fighting=0;v.resting=0;v.full=1;v.health_now=100;v.injured=0;
    assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_HEALED);
    v.full=0;v.health_now=80;v.injured=1;
    assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_DUE && act==AW_AUTOREST_AGAIN);
    v.tries=AW_AUTOREST_TRIES;assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_GIVE_UP);
    /* round 2 (the review of ec750c5199): every hour passed is no proof of healing. A modified Endurance of 0, 60 of
     * 100 health, magicka full: its one hour passes whole and restores no health: NO_PROGRESS (no rest again), never
     * HEALED; fails on ec750c5199, where all the hours passed read HEALED */
    v.tries=1;v.full=1;v.health_now=60;v.health_at_ask=60;v.injured=1;
    assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_NO_PROGRESS);
    assert(AW_AutorestEnd(AW_AUTOREST_END_OPEN,act)==AW_AUTOREST_END_BLOCKED);
    v.tries=AW_AUTOREST_TRIES;   /* the last try too: no progress, not merely spent */
    assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_NO_PROGRESS);
    /* all its hours, some health back, still below the maximum (a level-up's new maximum): asked again */
    v.tries=1;v.health_now=100;v.health_at_ask=60;v.injured=1;
    assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_DUE && act==AW_AUTOREST_AGAIN);
    /* the level-up box after a full rest (no keys): judged once it closes, with its new maximum in */
    v.keys=0;v.injured=0;assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_RESTING && act==AW_AUTOREST_NONE);
    v.keys=1;v.injured=1;assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_DUE && act==AW_AUTOREST_AGAIN);
    v.injured=0;assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_HEALED);
    /* idle after a recovery that could not heal him: healed by his own means (a potion, a spell, a bed) */
    v.end=AW_AUTOREST_END_BLOCKED;v.injured=1;
    assert(ar_step(AW_AUTOREST_IDLE,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_NONE);
    v.injured=0;assert(ar_step(AW_AUTOREST_IDLE,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_RECOVERED);
    assert(AW_AutorestEnd(AW_AUTOREST_END_BLOCKED,act)==AW_AUTOREST_END_HEALED);
    v.end=AW_AUTOREST_END_HEALED;assert(ar_step(AW_AUTOREST_IDLE,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_NONE);
    v.end=AW_AUTOREST_END_NONE;v.health_now=60;v.health_at_ask=60;v.injured=1;v.full=0;v.keys=1;
    /* a short rest cut by a creature of the wilderness: that fight first, then the rest again */
    v.tries=1;v.fighting=1;assert(ar_step(AW_AUTOREST_RESTING,&v,&act)==AW_AUTOREST_FIGHT && act==AW_AUTOREST_FOUGHT);
    /* enemies near (the window's refusal): waiting, asked again once none is near, given up after the wait */
    v.fighting=0;v.near=1;v.waited=10;
    assert(ar_step(AW_AUTOREST_WAITING,&v,&act)==AW_AUTOREST_WAITING && act==AW_AUTOREST_NONE);
    v.near=0;assert(ar_step(AW_AUTOREST_WAITING,&v,&act)==AW_AUTOREST_WAITING && act==AW_AUTOREST_ASK);
    v.near=1;v.waited=AW_AUTOREST_WAIT+1;
    assert(ar_step(AW_AUTOREST_WAITING,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_GIVE_UP);
    v.waited=10;v.fighting=1;assert(ar_step(AW_AUTOREST_WAITING,&v,&act)==AW_AUTOREST_FIGHT && act==AW_AUTOREST_FOUGHT);
    /* the player dead: no rest, from any state but idle */
    v.dead=1;assert(ar_step(AW_AUTOREST_DUE,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_DIED);
    assert(ar_step(AW_AUTOREST_IDLE,&v,&act)==AW_AUTOREST_IDLE && act==AW_AUTOREST_NONE);
    assert(!strcmp(AW_AutorestStateWord(AW_AUTOREST_WAITING),"waiting for the enemies near to go"));
    assert(!strcmp(AW_AutorestStateWord(AW_AUTOREST_IDLE),"idle") && !strcmp(AW_AutorestStateWord(99),"idle"));
    /* round 2: how the recovery ended, kept apart from its number. What the rest asked gave: started and enemies near
     * (asked again once none is near) open; nothing to heal healed; only Wait offered and every other refusal blocked */
    {int end=-1;
     assert(AW_AutorestAsked(AW_REST_HEALED_STARTED,&end)==AW_AUTOREST_RESTING && end==AW_AUTOREST_END_OPEN);
     end=-1;assert(AW_AutorestAsked(AW_REST_HEALED_ENEMIES,&end)==AW_AUTOREST_WAITING && end==AW_AUTOREST_END_OPEN);
     end=-1;assert(AW_AutorestAsked(AW_REST_HEALED_FULL,&end)==AW_AUTOREST_IDLE && end==AW_AUTOREST_END_HEALED);
     end=-1;assert(AW_AutorestAsked(AW_REST_HEALED_WAIT_ONLY,&end)==AW_AUTOREST_IDLE && end==AW_AUTOREST_END_BLOCKED);
     end=-1;assert(AW_AutorestAsked(AW_REST_HEALED_REFUSED,&end)==AW_AUTOREST_IDLE && end==AW_AUTOREST_END_BLOCKED);
     end=-1;assert(AW_AutorestAsked(-99,&end)==AW_AUTOREST_IDLE && end==AW_AUTOREST_END_BLOCKED);}
    /* the end after each act: a fight opens a new one; healed and recovered heal; given up, no progress, died block */
    assert(AW_AutorestEnd(AW_AUTOREST_END_BLOCKED,AW_AUTOREST_FOUGHT)==AW_AUTOREST_END_OPEN);
    assert(AW_AutorestEnd(AW_AUTOREST_END_OPEN,AW_AUTOREST_HEALED)==AW_AUTOREST_END_HEALED);
    assert(AW_AutorestEnd(AW_AUTOREST_END_OPEN,AW_AUTOREST_GIVE_UP)==AW_AUTOREST_END_BLOCKED);
    assert(AW_AutorestEnd(AW_AUTOREST_END_OPEN,AW_AUTOREST_DIED)==AW_AUTOREST_END_BLOCKED);
    {static const int keep[]={AW_AUTOREST_NONE,AW_AUTOREST_OVER,AW_AUTOREST_ASK,AW_AUTOREST_AGAIN};int i,e;
     for(i=0;i<4;i++)for(e=AW_AUTOREST_END_NONE;e<=AW_AUTOREST_END_BLOCKED;e++)assert(AW_AutorestEnd(e,keep[i])==e);}
    /* the recovery as a walk reads it: off none; a fight on; anything but idle under way; idle: how it ended */
    assert(AW_AutorestOutcome(0,AW_AUTOREST_RESTING,0,AW_AUTOREST_END_BLOCKED)==AW_AUTOREST_RECOVERY_NONE);
    assert(AW_AutorestOutcome(1,AW_AUTOREST_FIGHT,1,AW_AUTOREST_END_OPEN)==AW_AUTOREST_RECOVERY_FIGHTING);
    assert(AW_AutorestOutcome(1,AW_AUTOREST_FIGHT,0,AW_AUTOREST_END_OPEN)==AW_AUTOREST_RECOVERY_PENDING);   /* settling */
    assert(AW_AutorestOutcome(1,AW_AUTOREST_DUE,0,AW_AUTOREST_END_OPEN)==AW_AUTOREST_RECOVERY_PENDING);
    assert(AW_AutorestOutcome(1,AW_AUTOREST_RESTING,0,AW_AUTOREST_END_OPEN)==AW_AUTOREST_RECOVERY_PENDING);
    assert(AW_AutorestOutcome(1,AW_AUTOREST_WAITING,0,AW_AUTOREST_END_OPEN)==AW_AUTOREST_RECOVERY_PENDING);
    assert(AW_AutorestOutcome(1,AW_AUTOREST_IDLE,0,AW_AUTOREST_END_HEALED)==AW_AUTOREST_RECOVERY_HEALED);
    assert(AW_AutorestOutcome(1,AW_AUTOREST_IDLE,0,AW_AUTOREST_END_BLOCKED)==AW_AUTOREST_RECOVERY_BLOCKED);
    assert(AW_AutorestOutcome(1,AW_AUTOREST_IDLE,0,AW_AUTOREST_END_NONE)==AW_AUTOREST_RECOVERY_NONE);
    assert(!strcmp(AW_AutorestRecoveryWord(AW_AUTOREST_RECOVERY_BLOCKED),"blocked"));
    assert(!strcmp(AW_AutorestRecoveryWord(AW_AUTOREST_RECOVERY_PENDING),"under way"));
    assert(!strcmp(AW_AutorestRecoveryWord(-1),"none"));
    printf("aga_fight_test: dbg autorest: on / off / status; the fight, its end, the rest asked, again, waited, given up; "
           "healed by the live health (no progress at Endurance 0); the recovery's end apart from its number\n");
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
    /* LOOT-STACK-TAKEN-ONE-BY-ONE-76: count N ITEM takes N through the count box, a plain ITEM its stack (Q) */
    assert(args(AW_FIGHT_CMD_LOOT,"12345 count 7 gold_001 misc_quill",&a,why)==1 && a.reference==12345 &&
           a.loot==AW_FIGHT_LOOT_NAMED && a.items==2 && !strcmp(a.item[0],"gold_001") && a.count[0]==7 &&
           !strcmp(a.item[1],"misc_quill") && a.count[1]==0 && !a.dispose);
    assert(!args(AW_FIGHT_CMD_LOOT,"mudcrab count 0 gold_001",&a,why) && strstr(why,"1 to 999999"));
    assert(!args(AW_FIGHT_CMD_LOOT,"mudcrab count 1000000 gold_001",&a,why));
    assert(!args(AW_FIGHT_CMD_LOOT,"mudcrab count 3",&a,why) && strstr(why,"item id"));
    assert(!args(AW_FIGHT_CMD_LOOT,"mudcrab count 3 dispose",&a,why) && strstr(why,"needs an item id"));
    /* CORPSE-DISPOSE-MISSING-65: dispose, alone (its own Take All) or after named items, once */
    assert(args(AW_FIGHT_CMD_LOOT,"mudcrab dispose",&a,why)==1 && a.dispose && a.loot==AW_FIGHT_LOOT_ALL && !a.items);
    assert(args(AW_FIGHT_CMD_LOOT,"mudcrab count 1 gold_001 dispose",&a,why)==1 && a.dispose && a.items==1 &&
           a.count[0]==1);
    assert(!args(AW_FIGHT_CMD_LOOT,"mudcrab dispose dispose",&a,why) && strstr(why,"once"));
    assert(!args(AW_FIGHT_CMD_ATTACK,"mudcrab dispose",&a,why));   /* npcloot's word only */
    assert(AW_FightEndOk(AW_FIGHT_DISPOSED) && !AW_FightEndOk(AW_FIGHT_DISPOSE_REFUSED));
    assert(!strcmp(AW_FightEndWords(AW_FIGHT_DISPOSED),"looted and its body disposed of"));
    assert(!strncmp(AW_FightEndWords(AW_FIGHT_DISPOSE_REFUSED),"its body must stay",18));
    assert(strcmp(AW_FightEndWords(AW_FIGHT_ENDS-1),"unknown"));   /* every end has its words */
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
/* DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78: the edge rule. CLOSED: a bit for each way with no floor, by the presses */
enum {E_F=1,E_B=2,E_L=4,E_R=8,E_FL=16,E_FR=32,E_BL=64,E_BR=128};
static int closed_ways(void *context,int f,int s){
    int way=f>0?(s<0?E_FL:s>0?E_FR:E_F):f<0?(s<0?E_BL:s>0?E_BR:E_B):s<0?E_L:E_R;
    return (*(int *)context&way)!=0;
}
static void keep(int f,int s,int phase,int closed,int want_f,int want_s,int want_phase,int want){
    aw_fight_move_t m;
    memset(&m,0,sizeof(m));m.forward=(signed char)f;m.side=(signed char)s;m.phase=(unsigned char)phase;m.attack=1;m.block=1;
    assert(AW_FightKeepOff(&m,closed_ways,&closed)==want);
    assert(m.forward==want_f && m.side==want_s && m.phase==want_phase && m.attack && m.block);   /* the buttons as they were */
}
/* a fighter walks at a foe on the floor under his landing (the floor ends at 100; the foe is at 300), by the engine's own
 * ground movement (sv_user.c: friction 4, stop speed 100, twice the friction over a drop; accelerate 10), frames of DT, a
 * press felt in the next frame. RULE 0: the fight up to v0.0.78, 1: the edge rule. Returns 1 when he leaves the floor */
static float ledge_x,ledge_look;
static int ledge_edge(void *context,int f,int s){
    (void)context;(void)s;
    return ledge_x+(float)f*ledge_look-7.32f>100 || ledge_x+(float)f*ledge_look*.5f-7.32f>100;
}
static int ledge(int rule,float top,float dt,float *stood){
    float x=0,vel=0,t=0;int held=0;
    for(;t<20;t+=dt){
        float fr=x+7.32f>100?8.0f:4.0f,drop=dt*(vel<100?100:vel)*fr;aw_fight_view_t v;aw_fight_move_t m;
        vel=vel>drop?vel-drop:0;
        if(held && vel<top){float a=10*dt*top;vel+=a<top-vel?a:top-vel;}
        x+=vel*dt;
        if(x-7.32f>100)return 1;
        memset(&v,0,sizeof(v));v.gap=300-x;v.reach=40;v.hands=2;v.hands_up=1;v.since_swing=100;
        AW_FightDecide(&v,&m);
        ledge_x=x;ledge_look=AW_FightEdgeLook(vel,dt);
        if(rule)AW_FightKeepOff(&m,ledge_edge,NULL);
        held=m.forward>0;
    }
    *stood=x;
    return 0;
}
static void edges(void){
    static const float tops[4]={45,60,100,160},dts[4]={.02f,.05f,.1f,.013f};int i,k;float x;
    /* the places of a look: the frame's own step (90 a second at 60 frames: 1.5) beside the even ones (17.125/8 and on),
     * never in place of one of them: a strip 2 to 3 ahead is seen as early as before */
    assert(fabs(AW_FightEdgePlace(17.125f,1.5f,0,8)-1.5f)<.001f && fabs(AW_FightEdgePlace(17.125f,1.5f,1,8)-2.140625f)<.001f);
    assert(fabs(AW_FightEdgePlace(25,1.5f,0,8)-1.5f)<.001f && fabs(AW_FightEdgePlace(25,1.5f,1,8)-3.125f)<.001f);
    assert(fabs(AW_FightEdgePlace(10,0,0,5)-1)<.001f && fabs(AW_FightEdgePlace(10,0,1,5)-2)<.001f);
    assert(AW_FightEdgePlace(23,4.5f,0,8)==0 && fabs(AW_FightEdgePlace(23,4.5f,1,8)-2.875f)<.001f);   /* place 1 is nearer */
    assert(fabs(AW_FightEdgePlace(17.125f,1.5f,8,8)-17.125f)<.001f && fabs(AW_FightEdgePlace(10,20,5,5)-10)<.001f);
    keep(1,0,AW_FIGHT_PHASE_APPROACH,0,1,0,AW_FIGHT_PHASE_APPROACH,0);              /* floor there: as decided */
    keep(0,0,AW_FIGHT_PHASE_WAIT,255,0,0,AW_FIGHT_PHASE_WAIT,0);                    /* nothing pressed: nothing asked */
    keep(1,0,AW_FIGHT_PHASE_APPROACH,E_F,0,0,AW_FIGHT_PHASE_EDGE,AW_FIGHT_KEPT_FORWARD);
    keep(1,1,AW_FIGHT_PHASE_UNSTICK,E_FR,1,0,AW_FIGHT_PHASE_UNSTICK,AW_FIGHT_KEPT_SIDE);        /* the walk in goes on */
    /* stuck because the edge holds him: no step aside along it (the hall's ramp), whether it is open or not */
    keep(1,-1,AW_FIGHT_PHASE_UNSTICK,E_FL|E_F,0,0,AW_FIGHT_PHASE_EDGE,AW_FIGHT_KEPT_FORWARD|AW_FIGHT_KEPT_SIDE);
    keep(1,1,AW_FIGHT_PHASE_UNSTICK,E_F,0,0,AW_FIGHT_PHASE_EDGE,AW_FIGHT_KEPT_FORWARD|AW_FIGHT_KEPT_SIDE);
    keep(1,1,AW_FIGHT_PHASE_UNSTICK,E_L|E_R|E_B,1,1,AW_FIGHT_PHASE_UNSTICK,0);              /* stuck on something else */
    keep(1,-1,AW_FIGHT_PHASE_ROUND,E_FL|E_F,0,-1,AW_FIGHT_PHASE_ROUND,AW_FIGHT_KEPT_FORWARD);   /* round him, along the edge */
    keep(1,1,AW_FIGHT_PHASE_UNSTICK,E_FR|E_F|E_R,0,0,AW_FIGHT_PHASE_EDGE,AW_FIGHT_KEPT_FORWARD|AW_FIGHT_KEPT_SIDE);
    keep(-1,0,AW_FIGHT_PHASE_BACK,E_B,0,0,AW_FIGHT_PHASE_BACK,AW_FIGHT_KEPT_FORWARD);           /* the step back too */
    keep(0,1,AW_FIGHT_PHASE_STRIKE,E_R,0,0,AW_FIGHT_PHASE_STRIKE,AW_FIGHT_KEPT_SIDE);  /* the slash struck standing */
    keep(0,-1,AW_FIGHT_PHASE_ROUND,E_L,0,0,AW_FIGHT_PHASE_ROUND,AW_FIGHT_KEPT_SIDE);
    assert(strstr(AW_FightPhaseWord(AW_FIGHT_PHASE_EDGE),"at the edge"));
    assert(near(AW_FightEdgeLook(0,.05f),AW_FIGHT_EDGE_NEAR) && near(AW_FightEdgeLook(900,.1f),AW_FIGHT_EDGE_FAR));
    assert(AW_FightEdgeLook(100,.1f)>AW_FightEdgeLook(100,.02f) && AW_FightEdgeLook(100,.02f)>AW_FightEdgeLook(40,.02f));
    for(i=0;i<4;i++)for(k=0;k<4;k++){
        x=-1;
        assert(ledge(0,tops[i],dts[k],&x)==1);                        /* the fault: off the landing */
        assert(ledge(1,tops[i],dts[k],&x)==0 && x>50 && x-7.32f<=100);   /* he stands on it, near its edge */
    }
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
    /* FIGHT-WALKS-AT-ARCHER-79: a foe with a blade is walked at; one that acts from afar is run at, straight only, and the
     * last AW_FIGHT_RUN_STOP before the reach are walked; the run goes on while the weapon comes up */
    assert(!m.run);
    v.from_afar=1;AW_FightDecide(&v,&m);assert(m.run && m.forward==1 && !m.side && m.phase==AW_FIGHT_PHASE_APPROACH);
    v.gap=v.reach+AW_FIGHT_RUN_STOP;AW_FightDecide(&v,&m);assert(!m.run && m.forward==1);
    v.gap=v.reach+AW_FIGHT_RUN_STOP+1;AW_FightDecide(&v,&m);assert(m.run && m.forward==1);
    v.gap=200;v.hands=1;AW_FightDecide(&v,&m);assert(m.run && m.forward==1 && m.phase==AW_FIGHT_PHASE_READY);v.hands=2;
    v.stalled=2.5f;AW_FightDecide(&v,&m);assert(!m.run && m.side);v.stalled=0;
    v.yaw_error=-90;AW_FightDecide(&v,&m);assert(!m.run && !m.forward);v.yaw_error=0;
    v.down=1;AW_FightDecide(&v,&m);assert(!m.run && !m.forward);v.down=0;
    v.gap=10;AW_FightDecide(&v,&m);assert(!m.run);v.gap=200;v.from_afar=0;
    v.stalled=2.5f;AW_FightDecide(&v,&m);                              /* stuck: a sidestep, then the other way */
    assert(m.forward==1 && m.side==1 && m.phase==AW_FIGHT_PHASE_UNSTICK);
    v.stalled=4.5f;AW_FightDecide(&v,&m);assert(m.side==-1);
    base(&v);v.hands=0;v.hands_up=0;v.gap=200;AW_FightDecide(&v,&m);   /* walking while the weapon comes up */
    assert(m.forward==1 && m.ready);
    base(&v);v.enemy_winding=1;v.shield=1;AW_FightDecide(&v,&m);       /* its blow coming, a shield: Block */
    assert(m.block && !m.attack && m.phase==AW_FIGHT_PHASE_BLOCK);
    v.from_afar=1;AW_FightDecide(&v,&m);assert(!m.block && m.attack);  /* a bow drawn, a spell: never blocked, so struck */
    v.from_afar=0;v.shield=0;AW_FightDecide(&v,&m);assert(!m.block && m.attack);     /* no shield: no Block */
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
    /* FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79: while the swing waits for a clear line the phase names who holds it, whatever
     * the crosshair is on (the v0.0.79-dev2 run said "the crosshair is not on it" with the crosshair on it) */
    assert(starts(out,"dbg fightallhostiles: trace 1.0 s: aiming (the crosshair is not on it); gap "));
    t.by=5;t.by_name="Felvos Droryn";AW_FightTraceLine(out,sizeof(out),"fightallhostiles",1,AW_FIGHT_PHASE_AIM,&v,&t);
    assert(starts(out,"dbg fightallhostiles: trace 1.0 s: aiming (Felvos Droryn, entity 5, holds the swing); gap ") &&
           strstr(out,"crosshair on it (entity 6); "));
    AW_FightTraceLine(out,sizeof(out),"fightallhostiles",1,AW_FIGHT_PHASE_ROUND,&v,&t);
    assert(strstr(out,": walking round it (Felvos Droryn, entity 5, holds the swing); gap "));
    AW_FightTraceLine(out,sizeof(out),"fightallhostiles",1,AW_FIGHT_PHASE_APPROACH,&v,&t);
    assert(strstr(out,": approaching; gap "));
    assert(!strcmp(AW_FightPhaseText(out,sizeof(out),AW_FIGHT_PHASE_ROUND,-1,NULL),"walking round it (the blow finds no one)"));
    assert(!strcmp(AW_FightPhaseText(out,sizeof(out),AW_FIGHT_PHASE_AIM,7,NULL),"aiming (an actor, entity 7, holds the swing)"));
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
    /* ARENA-LOADOUT-WEAPON-LOST-78: with a practice loadout in the hand no view of any request takes off or puts on
     * anything of his own: the fists are refused by name, a kept weapon stays, the keys work as before */
    {int want,state,goal,magic,weapon,kept,r,own;
     for(want=AW_STANCE_NONE;want<=AW_STANCE_MAGIC;want++)for(state=0;state<=4;state++)for(goal=0;goal<2;goal++)
     for(magic=0;magic<2;magic++)for(weapon=0;weapon<2;weapon++)for(kept=0;kept<2;kept++){
         stance_view(&s,want,state,goal,magic,weapon);s.kept=kept;own=AW_StanceStep(&s,why,160);
         s.loadout=1;r=AW_StanceStep(&s,why,160);
         assert(r!=AW_STANCE_TAKE_OFF && r!=AW_STANCE_PUT_ON);
         if(want==AW_STANCE_FISTS && weapon)assert(r==AW_STANCE_FAILED && strstr(why,"nothing was taken off"));
         else if(own!=AW_STANCE_PUT_ON)assert(r==own);
     }}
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
    /* FIGHTALL-ALLY-IN-LINE-STALL-74: gone off past the reach: a new stretch, the total kept (3 s, and the 1 s to this frame) */
    at[0]=40;assert(AW_FightLineStep(&l,14,0,0,0,at,32)==0 && !l.on);
    assert(near(AW_FightLineStep(&l,15,1,1,-1,at,32),4) && l.way==-1);        /* the walk not begun: the new way */
    assert(AW_FightLineStep(&l,16,1,0,0,at,32)==0 && !l.on);                   /* read clear: no longer blocked */
    assert(near(AW_FightLineStep(&l,20,1,1,1,at,32),5) && l.way==1);           /* blocked again: the total goes on */
    assert(near(AW_FightLineStep(&l,21,1,1,1,at,32),6));
    AW_FightLineHurt(&l);                                                      /* the target hurt: all afresh */
    assert(!l.on && l.held==0 && !l.round && !l.turns);
    assert(near(AW_FightLineStep(&l,22,1,1,-1,at,32),.001f) && l.way==-1);
    /* the walk round once begun keeps its way and its tries into a new stretch, and takes its bearing afresh there */
    {float f[2]={30,0},t[2]={0,0};
     memset(&l,0,sizeof(l));
     AW_FightLineStep(&l,0,1,1,1,t,32);
     assert(AW_FightArcStep(&l,f,t,.1f,1)==1 && l.round==1);
     l.way=-1;l.turns=2;l.played=5;
     assert(AW_FightLineStep(&l,1,1,0,0,t,32)==0);                            /* clear for a frame */
     f[0]=0;f[1]=30;                                                           /* he moved a quarter round meanwhile */
     assert(near(AW_FightLineStep(&l,2,1,1,1,t,32),1) && l.way==-1 && l.round==2 && l.turns==2);
     assert(AW_FightArcStep(&l,f,t,.1f,1)==-1 && l.round==1 && near(l.bearing,90) && l.walked==0 && l.turns==2 &&
            near(l.played,5));}
    /* the way from what holds the line: facing +x, an actor at -y (on the right) is stepped from to the left */
    {float from[3]={0,0,0},to[3]={40,0,0},right[3]={20,-6,0},left[3]={20,6,0};
     assert(AW_FightLineAway(from,to,right)==-1 && AW_FightLineAway(from,to,left)==1 && AW_FightLineAway(from,to,NULL)==0);}
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74: the line's verdict. Clear only when both the crosshair's pick and the blow's rule hold the
 * target; an enemy of the player held by either, the other on it or on the target, is fought; an ally or a bystander,
 * the world or no one held by either is blocked, as before (FIGHTALL-SWINGS-THROUGH-ALLY-74: an ally is never struck) */
static void verdict(void){
    enum {N=AW_FIGHT_HOLDS_NONE,T=AW_FIGHT_HOLDS_TARGET,F=AW_FIGHT_HOLDS_FOE,O=AW_FIGHT_HOLDS_OTHER};
    assert(AW_FightLineVerdict(T,T)==AW_FIGHT_LINE_CLEAR);
    assert(AW_FightLineVerdict(T,F)==AW_FIGHT_LINE_FOE);      /* the crosshair on the target, the blow takes an enemy */
    assert(AW_FightLineVerdict(F,F)==AW_FIGHT_LINE_FOE);
    assert(AW_FightLineVerdict(F,T)==AW_FIGHT_LINE_FOE);      /* an enemy in the crosshair, nearer: fought first */
    assert(AW_FightLineVerdict(T,O)==AW_FIGHT_LINE_BLOCKED);  /* the ally: never struck */
    assert(AW_FightLineVerdict(O,T)==AW_FIGHT_LINE_BLOCKED);
    assert(AW_FightLineVerdict(O,F)==AW_FIGHT_LINE_BLOCKED);  /* the ally in the crosshair: no swing past her */
    assert(AW_FightLineVerdict(F,O)==AW_FIGHT_LINE_BLOCKED);
    assert(AW_FightLineVerdict(T,N)==AW_FIGHT_LINE_BLOCKED);  /* the blow finds no one */
    assert(AW_FightLineVerdict(N,T)==AW_FIGHT_LINE_BLOCKED);  /* the crosshair on the world */
    assert(AW_FightLineVerdict(N,F)==AW_FIGHT_LINE_BLOCKED && AW_FightLineVerdict(N,N)==AW_FIGHT_LINE_BLOCKED);
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74, the v0.0.75-dev2 image (Vivec, Black Shalk Cornerclub, map vqi005; the check
 * mechanics/tooling/fightall_ally_in_line, the fighter at local 127 -66 0, facing W 286, tilt 11): dbg fightallhostiles
 * took Urven Davor; Ethys Savil, then Favel Gobor, both fighting the player, stood pressed against him in the line
 * (the blow's gap -7) and the fight walked round them for 300 s, never striking. Here the frames of the trace (0.5 s of
 * real time, 0.1 s of play): an enemy of the player presses into the fighter and holds the blow's line to the target
 * every frame, the crosshair on the target. With the rule up to v0.0.75-dev2 (OLD: any actor but the target blocks)
 * no blow is struck in 60 s and the fighter walks round; with the verdict the enemy in the line becomes the target at
 * once (fightallhostiles' switch, aw_fight.c foe_first) and is struck within FOE_BOUND s, never a walk round. */
#define FOE_BOUND 2.0f
static int old_verdict(int pick,int blow){
    return pick==AW_FIGHT_HOLDS_TARGET && blow==AW_FIGHT_HOLDS_TARGET?AW_FIGHT_LINE_CLEAR:AW_FIGHT_LINE_BLOCKED;
}
static float foe_fight(int old,int *rounds,int *switched){
    aw_fight_line_t l;aw_fight_view_t v;aw_fight_move_t m;float spot[2]={40,0},struck=-1;
    int i,target_is_foe=0,attack=0,hands=2;double swing=-1;
    memset(&l,0,sizeof(l));*rounds=*switched=0;
    for(i=0;i<120 && struck<0;i++){
        double now=i*.5;float off;int pick,blow,line;
        /* the enemy pressed against him in the line (the blow's gap -7), the crosshair on the target behind it */
        pick=AW_FIGHT_HOLDS_TARGET;
        blow=target_is_foe?AW_FIGHT_HOLDS_TARGET:AW_FIGHT_HOLDS_FOE;
        line=old?old_verdict(pick,blow):AW_FightLineVerdict(pick,blow);
        if(line==AW_FIGHT_LINE_FOE){                         /* fightallhostiles: the enemy in the line is the target */
            assert(!target_is_foe);
            target_is_foe=1;(*switched)++;memset(&l,0,sizeof(l));continue;
        }
        off=AW_FightLineStep(&l,now,1,line==AW_FIGHT_LINE_BLOCKED,1,spot,32);
        if(off>=AW_FIGHT_STALL && !AW_FightArcStep(&l,spot,spot,.1f,0))break;
        if(off>AW_FIGHT_OFF_TARGET)break;
        if(swing>=0 && now-swing>=.6){if(target_is_foe)struck=(float)now;swing=-1;hands=2;}
        base(&v);v.reach=32;v.gap=target_is_foe?-7:16;v.off_target=off;v.line_way=l.way;v.hands=hands;v.attack_held=attack;
        AW_FightDecide(&v,&m);
        if(m.phase==AW_FIGHT_PHASE_ROUND)(*rounds)++;
        if(m.attack && m.phase==AW_FIGHT_PHASE_STRIKE && swing<0 && !attack){
            assert(line==AW_FIGHT_LINE_CLEAR);             /* a swing only on a clear line */
            swing=now;hands=3;
        }
        attack=m.attack;
    }
    return struck;
}
static void foe_in_line(void){
    int rounds,switched;float at;
    at=foe_fight(1,&rounds,&switched);
    printf("aga_fight_test: an enemy in the line, the rule up to v0.0.75-dev2: %s, %d frames walking round\n",
           at<0?"no blow struck in 60 s":"struck",rounds);
    assert(at<0 && rounds>0 && !switched);
    at=foe_fight(0,&rounds,&switched);
    printf("aga_fight_test: an enemy in the line, the verdict: the enemy taken on and struck after %.1f s\n",at);
    assert(at>=0 && at<=FOE_BOUND && !rounds && switched==1);
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74, the same run's last 45 s (the fighter at local 127 -66 0, facing W 286, tilt 11): an ally in
 * the line to the target, the walk round it getting nowhere either way (the gap 22.7 in every trace second, a wall and
 * a table either side), the line read clear for a frame now and then (the drawn frames sway in and out of it; a swing
 * starts there and misses) and the target stepping about. Up to v0.0.75-dev2 each clear frame and each step of the
 * target past the reach set the line's clock and the walk's tries back to nothing: the run stood until its 300 s limit.
 * Here frames of 0.5 s of real time (0.1 s of play): the line clear every CLEAR_EVERY-th frame, the target 40 units
 * along every 8 s, the fighter's steps taking him nowhere, the target never hurt. The end (the walk's tries used, said
 * with the blocked line's message) comes within FLICKER_BOUND s of real time; never a swing on a blocked frame. */
#define CLEAR_EVERY 6
#define FLICKER_BOUND 30.0f
static float flicker_fight(int hurt_every,int *swings){
    aw_fight_line_t l;aw_fight_view_t v;aw_fight_move_t m;float spot[2]={40,0},fighter[2]={70,0},ended=-1;
    int i,held=0;
    memset(&l,0,sizeof(l));*swings=0;
    for(i=0;i<600;i++){
        double now=i*.5;float off;int clear=i%CLEAR_EVERY==CLEAR_EVERY-1;
        if(i && i%16==0)spot[0]+=40;                         /* the target steps about, past the reach */
        fighter[0]=spot[0]+30;fighter[1]=0;                  /* nowhere round it, whichever way he steps */
        if(hurt_every && i && i%hurt_every==0)AW_FightLineHurt(&l);   /* a blow lands on it */
        off=AW_FightLineStep(&l,now,1,!clear,-1,spot,32);
        if(off>=AW_FIGHT_STALL && !AW_FightArcStep(&l,fighter,spot,.1f,held)){ended=(float)now;break;}
        if(off>AW_FIGHT_OFF_TARGET){ended=(float)now;break;}
        base(&v);v.reach=32;v.gap=22.7f;v.off_target=off;v.line_way=l.way;
        AW_FightDecide(&v,&m);
        if(m.attack){assert(clear);(*swings)++;}           /* a swing only on a clear frame */
        held=m.side!=0;
    }
    return ended;
}
static void line_flicker(void){
    int swings;float at;
    at=flicker_fight(0,&swings);
    printf("aga_fight_test: a flickering line, both ways closed: the end after %.1f s, %d swings on clear frames\n",at,
           swings);
    assert(at>AW_FIGHT_STALL && at<=FLICKER_BOUND && swings>0);
    /* a fight that gets on (the target hurt every 4 s) is never ended by the line, whatever its flicker */
    at=flicker_fight(8,&swings);
    assert(at<0);
}
/* The player knocked down in a fight. On the v0.0.75-dev2 image (Ilunibi, Marowak's Spine, map rif29f92c26d, local
 * -420 757 58, facing NE 027, tilt -4) two Dreamers and an Ash Slave fought the player together; 31 of the 64 blows
 * that hit him knocked him down. While he lay down the fight went on pressing the attack button (the hands cannot
 * swing then), counted 36 presses without a swing in 2 s and gave the foe up, "the attack button gave no swing ...
 * the player is knocked down or paralysed", three rounds in a row. Here frames of 0.05 s, the target in reach and
 * turned to; the player knocked down from 1 s to 3.5 s and from 5 s to 7.5 s (a knockdown lasts some seconds); a swing
 * takes 0.6 s and can start only while he is up. The presses are counted as aw_fight.c counts them (a press toward a
 * swing in the strike phase, the button not held the frame before; set back by a swing, and while he is down). With
 * DOWN not told to the decide (the rule up to v0.0.75-dev2) the foe is given up within 3 s of the first knockdown;
 * with it the decide waits with nothing held and the fight swings again once he is up, never given up. The same glue
 * serves dbg npcattack: on the same image it gave Dagoth Gares up after 9.0 s (Ilunibi, Soul's Rattle, map
 * ria8bd10187b, local 1022 836 3057, facing NE 032, tilt -28), the player knocked down at 6.1 s and again at 8 s.
 * A paralysis that lasts (down from 1 s to 100 s here) still ends the run, after AW_FIGHT_DOWN_LIMIT of it, as
 * AW_FIGHT_HELD_DOWN with its own line; never as "no swing", and never at the 300 s limit. */
typedef struct {float end_at,first_up_swing[2];int end,swings,held_down;} knock_run_t;
static int knocked(double now,int lasting){
    if(lasting)return now>=1 && now<100;
    return (now>=1 && now<3.5) || (now>=5 && now<7.5);
}
static knock_run_t knock_fight(int told,int lasting){
    aw_fight_view_t v;aw_fight_move_t m;double from=0,swing=-1,down_from=0;int i,unanswered=0,attack=0,hands=2;
    knock_run_t r;memset(&r,0,sizeof(r));r.end_at=r.first_up_swing[0]=r.first_up_swing[1]=-1;r.end=AW_FIGHT_GOING;
    for(i=0;i<1000;i++){                                      /* 50 s */
        double now=i*.05;int down=knocked(now,lasting);
        if(swing>=0 && now-swing>=.6){swing=-1;hands=2;}
        if(down && hands==3){swing=-1;hands=2;}               /* a knockdown ends a swing */
        base(&v);v.reach=32;v.gap=15;v.hands=hands;v.attack_held=attack;v.swings=r.swings;v.down=told && down;
        if(!v.down)down_from=0;                               /* as aw_fight.c fight_step */
        else{
            unanswered=0;
            if(!down_from)down_from=now;
            if(AW_FightDownTooLong((float)(now-down_from))){r.end=AW_FIGHT_HELD_DOWN;r.end_at=(float)now;return r;}
        }
        AW_FightDecide(&v,&m);
        if(down && (m.attack || m.forward || m.side || m.block || m.ready))r.held_down++;
        if(m.attack && m.phase==AW_FIGHT_PHASE_STRIKE && !attack){
            if(!down){                                        /* up: the press starts a swing */
                int k=now>=7.5?1:now>=3.5?0:-1;
                if(k>=0 && r.first_up_swing[k]<0)r.first_up_swing[k]=(float)now;
                swing=now;hands=3;r.swings++;unanswered=0;
            }else{if(!unanswered)from=now;unanswered++;}      /* down: no swing from it */
        }
        if(unanswered && AW_FightNoSwing(unanswered,(float)(now-from))){r.end=AW_FIGHT_NO_SWING;r.end_at=(float)now;return r;}
        attack=m.attack;
    }
    return r;
}
static void knocked_down(void){
    knock_run_t r;aw_fight_view_t v;aw_fight_move_t m;
    base(&v);v.down=1;v.hands=3;v.attack_held=1;v.gap=15;
    AW_FightDecide(&v,&m);                                    /* down mid-swing: the button let go, nothing held */
    assert(m.phase==AW_FIGHT_PHASE_DOWN && !m.attack && !m.forward && !m.side && !m.block && !m.ready);
    assert(!strcmp(AW_FightPhaseWord(AW_FIGHT_PHASE_DOWN),"knocked down (waiting to get up)"));
    assert(!strcmp(AW_FightEndWords(AW_FIGHT_HELD_DOWN),"the player stayed knocked down or paralysed (the reason line above)"));
    assert(!AW_FightEndOk(AW_FIGHT_HELD_DOWN) && !AW_FightDownTooLong(AW_FIGHT_DOWN_LIMIT-.01f) &&
           AW_FightDownTooLong(AW_FIGHT_DOWN_LIMIT));
    r=knock_fight(0,0);
    printf("aga_fight_test: knocked down, the rule up to v0.0.75-dev2: the foe given up after %.2f s, %s\n",r.end_at,
           AW_FightEndWords(r.end));
    assert(r.end==AW_FIGHT_NO_SWING && r.end_at>=1+AW_FIGHT_NO_SWING_TIME && r.end_at<=3.5f);
    r=knock_fight(1,0);
    printf("aga_fight_test: knocked down twice, waiting: %s, %d swings while up, the first %.2f s and %.2f s after "
           "getting up, %d frames with anything held while down\n",r.end==AW_FIGHT_GOING?"never given up":"given up",
           r.swings,r.first_up_swing[0]-3.5f,r.first_up_swing[1]-7.5f,r.held_down);
    assert(r.end==AW_FIGHT_GOING && !r.held_down && r.swings>=6);
    assert(r.first_up_swing[0]>=3.5f && r.first_up_swing[0]<=4.5f && r.first_up_swing[1]>=7.5f && r.first_up_swing[1]<=8.5f);
    r=knock_fight(0,1);
    assert(r.end==AW_FIGHT_NO_SWING && r.end_at<=3.5f);       /* the old rule: the wrong reason, at once */
    r=knock_fight(1,1);
    printf("aga_fight_test: paralysed from 1 s on, waiting: ended after %.2f s, %s; %d frames with anything held\n",
           r.end_at,AW_FightEndWords(r.end),r.held_down);
    assert(r.end==AW_FIGHT_HELD_DOWN && r.end_at>=1+AW_FIGHT_DOWN_LIMIT-.06f && r.end_at<=1+AW_FIGHT_DOWN_LIMIT+.06f &&
           !r.held_down);
}
/* FIGHTALL-SWINGS-THROUGH-ALLY-74: a companion who walks into the blow's way after a swing started. The game decides the
 * blow at its hit key (aw_combat.c watch_punch -> player_strike, 0.71 of the punch, about 0.64 s after the swing's
 * start; the hands' clip runs to its end once begun), so on the v0.0.75-dev2 image the companion Huleeya, beside the
 * crosshair's column at a gap of 2, took a blow meant for Ethys Savil (Vivec, Black Shalk Cornerclub, map vqi005,
 * the fighter at local 109 -92 0, facing N 340, tilt 12). Here the player stands at the origin, half width 7.32, reach
 * 32; the target at 30 0 (gap 15.4); the view turns at the fight's rate; a swing starts only on a frame whose blow
 * takes the target (the line's verdict), lasts 0.9 s and lands at 0.64 s. The blow is the game's (aw_combat.c
 * blow_target): the nearest actor in the crosshair's column (in front, its side within its half width, in reach),
 * else the nearest in the hit cone (asin(60 / 90) of the heading, in reach). The guard's speed is the companion's own,
 * measured frame to frame, as aw_fight.c measures it. RULE 0 is the rule up to v0.0.75-dev2, 1 the guard, 2 the guard
 * that passes over one who stands behind the target (FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79, AW_FightBehindFoe). */
#define SW_DT .05
#define SW_HALF 7.32f
#define SW_REACH 32.0f
#define SW_SWING .9
#define SW_HIT .64
#define SW_CONE 41.81f
#ifndef SW_PERIOD
#define SW_PERIOD 2.1   /* seconds: the companion's step in and out (1.1 to 2.9 tried: the old rule struck her 1 to 28 times) */
#endif
enum {SW_WALKS,SW_STEPS_IN,SW_NONE,SW_BESIDE,SW_BEHIND};
static int sw_blow(float yaw,const float *target,const float *ally){
    const float *who[2];float fw[2],best=1e9f;int i,found=0;
    fw[0]=(float)cos(yaw/57.29578);fw[1]=(float)sin(yaw/57.29578);who[0]=target;who[1]=ally;
    for(i=0;i<2;i++){                                         /* the crosshair's column */
        float f=who[i][0]*fw[0]+who[i][1]*fw[1],s=who[i][0]*fw[1]-who[i][1]*fw[0];
        float d=(float)sqrt(who[i][0]*who[i][0]+who[i][1]*who[i][1]);
        if(f>0 && fabs(s)<=SW_HALF && d-2*SW_HALF<=SW_REACH && f<best){best=f;found=i+1;}
    }
    if(found)return found;
    for(i=0;i<2;i++){                                         /* the hit cone */
        float f=who[i][0]*fw[0]+who[i][1]*fw[1],s=who[i][0]*fw[1]-who[i][1]*fw[0];
        float d=(float)sqrt(who[i][0]*who[i][0]+who[i][1]*who[i][1]),gap=d-2*SW_HALF;
        if(f>0 && d>0 && fabs(s)/d<=60.0f/90 && gap<=SW_REACH && gap<best){best=gap;found=i+1;}
    }
    return found;
}
static void sw_ally_at(int kind,double now,double started,float *at){
    if(kind==SW_NONE){at[0]=500;at[1]=500;return;}
    if(kind==SW_BESIDE){at[0]=25;at[1]=40;return;}            /* standing, fighting the target from the side */
    if(kind==SW_BEHIND){at[0]=31+2*SW_HALF;at[1]=0;return;}   /* standing behind the target at a gap of 31 */
    if(kind==SW_WALKS){                                       /* at the column's edge, stepping in and out (rung 10) */
        at[0]=20;at[1]=(float)(9+4*sin(now*6.2832/SW_PERIOD));return;
    }
    /* still at the column's side until a swing has begun, then in at 60 a second for 1 s (after the start's look) */
    at[0]=20;at[1]=-30;
    if(started>=0 && now>started+.1)at[1]=(float)(-30+60*(now-started-.1<1?now-started-.1:1));
}
/* the guard's question: MARGIN how far she can come before the hit, the target at GAP standing */
static int sw_near(int rule,const float *ally,const float *fw,float gap,float margin){
    float g=(float)sqrt(ally[0]*ally[0]+ally[1]*ally[1])-2*SW_HALF;
    return rule && AW_FightAllyNear(ally,fw,SW_HALF,SW_HALF,SW_REACH,margin) &&
           !(rule==2 && AW_FightBehindFoe(g,margin,gap,0));
}
typedef struct {int swings,target,ally,turned;} sw_run_t;
static sw_run_t sw_fight(int rule,int kind){
    sw_run_t r;double swing=-1,first=-1;float view=0,ally[2],was[2],target[2]={30,0},fw[2]={1,0};int i,hit=0,latched=0;
    memset(&r,0,sizeof(r));
    sw_ally_at(kind,0,-1,was);
    for(i=0;i<1200;i++){                                      /* 60 s */
        double now=i*SW_DT;float speed,want=0,vel[2],ahead[2];
        sw_ally_at(kind,now,first,ally);
        vel[0]=(float)((ally[0]-was[0])/SW_DT);vel[1]=(float)((ally[1]-was[1])/SW_DT);was[0]=ally[0];was[1]=ally[1];
        speed=(float)sqrt(vel[0]*vel[0]+vel[1]*vel[1]);
        if(swing>=0){
            double left=swing+SW_HIT-now;
            if(!hit && !latched && left>0 && sw_near(rule,ally,fw,target[0]-2*SW_HALF,speed*(float)left)){
                latched=1;r.turned++;
            }
            if(latched && !hit){                              /* her place at the hit key */
                ahead[0]=ally[0]+vel[0]*(float)(left>0?left:0);ahead[1]=ally[1]+vel[1]*(float)(left>0?left:0);
                want=AW_FightTurnOff(ahead,view,SW_HALF,SW_CONE);
            }
        }
        view=AW_FightTurn(view,want,AW_FIGHT_TURN_RATE*(float)SW_DT);
        if(swing>=0 && !hit && now-swing>=SW_HIT-1e-6){
            int who=sw_blow(view,target,ally);hit=1;
            if(who==1)r.target++;
            if(who==2)r.ally++;
        }
        if(swing>=0 && now-swing>=SW_SWING-1e-6)swing=-1;
        if(swing<0 && fabs(AW_FightAngleError(0,view))<=AW_FIGHT_FACE_STRIKE && sw_blow(view,target,ally)==1 &&
           !sw_near(rule,ally,fw,target[0]-2*SW_HALF,speed*(float)SW_HIT)){
            swing=now;hit=latched=0;r.swings++;
            if(first<0)first=now;
        }
    }
    return r;
}
static void ally_steps_in(void){
    static const char *const kinds[4]={"a companion at the column's edge, stepping in and out of it",
        "a companion who steps into the column after the swing began","no companion near",
        "a companion standing beside the target"};
    float to[2],fw[2]={1,0};int k;
    /* the zone: in the column, beside it within the slack, too far, behind */
    to[0]=20;to[1]=7;assert(AW_FightAllyNear(to,fw,SW_HALF,SW_HALF,SW_REACH,0));
    to[1]=7.32f+AW_FIGHT_COLUMN_SLACK+1;assert(!AW_FightAllyNear(to,fw,SW_HALF,SW_HALF,SW_REACH,0));
    assert(AW_FightAllyNear(to,fw,SW_HALF,SW_HALF,SW_REACH,2));
    to[0]=80;to[1]=0;assert(!AW_FightAllyNear(to,fw,SW_HALF,SW_HALF,SW_REACH,10));
    assert(AW_FightAllyNear(to,fw,SW_HALF,SW_HALF,SW_REACH,40));
    to[0]=-30;to[1]=0;assert(!AW_FightAllyNear(to,fw,SW_HALF,SW_HALF,SW_REACH,10));
    to[0]=20;to[1]=200;assert(!AW_FightAllyNear(to,fw,SW_HALF,SW_HALF,SW_REACH,1000));   /* MARGIN capped */
    /* the turn: away from her side, out of the cone with her half width */
    to[0]=20;to[1]=2;assert(AW_FightAngleError(AW_FightTurnOff(to,0,SW_HALF,SW_CONE),0)<-SW_CONE);
    to[1]=-2;assert(AW_FightAngleError(AW_FightTurnOff(to,0,SW_HALF,SW_CONE),0)>SW_CONE);
    /* one behind the actor the blow takes: the distances of the v0.0.79-dev2 run, then the slack, then his way and the
     * other's way back before the hit; the margin capped as above */
    assert(AW_FightBehindFoe(31,0,15.6f,0) && AW_FightBehindFoe(31,0,18.3f,0) && AW_FightBehindFoe(31,0,11.2f,0));
    assert(!AW_FightBehindFoe(2,0,15.6f,0) && !AW_FightBehindFoe(15.6f,0,15.6f,0));
    assert(!AW_FightBehindFoe(20+AW_FIGHT_BEHIND_SLACK,0,20,0) && AW_FightBehindFoe(20.1f+AW_FIGHT_BEHIND_SLACK,0,20,0));
    assert(AW_FightBehindFoe(31,4,18.3f,0) && !AW_FightBehindFoe(31,5,18.3f,0) && !AW_FightBehindFoe(31,0,18.3f,5));
    assert(AW_FightBehindFoe(31,-5,18.3f,-9) && !AW_FightBehindFoe(70,1000,18.3f,0) && AW_FightBehindFoe(100,1000,18.3f,0));
    for(k=0;k<4;k++){
        sw_run_t old=sw_fight(0,k),now=sw_fight(2,k);
        printf("aga_fight_test: %s: the rule up to v0.0.75-dev2 %d swings, %d on the target, the companion struck %d "
               "times; the guard %d swings, %d on the target, the companion struck %d times, the view turned off her "
               "%d times\n",kinds[k],old.swings,old.target,old.ally,now.swings,now.target,now.ally,now.turned);
        assert(now.ally==0);
        if(k==SW_WALKS || k==SW_STEPS_IN)assert(old.ally>0);
        if(k==SW_STEPS_IN)assert(now.turned>0);
        if(k==SW_NONE || k==SW_BESIDE)assert(old.ally==0 && now.swings>=old.swings-1 && now.swings<=old.swings+1 &&
                                             now.target>=old.target-1 && !now.turned);
    }
    {   /* a bystander standing behind the target: no swing in 60 s up to v0.0.79-dev2 */
        sw_run_t free_=sw_fight(0,SW_BEHIND),was=sw_fight(1,SW_BEHIND),now=sw_fight(2,SW_BEHIND);
        printf("aga_fight_test: a bystander behind the target: %d swings up to v0.0.79-dev2, %d now, %d of them on the "
               "target\n",was.swings,now.swings,now.target);
        assert(!was.swings && now.swings>=60 && now.swings==free_.swings && now.target==free_.target && !now.ally &&
               !now.turned);
    }
}
/* DBG-NPCLOOT-BODY-NOT-OPENED-76: the body's search as the player searches it (aw_fight.h AW_FightBodyStep). On the
 * v0.0.76-dev3 image (Vivec, Black Shalk Cornerclub, map vqi005) dbg npcloot stood 58 s at local 81 -79 0, facing E 105,
 * tilt 23, holding forward into what stood in the straight line to Ethys Savil's body (reference 217853, at 133 -92
 * -15), and ended at the limit. The body's aim point here: the middle of its lying use box, about 4 over its floor, the
 * eye some 27 over that. Each frame is 0.1 s of play. */
static aw_fight_body_view_t body_view(float fx,float fy,float bx,float by,float eye_over,int focus){
    aw_fight_body_view_t v;float dx=bx-fx,dy=by-fy;
    memset(&v,0,sizeof(v));
    v.fighter[0]=fx;v.fighter[1]=fy;v.body[0]=bx;v.body[1]=by;
    v.flat=sqrtf(dx*dx+dy*dy);v.dist=sqrtf(v.flat*v.flat+eye_over*eye_over);
    v.reach=AW_FIGHT_BODY_REACH;v.focus=focus;v.dt=.1f;
    return v;
}
/* A small world for the body's search at the dev3 spot: the body's aim point B (27 under the eye), the player P, and one
 * standing actor C (the companion) whom the player cannot walk into (his half width and hers, 7.32 each: he slides round
 * her, as the engine's movement slides along a box). The focus as the use key finds it: she when she stands in the flat
 * line to B (within her half width) inside the reach, else the body when the eye is within the use key's reach of it,
 * else nothing. Moves are along the view to B and to its right, 40 units a second. */
typedef struct {float p[2],b[2],c[2];} body_world_t;
#define BW_HALF 7.32f
#define BW_SPEED 40.0f
static float bw_flat(const body_world_t *w){float dx=w->b[0]-w->p[0],dy=w->b[1]-w->p[1];return sqrtf(dx*dx+dy*dy);}
static int bw_focus(const body_world_t *w){
    float dx=w->b[0]-w->p[0],dy=w->b[1]-w->p[1],flat=bw_flat(w),cx=w->c[0]-w->p[0],cy=w->c[1]-w->p[1],along,off;
    along=(cx*dx+cy*dy)/flat;off=fabsf(cx*dy-cy*dx)/flat;
    if(along>0 && along<flat && along<AW_FIGHT_BODY_REACH && off<BW_HALF)return AW_FIGHT_FOCUS_ACTOR;
    return sqrtf(flat*flat+27*27)<=AW_FIGHT_BODY_REACH?AW_FIGHT_FOCUS_BODY:AW_FIGHT_FOCUS_NONE;
}
static void bw_move(body_world_t *w,int forward,int side,float dt){
    float flat=bw_flat(w),fx=(w->b[0]-w->p[0])/flat,fy=(w->b[1]-w->p[1])/flat,n[2],ex,ey,d;
    n[0]=w->p[0]+(fx*forward+fy*side)*BW_SPEED*dt;n[1]=w->p[1]+(fy*forward-fx*side)*BW_SPEED*dt;   /* right: (fy,-fx) */
    ex=n[0]-w->c[0];ey=n[1]-w->c[1];d=sqrtf(ex*ex+ey*ey);
    if(d<2*BW_HALF){n[0]=w->c[0]+ex/d*2*BW_HALF;n[1]=w->c[1]+ey/d*2*BW_HALF;}   /* against her: slid round her */
    w->p[0]=n[0];w->p[1]=n[1];
}
/* the dev3 spot: the player at 81 -79 pressed against her, she in the straight line to the body */
static void bw_start(body_world_t *w){
    float dx=133-81,dy=-92+79,len=sqrtf(dx*dx+dy*dy);
    w->p[0]=81;w->p[1]=-79;w->b[0]=133;w->b[1]=-92;
    w->c[0]=81+dx/len*2*BW_HALF;w->c[1]=-79+dy/len*2*BW_HALF;
}
/* the rule up to v0.0.76-dev4 (aw_fight.c body_step): forward while the eye is farther than 85 % of the item reach (48)
 * and the player farther than 16 flat; there, the use key once the focus holds the body, or after 4 s anyway. 1 when the
 * use key was pressed within LIMIT seconds (*AT when, *FOCUS what the focus held then); *PRESSED the seconds spent
 * walking without moving */
static int bw_old_rule(body_world_t *w,float limit,float *at,int *focus,float *pressed){
    float t,near=-1,was[2];
    *pressed=0;
    for(t=0;t<limit;t+=.1f){
        float flat=bw_flat(w);
        if(sqrtf(flat*flat+27*27)>48*.85f && flat>16){
            was[0]=w->p[0];was[1]=w->p[1];bw_move(w,1,0,.1f);
            if(fabsf(w->p[0]-was[0])+fabsf(w->p[1]-was[1])<.01f)*pressed+=.1f;
            near=-1;continue;
        }
        if(near<0)near=t;
        if(bw_focus(w)==AW_FIGHT_FOCUS_BODY || t-near>=4){*at=t;*focus=bw_focus(w);return 1;}
    }
    return 0;
}
/* the body step (AW_FightBodyStep) in the same world: 1 when the use key was pressed within LIMIT (*AT, *FOCUS) */
static int bw_body_step(body_world_t *w,float limit,float *at,int *focus,int *end){
    aw_fight_body_t b;aw_fight_body_view_t v;aw_fight_move_t m;float t;int phase,walked=0;
    memset(&b,0,sizeof(b));*end=-1;
    for(t=0;t<limit;t+=.1f){
        v=body_view(w->p[0],w->p[1],w->b[0],w->b[1],27,bw_focus(w));v.walked=walked;
        v.away=AW_FightLineAway(w->p,w->b,w->c);
        phase=AW_FightBodyStep(&b,&v,&m);
        if(phase==AW_FIGHT_BODY_USE){*at=t;*focus=v.focus;return 1;}
        if(phase==AW_FIGHT_BODY_UNREACHED || phase==AW_FIGHT_BODY_UNAIMED){*end=phase;return 0;}
        bw_move(w,m.forward,m.side,.1f);walked=m.forward || m.side;
    }
    return 0;
}
static void body_world(void){
    body_world_t w;float at=0,pressed=0;int focus=-1,end,used;
    bw_start(&w);
    assert(bw_focus(&w)==AW_FIGHT_FOCUS_ACTOR);
    used=bw_old_rule(&w,60,&at,&focus,&pressed);
    printf("aga_fight_test: a body with the companion in the line (the dev3 spot), the rule up to v0.0.76-dev4: %s, "
           "%.1f s of 60 walking into her\n",used?"the use key pressed":"no use key in 60 s",pressed);
    assert(!used && pressed>55);
    bw_start(&w);
    used=bw_body_step(&w,60,&at,&focus,&end);
    printf("aga_fight_test: the same, the body step: the use key after %.1f s with the focus on %s, from %.0f %.0f "
           "(%.0f flat)\n",at,AW_FightBodyFocusWord(focus),w.p[0],w.p[1],bw_flat(&w));
    assert(used && focus==AW_FIGHT_FOCUS_BODY && at<10 && bw_focus(&w)==AW_FIGHT_FOCUS_BODY);
    /* she not in the line: the use key at once from where he stands, 58 from the eye (the rule before walked in to 41) */
    bw_start(&w);w.c[1]+=30;
    used=bw_body_step(&w,60,&at,&focus,&end);
    assert(used && at<.05f && w.p[0]==81 && w.p[1]==-79);
}
/* frames of the same view while the phase is PHASE (at most LIMIT): how many, and *LAST the phase that ended them */
static int body_frames(aw_fight_body_t *b,const aw_fight_body_view_t *v,aw_fight_move_t *m,int phase,int limit,
                       int *last){
    int n=0,p;
    while((p=AW_FightBodyStep(b,v,m))==phase && n<limit)n++;
    *last=p;
    return n;
}
static void body_search(void){
    aw_fight_body_t b;aw_fight_body_view_t v;aw_fight_move_t m;aw_fight_body_why_t w;char out[640];int i,n,last,way;
    /* 58 from the eye, 54 flat: inside the use key's reach for a person or creature (72), outside the old stop (41) */
    memset(&b,0,sizeof(b));
    v=body_view(81,-79,133,-92,27,AW_FIGHT_FOCUS_BODY);
    assert(v.dist>55 && v.dist<AW_FIGHT_BODY_REACH && v.flat>50);
    /* the focus on the body and the view settled on it: the use key at once, from where he stands, nothing held */
    assert(AW_FightBodyStep(&b,&v,&m)==AW_FIGHT_BODY_USE && !m.forward && !m.side && !m.attack && !m.block);
    /* the view still turning (5 degrees of pitch left): the player stands and the view settles first */
    v.pitch_error=5;
    assert(AW_FightBodyStep(&b,&v,&m)==AW_FIGHT_BODY_SETTLE && !m.forward && !m.side);
    v.pitch_error=0;v.yaw_error=-4;
    assert(AW_FightBodyStep(&b,&v,&m)==AW_FIGHT_BODY_USE);
    /* the dev3 case: the focus on someone in the line (the companion), the walk pressed against her and going nowhere:
     * forward for AW_FIGHT_STALL of play, then the walk round, first away from her (her side: AWAY -1, left); never
     * the use key, whatever the time */
    memset(&b,0,sizeof(b));
    v=body_view(81,-79,133,-92,27,AW_FIGHT_FOCUS_ACTOR);v.away=-1;v.walked=1;
    n=body_frames(&b,&v,&m,AW_FIGHT_BODY_WALK,100,&last);
    assert(n>=19 && n<=20 && last==AW_FIGHT_BODY_ROUND && m.side==-1 && m.forward==1 && b.rounds==1);
    /* the walk round going nowhere either (her body, the counter): the way turned back when it gets no further round,
     * AW_FIGHT_ROUND_TURNS times, then its tries are used; in the use key's reach that is "no aim on the body" */
    for(i=0,way=-1,last=AW_FIGHT_BODY_ROUND;i<200 && last==AW_FIGHT_BODY_ROUND;i++){
        last=AW_FightBodyStep(&b,&v,&m);
        assert(last!=AW_FIGHT_BODY_USE);
        if(last==AW_FIGHT_BODY_ROUND && m.side!=way){assert(m.side==-way);way=m.side;}
    }
    assert(last==AW_FIGHT_BODY_UNAIMED && b.round.turns==AW_FIGHT_ROUND_TURNS && !m.forward && !m.side);
    /* the same far off (100 flat, out of the reach): "not reached" */
    memset(&b,0,sizeof(b));
    v=body_view(33,-79,133,-79,27,AW_FIGHT_FOCUS_NONE);v.walked=1;
    for(i=0,last=AW_FIGHT_BODY_WALK;i<300 && (last==AW_FIGHT_BODY_WALK || last==AW_FIGHT_BODY_ROUND);i++)
        last=AW_FightBodyStep(&b,&v,&m);
    assert(last==AW_FIGHT_BODY_UNREACHED && v.dist>AW_FIGHT_BODY_REACH);
    /* a walk that closes in never stalls: 1 unit nearer a frame for 60 frames, then the focus on the body: the use key */
    memset(&b,0,sizeof(b));
    for(i=0;i<60;i++){
        v=body_view(13+i,-79,133,-79,27,AW_FIGHT_FOCUS_NONE);v.walked=1;
        assert(AW_FightBodyStep(&b,&v,&m)==AW_FIGHT_BODY_WALK && m.forward==1 && !m.side);
    }
    v.focus=AW_FIGHT_FOCUS_BODY;
    assert(AW_FightBodyStep(&b,&v,&m)==AW_FIGHT_BODY_USE && !b.rounds);
    /* turned away (90 degrees): it turns first, nothing held, and the turn is no stall */
    memset(&b,0,sizeof(b));
    v=body_view(81,-79,133,-92,27,AW_FIGHT_FOCUS_NONE);v.walked=1;v.yaw_error=90;
    for(i=0;i<50;i++)assert(AW_FightBodyStep(&b,&v,&m)==AW_FIGHT_BODY_TURN && !m.forward && !m.side);
    assert(b.stalled==0);
    /* standing over it with the focus on an item lying on it: a moment for the focus, then the walk round (its first
     * way right when nothing is known), never the use key on the item */
    memset(&b,0,sizeof(b));
    v=body_view(127,-92,133,-92,27,AW_FIGHT_FOCUS_THING);
    n=body_frames(&b,&v,&m,AW_FIGHT_BODY_SETTLE,100,&last);
    assert(n>=19 && n<=20 && last==AW_FIGHT_BODY_ROUND && m.side==1 && !m.forward);
    /* in the walk round, the focus comes onto the body: the use key */
    v.focus=AW_FIGHT_FOCUS_BODY;v.walked=1;
    assert(AW_FightBodyStep(&b,&v,&m)==AW_FIGHT_BODY_USE);
    /* in reach, the view settled, the focus on nothing (a ray that misses the body's box) for 10 s: never "tried anyway"
     * (up to v0.0.76-dev4 the use key was pressed after 4 s whatever the focus held) */
    memset(&b,0,sizeof(b));
    v=body_view(120,-92,133,-92,27,AW_FIGHT_FOCUS_NONE);
    for(i=0;i<100;i++)assert(AW_FightBodyStep(&b,&v,&m)!=AW_FIGHT_BODY_USE);
    /* the words */
    assert(!strcmp(AW_FightBodyFocusWord(AW_FIGHT_FOCUS_BODY),"the body") && !strcmp(AW_FightBodyFocusWord(-1),"unknown"));
    assert(!strcmp(AW_FightBodyFocusWord(AW_FIGHT_FOCUSES-1),"a door"));
    assert(!strcmp(AW_FightBodyWord(AW_FIGHT_BODY_ROUND),"walking round it") &&
           !strcmp(AW_FightBodyWord(AW_FIGHT_BODY_PHASES),"unknown"));
    assert(strstr(AW_FightEndWords(AW_FIGHT_BODY_NOT_REACHED),"not reached (the reason line above)"));
    assert(strstr(AW_FightEndWords(AW_FIGHT_BODY_NO_AIM),"focus never came onto its body (the reason line above)"));
    assert(!AW_FightEndOk(AW_FIGHT_BODY_NOT_REACHED) && !AW_FightEndOk(AW_FIGHT_BODY_NO_AIM));
    /* the reason line: the body, the reason, the place, the aim point and its distances, the walk round */
    memset(&w,0,sizeof(w));memset(&b,0,sizeof(b));
    /* the place as the walk's own place words say it (aw_interact.c AW_InteractPlaceWords, the engine's) */
    w.command="npcloot";w.who="Ethys Savil";w.reference=217853;
    w.place="map vqi005, Interior, cell \"Vivec, Black Shalk Cornerclub\", local 81 -79 0, facing E 105 P:23";
    w.reason="not reached: the walk round used its tries out of the use key's reach; in the way: Huleeya (entity 6, "
             "reference 1, huleeya; a follower of the player)";
    w.aim[0]=133;w.aim[1]=-92;w.aim[2]=-11;w.dist=58.2f;w.flat=53.6f;w.reach=72;
    w.round=&b.round;
    AW_FightBodyWhyLine(out,sizeof(out),&w);
    assert(!strcmp(out,"dbg npcloot: Ethys Savil (reference 217853): not reached: the walk round used its tries out of "
                       "the use key's reach; in the way: Huleeya (entity 6, reference 1, huleeya; a follower of the "
                       "player); the player at map vqi005, Interior, cell \"Vivec, Black Shalk Cornerclub\", local 81 -79 "
                       "0, facing E 105 P:23; the aim point (the middle of the body's use box) 133 -92 -11, 58 units "
                       "from the eye (54 flat), the use key's reach 72; the walk round it had not started"));
    b.round.round=1;b.round.way=-1;b.round.turns=3;b.round.played=2.4f;
    AW_FightBodyWhyLine(out,sizeof(out),&w);
    assert(strstr(out,"; the walk round it went left last, turned back 3 times, 2.4 s of play"));
    /* the fight's blocked line says a walk round in the same words (AW_FightRoundWords, one formatter) */
    AW_FightRoundWords(out,sizeof(out),&b.round);
    assert(!strcmp(out,"the walk round it went left last, turned back 3 times, 2.4 s of play"));
    b.round.turns=1;b.round.way=1;
    AW_FightRoundWords(out,sizeof(out),&b.round);
    assert(!strcmp(out,"the walk round it went right last, turned back 1 time, 2.4 s of play"));
    AW_FightRoundWords(out,sizeof(out),NULL);
    assert(!strcmp(out,"the walk round it had not started"));
    w.place=NULL;
    AW_FightBodyWhyLine(out,sizeof(out),&w);
    assert(strstr(out,"; the player at no place; "));
}
/* AW_FightAsinDeg (gate 18120: the libm asin reached instructions the 68040 does not implement) gives asin in degrees
 * within 0.01 of the host's asin over -1..1, and the clamped ends */
static void asin_deg(void){
    int i;
    for(i=-100;i<=100;i++){
        float s=i/100.0f,want=(float)(asin(s)*57.29578),got=AW_FightAsinDeg(s);
        assert(fabs(got-want)<0.01f);
    }
    assert(AW_FightAsinDeg(1.5f)==90 && AW_FightAsinDeg(-1.5f)==-90);
}
/* DBG-FIGHT-FISTS-WEAPON-CARRIED-76: the weapon a fight readies with nothing in the right hand. On the v0.0.76-dev3 image
 * the player carried the character creation's dagger and fought the Rat (reference 374310, map vf0930, Exterior, cell
 * -1,-6, Ascadian Isles Region) bare-handed. A small world: the player's sheet, the carried weapons, the right hand, the
 * hands (down; Hands raises them in 0.3 s of play) and the inventory window's equip, which can refuse. */
typedef struct {aw_fight_arm_t w;const char *id,*words;int skill;} arm_row_t;
static aw_combat_settings_t arm_settings(void){
    aw_combat_settings_t s;
    memset(&s,0,sizeof(s));
    s.fFatigueBase=1.25f;s.fFatigueMult=.5f;s.fDamageStrengthBase=.5f;s.fDamageStrengthMult=.1f;   /* the masters' */
    return s;
}
static void arm_sheet(aw_fighter_t *f,int short_blade,int blunt){
    memset(f,0,sizeof(*f));
    f->attributes[AW_STR]=40;f->attributes[AW_AGI]=40;f->attributes[AW_LUC]=40;
    f->skills[AW_SK_SHORT]=(unsigned char)short_blade;f->skills[AW_SK_BLUNT]=(unsigned char)blunt;
    f->fatigue=f->fatigue_max=200;f->health=f->health_max=50;
}
static const arm_row_t ARM_DAGGER={{1,{4,4,4,4,4,4},2.5f,1},"chargen dagger","Dagger (chargen dagger)",AW_SK_SHORT};
static const arm_row_t ARM_CLUB={{4,{1,10,1,10,1,10},1.5f,1},"spiked club","Spiked Club (spiked club)",AW_SK_BLUNT};
/* the weapon step of a run and its stance request, frame by frame. OLD: the rule up to v0.0.76-dev4 (no weapon
 * chosen); REFUSE: the equip's refusal (NULL: it takes). LINE the weapon line, WHY the request's failure; *HAND the row
 * equipped at the end (-1 none), *NOW the stance shown, *AT the seconds of play; returns DONE or FAILED */
static int arm_run(const arm_row_t *rows,int n,int short_blade,int blunt,int old,const char *refuse,char *line,
                   char *why,int *hand,int *now,float *at){
    aw_combat_settings_t s=arm_settings();aw_fighter_t f;aw_fight_pick_t k;aw_stance_view_t v;
    int i,r=AW_STANCE_WAIT,best=-1,next=-1,state=0,goal=0,chosen=0;float t=0,dt=1/30.0f,raised=0;
    arm_sheet(&f,short_blade,blunt);memset(&k,0,sizeof(k));line[0]=why[0]=0;*hand=-1;
    if(!old){
        for(i=0;i<n;i++){
            r=AW_FightArmPick(&k,AW_FightArmRating(&s,&f,&rows[i].w));
            if(r==1){next=best;best=i;}else if(r==2)next=i;
        }
        chosen=AW_FightArmLine(line,400,"fightallhostiles",&k,best>=0?rows[best].words:"",
                               best<0?"":rows[best].skill==AW_SK_SHORT?"Short Blade":"Blunt Weapon",
                               best>=0?f.skills[rows[best].skill]:0,next>=0?rows[next].id:"");
        assert(chosen==(best>=0));
    }
    memset(&v,0,sizeof(v));v.want=AW_STANCE_WEAPON;v.since_press=100;
    for(;t<10;t+=dt){
        v.state=state;v.goal=goal;v.weapon=*hand>=0;v.kept=chosen;v.chosen=chosen;
        r=AW_StanceStep(&v,why,160);
        if(r==AW_STANCE_DONE || r==AW_STANCE_FAILED)break;
        if(r==AW_STANCE_PUT_ON){
            if(refuse){            /* the glue hands the refusal to the step: failed at once, with it */
                v.refused=refuse;v.put_on=rows[best].words;
                r=AW_StanceStep(&v,why,160);break;
            }
            *hand=best;chosen=0;v.presses++;v.since_press=0;
        }else if(r==AW_STANCE_PRESS_F){
            if(state==0){state=1;goal=1;raised=t;}
            v.presses++;v.since_press=0;
        }
        if(state==1 && t-raised>=.3f)state=2;
        v.since_press+=dt;v.waited+=dt;
    }
    *now=AW_StanceOf(state,goal,0,*hand>=0);*at=t;
    return r;
}
float AW_CombatRateWeapon(const aw_combat_settings_t *s,const aw_fighter_t *actor,const aw_fighter_t *enemy,
                          const aw_item_t *it,int ammo,float arrow,float bolt,float melee_mult,float range_mult,
                          int beyond,int wet,float condition,float resist);
static void arm_weapon(void){
    aw_combat_settings_t s=arm_settings();aw_fighter_t f;aw_fight_pick_t k;aw_fight_arm_t w;aw_item_t it;
    arm_row_t two[2],rows[2];char line[400],why[160];int hand,now,r,i;float at,dagger,club;
    /* the rating is the combat layer's own rule for a melee weapon, against no enemy in particular */
    arm_sheet(&f,30,5);
    memset(&it,0,sizeof(it));it.kind=AWK_WEAPON;it.type=0;it.speed=2.5f;for(i=0;i<6;i++)it.damage[i]=4;
    {aw_fighter_t none;memset(&none,0,sizeof(none));
     assert(near(AW_FightArmRating(&s,&f,&ARM_DAGGER.w),AW_CombatRateWeapon(&s,&f,&none,&it,-1,0,0,1,1,0,0,1,0)));}
    dagger=AW_FightArmRating(&s,&f,&ARM_DAGGER.w);club=AW_FightArmRating(&s,&f,&ARM_CLUB.w);
    assert(dagger>0 && club>0);
    /* rateWeapon's other terms: no skill in it, broken, half its condition, a bow, a thrown weapon, ammunition */
    arm_sheet(&f,0,5);assert(AW_FightArmRating(&s,&f,&ARM_DAGGER.w)==0);arm_sheet(&f,30,5);
    w=ARM_DAGGER.w;w.condition=0;assert(AW_FightArmRating(&s,&f,&w)==0);
    w.condition=.5f;assert(near(AW_FightArmRating(&s,&f,&w),dagger*.5f));
    for(i=10;i<=14;i++){w=ARM_DAGGER.w;w.weapon=i;assert(AW_FightArmRating(&s,&f,&w)==0);}
    /* the pick: the highest above 0, the first of a tie stays, the earlier best the next */
    memset(&k,0,sizeof(k));
    assert(AW_FightArmPick(&k,2)==1 && AW_FightArmPick(&k,0)==0 && AW_FightArmPick(&k,2)==2 && AW_FightArmPick(&k,5)==1);
    assert(k.carried==4 && k.rated==3 && near(k.best,5) && near(k.next,2));
    /* one dagger carried, nothing in the right hand: up to v0.0.76-dev4 the weapon stance was the fists */
    r=arm_run(&ARM_DAGGER,1,30,5,1,NULL,line,why,&hand,&now,&at);
    assert(r==AW_STANCE_DONE && now==AW_STANCE_FISTS && hand<0);
    printf("aga_fight_test: a dagger carried, nothing in the right hand, the rule up to v0.0.76-dev4: the weapon stance "
           "done as the %s after %.1f s, the dagger left in the pack\n",AW_StanceWord(now),at);
    r=arm_run(&ARM_DAGGER,1,30,5,0,NULL,line,why,&hand,&now,&at);
    assert(r==AW_STANCE_DONE && now==AW_STANCE_WEAPON && hand==0);
    assert(strstr(line,"dbg fightallhostiles: weapon: nothing in the right hand; Dagger (chargen dagger), the best of 1 "
                       "weapon carried by the original's rating ("));
    assert(strstr(line,", Short Blade 30): equipped from the inventory, then readied") && !strstr(line,"the next"));
    printf("aga_fight_test: the same, the weapon step: %s; the dagger equipped and readied after %.1f s\n",line,at);
    /* two weapons: the better by the rule, which follows the player's skill: Short Blade 30 and Blunt 5 take the
     * dagger, Blunt 60 the club, whose mean damage is higher */
    two[0]=ARM_CLUB;two[1]=ARM_DAGGER;
    r=arm_run(two,2,30,5,0,NULL,line,why,&hand,&now,&at);
    assert(r==AW_STANCE_DONE && hand==1 && strstr(line,"Dagger (chargen dagger), the best of 2 weapons carried") &&
           strstr(line,"the next spiked club at "));
    printf("aga_fight_test: a club and a dagger, Short Blade 30, Blunt 5: %s (dagger %.2f, club %.2f)\n",line,dagger,club);
    arm_sheet(&f,30,60);
    assert(AW_FightArmRating(&s,&f,&ARM_CLUB.w)>AW_FightArmRating(&s,&f,&ARM_DAGGER.w));
    r=arm_run(two,2,30,60,0,NULL,line,why,&hand,&now,&at);
    assert(r==AW_STANCE_DONE && hand==0 && strstr(line,"Spiked Club (spiked club), the best of 2") &&
           strstr(line,", Blunt Weapon 60; the next chargen dagger at "));
    printf("aga_fight_test: the same with Blunt 60: %s\n",line);
    /* the equip refused: failed at once with its reason, the hands never raised as the fists instead */
    r=arm_run(&ARM_DAGGER,1,30,5,0,"the inventory refuses it now",line,why,&hand,&now,&at);
    assert(r==AW_STANCE_FAILED && hand<0 && now==AW_STANCE_NONE && at<.1f);
    assert(!strcmp(why,"the best carried weapon, Dagger (chargen dagger), could not be equipped: the inventory refuses it "
                       "now"));
    assert(strstr(AW_FightEndWords(AW_FIGHT_NOT_ARMED),"best carried weapon could not be equipped") &&
           !AW_FightEndOk(AW_FIGHT_NOT_ARMED));
    printf("aga_fight_test: the equip refused: FAILED after %.2f s: %s\n",at,why);
    /* the weapon dbg ready fists took off keeps its own words */
    {aw_stance_view_t v;memset(&v,0,sizeof(v));v.want=AW_STANCE_WEAPON;v.kept=1;v.put_on="Iron Saber (iron saber)";
     v.refused="it is not carried";
     assert(AW_StanceStep(&v,why,160)==AW_STANCE_FAILED &&
            !strcmp(why,"the weapon taken off before (Iron Saber (iron saber)) could not be put back on: it is not carried"));}
    /* no weapon carried, or none the rule takes: the fists, said so */
    r=arm_run(NULL,0,30,5,0,NULL,line,why,&hand,&now,&at);
    assert(r==AW_STANCE_DONE && now==AW_STANCE_FISTS &&
           !strcmp(line,"dbg fightallhostiles: weapon: nothing in the right hand and no weapon carried: the fists (hand "
                        "to hand)"));
    rows[0]=ARM_DAGGER;rows[0].w.condition=0;rows[1]=ARM_DAGGER;rows[1].w.weapon=10;
    r=arm_run(rows,2,30,5,0,NULL,line,why,&hand,&now,&at);
    assert(r==AW_STANCE_DONE && now==AW_STANCE_FISTS && strstr(line,"2 weapons carried, none rated above 0 by the original's rule"));
}
int main(void){
    asin_deg();
    verdict();foe_in_line();line_flicker();knocked_down();ally_steps_in();
    line_held();line_clock();round_rule();round_follower();
    attack_words();loot_words();all_words();smite();autorest();heal_words();heal_pick();turning();swings();decide();edges();counts();lines();
    aim();trace();stance();ready_words();body_search();body_world();arm_weapon();
    printf("aga_fight_test: ok\n");
    return 0;
}
