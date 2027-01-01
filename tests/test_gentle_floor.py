# SPDX-License-Identifier: GPL-3.0-only
"""A walk is never held by the floor it walks on (sv_phys.c SV_FlyMove; MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75).

Seen in three played runs through Andrano Ancestral Tomb (map ri8c361151ce, Interior, base game): in the open doorway of
the hinged door 332331 the player stood still on his way south, at local 255 1411 3456, 256 1406 3456 and, four times in
one visit, 253 to 258 1407 3456, the leaf at rest at 90 degrees and nobody near. Walks by the path grid and by the
forward key were held alike.

The floor held him. North of y 1408 it is level, south of it the next tile rises by a tenth of a degree. He stood closer
to the floor than the contact margin of 1/32 unit, as he does after some walks down a stair; the tile's rise used the
rest of it up on the way, 1411 to 1401 by how much was left. From there on each frame's move ended below the floor by
rounding, the up speed along it (.08 units a second) lay under ClipVelocity's STOP_EPSILON and was taken away, and the
level move that was left ran into the same floor again: two planes alike, no crease between them, a dead stop.

tests/aga_gentle_floor_test.c walks that stretch with the engine's own walk. AMIWIND_RUNTIME_SOURCE names another engine
tree: on the source before the repair 68 of its 90 walks are held."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')


@unittest.skipUnless(COMPILER, 'no C compiler')
class GentleFloorTests(unittest.TestCase):
    def test_no_walk_is_held_by_the_floor(self):
        src = ENGINE / 'src'
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'chim_version.h').write_text('#define CHIM_VERSION "0"\n', encoding='ascii')
            (Path(tmp) / 'hooks.c').write_text(HOOKS, encoding='ascii')
            exe = Path(tmp) / 'gentle'
            r = subprocess.run([COMPILER, '-std=gnu89', '-O1', '-w', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                '-I' + tmp, '-I' + str(src), '-I' + str(src / 'chim'),
                                str(ROOT / 'tests/aga_gentle_floor_test.c'), str(Path(tmp) / 'hooks.c'),
                                str(src / 'aw_walk.c'), str(src / 'sv_phys.c'), str(src / 'mathlib.c'), '-lm', '-o', str(exe)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn('onto the gentle floor: 0 of 90 walks held', run.stdout)
        self.assertIn("an actor's steps: 0 refused", run.stdout)
        # another floor is clipped as a second plane, and the lift is a walker's alone (both failed while any floor within
        # 8 degrees of the first counted as the same, for every kind of body)
        self.assertIn('over the seam: the last rise 0.57735, ', run.stdout)
        self.assertIn('the lift: 0 of 6 wrong', run.stdout)


# what sv_phys.c calls outside the walk: nothing of it runs here
HOOKS = '''static char none[16];
char *pr_strings = none;
void *aw_light_frame, *aw_magic_frame;
#define F(n) int n(void){return 0;}
F(AW_ActorsRoomTick) F(AW_AmbientPhysics) F(AW_BreathPhysics) F(AW_CastFrame) F(AW_CombatPhysics) F(AW_CompanionPhysics)
F(AW_ItemsCarriedUpdate) F(AW_LavaPhysics) F(AW_VanishFrame) F(AW_VanishedEdict) F(SV_StartSound)
'''


if __name__ == '__main__':
    unittest.main()
