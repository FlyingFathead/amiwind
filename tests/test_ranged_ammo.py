# SPDX-License-Identifier: GPL-3.0-only
"""Ranged fighters shoot the rounds their records carry, and out of rounds they weigh their weapons again as the
original does (ARENA-RANGED-NO-AMMO-69).

What was wrong: a fighter read its rounds only from a live actor record, which the combat playground's fighters do
not have (the playground spawns them from the record id, with no placed reference), so every bow, crossbow and thrown
fighter there was out of ammunition at its first shot although its record carries rounds; and out of rounds every
ranged fighter went to its fists with the bow still in its hand and its bow stance, whatever melee weapon it carried.
What is right now (OpenMW apps/openmw/mwmechanics/aicombataction.cpp prepareNextAction 202-228 and
ActionWeapon::prepare 99-118, weaponpriority.cpp rateWeapon 22-144 and rateAmmo 146-165, combat.cpp
adjustWeaponDamage 452-476, character.cpp updateWeaponState 1359-1360, 1381-1412, 1426-1480; read, not copied): the
rounds come from the live record, else from the record's own list in the actor table (read, never written, less what
the fight spent); out of rounds a bow or crossbow rates 0, the best weapon left is taken up (sheet, held model and
stance), none above 0 is hand to hand with the weapon put away (a creature with its own attacks again); rounds that
come back on the live record (an AddItem) weigh the weapons again.

Natively: tests/aga_combat_rules_test.c (the rating) and tests/aga_combat_test.c (a playground fighter's rounds and
its longsword, a live record's round, its fists and the bow again after an AddItem, a creature archer's own attacks).
Here the wiring the native fixtures do not compile (the held model's swap in aw_items.c, the stance in aw_animkit.c),
by the source."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start)]


class RoundsTests(unittest.TestCase):
    def setUp(self):
        self.combat = code('aw_combat.c')

    def test_the_rounds_come_from_the_record_with_or_without_a_reference(self):
        carried = body(self.combat, 'static int carried(slot_t *s,aw_actor_t **live,int *items,int *counts,'
                                    'int *equipped,int max) {')
        self.assertIn('aw_actor_t *a=AW_MwscriptActorOf(s->e,NULL),own;', carried)
        self.assertIn('(row=AW_ActorFind(s->f.id))==AW_ACTOR_NONE', carried)    # no reference: the record's own list
        self.assertIn('own.base=(uint16_t)row;a=&own;', carried)
        self.assertIn('counts[i]-=s->spent[k].count;', carried)                  # less what the fight spent
        read = body(self.combat, 'static void ammo_read(slot_t *s) {')
        self.assertIn('n=carried(s,&live,items,counts,equipped,CARRIED);', read)
        self.assertNotIn('AW_MwscriptActorOf', read)
        shot = body(self.combat, 'static void shot_fire(slot_t *s,edict_t *p) {')
        self.assertIn('(void)AW_ActorRemoveItem(a,s->ammo_item,1);s->inv_sig=record_sig(a);', shot)
        self.assertIn('else if(s->ammo_item>=0)spent_add(s,s->ammo_item);', shot)   # never written into the table

    def test_out_of_rounds_the_weapons_are_weighed_again(self):
        think = body(self.combat, 'static void think(slot_t *s,edict_t *p,float dt) {')
        self.assertIn('if(s->ammo_left<=0)rerate(s,p);', think)
        # the shot as the chosen action (the action loop (v0.0.74): ready = in range and in sight, action_ready)
        self.assertIn('if(s->ready && s->act==ACT_WEAPON && AW_COMBAT_RANGED(s->f.weapon) && s->ammo_left>0){', think)
        self.assertIn('if(a && record_sig(a)!=s->inv_sig)rerate(s,p);', think)   # rounds back: weighed again
        self.assertIn('if(a && record_sig(a)!=s->inv_sig)s->ammo_known=0;', think)   # rounds taken: counted again
        self.assertNotIn('ammo_out', self.combat)
        # ACTOR-FIGHT-WEAPON-NEVER-RERATED-69: the weighing and the take-up are two parts since v0.0.76
        rerate = body(self.combat, 'static int weapons_weigh(slot_t *s,edict_t *p,weigh_t *w) {') + body(self.combat, 'static void weapons_take(slot_t *s,const weigh_t *w,int decided) {')
        # weighed against the enemy: the player, or since v0.0.70 the actor it fights (ACTOR-SHOTS-ONLY-AT-PLAYER-69)
        self.assertIn('const aw_fighter_t *foe=foe_slot?&foe_slot->f:&you;', rerate)
        self.assertIn('AW_CombatRateWeapon(&aw_combat_settings,&s->f,foe,&it,it.type,0,0,melee,', rerate)  # rateAmmo
        self.assertIn('AW_CombatRateWeapon(&aw_combat_settings,&s->f,foe,&it,-1,arrow,bolt,melee,', rerate)
        self.assertIn('bare_hands(s);wield_set(s,-1);', rerate)
        self.assertIn('(void)AW_CombatCreatureWeapon(&s->f,&chosen);', rerate)
        self.assertIn('wield_set(s,items[best]);', rerate)
        bare = body(self.combat, 'static void bare_hands(slot_t *s) {')
        self.assertIn('AW_CombatCreatureSheet(&b,s->f.id,&own))memcpy(s->f.damage,own.damage,sizeof(own.damage));', bare)
        # the masters' fAIRangeMeleeWeaponMult, as the builder's opening choice reads it
        self.assertIn('#define AI_RANGE_MELEE_WEAPON_MULT 5.0f', (SRC / 'aw_combat.c').read_text(encoding='utf-8'))
        self.assertIn("range_mult = _setting(kinds, 'fAIRangeMeleeWeaponMult', 5.)",
                      (ROOT / 'tools' / 'prepare_combat.py').read_text(encoding='utf-8'))

    def test_the_slot_starts_with_no_rows(self):
        engage = body(self.combat, 'int AW_CombatEngage(edict_t *e,const aw_fighter_t *fighter,const char *layout) {')
        self.assertIn('s->ranged_item=s->wield_item=-1;', engage)    # row 0 is the gold item, never a weapon


class HandAndStanceTests(unittest.TestCase):
    def setUp(self):
        self.combat = code('aw_combat.c')
        self.items = code('aw_items.c')
        self.kit = code('aw_animkit.c')

    def test_the_hand_changes_and_the_old_weapon_goes(self):
        wield = body(self.items, 'int AW_ItemsWield(edict_t *actor,edict_t *items[AW_ITEMS_KINDS],int item) {')
        self.assertLess(wield.index('ED_Free(items[0]);'), wield.index('e=ED_Alloc();'))   # unload the previous first
        self.assertIn('items[0]=NULL;', wield)
        self.assertIn('if(item==-2){i=own?own_item[own][0]:table[t].item[0];', wield)
        self.assertIn('spares[k].edict==NUM_FOR_EDICT(actor) && spares[k].item==(unsigned short)item', wield)
        # no new level string: the one class string a level of every item edict (HELD-ITEM-NAME-HUNK-GROWS-68)
        self.assertIn('name=item_classname();', wield)
        self.assertIn('e->v.classname=name;', wield)
        self.assertNotIn('ED_NewString', wield)
        self.assertIn('if(!items[1] || items[1]->free)shown_drop(items);', wield)
        put = body(self.combat, 'static void wield_set(slot_t *s,int item) {')
        self.assertIn('if(AW_AnimKitSheathes(s->e)){s->stowing=1;s->stow_until=(float)sv.time+sheathe_seconds;}', put)
        self.assertIn('else (void)AW_ItemsWield(s->e,s->item,-1);', put)
        self.assertIn('AW_ItemsWield(s->e,s->item,item==s->ranged_item?-2:item)', put)
        sheathed = body(self.combat, 'void AW_CombatSheathed(edict_t *e) {')
        self.assertIn('s->stowing){s->stowing=0;(void)AW_ItemsWield(e,s->item,-1);}', sheathed)
        physics = body(self.combat, 'void AW_CombatPhysics(void) {')
        self.assertIn('if(s->stowing && sv.time>=s->stow_until){s->stowing=0;(void)AW_ItemsWield(s->e,s->item,-1);}',
                      physics)

    def test_the_spare_weapons_are_loaded_at_the_spawn(self):
        prep = body(self.items, 'void AW_ItemsPrep(edict_t *actor) {')
        self.assertIn('spares_drop(n);', prep)
        self.assertIn('spares_prep(actor,n);', prep)
        spares = body(self.items, 'static void spares_prep(edict_t *actor,int n) {')
        self.assertIn('aw_items_spares(actor,items,paths,SPARES_EACH)', spares)
        self.assertIn('!(m=precache(paths[k]))', spares)
        for reset in ('void AW_ItemsSceneReset(void) {', 'static void level_check(void) {'):
            self.assertIn('spare_count=spares_full=0;', body(self.items, reset))
        self.assertIn('aw_items_spares=spares_of;', body(self.combat, 'void AW_CombatInit(void) {'))
        of = body(self.combat, 'static int spares_of(edict_t *e,unsigned short *out,char paths[][AW_ITEMS_PATH],int max) {')
        # only an actor whose record holds a ranged weapon; v0.0.74 (MAGIC-BOUND-ITEMS-NOT-GIVEN-72): after the bound
        # weapons its spells can give it, which come first
        self.assertIn('if(max<=0 || type<9 || type>11 ||', of)
        self.assertLess(of.index('effects=AW_ActorBoundEffects(&own);'), of.index('type=AW_ActorWeaponType(row);'))
        self.assertIn('AW_ActorItemHeld(items[i],path)<=0', of)
        held = body(code('aw_actorstate.c'), 'int AW_ActorItemHeld(int item,char out[AW_ACTOR_HELD_PATH]){')
        self.assertIn('return held_path(item,AITM_KIND_WEAPON,-1,out);', held)

    def test_the_stance_follows_the_weapon(self):
        drive = body(self.kit, 'static void drive(picker_t *p,edict_t *e,const aw_skel_table_t *t,const aw_anim_t *a,'
                               'int g,int storm,int were) {')
        self.assertIn('int w=AW_CombatWieldType(e);', drive)
        self.assertIn('if(w>=0 && p->weapon>=0)p->weapon=w;', drive)                 # weapon to weapon: at once
        self.assertIn('if(p->rearm){p->rearm=0;s.weapon=(signed char)p->weapon;s.event=AW_PE_EQUIP;over(p,t,s);}', drive)
        self.assertIn('else p->rearm=1;', drive)                                     # the fists after the put-away
        wield = body(self.combat, 'int AW_CombatWieldType(edict_t *e) {')
        self.assertIn('if(!s || !s->wield || s->were)return -100;', wield)
        self.assertIn('return s->f.weapon?s->f.weapon-1:-3;', wield)

    def test_declared_beside_their_callers(self):
        # aw_combat.h is keyed by the CHIM world stage and aw_items.h is read by a build stage: neither changes
        for name in ('AW_CombatWieldType', 'AW_CombatRateWeapon'):
            self.assertNotIn(name, (SRC / 'aw_combat.h').read_text(encoding='utf-8'))
        for name in ('AW_ItemsWield', 'aw_items_spares'):
            self.assertNotIn(name, (SRC / 'aw_items.h').read_text(encoding='utf-8'))
        self.assertNotIn('AW_ActorItemHeld', (SRC / 'aw_actorstate.h').read_text(encoding='utf-8'))


class ListedTests(unittest.TestCase):
    def test_the_module_is_shipped(self):
        self.assertIn('"tests/test_ranged_ammo.py"', (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
