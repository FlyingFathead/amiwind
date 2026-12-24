# SPDX-License-Identifier: GPL-3.0-only
"""A sprung trap's spell lands on the one who opened the trapped door or container (DOOR-TRAPS-NOT-SPRUNG-55,
TRAPS-WHEN-OPENED-63; docs/WORLD_MECHANISMS.md "Traps").

The rule (OpenMW 0.53 apps/openmw/mwworld/actiontrap.cpp, read, not copied): the trap is cast by the trapped object on
the actor who opened it; the object is no actor, so its Touch and Target effects land on that actor (the player) and
its Self effects on no one. Natively: the script host's own trap_cast cut out of aw_mwhost.c into a slice, the real
cast (aw_cast.c AW_CastOn) and a recording landing (tests/aga_trap_cast_test.c). The use of a trapped door or container
reaching the cast with its spell's id is tests/aga_hinged_door_test.c's and tests/aga_focus_pickup_test.c's; the box
that says a door is trapped is checked there too (aw_hinged_door.c AW_DoorFocus, aw_inventory.c AW_DoorFocusLines) and
here in the source (aw_scene.c AW_SceneDraw)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine/aga/src'
# src before tools (TEST-WORKER-SYSPATH-32)
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
TRAP = 'static int trap_cast(const char *spell){'


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at)]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class TrapCastNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_aga_native_source as native
        host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
            (tmp / 'trap_slice.c').write_text('/* cut from aw_mwhost.c by tests/test_trap_cast_native.py */\n' +
                                              function(host, TRAP), encoding='utf-8')
            exe = tmp / 'trap-cast'
            built = subprocess.run(['cc', '-std=gnu89', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                                    '-include', str(ROOT / 'tests/aga_test_files.h'), '-I' + str(tmp), '-I' + str(SRC),
                                    str(ROOT / 'tests/aga_trap_cast_test.c'), str(SRC / 'aw_cast.c'),
                                    str(ROOT / 'tests/aga_hook_stubs.c'), str(SRC / 'aw_format.c'), '-lm', '-o', str(exe)],
                                   capture_output=True, text=True)
            assert built.returncode == 0, built.stdout + built.stderr
            run = subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=60)
            assert run.returncode == 0, run.stdout + run.stderr
            cls.out = run.stdout

    def line(self, key):
        return next(l for l in self.out.splitlines() if l.startswith(key + ':') or l.startswith(key + ' '))

    def test_the_frost_trap_lands_on_the_player(self):
        # trap_frost00: Frost Damage 20 on Touch, cast by the urn or the door on the player who opened it
        self.assertEqual(self.line('frost'), 'frost 1')
        self.assertEqual(self.line('frost lands'), 'frost lands: [player range 1 row 7 effect 16]')

    def test_a_mixed_trap_lands_touch_and_target_on_the_player_and_self_on_no_one(self):
        self.assertEqual(self.line('mixed'), 'mixed 1')
        self.assertEqual(self.line('mixed lands'),
                         'mixed lands: [player range 1 row 8 effect 27] [player range 2 row 8 effect 14]')

    def test_an_unknown_spell_lands_nothing(self):
        self.assertEqual(self.line('unknown'), 'unknown 0')
        self.assertEqual(self.line('unknown lands'), 'unknown lands:')
        self.assertEqual(self.line('lookups'), 'lookups 3')
        # the traps' spells have no area: no burst's look is asked (MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76)
        self.assertEqual(self.line('area looks'), 'area looks 0')


class TrapSourceTests(unittest.TestCase):
    def test_the_spring_casts_the_trap_through_the_host(self):
        spring = body(code('aw_hinged_door.c'), 'int AW_TrapSpring(unsigned reference){')
        self.assertIn('if(aw_trap_cast && aw_trap_cast(spell))traps_sprung++;', spring)
        self.assertIn('aw_trap_cast=trap_cast;', code('aw_mwhost.c'))

    def test_a_doors_box_says_trapped_and_locked(self):
        # DOOR-TRAPS-NOT-SPRUNG-55: the Morrowind name-label style's box of a load door or a hinged door takes its lock
        # and trap lines (OpenMW 0.53 mwclass/door.cpp getToolTipInfo 282-291); before, the door's box held its name only
        draw = re.sub(r'\s+', '', body(code('aw_scene.c'), 'void AW_SceneDraw(void) {'))
        self.assertIn('door_box=1;door_ref=links[i].reference;', draw)
        self.assertIn('aw_hinged_hint(&name,&action)){door_box=2;', draw)
        # FOCUS-BOX-NO-TRAPPED-WORD-75 (DOOR-BOX-LOCK-LEVEL-READ-FIRST-75): the door's flags asked first, then its level
        # passed; before, the level and the call that sets it were arguments of one call, whose order C leaves open
        self.assertIn('intflags=door_box&&aw_door_focus?aw_door_focus(door_box==1?door_ref:0,&door_level):0;'
                      'lines=flags&&AW_DoorFocusLines(flags,door_level,focus_weight,focus_value,sizeof(focus_weight));'
                      'AW_UIFocusBox(shown,lines?focus_weight:NULL,lines?focus_value:NULL,0);', draw)
        hinged = code('aw_hinged_door.c')
        self.assertIn('{extern int (*aw_door_focus)(unsigned reference,int *level);aw_door_focus=AW_DoorFocus;}', hinged)
        focus = body(hinged, 'int AW_DoorFocus(unsigned reference,int *level){')
        self.assertIn('if(AW_TrapSpell(reference))flags|=2;', focus)
        lines = body(code('aw_inventory.c'),
                     'int AW_DoorFocusLines(int flags,int level,char *lock_line,char *trap_line,int size){')
        self.assertIn('focus_label_trap()', lines)
        self.assertIn('focus_label_lock()', lines)


if __name__ == '__main__':
    unittest.main()
