# SPDX-License-Identifier: GPL-3.0-only
"""An automated fight aims from the player's own eye, whatever camera draws the picture
(DBG-FIGHT-AIMS-FROM-FILM-CAMERA-79).

Seen in the played runs through Andrano Ancestral Tomb (map ri8c361151ce, Interior) filmed with dbg cam fight: the
fights stood in front of a skeleton for seconds without a blow. dbg fightallhostiles and dbg npcattack strike only once
the crosshair's pick (aw_inspect.c) holds the target, and that pick took the drawn view: under the film camera the ray
starts 96 units or more beside the fight and crosses the player's line in its middle. The player's own blow always
started at his eye.

Now both ask one function (aw_scene.c AW_PlayerBlowView): his blow's target (AW_NPCMeleeTarget) and the fight's pick
(AW_InspectTargetPast). The debug HUD's pin, dbg ent and dbg cam orbit keep the drawn view: they answer what the
picture's crosshair shows.

tests/aga_fight_camera_test.c runs the fight, the pick, the aim point and the film camera's own rule together.
AMIWIND_RUNTIME_SOURCE names another engine tree: on the source before the change every case under a film camera fails."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_fightback_glue import COMPILER, NM, SOURCES, SRC, build

LINKED = tuple(s for s in SOURCES if s != 'aw_localroute.c') + (
    'aw_localroute.c', 'aw_inspect.c', 'aw_aimpoint.c', 'aw_aimpoint_rules.c', 'aw_cam_rules.c')


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def function(text, start):
    body = text[text.index(start):]
    return body[:body.index('\n}\n') + 3]


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER and NM, 'a host C compiler and nm are required')
class FightCameraAimTests(unittest.TestCase):
    def test_the_fight_strikes_on_the_players_own_line_under_every_camera(self):
        scene = code('aw_scene.c')
        start = 'void AW_PlayerBlowView('
        with tempfile.TemporaryDirectory(prefix='amiwind-fightcamera-') as tmp:
            # the player's eye and view, the real text; a tree before it has none, and its pick asks for none
            view = Path(tmp) / 'blow_view.c'
            view.write_text('#include "quakedef.h"\n' + (function(scene, start) if start in scene else ''),
                            encoding='latin-1')
            exe = build(self, Path(tmp), 'aga_fight_camera_test.c', LINKED + (str(view),))
            run = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=120)
        out = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, out[-20000:])
        self.assertIn('VERDICT: 24 passed, 0 failed', out)

    def test_one_source_for_the_blow_and_the_fights_crosshair(self):
        melee = uncommented(function(code('aw_scene.c'), 'edict_t *AW_NPCMeleeTarget('))
        self.assertIn('AW_PlayerBlowView(p,drop,eye,angles);', melee)
        inspect = uncommented(code('aw_inspect.c'))
        self.assertIn('if(own)AW_PlayerBlowView(p,AW_MoveEyeDrop(p),eye,angles);', inspect)
        # the drawn view is read at one place, for the HUD's questions
        self.assertEqual(inspect.count('r_refdef.vieworg'), 1)
        self.assertEqual(inspect.count('r_refdef.viewangles'), 1)
        self.assertIn('{return target(edict,focal,0,NULL);}', inspect)
        self.assertIn('{return target(edict,focal,1,pass);}', inspect)
        # the sneaking eye's drop is the blow's own number (tests/test_goto_interact.py compares the two)
        self.assertNotIn('r_refdef', uncommented(code('aw_fight.c')))


if __name__ == '__main__':
    unittest.main()
