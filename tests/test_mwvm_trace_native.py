# SPDX-License-Identifier: GPL-3.0-only
"""The bounded trace of one reference's script runs (NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74).

"chim actors ambient trace REF" writes, for that reference's script, what MenuMode, GetCurrentAIPackage, GetAIPackageDone
and GetPos returned to the script in each run, the locals it set and how the run ended, or why the tick passed it by
(aw_mwvm.c AW_MwvmTrace). A run's line equal to the last one is counted, not printed. Here a synthetic travel watch (as
Mehra Milo's script is: menu mode returns, done returns, package 1 sets travelNow, its end or Y past 1730 sets
travelDone) runs through the real interpreter on a file the builder's own compiler and writer made, twice placed, with
the host's answers on a schedule (tests/aga_mwvm_trace_test.c). Checked: the values as the opcodes returned them, the
locals set, a Wander with Y already past the line (nothing set: no success outside the travel), the menu's early
return, the far player's skip, the line at Y 1730 (not past it) and at 1731 (past it), the
repeats counted, nothing from the other placement, the budget's end, and the same locals tick by tick with the trace
on, off and cut short (a readout only). Synthetic data only; the native part runs in the Linux gate."""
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
# src before tools (TEST-WORKER-SYSPATH-32): tools/mwad.py would otherwise shadow the src/mwad package
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

from mwscript.gamedata import GameData  # noqa: E402
from mwscript.compiler import compile_program, bindings  # noqa: E402
from mwscript import awms  # noqa: E402
from test_mwscript import record, sub, scpt, glob, cell_exterior  # noqa: E402

TRACED, OTHER = 800, 801
SCRIPT = '''Begin TravelWatchTest
short travelDone
short travelNow
if ( MenuMode == 1 )
    return
endif
if ( travelDone == 1 )
    return
endif
if ( GetCurrentAIPackage == 1 )
    set travelNow to 1
    if ( GetAIPackageDone == 1 )
        set travelDone to 1
    elseif ( GetPos Y > 1730 )
        set travelDone to 1
    endif
    if ( travelDone == 1 )
        set WatchDone to ( WatchDone + 1 )
    endif
endif
End'''


def compiled():
    tmp = Path(tempfile.mkdtemp(prefix='aw-mwvm-trace-'))
    try:
        # the global it counts on is what makes it more than dead weight (an inert script is not bound)
        out = [record('TES3', sub('HEDR', b'\0' * 300)), glob('WatchDone', 's', 0), scpt('TravelWatchTest', SCRIPT),
               # an activator carries the script (its placements are bound in the file, as the lookout's are in
               # test_script_ai_package_done); the host answers the package queries, so no actor record is needed
               record('ACTI', sub('NAME', 'watch_test'), sub('SCRI', 'TravelWatchTest'))]
        out.append(cell_exterior(0, 0, [(TRACED, 'watch_test', (0, 0, 0)), (OTHER, 'watch_test', (16, 0, 0))]))
        (tmp / 'Morrowind.esm').write_bytes(b''.join(out))
        data = GameData().load(tmp)
        prog, comp = compile_program(data, None, handwritten=(), rooms={})
        raw, _ = awms.write(prog, comp, bindings(prog, comp), {'ops_per_run': 500})
        return raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class ScriptTraceNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        raw = compiled()
        cls.runs = {}
        with tempfile.TemporaryDirectory(prefix='aw-mwvm-trace-native-') as tmp:
            tmp = Path(tmp)
            (tmp / 'test.awm').write_bytes(raw)
            sets, outs = [], {}
            for name, lines in (('on', 200), ('off', 0), ('short', 5)):
                outs[name] = tmp / ('%s.txt' % name)
                sets.append([str(outs[name]), str(tmp / 'test.awm'), str(TRACED), str(OTHER), str(lines)])
            case = cls('test_the_trace_changes_nothing')
            NativeSourceTests.compile_run(
                case, 'aga_mwvm_trace_test.c', [SRC / 'aw_mwvm.c'],
                cflags=['-Wall', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'], argument_sets=sets)
            for name, path in outs.items():
                cls.runs[name] = path.read_text(encoding='ascii').splitlines()

    def trace(self, run='on'):
        return [l.split(' ', 2)[2] for l in self.runs[run] if l.startswith('T ')]

    def states(self, run):
        return [l for l in self.runs[run] if l.startswith('S ')]

    def test_the_trace_changes_nothing(self):
        for run in ('on', 'off', 'short'):
            self.assertIn('done', self.runs[run])
            self.assertIn('attached 2', self.runs[run])
        self.assertEqual(self.states('on'), self.states('off'))
        self.assertEqual(self.states('short'), self.states('off'))
        self.assertEqual(self.trace('off'), [])
        # the watch: nothing while it wanders, though Y is past the line; travelNow from the travel's first run,
        # travelDone once Y passed 1730 (tick 25); the other placement never
        self.assertEqual(self.states('off')[2], 'S 2 traced 0 0 other 0 0')
        self.assertEqual(self.states('off')[3], 'S 3 traced 0 1 other 0 0')
        self.assertEqual(self.states('off')[24], 'S 24 traced 0 1 other 0 0')
        self.assertEqual(self.states('off')[25], 'S 25 traced 1 1 other 0 0')

    def test_each_run_reads_as_the_opcodes_returned(self):
        lines = self.trace()
        # the Wander: the package read 0, nothing else asked or set
        self.assertEqual(lines[0], 'script f1 dt 0.250: menumode=0 package=0 end')
        self.assertEqual(lines[1], 'script f2 and on: the same again 2 times')
        self.assertRegex(lines[2], r'^script f4 dt 0\.250: menumode=0 package=1 local1=1 packagedone=0 getpos y=1700\.00 end$')
        self.assertRegex(lines[3], r'^script f5 dt 0\.250: .* getpos y=1705\.00 end$')
        # in the menu: MenuMode reads 1 and the script returns before anything else
        self.assertTrue(any(re.match(r'^script f19 dt 0\.250: menumode=1 return$', l) for l in lines), lines)
        # the player far away: the tick passes the script by
        self.assertTrue(any(re.match(r'^script f22 dt 0\.250: skipped, not active$', l) for l in lines), lines)
        # Y at the line is not past it; one unit more is
        at = next(l for l in lines if 'getpos y=1730.00' in l)
        self.assertNotIn('local0=1', at)
        past = next(l for l in lines if 'getpos y=1731.00' in l)
        self.assertRegex(past, r'getpos y=1731\.00 local0=1 end$')
        # done: every later run returns at once
        self.assertTrue(any(re.match(r'^script f27 dt 0\.250: menumode=0 return$', l) for l in lines), lines)

    def test_repeats_are_counted_and_the_other_placement_left_out(self):
        lines = self.trace()
        # standing short of the line (ticks 5 to 14): one line, then the count of the nine more
        self.assertIn('script f10 and on: the same again 9 times', lines)
        # the runs after the end: one line and its count, written when the trace stops
        self.assertTrue(lines[-1].startswith('script f') and 'the same again' in lines[-1], lines)
        # the other placement has no package: its runs would read package=-1, which the traced one never does
        self.assertFalse([l for l in lines if 'package=-1' in l], lines)

    def test_the_budget_ends_the_trace(self):
        lines = self.trace('short')
        self.assertEqual(len(lines), 6, lines)
        self.assertEqual(lines[-1], 'script trace: its line budget is used up, the trace stops')
        self.assertEqual(lines[:5], self.trace()[:5])



def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


class AmbientTraceSourceTests(unittest.TestCase):
    """The actor side of the trace (aw_ambient.c): the console's command starts both parts with one reference and one
    budget, every think of that actor is read before and after, each reason a frame passes it by is told, and the
    readout writes nothing to the actor's slot or entity."""

    def test_the_command_starts_both_parts(self):
        ambient = code('aw_ambient.c')
        command = ambient[ambient.index('else if(!strcmp(a,"trace") && Cmd_Argc()>4){'):]
        command = command[:command.index('else if(!strcmp(a,"list")){')]
        self.assertIn('AW_MwvmTrace(atrace.ref>0?(uint32_t)ref:0,atrace.ref>0?lines:0,atrace_out);', command)
        self.assertIn('int lines=Cmd_Argc()>5?Q_atoi(Cmd_Argv(5)):2000;', command)
        self.assertIn('atrace.radius=Cmd_Argc()>6?(float)Q_atof(Cmd_Argv(6)):64;', command)

    def test_each_think_is_read_before_and_after_and_each_skip_told(self):
        ambient = code('aw_ambient.c')
        physics = function(ambient, 'void AW_AmbientPhysics(void) {')
        self.assertIn('atrace_think(s,"before",dt);AW_SPIKE_BEGIN(a0);st.thinks++;think(s,dt);atrace_think(s,"after",dt);',
                      physics)
        for why in ('its slot released (its entity freed or its reference changed)', 'beyond the actor range',
                    'another owner holds it (a companion, no think, hidden)', 'disabled', 'no slot holds it'):
            self.assertIn('atrace_skip("%s");' % why, physics)

    def test_the_readout_writes_nothing_to_the_actor(self):
        ambient = code('aw_ambient.c')
        body = function(ambient, 'static void atrace_think(slot_t *s,const char *when,float dt){')
        # no assignment to the slot or its entity, and none of the calls that move a walk on
        self.assertIsNone(re.search(r's->(?:\w+|\.|\[[^\]]*\]|->)*\s*(=(?!=)|\+\+|--|[-+*/|&]=)', body), body)
        for call in ('think(', 'travel_end(', 'release(', 'walk_frames(', 'SV_', 'AW_MwvmSetOrigin('):
            self.assertNotIn(call, body.replace('atrace_think(', ''))
        mwvm = code('aw_mwvm.c')
        run = function(mwvm, 'static int run(int k){')
        # in the interpreter every line written is behind the run's own flag
        self.assertEqual(run.count('trace_add('), run.count('if(tr){trace_add('), run)


if __name__ == '__main__':
    unittest.main()
