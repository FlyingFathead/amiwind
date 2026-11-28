/* SPDX-License-Identifier: GPL-2.0-or-later
 * WEREWOLF-BODY-63, WEREWOLF-TRANSFORM-RULES-PARTIAL-68 (v0.0.68): the player's change of form on the game state
 * (engine/aga/src/aw_were_rules.c), as the original's setWerewolf (OpenMW 0.51 mwmechanics/mechanicsmanagerimp.cpp
 * 1880-1937, read not copied): every item taken off, the werewolf robe added and worn in the robe slot, the temporary
 * effects ended (a worn item's and a script's base modifier are not temporary), the player's attributes and skills kept
 * and the werewolf's set (Acrobatics stays), no change when the form is already so; back: the robe taken off and away,
 * his own stats given back, nothing put back on. The robe is never listed (class.cpp showsInInventory), but in the
 * player's own inventory while he is not a werewolf (the debug route). Fifty changes leave the state as after the
 * first; the save keeps the form and the robe; New Game clears both. Fails on the old engine: there was no robe, no
 * purge and no such rule file. Run by tests/test_werewolf_change.py.
 * v0.0.69 (WEREWOLF-TRANSFORM-RULES-PARTIAL-68; OpenMW 0.51 mwworld/player.cpp setWerewolfStats 100-126, restoreStats
 * 77-98): the werewolf's Speed stands at its setting whatever fortified it (a birthsign's +25 kept aside and given
 * back), the health's base and current health doubled (fWereWolfHealth) and halved again, the kept modifiers in the save
 * (AWWF version 2; a version 1 block still read). Fails on the v0.0.68 rule: the Speed read 90 + 25 = 115 in the form
 * (the dev5 session of 27 November 2026) and the health stayed 100. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_were_rules.h"
#include "aw_effects.h"

static aw_inventory_item_t shirt, sword, ring, robe;
static void item (aw_inventory_item_t *it, const char *id, int category, unsigned slots)
{
    memset (it, 0, sizeof(*it));
    strcpy (it->id, id);
    it->category = category;
    it->slots = slots;
    it->flags = AW_INV_EQUIP | AW_INV_EQUIP_SUPPORTED;
}
static int worn_slots (void)
{
    int i, n = 0;
    for (i=0 ; i<AW_INVENTORY_SLOTS ; i++)
        n += aw_state.inventory.equipped[i][0] != 0;
    return n;
}
/* the werewolf's settings as the compiler packs them: 35 stats a byte each, four to a number, high byte first */
static int pack (const int *v, int32_t *out)
{
    int i;
    memset (out, 0, 9 * sizeof(*out));
    for (i=0 ; i<35 ; i++)
        out[i/4] |= (int32_t)((uint32_t)(v[i] & 255) << (8 * (3 - i % 4)));
    for (i=35 ; i<36 ; i++)
        out[i/4] |= (int32_t)(255u << (8 * (3 - i % 4)));
    return 9;
}

int main (void)
{
    aw_were_t w;
    aw_actor_t p;
    aw_were_report_t r;
    int32_t numbers[9];
    int v[35], i, n, rows, cycle;
    unsigned char block[256];
    uint32_t refs[4];
    aw_were_t back;
    memset (&w, 0, sizeof(w));
    memset (&aw_state, 0, sizeof(aw_state));
    memset (&p, 0, sizeof(p));
    p.reference = AW_ACTOR_PLAYER_REF;
    for (i=0 ; i<8 ; i++)
        p.attr_base[i] = (short)(40 + i);
    for (i=0 ; i<27 ; i++)
        p.skill_base[i] = (short)(10 + i);
    p.dyn_base[0] = p.dyn_cur[0] = 100;
    item (&shirt, "common_shirt_01", AW_INV_CLOTHING, 1U << AW_SLOT_SHIRT);
    item (&sword, "iron saber", AW_INV_WEAPON, 1U << AW_SLOT_RIGHT);
    item (&ring, "ring_1", AW_INV_CLOTHING, (1U << AW_SLOT_LRING) | (1U << AW_SLOT_RRING));
    item (&robe, AW_WERE_ROBE, AW_INV_CLOTHING, 1U << AW_SLOT_ROBE);
    assert (AW_ItemAdd (&aw_state, shirt.id, 1) && AW_ItemAdd (&aw_state, sword.id, 1) && AW_ItemAdd (&aw_state, ring.id, 1));
    assert (AW_InventoryEquip (&aw_state, &shirt) && AW_InventoryEquip (&aw_state, &sword) && AW_InventoryEquip (&aw_state, &ring));
    assert (worn_slots () == 3);
    /* the effects on him: a cast Fortify Strength (a spell's), a Light from no source (a potion's or a script cast's),
     * the ring's Constant Effect Shield and a script's Resist Fire base modifier */
    assert (AW_EffectsLand (&p, 79, 0, 10, 30, 5) && p.attr_mod[0] == 10);
    assert (AW_EffectsLand (&p, AW_EFFECT_LIGHT, AW_EFFECT_NO_ARG, 20, 60, AW_EFFECT_NO_SOURCE));
    i = !strcmp (aw_state.inventory.equipped[AW_SLOT_LRING], ring.id) ? AW_SLOT_LRING : AW_SLOT_RRING;   /* the ring's slot */
    assert (!strcmp (aw_state.inventory.equipped[i], ring.id));
    assert (AW_EffectsLand (&p, AW_EFFECT_SHIELD, AW_EFFECT_NO_ARG, 5, AW_EFFECT_CONSTANT, AW_EFFECT_SOURCE_CONSTANT + i));
    assert (AW_EffectsBaseModify (p.reference, 90, 20));
    assert (AW_EffectsCountOn (p.reference) == 4);
    /* a permanent modifier no effect record carries: the Steed's +25 Speed as the character sheet gives it */
    p.attr_mod[4] = 25;
    /* the werewolf's settings: Strength 150, Agility 150, Speed 90 (Bloodmoon's fWereWolfSpeed), Hand-to-hand 100,
     * Acrobatics 80 (it stays: SetWerewolfAcrobatics sets it), the rest none */
    for (i=0 ; i<35 ; i++)
        v[i] = 255;
    v[0] = 150;
    v[3] = 150;
    v[4] = 90;
    v[8 + 26] = 100;
    v[8 + 20] = 80;
    n = pack (v, numbers);
    assert (aw_were_health_mult == AW_WERE_HEALTH_MULT_DEFAULT);

    /* (b) into the form */
    assert (AW_WereChange (&w, 1, &aw_state, &robe, &p, numbers, n, &r) == 1);
    assert (w.player && r.changed && r.taken_off == 3 && r.robe_added && r.robe_worn && !r.robe_removed && r.stats == 1);
    assert (worn_slots () == 1 && !strcmp (aw_state.inventory.equipped[AW_SLOT_ROBE], AW_WERE_ROBE));
    assert (AW_StateGet (&aw_state, AW_ITEM, AW_WERE_ROBE) == 1);
    assert (AW_StateGet (&aw_state, AW_ITEM, shirt.id) == 1 && AW_StateGet (&aw_state, AW_ITEM, sword.id) == 1);
    /* the cast and the Light ended (the Fortify undone), the ring's Shield went with the ring, the script's stays */
    assert (r.purged == 2 && p.attr_mod[0] == 0 && AW_EffectsCountOn (p.reference) == 1);
    assert (AW_EffectsMagnitude (p.reference, 90, AW_EFFECT_NO_ARG) == 20 && AW_EffectsMagnitude (p.reference, AW_EFFECT_SHIELD, AW_EFFECT_NO_ARG) == 0);
    /* his own kept, the werewolf's set; Acrobatics and the stats without a setting stay */
    assert (w.kept && w.attr[0] == 40 && w.skill[26] == 36);
    assert (p.attr_base[0] == 150 && p.attr_base[3] == 150 && p.attr_base[1] == 41 && p.skill_base[26] == 100);
    assert (p.skill_base[20] == 30);
    /* the Speed stands at 90 (not 90 + 25), the +25 kept aside; the health's base and current health doubled */
    assert (p.attr_base[4] == 90 && p.attr_mod[4] == 0 && w.mods_kept && w.attr_mod[4] == 25 && r.mods_cleared == 1);
    assert (p.dyn_base[0] == 200 && p.dyn_cur[0] == 200 && r.health_before == 100 && r.health_after == 200);
    printf ("on: %d taken off, robe added %d worn %d, %d effects ended, strength %d, hand-to-hand %d, speed %d, health %.0f\n",
            r.taken_off, r.robe_added, r.robe_worn, r.purged, p.attr_base[0], p.skill_base[26],
            p.attr_base[4] + p.attr_mod[4], p.dyn_base[0]);
    /* the robe is never listed: not in a container's, a corpse's or a trade list, not in his own window while a
     * werewolf (it does not open then); his own window lists it while he is himself (the debug route) */
    assert (!AW_WereItemShown (AW_WERE_ROBE, 0, 1) && !AW_WereItemShown (AW_WERE_ROBE, 0, 0));
    assert (!AW_WereItemShown (AW_WERE_ROBE, 1, 1) && AW_WereItemShown (AW_WERE_ROBE, 1, 0));
    assert (AW_WereItemShown (shirt.id, 0, 1) && AW_WereItemShown ("WerewolfRobe2", 0, 1));
    assert (AW_WERE_ROBE_ID ("werewolfrobe") && !AW_WERE_ROBE_ID ("common_shirt_01"));
    /* no change when the form is already so: the robe stays one, worn */
    assert (AW_WereChange (&w, 1, &aw_state, &robe, &p, numbers, n, &r) == 0 && !r.changed);
    assert (AW_StateGet (&aw_state, AW_ITEM, AW_WERE_ROBE) == 1 && worn_slots () == 1 && p.attr_base[0] == 150);

    /* (d) the save keeps the form (AWWF) and the robe worn (the inventory): one robe after the load, never two */
    refs[0] = 8403236;
    n = AW_WerePack (block, sizeof(block), &w, refs, 1);
    assert (n == 99);
    memset (&back, 0, sizeof(back));
    {
        int count = 0;
        uint32_t got[4];
        assert (AW_WereUnpack (block, n, &back, got, 4, &count) == 99 && count == 1 && got[0] == 8403236);
        assert (AW_WereUnpack (block, n - 1, &back, got, 4, &count) == -1);
    }
    assert (back.player && back.kept && back.attr[0] == 40 && back.skill[26] == 36);
    assert (back.mods_kept && back.attr_mod[4] == 25 && back.attr_mod[0] == 0);
    {
        /* a version 1 block (a game saved by v0.0.63 to v0.0.68): the same bytes without the modifiers: read, none kept */
        unsigned char old[256];
        aw_were_t was;
        int count = 0;
        uint32_t got[4];
        memcpy (old, block, 83);
        old[4] = 1;
        old[5] &= 3;
        memset (&was, 0x55, sizeof(was));
        assert (AW_WereUnpack (old, 83, &was, got, 4, &count) == 83 && count == 1 && was.player && was.kept);
        assert (!was.mods_kept && was.attr_mod[4] == 0 && was.attr[0] == 40);
    }
    {
        /* the robe is an ordinary row of the item table and the robe slot's id: what a save writes of the inventory (the
         * save codec's own tests carry every row and slot); a copy of the table, as the save takes, holds it once */
        aw_state_t snap = aw_state;
        assert (AW_ItemsClone (&snap.items, &aw_state.items));
        assert (AW_StateGet (&snap, AW_ITEM, AW_WERE_ROBE) == 1 && !strcmp (snap.inventory.equipped[AW_SLOT_ROBE], AW_WERE_ROBE));
        printf ("save: the form in AWWF (%d bytes), the robe %d in the inventory, worn in the robe slot\n", n,
                (int)AW_StateGet (&snap, AW_ITEM, AW_WERE_ROBE));
        AW_ItemsFree (&snap);
    }

    /* (c) back: the robe taken off and away, his own stats back, nothing put back on */
    assert (AW_WereChange (&w, 0, &aw_state, &robe, &p, NULL, 0, &r) == 1);
    assert (!w.player && !w.kept && r.robe_removed && r.stats == 2 && !r.robe_added);
    assert (worn_slots () == 0 && AW_StateGet (&aw_state, AW_ITEM, AW_WERE_ROBE) == 0);
    assert (AW_StateGet (&aw_state, AW_ITEM, shirt.id) == 1 && AW_StateGet (&aw_state, AW_ITEM, ring.id) == 1);
    assert (p.attr_base[0] == 40 && p.attr_base[3] == 43 && p.skill_base[26] == 36 && p.skill_base[20] == 30);
    assert (AW_EffectsCountOn (p.reference) == 1);
    /* his own Speed with the +25 again, the health halved to its base, full */
    assert (p.attr_base[4] == 44 && p.attr_mod[4] == 25 && !w.mods_kept && r.mods_cleared == 1);
    assert (p.dyn_base[0] == 100 && p.dyn_cur[0] == 100 && r.health_before == 200 && r.health_after == 100);
    printf ("off: robe removed %d, strength %d, hand-to-hand %d, worn %d, speed %d, health %.0f\n", r.robe_removed,
            p.attr_base[0], p.skill_base[26], worn_slots (), p.attr_base[4] + p.attr_mod[4], p.dyn_base[0]);
    /* 50 changes on and off: the state is as after the first (rows, counts, stats, effects) */
    rows = AW_ItemCount (&aw_state);
    for (cycle=0 ; cycle<50 ; cycle++)
    {
        assert (AW_WereChange (&w, 1, &aw_state, &robe, &p, numbers, 9, &r) && r.robe_worn && w.player);
        assert (worn_slots () == 1 && p.attr_base[0] == 150);
        assert (AW_WereChange (&w, 0, &aw_state, &robe, &p, NULL, 0, &r) && r.robe_removed && !w.player);
    }
    assert (AW_ItemCount (&aw_state) == rows && worn_slots () == 0 && AW_StateGet (&aw_state, AW_ITEM, AW_WERE_ROBE) == 0);
    for (i=0 ; i<8 ; i++)
        assert (p.attr_base[i] == 40 + i);
    for (i=0 ; i<27 ; i++)
        assert (p.skill_base[i] == 10 + i);
    assert (AW_EffectsCountOn (p.reference) == 1 && !w.kept);
    assert (p.attr_mod[4] == 25 && p.dyn_base[0] == 100 && p.dyn_cur[0] == 100);
    printf ("50 changes: item rows %d as after the first, robe 0, worn 0, stats own, effects 1, speed modifier %d, "
            "health %.0f\n", AW_ItemCount (&aw_state), p.attr_mod[4], p.dyn_base[0]);
    /* the image's fWereWolfHealth (aw_crime.c reads the line; the host sets it before the change) */
    aw_were_health_mult = 3.0f;
    assert (AW_WereChange (&w, 1, &aw_state, &robe, &p, numbers, 9, &r) && p.dyn_base[0] == 300 && p.dyn_cur[0] == 300);
    p.dyn_cur[0] = 120;                                              /* hurt in the form */
    assert (AW_WereChange (&w, 0, &aw_state, &robe, &p, NULL, 0, &r) && p.dyn_base[0] == 100 && p.dyn_cur[0] == 100);
    aw_were_health_mult = AW_WERE_HEALTH_MULT_DEFAULT;

    /* WEREWOLF-KILLS-NOT-RESET-69 (OpenMW 0.53 mwmechanics/npcstats.cpp NpcStats::setWerewolf): the werewolf kills start
     * again at 0 at every change into the form; a change that changes nothing and the change back leave the count, so
     * a script reads this night's kills until the next change. Fails on the old rule: the count of an earlier night
     * stayed (3 below), so every night after the first kill read as fed. */
    w.kills = 3;                                                     /* an earlier night's */
    assert (AW_WereChange (&w, 1, &aw_state, &robe, &p, numbers, 9, &r) && w.player && w.kills == 0);
    w.kills = 2;                                                     /* two people killed this night */
    assert (AW_WereChange (&w, 1, &aw_state, &robe, &p, numbers, 9, &r) == 0 && w.kills == 2);   /* already so */
    assert (AW_WereChange (&w, 0, &aw_state, &robe, &p, NULL, 0, &r) && !w.player && w.kills == 2);
    assert (AW_WereChange (&w, 1, &aw_state, &robe, &p, numbers, 9, &r) && w.kills == 0);        /* the next night */
    assert (AW_WereChange (&w, 0, &aw_state, &robe, &p, NULL, 0, &r) && w.kills == 0);
    printf ("kills: 0 at each change into the form, kept by the change back\n");

    /* a robe given by hand (dbg give werewolfrobe): the change adds one more and wears it; back: one taken away, the
     * given one stays, not worn (the original's add and remove of one) */
    assert (AW_ItemAdd (&aw_state, AW_WERE_ROBE, 1));
    assert (AW_WereChange (&w, 1, &aw_state, &robe, &p, numbers, 9, &r) && AW_StateGet (&aw_state, AW_ITEM, AW_WERE_ROBE) == 2);
    assert (AW_WereChange (&w, 0, &aw_state, &robe, &p, NULL, 0, &r) && AW_StateGet (&aw_state, AW_ITEM, AW_WERE_ROBE) == 1);
    assert (worn_slots () == 0);
    assert (AW_ItemAdd (&aw_state, AW_WERE_ROBE, -1));
    /* no robe in this game's data (an image without Bloodmoon): the form holds without it; no player record: the
     * inventory alone */
    assert (AW_InventoryEquip (&aw_state, &shirt));
    assert (AW_WereChange (&w, 1, &aw_state, NULL, &p, numbers, 9, &r) && w.player && !r.robe_added && worn_slots () == 0);
    assert (AW_WereChange (&w, 0, &aw_state, NULL, &p, NULL, 0, &r) && !w.player && !r.robe_removed && p.attr_base[0] == 40);
    assert (AW_WereChange (&w, 1, &aw_state, &robe, NULL, numbers, 9, &r) && r.robe_worn && !r.stats && !r.purged);
    assert (AW_WereChange (&w, 0, &aw_state, &robe, NULL, NULL, 0, &r) && r.robe_removed);

    /* a form saved by v0.0.63 to v0.0.68 (an AWWF version 1 block: no modifiers kept, the health never multiplied): the
     * change back gives the stats back and leaves the modifiers and the health as they are (not halved) */
    {
        aw_were_t old;
        aw_actor_t q;
        memset (&old, 0, sizeof(old));
        memset (&q, 0, sizeof(q));
        old.player = 1;
        old.kept = 1;
        for (i=0 ; i<8 ; i++)
            old.attr[i] = (short)(40 + i);
        for (i=0 ; i<27 ; i++)
            old.skill[i] = (short)(10 + i);
        q.reference = AW_ACTOR_PLAYER_REF;
        q.attr_base[4] = 150;
        q.attr_mod[4] = 25;
        q.dyn_base[0] = q.dyn_cur[0] = 80;
        assert (AW_WereChange (&old, 0, &aw_state, &robe, &q, NULL, 0, &r) && !old.player && r.stats == 2);
        assert (q.attr_base[4] == 44 && q.attr_mod[4] == 25 && q.dyn_base[0] == 80 && q.dyn_cur[0] == 80 && !r.mods_cleared);
        printf ("an older save's form: stats back, modifiers and health as they were (%.0f)\n", q.dyn_base[0]);
    }

    /* New Game: the state reset (story and globals) and the werewolf state's (aw_mwhost.c forced_reset): neither the
     * form nor the robe survives */
    assert (AW_WereChange (&w, 1, &aw_state, &robe, &p, numbers, 9, &r) && w.player);
    AW_StateReset ();
    memset (&w, 0, sizeof(w));
    assert (!w.player && AW_StateGet (&aw_state, AW_ITEM, AW_WERE_ROBE) == 0 && worn_slots () == 0);
    printf ("new game: form %d, robe %d, worn %d\n", w.player, (int)AW_StateGet (&aw_state, AW_ITEM, AW_WERE_ROBE), worn_slots ());
    return 0;
}
