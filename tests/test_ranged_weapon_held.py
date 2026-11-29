# SPDX-License-Identifier: GPL-3.0-only
"""A person who fights with a bow, crossbow or thrown weapon holds it (ACTOR-RANGED-WEAPON-NOT-HELD-69; read only, no
build).

Since ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 an actor holds the weapon and shield its own record has equipped (the actor
table row's weapon entry, which for a ranged fighter is its bow, crossbow or thrown weapon: tools/mwscript/actors.py
equipment(..., ranged=True)), drawn on the two bones its model's item tag names. The item prep (engine/aga/src/
aw_items.c AW_ItemsPrep) asked a record only when its model had a tag, and the builder writes a tag only for an actor
with a melee weapon or a shield to show (tools/npc_items.py carried_items, the melee choice). On the v0.0.70-dev4 image
71 of the 193 ranged fighter records (44 bow, 7 crossbow, 20 thrown) are skeletal models without a tag (a census of
that image's actor table and models): they played the bow, crossbow and thrown groups and shot
with an empty hand. Now a skeletal model of the stick figure's shape without a tag is asked too and, when its record
holds a weapon or a shield, takes the stick figure's item bones (the entry the carried lights already use: the weapon
bone 18 and the shield bone 9 of every shared actor table, tools/skeletal_actor.py STICK_BONES). The original draws
whatever the inventory's slot holds (OpenMW apps/openmw/mwrender/npcanimation.cpp showWeapons; read, not copied).

Which hand: the original hangs a bow on "Weapon Bone" when the skeleton has no "Weapon Bone Left" (OpenMW
mwrender/creatureanimation.cpp and npcanimation.cpp, the weapon type's attach bone with that fallback), and no original
skeleton has one; its bowandarrow keys hold the right arm out with the bow and draw the string with the left (the
original's base_anim keys at "shoot max attack": the weapon bone 7 units from the right hand, the left hand back at the
face, 50 units away). So the bow is on the weapon bone, as here.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def body(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start)]


class RangedWeaponHeldTests(unittest.TestCase):
    def setUp(self):
        self.items = code('aw_items.c')
        self.prep = body(self.items, 'void AW_ItemsPrep(edict_t *actor) {')

    def test_a_model_without_a_tag_is_asked_for_its_records_items(self):
        ask = self.prep.index('if(lazy && t<0 && tm<0 && n>0 && n<MAX_EDICTS){')
        self.assertIn('if(stick_shape(m,stick_scale) && (held=aw_items_held(actor,own[0],own[1]))>0)'
                      't=stick_new(m,&stick_armed);', self.prep)
        # before the own-items step, which then holds them (and does not read the record a second time)
        own = self.prep.index('if(lazy && (t>=0 || tm>=0)){')
        self.assertLess(ask, own)
        self.assertIn('(held>0 || (held=aw_items_held(actor,own[0],own[1]))>=0)', self.prep)
        # after the tables of the model and its mover are known: a tagged model keeps its own tag's bones
        self.assertLess(self.prep.index('t=entry_of(m);tm=mover?entry_of(mover):-1;'), ask)

    def test_the_shape_test_allocates_nothing_and_the_entry_has_the_stick_bones(self):
        shape = body(self.items, 'static int stick_shape(model_t *m,float scale[3]) {')
        for made in ('table_slot()', 'table_taken(', 'precache('):
            self.assertNotIn(made, shape)
        made = body(self.items, 'static int stick_new(model_t *m,unsigned long *made) {')
        self.assertIn('fresh.bone[0]=STICK_WEAPON_BONE;fresh.bone[1]=STICK_SHIELD_BONE;', made)
        self.assertIn('fresh.skel=1;', made)
        self.assertIn('if((at=entry_of(m))>=0)return at;', made)        # a model's one entry, shared

    def test_the_stick_bones_are_the_builders(self):
        import sys
        sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
        import skeletal_actor
        self.assertEqual(int(re.search(r'#define STICK_WEAPON_BONE (\d+)', self.items).group(1)),
                         skeletal_actor.STICK_BONES.index('weapon bone'))
        self.assertEqual(int(re.search(r'#define STICK_SHIELD_BONE (\d+)', self.items).group(1)),
                         skeletal_actor.STICK_BONES.index('shield bone'))

    def test_the_records_weapon_entry_is_the_ranged_fighters_weapon(self):
        actors = (ROOT / 'tools' / 'mwscript' / 'actors.py').read_text(encoding='utf-8')
        npc = actors[actors.index('    def _npc(self, key, fields):'):]
        npc = npc[:npc.index('\n    def ', 10)]
        self.assertIn('weapon, armor = self.pc.equipment(self.records, fields, level, ranged=True)', npc)
        self.assertIn("row['weapon'] = weapon[1] if weapon else None", npc)
        # and the held model of a weapon is its own mesh's item model
        self.assertIn("held=held_model(_text(_first(r['WEAP'][key], 'MODL'))))", actors)

    def test_the_spawn_counts_are_shown_and_start_with_the_level(self):
        self.assertIn('unsigned long AW_ItemsStickArmed(void) {return stick_armed;}', self.items)
        for head in ('void AW_ItemsSceneReset(void) {', 'static void level_check(void) {'):
            with self.subTest(head=head):
                self.assertIn('stick_armed=0;', body(self.items, head))
        self.assertIn('Held items on models without a tag (the stick figure\'s bones): %lu models.',
                      code('aw_animkit.c'))

    def test_the_drawn_items_of_such_an_actor_are_its_records(self):
        # the fight shows the set (AW_ItemsShow), the stance follows the record's weapon type (aw_animkit.c weapon_of)
        show = body(self.items, 'int AW_ItemsShow(edict_t *actor,edict_t *out[AW_ITEMS_KINDS]) {')
        self.assertIn('int i=own?own_item[own][k]:table[t].item[k];', show)
        self.assertIn('int w=AW_MwscriptWeaponType(e);', body(code('aw_animkit.c'), 'static int weapon_of(edict_t *e) {'))


if __name__ == '__main__':
    unittest.main()
