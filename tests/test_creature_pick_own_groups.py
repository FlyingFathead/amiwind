# SPDX-License-Identifier: GPL-3.0-only
"""CREATURE-NIXHOUND-HUMAN-MOVES-67 and the armed creatures' swings (NPC-WEAPON-USE-PARITY-69): a creature that is not
two-legged plays only its own animation files, as the original.

The original gives the shared humanoid animations (xbase_anim.kf) to a two-legged creature alone; a creature that is
not one has no weapon stance, draw or weapon swing unless its own files have them, and attacks with a random one of its
own attack1..3, also with a weapon in its hand (rule from OpenMW apps/openmw/mwrender/creatureanimation.cpp and
mwmechanics/character.cpp getWeaponAnimation, getWeaponShortGroup and the random attack of a non-bipedal creature).
A creature on the humanoid skeleton has its own groups appended to the shared humanoid table, and the animation pick
looked groups up in both, so a goblin swung the humanoid one-handed chop with its blade, Almalexia hers, and an ash
zombie or a nix-hound punched and walked with raised fists. Now the pick of such a creature asks its own groups only
(engine/aga/src/aw_animkit.c own_groups_only; the record's two-legged flag read once per actor, aw_mwhost.c
AW_MwscriptCreatureNotBiped). A two-legged creature (the skeletons, the dremora, the golden saints, the liches, Barilzar)
plays the humanoid groups of its weapon as before, as the original does.

Also the item tag's two bones, checked against the shared table's bone order: the weapon on the bone under the right
hand, the shield on the bone under the left (every person's and every creature's tag on that table names the same two).
The source checks fail on the code before the change; the group rules themselves run in the native fixture."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    """An engine file's source without its comments."""
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


class OwnGroupsSourceTests(unittest.TestCase):
    def test_every_pick_asks_the_actors_own_lookup(self):
        """BEFORE: every pick asked table_has, the whole appended table, the humanoid groups included."""
        kit = code('aw_animkit.c')
        calls = re.findall(r'AW_AnimPick\(&s,(\w+(?:\([^)]*\))?),', kit)
        # the draw and put-away, drive, the swing's and the hit's clocks, sheathing, and since v0.0.70-dev6 the count of a
        # creature's own attack groups (AW_AnimKitOwnAttacks, CREATURE-ATTACK-PICTURE-DAMAGE-APART-69)
        self.assertEqual(len(calls), 6)
        self.assertEqual(set(calls), {'has_of(p,e)', 'has_of(p,p->e)'})

    def test_own_groups_only_leaves_out_the_base_tables_groups(self):
        kit = code('aw_animkit.c')
        body = kit[kit.index('static int own_groups_only('):]
        body = body[:body.index('\n}\n')]
        self.assertIn('AW_SkelGroup(t,name)', body)
        self.assertIn('!(t->more && g>=t->own_groups)', body)
        has_of = kit[kit.index('static aw_pick_has_t has_of('):]
        self.assertIn('own_groups_only:table_has', has_of[:has_of.index('\n}\n')])

    def test_the_picker_reads_the_records_flag_once(self):
        kit = code('aw_animkit.c')
        self.assertIn('p->own_only=(unsigned char)(!were && AW_MwscriptCreatureNotBiped(e));', kit)
        host = code('aw_mwhost.c')
        body = host[host.index('int AW_MwscriptCreatureNotBiped(struct edict_s *e){'):]
        body = body[:body.index('\n}\n')]
        self.assertIn('row_of_edict(e)', body)
        self.assertIn('return b.kind==1 && !(b.flags&AWR_BIPEDAL);', body)


class TagBoneTests(unittest.TestCase):
    def test_the_weapon_hangs_under_the_right_hand_and_the_shield_under_the_left(self):
        """The shared humanoid table's bones in its order (skeletal_actor.STICK_BONES): the tag of a creature on it
        names the weapon bone (under the right hand) first and the shield bone (under the left) second, as the engine
        reads them (aw_items.c AW_ItemsParseSkel: weapon, then shield), so the shield is never on the striking hand."""
        import creature_held_tags
        import skeletal_actor
        bones = list(skeletal_actor.STICK_BONES)
        text = creature_held_tags.tag_text(100, bones)
        weapon, shield = skeletal_actor.read_skeletal_tag(text)['bones']
        self.assertEqual((bones[weapon], bones[weapon - 1]), ('weapon bone', 'bip01 r hand'))
        self.assertEqual((bones[shield], bones[shield - 1]), ('shield bone', 'bip01 l hand'))
        self.assertEqual(text.split('\n')[1:3], ['weapon -', 'shield -'])


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class OwnGroupsRuleTests(unittest.TestCase):
    def test_a_creature_on_its_own_groups_attacks_with_its_own_moves(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run(
            'aga_creature_own_groups_test.c', [SRC / 'aw_animkit_rules.c', SRC / 'aw_anim.c'],
            defines=['AW_ANIM_HOST_TEST'], cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


if __name__ == '__main__':
    unittest.main()
