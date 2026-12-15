# SPDX-License-Identifier: GPL-3.0-only
"""In werewolf form the first-person werewolf arms stay drawn through a switch to third person and back
(WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73, v0.0.73).

Natively (tests/aga_werewolf_view_switch_test.c) on the real code cut out of model.c and aw_view.c, with the real
aw_hand_models.c and r_main.c R_DrawViewModel, as tests/test_fp_arms_map_change.py runs the arms through map changes.
It passes on the engine before v0.0.73-dev6 as well: the loss reported in v0.0.73-dev4 is not in these pieces. dbg
werewolf prints every further link (the view, the hands, the server's view model, what the last first-person frame drew,
each arm part's slot, the body third person draws), checked here."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
sys.path.insert(2, str(Path(__file__).resolve().parent))

import test_aga_native_source as native  # noqa: E402
from test_fp_arms_map_change import write_slices, code, SRC, SANITIZE  # noqa: E402
from test_werewolf_change import body  # noqa: E402


def write_were_hook(folder):
    """aw_view.c's hand_werewolf, the hook aw_hand_models.c asks for the werewolf's arms (one line)."""
    view = code('aw_view.c')
    at = view.index('static int hand_werewolf(void)')
    (folder / 'view_were_hook_slice.c').write_text('/* cut from aw_view.c */\n' + view[at:view.index('\n', at) + 1],
                                                   encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class WerewolfViewSwitch(unittest.TestCase):
    def test_the_werewolf_arms_drawn_after_every_switch_back(self):
        with tempfile.TemporaryDirectory(prefix='aw-were-view-') as tmp:
            write_slices(Path(tmp))
            write_were_hook(Path(tmp))
            native.NativeSourceTests.compile_run(
                self, 'aga_werewolf_view_switch_test.c',
                [SRC / 'aw_hand_models.c', SRC / 'r_main.c', SRC / 'mathlib.c', SRC / 'aw_player_parts.c',
                 SRC / 'aw_state.c'],
                cflags=SANITIZE + ['-I' + tmp])


class WerewolfStatusLinks(unittest.TestCase):
    """dbg werewolf names each link between the form and what is drawn, in either view and at death."""

    def test_dbg_werewolf_prints_what_each_view_draws(self):
        status = body(code('aw_view.c'), 'void AW_ViewWerewolfStatus(void) {')
        self.assertIn('"  view: %s (mode %d)%s; the hands %s (state %d); the server\'s view model %s\\n"', status)
        # at death: the death camera named only while it runs (its mode), and a death without it said so (v0.0.74)
        self.assertIn('death.stage==AW_DEATH_NONE?"":view.mode==AW_VIEW_DEATH?", the death camera":', status)
        self.assertIn('", dead without the death camera"', status)
        self.assertIn('p && p->v.weaponmodel?pr_strings+p->v.weaponmodel:"none"', status)
        self.assertIn('hparts_shown?"the arms from parts":"not the arms from parts",hparts_frame,hparts_built', status)
        self.assertIn('"  the body third person draws: %s%s\\n",body_model?body_model->name:"none"', status)
        self.assertIn('hpart_holds(i)?"":": no longer in its model slot"', status)
        rows = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        row = next(line for line in rows.splitlines() if line.startswith('PLAYTESTING|werewolf|'))
        self.assertIn('what each view draws now', row)


if __name__ == '__main__':
    unittest.main()
