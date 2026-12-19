# SPDX-License-Identifier: GPL-3.0-only
"""The change list's rows at a place's unload, on the real records (EVERY-RESIDENT-SAVED-AS-HURT-74).

At a place's unload every NPC and creature there passes through aw_actors.c AW_ActorsCapture: one without a row gets one
only when its state differs from the game data (dead, fighting, following the player, or hurt below its record's
maximum), and Capture writes its state into the row. Before v0.0.74-dev8 both asked the entity's health field, which a
resident's entity does not carry (world.qc aw_npc sets none, so it reads 0): every resident whose record existed (a
greeting or a script's read makes one) got a row as if at health 0, a hurt one's row said 0 instead of its health, and a
resident killed on its record alone was kept alive in its row. They now ask the one reading (aw_actorhealth.c).

The fixture (tests/aga_actor_capture_test.c) runs the two functions cut unchanged out of AMIWIND_RUNTIME_SOURCE's
aw_actors.c (and, where they ask it, the script host's hurt answer from its aw_mwhost.c) over the real actor records
and health module. Against the engine before the change (the v0.0.74-dev7 line, its tree with its own tests) the checks
of the full, hurt and killed residents fail.

SAVE-LOAD-ACTOR-ROWS-GROW-75: two residents carry a row a save's load made of its entry (marked as the scene's). A calm
one's row goes at the unload, a hurt one's stays as a row of play; against the engine before v0.0.75 the calm one's row
stays and the row count is one higher."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]


def function(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def capture_slice():
    actors = (SRC / 'aw_actors.c').read_text(encoding='utf-8', errors='replace')
    leave = function(actors, 'void AW_ActorsCapture (edict_t *e)\n{')
    out = ['/* cut from aw_actors.c by tests/test_actor_capture_native.py */\n',
           function(actors, 'static int IsActor (edict_t *e)\n{'), function(actors, 'static float RefOf (edict_t *e)\n{'),
           function(actors, 'static void Capture (edict_t *e, change_t *c)\n{'), leave]
    if 'aw_actor_hurt_record' in leave:
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        out += ['/* the script host\'s hurt answer, cut from aw_mwhost.c and bound as its init binds it */\n',
                function(host, 'static int actor_hurt_record(unsigned reference,float health){'),
                'static void bind_hurt(void){aw_actor_hurt_record=actor_hurt_record;}\n']
    else:
        out.append('static void bind_hurt(void){}\n')
    return ''.join(out)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class ActorCaptureNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_actorstate
        from test_aga_native_source import NativeSourceTests
        _, raw, _ = test_actorstate.build()
        with tempfile.TemporaryDirectory(prefix='aw-actor-capture-') as tmp:
            tmp = Path(tmp)
            (tmp / 'a.awm').write_bytes(raw)
            (tmp / 'capture_slice.c').write_text(capture_slice(), encoding='utf-8')
            sources = [SRC / 'aw_actorstate.c', SRC / 'mathlib.c']
            if (SRC / 'aw_actorhealth.c').exists():
                sources.append(SRC / 'aw_actorhealth.c')
            NativeSourceTests.compile_run(
                cls('test_only_a_changed_resident_gets_a_row'), 'aga_actor_capture_test.c', sources,
                defines=['AW_ACTORHEALTH_HOST_FIELDS'],
                cflags=['-I' + str(tmp), '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all'],
                arguments=[str(tmp / 'out.txt'), str(tmp / 'a.awm')])
            cls.out = (tmp / 'out.txt').read_text(encoding='ascii').splitlines()

    def line(self, head):
        return next((l for l in self.out if l.startswith(head + ' ')), head + ' (none)')

    def test_only_a_changed_resident_gets_a_row(self):
        self.assertIn('done', self.out)
        # never touched, and whole with a record (the old engine: a row "moved, health 0"): no row
        self.assertEqual(self.line('row untouched'), 'row untouched none', self.out)
        self.assertEqual(self.line('row full'), 'row full none', self.out)
        self.assertEqual(self.line('rows'), 'rows 5', self.out)

    def test_a_loads_scene_row_goes_unless_its_actor_changed(self):
        # SAVE-LOAD-ACTOR-ROWS-GROW-75: a save holds the actors alive at it as entries, not as rows of the list; the load
        # makes each a row marked as the scene's. At the unload a calm, whole actor's scene row goes (before v0.0.75 it
        # stayed, unmarked, and the next save wrote it as a row: the save of 97 rows and 17 entries loaded as 114 rows);
        # a hurt one's stays, as a row of play, its mark gone
        self.assertEqual(self.line('row scene'), 'row scene none', self.out)
        self.assertEqual(self.line('row scenehurt'), 'row scenehurt dead 0 fight 0 moved 1 health 30 scene 0', self.out)

    def test_each_row_holds_the_actors_own_state(self):
        # hurt: its record's 32 (the old engine: 0, the entity's field)
        self.assertEqual(self.line('row hurt'), 'row hurt dead 0 fight 0 moved 1 health 32', self.out)
        # killed on its record alone: kept dead (the old engine: alive at 0)
        self.assertEqual(self.line('row killed'), 'row killed dead 1 fight 0 moved 1 health 0', self.out)
        # fighting: its sheet's 41, the newer value
        self.assertEqual(self.line('row fighting'), 'row fighting dead 0 fight 1 moved 1 health 41', self.out)
        self.assertEqual(self.line('row body'), 'row body dead 1 fight 0 moved 1 health 0', self.out)


class ActorCaptureWiringTests(unittest.TestCase):
    def test_the_capture_asks_the_one_reading(self):
        actors = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_actors.c').read_text(encoding='utf-8', errors='replace'),
                        flags=re.S)
        for head in ('void AW_ActorsCapture (edict_t *e)\n{', 'static void Capture (edict_t *e, change_t *c)\n{'):
            with self.subTest(head.split('(')[0]):
                self.assertNotIn('v.health', function(actors, head))
        self.assertIn('AW_ActorHurt (e)', function(actors, 'void AW_ActorsCapture (edict_t *e)\n{'))


if __name__ == '__main__':
    unittest.main()
