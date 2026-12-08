/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_BOUND_H
#define AW_BOUND_H
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72): the Bound effects give the player their weapon or armour while they last,
 * as the original does (OpenMW 0.53 mwmechanics/spelleffects.cpp addBoundItem 184-217, removeBoundItem 219-276, the
 * effect's start 664-696 and its end 1100-1127; mechanicsmanagerimp.cpp isBoundItem 854-884; read, not copied):
 * - the start: one item of the id its game setting names (sMagicBound...ID: Bound_Dagger and the others in
 *   Morrowind.esm) is added and worn in its first slot, and the item that slot held is remembered; Bound Gloves gives
 *   both gauntlets; a weapon in the right hand is drawn at once. An item that cannot be worn (a beast race's helm or
 *   boots) ends the effect at once (the original sets its time to 0) and goes again; Bound Gloves' other gauntlet too.
 * - the end: one item goes (the worn one when one is worn); when it was worn, the remembered item, still carried, is
 *   worn again. An item no longer carried (given away) is not looked for.
 * - a bound item (any id the twelve settings name, whatever its case) cannot be dropped, put in a container or given
 *   to a companion (sBarterDialog12; OpenMW mwgui/draganddrop.cpp 107-113, itemtransfer.hpp 33-36, companionwindow.cpp
 *   85-88) and is never offered for sale (mwgui/tradeitemmodel.cpp 194-195);
 * - the save holds it: while an item is held, the item its slot held before is a named fact of the saved game
 *   ("amiwind:bound:" and the item's setting, its value the remembered item's id hash, 1 when the slot was empty, 0 =
 *   none), so a game saved under the effect and loaded wears that item again at the effect's end (OpenMW keeps it in
 *   the player's saved state: mwworld/player.cpp setPreviousItem 429-441, written 308 and read 406).
 * The player's only. The host polls once a frame: one item is held for each active entry of an effect (two spells
 * with Bound Dagger, or one spell naming it twice, give two daggers; each entry's end takes one, and the earlier item
 * is worn again at the last). Pure: the host's
 * functions and the player's state are passed in (tests/test_magic_parity.py BoundItemTests runs it with the real
 * inventory rules). */
#include "aw_inventory.h"
#define AW_BOUND_ITEMS 12
/* the effects (OpenMW ESM::MagicEffect; 126 between them is Extra Spell, which gives none) */
#define AW_EFFECT_BOUND_DAGGER 120
#define AW_EFFECT_BOUND_LONGSWORD 121
#define AW_EFFECT_BOUND_MACE 122
#define AW_EFFECT_BOUND_BATTLE_AXE 123
#define AW_EFFECT_BOUND_SPEAR 124
#define AW_EFFECT_BOUND_LONGBOW 125
#define AW_EFFECT_BOUND_CUIRASS 127
#define AW_EFFECT_BOUND_HELM 128
#define AW_EFFECT_BOUND_BOOTS 129
#define AW_EFFECT_BOUND_SHIELD 130
#define AW_EFFECT_BOUND_GLOVES 131
typedef struct {
    int (*active)(int effect);                              /* how many active entries of EFFECT the player has */
    int (*read)(const char *id,aw_inventory_item_t *out);   /* the item record of ID (any case); 0 none */
    int (*can_equip)(const aw_inventory_item_t *it);        /* the equip refusals (a beast race, the body); NULL none */
    int (*text)(const char *key,char *out,int size);        /* a game setting's text; 0 when the host has none */
    void (*changing)(int after);                            /* 0 before and 1 after the worn items change */
    void (*refused)(int effect);                            /* EFFECT's item could not be worn: the effect ends */
    void (*drawn)(void);                                    /* a weapon given to the right hand: drawn at once */
    /* the saved game's named facts (aw_state.h aw_state_fact_get / _set: the world change list, saved with the game;
     * setting 0 drops one); NULL: nothing remembered across a save */
    int (*fact_get)(const char *id,int32_t *out);
    int (*fact_set)(const char *id,int32_t value);
} aw_bound_host_t;
/* bound item I (0..AW_BOUND_ITEMS-1): its effect, its game setting and that setting's value in Morrowind.esm */
int AW_BoundEffect(int i);
const char *AW_BoundSetting(int i);
const char *AW_BoundDefault(int i);
/* bound item I's id: the setting's text when the host has it (read once), else Morrowind.esm's */
const char *AW_BoundId(const aw_bound_host_t *h,int i);
/* 1 when ID is one of the bound items (any case) */
int AW_BoundItem(const aw_bound_host_t *h,const char *id);
/* One step for the player's state S. FRESH 1 after a New Game or a load: what is remembered comes from the saved game's
 * facts (nothing without them); a carried item counts as given while its effect is active, or when the facts say it
 * was given (a save made after the effect's end, before its item went: taken now); a fact with no such item goes; an
 * active effect without its item (a save from before this rule) is given it. How many items were given or taken. */
int AW_BoundStep(aw_state_t *s,const aw_bound_host_t *h,int fresh);
/* given, taken, refused (could not be worn), the remembered item worn again */
void AW_BoundCounts(unsigned long out[4]);
/* forgets the remembered items, the settings read and the counts */
void AW_BoundReset(void);
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72): any other person or creature that casts a Bound effect, as the original
 * treats every actor (OpenMW 0.53 spelleffects.cpp: addBoundItem at each entry's start and removeBoundItem at its end,
 * 184-276; the start does nothing on an actor without an inventory store, 664-696; a death clears the active spells,
 * which takes the items, activespells.cpp 669-673): how many of a bound item it should carry: one for each of the
 * ENTRIES active entries of the item's effect (Bound Gloves: each gauntlet) while it is ALIVE and HOLDS items (an NPC,
 * or a creature whose record has the weapon and shield flag), else none. The engine's pass (aw_mwhost.c
 * bound_actors_tick) adds or takes the difference on the actor's record. */
int AW_BoundActorWant(int entries,int alive,int holds);
#endif
