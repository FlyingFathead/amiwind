# SPDX-License-Identifier: GPL-3.0-only
"""Save ancestry (SAVE-ANCESTRY-75; tools/save_ancestry.py, tests/macros/README.md "Save ancestry").

Run folders made here as tools/engine_smoke.py --saves-out leaves them (logs/console.log with the step executor's own
lines, SESSION-REPORT.json, saves/): a played run from a new game is uninterrupted, and so is a played run from its
saves; a teleport, a given item, god mode or a gym visit in any ancestor makes every later save interrupted, with that
rung named, even when the later rung itself was played; a start save without its record, a record that names a start
record that is gone, or a start save changed after its record was written is "ancestry unknown", never uninterrupted;
a map start is no new game; a failed run is no pass; a gym item id in a kept save is a witness too. The chart keeps the
two counts apart. The chain still reads when the run folders are moved together.
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import save_ancestry as sa   # noqa: E402

SAVE = b'AWS4' + bytes(60)


def console(entry, steps, extra=(), state='completed'):
    """The console lines of a dbgscript run of ENTRY with STEPS (all completed) as engine/aga/src/aw_exec.c and
    aw_script.c print them."""
    n = len(steps)
    lines = ['dbgscript %s.awdbg started: %d steps from AWCTL:awdbg/%s.awdbg' % (entry, n, entry),
             'batch dbgs1-1 accepted: %d steps, on error stop, timeout 3600.000 s, hang 120.000 s' % n]
    for k, text in enumerate(steps, 1):
        lines.append('batch dbgs1-1 step %d/%d completed in 0.000 s: %s at %s.awdbg:%d' % (k, n, text, entry, k + 10))
    lines += list(extra)
    if state == 'completed':
        lines.append('dbgscript %s.awdbg done: completed (%d of %d steps ended, 0 not completed) in 2.500 s'
                     % (entry, n, n))
    else:
        lines.append('dbgscript %s.awdbg done: failed (%d of %d steps ended, 1 not completed) in 2.500 s'
                     % (entry, n - 1, n))
    return lines


class Runs:
    def __init__(self, root):
        self.root = Path(root)

    def run(self, name, entry, steps, extra=(), state='completed', save=SAVE):
        run = self.root / name
        (run / 'logs').mkdir(parents=True)
        (run / 'logs' / 'console.log').write_text('\n'.join(console(entry, steps, extra, state)) + '\n',
                                                  encoding='utf-8')
        (run / 'SESSION-REPORT.json').write_text(json.dumps({'image': '/vol/builds/v0076-dev3-run7/image'}),
                                                 encoding='utf-8')
        (run / 'saves' / 'p0000abcd').mkdir(parents=True)
        (run / 'saves' / 'p0000abcd' / 'm00a.aws').write_bytes(save + name.encode())
        return run


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = fn(*a, **k)
    return code, out.getvalue()


NEW_GAME = ['dbg completegamerestart skipintro', 'echo ladder start: a new game']
NEW_GAME_LINE = ['dbg completegamerestart: new game started (intro skipped)']
PLAYED = ['dbg interact id 363698 walk', 'dbg goto route 10 20 30 40 50 60', 'dbg quicksave']


class SaveAncestryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='aw-ancestry-'))
        self.runs = Runs(self.tmp / 'runs')
        self.repo = self.tmp / 'repo'
        (self.repo / 'tests' / 'macros' / 'regression').mkdir(parents=True)
        (self.repo / 'tests' / 'macros' / 'regression' / 'anc_map.awdbg').write_text(
            '#% macro 1\n#% start: map seyda\necho hello\n', encoding='utf-8')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, run, entry, **k):
        return sa.write(run, entry, repo=self.repo, commit='5d9f9a2561', **k)

    def chain_of(self, *specs):
        """Runs one after another, each from the saves of the one before (the first from a new game)."""
        prev, out = None, []
        for i, (entry, steps) in enumerate(specs):
            extra = NEW_GAME_LINE if prev is None else ()
            run = self.runs.run('r%d' % i, entry, (NEW_GAME if prev is None else []) + steps, extra)
            self.write(run, entry, start_saves=prev)
            prev = run / 'saves'
            out.append(run)
        return out

    def test_played_from_a_new_game_is_uninterrupted(self):
        r0, r1 = self.chain_of(('quests/main/a', PLAYED), ('quests/main/b', PLAYED))
        rec0 = json.loads((r0 / 'saves' / sa.RECORD).read_text(encoding='utf-8'))
        self.assertEqual(rec0['schema'], sa.SCHEMA)
        self.assertEqual(rec0['start']['kind'], 'new-game')
        self.assertIs(rec0['uninterrupted'], True)
        self.assertEqual(rec0['result'], 'PASS')
        self.assertEqual(rec0['run']['build'], 'v0076-dev3-run7')
        self.assertEqual([s['path'] for s in rec0['saves']], ['p0000abcd/m00a.aws'])
        self.assertEqual(len(rec0['saves'][0]['sha256']), 64)
        code, lines = sa.check(r1 / 'saves')
        self.assertEqual(code, 0, lines)
        self.assertIn('ANCESTRY RESULT UNINTERRUPTED', lines[0])
        self.assertIn('quests/main/a > quests/main/b', lines[0])

    def test_a_shortcut_in_an_ancestor_interrupts_every_later_save(self):
        for step, kind in (('dbg tp seyda', 'teleport'), ('dbg additem gold_001 500', 'give-items'),
                           ('dbg god', 'god'), ('dbg gym', 'gym')):
            with self.subTest(step=step):
                shutil.rmtree(self.runs.root, ignore_errors=True)
                r0, r1, r2 = self.chain_of(('quests/main/a', PLAYED), ('quests/main/b', PLAYED[:1] + [step]),
                                           ('quests/main/c', PLAYED))
                rec2 = json.loads((r2 / 'saves' / sa.RECORD).read_text(encoding='utf-8'))
                self.assertIs(rec2['uninterrupted'], False)
                self.assertEqual(sa.own_problems(rec2), [])     # the last rung itself was played
                code, lines = sa.check(r2 / 'saves')
                self.assertEqual(code, 1, lines)
                self.assertIn('interrupted at quests/main/b', lines[0])
                self.assertIn(kind, lines[0])
                passed, longest, names = sa.chart([r0 / 'saves', r1 / 'saves', r2 / 'saves'])
                self.assertEqual((passed, longest, names), (2, 1, ['quests/main/a']))

    def test_the_oldest_broken_rung_is_named_first(self):
        r = self.chain_of(('quests/main/a', PLAYED), ('quests/main/b', ['dbg tp seyda']),
                          ('quests/main/c', ['dbg noclip']))
        code, lines = sa.check(r[-1] / 'saves')
        self.assertEqual(code, 1)
        self.assertLess(lines[0].index('quests/main/b'), lines[0].index('quests/main/c'))

    def test_a_start_without_a_record_is_unknown(self):
        bare = self.runs.run('bare', 'quests/main/a', PLAYED)
        run = self.runs.run('next', 'quests/main/b', PLAYED)
        rec = self.write(run, 'quests/main/b', start_saves=bare / 'saves')
        self.assertIsNone(rec['uninterrupted'])
        self.assertIn('ancestry unknown', rec['why'])
        self.assertEqual(sa.check(run / 'saves')[0], 2)
        self.assertEqual(sa.chart([run / 'saves'])[1], 0)

    def test_a_start_save_changed_after_its_record_is_unknown(self):
        r0, r1 = self.chain_of(('quests/main/a', PLAYED), ('quests/main/b', PLAYED))
        (r0 / 'saves' / 'p0000abcd' / 'm00a.aws').write_bytes(SAVE + b'other')
        run = self.runs.run('r9', 'quests/main/c', PLAYED)
        rec = self.write(run, 'quests/main/c', start_saves=r0 / 'saves')
        self.assertIsNone(rec['uninterrupted'])
        self.assertIn('changed after its record', rec['why'])

    def test_a_changed_or_missing_start_record_breaks_the_chain(self):
        r0, r1 = self.chain_of(('quests/main/a', PLAYED), ('quests/main/b', PLAYED))
        rec_path = r0 / 'saves' / sa.RECORD
        doc = json.loads(rec_path.read_text(encoding='utf-8'))
        doc['verdict'] = 'edited by hand'
        rec_path.write_text(json.dumps(doc), encoding='utf-8')
        code, lines = sa.check(r1 / 'saves')
        self.assertEqual(code, 2, lines)
        self.assertIn('changed after this record', lines[0])
        rec_path.unlink()
        code, lines = sa.check(r1 / 'saves')
        self.assertEqual(code, 2, lines)
        self.assertIn('is missing', lines[0])

    def test_a_map_start_is_no_new_game(self):
        run = self.runs.run('m', 'regression/anc_map', PLAYED)
        rec = self.write(run, 'regression/anc_map')
        self.assertEqual(rec['start']['kind'], 'map')
        self.assertIs(rec['uninterrupted'], False)
        self.assertEqual(sa.check(run / 'saves')[0], 1)
        self.assertEqual(rec['run']['macro'], 'tests/macros/regression/anc_map.awdbg')

    def test_a_failed_or_intervened_run_is_no_played_pass(self):
        run = self.runs.run('f', 'quests/main/a', NEW_GAME + PLAYED, NEW_GAME_LINE, state='failed')
        rec = self.write(run, 'quests/main/a')
        self.assertEqual(rec['result'], 'FAIL')
        self.assertIs(rec['uninterrupted'], False)
        run = self.runs.run('i', 'quests/main/a', NEW_GAME + PLAYED, NEW_GAME_LINE)
        rec = self.write(run, 'quests/main/a', ladder='QUEST RESULT INTERVENED (not a played pass): stage road evidence '
                                                     'step 2 by teleport (the approach teleported); the other evidence '
                                                     'steps 0 to 9 held; the road 9 legs, 8 without a teleport')
        self.assertEqual(rec['result'], 'INTERVENED')
        self.assertEqual(rec['kind']['class'], 'assisted')
        self.assertIs(rec['uninterrupted'], False)
        run = self.runs.run('p', 'quests/main/a', NEW_GAME + PLAYED, NEW_GAME_LINE)
        rec = self.write(run, 'quests/main/a', ladder='QUEST RESULT PASS: evidence steps 0 to 9 held; the road 9 legs, '
                                                     '9 without a teleport')
        self.assertIs(rec['uninterrupted'], True)

    def test_a_gym_item_in_a_kept_save_is_a_witness(self):
        run = self.runs.run('g', 'quests/main/a', NEW_GAME + PLAYED, NEW_GAME_LINE,
                            save=SAVE + b'\x00aw_gym_iron_dagger\x00')
        rec = self.write(run, 'quests/main/a')
        self.assertEqual(rec['gym']['items'], ['aw_gym_iron_dagger'])
        self.assertIs(rec['uninterrupted'], False)
        code, out = quiet(sa.main, ['inspect', str(run / 'saves' / 'p0000abcd' / 'm00a.aws')])
        self.assertEqual(code, 1)
        self.assertIn('aw_gym_iron_dagger', out)

    def test_gym_listing_words_are_no_visit(self):
        run = self.runs.run('gl', 'quests/main/a', NEW_GAME + PLAYED + ['dbg gym status', 'dbg gym kits'],
                            NEW_GAME_LINE)
        self.assertIs(self.write(run, 'quests/main/a')['uninterrupted'], True)

    def test_the_chain_reads_after_the_runs_are_moved_together(self):
        self.chain_of(('quests/main/a', PLAYED), ('quests/main/b', PLAYED), ('quests/main/c', PLAYED))
        moved = self.tmp / 'moved'
        shutil.copytree(self.runs.root, moved)
        shutil.rmtree(self.runs.root)
        code, lines = sa.check(moved / 'r2' / 'saves')
        self.assertEqual(code, 0, lines)
        self.assertEqual(sa.chart([moved / n / 'saves' for n in ('r0', 'r1', 'r2')])[1], 3)

    def test_the_command_line(self):
        r0, = self.chain_of(('quests/main/a', PLAYED))
        run = self.runs.run('cli', 'quests/main/b', PLAYED)
        code, out = quiet(sa.main, ['write', str(run), '--entry', 'quests/main/b', '--start-saves', str(r0 / 'saves'),
                                    '--repo', str(self.repo)])
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith('ANCESTRY UNINTERRUPTED'), out)
        code, out = quiet(sa.main, ['check', str(run / 'saves' / sa.RECORD)])
        self.assertEqual(code, 0, out)
        code, out = quiet(sa.main, ['chart', str(r0 / 'saves'), str(run / 'saves')])
        self.assertIn('2 of 2 runs passed in play', out)
        self.assertIn('chain from a new game: 2 runs', out)
        nosaves = self.tmp / 'nosaves'
        (nosaves / 'logs').mkdir(parents=True)
        code, out = quiet(sa.main, ['write', str(nosaves), '--entry', 'quests/main/b'])
        self.assertEqual(code, 2)
        self.assertIn('kept no saves', out)

    def test_listed_for_the_release(self):
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        self.assertIn('tools/save_ancestry.py', files)
        self.assertIn('tests/test_save_ancestry.py', files)


if __name__ == '__main__':
    unittest.main()
