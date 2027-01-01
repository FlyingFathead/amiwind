# SPDX-License-Identifier: GPL-3.0-only
"""One who stands behind the enemy does not hold an automated fight's swing (FIGHT-SPARES-BYSTANDER-BEHIND-FOE-79).

The automated fights start no swing while a companion or a bystander could be in the blow's way at its hit
(FIGHTALL-SWINGS-THROUGH-ALLY-74). That rule asked for the reach and the crosshair's column alone. In a played run of the
thugs' fight (Vivec, Black Shalk Cornerclub, map vqi005, Interior, the fighter at local 126 -71, facing W) a guest of the
club stood at a gap of 31 behind the enemy, who stood at 11 to 18, and the fight waited in front of him: three swings in
94 seconds. The blow takes the nearest body in its way, so it could not meet the guest.

Now one who cannot come nearer than the enemy before the hit is passed over, and the trace names the one who does hold the
swing. tests/aga_fight_behind_test.c plays the run's distances on the fight's real code. AMIWIND_RUNTIME_SOURCE names
another engine tree: on the source before the change no swing starts with the guest behind the enemy."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_fight_camera_aim import LINKED, code, function, uncommented
from tests.test_fightback_glue import COMPILER, NM, build


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER and NM, 'a host C compiler and nm are required')
class FightBehindTests(unittest.TestCase):
    def test_the_enemy_is_struck_with_a_guest_behind_him_and_the_guest_never(self):
        with tempfile.TemporaryDirectory(prefix='amiwind-fightbehind-') as tmp:
            view = Path(tmp) / 'blow_view.c'
            view.write_text('#include "quakedef.h"\n' + function(code('aw_scene.c'), 'void AW_PlayerBlowView('),
                            encoding='latin-1')
            exe = build(self, Path(tmp), 'aga_fight_behind_test.c', LINKED + (str(view),))
            run = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=120)
        out = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, out[-20000:])
        self.assertIn('VERDICT: 32 passed, 0 failed', out)
        # the trace and the phase name the one who holds the swing, whatever the crosshair is on
        self.assertIn('aiming (Bystander, entity 3, holds the swing); gap ', out)
        self.assertNotIn('aiming (the crosshair is not on it)', out)

    def test_the_start_and_the_turn_off_ask_one_question(self):
        fight = uncommented(code('aw_fight.c'))
        near = function(fight, 'static edict_t *ally_near(')
        # after the blow's way, before the nearest is kept: one passed over does not hide a companion further on
        self.assertLess(near.index('if(!AW_FightAllyNear('), near.index('if(foe && AW_FightBehindFoe('))
        self.assertLess(near.index('if(foe && AW_FightBehindFoe('), near.index('best=e;best_gap=gap;'))
        # the enemy is the one the blow takes in this very frame: read anew each frame, none when a companion is first
        step = function(fight, 'static void fight_step(')
        self.assertIn('fight.pick=-1;fight.blow=fight.first=0;', step)
        self.assertIn('fight.first=blow && line_kind(blow)!=AW_FIGHT_HOLDS_OTHER?NUM_FOR_EDICT(blow):0;', step)
        # both ask ally_near; a target another felled during the swing stands before no one
        self.assertIn('(ally=ally_near(p,aim_yaw,hit_time(),NULL,&ally_gap))!=NULL)', step)
        self.assertIn('(e=ally_near(p,yaw,left,NULL,&gap))!=NULL)', function(fight, 'static int swing_off('))
        self.assertIn('if(v.hands==3)swing_off(p,aim_yaw,yaw0);', step)
        felled = step[step.index('if(dead(t)){'):step.index('is dead after')]
        self.assertLess(felled.index('fight.first=0;'), felled.index('swing_off(p,yaw0,yaw0))return;'))


if __name__ == '__main__':
    unittest.main()
