/* SPDX-License-Identifier: GPL-2.0-or-later
 * WEREWOLF-PLAYER-NO-ATTACK-73 (v0.0.74): the werewolf's own sound rules alone, aw_combat_rules.c and aw_move_rules.c.
 * OpenMW 0.51 (read, not copied): mwmechanics/character.cpp playSwishSound 3068-3087 (a werewolf's swing is a WolfSwing),
 * mwmechanics/combat.cpp getHandToHandDamage 516-523 (a werewolf's blow that the roll let through is a WolfHit on the
 * victim, before the block of npc.cpp hit 667) and character.cpp 2516-2544 (the player's WolfRun loop: moving, running,
 * not sneaking, not swimming, the claws put away, alive, not down, in the form). */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_combat.h"
#include "aw_combat_were.h"
#include "aw_move.h"

int main(void) {
    aw_swing_t out;aw_move_inputs_t in,base;
    /* the swing: every swing of a werewolf is a WolfSwing; a blow that connected (health, fatigue, blocked) a WolfHit too;
     * a miss and a swing at nobody none */
    memset(&out,0,sizeof(out));
    assert(AW_CombatWerewolfSwingSounds(NULL)==AW_WOLF_SWING);
    out.outcome=AW_HIT_MISS;assert(AW_CombatWerewolfSwingSounds(&out)==AW_WOLF_SWING);
    out.outcome=AW_HIT_HEALTH;assert(AW_CombatWerewolfSwingSounds(&out)==(AW_WOLF_SWING|AW_WOLF_HIT));
    out.outcome=AW_HIT_BLOCKED;assert(AW_CombatWerewolfSwingSounds(&out)==(AW_WOLF_SWING|AW_WOLF_HIT));
    out.outcome=AW_HIT_FATIGUE;assert(AW_CombatWerewolfSwingSounds(&out)==(AW_WOLF_SWING|AW_WOLF_HIT));
    printf("werewolf swing sounds ok: WolfSwing on every swing, WolfHit on a blow that connected\n");

    /* the run: the claws put away (werewolf 1), running, on foot, alive, up */
    memset(&base,0,sizeof(base));base.werewolf=1;base.running=1;
    in=base;assert(AW_MoveWolfRunSound(&in,1)==1);
    assert(AW_MoveWolfRunSound(&in,0)==0);                       /* standing: none */
    assert(AW_MoveWolfRunSound(NULL,1)==0);
    in=base;in.werewolf=0;assert(AW_MoveWolfRunSound(&in,1)==0);   /* out of the form */
    in=base;in.werewolf=2;assert(AW_MoveWolfRunSound(&in,1)==0);   /* the claws readied: a weapon type */
    in=base;in.running=0;assert(AW_MoveWolfRunSound(&in,1)==0);    /* walking */
    in=base;in.sneaking=1;assert(AW_MoveWolfRunSound(&in,1)==0);
    in=base;in.swimming=1;assert(AW_MoveWolfRunSound(&in,1)==0);
    in=base;in.dead=1;assert(AW_MoveWolfRunSound(&in,1)==0);
    in=base;in.knocked=1;assert(AW_MoveWolfRunSound(&in,1)==0);    /* knocked down: the hit state */
    printf("werewolf run sound ok: only running with the claws put away, on foot, alive and up\n");
    return 0;
}
