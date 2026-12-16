# SPDX-License-Identifier: GPL-3.0-only
"""The actor health ledger (ACTOR-HEALTH-STATES-74): tests/actor_health/checks.json and its page docs/ACTOR_HEALTH.md.

Every row is checked by tools/actor_health.py: its fields and its two statuses, natively and in play. A native pass
names the tests that show it, each found in its file; a pass in play names each run with its build, its session file
and the place it was seen. A pass without that evidence is refused, and so is a stale page. The ledger names the faults
it covers, and each of them has a row."""
import contextlib
import copy
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import actor_health  # noqa: E402

FAULTS = ('RESIDENT-DEATH-TEST-HEALTH-74', 'FIGHT-START-HEALS-HURT-RESIDENT-74', 'EVERY-RESIDENT-SAVED-AS-HURT-74',
          'ACTOR-VS-ACTOR-DAMAGE-LOST-74', 'FIGHT-RELEASE-LOSES-LAST-BLOW-74', 'DEAD-BODY-NO-SLOT-READS-ALIVE-74')
RUN = {'run': 'part1 r1', 'build': 'v0.0.74-dev8', 'session': 'sessions/actor_health_part1.txt',
       'place': 'Seyda Neen, Draren Thiralas\' House, local 0 0 0, facing N 0 P:0'}


def row(rid, **fields):
    base = {'id': rid, 'group': rid[0], 'what': 'x', 'expected': 'y', 'native': 'pass',
            'evidence': ['tests/test_actor_health_native.py::test_the_records_death'], 'play': 'not checked',
            'play_evidence': [], 'fault': [], 'note': ''}
    base.update(fields)
    return base


def problems_of(extra_rows):
    ledger = copy.deepcopy(actor_health.load())
    ledger['rows'] += extra_rows
    return actor_health.problems(ledger)


class ActorHealthLedgerTests(unittest.TestCase):
    def test_the_ledger_has_no_problem_and_its_page_is_current(self):
        ledger = actor_health.load()
        self.assertEqual(actor_health.problems(ledger), [])
        self.assertEqual((ROOT / actor_health.PAGE).read_text(encoding='utf-8'), actor_health.render(ledger),
                         'docs/ACTOR_HEALTH.md is stale: run python3 tools/actor_health.py page')

    def test_every_group_and_every_fault_of_the_work(self):
        ledger = actor_health.load()
        self.assertEqual({r['group'] for r in ledger['rows']}, set(actor_health.GROUPS))
        for fault in FAULTS:
            with self.subTest(fault=fault):
                self.assertIn(fault, ledger['faults_covered'])
                self.assertTrue(any(fault in r['fault'] for r in ledger['rows']))

    def test_nothing_is_passed_in_play_without_a_run(self):
        # today no row has been seen in play: every play status says so
        for r in actor_health.load()['rows']:
            with self.subTest(row=r['id']):
                self.assertEqual((r['play'], r['play_evidence']), ('not checked', []))

    def test_a_native_pass_without_its_test_is_refused(self):
        self.assertIn('A99: native pass without evidence', problems_of([row('A99', evidence=[])]))
        for evidence, words in (('tests/test_actor_health_native.py::test_no_such_test', 'no test'),
                                ('tests/test_no_such_file.py::test_x', 'no file'),
                                ('it works in the game', 'is not')):
            with self.subTest(evidence=evidence):
                found = [p for p in problems_of([row('A99', evidence=[evidence])]) if p.startswith('A99:')]
                self.assertEqual(len(found), 1, found)
                self.assertIn(words, found[0])

    def test_a_pass_in_play_without_its_run_build_session_and_place_is_refused(self):
        self.assertIn('B99: play pass without its run', problems_of([row('B99', play='pass')]))
        self.assertEqual([p for p in problems_of([row('B99', play='pass', play_evidence=[RUN])])
                          if p.startswith('B99')], [])
        for field in ('build', 'session', 'place'):
            with self.subTest(empty=field):
                run = dict(RUN, **{field: ''})
                found = [p for p in problems_of([row('B99', play='pass', play_evidence=[run])]) if p.startswith('B99')]
                self.assertEqual(len(found), 1, found)
                self.assertIn('empty %s' % field, found[0])
        bad = dict(RUN, build='dev8')
        self.assertTrue(any('is not vX.Y.Z' in p for p in problems_of([row('B99', play='pass', play_evidence=[bad])])))
        no_place = {k: v for k, v in RUN.items() if k != 'place'}
        self.assertTrue(any('does not have exactly' in p
                            for p in problems_of([row('B99', play='pass', play_evidence=[no_place])])))
        self.assertIn('B99: play evidence on a row not passed or failed in play',
                      problems_of([row('B99', play_evidence=[RUN])]))

    def test_the_other_refusals(self):
        found = problems_of([row('B98', native='fail', evidence=[]),
                             row('C99', native='not checked', evidence=[]),
                             row('D99', group='E', native='done'),
                             row('E99', play='fail', play_evidence=[RUN]),
                             row('F99', fault=['not an id']),
                             row('A1')])
        for words in ('B98: fail without its fault id', 'C99: native not checked without a note',
                      'D99: the id is not its group', "D99: native 'done'", 'E99: fail without its fault id',
                      "F99: fault 'not an id'", 'A1: listed twice'):
            with self.subTest(words=words):
                self.assertTrue(any(p.startswith(words) for p in found), found)
        ledger = copy.deepcopy(actor_health.load())
        ledger['rows'] = [r for r in ledger['rows'] if r['group'] != 'I']
        self.assertIn('group I has no row', actor_health.problems(ledger))
        ledger = copy.deepcopy(actor_health.load())
        ledger['faults_covered'].append('NO-SUCH-FAULT-74')
        self.assertIn('fault NO-SUCH-FAULT-74 is named by no row', actor_health.problems(ledger))

    def test_the_page_is_in_the_docs_index(self):
        self.assertIn('"ACTOR_HEALTH.md"', (ROOT / 'docs/README.topics.json').read_text(encoding='utf-8'))
        self.assertIn('](ACTOR_HEALTH.md)', (ROOT / 'docs/README.md').read_text(encoding='utf-8'))

    def test_the_check_command(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = actor_health.main(['actor_health.py', 'check'])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn('0 problems', buf.getvalue())


if __name__ == '__main__':
    unittest.main()
