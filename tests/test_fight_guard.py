# SPDX-License-Identifier: GPL-3.0-only
"""An automated fight holds its blow only for a shield he can raise (FIGHT-WAITS-BLOCK-WITH-FISTS-79).

With hold to block chosen (aw_combat_block 1) dbg fightallhostiles and dbg npcattack hold the block button while the enemy
winds up a blow. They asked only whether a shield is worn. The combat code blocks with a one-handed weapon alone, as the
original does: with bare hands or a two-handed weapon the button raises nothing, and the fight waited under every blow.

Both ask one function now (aw_combat.c AW_CombatGuardReady), the guard with the button and the fight without it, in the
frame the blow comes: a shield that breaks or a weapon put away ends the wait at once, not with the next two-second look
at the sheet.

tests/aga_fight_guard_test.c plays the cases on the fight's real code and the combat code's own answer.
AMIWIND_RUNTIME_SOURCE names another engine tree: on the source before the change the bare hands, the two-handed weapon
and the lost shield fail."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.test_fight_camera_aim import LINKED, code, function, uncommented
from tests.test_fightback_glue import COMPILER, NM, build

READS = ('#include "quakedef.h"\n#include "aw_combat.h"\n'
         'extern aw_fighter_t you;extern int you_valid,settings_ok,guard_key;extern cvar_t block_cvar,combat_on;\n'
         'edict_t *player(void);int AW_CombatGuardReady(void);\n')
# the combat code's own question, in its order; a tree before the change has no AW_CombatGuardReady
TEXTS = ('static int shield_ready(', 'int AW_CombatGuardReady(void) {', 'int AW_CombatGuarding(')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER and NM, 'a host C compiler and nm are required')
class FightGuardTests(unittest.TestCase):
    def test_the_blow_waits_only_for_a_shield_he_can_raise(self):
        combat = code('aw_combat.c')
        sheet = 'const aw_fighter_t *AW_CombatPlayer(void) {return you_valid?&you:NULL;}\n'
        self.assertIn(sheet, combat)
        with tempfile.TemporaryDirectory(prefix='amiwind-fightguard-') as tmp:
            guard = Path(tmp) / 'guard.c'
            guard.write_text(READS + sheet + ''.join(function(combat, t) for t in TEXTS if t in combat), encoding='latin-1')
            view = Path(tmp) / 'blow_view.c'
            view.write_text('#include "quakedef.h"\n' + function(code('aw_scene.c'), 'void AW_PlayerBlowView('),
                            encoding='latin-1')
            exe = build(self, Path(tmp), 'aga_fight_guard_test.c', LINKED + (str(view), str(guard)))
            run = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=120)
        out = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, out[-20000:])
        self.assertIn('VERDICT: 37 passed, 0 failed', out)

    def test_the_guard_and_the_fight_ask_one_question(self):
        combat = uncommented(code('aw_combat.c'))
        self.assertIn('return guard_key && AW_CombatGuardReady();', function(combat, 'int AW_CombatGuarding('))
        ready = function(combat, 'int AW_CombatGuardReady(void) {')
        self.assertIn('return block_cvar.value && combat_on.value && player()!=NULL && !AW_PlayerDead() && shield_ready();',
                      ready)
        fight = uncommented(code('aw_fight.c'))
        # asked only while a blow is on its way: outside a fight the answer builds the character's whole sheet
        self.assertIn('v.shield=v.enemy_winding && AW_CombatGuardReady();', function(fight, 'static void fight_step('))
        self.assertNotIn('fight.shield', fight)
        # the world's stage keys aw_combat.h: the new question is declared where it is used
        self.assertNotIn('AW_CombatGuardReady', code('aw_combat.h'))


if __name__ == '__main__':
    unittest.main()
