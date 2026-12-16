# SPDX-License-Identifier: GPL-3.0-only
"""A script's GetAIPackageDone and GetCurrentAIPackage answer from the actor's packages (FARGOTH-STASH-STUMP-69).

lookoutScript walks Fargoth to his hiding place at night in legs: AITravel to a point, then it waits until
Fargoth->GetAiPackageDone reads 1, stands three seconds (AIWander 0), and travels on (the tree, the wall, the shore,
the tree again, the muck pond, where his stash goes into the hollow treestump). In the original the package's end is
the actor's package sequence's done flag (OpenMW 0.51 apps/openmw/mwscript/aiextensions.cpp OpGetAiPackageDone reads
AiSequence::isPackageDone; apps/openmw/mwmechanics/aisequence.cpp execute sets mDone when the running package's execute
returns true, and AiTravel's execute, apps/openmw/mwmechanics/aitravel.cpp, returns true once the actor arrived). The
script host asks the ambient module through one hook (aw_mwhost.c aw_mwscript_ai_package, the reader
aw_ambient.c AW_AmbientAiPackage, both since v0.0.54); the hook was never set, so every GetAIPackageDone read 0 and
every GetCurrentAIPackage -1 in every script: on the v0.0.69-dev8 image the night walk started (fargothwalk 1, one
AITravel, the status line's package queries marked "no ambient tables") and lookoutScript stood at walkstate 3 for
ever, the stump empty. AW_AmbientInit now sets it with the other script hooks.

NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: GetCurrentAIPackage then gave -1 for every living resident all the same: the
script host took an edict's health of 0 for death, and a resident's edict carries no health (world.qc aw_npc sets
none). Mehra Milo's script asks GetCurrentAiPackage == 1 before it reads GetAIPackageDone, so her walk ended and the
main quest stood at its first step. The walker here is such a resident (its edict's health 0): its package reads 1
while it travels and at the moment its end is seen (OpenMW 0.51 aiextensions.cpp OpGetCurrentAIPackage: the last run
package's type, -1 only when the actor is dead, CreatureStats isDead), -1 once it is dead as the actor health module
reads it (aw_actorhealth.c AW_ActorIsDead, ACTOR-HEALTH-STATES-74: a fight's dead body or one placed dead, or its
record's death), 1 again for the living resident.

The behaviour runs natively: a synthetic master compiled by the builder's own compiler and writer (a two-leg walk as
lookoutScript's), the real interpreter, the script host's own calls cut out of aw_mwhost.c and the hooks as
AW_AmbientInit sets them (tests/aga_mwhost_aipackage_test.c). AMIWIND_RUNTIME_SOURCE selects another engine tree:
against the engine before the change the walker arrives at the first point and the script never sees it.

NPC-SCRIPTED-ROUTINES-SWEEP-74: the shape of Mehra Milo's script, kept as its own case: the script is the walker's own,
and it reads GetAIPackageDone only inside a GetCurrentAIPackage == 1 block, a position failsafe beside it. Its walker is
a resident (an edict with no health). The same harness, built once with the host's death test as it is and once with
the old one put back in the cut (an edict's health of 0 read as death), shows the fault and its fix: the old test never
lets the script into the block, so the walk ends and the script stands at its first state; today's sees the end. A
walker whose edict has a health of its own is the control: the shape works on both."""
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
# src before tools (TEST-WORKER-SYSPATH-32): tools/mwad.py would otherwise shadow the src/mwad package
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

from mwscript.gamedata import GameData  # noqa: E402
from mwscript.compiler import compile_program, bindings  # noqa: E402
from mwscript import awms  # noqa: E402
from test_mwscript import record, sub, scpt, glob, cell_exterior  # noqa: E402

WALKER, LOOKOUT = 700, 701
# lookoutScript's legs (its walkstates 2 to 5), on two points 1000 and 500 map units apart (game units / 4)
SCRIPT = '''Begin WalkTest
float timer
short walkstate
short travelling
short bothseen
short lastread
if ( walkstate == 0 )
    "walker_test"->AiTravel 4000 0 0
    set walkstate to 1
elseif ( walkstate == 1 )
    if ( "walker_test"->GetCurrentAIPackage == 1 )
        set travelling to travelling + 1
    endif
    if ( "walker_test"->GetAiPackageDone == 1 )
        if ( "walker_test"->GetCurrentAIPackage == 1 )
            set bothseen to bothseen + 1
        endif
        set walkstate to 2
    endif
elseif ( walkstate == 2 )
    set timer to timer + GetSecondsPassed
    "walker_test"->AiWander 0 0 0 0 0 0 0 0 0
    if ( timer > 3 )
        "walker_test"->AiTravel 4000 2000 0
        set walkstate to 3
    endif
elseif ( walkstate == 3 )
    if ( "walker_test"->GetAiPackageDone == 1 )
        if ( "walker_test"->GetCurrentAIPackage == 1 )
            set bothseen to bothseen + 1
        endif
        set walkstate to 4
        set WalkDone to 2
    endif
elseif ( walkstate == 4 )
    set lastread to "walker_test"->GetCurrentAIPackage
endif
End'''
HOOKS = ('wander', 'travel', 'ai_package')
INIT = 'void AW_AmbientInit(void) {'
# NPC-SCRIPTED-ROUTINES-SWEEP-74: the walker's own script, in the shape of Mehra Milo's (written for this test): its
# travel's end read only while GetCurrentAIPackage reads Travel, a position failsafe beside it (the walk goes along X, so
# the failsafe never fires and the end is the package's own); the harness reads slot 1 as the state and slot 4 last
NESTED = '''Begin NestedWalk
short arrived
short walkstate
short moving
short failsafe
short lastread
if ( MenuMode == 1 )
    return
endif
if ( arrived == 1 )
    set lastread to GetCurrentAIPackage
    return
endif
if ( walkstate == 0 )
    AiTravel 4000 0 0
    set walkstate to 1
    return
endif
if ( GetCurrentAIPackage == 1 )
    set moving to 1
    if ( GetAIPackageDone == 1 )
        set arrived to 1
        set moving to 0
        set walkstate to 2
        set WalkDone to 2
        AiWander 0 0 0 0 0 0 0 0 0
    endif
    if ( GetPos Y > 9000 )
        set failsafe to 1
        set arrived to 1
        set moving to 0
        set walkstate to 3
        AiWander 0 0 0 0 0 0 0 0 0
    endif
else
    set moving to 0
endif
End'''
# the death test before NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 (an edict's health alone), put back in the cut only
OLD_DEATH_TEST = ('    if(actor_dead(a,e))return -1;\n',
                  '    if((a && (a->flags&AWL_DEAD)) || e->v.health<=0)return -1;\n')


def compiled(nested=False):
    """The compiled program and its file: the lookout's two-leg walk, or (NESTED) the walker's own nested script."""
    tmp = Path(tempfile.mkdtemp(prefix='aw-ai-package-'))
    try:
        npdt = sub('NPDT', struct.pack('<24i', 0, 4, *([20] * 8), 30, 0, 60, 10, 40, 5, 15, 1, 3, 2, 4, 0, 0, 0))
        if nested:
            out = [record('TES3', sub('HEDR', b'\0' * 300)), glob('WalkDone', 's', 0), scpt('NestedWalk', NESTED),
                   record('CREA', sub('NAME', 'walker_test'), npdt, sub('FLAG', struct.pack('<I', 0x48)),
                          sub('SCRI', 'NestedWalk'))]
            out.append(cell_exterior(0, 0, [(WALKER, 'walker_test', (0, 0, 0))]))
            (tmp / 'Morrowind.esm').write_bytes(b''.join(out))
            data = GameData().load(tmp)
            prog, comp = compile_program(data, None, handwritten=(), rooms={})
            raw, _ = awms.write(prog, comp, bindings(prog, comp), {'ops_per_run': 500})
            return prog, raw
        out = [record('TES3', sub('HEDR', b'\0' * 300)), glob('WalkDone', 's', 0), scpt('WalkTest', SCRIPT),
               record('CREA', sub('NAME', 'walker_test'), npdt, sub('FLAG', struct.pack('<I', 0x48))),
               record('ACTI', sub('NAME', 'walk_lookout'), sub('SCRI', 'WalkTest'))]
        out.append(cell_exterior(0, 0, [(WALKER, 'walker_test', (0, 0, 0)), (LOOKOUT, 'walk_lookout', (8, 0, 0))]))
        (tmp / 'Morrowind.esm').write_bytes(b''.join(out))
        data = GameData().load(tmp)
        prog, comp = compile_program(data, None, handwritten=(), rooms={})
        raw, _ = awms.write(prog, comp, bindings(prog, comp), {'ops_per_run': 500})
        return prog, raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def slices(host, ambient):
    """aw_mwhost.c's AIWander and package calls, its AITravel case, and AW_AmbientInit's script hook lines."""
    calls = ('/* cut from aw_mwhost.c by tests/test_script_ai_package_done.py */\n'
             + function(host, 'static void host_wander(int instance,int target,const int32_t *values,int count){')
             + 'static unsigned long ai_queries;\n'
             + function(host, 'static int actor_dead(const aw_actor_t *a,edict_t *e){')
             + function(host, 'static int32_t host_ai_package(int instance,int target,int verb){'))
    travel = host[host.index('    case AWF_AITRAVEL:{'):host.index('    case AWF_AIFOLLOW:{')]
    init = re.sub(r'/\*.*?\*/', '', function(ambient, INIT), flags=re.S)
    lines = re.findall(r'^\s*(aw_mwscript_(?:%s)=\w+;)' % '|'.join(HOOKS), init, flags=re.M)
    wire = '/* AW_AmbientInit\'s script hooks */\nstatic void wire(void){\n%s}\n' % ''.join('    %s\n' % l for l in lines)
    return calls, travel, wire


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class AiPackageDoneNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        cls.prog, raw = compiled()
        calls, travel, wire = slices((SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace'),
                                     (SRC / 'aw_ambient.c').read_text(encoding='utf-8', errors='replace'))
        with tempfile.TemporaryDirectory(prefix='aw-ai-package-native-') as tmp:
            tmp = Path(tmp)
            (tmp / 'test.awm').write_bytes(raw)
            (tmp / 'host_slice.c').write_text(calls, encoding='utf-8')
            (tmp / 'travel_slice.c').write_text(travel, encoding='utf-8')
            (tmp / 'wire_slice.c').write_text(wire, encoding='utf-8')
            out = tmp / 'out.txt'
            case = cls('test_the_walk_goes_on_when_each_leg_is_done')
            NativeSourceTests.compile_run(
                case, 'aga_mwhost_aipackage_test.c', [SRC / 'aw_mwvm.c', SRC / 'aw_ambient.c'],
                defines=['AW_AMBIENT_HOST_TEST'],
                cflags=['-I' + str(tmp), '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all'],
                arguments=[str(out), str(tmp / 'test.awm'), str(LOOKOUT), str(cls.prog.globals.index['walkdone'])])
            cls.out = out.read_text(encoding='ascii').splitlines()

    def line(self, head):
        return next((l for l in self.out if l.startswith(head + ' ')), head + ' (none)')

    def end(self):
        words = self.line('end').split()
        return dict(zip(words[1::2], words[2::2]))

    def test_the_walk_goes_on_when_each_leg_is_done(self):
        self.assertIn('done', self.out)
        self.assertEqual(self.line('attached'), 'attached 1')
        # the ambient module's init sets all three script hooks (the old init: the package's never)
        self.assertEqual(self.line('hooks'), 'hooks wander 1 travel 1 package 1')
        # the first leg, its end seen, the pause, the second leg, its end seen (the old engine: walkstate 1 for ever,
        # the walker standing at the first point)
        self.assertEqual([int(l.split()[1]) for l in self.out if l.startswith('state ')], [1, 2, 3, 4], self.out)
        end = self.end()
        self.assertEqual((end['walkstate'], end['walkdone']), ('4', '2'), self.out)
        self.assertEqual((end['legs'], end['arrivals'], end['travels'], end['refused']), ('2', '2', '2', '0'), self.out)
        # both legs' ends seen with GetCurrentAIPackage still 1 in the same run (OpenMW's last run package)
        self.assertEqual(end['bothseen'], '2', self.out)
        # GetCurrentAIPackage read Travel (1) while the first leg ran (the old engine: -1, none)
        self.assertGreater(int(end['travelling']), 100, self.out)
        # at the second point (1000 500, arrived within 16)
        x, y = map(float, self.line('end').split()[-2:])
        self.assertLessEqual((x - 1000) ** 2 + (y - 500) ** 2, 16 ** 2 + 1, self.out)

    def test_a_living_resident_reads_its_package_and_a_dead_one_none(self):
        # the walker's edict has no health (a resident's), so the old death test read -1 for it all along
        self.assertEqual(self.line('resident'), 'resident health 0', self.out)
        # after the walk: its finished travel reads 1; its body dead (a fight's, or placed dead) -1; its record dead
        # (a script's kill, a body whose slot went) -1; living again (health still 0) 1
        self.assertEqual([l for l in self.out if l.startswith('read ')],
                         ['read alive 1', 'read body-dead -1', 'read record-dead -1', 'read living-resident 1'],
                         self.out)

    def test_each_leg_starts_where_the_last_ended(self):
        # the first point reached (within 16 of 1000 0) when its end is seen; the second leg after the three seconds'
        # pause (12 ticks and more)
        rows = {int(l.split()[1]): l.split() for l in self.out if l.startswith('state ')}
        x, y = float(rows[2][5]), float(rows[2][6])
        self.assertLessEqual((x - 1000) ** 2 + y ** 2, 16 ** 2 + 1, self.out)
        self.assertGreaterEqual(int(rows[3][3]) - int(rows[2][3]), 12, self.out)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class NestedPackageShapeNativeTests(unittest.TestCase):
    """NPC-SCRIPTED-ROUTINES-SWEEP-74: Done nested inside Current, on a resident walker; the death test as it is and as
    it was; a walker with a health of its own as the control."""
    HEALTHS = ('0', '50')

    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        cls.prog, raw = compiled(nested=True)
        calls, travel, wire = slices((SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace'),
                                     (SRC / 'aw_ambient.c').read_text(encoding='utf-8', errors='replace'))
        cls.cut_once = calls.count(OLD_DEATH_TEST[0])
        cls.out = {}
        for variant, host in (('line', calls), ('old', calls.replace(*OLD_DEATH_TEST))):
            with tempfile.TemporaryDirectory(prefix='aw-ai-package-nested-') as tmp:
                tmp = Path(tmp)
                (tmp / 'test.awm').write_bytes(raw)
                (tmp / 'host_slice.c').write_text(host, encoding='utf-8')
                (tmp / 'travel_slice.c').write_text(travel, encoding='utf-8')
                (tmp / 'wire_slice.c').write_text(wire, encoding='utf-8')
                outs = {h: tmp / ('out-%s.txt' % h) for h in cls.HEALTHS}
                case = cls('test_a_resident_sees_the_end_inside_its_package_block')
                NativeSourceTests.compile_run(
                    case, 'aga_mwhost_aipackage_test.c', [SRC / 'aw_mwvm.c', SRC / 'aw_ambient.c'],
                    defines=['AW_AMBIENT_HOST_TEST'],
                    cflags=['-I' + str(tmp), '-Wall', '-Wno-unused-function', '-fsanitize=address,undefined',
                            '-fno-sanitize-recover=all'],
                    argument_sets=[[str(outs[h]), str(tmp / 'test.awm'), str(WALKER),
                                    str(cls.prog.globals.index['walkdone']), h] for h in cls.HEALTHS])
                for h, path in outs.items():
                    cls.out[variant, h] = path.read_text(encoding='ascii').splitlines()

    def lines(self, variant, health, head):
        return [l for l in self.out[variant, health] if l.startswith(head + ' ')]

    def states(self, variant, health):
        return [int(l.split()[1]) for l in self.lines(variant, health, 'state')]

    def end(self, variant, health):
        words = (self.lines(variant, health, 'end') or ['end'])[0].split()
        return dict(zip(words[1::2], words[2::2]))

    def test_the_old_death_test_is_cut_from_todays_host(self):
        # the old test goes back exactly where today's stands (host_ai_package), or the comparison below means nothing
        self.assertEqual(self.cut_once, 1)

    def test_a_resident_sees_the_end_inside_its_package_block(self):
        out = self.out['line', '0']
        self.assertIn('resident health 0', out)
        self.assertIn('attached 1', out)
        # walkstate 1 (travelling), then 2: the end seen through GetAIPackageDone inside the GetCurrentAIPackage block,
        # never 3 (the failsafe)
        self.assertEqual(self.states('line', '0'), [1, 2], out)
        end = self.end('line', '0')
        self.assertEqual((end['walkdone'], end['legs'], end['arrivals']), ('2', '1', '1'), out)
        # arrived 1, walkstate 2, moving 0, failsafe 0, lastread: the wander it stands in once alive again (0)
        self.assertEqual(self.lines('line', '0', 'locals'), ['locals 1 2 0 0 0'], out)
        self.assertEqual(self.lines('line', '0', 'read'),
                         ['read alive 0', 'read body-dead -1', 'read record-dead -1', 'read living-resident 0'], out)

    def test_the_old_death_test_leaves_the_resident_short_of_its_end(self):
        # NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 as it was: the walk ends (the walker arrives), but GetCurrentAIPackage
        # reads -1 for the resident, so the script never enters its block: walkstate 1 for ever, WalkDone 0
        out = self.out['old', '0']
        self.assertEqual(self.states('old', '0'), [1], out)
        end = self.end('old', '0')
        self.assertEqual((end['walkdone'], end['legs'], end['arrivals']), ('0', '1', '1'), out)
        self.assertEqual(self.lines('old', '0', 'locals'), ['locals 0 1 0 0 0'], out)

    def test_a_walker_with_health_is_the_control(self):
        # the control: an edict with a health of its own (as a fighter's) read as living by both tests; the shape itself
        # works with either
        for variant in ('line', 'old'):
            with self.subTest(variant=variant):
                out = self.out[variant, '50']
                self.assertIn('resident health 50', out)
                self.assertEqual(self.states(variant, '50'), [1, 2], out)
                self.assertEqual(self.end(variant, '50')['walkdone'], '2', out)


class AiPackageDoneWiringTests(unittest.TestCase):
    def test_the_ambient_init_sets_the_package_hook(self):
        init = function(code('aw_ambient.c'), INIT)
        self.assertIn('aw_mwscript_ai_package=AW_AmbientAiPackage;', init)
        host = function(code('aw_mwhost.c'), 'static int32_t host_ai_package(int instance,int target,int verb){')
        self.assertIn('current=aw_mwscript_ai_package(e,&done);', host)

    def test_every_script_host_hook_is_set_somewhere(self):
        # a hook the script host declares and no module sets answers nothing for ever (this fault, and the combat end's
        # before it): each one is assigned in the engine
        hooks = re.findall(r'^[A-Za-z_][\w *]*\(\*(aw_mwscript_\w+)\)\s*\(', code('aw_mwhost.c'), flags=re.M)
        self.assertIn('aw_mwscript_ai_package', hooks)
        engine = ''.join(code(p.name) for p in sorted(SRC.glob('*.c')))
        unset = [h for h in hooks if not re.search(r'\b%s\s*=[^=]' % h, engine)]
        self.assertEqual(unset, [])


if __name__ == '__main__':
    unittest.main()
