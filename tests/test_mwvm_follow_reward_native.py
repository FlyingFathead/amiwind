# SPDX-License-Identifier: GPL-3.0-only
"""A follower's two ways to one reward, as the interpreter runs them.

A quest follower's watch in the main quest is shaped so: while the actor's package is a follow (GetCurrentAIPackage
3), one block rewards the player once the follow is done (GetAIPackageDone 1), and a second block after it, with no
return between them, gives the same reward once the player is in the destination room (GetPCCell). Each block sets the
local that makes every later run return and gives the actor an AIWander in place of the follow.

How the original and OpenMW decide which block runs (OpenMW apps/openmw/mwmechanics/aifollow.cpp AiFollow::execute,
aisequence.cpp AiSequence::execute, mwscript/aiextensions.cpp OpGetAiPackageDone and OpGetCurrentAIPackage): a follow
with a destination ends only when the actor is near its final point and, indoors, in the package's cell; the sequence
then marks itself done and keeps the follow as its last package until another one runs, and GetCurrentAIPackage reads
that last package. A script's if blocks are plain jumps (components/compiler/controlparser.cpp): the first block does
not stop the second. So:

- the player entering the room first (the usual order, the player leading through the door): the room block rewards
  and the AIWander replaces the follow, which then never reports done: one reward;
- the follow done while the player is elsewhere: the first block rewards: one reward;
- both true in the same run: both blocks run, two rewards. That is the original's own script and OpenMW's behaviour,
  and it is NOT a requirement for normal play: the follow ends only at its final point in the room, so the room block
  usually wins first.

Here a synthetic watch of that shape (written for the test, no game text) runs through the real interpreter on a file
the builder's own compiler and writer made; the host answers the package, its end, the player's room and the AIWander
on a schedule per case (tests/aga_mwvm_follow_reward_test.c). In the engine, the follow done branch needs a finished
follow that still reads 3 with done 1 for the run after its end. Synthetic data only; the native part runs in the Linux
gate."""
import os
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
from test_mwscript import record, sub, scpt, cell_exterior, cell_interior  # noqa: E402

REF = 810
ROOM = 'Reward Room'
ROOMS = {ROOM.casefold(): {'map': 'ri0000000810', 'offset': [0, 0, 0]}}
CASES = ('neither', 'done', 'room', 'both', 'order')
SCRIPT = '''Begin FollowRewardTest
short rewardDone
short followNow
short rewards
if ( MenuMode == 1 )
    return
endif
if ( rewardDone == 1 )
    return
endif
if ( GetCurrentAIPackage == 3 )
    set followNow to 1
    if ( GetAIPackageDone == 1 )
        set rewardDone to 1
        set followNow to 0
        set rewards to ( rewards + 1 )
        AIWander 256 0 0 40 20 20 0 0 0 0 0 0
    endif
    if ( GetPCCell "Reward Room" == 1 )
        set rewardDone to 1
        set followNow to 0
        set rewards to ( rewards + 1 )
        AIWander 256 0 0 40 20 20 0 0 0 0 0 0
    endif
endif
End'''


def compiled():
    """The file's bytes and the stable number its GetPCCell row gives the room."""
    tmp = Path(tempfile.mkdtemp(prefix='aw-mwvm-follow-reward-'))
    try:
        out = [record('TES3', sub('HEDR', b'\0' * 300)), scpt('FollowRewardTest', SCRIPT),
               record('ACTI', sub('NAME', 'follow_test'), sub('SCRI', 'FollowRewardTest')),
               cell_exterior(0, 0, [(REF, 'follow_test', (0, 0, 0))]), cell_interior(ROOM)]
        (tmp / 'Morrowind.esm').write_bytes(b''.join(out))
        data = GameData().load(tmp)
        prog, comp = compile_program(data, None, handwritten=(), rooms=ROOMS)
        rows = {r['name'].casefold(): r for r in prog.pccells.rows}
        raw, _ = awms.write(prog, comp, bindings(prog, comp), {'ops_per_run': 500})
        return raw, rows[ROOM.casefold()]['rooms']
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class FollowRewardNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        raw, cls.rooms = compiled()
        cls.runs = {}
        with tempfile.TemporaryDirectory(prefix='aw-mwvm-follow-reward-native-') as tmp:
            tmp = Path(tmp)
            (tmp / 'test.awm').write_bytes(raw)
            outs = {c: tmp / ('%s.txt' % c) for c in CASES}
            sets = [[str(outs[c]), str(tmp / 'test.awm'), str(REF), str(cls.rooms[0] if cls.rooms else -1), c]
                    for c in CASES]
            case = cls('test_one_way_alone_rewards_once')
            NativeSourceTests.compile_run(
                case, 'aga_mwvm_follow_reward_test.c', [SRC / 'aw_mwvm.c'],
                cflags=['-Wall', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'], argument_sets=sets)
            for c, path in outs.items():
                cls.runs[c] = path.read_text(encoding='ascii').splitlines()

    def last(self, case):
        return [l for l in self.runs[case] if l.startswith('S ')][-1]

    def wanders(self, case):
        return [l for l in self.runs[case] if l.startswith('W ')]

    def test_the_room_is_a_row_and_the_watch_is_bound(self):
        self.assertEqual(len(self.rooms), 1, 'GetPCCell "Reward Room" has no room number')
        for c in CASES:
            self.assertIn('attached 1', self.runs[c])
            self.assertIn('done', self.runs[c])
            self.assertEqual([l for l in self.runs[c] if l.startswith('warn ')], [], c)

    def test_a_follow_that_never_ends_rewards_nothing(self):
        # following, the player elsewhere: followNow set, no reward, the follow kept
        self.assertEqual(self.last('neither'), 'S 5 0 1 0 package 3 wanders 0')

    def test_one_way_alone_rewards_once(self):
        # the follow done (the player elsewhere), or the player in the room (the follow not done): one reward, one
        # AIWander in place of the follow, and every later run returns
        for c in ('done', 'room'):
            states = [l for l in self.runs[c] if l.startswith('S ')]
            self.assertEqual(states[0], 'S 0 0 1 0 package 3 wanders 0', c)
            self.assertEqual(states[1], 'S 1 1 0 1 package 0 wanders 1', c)
            self.assertEqual(self.last(c), 'S 5 1 0 1 package 0 wanders 1', c)
            self.assertEqual(self.wanders(c), ['W 1 12 values, range 256'], c)

    def test_both_in_one_run_reward_twice_as_the_script_is_written(self):
        # the script's two blocks are plain jumps: the first block's reward and AIWander do not stop the second,
        # which reads the player's room, not the package; the original's script text and OpenMW alike
        self.assertEqual(self.last('both'), 'S 5 1 0 2 package 0 wanders 2')
        self.assertEqual(self.wanders('both'), ['W 1 12 values, range 256'] * 2)

    def test_the_usual_order_rewards_once(self):
        # the player in the room first: the room block rewards and replaces the follow; the follow's end reported a
        # run later finds the watch done and returning
        states = [l for l in self.runs['order'] if l.startswith('S ')]
        self.assertEqual(states[1], 'S 1 1 0 1 package 0 wanders 1')
        self.assertEqual(states[2], 'S 2 1 0 1 package 3 wanders 1')
        self.assertEqual(self.last('order'), 'S 5 1 0 1 package 3 wanders 1')


if __name__ == '__main__':
    unittest.main()
