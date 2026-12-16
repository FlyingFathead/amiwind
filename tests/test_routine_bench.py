# SPDX-License-Identifier: GPL-3.0-only
"""The scripted-routine bench (NPC-SCRIPTED-ROUTINES-SWEEP-74; tests/routine_bench.py, tests/aga_routine_bench.c).

The reading of a script's routine (its condition chains, its ending branch) is checked on scripts written for this test.
The bench itself runs on the player's own masters only (AMIWIND_DATA_FILES, or /owned in the build containers): the
game's scripts are compiled at run time into a scratch folder and nothing of the game is kept. There, Mehra Milo's
script is the case that NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74 broke: through the real script interpreter, script host
and ambient actor AI, her dialogue answer's travel ends and her script sees the end (level 6) with today's death test;
with the old one (an edict's health of 0 read as death) the travel ends and her script never sees it (level 5)."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]

import routine_bench as rb  # noqa: E402

TRAVEL = '''Begin ShapeTest
short done
short state
short going
if ( MenuMode == 1 )
    return
endif
if ( done == 1 )
    return
endif
if ( state == 2 )
    AiTravel 100 200 0
    set state to 3
endif
if ( GetCurrentAiPackage == 1 )
    set going to 1
    if ( GetAIPackageDone == 1 )
        set done to 1
        set going to 0
        AiWander 128 6 0 40 30 20 0 0 0 0 0 0
    endif
else
    set going to 0
endif
End'''


class RoutineReadingTests(unittest.TestCase):
    def test_guards_and_branches_make_the_chain(self):
        rows = rb.parse(TRAVEL)
        travel = next(s for s in rows if s['line'].startswith('AiTravel'))
        # the guards that return ahead of it count as false; its own block's test as true
        self.assertEqual(travel['chain'], [('( MenuMode == 1 )', False), ('( done == 1 )', False),
                                           ('( state == 2 )', True)])
        going0 = [s for s in rows if s['line'] == 'set going to 0'][-1]
        self.assertIn(('( GetCurrentAiPackage == 1 )', False), going0['chain'])

    def test_a_guard_of_several_branches_counts_each_as_false(self):
        rows = rb.parse('''Begin GuardTest
if ( GetJournalIndex "A_Quest" < 20 )
    return
elseif ( GetJournalIndex "A_Quest" >= 100 )
    return
endif
if ( GameHour < 6 )
    return
else
    set waited to 1
endif
AiTravel 1 2 3
End''')
        travel = next(s for s in rows if s['line'].startswith('AiTravel'))
        # every branch of the first block returns: both tests are false after it; the second has an else that goes
        # on, so it is no guard
        self.assertEqual(travel['chain'], [('( GetJournalIndex "A_Quest" < 20 )', False),
                                           ('( GetJournalIndex "A_Quest" >= 100 )', False)])

    def test_the_ending_branch_is_the_one_that_reads_the_end(self):
        end = rb.ending(rb.parse(TRAVEL))
        self.assertEqual([s['line'] for s in end], ['set done to 1', 'set going to 0',
                                                    'AiWander 128 6 0 40 30 20 0 0 0 0 0 0'])

    def test_conditions_parse(self):
        self.assertEqual(rb.atom('( GetJournalIndex "A_Quest" >= 10 )'), (['GetJournalIndex', 'A_Quest'], '>=', 10.0))
        self.assertEqual(rb.atom('( "someone"->GetAIPackageDone == 1 )'), (['someone', 'GetAIPackageDone'], '==', 1.0))
        self.assertEqual(rb._satisfy('<', 50, 0), 0)
        self.assertEqual(rb._falsify('<', 50, 0), 50)
        self.assertEqual(rb._satisfy('>=', 50, 0), 50)

    def test_the_old_death_test_goes_back_where_todays_stands(self):
        # the comparison is meaningful only if each of today's texts stands once in the engine
        for name, now, then in rb.OLD_PREDICATE:
            with self.subTest(file=name):
                self.assertEqual((rb.SRC / name).read_text(encoding='utf-8', errors='replace').count(now), 1)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('objdump'), 'a C compiler and objdump are required')
@unittest.skipUnless(rb.data_folder(), 'the routine bench runs on the player\'s own masters: none found '
                                       '(AMIWIND_DATA_FILES or /owned)')
class RoutineBenchGameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-routine-bench-test-'))
        game = rb.Game(rb.data_folder(), cls.work / 'data')
        exe = {'line': rb.build_bench(cls.work / 'line'), 'old': rb.build_bench(cls.work / 'old', old=True)}
        case = rb.Case(game, 'MehraMiloScript')
        cls.got = {v: rb.run_case(exe[v], case, cls.work / 'data', cls.work / v) for v in exe}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def test_her_travel_ends_and_her_script_sees_it(self):
        got = self.got['line']
        self.assertEqual(got['rc'], 0, got['lines'][-3000:])
        self.assertEqual(got['level'], 6, (got['reason'], got['lines'][-3000:]))
        self.assertTrue(got['package'].startswith('travel '), got['package'])
        self.assertLess(got['arrived'], got['saw end'] + 1)

    def test_the_old_death_test_leaves_her_short_of_the_end(self):
        got = self.got['old']
        self.assertEqual(got['rc'], 0, got['lines'][-3000:])
        # the travel ends all the same; the script never reads it
        self.assertEqual(got['level'], 5, (got['reason'], got['lines'][-3000:]))
        self.assertIsNotNone(got['arrived'])
        self.assertIsNone(got['saw end'])


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('objdump'), 'a C compiler and objdump are required')
@unittest.skipUnless(rb.data_folder(), 'the routine bench runs on the player\'s own masters: none found '
                                       '(AMIWIND_DATA_FILES or /owned)')
class FollowEndingGameTests(unittest.TestCase):
    """FOLLOW-DONE-READS-AS-TRAVEL-74 on the game's own scripts (routine_bench.FOLLOW_MATRIX): the fourteen whose ending
    asks GetAIPackageDone inside GetCurrentAIPackage == 3, each in three cases: the follow ends by itself (the ending
    runs, the tick reads 3 / 1), the script's fallback (the ending runs, 3 / 0), neither (no ending, still following).
    Before the fix every first case failed: the ended follow read as a finished travel (1 / 1).
    assabaScript's fallback asks xPos > 84700 and, inside it, xPos < 83700 (and xPos is a short): no position passes it,
    in the original's source and in its compiled code alike. That is the original's and stays: its fallback case
    expects no ending. Do not "fix" the script or the case.
    AIWANDER-CENTRE-AT-SPAWN-NOT-HERE-74, case W: the player leads the follower 1200 units from its spawn, the follow
    ends there, and the Wander the ending gives (thirteen of the fourteen; J'Saddha's ending gives none) stays around
    that spot. Before the fix each of the thirteen walked back to its spawn."""

    @classmethod
    def setUpClass(cls):
        cls.work = Path(tempfile.mkdtemp(prefix='aw-follow-ending-test-'))
        cls.game = rb.Game(rb.data_folder(), cls.work / 'data')
        cls.exe = rb.build_bench(cls.work / 'line')
        cls.rows = rb.follow_matrix(cls.work, min(8, os.cpu_count() or 1), game=cls.game, exe=cls.exe)
        cls.wander = rb.follow_matrix(cls.work, min(8, os.cpu_count() or 1), game=cls.game, exe=cls.exe, cases='W')
        cls.cases = {}
        for name in ('hidesFootScript', 'ColonyHroldar_B'):
            (cls.work / name).mkdir()
            cls.cases[name] = rb.run_case(cls.exe, rb.Case(cls.game, name), cls.work / 'data', cls.work / name)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def test_every_case_of_the_fourteen(self):
        self.assertEqual(len(self.rows), 42)
        for row in self.rows:
            with self.subTest(script=row['script'], case=row['case']):
                self.assertTrue(row['pass'], row)

    def test_the_ended_follow_reads_follow_done(self):
        for row in self.rows:
            if row['case'] == 'A':
                with self.subTest(script=row['script']):
                    self.assertEqual(row['reads'], '3/1', row)

    def test_the_impossible_fallback_stays_impossible(self):
        row = next(r for r in self.rows if r['script'] == 'assabaScript' and r['case'] == 'B')
        self.assertEqual(row['got'], 'no ending', row)
        # 85000 kept in a short: the original's local wraps, below either line
        self.assertEqual(row['xPos'], 85000 - 65536, row)

    def test_the_endings_wander_stays_where_the_follow_ended(self):
        self.assertEqual(len(self.wander), 14)
        for row in self.wander:
            with self.subTest(script=row['script']):
                self.assertTrue(row['pass'], row)
                if row['script'] == 'jsaddhaScript':
                    self.assertIsNone(row['wander'], row)       # his ending gives no Wander
                    continue
                self.assertGreater(row['wander'], 0, row)
                self.assertGreater(row['farthest'], 32, row)    # it does wander
                self.assertGreater(row['from spawn'], rb.WANDER_AWAY - row['wander'] - rb.WANDER_SLACK, row)

    def test_the_sweep_sees_the_follow_and_the_escort_end(self):
        for name, got in self.cases.items():
            with self.subTest(script=name):
                self.assertEqual(got['rc'], 0, got['lines'][-3000:])
                self.assertEqual(got['level'], 6, (got['reason'], got['lines'][-3000:]))


if __name__ == '__main__':
    unittest.main()
