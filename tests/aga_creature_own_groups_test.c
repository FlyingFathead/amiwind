/* SPDX-License-Identifier: GPL-2.0-or-later
 * Host fixture (tests/test_creature_pick_own_groups.py, CREATURE-NIXHOUND-HUMAN-MOVES-67): the group choice
 * (aw_animpick_rules.inc AW_AnimPick) for a creature that is not two-legged, on its own files' groups only, as
 * aw_animkit.c own_groups_only answers for it, against the appended view the lookup answered before: its own groups and
 * the shared humanoid table's after them (CREATURE-APPENDED-TABLE-54). The original gives the humanoid animations to a
 * two-legged creature alone (OpenMW apps/openmw/mwrender/creatureanimation.cpp; mwmechanics/character.cpp
 * getWeaponAnimation, getWeaponShortGroup and the random attack of a non-bipedal creature; read, not copied). */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_animpick.h"

/* a goblin's own file (its attack1..3, hits and death) and a few groups of the shared humanoid table */
static const char *const own[]={"idle","idle2","walkforward","runforward","attack1","attack2","attack3","hit1","hit2",
    "death1",0};
static const char *const humanoid[]={"idle","idle1h","idlehh","idle2c","walkforward","walkforward1h","walkforwardhh",
    "runforward","handtohand","weapononehand","weapontwohand","shield","hit1","knockdown","turnleft","death1",0};
static int in(const char *const *g,const char *n) {int i;for(i=0;g[i];i++)if(!strcmp(g[i],n))return 1;return 0;}
static int appended_has(void *c,const char *n) {(void)c;return in(own,n) || in(humanoid,n);}
static int own_has(void *c,const char *n) {(void)c;return in(own,n);}
static aw_pick_state_t st(int weapon,int event,int move) {
    aw_pick_state_t s;memset(&s,0,sizeof(s));s.weapon=(signed char)weapon;s.event=(unsigned char)event;s.move=(unsigned char)move;
    return s;
}

int main(void) {
    aw_pick_t o;aw_pick_state_t s;int roll,k;
    static const int carried[2]={0,AW_PW_HANDTOHAND};      /* a short blade (the goblin's), nothing (an ash zombie) */
    /* BEFORE, the appended view: the humanoid one-handed chop for the goblin's blade, the humanoid punch and the
     * fists-up stance for a creature without a weapon */
    s=st(0,AW_PE_ATTACK,AW_PM_NONE);assert(AW_AnimPick(&s,appended_has,NULL,&o) && !strcmp(o.group,"weapononehand"));
    s=st(AW_PW_HANDTOHAND,AW_PE_ATTACK,AW_PM_NONE);assert(AW_AnimPick(&s,appended_has,NULL,&o) && !strcmp(o.group,"handtohand"));
    s=st(AW_PW_HANDTOHAND,AW_PE_NONE,AW_PM_NONE);assert(AW_AnimPick(&s,appended_has,NULL,&o) && !strcmp(o.group,"idlehh"));
    s=st(0,AW_PE_EQUIP,AW_PM_NONE);assert(AW_AnimPick(&s,appended_has,NULL,&o) && !strcmp(o.group,"weapononehand"));
    /* NOW, its own groups only: one of its own attack1..3 start to stop whatever it carries; since v0.0.70-dev6 the one
     * of the fight's attack type, whose damage lands, its blow at its "hit" key (CREATURE-ATTACK-PICTURE-DAMAGE-APART-69:
     * the fight rolls the type among the groups the table has), whatever the picker's own roll */
    for(k=0;k<2;k++)for(roll=0;roll<6;roll++){
        s=st(carried[k],AW_PE_ATTACK,AW_PM_NONE);s.roll=(unsigned char)(roll*5+3);s.attack=(unsigned char)(roll%3);
        assert(AW_AnimPick(&s,own_has,NULL,&o) && !strncmp(o.group,"attack",6) && o.group[6]=='1'+roll%3 && !o.group[7]);
        assert(!strcmp(o.start,"start") && !strcmp(o.stop,"stop") && !strcmp(o.hit,"hit"));
    }
    /* its own idle and walk (no weapon stance), no draw and no put-away (the weapon is in the hand at once), no block */
    for(k=0;k<2;k++){
        s=st(carried[k],AW_PE_NONE,AW_PM_NONE);assert(AW_AnimPick(&s,own_has,NULL,&o) && !strcmp(o.group,"idle"));
        s=st(carried[k],AW_PE_NONE,AW_PM_FORWARD);assert(AW_AnimPick(&s,own_has,NULL,&o) && !strcmp(o.group,"walkforward"));
        s=st(carried[k],AW_PE_EQUIP,AW_PM_NONE);assert(!AW_AnimPick(&s,own_has,NULL,&o));
        s=st(carried[k],AW_PE_UNEQUIP,AW_PM_NONE);assert(!AW_AnimPick(&s,own_has,NULL,&o));
    }
    s=st(0,AW_PE_BLOCK,AW_PM_NONE);assert(!AW_AnimPick(&s,own_has,NULL,&o));
    s=st(0,AW_PE_HIT,AW_PM_NONE);s.roll=1;assert(AW_AnimPick(&s,own_has,NULL,&o) && !strcmp(o.group,"hit2"));
    printf("creature own groups: its own attack1..3, idle and walk; no humanoid stance, draw or swing\n");
    return 0;
}
