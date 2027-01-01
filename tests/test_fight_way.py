# SPDX-License-Identifier: GPL-3.0-only
"""A fighter reaches a target on another floor of its room by the room's path grid (ARCHER-WAITS-UNDER-PLAYER-79).

Seen in play (map ri8c361151ce, Interior, Andrano Ancestral Tomb; the places in the room's units): the player stood on the
walk above at 399 1561, his feet at 3504, and the skeleton archer 441380, started at 164 1376 3440, ran to the spot under
him, 399 1561 3408, could not reach him, fled for a second, stood three and ran there again, for as long as he stayed.
The room's own path grid leads from the archer's place up the stairs to the walk in 542 units (six points); the chase
never asked for it.

The original (OpenMW 0.51, apps/openmw/mwmechanics/aicombat.cpp): in range and in sight a fighter needs no way; else it
walks the way planned from where it stands, which takes the stairs; only with no way at all does it stay near or under
its target, or flee.

The behaviour runs natively (tests/aga_fight_way_test.c: the real think, path finder, grid table, search and way, round a
small room of two floors, and in a grid of the largest room's size). AMIWIND_RUNTIME_SOURCE selects another engine tree:
in the engine before the change B1 to B3, B5, C1, D1 to D3, E1, F2, G1, I1, I2, J1 to J3 and all of K fail and the
controls A1, A2 and F1 pass; with the limit of a frame's search weight taken away K4 and K6 to K8 fail."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
sys.path.insert(2, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')
SOURCES = ('aw_combat.c', 'aw_combat_rules.c', 'aw_move_rules.c', 'aw_npcpath.c', 'mathlib.c', 'aw_anim.c',
           'aw_cast_rules.c', 'aw_effects.c', 'aw_format.c', 'aw_debuguse.c', 'aw_pathfind_rules.c', 'aw_fightway.c')


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class FightWayNativeTests(unittest.TestCase):
    def test_a_fighter_takes_the_stairs_to_a_target_above_it(self):
        with tempfile.TemporaryDirectory(prefix='amiwind-fightway-') as tmp:
            tmp = Path(tmp)
            native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
            exe = tmp / 'check'
            built = subprocess.run(
                [COMPILER, '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-DAW_ANIM_HOST_TEST',
                 '-std=gnu89', '-ffunction-sections', '-fdata-sections', '-include',
                 str(ROOT / 'tests/aga_test_files.h'), '-Wl,--gc-sections', '-I' + str(tmp), '-I' + str(SRC),
                 '-I' + str(ROOT / 'tests'), str(ROOT / 'tests/aga_fight_way_test.c'),
                 *[str(SRC / name) for name in SOURCES if (SRC / name).is_file()],
                 str(ROOT / 'tests/aga_hook_stubs.c'), '-lm', '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            run = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=300)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        for line in ('PASS  A1 control, the straight walk alone: it goes under him, stays below and never shoots',
                     'PASS  B2 and shoots at the player from his own floor',
                     'PASS  B6 on the stairs it faces the way it walks',
                     'PASS  C1 it comes up to the player and strikes at him',
                     'PASS  D1 a plan a second at most, however near the points are',
                     'PASS  E1 it cannot reach the player and flees; no way is taken',
                     'PASS  F2 once the straight way is lost it walks the grid round the wall and strikes',
                     'PASS  G1 the same steps and traces; nothing planned, the grid not even read',
                     'PASS  H1 it keeps its own way: nothing is planned for it',
                     'PASS  J2 another map\'s name alone: the old grid and the way over it are gone',
                     "PASS  K4 no frame was charged more than 64 points' weight of searching",
                     'PASS  K5 one whose walk is lost stands while it is searched for, and never flees',
                     'PASS  K6 sixteen at once: one after the other, the same limit, and none who is lost is refused'):
            self.assertIn(line, run.stdout)
        self.assertIn('VERDICT: 38 passed, 0 failed', run.stdout)


class FightWayContractTests(unittest.TestCase):
    def test_the_switch_starts_on_and_is_a_plain_one(self):
        combat = code('aw_combat.c')
        self.assertIn('static int ways_on=1;', combat)
        self.assertNotIn('aw_combat_ways', combat)          # no console variable (tests/test_resident_registry.py)
        self.assertIn('ways on/off', combat)
        self.assertRegex(combat, r'if\(!ways_on \|\| s->ready\)return 0;')

    def test_a_flyer_and_a_swimmer_never_come_to_it(self):
        combat = code('aw_combat.c')
        think = combat[combat.index('static void think(slot_t *s,edict_t *p,float dt) {'):]
        think = think[:think.index('\n}\n')]
        air = think.index('if(AW_AmbientFlags(s->e)&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER)){')
        self.assertLess(air, think.index('way_goal(s,p,dz,0,goal)'))
        self.assertLess(think.index('way_goal(s,p,dz,1,goal)'), think.index('totals.npc_flees++;'))

    def test_the_slots_are_the_fights(self):
        slots = re.search(r'#define AW_FIGHTWAY_SLOTS (\d+)', code('aw_fightway.h')).group(1)
        self.assertRegex(code('aw_combat.c'), r'#define FIGHTS %s\b' % slots)

    def test_the_switch_is_documented(self):
        rows = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn(' / ways / ', rows)
        self.assertIn('|combat ways|aw_combat_cmd|[on / off] (on as a game starts, not saved)', rows)
        for page in ('docs/COMBAT.md', 'docs/NPC_PATHFINDING.md'):
            self.assertIn('`dbg combat ways off`', (ROOT / page).read_text(encoding='utf-8'), page)

    def test_a_wait_for_the_search_is_no_flight(self):
        # the path finder stays lost while the way is searched for over several frames: the flight asks the way alone
        self.assertIn('if((lost || s->path.mode==AW_PATH_LOST) && !way_goal(s,p,dz,1,goal)){', code('aw_combat.c'))


if __name__ == '__main__':
    unittest.main()
