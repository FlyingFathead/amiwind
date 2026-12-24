# SPDX-License-Identifier: GPL-3.0-only
"""The batch of the macro library (tools/macro_library.py batch; tests/macros/README.md "Trying a batch"): one batch
tries every entry with no try in the tries ledger, each by the runner its plan names, an entry that starts from a save
after the entry that keeps it, and the tries' run times (took) give the batch its time.

The library here is a folder of its own, its entries made up: a chain of three rungs that start from each other's
saves (the first tried before, so it is put in for its saves), a fourth rung beside the third, an entry that calls an
in-play helper, a macro with arguments, a stack, a journey, a look book page, an entry whose start save comes from no
entry and a session entry that starts from a save. Run folders are made the way tools/engine_smoke.py leaves them.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import macro_library as ml  # noqa: E402

BUILD = '2026_12_15_v0.0.74-dev5_full-v0.0.74-dev5_de10711'


def head(**rows):
    base = {'what': 'A test entry of the macro batch, nothing more', 'feature': 'tooling', 'register': 'none',
            'kind': 'full-gameplay', 'level': 'A', 'shortcuts': 'none', 'start': 'map seyda', 'place': 'anywhere',
            'expect': 'in-play', 'budget': '60', 'last_pass': 'unrecorded'}
    base.update(rows)
    return ['#% macro 1'] + ['#%% %s: %s' % (k.replace('_', '-'), v) for k, v in base.items() if v is not None] + \
        ['#% end']


def tried(entry, took=None, date='2026-12-20', time='10:00', version='v0.0.75-dev7'):
    row = {'entry': entry, 'result': 'PASS', 'version': version, 'date': date, 'time': time}
    if took is not None:
        row['took'] = took
    return row


class Lab:
    def __init__(self, case):
        self.dir = Path(tempfile.mkdtemp(prefix='macro-batch-'))
        case.addCleanup(shutil.rmtree, self.dir, True)
        self.base = self.dir / 'macros'
        add = self.add
        add('quests/t/rung1.awdbg', head(saves='r1', budget='600') + ['echo rung one'])
        add('quests/t/rung2.awdbg', head(start='save r1 from quests/t/rung1', saves='r2', budget='900') +
            ['echo rung two'])
        add('quests/t/rung3.awdbg', head(start='save r2 from quests/t/rung2', budget='300') + ['echo rung three'])
        add('quests/t/beside3.awdbg', head(start='save r2 from quests/t/rung2', budget='120') + ['echo beside'])
        add('mechanics/t/alone.awdbg', head(budget='200') + ['call mechanics/t/helper', 'call mechanics/t/keeper'])
        add('mechanics/t/keeper.awdbg', head(start='in-play', saves='k1', budget='30') + ['echo keeps k1'])
        add('mechanics/t/after_keeper.awdbg', head(start='save k1 from mechanics/t/keeper', budget='40') +
            ['echo after the keeper'])
        add('mechanics/t/helper.awdbg', head(start='in-play') + ['echo helping'])
        add('mechanics/t/free.awdbg', head(start='in-play', budget='90') + ['echo on its own'])
        add('mechanics/t/with_args.awdbg', head(start='in-play', args='WHO') + ['echo $1'])
        add('smoke/t/both.stack', head() + ['run mechanics/t/alone', 'run routes/t/walk'])
        add('routes/t/walk.session', head(file='tests/sessions/journey_tarhiel.txt', budget='300') + [])
        add('mechanics/t/page.session', head(file='tests/lookbook/held_light_in_hand.txt', page='HELD-LIGHT-IN-HAND',
                                         budget='360'))
        add('quests/t/orphan.awdbg', head(start='save r9 from quests/t/missing') + ['echo orphan'])
        add('mechanics/t/session_from_save.session', head(start='save r1 from quests/t/rung1') + ['cmd echo x'])

    def add(self, rel, lines):
        p = self.base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')

    def lib(self):
        return ml.Library(ROOT, library=self.base)


def names(chain):
    return [x['name'] for x in chain]


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.lab = Lab(self)
        self.lib = self.lab.lib()

    def batch(self, *names_, rows=(), lanes=4):
        return ml.batch(self.lib, list(names_) or None, not names_, rows=list(rows), lanes=lanes)

    def test_every_untried_entry_that_runs_alone_is_in_the_batch_by_its_runner(self):
        b = self.batch(rows=[tried('quests/t/rung1')])
        runs = {x['name']: x['runner'] for c in b['chains'] for x in c}
        self.assertEqual(runs, {'quests/t/rung1': 'session', 'quests/t/rung2': 'session', 'quests/t/rung3': 'session',
                                'quests/t/beside3': 'session', 'mechanics/t/alone': 'session',
                                'mechanics/t/free': 'session', 'routes/t/walk': 'journey',
                                'mechanics/t/page': 'lookbook', 'mechanics/t/keeper': 'session',
                                'mechanics/t/after_keeper': 'session'})
        self.assertEqual((b['entries'], b['untried'], b['runs']), (15, 14, 10))

    def test_an_untried_source_put_in_for_its_saves_is_run_and_not_left(self):
        b = self.batch(rows=[tried('quests/t/rung1')])
        chain = next(c for c in b['chains'] if c[0]['name'] == 'mechanics/t/keeper')
        self.assertEqual(names(chain), ['mechanics/t/keeper', 'mechanics/t/after_keeper'])
        self.assertEqual((chain[0]['for'], chain[0]['tried']), ('its saves', False))
        self.assertNotIn('mechanics/t/keeper', [x['name'] for x in b['left']])

    def test_a_save_start_runs_after_the_entry_that_keeps_it_and_a_tried_source_is_put_in_for_its_saves(self):
        b = self.batch(rows=[tried('quests/t/rung1')])
        chain = next(c for c in b['chains'] if c[0]['name'] == 'quests/t/rung1')
        self.assertEqual(names(chain), ['quests/t/rung1', 'quests/t/rung2', 'quests/t/beside3', 'quests/t/rung3'])
        first, second = chain[0], chain[1]
        self.assertEqual((first['for'], first['tried'], first['saves_out']), ('its saves', True, True))
        self.assertEqual((second['saves_in_from'], second['save'], second['for']),
                         ('quests/t/rung1', 'r1', 'its own try'))
        self.assertEqual(chain[3]['saves_in_from'], 'quests/t/rung2')
        self.assertFalse(chain[3]['saves_out'])

    def test_the_entries_not_run_alone_are_left_with_their_kind(self):
        b = self.batch(rows=[tried('quests/t/rung1')])
        left = {x['name']: x['kind'] for x in b['left']}
        self.assertEqual(left, {'mechanics/t/helper': 'called', 'mechanics/t/with_args': 'macro',
                                'smoke/t/both': 'stack', 'quests/t/orphan': 'save',
                                'mechanics/t/session_from_save': 'runner'})
        helper = next(x for x in b['left'] if x['name'] == 'mechanics/t/helper')
        self.assertIn('called by 1 entry (mechanics/t/alone)', helper['why'])
        self.assertTrue(all(x['why'] for x in b['left']))

    def test_a_named_stack_is_its_entries_and_a_named_helper_runs(self):
        b = self.batch('smoke/t/both', 'mechanics/t/helper')
        self.assertEqual(sorted(x['name'] for c in b['chains'] for x in c),
                         ['mechanics/t/alone', 'mechanics/t/helper', 'routes/t/walk'])
        self.assertEqual(b['left'], [])

    def test_a_named_rung_brings_its_whole_line_of_saves(self):
        b = self.batch('quests/t/rung3')
        self.assertEqual([names(c) for c in b['chains']], [['quests/t/rung1', 'quests/t/rung2', 'quests/t/rung3']])
        self.assertEqual([x['for'] for x in b['chains'][0]], ['its saves', 'its saves', 'its own try'])

    def test_an_unknown_name_is_left(self):
        b = self.batch('quests/t/nothing')
        self.assertEqual(b['left'], [{'name': 'quests/t/nothing', 'kind': 'unknown',
                                      'why': 'no library entry of that name'}])

    def test_the_time_is_the_budget_when_the_ledger_has_no_run_time_and_says_so(self):
        b = self.batch(rows=[tried('quests/t/rung1')], lanes=1)
        est = b['estimate']
        self.assertEqual((est['measured'], est['budget_only'], est['lanes']), (0, 10, 1))
        self.assertEqual(est['budget_s'], 600 + 900 + 300 + 120 + 200 + 90 + 300 + 360 + 30 + 40)
        self.assertEqual(est['wall_s'], est['budget_s'])
        text = ml.estimate_text(est)
        self.assertIn('at most', text)
        self.assertIn('not a measured time', text)
        self.assertIn('no run time in the ledger', text)

    def test_the_time_comes_from_the_ledgers_run_times_where_it_has_them(self):
        rows = [tried('quests/t/rung1', took=200.0), tried('mechanics/t/free', took=50.0, version='v0.0.74'),
                tried('mechanics/t/free', took=70.0, version='v0.0.74', time='11:00'),
                tried('mechanics/t/free', took=90.0, version='v0.0.74', time='12:00')]
        b = ml.batch(self.lib, ['mechanics/t/free', 'quests/t/rung1'], rows=rows, lanes=2)
        est = b['estimate']
        self.assertEqual((est['measured'], est['budget_only'], est['measured_s']), (2, 0, 270.0))
        self.assertEqual(est['wall_s'], 200.0)
        self.assertIn('about 3 min 20 s, from the run times the tries ledger recorded', ml.estimate_text(est))

    def test_the_chains_go_longest_first_and_the_lanes_share_them(self):
        b = self.batch(rows=[tried('quests/t/rung1')], lanes=2)
        weights = [sum(x['budget'] for x in c) for c in b['chains']]
        self.assertEqual(weights, sorted(weights, reverse=True))
        self.assertEqual(b['estimate']['wall_s'], 1920.0)   # the rung chain alone; the rest fit beside it

    def test_the_command_on_the_trees_library_accounts_for_every_untried_entry(self):
        """Every entry with no try is in a chain or left with its reason; the others in a chain are there for saves."""
        p = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'macro_library.py'), 'batch', '--untried',
                            '--json'], cwd=str(ROOT), capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        b = json.loads(p.stdout)
        self.assertEqual(b['format'], 'macro-batch 1')
        items = [x for c in b['chains'] for x in c]
        untried_in = [x for x in items if not x['tried']]
        self.assertEqual(len(untried_in) + len(b['left']), b['untried'])
        self.assertFalse({x['name'] for x in items} & {x['name'] for x in b['left']}, 'an entry run and left')
        self.assertTrue(all(x['for'] == 'its saves' for x in items if x['tried']))
        self.assertEqual(len({x['name'] for x in items}), len(items), 'an entry twice in the batch')
        self.assertTrue(all(x['runner'] in ('session', 'journey', 'lookbook') for x in items))
        self.assertEqual(b['runs'], len(items))

    def test_the_command_refuses_no_selection_and_both(self):
        for args in (['batch'], ['batch', 'quests/t/rung1', '--untried'], ['batch', '--untried', '--lanes', '0']):
            p = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'macro_library.py')] + args, cwd=str(ROOT),
                               capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0, args)
            self.assertIn('batch NAME [NAME ...] | batch --untried', p.stdout + p.stderr, args)

    def test_the_text_lists_chains_left_and_time(self):
        lines = ml.batch_text(self.batch(rows=[tried('quests/t/rung1')]))
        self.assertTrue(lines[0].startswith('BATCH 10 runs in '))
        self.assertIn('  1. quests/t/rung1, session, start seyda, keeps its saves, budget 600 s (put in for its saves, '
                      'tried before)', lines)
        self.assertIn('LEFT 1, called in play by other entries: each runs inside the entries that call it', lines)
        self.assertTrue(lines[-1].startswith('TIME 10 runs on 4 lanes: at most '))


class TookTests(unittest.TestCase):
    """A try keeps the seconds its run took (SESSION-REPORT.json host_s_whole); the batch's time is read from it."""

    NAME = 'mechanics/t/timed'

    def setUp(self):
        self.lab = Lab(self)
        self.lab.add(self.NAME + '.session', head(start='map seyda') + ['cmd echo timed'])

    def run_folder(self, folder, report):
        r = self.lab.dir / 'runs' / folder
        (r / 'logs').mkdir(parents=True)
        (r / 'shots').mkdir()
        (r / 'script.txt').write_text('# tests/macros/%s.session run by name (generated by tools/macro_library.py '
                                      'session; do not edit: regenerate)\n' % self.NAME, encoding='utf-8')
        (r / 'logs' / 'console.log').write_text('batch b1 step 1/1 completed in 0.000 s: echo timed\n',
                                                encoding='utf-8')
        (r / 'logs' / 'steps.log').write_text('12:23:18 smoke RESULT PASS script, 76 s\n', encoding='utf-8')
        (r / 'SESSION-REPORT.json').write_text(json.dumps(dict({'image': 'build/%s/image' % BUILD, 'stamp_end':
                                                                '2026-12-15 14:23 +0200 / 2026-12-15 12:23 UTC'},
                                                               **report)), encoding='utf-8')
        return r

    def test_a_try_keeps_its_run_time(self):
        run = self.run_folder('timed_run', {'host_s_whole': 151.27, 'host_s_emulator': 120.0})
        ml.record_try(self.lab.lib(), self.NAME, run, 'v0.0.74-dev5', 'de10711')
        rows, bad = ml.ledger(self.lab.lib())
        self.assertEqual(bad, [])
        self.assertEqual(rows[0]['took'], 151.3)
        self.assertEqual(ml.took_of(rows), {self.NAME: 151.3})

    def test_a_run_whose_report_does_not_say_it_keeps_no_run_time(self):
        run = self.run_folder('untimed_run', {})
        ml.record_try(self.lab.lib(), self.NAME, run, 'v0.0.74-dev5', 'de10711')
        rows, bad = ml.ledger(self.lab.lib())
        self.assertEqual(bad, [])
        self.assertNotIn('took', rows[0])

    def test_a_typed_run_time_is_refused_by_the_seal_and_a_bad_one_by_the_schema(self):
        run = self.run_folder('timed_run', {'host_s_whole': 151.27})
        ml.record_try(self.lab.lib(), self.NAME, run, 'v0.0.74-dev5', 'de10711')
        path = self.lab.base / 'tries.json'
        doc = json.loads(path.read_text(encoding='utf-8'))
        doc['tries'][0]['took'] = 12.0
        path.write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8')
        self.assertTrue(ml.ledger(self.lab.lib())[1])
        doc['tries'][0]['took'] = -1
        doc['tries'][0]['seal'] = ml.seal_of(doc['tries'][0])
        path.write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8')
        self.assertTrue(any('took' in x for x in ml.ledger(self.lab.lib())[1]), ml.ledger(self.lab.lib())[1])

    def test_the_took_of_several_sessions_is_their_sum(self):
        self.assertEqual(ml.took_value([{'host_s_whole': 100.04}, {'host_s_whole': 50.0}]), 150.0)
        self.assertIsNone(ml.took_value([{'host_s_whole': 100.0}, {}]))
        self.assertIsNone(ml.took_value([]))
        self.assertIsNone(ml.took_value([{'host_s_whole': True}]))


if __name__ == '__main__':
    unittest.main()
