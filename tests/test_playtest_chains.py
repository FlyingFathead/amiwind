# SPDX-License-Identifier: GPL-3.0-only
"""The end-to-end runs of the Playtest page (tools/playtest_chains.py, TOOLKIT-PLAYTEST-LANE-FILTER-E2E-77): the lane rule,
the honest run stopping at the first rung without an honest part and saying so, the assisted run as the game's chain
plays it, the Tribunal after the main quest's lead-in, the tries ledger's last tries and length, and the one-session
script on the library itself."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import macro_library as ml      # noqa: E402
import playtest_chains as pc    # noqa: E402

HONEST = {'kind': 'full-gameplay', 'shortcuts': ['none']}
WAYPOINT = {'kind': 'waypoint-assisted', 'shortcuts': ['waypoint']}
SHORTCUT = {'kind': 'debug-intervention', 'shortcuts': 'teleport, give-items'}


class FakeLib:
    """What the chain's code reads of a library: get(name) of entries with a header."""
    def __init__(self, heads):
        self.root = ROOT
        self.entries = {n.lower(): {'name': n, 'header': h, 'errors': [], 'path': 'tests/macros/%s.awdbg' % n}
                        for n, h in heads.items()}

    def get(self, name):
        return self.entries.get(str(name).lower())


def head(lane, start, saves=()):
    return dict(lane, start=start, saves=list(saves))


def save(name, frm):
    return {'kind': 'save', 'save': name, 'from': frm}


MAIN = {
    'quests/main/r0': head(HONEST, {'kind': 'map', 'map': 'seyda'}, ['s0']),
    'quests/main/r1': head(WAYPOINT, save('s0', 'quests/main/r0'), ['s1']),
    'quests/main/r1_on_foot': head(HONEST, save('s0', 'quests/main/r0'), ['s1']),
    'quests/main/r1_elsewhere': head(HONEST, {'kind': 'map', 'map': 'balmora'}, ['s1']),
    'quests/main/r2': head(WAYPOINT, save('s1', 'quests/main/r1'), ['s2']),
    'quests/main/r2_debug': head(SHORTCUT, save('s1', 'quests/main/r1'), ['s2']),
}
DATA = {'rungs': [{'rung': 0, 'entry': 'quests/main/r0'},
                  {'rung': 1, 'entry': 'quests/main/r1', 'variants': [{'entry': 'quests/main/r1_elsewhere', 'why': 'x'},
                                                                      {'entry': 'quests/main/r1_on_foot', 'why': 'y'}]},
                  {'rung': 2, 'entry': 'quests/main/r2'},
                  {'rung': 3, 'entry': 'quests/main/r3_planned', 'planned': {'start': 's2', 'keeps': 's3'}}]}


class LaneTests(unittest.TestCase):
    def test_the_lane_rule_is_the_starters(self):
        self.assertEqual(pc.lane_of({'header': HONEST}), 'honest')
        self.assertEqual(pc.lane_of({'header': {'kind': 'recorded'}}), 'honest')
        self.assertEqual(pc.lane_of({'header': dict(HONEST, shortcuts='waypoint')}), 'assisted')   # a shortcut declared
        for h in (WAYPOINT, SHORTCUT, {'kind': 'teleport-assisted'}, {}):
            self.assertEqual(pc.lane_of({'header': h}), 'assisted', h)
        self.assertEqual(pc.lane_of(None), 'assisted')
        self.assertEqual(pc.shortcuts(SHORTCUT), ['teleport', 'give-items'])


class MainTests(unittest.TestCase):
    def test_honest_as_far_as_it_goes(self):
        lib = FakeLib(MAIN)
        parts, stop = pc.main_parts(lib, 'honest', DATA)
        self.assertEqual([(p['at'], p['name'], p['role']) for p in parts],
                         [('rung 0', 'quests/main/r0', 'r'), ('rung 1', 'quests/main/r1_on_foot', 'v')])  # same start only
        self.assertEqual(stop, {'at': 'rung 2', 'why': 'has no honest segment yet'})
        self.assertEqual(pc.reach_text('honest', parts, stop), 'honest as far as rung 1; rung 2 has no honest segment yet')
        self.assertTrue(all(p['lane'] == 'honest' for p in parts))

    def test_assisted_as_the_games_chain_plays_it(self):
        lib = FakeLib(MAIN)
        parts, stop = pc.main_parts(lib, 'assisted', DATA)
        self.assertEqual([p['name'] for p in parts], ['quests/main/r0', 'quests/main/r1', 'quests/main/r2'])
        self.assertEqual(stop, {'at': 'rung 3', 'why': 'is not in the library yet'})
        self.assertEqual(pc.reach_text('assisted', parts, stop), 'assisted as far as rung 2; rung 3 is not in the library yet')
        # an entry that takes a shortcut plays its first played variant from the same start, as chain_steps picks it
        data = {'rungs': [DATA['rungs'][0], DATA['rungs'][1],
                          {'rung': 2, 'entry': 'quests/main/r2_debug', 'variants': [{'entry': 'quests/main/r2', 'why': 'z'}]}]}
        parts, stop = pc.main_parts(lib, 'assisted', data)
        self.assertEqual(([p['name'] for p in parts][-1], stop), ('quests/main/r2', None))
        self.assertEqual(pc.reach_text('assisted', parts, stop), 'all of it: 3 parts, to rung 2')

    def test_a_bridge_belongs_to_its_rung(self):
        heads = dict(MAIN, **{'quests/main/on_to_s1': head(WAYPOINT, save('w', 'quests/main/r0'), ['s1'])})
        data = {'rungs': [dict(DATA['rungs'][0], bridge={'entry': 'quests/main/on_to_s1', 'why': 'b'}), DATA['rungs'][1]]}
        parts, stop = pc.main_parts(FakeLib(heads), 'honest', data)
        self.assertEqual(parts, [])
        self.assertEqual(stop['at'], 'rung 0')
        self.assertIn('the way on to the next rung\'s save, quests/main/on_to_s1, is assisted', stop['why'])
        self.assertTrue(pc.reach_text('honest', parts, stop).startswith('rung 0 has no honest segment yet'))
        parts, _ = pc.main_parts(FakeLib(heads), 'assisted', data)
        self.assertEqual([(p['name'], p['role']) for p in parts][:2], [('quests/main/r0', 'r'), ('quests/main/on_to_s1', 'b')])
        gone = {'rungs': [dict(DATA['rungs'][0], bridge={'entry': 'quests/main/not_there', 'why': 'b'})]}
        self.assertIn('not_there', pc.main_parts(FakeLib(heads), 'assisted', gone)[1]['why'])

    def test_a_chain_list_that_does_not_read(self):
        parts, stop = pc.main_parts(FakeLib(MAIN), 'assisted', {'_error': 'no'})
        self.assertEqual((parts, stop['at']), ([], 'rung 0'))


class TribunalTests(unittest.TestCase):
    CHART = ({'title': 'First', 'order': '1 of 3', 'rungs': ('quests/tribunal/t1', 'quests/tribunal/t2'),
              'levelling': ('quests/tribunal/l1',)},
             {'title': 'Second', 'order': '2 of 3', 'rungs': ()},
             {'title': 'Third', 'order': '3 of 3', 'rungs': ('quests/tribunal/t9',)})
    HEADS = dict(MAIN, **{'quests/tribunal/t1': head(WAYPOINT, save('s1', 'quests/main/r1'), ['a']),
                          'quests/tribunal/t2': head(WAYPOINT, save('a', 'quests/tribunal/t1'), ['b']),
                          'quests/tribunal/l1': head(HONEST, save('b', 'quests/tribunal/t2'), ['c'])})

    def test_the_main_quests_lead_in_then_the_rows(self):
        parts, stop = pc.tribunal_parts(FakeLib(self.HEADS), 'assisted', DATA, self.CHART)
        self.assertEqual([(p['at'], p['name']) for p in parts],
                         [('main quest rung 0', 'quests/main/r0'), ('main quest rung 1', 'quests/main/r1'),
                          ('First (1 of 3), part 1 of 3', 'quests/tribunal/t1'), ('First (1 of 3), part 2 of 3', 'quests/tribunal/t2'),
                          ('First (1 of 3), part 3 of 3', 'quests/tribunal/l1')])
        self.assertEqual(pc.reach_text('assisted', parts, stop),
                         'assisted as far as First (1 of 3), part 3 of 3; Second (2 of 3) has no segment yet')

    def test_honest_stops_on_the_way(self):
        parts, stop = pc.tribunal_parts(FakeLib(self.HEADS), 'honest', DATA, self.CHART)
        self.assertEqual([p['name'] for p in parts], ['quests/main/r0', 'quests/main/r1_on_foot'])
        self.assertEqual(stop, {'at': 'First (1 of 3), part 1 of 3', 'why': 'has no honest segment yet'})
        # the lead-in the Tribunal needs is past where the honest main quest stops
        heads = dict(self.HEADS, **{'quests/tribunal/t1': head(HONEST, save('s2', 'quests/main/r2'), ['a'])})
        parts, stop = pc.tribunal_parts(FakeLib(heads), 'honest', DATA, self.CHART)
        self.assertEqual(stop['at'], 'main quest rung 2')
        self.assertIn('on the way to the save the Tribunal starts from', stop['why'])

    def test_a_part_that_does_not_follow_the_one_before(self):
        heads = dict(self.HEADS, **{'quests/tribunal/t2': head(WAYPOINT, save('a', 'quests/tribunal/elsewhere'), ['b'])})
        parts, stop = pc.tribunal_parts(FakeLib(heads), 'assisted', DATA, self.CHART)
        self.assertEqual(parts[-1]['name'], 'quests/tribunal/t1')
        self.assertEqual(stop['why'], 'starts from quests/tribunal/elsewhere, not from the save of the part before it (quests/tribunal/t1)')


class HistoryTests(unittest.TestCase):
    PARTS = [{'at': 'rung 0', 'name': 'a'}, {'at': 'rung 1', 'name': 'b'}, {'at': 'rung 2', 'name': 'c'}]

    def row(self, entry, result, took=None, version='v9.9.9', date='2026-12-25', time='10:00'):
        return {'entry': entry, 'result': result, 'took': took, 'version': version, 'build': 'b-' + version, 'date': date, 'time': time}

    def test_how_far_the_last_tries_got(self):
        tries = pc.last_tries([self.row('a', 'PASS', 60), self.row('b', 'PASS', 120, 'v9.9.8'), self.row('B', 'FAILED', 30, 'v9.9.9')])
        h = pc.history(self.PARTS, tries)
        self.assertEqual((h['passed'], h['of'], h['at'], h['result'], h['build'], h['minutes'], h['known']),
                         (1, 3, 'rung 1', 'FAILED', 'b-v9.9.9', None, 2))           # c has no try: the length is not known
        self.assertEqual(h['text'], 'Last tries: 1 of 3 parts passed in a row; then rung 1 (b) FAILED on v9.9.9 (build b-v9.9.9, 2026-12-25)')

    def test_every_part_passed_and_its_length(self):
        tries = pc.last_tries([self.row('a', 'PASS', 60, date='2026-12-20'), self.row('b', 'PASS', 120, 'v9.9.8', '2026-12-24'),
                               self.row('c', 'PASS', 90, date='2026-12-21')])
        h = pc.history(self.PARTS, tries)
        self.assertEqual((h['passed'], h['minutes'], h['version']), (3, 4.5, 'v9.9.8'))   # the newest try names the build
        self.assertTrue(h['text'].startswith('Last tries: every part passed (3 of 3), the newest on v9.9.8'))

    def test_no_try_from_the_first(self):
        h = pc.history(self.PARTS, pc.last_tries([]))
        self.assertEqual((h['passed'], h['result'], h['text']), (0, 'none', 'Last tries: none passed from the first; then rung 0 (a) has no try yet'))
        self.assertEqual(pc.history([], {})['text'], '')


@unittest.skipUnless((ROOT / 'tests' / 'macros' / 'main-chain.json').is_file(), 'the library has no main quest chain')
class LibraryTests(unittest.TestCase):
    """The rows and the one-session script on the macro library itself."""

    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library(ROOT)
        cls.rows = {(r['quest'], r['lane']): r for r in pc.rows(cls.lib)}

    def test_six_rows(self):
        self.assertEqual(list(self.rows), [(q, lane) for q, _ in pc.QUESTS for lane in pc.LANES])
        for (quest, lane), r in self.rows.items():
            self.assertEqual((r['id'], r['group'], r['lane']), ('e2e.%s.%s' % (quest, lane), 'End to end', lane))
            self.assertTrue(all(p['lane'] == 'honest' for p in r['parts']) or lane == 'assisted', r['id'])
            self.assertEqual(r['playable'], bool(r['parts']), r['id'])
            self.assertEqual(len(r['parts']), r['last']['of'])
            if lane == 'honest' and r['stop'] and r['parts']:
                self.assertRegex(r['reach'], r'^honest as far as .+; .+ has no honest segment yet')
        self.assertFalse(self.rows[('bloodmoon', 'assisted')]['playable'])

    def test_the_assisted_main_quest_is_the_games_chain(self):
        self.assertEqual([p['name'] for p in self.rows[('main', 'assisted')]['parts']],
                         [name for _, name, _ in ml.chain_steps(self.lib)])

    def test_the_tribunal_follows_on(self):
        parts = self.rows[('tribunal', 'assisted')]['parts']
        own = [p for p in parts if not p['at'].startswith('main quest ')]
        if not own:
            self.skipTest('the assisted Tribunal run reaches no Tribunal rung')
        lead = parts[:len(parts) - len(own)]
        names = [p['name'] for p in lead + own]
        for before, p in zip(names[len(lead) - 1:], names[len(lead):]):
            self.assertEqual(self.lib.get(p)['header']['start']['from'].lower(), before.lower(), p)

    def test_the_session_script(self):
        text, start = pc.session_text(self.lib, 'main', 'assisted')
        parts = self.rows[('main', 'assisted')]['parts']
        lines = text.split('\n')
        self.assertEqual([ln.split()[1] for ln in lines if ln.startswith('script ')], [p['name'] for p in parts])
        files = [ln.split()[1] for ln in lines if ln.startswith('awdbg ')]
        self.assertEqual(len(files), len(set(f.lower() for f in files)))           # each file once
        self.assertTrue(set(p['name'] for p in parts) <= set(files))
        self.assertEqual(start, self.lib.get(parts[0]['name'])['header']['start']['map'])
        self.assertTrue(text.endswith('\n'))
        budgets = re.findall(r'^script (\S+) timeout (\d+)$', text, re.M)
        self.assertEqual([int(b) for _, b in budgets], [self.lib.get(n)['header']['budget'] for n, _ in budgets])

    def test_a_row_with_nothing_to_play_has_no_script(self):
        with self.assertRaises(ml.MacroError) as no:
            pc.session_text(self.lib, 'bloodmoon', 'honest')
        self.assertIn('nothing to play', str(no.exception))
        with self.assertRaises(ml.MacroError):
            pc.row_of(self.lib, 'morrowind', 'honest')


if __name__ == '__main__':
    unittest.main()
