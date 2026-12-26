# SPDX-License-Identifier: GPL-3.0-only
"""Save ancestry (SAVE-ANCESTRY-75; tools/save_ancestry.py, tests/macros/README.md "Save ancestry").

Run folders made here as tools/engine_smoke.py --saves-out leaves them (logs/console.log with the step executor's own
lines, SESSION-REPORT.json, saves/): a played run from a new game is uninterrupted, and so is a played run from its
saves; a teleport, a given item, god mode or a gym visit in any ancestor makes every later save interrupted, with that
rung named, even when the later rung itself was played; a start save without its record, a record that names a start
record that is gone, or a start save changed after its record was written is "ancestry unknown", never uninterrupted;
a map start is no new game; a failed run is no pass; a gym item id in a kept save is a witness too. The chart keeps the
two counts apart. The chain still reads when the run folders are moved together.

The second witness (SaveDebugMarkTests): saves the engine's own codec writes with the debug-use mark (clean, marked,
an older build's form, loaded from one) read by inspect, kept in the record by write, and a marked kept save makes
check interrupted at that rung though the run's own lines show no shortcut; a save without the mark is unknown, never
clean.
"""
import contextlib
import io
import json
import os
import re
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

    def test_the_other_name_and_the_menus_new_game_are_new_games(self):
        """DBG-NEWGAME-MAINMENU-ALIASES-77: dbg newgame is dbg completegamerestart; New game picked in the title menu
        with its own keys (dbg menu pick, its question answered) starts one too; a pick that started none, or a
        done line without the pick step, is no new game."""
        run = self.runs.run('n', 'regression/anc_map', ['dbg newgame skipintro'] + PLAYED, NEW_GAME_LINE)
        rec = self.write(run, 'regression/anc_map')
        self.assertEqual((rec['start']['kind'], rec['uninterrupted']), ('new-game', True))
        self.assertIn('dbg newgame skipintro', rec['start']['how'])
        picks = ['dbg backtomainmenu', 'dbg menu pick "New game"', 'dbg menu pick yes']
        done = ['menu pick: done: New game: the question "Start a new game?" (Cancel / New game)',
                'menu pick: done: yes: play has the keys (the new game starts)']
        run = self.runs.run('p', 'regression/anc_map', picks + PLAYED, done)
        rec = self.write(run, 'regression/anc_map')
        self.assertEqual((rec['start']['kind'], rec['uninterrupted']), ('new-game', True))
        self.assertIn("the menu's own keys (dbg menu pick yes)", rec['start']['how'])
        run = self.runs.run('q', 'regression/anc_map', picks[:2] + PLAYED, done[:1])
        self.assertEqual(self.write(run, 'regression/anc_map')['start']['kind'], 'map')
        run = self.runs.run('r', 'regression/anc_map', PLAYED, done)
        self.assertEqual(self.write(run, 'regression/anc_map')['start']['kind'], 'map')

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

    def test_an_unreadable_file_has_no_mark_and_is_never_clean(self):
        self.assertEqual(sa.debug_mark(self.tmp / 'none.aws')['state'], 'unreadable')
        p = self.tmp / 'short.aws'
        p.write_bytes(SAVE)
        self.assertEqual(sa.debug_mark(p)['state'], 'unreadable')
        code, out = quiet(sa.main, ['inspect', str(p)])
        self.assertEqual(code, 2, out)
        self.assertIn('debug-use mark UNREADABLE', out)

    def test_listed_for_the_release(self):
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        self.assertIn('tools/save_ancestry.py', files)
        self.assertIn('tests/test_save_ancestry.py', files)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class SaveDebugMarkTests(unittest.TestCase):
    """The second witness: saves written by the engine's own codec (tests/aga_debuguse_test.c write), each with the
    mark as the engine keeps it, read by the inspector and by write and check."""
    MARKS = {'clean': '8000', 'marked': '808a', 'older': 'none', 'unknown': 'c000', 'after-unknown': 'c001'}

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-debugmark-'))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def save(self, name):
        """The engine-written save NAME (MARKS), made once for the class."""
        files = {n: self.tmp / ('%s.aws' % n) for n in self.MARKS}
        if not all(p.is_file() for p in files.values()):
            sys.path.insert(0, str(ROOT / 'tests'))
            from test_aga_native_source import NativeSourceTests
            from test_debug_use_mark import SOURCES
            src = ROOT / 'engine' / 'aga' / 'src'
            NativeSourceTests.compile_run(self, 'aga_debuguse_test.c', [src / n for n in SOURCES],
                                          defines=['AW_INVENTORY_RULES_ONLY'],
                                          argument_sets=[['write', str(files[n]), m] for n, m in self.MARKS.items()])
        return files[name]

    def test_the_inspector_names_the_marks_bits(self):
        mark = sa.debug_mark(self.save('marked'))
        self.assertEqual(mark['state'], 'marked')
        self.assertEqual(mark['word'], '0x808a')
        self.assertEqual(mark['kinds'], ['teleport', 'god mode', 'world changed'])
        self.assertIs(mark['unknown_before'], False)
        code, out = quiet(sa.main, ['inspect', str(self.save('marked'))])
        self.assertEqual(code, 1, out)
        self.assertIn('debug-use mark MARKED 0x808a: teleport, god mode, world changed', out)
        self.assertIn('  teleport: dbg tp, tp id', out)
        self.assertIn('1 of 1 save carry the debug-use mark', out)
        clean = sa.debug_mark(self.save('clean'))
        self.assertEqual((clean['state'], clean['word'], clean['kinds']), ('clean', '0x8000', []))
        self.assertEqual(quiet(sa.main, ['inspect', str(self.save('clean'))])[0], 0)
        after = sa.debug_mark(self.save('after-unknown'))
        self.assertEqual((after['state'], after['kinds'], after['unknown_before']), ('marked', ['gym visit'], True))
        self.assertIn('before that unknown', after['why'])

    def test_a_save_without_the_mark_is_unknown_never_clean(self):
        for name in ('older', 'unknown'):
            with self.subTest(save=name):
                mark = sa.debug_mark(self.save(name))
                self.assertEqual(mark['state'], 'unknown', mark)
                code, out = quiet(sa.main, ['inspect', str(self.save(name))])
                self.assertEqual(code, 2, out)
                self.assertNotIn('CLEAN', out)
        # the older form is the clean save's bytes but the mark's two and the checksum's four
        a, b = self.save('older').read_bytes(), self.save('clean').read_bytes()
        self.assertEqual(len(a), len(b))
        self.assertTrue({i for i in range(len(a)) if a[i] != b[i]} <= {8, 9, 10, 11, 98, 99})

    def test_the_bit_table_is_the_engines(self):
        text = (ROOT / 'engine' / 'aga' / 'src' / 'aw_debuguse.c').read_text(encoding='utf-8')

        def array(name):
            body = re.search(r'%s\[16\]=\{(.*?)\};' % name, text, re.S).group(1)
            items, cur = [], None
            for tok in re.finditer(r'"((?:[^"\\]|\\.)*)"|(,)', body):
                if tok.group(2):
                    items.append(cur or '')
                    cur = None
                else:
                    cur = (cur or '') + tok.group(1)
            items.append(cur or '')
            return items
        names, families = array('names'), array('families')
        self.assertEqual(len(names), 16)
        self.assertEqual(len(families), 16)
        self.assertEqual([n for n, _ in sa.DEBUG_USE_BITS], names[:len(sa.DEBUG_USE_BITS)])
        self.assertEqual([f for _, f in sa.DEBUG_USE_BITS], families[:len(sa.DEBUG_USE_BITS)])
        self.assertEqual(names[10:14], ['kind 10', 'kind 11', 'kind 12', 'kind 13'])

    def runs_with(self, *saves):
        """A chain from a new game: quests/main/a played and saved clean, then quests/main/b played (its lines show
        no shortcut) whose kept save is SAVES; the records written; the root of the runs."""
        root = self.tmp / ('runs-%s' % '-'.join(saves))
        shutil.rmtree(root, ignore_errors=True)
        runs = Runs(root)
        r0 = runs.run('r0', 'quests/main/a', NEW_GAME + PLAYED, NEW_GAME_LINE)
        (r0 / 'saves' / 'p0000abcd' / 'm00a.aws').write_bytes(self.save('clean').read_bytes())
        sa.write(r0, 'quests/main/a', commit='5d9f9a2561')
        r1 = runs.run('r1', 'quests/main/b', PLAYED)
        for k, name in enumerate(saves):     # m00a.aws (over the run's own), m00b.aws, ...
            (r1 / 'saves' / 'p0000abcd' / ('m00%s.aws' % 'abcdef'[k])).write_bytes(self.save(name).read_bytes())
        sa.write(r1, 'quests/main/b', start_saves=r0 / 'saves', commit='5d9f9a2561')
        return r0, r1

    def test_write_keeps_the_marks_and_check_interrupts_at_a_marked_rung(self):
        r0, r1 = self.runs_with('clean')
        rec0 = json.loads((r0 / 'saves' / sa.RECORD).read_text(encoding='utf-8'))
        self.assertEqual([m['state'] for m in rec0['marks']], ['clean'])
        self.assertEqual(rec0['marks'][0]['path'], 'p0000abcd/m00a.aws')
        code, lines = sa.check(r1 / 'saves')
        self.assertEqual(code, 0, lines)
        self.assertIn('debug-use marks: 1 clean', lines[1])
        r0, r1 = self.runs_with('clean', 'marked')
        rec1 = json.loads((r1 / 'saves' / sa.RECORD).read_text(encoding='utf-8'))
        self.assertEqual([m['state'] for m in rec1['marks']], ['clean', 'marked'])
        self.assertEqual(rec1['marks'][1]['kinds'], ['teleport', 'god mode', 'world changed'])
        self.assertIs(rec1['uninterrupted'], False)
        self.assertEqual(rec1['interventions'], [])          # the run's own lines show no shortcut: the mark does
        code, lines = sa.check(r1 / 'saves')
        self.assertEqual(code, 1, lines)
        self.assertIn('interrupted at quests/main/b', lines[0])
        self.assertIn('carries the debug-use mark (p0000abcd/m00b.aws: teleport, god mode, world changed)', lines[0])
        self.assertEqual(sa.chart([r0 / 'saves', r1 / 'saves'])[:2], (1, 1))

    def test_an_unknown_mark_is_shown_and_left_to_the_record(self):
        r0, r1 = self.runs_with('older')
        rec1 = json.loads((r1 / 'saves' / sa.RECORD).read_text(encoding='utf-8'))
        self.assertEqual([m['state'] for m in rec1['marks']], ['unknown'])
        code, lines = sa.check(r1 / 'saves')
        self.assertEqual(code, 0, lines)                     # the record is the primary witness
        self.assertIn('debug-use marks: 1 unknown', lines[1])


if __name__ == '__main__':
    unittest.main()
