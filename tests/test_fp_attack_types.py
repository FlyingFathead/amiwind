# SPDX-License-Identifier: GPL-3.0-only
"""The first-person arms play the attack the fight chose (ATTACK-TYPE-ANIMS-62, v0.0.76; docs/COMBAT.md "First-person
attacks"): a melee stance's swing is the chop, the slash or the thrust of the weapon's group, as the third-person body's
and the damage's attack (aw_combat.c AW_CombatPlayerAttackType, fixed at the swing's start). Before v0.0.76 the arms
played the chop for every attack.

Natively (tests/aga_fp_attack_types_test.c) on the real aw_hand_models.c with the real arms from parts and swing block of
aw_view.c cut out here (hand_parts_apply; the block from swing_table to hand_swing_frame): every frame of every melee
stance's swing for each attack, the weapon on the frame drawn, the fallbacks (an older table, the werewolf's, the baked
arms, the bow, the spell and light stances) and the swing's line of dbg camera swings. The builder's side (the table's
groups, their clock) is tests/test_player_fp_parts.py. AMIWIND_RUNTIME_SOURCE selects another engine tree: against the
engine before the change (19da36c8a) the fixture does not build (no swing contract) and the wiring checks fail."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_aga_native_source as native  # noqa: E402

ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
SANITIZE = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, head):
    """The function of TEXT that starts with HEAD, to its closing brace at the line's start."""
    start = text.index(head)
    return text[start:text.index('\n}\n', start) + 3]


def write_slice(folder):
    """view_attack_slice.c: aw_view.c's arms from parts (hand_parts_apply) and its swing block (swing_table to
    hand_swing_frame), as they are."""
    view = code('aw_view.c')
    apply = body(view, 'static int hand_parts_apply(const char *race,int female,int stance,int frame) {')
    start = view.index('static const aw_skel_table_t *swing_table;')
    block = view[start:view.index('static int body_find(', start)]
    (folder / 'view_attack_slice.c').write_text(
        '/* cut from aw_view.c: the arms from parts */\n' + apply +
        '/* cut from aw_view.c: the swing block (ATTACK-TYPE-ANIMS-62) */\n' + block, encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class ArmsPlayTheAttack(unittest.TestCase):
    def test_each_melee_stance_plays_the_chosen_attack_frame_for_frame(self):
        with tempfile.TemporaryDirectory(prefix='aw-fp-attack-') as tmp:
            write_slice(Path(tmp))
            native.NativeSourceTests.compile_run(
                self, 'aga_fp_attack_types_test.c', [SRC / 'aw_hand_models.c', SRC / 'mathlib.c'],
                cflags=SANITIZE + ['-I' + tmp])


class Wiring(unittest.TestCase):
    """What the fixture takes as given: where the hook is called and installed, which attack it reads, the swing's
    line in the frame and the body, the debug command's row, page and help."""

    def test_the_arms_frame_goes_through_the_swing_before_it_is_drawn(self):
        view = code('aw_view.c')
        apply = body(view, 'static int hand_parts_apply(const char *race,int female,int stance,int frame) {')
        own = apply.index('hparts_frame=stance*HAND_PART_FRAMES+frame;')
        hook = apply.index('if(aw_hand_swing_frame)hparts_frame=aw_hand_swing_frame(stance,frame,hparts_frame);')
        drawn = apply.index('cl.viewent.model=hpart_models[0];cl.viewent.frame=hparts_frame;')
        self.assertLess(own, hook)
        self.assertLess(hook, drawn)
        init = body(view, 'void AW_ViewInit(void)')
        self.assertIn('aw_hand_swing_frame=hand_swing_frame;', init)
        forget = view[view.index('void AW_ViewTableForget('):]
        self.assertIn('if(!t || (const void *)swing_table==t)swing_table=NULL;', forget[:forget.index('\n}\n')])
        header = code('aw_hand_models.h')
        self.assertIn('extern int (*aw_hand_swing_frame)(int stance,int frame,int at);', header)

    def test_the_arms_and_the_body_take_the_one_attack(self):
        view = code('aw_view.c')
        swing = body(view, 'static int hand_swing_frame(int stance,int frame,int at) {')
        self.assertIn('drawn=AW_HandSwingFrame(stance,frame,AW_CombatPlayerAttackType(),swing_first);', swing)
        self.assertIn('in.attack=AW_CombatPlayerAttackType();', view)          # the third-person body's pick
        combat = code('aw_combat.c')
        attack = body(combat, 'int AW_CombatPlayerAttackType(void) {')
        self.assertIn('AW_CombatMovementAttack(pv.move_fwd,pv.move_side)', attack.replace(' ', ''))
        # the movement read at the swing's start (watch_punch), before the client draws its first swing frame
        punch = combat[combat.index('static void watch_punch('):]
        punch = punch[:punch.index('\n}\n')]
        self.assertRegex(punch, r'pv\.move_fwd=[^;]*forwardmove')
        # the swing's choice for its line only, declared beside its callers (aw_combat.h keys the CHIM world stage)
        self.assertIn('int AW_CombatSwingChoice(float *fwd,float *side) {', combat)
        self.assertNotIn('AW_CombatSwingChoice', code('aw_combat.h'))

    def test_the_swings_line_is_tracked_every_frame_and_by_the_body(self):
        view = code('aw_view.c')
        frame = body(view, 'void AW_ViewFrame(void)')
        self.assertIn('if(swings_on)swing_track();', frame)
        self.assertIn('if(s.event==AW_PE_ATTACK && swings_on)swing_note_body(sp->group,sp->start,frame);', view)
        self.assertIn('memcpy(p->start,o.start,', view)            # stance_pick keeps the body's first key

    def test_dbg_camera_swings_row_help_and_page(self):
        rows = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [r for r in rows if r.startswith('VIDEO|camera swings|aw_camera|')]
        self.assertEqual(len(row), 1)
        self.assertLessEqual(len(row[0].encode('utf-8')), 382)
        view = code('aw_view.c')
        self.assertIn('if(!Q_strcasecmp(a,"swings") && Cmd_Argc()<=3){', view)
        usage = [line for line in view.splitlines() if 'Con_Printf("Usage: dbg camera [' in line]
        self.assertEqual(len(usage), 1)
        self.assertIn('swings [on/off]', usage[0])
        sys.path.insert(0, str(ROOT / 'tools'))
        import console_commands_doc
        self.assertIn(('aw_camera', 'camera swings'), console_commands_doc.OWN_ROUTES)
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('camera swings', page)
        combat = (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8')
        self.assertIn('## First-person attacks (v0.0.76)', combat)
        self.assertIn('dbg camera swings', combat)
        self.assertIn('mechanics/melee-ranged/fp_attack_types', combat)

    def test_the_macro_checks_both_views_of_every_weapon(self):
        folder = ROOT / 'tests/macros/mechanics/melee-ranged'
        macro = (folder / 'fp_attack_types.awdbg').read_text(encoding='utf-8')
        self.assertIn('register: ATTACK-TYPE-ANIMS-62', macro)
        self.assertIn('dbg camera swings on', macro)
        self.assertIn('dbg combat bestattack off', macro)
        self.assertIn('waitfor line "8 slash and thrust groups for 4 of 4 melee stances"', macro)
        for weapon, stance in (('iron dagger', '1h'), ('iron longsword', '1h'), ('iron claymore', '2c'),
                               ('iron war axe', '1h'), ('iron battle axe', '2c'), ('iron mace', '1h'),
                               ('iron warhammer', '2c'), ('iron spear', '2w'), (None, 'hh')):
            if weapon:
                self.assertIn('dbg inventory equip "%s"' % weapon, macro)
            # first person: the arms' group of each attack; third person: the body's first key of the same attack
            for attack, group in (('chop', stance), ('thrust', stance + '-thrust'), ('slash', stance + '-slash')):
                self.assertIn('first "Swing: %s; arms %s follows the attack;"' % (attack, group), macro)
        self.assertEqual(macro.count('third "chop start follows the attack; frames: "'), 9)
        self.assertEqual(macro.count('third "thrust start follows the attack; frames: "'), 9)
        self.assertEqual(macro.count('third "slash start follows the attack; frames: "'), 9)
        for move, keys in (('stand', ()), ('forward', ('+forward', '-forward')), ('right', ('+moveright', '-moveright'))):
            swing = (folder / ('fp_attack_%s.awdbg' % move)).read_text(encoding='utf-8')
            steps = [line for line in swing.splitlines() if line and not line.startswith('#')]
            for key in keys:
                self.assertIn(key, steps)
            shot = next(s for s in steps if s.startswith('dbg screenshot'))
            press, still, wait = steps.index('+attack'), steps.index(shot), steps.index('waitfor line "$3" timeout 10')
            self.assertLess(press, still)
            self.assertLess(still, wait)
            self.assertEqual(steps[wait + 1], 'if line "does NOT follow"')       # the step after the wait sees its line
            if keys:
                self.assertLess(steps.index(keys[0]), press)                   # moving before the swing starts
                self.assertLess(wait, steps.index(keys[1]))                    # and until its line


if __name__ == '__main__':
    unittest.main()
