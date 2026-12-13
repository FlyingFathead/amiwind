/* SPDX-License-Identifier: GPL-2.0-or-later
 * Every humanoid animation group hooked up (aw_animpick_rules.c, ANIM-GROUPS-NOT-HOOKED-54): OpenMW's group rules case
 * by case, then the coverage proof: every group of the default tables is in
 * the engine's catalogue (the group list: aga_animpick_groups.h), and every catalogue row the picker owns ("pick:")
 * comes out of AW_AnimPick for some state;
 * a view row ("view:") is reached through its plain name. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_animpick.h"
#include "aga_animpick_groups.h"
#include "aw_animpick_catalogue.inc"

#define MAXG 256
static char names[MAXG][32];
static int count,reached[MAXG];
static int find(const char *n) {int i;for(i=0;i<count;i++)if(!strcmp(names[i],n))return i;return -1;}
/* the actor's table: the common names; a view also answers a name by its own prefixed group (f:, d:) */
static int has(void *context,const char *n) {
    char v[40];(void)context;
    if(find(n)>=0)return 1;
    snprintf(v,sizeof(v),"f:%s",n);if(find(v)>=0)return 1;
    snprintf(v,sizeof(v),"d:%s",n);return find(v)>=0;
}
static void mark(const char *n) {
    char v[40];int i;
    if((i=find(n))>=0)reached[i]=1;
    snprintf(v,sizeof(v),"f:%s",n);if((i=find(v))>=0)reached[i]=1;
    snprintf(v,sizeof(v),"d:%s",n);if((i=find(v))>=0)reached[i]=1;
}
static aw_pick_state_t st(int weapon,int event,int move) {
    aw_pick_state_t s;memset(&s,0,sizeof(s));s.weapon=(signed char)weapon;s.event=(unsigned char)event;s.move=(unsigned char)move;
    return s;
}
static const char *pick(aw_pick_state_t s,aw_pick_t *o) {assert(AW_AnimPick(&s,has,NULL,o));return o->group;}
/* a creature's own table (k_*.awsk of the v0.0.57 build: no weapon groups; attack1..3, hit1, death1) */
static int creature_has(void *context,const char *n) {
    static const char *const g[]={"idle","idle2","walkforward","runforward","attack1","attack2","attack3","hit1","death1",
        "knockdown","turnleft","turnright",0};
    int i;(void)context;
    for(i=0;g[i];i++)if(!strcmp(g[i],n))return 1;
    return 0;
}
/* PICKPROBE-HELD-MODEL-70: the actor's table without the pickprobe group (an older or other table) */
static int no_pickprobe_has(void *context,const char *n) {return strcmp(n,"pickprobe") && has(context,n);}
/* a creature's own table with two attack groups only */
static int two_attacks_has(void *context,const char *n) {
    static const char *const g[]={"idle","walkforward","runforward","attack1","attack2","hit1","death1",0};
    int i;(void)context;
    for(i=0;g[i];i++)if(!strcmp(g[i],n))return 1;
    return 0;
}

int main(void) {
    aw_pick_t o;aw_pick_state_t s;int w,e,m,r,k,sw,i,idle,storm,missing=0;
    static const int idles[]={0,2,3,4,5,6,7,8,9};
    for(i=0;i<(int)(sizeof(table_groups)/sizeof(table_groups[0]));i++){
        assert(count<MAXG && strlen(table_groups[i])<32);
        strcpy(names[count++],table_groups[i]);
    }
    assert(count>=140);

    /* the rules, case by case (character.cpp, weapontype.cpp) */
    assert(!strcmp(pick(st(AW_PW_NONE,AW_PE_NONE,AW_PM_NONE),&o),"idle") && o.loop);
    assert(!strcmp(pick(st(0,AW_PE_NONE,AW_PM_FORWARD),&o),"walkforward1h"));        /* short blade "1s" -> 1h */
    s=st(4,AW_PE_NONE,AW_PM_NONE);assert(!strcmp(pick(s,&o),"idle2c"));               /* blunt two-close "2b" -> 2c */
    s=st(9,AW_PE_NONE,AW_PM_NONE);assert(!strcmp(pick(s,&o),"idle1h"));               /* bow -> 1h */
    s=st(10,AW_PE_NONE,AW_PM_NONE);assert(!strcmp(pick(s,&o),"idlecrossbow"));
    s=st(AW_PW_SPELL,AW_PE_NONE,AW_PM_TURNLEFT);assert(!strcmp(pick(s,&o),"spellturnleft"));
    s=st(AW_PW_SPELL,AW_PE_NONE,AW_PM_NONE);assert(!strcmp(pick(s,&o),"idlespell"));
    s=st(AW_PW_SPELL,AW_PE_NONE,AW_PM_BACK);assert(!strcmp(pick(s,&o),"walkback"));   /* no spell walk set: the base */
    s=st(1,AW_PE_NONE,AW_PM_LEFT);s.run=1;assert(!strcmp(pick(s,&o),"runleft1h"));
    /* ACTOR-SIDE-STEP-NO-STANCE-69: the fight's side step as the kit now states it (aw_animkit.c drive: the move to the
     * side with the fight's run flag, in the drawn weapon's stance): two-handed wide, the fists, a spear */
    s=st(5,AW_PE_NONE,AW_PM_RIGHT);s.run=1;assert(!strcmp(pick(s,&o),"runright2w"));
    s=st(AW_PW_HANDTOHAND,AW_PE_NONE,AW_PM_LEFT);s.run=1;assert(!strcmp(pick(s,&o),"runlefthh"));
    s=st(6,AW_PE_NONE,AW_PM_LEFT);s.run=1;assert(!strcmp(pick(s,&o),"runleft2w"));
    s=st(5,AW_PE_NONE,AW_PM_RIGHT);s.sneak=1;assert(!strcmp(pick(s,&o),"sneakright2w"));
    s=st(1,AW_PE_NONE,AW_PM_FORWARD);s.swim=1;s.run=1;assert(!strcmp(pick(s,&o),"swimrunforward")); /* no stance in water */
    s=st(AW_PW_NONE,AW_PE_NONE,AW_PM_TURNRIGHT);s.swim=1;assert(!strcmp(pick(s,&o),"swimturnright"));
    s=st(AW_PW_NONE,AW_PE_NONE,AW_PM_TURNRIGHT);s.sneak=1;assert(!strcmp(pick(s,&o),"idlesneak"));   /* no turn sneaking */
    s=st(AW_PW_NONE,AW_PE_NONE,AW_PM_NONE);s.storm=1;assert(!strcmp(pick(s,&o),"idlestorm") && !strcmp(o.loop_start,"loop start"));
    s=st(AW_PW_NONE,AW_PE_NONE,AW_PM_NONE);s.idle=9;assert(!strcmp(pick(s,&o),"idle9"));
    s=st(1,AW_PE_NONE,AW_PM_NONE);s.idle=9;assert(!strcmp(pick(s,&o),"idle1h"));     /* drawn: no wander idle */
    s=st(AW_PW_NONE,AW_PE_HIT,0);s.swim=1;s.roll=7;assert(!strncmp(pick(s,&o),"hit",3) && !o.loop);   /* no swimhit: hit */
    s=st(AW_PW_NONE,AW_PE_KNOCKOUT,0);assert(!strcmp(pick(s,&o),"knockout") && !strcmp(o.loop_stop,"loop stop"));
    s=st(AW_PW_NONE,AW_PE_DEATH,0);s.knocked=1;assert(!strcmp(pick(s,&o),"deathknockdown"));
    s=st(AW_PW_NONE,AW_PE_DEATH,0);s.knocked=2;s.swim=1;assert(!strcmp(pick(s,&o),"swimdeathknockout"));
    s=st(AW_PW_NONE,AW_PE_DEATH,0);s.roll=4;assert(!strcmp(pick(s,&o),"death5"));
    s=st(3,AW_PE_ATTACK,0);s.attack=AW_PA_CHOP;s.follow=AW_PF_LARGE;
    assert(!strcmp(pick(s,&o),"weapononehand") && !strcmp(o.start,"chop start") && !strcmp(o.stop,"chop large follow stop"));
    s=st(AW_PW_NONE,AW_PE_ATTACK,0);s.attack=AW_PA_THRUST;assert(!strcmp(pick(s,&o),"handtohand") && !strcmp(o.start,"thrust start"));
    s=st(9,AW_PE_ATTACK,0);assert(!strcmp(pick(s,&o),"bowandarrow") && !strcmp(o.start,"shoot start"));
    s=st(AW_PW_SPELL,AW_PE_ATTACK,0);s.range=AW_PR_TARGET;assert(!strcmp(pick(s,&o),"spellcast") && !strcmp(o.start,"target start"));
    s=st(5,AW_PE_EQUIP,0);assert(!strcmp(pick(s,&o),"weapontwowide") && !strcmp(o.start,"equip start"));
    s=st(AW_PW_SPELL,AW_PE_UNEQUIP,0);assert(!strcmp(pick(s,&o),"spellcast") && !strcmp(o.stop,"unequip stop"));
    s=st(6,AW_PE_INVENTORY,0);assert(!strcmp(pick(s,&o),"inventoryweapontwowide"));
    s=st(9,AW_PE_INVENTORY,0);assert(!strcmp(pick(s,&o),"inventoryweapononehand"));
    s=st(11,AW_PE_JUMP,0);assert(!strcmp(pick(s,&o),"jump1h"));
    s=st(AW_PW_NONE,AW_PE_BLOCK,0);assert(!strcmp(pick(s,&o),"shield") && !strcmp(o.start,"block start"));
    s=st(AW_PW_PICKPROBE,AW_PE_ATTACK,0);assert(!strcmp(pick(s,&o),"pickprobe") && !strcmp(o.start,"start") &&
                                                !strcmp(o.stop,"stop"));
    /* PICKPROBE-HELD-MODEL-70 (v0.0.73): a lockpick or probe readied is the player's stance as a weapon's (OpenMW 0.51
     * weapontype.cpp: the PickProbe type, short group 1h, long group pickprobe; character.cpp updateWeaponState draws and
     * puts it away by its long group's equip and unequip keys, its use "start" to "stop"); before, the player state
     * took no tool and the body played the fists' handtohand group with the pick in the hand */
    assert(AW_PickPlayerState(AW_PW_PICKPROBE,2,1,AW_PM_NONE,0,0,0,0,&s) && !strcmp(pick(s,&o),"idle1h") && o.loop);
    assert(AW_PickPlayerState(AW_PW_PICKPROBE,2,1,AW_PM_FORWARD,1,0,0,0,&s) && !strcmp(pick(s,&o),"runforward1h"));
    assert(AW_PickPlayerState(AW_PW_PICKPROBE,1,1,AW_PM_NONE,0,0,0,0,&s) && s.event==AW_PE_EQUIP &&
           !strcmp(pick(s,&o),"pickprobe") && !strcmp(o.start,"equip start") && !strcmp(o.stop,"equip stop"));
    assert(AW_PickPlayerState(AW_PW_PICKPROBE,4,0,AW_PM_NONE,0,0,0,0,&s) && s.event==AW_PE_UNEQUIP &&
           !strcmp(pick(s,&o),"pickprobe") && !strcmp(o.start,"unequip start") && !strcmp(o.stop,"unequip stop"));
    assert(AW_PickPlayerState(AW_PW_PICKPROBE,3,1,AW_PM_NONE,0,AW_PA_SLASH,0,0,&s) && s.event==AW_PE_ATTACK &&
           !strcmp(pick(s,&o),"pickprobe") && !strcmp(o.start,"start") && !strcmp(o.stop,"stop"));
    assert(!AW_PickPlayerState(AW_PW_PICKPROBE,2,1,AW_PM_NONE,0,0,0,1,&s));             /* no stance in water */
    {   /* a table without the pickprobe group: its draw is the one-handed long blade's (getWeaponAnimation) */
        s=st(AW_PW_PICKPROBE,AW_PE_EQUIP,0);
        assert(AW_AnimPick(&s,no_pickprobe_has,NULL,&o) && !strcmp(o.group,"weapononehand") && !strcmp(o.start,"equip start"));
    }
    {   /* the player's body through its one mapping: the readied tool keeps its stance, never the fists' */
        aw_pick_player_t in;memset(&in,0,sizeof(in));
        in.weapon=AW_PW_PICKPROBE;in.hand=2;in.goal=1;
        assert(AW_PickPlayerBody(&in,&s) && s.weapon==AW_PW_PICKPROBE && !strcmp(pick(s,&o),"idle1h"));
        in.move=AW_PM_LEFT;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"walkleft1h"));
        in.move=AW_PM_NONE;in.hand=3;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"pickprobe"));
        in.hand=2;in.react=AW_PE_HIT;in.roll=1;assert(AW_PickPlayerBody(&in,&s) && s.weapon==AW_PW_PICKPROBE);
        in.react=0;in.swim=1;assert(AW_PickPlayerBody(&in,&s) && s.weapon==AW_PW_PICKPROBE && s.swim);
        printf("lockpick and probe ok: idle1h stance, pickprobe draw, use and put-away, the one-handed draw without it\n");
    }
    /* CREATURE-COMBAT-ANIM-GROUPS-54: a creature attacks with one of its own attack1..3, start to stop.
     * CREATURE-ATTACK-PICTURE-DAMAGE-APART-69: the one of the fight's attack type (attack1 chop, attack2 slash, attack3
     * thrust: the fight rolls it among the groups the table has, so the attack shown is the one whose damage lands), its
     * blow at its "hit" key, whatever the picker's own roll (OpenMW 0.53 character.cpp 894-907, 1083-1146); a type the
     * table has no group for falls back to a random one of those it has. Before, the group was the picker's own roll. */
    for(r=0;r<3;r++){
        char want[16];
        for(k=0;k<3;k++){
            s=st(AW_PW_NONE,AW_PE_ATTACK,0);s.attack=(unsigned char)r;s.roll=(unsigned char)(k*7+1);sprintf(want,"attack%d",r+1);
            assert(AW_AnimPick(&s,creature_has,NULL,&o) && !strcmp(o.group,want) && !strcmp(o.start,"start") &&
                   !strcmp(o.stop,"stop") && !strcmp(o.hit,"hit"));
        }
    }
    {   /* a creature with two attack groups: its thrust (type 2) has none: one of the two by the roll */
        int seen1=0,seen2=0;
        for(r=0;r<6;r++){
            s=st(AW_PW_NONE,AW_PE_ATTACK,0);s.attack=AW_PA_THRUST;s.roll=(unsigned char)r;
            assert(AW_AnimPick(&s,two_attacks_has,NULL,&o) && (!strcmp(o.group,"attack1") || !strcmp(o.group,"attack2")));
            seen1+=!strcmp(o.group,"attack1");seen2+=!strcmp(o.group,"attack2");
        }
        assert(seen1 && seen2);
        s=st(AW_PW_NONE,AW_PE_ATTACK,0);s.attack=AW_PA_SLASH;s.roll=0;s.swim=1;   /* in water without swimattack2 */
        assert(AW_AnimPick(&s,two_attacks_has,NULL,&o) && !strcmp(o.group,"attack2"));
        printf("creature attack groups ok: the fight's type picks attack1..3, a missing one a random one of the rest\n");
    }
    s=st(AW_PW_NONE,AW_PE_HIT,0);assert(AW_AnimPick(&s,creature_has,NULL,&o) && !strcmp(o.group,"hit1"));
    s=st(AW_PW_NONE,AW_PE_DEATH,0);s.roll=3;assert(AW_AnimPick(&s,creature_has,NULL,&o) && !strcmp(o.group,"death1"));
    /* WEAPONS-57: the player's body with a weapon (hand 1 drawing, 2 drawn, 3 swinging, 4 putting away) */
    assert(!AW_PickPlayerState(-1,2,1,AW_PM_NONE,0,0,0,0,&s));                       /* bare hands: AW_PickPlayerBody's (below) */
    assert(!AW_PickPlayerState(1,0,0,AW_PM_NONE,0,0,0,0,&s));                        /* carried, not drawn */
    assert(!AW_PickPlayerState(1,2,1,AW_PM_FORWARD,0,0,0,1,&s));                     /* swimming */
    assert(!AW_PickPlayerState(1,2,0,AW_PM_NONE,0,0,0,0,&s));                        /* goal: put away, state not yet 4 */
    assert(AW_PickPlayerState(1,2,1,AW_PM_NONE,0,0,0,0,&s) && !strcmp(pick(s,&o),"idle1h") && o.loop);
    assert(AW_PickPlayerState(4,2,1,AW_PM_FORWARD,1,0,0,0,&s) && !strcmp(pick(s,&o),"runforward2c"));
    assert(AW_PickPlayerState(6,2,1,AW_PM_BACK,0,0,0,0,&s) && !strcmp(pick(s,&o),"walkback2w"));
    assert(AW_PickPlayerState(0,2,1,AW_PM_LEFT,0,0,0,0,&s) && !strcmp(pick(s,&o),"walkleft1h"));    /* short blade */
    assert(AW_PickPlayerState(2,1,1,AW_PM_FORWARD,0,0,0,0,&s) && s.event==AW_PE_EQUIP &&
           !strcmp(pick(s,&o),"weapontwohand") && !strcmp(o.start,"equip start") && !strcmp(o.stop,"equip stop"));
    assert(AW_PickPlayerState(3,4,0,AW_PM_NONE,0,0,0,0,&s) && !strcmp(pick(s,&o),"weapononehand") && !strcmp(o.start,"unequip start"));   /* blunt: no group of its own */
    assert(AW_PickPlayerState(7,3,1,AW_PM_NONE,0,AW_PA_SLASH,0,0,&s) && !strcmp(pick(s,&o),"weapononehand") &&
           !strcmp(o.start,"slash start") && !strcmp(o.stop,"slash large follow stop"));                /* axe: 1h set */
    assert(AW_PickPlayerState(6,3,1,AW_PM_NONE,0,AW_PA_THRUST,0,0,&s) && !strcmp(pick(s,&o),"weapontwowide") &&
           !strcmp(o.start,"thrust start"));                                                             /* spear */
    assert(AW_PickPlayerState(5,3,1,AW_PM_NONE,0,99,0,0,&s) && !strcmp(pick(s,&o),"weapontwowide") && !strcmp(o.start,"chop start"));                       /* bad attack: chop */
    assert(AW_PickPlayerState(1,2,1,AW_PM_FORWARD,0,0,1,0,&s) && !strcmp(pick(s,&o),"jump1h") && !strcmp(o.loop_start,"loop start"));
    assert(AW_PickPlayerState(10,2,1,AW_PM_NONE,0,0,0,0,&s) && !strcmp(pick(s,&o),"idlecrossbow"));
    assert(AW_PickPlayerState(9,3,1,AW_PM_NONE,0,0,0,0,&s) && !strcmp(pick(s,&o),"bowandarrow") && !strcmp(o.start,"shoot start"));
    /* PLAYER-CASTING-59: the player's spell stance (magic ready): the open hands, raising, the cast by range */
    assert(AW_PickPlayerState(AW_PW_SPELL,2,1,AW_PM_NONE,0,0,0,0,&s) && !strcmp(pick(s,&o),"idlespell"));
    assert(AW_PickPlayerState(AW_PW_SPELL,1,1,AW_PM_NONE,0,0,0,0,&s) && !strcmp(pick(s,&o),"spellcast") && !strcmp(o.start,"equip start"));
    assert(AW_PickPlayerState(AW_PW_SPELL,4,0,AW_PM_NONE,0,0,0,0,&s) && !strcmp(pick(s,&o),"spellcast") && !strcmp(o.start,"unequip start"));
    assert(AW_PickPlayerState(AW_PW_SPELL,3,1,AW_PM_NONE,0,0,0,0,&s));
    s.range=AW_PR_TARGET;assert(!strcmp(pick(s,&o),"spellcast") && !strcmp(o.start,"target start") && !strcmp(o.stop,"target stop"));
    s.range=AW_PR_SELF;assert(!strcmp(pick(s,&o),"spellcast") && !strcmp(o.start,"self start"));
    assert(!AW_PickPlayerState(AW_PW_SPELL,2,1,AW_PM_NONE,0,0,0,1,&s));             /* swimming: no stance */
    /* PLAYER-PUNCH-THIRDPERSON-39 / TP-DRAW-WEAPON-LAGS-67: the fists raising, striking and lowering play the original's
     * handtohand group as a drawn weapon plays its own (the caller gives AW_PW_HANDTOHAND for the bare hands in those
     * states, aw_view.c body_stance_frame): equip, the attack by type, unequip. Since the assembled body (61b64c83f,
     * v0.0.59-dev5) the stance pick refused the bare hands, so the fists had no third-person draw, punch or lower. */
    assert(AW_PickPlayerState(AW_PW_HANDTOHAND,1,1,AW_PM_NONE,0,0,0,0,&s) && s.event==AW_PE_EQUIP &&
           !strcmp(pick(s,&o),"handtohand") && !strcmp(o.start,"equip start") && !strcmp(o.stop,"equip stop"));
    assert(AW_PickPlayerState(AW_PW_HANDTOHAND,3,1,AW_PM_NONE,0,AW_PA_CHOP,0,0,&s) && s.event==AW_PE_ATTACK &&
           !strcmp(pick(s,&o),"handtohand") && !strcmp(o.start,"chop start") && !strcmp(o.stop,"chop large follow stop"));
    assert(AW_PickPlayerState(AW_PW_HANDTOHAND,3,1,AW_PM_FORWARD,0,AW_PA_THRUST,0,0,&s) &&
           !strcmp(pick(s,&o),"handtohand") && !strcmp(o.start,"thrust start"));
    assert(AW_PickPlayerState(AW_PW_HANDTOHAND,4,0,AW_PM_NONE,0,0,0,0,&s) && s.event==AW_PE_UNEQUIP &&
           !strcmp(pick(s,&o),"handtohand") && !strcmp(o.start,"unequip start"));
    assert(!AW_PickPlayerState(AW_PW_HANDTOHAND,3,1,AW_PM_NONE,0,AW_PA_CHOP,0,1,&s));   /* swimming: the body's own */
    {   /* PLAYER-ANIM-GROUPS-NOT-PLAYED-66: the player body's sneak, turn on the spot, hit, knockdown and knockout, each
         * action and the group it selects (OpenMW character.cpp refreshMovementAnims / refreshHitRecoilAnims) */
        aw_pick_player_t in;int k;
        memset(&in,0,sizeof(in));in.weapon=AW_PW_NONE;
        /* PLAYER-READY-MOVEMENT-39: nothing drawn goes through the same mapping (before: 0, the body's own layout, whose
         * groups face forward only) */
        assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"idle") && !o.upper[0]);
        in.sneak=1;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"idlesneak") && o.loop);   /* sneak idle */
        in.move=AW_PM_FORWARD;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"sneakforward"));
        in.move=AW_PM_BACK;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"sneakback"));
        in.move=AW_PM_LEFT;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"sneakleft"));
        in.move=AW_PM_RIGHT;in.run=1;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"sneakright"));   /* no run sneaking */
        /* PLAYER-SNEAK-NOT-HELD-69: the sneak gait plays at the speed over the sneak animation's own (33.5452 original
         * units/s, OpenMW 0.53 character.cpp:745-747, x 0.25): a sneak at 40.5 units/s (a Speed 75 Nord's walk 54 x
         * fSneakSpeedMultiplier 0.75) plays 4.83 times its own time; the walk's own speed (38.52) gave 1.05, the body
         * glided. Within .25 and the original's cap of 10. */
        {float r=AW_PickSneakRate(40.5f);assert(r>4.82f && r<4.84f && r>3*(40.5f/38.52f));}
        assert(AW_PickSneakRate(AW_PICK_SNEAK_SPEED)>.999f && AW_PickSneakRate(AW_PICK_SNEAK_SPEED)<1.001f);
        assert(AW_PickSneakRate(0)==.25f && AW_PickSneakRate(1000)==10);
        in.move=AW_PM_NONE;in.run=0;in.turn=AW_PM_TURNLEFT;
        assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"idlesneak"));       /* no turning while sneaking */
        in.sneak=0;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"turnleft"));    /* turn on the spot */
        in.turn=AW_PM_TURNRIGHT;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"turnright"));
        /* PLAYER-READY-MOVEMENT-39: walking, nothing drawn: the walk of its direction, no turn (before: 0, the layout's
         * walk forward for every direction); in water the swim set (before: 0, the layout's swim forward) */
        in.move=AW_PM_FORWARD;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"walkforward") &&
                                     !strcmp(o.loop_start,"loop start") && !strcmp(o.loop_stop,"loop stop"));
        in.move=AW_PM_BACK;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"walkback"));
        in.move=AW_PM_LEFT;in.run=1;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"runleft"));in.run=0;
        in.move=AW_PM_NONE;in.swim=1;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"swimturnright"));
        in.turn=0;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"idleswim"));
        in.move=AW_PM_BACK;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"swimwalkback"));
        in.weapon=8;in.hand=2;in.goal=1;in.move=AW_PM_LEFT;                        /* a drawn axe in water: no stance */
        assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"swimwalkleft"));
        in.weapon=AW_PW_NONE;in.move=AW_PM_NONE;in.swim=0;in.turn=AW_PM_TURNRIGHT;
        /* the fists up with nothing in the hand: the hand-to-hand stance, a punch its handtohand swing (before: 0) */
        in.hand=3;in.goal=1;assert(AW_PickPlayerBody(&in,&s) && s.event==AW_PE_ATTACK && !strcmp(pick(s,&o),"handtohand"));
        in.hand=2;in.move=AW_PM_BACK;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"walkbackhh"));
        in.move=AW_PM_NONE;in.turn=0;in.air=1;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"jumphh"));
        in.air=0;in.hand=0;in.goal=0;in.turn=AW_PM_TURNRIGHT;
        /* the drawn stance: its own turn and the sneak gaits */
        in.weapon=1;in.hand=2;in.goal=1;in.turn=AW_PM_TURNLEFT;
        assert(AW_PickPlayerBody(&in,&s) && !strncmp(pick(s,&o),"turnleft",8));
        in.turn=0;in.sneak=1;in.move=AW_PM_FORWARD;
        assert(AW_PickPlayerBody(&in,&s) && !strncmp(pick(s,&o),"sneakforward",12));
        in.move=AW_PM_NONE;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"idlesneak"));
        in.sneak=0;in.weapon=AW_PW_SPELL;in.turn=AW_PM_TURNRIGHT;
        assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"spellturnright"));  /* the spell stance turning */
        in.turn=0;
        /* the hit recovery: hit1..hitN by the roll, over any stance */
        in.react=AW_PE_HIT;
        for(k=0;k<5;k++){char want[8];in.roll=k;assert(AW_PickPlayerBody(&in,&s) && s.event==AW_PE_HIT);
            pick(s,&o);snprintf(want,sizeof(want),"hit%d",k%5+1);assert(!strncmp(o.group,"hit",3));
            if(has(NULL,want))assert(!strcmp(o.group,want));}
        in.weapon=AW_PW_NONE;in.hand=0;in.goal=0;assert(AW_PickPlayerBody(&in,&s) && !strncmp(pick(s,&o),"hit",3));
        in.react=AW_PE_KNOCKDOWN;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"knockdown"));
        in.react=AW_PE_KNOCKOUT;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"knockout") && !strcmp(o.loop_start,"loop start"));
        in.weapon=7;in.hand=3;in.goal=1;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"knockout"));   /* over a swing */
        in.react=AW_PE_KNOCKDOWN;in.swim=1;assert(AW_PickPlayerBody(&in,&s) && s.swim && !strcmp(pick(s,&o),"swimknockdown"));
    }
    {   /* PLAYER-READY-MOVEMENT-39: the whole matrix of the player body (every weapon group and stance, drawn or not,
         * walking, running, sneaking, turning, standing, jumping, swimming): one mapping, a group of the table in every
         * cell, of the move's own kind and direction; the stances with no gait of their own (the spell stance, the
         * crossbow) move on the plain or one-handed group with their standing group on the upper body (OpenMW 0.51
         * character.cpp fallbackShortWeaponGroup, BlendMask_LowerBody) */
        static const int weapons[]={AW_PW_NONE,AW_PW_HANDTOHAND,AW_PW_SPELL,0,1,2,3,4,5,6,7,8,9,10,11};
        static const char *const fwd[]={"walkforward","walkforwardhh","walkforward","walkforward1h","walkforward1h",
            "walkforward2c","walkforward1h","walkforward2c","walkforward2w","walkforward2w","walkforward1h","walkforward2c",
            "walkforward1h","walkforward1h","walkforward1h"};
        static const char *const idle[]={"idle","idlehh","idlespell","idle1h","idle1h","idle2c","idle1h","idle2c",
            "idle2w","idle2w","idle1h","idle2c","idle1h","idlecrossbow","idle1h"};
        static const char *const dir[]={"","forward","back","left","right"};
        aw_pick_player_t in;int wi,mv,rn,sn,sw,ar,tn,cells=0,upper=0;
        for(wi=0;wi<(int)(sizeof(weapons)/sizeof(weapons[0]));wi++)
        for(mv=AW_PM_NONE;mv<=AW_PM_RIGHT;mv++)for(rn=0;rn<2;rn++)for(sn=0;sn<2;sn++)for(sw=0;sw<2;sw++)
        for(ar=0;ar<2;ar++)for(tn=0;tn<3;tn++){
            char want[32];
            if((sw && ar) || (tn && mv))continue;                                   /* no jump in water; a turn stands */
            memset(&in,0,sizeof(in));in.weapon=weapons[wi];in.move=mv;in.run=rn;in.sneak=sn;in.swim=sw;in.air=ar;
            in.turn=tn==0?0:tn==1?AW_PM_TURNLEFT:AW_PM_TURNRIGHT;
            if(weapons[wi]!=AW_PW_NONE){in.hand=2;in.goal=1;}
            assert(AW_PickPlayerBody(&in,&s));
            assert(AW_AnimPick(&s,has,NULL,&o) && has(NULL,o.group));             /* never no group: never a glide */
            cells++;
            if(o.upper[0]){upper++;assert(has(NULL,o.upper));}
            if(sw){                                                                 /* water: the swim set, no stance */
                assert(!strncmp(o.group,mv?"swim":tn?"swimturn":"idleswim",mv?4:tn?8:8) && !o.upper[0]);
                if(mv){snprintf(want,sizeof(want),"swim%s%s",rn?"run":"walk",dir[mv]);assert(!strcmp(o.group,want));}
                continue;
            }
            if(ar){assert(!strncmp(o.group,"jump",4));continue;}                    /* in the air: the stance's jump */
            if(mv){                                                                 /* a gait of the move's direction */
                assert(strstr(o.group,dir[mv]));
                assert(!strncmp(o.group,sn?"sneak":rn?"run":"walk",sn?5:rn?3:4));
                if(!sn && !rn && mv==AW_PM_FORWARD)assert(!strcmp(o.group,fwd[wi]));
                assert(!strcmp(o.loop_start,"loop start") && !strcmp(o.loop_stop,"loop stop"));
            }else if(tn && !sn)assert(strstr(o.group,"turn"));                     /* turning on the spot */
            else assert(!strcmp(o.group,sn?"idlesneak":idle[wi]));                 /* standing */
            /* the legs-only gaits keep the stance's standing group on the upper body */
            if(mv && (weapons[wi]==AW_PW_SPELL || weapons[wi]==10))
                assert(!strcmp(o.upper,sn?"idlesneak":weapons[wi]==10?"idlecrossbow":"idlespell"));
            if(mv && weapons[wi]!=AW_PW_SPELL && weapons[wi]!=10)assert(!o.upper[0]);
        }
        /* the spell stance's and the crossbow's jump: the plain or one-handed jump on the legs, the stance above */
        memset(&in,0,sizeof(in));in.weapon=AW_PW_SPELL;in.hand=2;in.goal=1;in.air=1;in.sneak=1;
        assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"jump") && !strcmp(o.upper,"idlespell"));
        in.weapon=10;assert(AW_PickPlayerBody(&in,&s) && !strcmp(pick(s,&o),"jump1h") && !strcmp(o.upper,"idlecrossbow"));
        printf("player body matrix: %d cells, each with a group of the table; %d move on the legs only\n",cells,upper);

        /* a draw, swing or put-away over the legs' own group (Priority_WeaponLowerBody under the gait, the jump, the
         * sneak); standing, the whole body */
        {aw_pick_state_t legs;
        memset(&in,0,sizeof(in));in.weapon=8;in.hand=3;in.goal=1;in.attack=AW_PA_CHOP;
        assert(AW_PickPlayerBody(&in,&s) && s.event==AW_PE_ATTACK && !AW_PickPlayerLegs(&in,&s,&legs));   /* standing */
        in.move=AW_PM_FORWARD;assert(AW_PickPlayerBody(&in,&s) && AW_PickPlayerLegs(&in,&s,&legs) &&
                                     !strcmp(pick(legs,&o),"walkforward2c"));
        in.run=1;in.move=AW_PM_LEFT;assert(AW_PickPlayerBody(&in,&s) && AW_PickPlayerLegs(&in,&s,&legs) &&
                                           !strcmp(pick(legs,&o),"runleft2c"));
        in.run=0;in.move=AW_PM_NONE;in.sneak=1;assert(AW_PickPlayerBody(&in,&s) && AW_PickPlayerLegs(&in,&s,&legs) &&
                                                       !strcmp(pick(legs,&o),"idlesneak"));
        in.sneak=0;in.air=1;assert(AW_PickPlayerBody(&in,&s) && AW_PickPlayerLegs(&in,&s,&legs) &&
                                   !strcmp(pick(legs,&o),"jump2c"));
        in.air=0;in.hand=1;in.move=AW_PM_BACK;                                     /* drawing while walking back */
        assert(AW_PickPlayerBody(&in,&s) && s.event==AW_PE_EQUIP && AW_PickPlayerLegs(&in,&s,&legs) &&
               !strcmp(pick(legs,&o),"walkback2c"));
        in.hand=2;assert(AW_PickPlayerBody(&in,&s) && !AW_PickPlayerLegs(&in,&s,&legs));   /* no event: no layer */
        in.hand=3;in.swim=1;assert(AW_PickPlayerBody(&in,&s) && !AW_PickPlayerLegs(&in,&s,&legs));}   /* water */

        /* the clock of a group played round (AW_PickLoopStep): the lead-in once, then the loop keys; kept per group
         * across the picks of other groups. The maintainer's case on v0.0.70-dev7: after a blow taken, the expired hit was
         * picked every frame before the stance, and the stance's clock started again at every change of the picked
         * group, so the two-handed walk (walkforward2c: frames 1760..1770, loop 1762..1770 in the release table, 8 a
         * second) showed its first frame only. The old clock, kept here as the model of the cause, against the new. */
        {aw_pick_clock_t c;float t_old=0;int f,i,old_seen[16]={0},new_seen[16]={0},old_n=0,new_n=0;
        char last_old[AW_PICK_NAME]="";
        memset(&c,0,sizeof(c));
        for(i=0;i<40;i++){                       /* 2 s at 20 frames a second, a walk at 1.4 times its own speed */
            /* old: the hit picked first (group hit1), then the walk: each change of the picked group set t to 0 */
            if(strcmp(last_old,"hit1"))t_old=0;strcpy(last_old,"hit1");
            if(strcmp(last_old,"walkforward2c"))t_old=0;strcpy(last_old,"walkforward2c");
            f=1760+(int)((t_old+=.05f*1.4f)*8);if(f>1770)f=1770;
            if(!old_seen[f-1760]++)old_n++;
            /* new: the hit is not picked again once played; the walk's clock is its own */
            f=AW_PickLoopStep(&c,"walkforward2c",1760,1762,1770,1770,8,.05f*1.4f);
            assert(f>=1760 && f<1770);
            if(i>=8)assert(f>=1762);             /* past the lead-in (2 frames, 0.18 s): the loop only */
            if(!new_seen[f-1760]++)new_n++;
            if(i==20){                           /* a hit played over it: another group's clock, this one goes on */
                aw_pick_clock_t h;memset(&h,0,sizeof(h));
                (void)AW_PickLoopStep(&h,"hit1",689,-1,-1,697,8,.05f);
            }
        }
        printf("two-handed walk, 2 s after a blow taken: old clock %d frame(s) of 11, new clock %d\n",old_n,new_n);
        assert(old_n==1 && new_n>=8);
        /* a different group starts from its start; the same group goes on where it was */
        f=AW_PickLoopStep(&c,"runforward2c",1804,1806,1813,1814,8,0);assert(f==1804);
        f=AW_PickLoopStep(&c,"runforward2c",1804,1806,1813,1814,8,.3f);assert(f==1806);
        /* no loop keys: round from start to the frame before stop (its pose again), as the layout's idle 0..20 */
        memset(&c,0,sizeof(c));
        for(i=0;i<44;i++){f=AW_PickLoopStep(&c,"idle",0,-1,-1,21,8,.125f);assert(f>=0 && f<=20);}
        assert(AW_PickLoopStep(&c,"one",5,-1,-1,5,8,1)==5);}

        /* the jump: the takeoff from "start" to "loop start" (held in the air), the landing from "loop stop" to "stop"
         * (jump2c: 1974, 1976, 1976, 1979); before, the stance held its loop start only */
        assert(AW_PickJumpFrame(1974,1976,1976,1979,0,0)==1974 && AW_PickJumpFrame(1974,1976,1976,1979,0,.5f)==1975);
        assert(AW_PickJumpFrame(1974,1976,1976,1979,0,1)==1976 && AW_PickJumpFrame(1974,1976,1976,1979,1,0)==1976);
        assert(AW_PickJumpFrame(1974,1976,1976,1979,1,1)==1979 && AW_PickJumpFrame(1974,-1,-1,1979,1,1)==1979);
    }
    {   /* aiwander.cpp getRandomIdle: the dancers' chances; one roll per idle, the highest under its chance wins */
        static const unsigned char dancer[8]={20,20,20,10,0,0,0,80},r1[8]={50,50,50,50,50,50,50,60},r2[8]={15,90,90,90,90,90,90,90};
        assert(AW_PickWanderIdle(dancer,100,40,r1)==9);
        assert(AW_PickWanderIdle(dancer,100,40,r2)==2);
        assert(AW_PickWanderIdle(dancer,30,40,r1)==0);
    }

    /* coverage: every state the game logic can be in */
    for(w=AW_PW_PICKPROBE;w<=AW_PW_LAST;w++)for(e=0;e<AW_PE_COUNT;e++)for(m=0;m<AW_PM_COUNT;m++)
    for(r=0;r<2;r++)for(sw=0;sw<4;sw++)for(i=0;i<9;i++)for(storm=0;storm<2;storm++)for(k=0;k<27;k++){
        idle=idles[i];
        if(e!=AW_PE_NONE && (m || r || idle || storm))continue;          /* one-shots: the rest does not matter */
        if(e==AW_PE_NONE && k)continue;
        s=st(w,e,m);s.run=(unsigned char)r;s.swim=(unsigned char)(sw&1);s.sneak=(unsigned char)(sw>>1);s.idle=(unsigned char)idle;
        s.storm=(unsigned char)storm;s.attack=(unsigned char)(k%3);s.follow=(unsigned char)(k/3%3);s.range=(unsigned char)(k%3);
        s.knocked=(unsigned char)(k/9);s.roll=(unsigned char)k;
        if(AW_AnimPick(&s,has,NULL,&o))mark(o.group);
    }
    /* the catalogue: exactly the tables' groups, each with its hook */
    for(i=0;i<aw_pick_catalogue_count;i++){
        int at=find(aw_pick_catalogue[i].group),j;
        if(at<0){printf("catalogue row %s: not a group of the tables\n",aw_pick_catalogue[i].group);missing++;}
        for(j=0;j<i;j++)assert(strcmp(aw_pick_catalogue[j].group,aw_pick_catalogue[i].group));
        assert(aw_pick_catalogue[i].hook && aw_pick_catalogue[i].hook[0]);
        if(at>=0 && !strncmp(aw_pick_catalogue[i].hook,"pick:",5) && !reached[at]){
            printf("NOT HOOKED: %s (no state picks it)\n",aw_pick_catalogue[i].group);missing++;
        }
        if(at>=0 && !strncmp(aw_pick_catalogue[i].hook,"view:",5) && !reached[at]){
            printf("NOT HOOKED: %s (its plain name is never picked)\n",aw_pick_catalogue[i].group);missing++;
        }
    }
    for(i=0;i<count;i++){
        int j,in=0;
        for(j=0;j<aw_pick_catalogue_count;j++)if(!strcmp(aw_pick_catalogue[j].group,names[i]))in=1;
        if(!in){printf("NOT IN THE CATALOGUE: %s\n",names[i]);missing++;}
    }
    printf("%d groups, %d catalogue rows, %d problems\n",count,aw_pick_catalogue_count,missing);
    assert(!missing);
    return 0;
}
