"""MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76 and WEAPON-STRIKE-ENCHANT-NOT-CAST-61: the strike cast of aw_cast.c itself.

tests/aga_area_strike_test.c includes engine/aga/src/aw_cast.c whole, so its own strike_enchant (a blow's Cast When
Strikes, the player's and an actor's), shot_enchant (an enchanted round at the one it struck), touch_effects (the
player's Touch spell) and shot_enchant_at (a round that stopped on no actor) run as the game runs them, with the masters'
own effect rows: the Hellfire Staff's (we_hellfirestaff_en: Burden on Touch, Fire Damage 5 ft on Touch), the
PoisonGrip Arrow's (ebony_arrow_sadri_en: Paralyze and Poison 20 ft on Touch) and Wizard's Brand (Shock Damage 12 ft on
Touch). Everything the file calls outside itself is a stand-in that prints each landing: by whom, on whom, the range
and the effects. OpenMW 0.53 (read, not copied): combat.cpp applyOnStrikeEnchantment 49-69 and projectileHit 224-314,
spellcasting.cpp CastSpell::cast(item) 221-313, inflict 143-204 and explodeSpell 41-125, projectilemanager.cpp 624-630.
An area in feet is 21.33 original units a foot, a quarter of that in map units (5 ft 26.7, 12 ft 64, 20 ft 106.7).
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
NATIVE = os.name != 'nt' and shutil.which('cc') is not None


def run_fixture(*defines):
    """The fixture built against the engine tree (AMIWIND_RUNTIME_SOURCE or this repository's) and run: its output
    lines, or None and the compiler's words when it does not build."""
    src = Path(native.SOURCE).resolve() / 'src'
    with tempfile.TemporaryDirectory(prefix='aw-area-strike-') as tmp:
        native.tree_project_version().generate_native(ROOT / 'VERSION', Path(tmp))
        exe = Path(tmp) / 'h'
        built = subprocess.run(
            ['cc', '-std=gnu89', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
             '-fsanitize=address,undefined', '-fno-sanitize-recover=all', *['-D' + d for d in defines],
             '-include', str(ROOT / 'tests/aga_test_files.h'), '-I' + tmp, '-I' + str(src),
             str(ROOT / 'tests/aga_area_strike_test.c'), str(ROOT / 'tests/aga_hook_stubs.c'),
             str(src / 'aw_format.c'), str(src / 'aw_cast_rules.c'), '-lm', '-o', str(exe)],
            capture_output=True, text=True)
        if built.returncode:
            return None, built.stdout + built.stderr
        ran = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=60)
        if ran.returncode:
            return None, ran.stdout + ran.stderr
        return ran.stdout.splitlines(), ''


def section(out, title):
    """The lines between '-- TITLE' and the next '-- ' line."""
    at = out.index('-- ' + title) + 1
    end = next(i for i in range(at, len(out)) if out[i].startswith('-- '))
    return out[at:end]


@unittest.skipUnless(NATIVE, 'the fixture needs a Linux C compiler (the project containers)')
class StrikeCastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, cls.errors = run_fixture()

    def setUp(self):
        self.assertIsNotNone(self.out, self.errors)

    def test_an_on_strike_enchantment_with_an_area_reaches_every_actor_in_it(self):
        # the player's blow on actor 2: Burden and Fire Damage on it; the Fire Damage's 5 ft (26.7) on actors 3 (10 away),
        # 4 (20) and 6 (20); actor 5 (150) is out of it, the object 7 has no record, the striker is never reached
        self.assertEqual(section(self.out, 'the player strikes actor 2'), [
            'land by 1 on 2 range 1: 28 14', 'look 14 5 at 0 0 0',
            'land by 1 on 3 range 1: 14', 'land by 1 on 4 range 1: 14', 'land by 1 on 6 range 1: 14'])
        # an actor's blow with the same staff: the player (15 away) is one it reaches
        self.assertEqual(section(self.out, 'the npc strikes actor 2'), [
            'land by 6 on 2 range 1: 28 14', 'look 14 5 at 0 0 0',
            'land by 6 on player range 1: 14', 'land by 6 on 3 range 1: 14', 'land by 6 on 4 range 1: 14'])
        # its blow on the player: the area is around him (0 -15 0): actor 2 (15) and 3 (18), not 4 (35)
        self.assertEqual(section(self.out, 'the npc strikes the player'), [
            'land by 6 on 1 range 1: 28 14', 'look 14 5 at 0 -15 0',
            'land by 6 on 2 range 1: 14', 'land by 6 on 3 range 1: 14'])
        # actor 5 moved beside the one struck (20 away) is one of them
        self.assertEqual(section(self.out, 'the player strikes actor 2, actor 5 beside it'), [
            'land by 1 on 2 range 1: 28 14', 'look 14 5 at 0 0 0',
            'land by 1 on 3 range 1: 14', 'land by 1 on 4 range 1: 14', 'land by 1 on 5 range 1: 14',
            'land by 1 on 6 range 1: 14'])

    def test_the_strike_casts_by_its_charge_and_not_when_it_is_spent(self):
        # WEAPON-STRIKE-ENCHANT-NOT-CAST-61: the player's strike takes the cast's cost by his Enchant skill from the
        # item's charge (500 -> 460) and gives Enchant its Cast On Strike use; an actor's weapon keeps its charge by its
        # reference and the item (one write); with less charge left than a cast takes, nothing lands
        self.assertIn('-- charge 460, enchant strike uses 1', self.out)
        self.assertIn('-- npc charge 460, 1 writes', self.out)
        self.assertEqual(section(self.out, 'the npc strikes with its charge spent'), [])

    def test_an_enchanted_round_with_an_area_reaches_every_actor_around_the_one_struck(self):
        # the PoisonGrip Arrow's Paralyze and Poison, 20 ft (106.7), on actor 2 and around it, never the shooter
        self.assertEqual(section(self.out, 'the player\'s round strikes actor 2'), [
            'land by 1 on 2 range 1: 45 27', 'look 45 20 at 0 0 0', 'look 27 20 at 0 0 0',
            'land by 1 on 3 range 1: 45 27', 'land by 1 on 4 range 1: 45 27', 'land by 1 on 6 range 1: 45 27'])
        self.assertEqual(section(self.out, 'the npc\'s round strikes actor 2'), [
            'land by 6 on 2 range 1: 45 27', 'look 45 20 at 0 0 0', 'look 27 20 at 0 0 0',
            'land by 6 on player range 1: 45 27', 'land by 6 on 3 range 1: 45 27', 'land by 6 on 4 range 1: 45 27'])

    def test_a_touch_spell_with_an_area_reaches_every_actor_in_it(self):
        # Wizard's Brand (Shock Damage 12 ft, 64) on actor 2 in the player's reach: actors 3, 4 and 6 too, not 5 (150)
        self.assertEqual(section(self.out, 'the player\'s touch spell on actor 2'), [
            'land by 1 on 2 range 1: 15', 'look 15 12 at 0 0 0',
            'land by 1 on 3 range 1: 15', 'land by 1 on 4 range 1: 15', 'land by 1 on 6 range 1: 15'])


@unittest.skipUnless(NATIVE, 'the fixture needs a Linux C compiler (the project containers)')
class RoundOnNoActorTests(unittest.TestCase):
    def test_a_round_that_stops_on_no_actor_bursts_where_it_stopped(self):
        # MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76 (v0.0.76): a round that stopped on a wall at (40 0 0) casts there
        # (projectileHit 293 with no victim): Paralyze and Poison 20 ft around the point on actors 2 (40 away), 3 (30),
        # 4 (44.7), 6 (60) and the player (42.7), never the shooter, not 5 (110); the player's round gives his Enchant its
        # use. A round with no area effect, or not enchanted, lands nothing. The engine before had no such cast (the
        # fixture does not build on it: shot_enchant_at is not there).
        out, errors = run_fixture('WALL_ROUND')
        self.assertIsNotNone(out, errors)
        self.assertEqual(section(out, 'the player\'s round on a wall'), [
            'look 45 20 at 40 0 0', 'look 27 20 at 40 0 0',
            'land by 1 on 2 range 1: 45 27', 'land by 1 on 3 range 1: 45 27', 'land by 1 on 4 range 1: 45 27',
            'land by 1 on 6 range 1: 45 27'])
        self.assertIn('-- enchant strike uses 1 more', out)
        self.assertEqual(section(out, 'the npc\'s round on a wall'), [
            'look 45 20 at 40 0 0', 'look 27 20 at 40 0 0',
            'land by 6 on player range 1: 45 27', 'land by 6 on 2 range 1: 45 27', 'land by 6 on 3 range 1: 45 27',
            'land by 6 on 4 range 1: 45 27'])
        self.assertEqual(section(out, 'a round with no area on a wall'), [])
        self.assertEqual(section(out, 'a round not enchanted on a wall'), [])


if __name__ == '__main__':
    unittest.main()
