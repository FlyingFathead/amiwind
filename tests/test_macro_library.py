# SPDX-License-Identifier: GPL-3.0-only
"""The macro library (tests/macros/README.md, tools/macro_library.py; MACRO-LIBRARY-73).

The real library passes its check and its index is current; the checker refuses, on libraries made here, a file
without a valid header, a duplicate name or test, a broken reference (a call, a stack's run, a save, a file, a page),
an undeclared shortcut, a level the shortcuts rule out, and a step the game's executor refuses (its Python rules are
held against the C rules, engine/aga/src/aw_exec_rules.c, compiled here when a C compiler is at hand). The harness's
run path (tools/engine_smoke.py: the awdbg and script words, --macro) is checked with its shell block run on stubs.
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import macro_library as ml   # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
# the library's recorded macro, written by the recorder's own code (tests/test_game_recorder.py --write-sample)
SAMPLE = ROOT / 'tests/macros/mechanics/tooling/recorded_sample.awdbg'
SAMPLE_AWR = SAMPLE.with_suffix('.awr')
SAMPLE_NAME = 'mechanics/tooling/recorded_sample'


def head(**rows):
    """A header for a test entry: the fields below unless ROWS change them (None leaves one out)."""
    base = {'what': 'A test entry of the checker, nothing more', 'feature': 'tooling', 'register': 'none',
            'kind': 'full-gameplay', 'level': 'A', 'shortcuts': 'none', 'start': 'in-play', 'place': 'anywhere',
            'expect': 'in-play', 'budget': '60', 'last_pass': 'unrecorded'}
    base.update(rows)
    lines = ['#% macro 1']
    for key, value in base.items():
        if value is not None:
            lines.append('#% ' + key.replace('_', '-') + ': ' + value)
    return lines + ['#% end']


class Fixture:
    """A library folder of its own, checked against the tree's tables."""

    def __init__(self, case):
        self.dir = Path(tempfile.mkdtemp(prefix='macros-'))
        case.addCleanup(shutil.rmtree, self.dir, True)

    def add(self, name, lines):
        p = self.dir / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
        return self

    def check(self):
        return ml.Library(ROOT, library=self.dir).check()


GOOD = head() + ['waitfor loaded timeout 10', 'echo macro test']


class RealLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library(ROOT)

    def test_the_library_passes(self):
        self.assertEqual(self.lib.check(), [])

    def test_every_type_folder_has_an_entry_or_is_listed_empty(self):
        self.assertTrue(self.lib.entries)
        for e in self.lib.entries.values():
            self.assertIn(e['type'], ml.TYPES, e['path'])

    def test_the_index_is_current(self):
        page = (ROOT / ml.INDEX).read_text(encoding='utf-8')
        self.assertEqual(ml.index_body(page), ml.index_body(ml.render_index(self.lib)),
                         'run tools/macro_library.py index write')

    def test_every_library_file_ships(self):
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for p in (ROOT / ml.LIBRARY).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:
                self.assertIn(p.relative_to(ROOT).as_posix(), listed)
        for name in ('tools/macro_library.py', 'tests/test_macro_library.py', ml.INDEX):
            self.assertIn(name, listed)

    def test_every_regression_entry_is_a_fixed_regression_of_the_register(self):
        reg = self.lib.register()
        for e in self.lib.entries.values():
            if e['type'] == 'regression':
                rid = e['name'].split('/')[-1]
                self.assertEqual(reg[rid].get('state'), 'fixed', rid)

    def test_the_schema_is_json_schema(self):
        schema = json.loads((ROOT / ml.SCHEMA).read_text(encoding='utf-8'))
        self.assertEqual(schema['$schema'], 'https://json-schema.org/draft/2020-12/schema')
        self.assertEqual(set(schema['$defs']['header']['properties']['shortcuts']['items']['enum']), set(ml.SHORTCUTS))


class RefusalTests(unittest.TestCase):
    def assertRefused(self, errors, *words):
        self.assertTrue(errors, 'nothing refused')
        text = '\n'.join(errors)
        for w in words:
            self.assertIn(w, text)

    def test_a_good_entry_passes(self):
        self.assertEqual(Fixture(self).add('smoke/ok.awdbg', GOOD).check(), [])

    def test_no_header(self):
        self.assertRefused(Fixture(self).add('smoke/bare.awdbg', ['echo hello']).check(), 'line 1 must be "#% macro 1"')

    def test_an_unclosed_header(self):
        self.assertRefused(Fixture(self).add('smoke/open.awdbg', head()[:-1] + ['echo hello']).check(),
                           'a header line is')

    def test_a_field_missing_or_wrong(self):
        f = Fixture(self).add('smoke/a.awdbg', head(kind='sometimes') + ['echo a'])
        f.add('smoke/b.awdbg', head(budget=None) + ['echo b'])
        f.add('smoke/c.awdbg', head(place='map seyda local 1 2') + ['echo c'])
        f.add('smoke/d.awdbg', head(feature='no-such-row') + ['echo d'])
        f.add('smoke/e.awdbg', head(register='NO-SUCH-ENTRY-99') + ['echo e'])
        self.assertRefused(f.check(), "'sometimes' is not one of", 'budget is missing', 'place: local takes 3 values',
                           'feature no-such-row names no row', 'NO-SUCH-ENTRY-99 is not in docs/bugs/bugs.json')

    def test_a_duplicate_name(self):
        f = Fixture(self).add('smoke/twice.awdbg', GOOD).add('smoke/twice.session', head() + ['cmd echo x'])
        self.assertRefused(f.check(), 'the name smoke/twice twice')
        f = Fixture(self).add('smoke/same.awdbg', GOOD).add('gym/same.awdbg', head() + ['echo other'])
        self.assertRefused(f.check(), 'the short name same twice')

    def test_the_same_test_under_two_names(self):
        f = Fixture(self).add('smoke/one.awdbg', GOOD).add('smoke/two.awdbg', GOOD)
        self.assertRefused(f.check(), 'the same steps and register ids as')
        f = Fixture(self).add('smoke/p1.session', head(expect='target', file='tests/sessions/census_tray.txt'))
        f.add('smoke/p2.session', head(expect='target', file='tests/sessions/census_tray.txt'))
        self.assertRefused(f.check(), 'is already run whole by')

    def test_broken_references(self):
        f = Fixture(self)
        f.add('smoke/caller.awdbg', head() + ['call smoke/nothing_here'])
        f.add('smoke/stacked.stack', head(expect='target') + ['run smoke/not_there'])
        f.add('smoke/loader.awdbg', head(shortcuts='checkpoint', kind='debug-intervention') + ['load never_made'])
        f.add('smoke/from_save.awdbg', head(start='save s1 from smoke/missing') + ['echo from the save'])
        f.add('smoke/pointer.session', head(expect='target', file='tests/sessions/no_such_session.txt'))
        f.add('smoke/page.session', head(expect='target', file='tests/lookbook/robe_worn.txt', page='NO-SUCH-PAGE'))
        self.assertRefused(f.check(), 'no macro smoke/nothing_here', 'run smoke/not_there: no such entry',
                           'load never_made: no save never_made before it', 'start save s1 from smoke/missing',
                           'does not exist (a broken reference)', 'page NO-SUCH-PAGE is no look book session page')

    def test_a_save_made_first_is_a_reference_that_holds(self):
        f = Fixture(self).add('smoke/saver.awdbg', head() + ['save here1', 'load here1', 'echo back'])
        self.assertEqual(f.check(), [])

    def test_an_undeclared_shortcut(self):
        f = Fixture(self).add('smoke/godly.awdbg', head() + ['dbg god on', 'echo with god mode'])
        self.assertRefused(f.check(), 'its steps use god, not declared')
        f = Fixture(self).add('smoke/godly.awdbg', head(shortcuts='god') + ['dbg god on', 'echo with god mode'])
        self.assertRefused(f.check(), 'kind full-gameplay with shortcuts (god)')
        f = Fixture(self).add('smoke/godly.awdbg', head(shortcuts='god', kind='debug-intervention') +
                              ['dbg god on', 'echo with god mode'])
        self.assertEqual(f.check(), [])

    def test_a_level_the_shortcuts_rule_out(self):
        steps = ['dbg tp balmora', 'waitfor loaded timeout 60']
        f = Fixture(self).add('mechanics/doors-travel/tp.awdbg', head(
            feature='doors-travel', shortcuts='teleport', kind='teleport-assisted', level='B') + steps)
        self.assertRefused(f.check(), 'level B with a shortcut on the mechanic under test (teleport on doors-travel)')
        f = Fixture(self).add('mechanics/doors-travel/tp.awdbg', head(
            feature='doors-travel', shortcuts='teleport', kind='teleport-assisted', level='A') + steps)
        self.assertEqual(f.check(), [])
        f = Fixture(self).add('smoke/whole.awdbg', head(level='C', start='map seyda') + ['echo all of it'])
        self.assertRefused(f.check(), 'level C is an end-to-end playthrough')
        f = Fixture(self).add('mechanics/doors-travel/tp.awdbg', head(feature='tooling') + ['echo x'])
        self.assertRefused(f.check(), 'mechanics/<its feature>/')

    def test_the_executors_own_rules(self):
        f = Fixture(self)
        f.add('smoke/semi.awdbg', head() + ['echo a; echo b'])
        f.add('smoke/open.awdbg', head() + ['if loaded', 'echo x'])
        f.add('smoke/long.awdbg', head() + ['if loaded'] + ['echo %d' % i for i in range(64)] + ['end'])
        f.add('smoke/unknown.awdbg', head() + ['no_such_command_anywhere 1'])
        f.add('smoke/nested.awdbg', head() + ['until loaded', 'until loaded', 'end', 'end'])
        f.add('smoke/script.awdbg', head() + ['dbg script run other'])
        self.assertRefused(f.check(), "';' in a step", 'an if without its end',
                           'a block (if ... end) longer than one part of 64 steps',
                           "'no_such_command_anywhere' is no console command", 'an until inside an until',
                           'a script inside a script')

    def test_a_long_file_is_cut_into_parts_before_its_blocks(self):
        steps = ['echo %d' % i for i in range(60)] + ['if loaded'] + ['echo in %d' % i for i in range(10)] + ['end']
        self.assertEqual(Fixture(self).add('smoke/parts.awdbg', head() + steps).check(), [])

    def test_macros_and_their_words(self):
        macro = head(args='WHAT') + ['echo $1', 'waitfor line $1 timeout 5']
        f = Fixture(self).add('smoke/say.awdbg', macro).add('smoke/user.awdbg', head() + ['call smoke/say hello'])
        self.assertEqual(f.check(), [])
        f = Fixture(self).add('smoke/say.awdbg', macro).add('smoke/user.awdbg', head() + ['call smoke/say a b'])
        self.assertRefused(f.check(), 'call smoke/say gives 2 words; its args row names 1')
        f = Fixture(self).add('smoke/say.awdbg', head() + ['echo $1'])
        self.assertRefused(f.check(), 'it uses $1..$9: a macro, with its args row')
        f = Fixture(self).add('smoke/say.awdbg', macro).add('smoke/run.stack', head(expect='target') + ['run smoke/say'])
        self.assertRefused(f.check(), 'is a macro (called with its words), not run alone')
        f = Fixture(self).add('smoke/loop.awdbg', head() + ['call smoke/loop'])
        self.assertRefused(f.check(), 'is the script itself')

    def test_a_stack_claims_no_more_than_its_entries(self):
        f = Fixture(self).add('smoke/ok.awdbg', GOOD)
        f.add('smoke/all.stack', head(expect='target', level='B') + ['run smoke/ok'])
        self.assertRefused(f.check(), 'the stack claims level B; smoke/ok reaches A at most')
        f = Fixture(self).add('smoke/ok.awdbg', GOOD).add('smoke/all.stack', head(expect='target') +
                                                          ['run smoke/ok steps 3'])
        self.assertRefused(f.check(), 'steps select the steps of a journey')

    def test_every_session_file_has_its_entry(self):
        lib = ml.Library(ROOT, library=Fixture(self).add('smoke/ok.awdbg', GOOD).dir)
        lib.coverage = True
        errors = lib.check()
        self.assertIn('tests/sessions/census_tray.txt has no library entry', '\n'.join(errors))
        self.assertIn('look book page ROBE-WORN (tests/lookbook/robe_worn.txt) has no library entry', '\n'.join(errors))

    def test_an_unread_table_is_never_a_pass(self):
        root = Path(tempfile.mkdtemp(prefix='macro-root-'))
        self.addCleanup(shutil.rmtree, root, True)
        (root / 'tests/macros/smoke').mkdir(parents=True)
        shutil.copyfile(ROOT / ml.SCHEMA, root / ml.SCHEMA)
        (root / 'tests/macros/smoke/ok.awdbg').write_text('\n'.join(GOOD) + '\n', encoding='utf-8')
        errors = '\n'.join(ml.Library(root).check())
        self.assertIn('docs/complete-game.json cannot be read', errors)
        self.assertIn('docs/bugs/bugs.json cannot be read', errors)
        self.assertIn('the console tables', errors)
        self.assertIn("'echo' is no console command", errors)


class RecordedMacroTests(unittest.TestCase):
    """A recorded macro (kind recorded, GAME-RECORDER-61): accepted with its recording beside it, its place rows the
    game's and its steps the recorder's; refused without them; imported from a game folder."""

    def assertRefused(self, errors, *words):
        self.assertTrue(errors, 'nothing refused')
        text = '\n'.join(errors)
        for w in words:
            self.assertIn(w, text)

    def sample(self, text=None, awr=None, name=SAMPLE_NAME):
        """A library of its own holding the sample, its macro text or recording changed when given."""
        f = Fixture(self)
        f.add(name + '.awdbg', (text if text is not None else SAMPLE.read_text(encoding='utf-8')).splitlines())
        if awr is not False:
            (f.dir / (name + '.awr')).write_bytes(awr if awr is not None else SAMPLE_AWR.read_bytes())
        return f

    def test_the_sample_passes_and_reads_back(self):
        self.assertEqual(self.sample().check(), [])
        data = ml.recording_bytes(SAMPLE_AWR.read_bytes())
        head = ml.recording_head(data)
        self.assertEqual((head['frames'], head['checks'], head['save'], head['version']), (5, 2, 0, '0.0.73'))
        frames, lines = ml.stream_records(data[head['stream_at']:head['stream_at'] + head['stream']])
        self.assertEqual((frames, lines), (5, ['echo recorded sample']))
        place = ml.recording_place(data)
        self.assertEqual(place, ml.Library(ROOT).get(SAMPLE_NAME)['header']['place'][0])

    def test_its_recording_missing_damaged_or_alone(self):
        self.assertRefused(self.sample(awr=False).check(), 'its recording recorded_sample.awr is missing beside it')
        lines = SAMPLE_AWR.read_text(encoding='ascii').splitlines()
        broken = '\n'.join(lines[:2] + ['*' + lines[2][1:]] + lines[3:]) + '\n'
        self.assertRefused(self.sample(awr=broken.encode()).check(), 'recorded_sample.awr: damaged at line 3')
        cut = '\n'.join(lines[:-1]) + '\n'
        self.assertRefused(self.sample(awr=cut.encode()).check(), 'recorded_sample.awr: damaged:', 'its first line says')
        self.assertRefused(self.sample(awr=b'AWR1 data\n').check(), 'not a macro\'s recording')
        f = Fixture(self).add('smoke/ok.awdbg', GOOD)
        (f.dir / 'smoke/lost.awr').write_bytes(SAMPLE_AWR.read_bytes())
        self.assertRefused(f.check(), 'smoke/lost.awr: a recording without its macro')
        f = Fixture(self).add('smoke/ok.awdbg', head(recording='ok.awr') + GOOD[len(head()):])
        self.assertRefused(f.check(), 'a recording row belongs to a recorded macro (kind recorded)')
        self.assertRefused(self.sample(SAMPLE.read_text(encoding='utf-8').replace(
            'recording: recorded_sample.awr', 'recording: other.awr')).check(),
            'names its recording in its recording row: recorded_sample.awr')

    def test_its_place_rows_are_the_games(self):
        text = SAMPLE.read_text(encoding='utf-8')
        row = re.search(r'^#% place: .*$', text, re.M).group(0)
        self.assertRefused(self.sample(text.replace(row, '#% place: anywhere')).check(),
                           'carries its start place as the game wrote it')
        self.assertRefused(self.sample(text.replace(row, '#% place: map seyda exterior base')).check(),
                           'carries its start place as the game wrote it')
        self.assertRefused(self.sample(text.replace('facing 270 tilt 0', 'facing 90 tilt 0')).check(),
                           'its place row and its recording\'s start place differ (facing 90, recorded 270)')
        # the game leaves the region, then the cell, out of a line too long: an absent name is no difference
        self.assertEqual(self.sample(text.replace(' region "Bitter Coast Region"', '')).check(), [])

    def test_its_steps_are_the_recorders(self):
        text = SAMPLE.read_text(encoding='utf-8')
        name = SAMPLE_NAME
        self.assertRefused(self.sample(text.replace(
            'waitfor line Recorder: %s begins timeout 300\n' % name, '')).check(),
            'its begin step is followed by its wait (waitfor line Recorder: %s begins' % name)
        self.assertRefused(self.sample(text.replace(
            'dbg recorder frames %s 3 5\nwaitfor line Recorder: %s frames 3-5 done timeout 61\n' % (name, name),
            '')).check(), 'its stretches play frames 0-3 of the 5 its recording holds')
        self.assertRefused(self.sample(text.replace('frames %s 3 5' % name, 'frames %s 2 5' % name).replace(
            'frames 3-5 done', 'frames 2-5 done')).check(), 'the stretches follow each other from frame 0')
        self.assertRefused(self.sample(text.replace('dbg recorder end %s' % name, 'dbg recorder end gym/other')).check(),
                           'dbg recorder end gym/other names another macro')
        self.assertRefused(self.sample(text.replace('dbg recorder begin %s\n' % name, 'echo first\n')).check(),
                           'its first step is the recorder\'s begin')
        # a console command added or taken out by hand is the macro's to keep: the text is editable
        edited = text.replace('echo recorded sample\n', 'echo recorded sample\necho one more\n')
        self.assertEqual(self.sample(edited).check(), [])

    def game_folder(self, steps=(), feature=True):
        """A session's game folder with the sample as the game writes it: awdbg/mechanics/census-door.awdbg and .awr."""
        game = Path(tempfile.mkdtemp(prefix='macro-game-'))
        self.addCleanup(shutil.rmtree, game, True)
        text = SAMPLE.read_text(encoding='utf-8').replace(SAMPLE_NAME, 'mechanics/census-door').replace(
            'recorded_sample.awr', 'census-door.awr')
        if not feature:
            text = text.replace('#% feature: tooling\n', '')
        text = text.replace('echo recorded sample\n', 'echo recorded sample\n' + ''.join(s + '\n' for s in steps))
        (game / 'awdbg/mechanics').mkdir(parents=True)
        (game / 'awdbg/mechanics/census-door.awdbg').write_text(text, encoding='utf-8', newline='\n')
        (game / 'awdbg/mechanics/census-door.awr').write_bytes(SAMPLE_AWR.read_bytes())
        return game / 'awdbg/mechanics/census-door.awdbg'

    def test_import_from_a_game_folder(self):
        f = Fixture(self).add('smoke/ok.awdbg', GOOD)
        lib = ml.Library(ROOT, library=f.dir)
        report = ml.import_recorded(lib, self.game_folder(['dbg tp seyda', 'waitfor loaded timeout 60']),
                                    feature='doors-travel')
        self.assertIn('imported mechanics/doors-travel/census-door', report[0])
        text = (f.dir / 'mechanics/doors-travel/census-door.awdbg').read_text(encoding='utf-8')
        self.assertIn('#% what: A format sample of a recorded macro, written by the recorder\'s own code from a test '
                      'fixture\n#% feature: doors-travel\n', text)
        self.assertIn('#% recording: census-door.awr\n', text)
        self.assertIn('#% shortcuts: teleport\n', text)
        self.assertIn('#% level: A\n', text)   # a teleport on the feature under test: A at most
        self.assertIn('dbg recorder frames mechanics/doors-travel/census-door 3 5\nwaitfor line Recorder: '
                      'mechanics/doors-travel/census-door frames 3-5 done timeout 61\n', text)
        self.assertIn('# census-door.awr beside it;', text)
        self.assertNotIn('mechanics/census-door', text)
        self.assertEqual((f.dir / 'mechanics/doors-travel/census-door.awr').read_bytes(), SAMPLE_AWR.read_bytes())
        self.assertEqual(ml.Library(ROOT, library=f.dir).check(), [])
        # again: refused unless replaced; a new name and type
        with self.assertRaises(ml.MacroError) as caught:
            ml.import_recorded(ml.Library(ROOT, library=f.dir), self.game_folder(), feature='doors-travel')
        self.assertIn('--replace', str(caught.exception))
        report = ml.import_recorded(ml.Library(ROOT, library=f.dir), self.game_folder(), kind_type='routes',
                                    name='census_walk', feature='doors-travel')
        self.assertIn('imported routes/census_walk', report[0])
        text = (f.dir / 'routes/census_walk.awdbg').read_text(encoding='utf-8')
        self.assertIn('#% level: B\n', text)
        self.assertIn('#% shortcuts: none\n', text)
        self.assertEqual(ml.Library(ROOT, library=f.dir).check(), [])

    def test_import_refuses(self):
        lib = ml.Library(ROOT, library=Fixture(self).add('smoke/ok.awdbg', GOOD).dir)
        for args, words in (
                (dict(source=self.game_folder(feature=False)), 'the feature it tests: --feature KEY'),
                (dict(source=self.game_folder(), feature='no-such-row'), 'feature no-such-row names no row'),
                (dict(source=self.game_folder(['dbg script run x'])), "a script inside a script"),
                (dict(source=self.game_folder(), name='ok', kind_type='gym'), 'the short name ok is smoke/ok'),
                (dict(source=self.game_folder(), kind_type='Gym'), 'is not a library name'),
                (dict(source=ROOT / 'tests/macros/smoke/in_play.awdbg'), 'is not a recorded macro')):
            with self.subTest(args=args), self.assertRaises(ml.MacroError) as caught:
                ml.import_recorded(lib, **args)
            self.assertIn(words, str(caught.exception))
        self.assertEqual(sorted(p.relative_to(lib.base).as_posix() for p in lib.base.rglob('*') if p.is_file()),
                         ['smoke/ok.awdbg'])   # nothing written

    def test_import_lists_both_files_for_the_release(self):
        root = Path(tempfile.mkdtemp(prefix='macro-root-'))
        self.addCleanup(shutil.rmtree, root, True)
        (root / 'tools').mkdir()
        listing = root / 'tools/release-files.json'
        listing.write_text(json.dumps(['README.md', 'tests/macros/gym/a.awdbg', 'tests/macros/smoke/z.awdbg',
                                       'tools/x.py'], indent=1) + '\n', encoding='utf-8', newline='\n')
        self.assertEqual(ml.list_release_files(root, ['tests/macros/routes/r.awr', 'tests/macros/routes/r.awdbg']),
                         ['tests/macros/routes/r.awdbg', 'tests/macros/routes/r.awr'])
        self.assertEqual(listing.read_text(encoding='utf-8'), json.dumps(
            ['README.md', 'tests/macros/gym/a.awdbg', 'tests/macros/routes/r.awdbg', 'tests/macros/routes/r.awr',
             'tests/macros/smoke/z.awdbg', 'tools/x.py'], indent=1) + '\n')
        self.assertEqual(ml.list_release_files(root, ['tests/macros/routes/r.awdbg']), [])

    def test_a_recording_ships_as_source_text(self):
        import release
        self.assertEqual(ml.RECORDING_MAX, release.text_limit('tests/macros/routes/x.awr'))
        self.assertEqual(set(release.MACRO_LIBRARY_SUFFIXES), set(ml.SUFFIXES) | {ml.RECORDING})
        self.assertIn('tests/macros/mechanics/tooling/recorded_sample.awr', release.allowed_files(ROOT))


class StepRuleTests(unittest.TestCase):
    """The Python step rules against the C rules (engine/aga/src/aw_exec_rules.c AW_ExecAddStep), line by line."""
    CASES = [
        ['echo a; echo b', 'echo "a; b"', 'cmd echo', 'awbatch x', 'dbgscript run x', 'dbg script run x',
         'DBG Script x', 'call x', 'on death call x', 'echo a | b', 'echo a >> b', 'echo\ttab'],
        ['retry 1 echo', 'retry 2 echo', 'retry 99 echo', 'retry 100 echo', 'retry 2.5 echo', 'retry 3 if loaded',
         'retry 3 sleep 1', 'retry 3', 'retry x echo'],
        ['sleep 0', 'sleep 0.5', 'sleep 3600', 'sleep 3601', 'sleep 1 2', 'sleep', 'sleep -1'],
        ['waitfor loaded', 'waitfor loaded timeout 5', 'waitfor loaded x', 'assert loaded timeout 5',
         'waitfor map', 'waitfor map a b', 'waitfor map seyda', 'waitfor screen game timeout 3600',
         'waitfor screen game timeout 3601', 'waitfor line a b c timeout 5', 'waitfor line ""', 'waitfor line "a b"',
         'waitfor clock 23:59', 'waitfor clock 24:00', 'waitfor clock 9:30', 'waitfor health > 5',
         'waitfor health => 5', 'waitfor health > -5', 'waitfor health == 5', 'waitfor health > 1234567890',
         'waitfor item gold_001 >= 100', 'waitfor item >= 100', 'waitfor journal a b c = 10', 'waitfor nothing x',
         'waitfor hostile', 'waitfor hostile now', 'waitfor dead fargoth', 'waitfor target "Fargoth"',
         'assert bounty < 1', 'assert magicka != 0.5', 'waitfor fatigue > 1.2.3'],
        ['else', 'end', 'if loaded', 'else', 'else', 'end', 'end x', 'endif'],
        ['until loaded tries 5', 'until loaded', 'echo x', 'end', 'until loaded tries 0', 'until loaded tries 100',
         'until loaded timeout 5', 'until map seyda tries 2', 'retry 2 echo', 'end'],
        ['if loaded', 'if loaded', 'if loaded', 'if loaded', 'if loaded', 'if loaded', 'if loaded', 'if loaded',
         'if loaded', 'until loaded'],
        ['x' * 255, 'x' * 256, '   ', 'echo ' + 'w ' * 20],
        ['waitfor skill Light Armor >= 30 timeout 5', 'assert attribute strength > 50', 'until skill athletics = 40',
         'end', 'waitfor skill >= 30', 'if skill light armor 30', 'assert attribute strength', 'waitfor skill x >= -1'],
    ]
    DRIVER = r'''
#include <stdio.h>
#include <string.h>
#include "aw_exec_rules.h"
static aw_exec_batch_t b;
int main(void){
    char line[2048],why[256];int fresh=1;
    while(fgets(line,sizeof(line),stdin)){
        size_t n=strlen(line);
        while(n && (line[n-1]=='\n' || line[n-1]=='\r'))line[--n]=0;
        if(!strcmp(line,"@@")){fresh=1;continue;}
        if(fresh){AW_ExecBatchInit(&b,"t","file");fresh=0;}
        why[0]=0;
        if(AW_ExecAddStep(&b,line,why,sizeof(why)))printf("OK\n");else printf("NO %s\n",why);
    }
    return 0;
}
'''

    def python_verdicts(self):
        out = []
        for group in self.CASES:
            walk = ml.Walk()
            for line in group:
                try:
                    rec = ml.parse_step(line)
                    walk.add(rec)
                    out.append('OK')
                except ml.StepError as e:
                    out.append('NO ' + str(e))
        return out

    def test_the_python_rules_refuse_what_they_should(self):
        got = {}
        for line, verdict in zip([l for g in self.CASES for l in g], self.python_verdicts()):
            got.setdefault(line, verdict)     # the first time a line is seen (a later one may be inside a block)
        for line in ('echo a; echo b', 'cmd echo', 'dbg script run x', 'retry 100 echo', 'sleep 0',
                     'waitfor health => 5', 'x' * 256):
            self.assertTrue(got[line].startswith('NO'), line)
        for line in ('echo "a; b"', 'retry 2 echo', 'waitfor line a b c timeout 5', 'waitfor journal a b c = 10',
                     'waitfor skill Light Armor >= 30 timeout 5', 'assert attribute strength > 50'):
            self.assertEqual(got[line], 'OK', line)
        for line in ('waitfor skill >= 30', 'if skill light armor 30', 'assert attribute strength'):
            self.assertTrue(got[line].startswith('NO'), line)
        # the skill's name as written, its words kept (the repeat's target of the macro recorder)
        self.assertEqual(ml.parse_step('waitfor skill Light Armor >= 30 timeout 5')['condition'],
                         {'cond': 'skill', 'arg': 'Light Armor', 'op': '>=', 'number': 30.0})

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_python_rules_agree_with_the_executor(self):
        work = Path(tempfile.mkdtemp(prefix='macro-rules-'))
        self.addCleanup(shutil.rmtree, work, True)
        (work / 'driver.c').write_text(self.DRIVER, encoding='utf-8')
        subprocess.run(['cc', '-std=gnu99', '-O0', '-I', str(SRC), str(work / 'driver.c'), str(SRC / 'aw_exec_rules.c'),
                        '-o', str(work / 'rules')], check=True)
        lines = []
        for group in self.CASES:
            lines += group + ['@@']
        # every step of the real library, each .awdbg file as one batch (its macros' lines in place)
        lib = ml.Library(ROOT)
        library = []
        for e in lib.entries.values():
            if e['format'] == 'awdbg' and not e['header'].get('args'):
                steps = [r['text'] for r, _ in lib.expand(e, [])]
                library.append(steps)
                lines += steps + ['@@']
        run = subprocess.run([str(work / 'rules')], input='\n'.join(lines) + '\n', capture_output=True, text=True,
                             check=True)
        native = run.stdout.splitlines()
        mine = self.python_verdicts()
        for steps in library:
            walk = ml.Walk()
            for line in steps:
                rec = ml.parse_step(line)
                walk.add(rec)
                mine.append('OK')
        cases = [l for g in self.CASES for l in g] + [l for s in library for l in s]
        self.assertEqual(len(native), len(cases))
        for line, py, c in zip(cases, mine, native):
            self.assertEqual(py.split(' ')[0], c.split(' ')[0], '%r: python %r, executor %r' % (line, py, c))


class RunPathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library(ROOT)
        import engine_smoke
        cls.probe = engine_smoke.PROBE

    def test_an_awdbg_entry_goes_with_its_macros_and_runs_by_name(self):
        text, start = self.lib.session_text('gym/security_session')
        self.assertIsNone(start)
        lines = text.split('\n')
        files = {}
        i = 0
        while i < len(lines):
            m = re.match(r'^awdbg (\S+) ([0-9]+)$', lines[i])
            if m:
                files[m.group(1)] = lines[i + 1:i + 1 + int(m.group(2))]
                i += 1 + int(m.group(2))
                continue
            i += 1
        self.assertEqual(sorted(files), ['gym/security_both', 'gym/security_session'])
        for name, body in files.items():
            self.assertEqual('\n'.join(body) + '\n', (ROOT / ml.LIBRARY / (name + '.awdbg')).read_text(encoding='utf-8'))
        self.assertIn('script gym/security_session timeout 1800', lines)
        self.assertIn('batch macroexpect timeout 60', lines)

    def test_a_pointer_runs_its_file_as_it_stands(self):
        text, start = self.lib.session_text('mechanics/owned-things/census_tray')
        self.assertEqual(start, 'seyda')
        self.assertTrue(text.endswith((ROOT / 'tests/sessions/census_tray.txt').read_text(encoding='utf-8')))

    def test_journeys_stacks_and_macros_go_through_the_plan(self):
        for name, why in (('routes/journey_opening', 'plan'), ('smoke/checkup', 'plan'),
                          ('gym/security_both', 'never run alone')):
            with self.assertRaises(ml.MacroError) as caught:
                self.lib.session_text(name)
            self.assertIn(why, str(caught.exception))
        runs = self.lib.plan('regression/WANDER-DOOR-RULE-66')
        self.assertEqual([r['runner'] for r in runs], ['journey'])
        self.assertEqual(runs[0]['steps'], [9])
        self.assertEqual(runs[0]['commands'][-1]['argv'][-2:], ['--steps', '9'])
        runs = self.lib.plan('smoke/checkup')
        self.assertEqual([r['runner'] for r in runs], ['dbgscript', 'lookbook'])
        self.assertEqual(runs[1]['page'].split(','), ['HELD-LIGHT-IN-HAND', 'MENU-COLOURS-GAME-PALETTE', 'ROBE-WORN',
                                                      'TELEPORT-ARRIVALS'])

    def test_a_recorded_macro_goes_with_its_recording(self):
        text, start = self.lib.session_text('mechanics/tooling/recorded_sample')
        self.assertIsNone(start)
        lines = text.split('\n')
        at = lines.index('awrec mechanics/tooling/recorded_sample %d' % len(SAMPLE_AWR.read_text(encoding='ascii')
                                                                             .splitlines()))
        self.assertGreater(at, lines.index('awdbg mechanics/tooling/recorded_sample %d' % len(
            SAMPLE.read_text(encoding='utf-8').splitlines())))
        body = lines[at + 1:at + 1 + int(lines[at].split()[2])]
        self.assertEqual('\n'.join(body) + '\n', SAMPLE_AWR.read_text(encoding='ascii'))
        self.assertIn('script mechanics/tooling/recorded_sample timeout 121', lines)

    def test_the_verdict_of_some_steps_of_a_journey(self):
        judge = 'PASS step 1 (the opening): a\nFAIL step 2 (the hall): b\nPASS step 9 (a door): c\nJOURNEY RESULT FAIL'
        self.assertTrue(ml.verdict([9], judge)[0])
        self.assertTrue(ml.verdict([1, 9], judge)[0])
        self.assertFalse(ml.verdict([2], judge)[0])
        self.assertFalse(ml.verdict([5], judge)[0])

    def test_the_session_words_are_the_probes(self):
        loop = self.probe[self.probe.index('while IFS= read -r line <&3'):self.probe.index('done 3< $R/script.txt')]
        words = set(re.findall(r'^\s+([a-z]+)(?:\\ \*)?\)', loop, re.M))
        self.assertTrue({'awdbg', 'awrec', 'script', 'until', 'batch'} <= words)
        for name in ('smoke/in_play', 'gym/security_session', 'mechanics/tooling/recorded_sample'):
            text, _ = self.lib.session_text(name)
            lines, i = text.split('\n'), 0
            while i < len(lines):
                w = lines[i].split(' ')[0]
                if w in ('awdbg', 'awrec'):
                    i += 1 + int(lines[i].split()[2])
                    continue
                if w == 'batch':
                    i = lines.index('end', i) + 1
                    continue
                if lines[i] and not lines[i].startswith('#'):
                    self.assertIn(w, words, lines[i])
                i += 1

    def test_the_harness_takes_a_macro_by_name(self):
        import engine_smoke
        src = (ROOT / 'tools/engine_smoke.py').read_text(encoding='utf-8')
        self.assertIn("ap.add_argument('--macro'", src)
        self.assertIn("macro_library.Library().session_text(args.macro)", src)
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()) as shown:
            engine_smoke.main(['--help'])
        self.assertIn('--macro NAME', shown.getvalue())

    @unittest.skipIf(os.name == 'nt', 'the probe is a POSIX shell script')
    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_probe_writes_the_files_and_judges_the_run(self):
        block = self.probe[self.probe.index('# MACRO-STEPS-BEGIN'):self.probe.index('# MACRO-STEPS-END')]
        stubs = r'''
R=$1; K=1
log(){ echo "LOG $*"; }
finish(){ echo "FINISH $*"; exit 0; }
alive(){ return 0; }
shot(){ echo "SHOT $1"; }
st(){ echo x; }
clines(){ n=$(wc -l < $R/awctl/console.log 2>/dev/null); echo "${n:-0}" | tr -d ' '; }
since(){ tail -n +$((${1:-0}+1)) $R/awctl/console.log 2>/dev/null; }
rc(){ echo "$1" >> $R/sent
  case "$1" in
    "dbgscript run smoke/ok") printf 'dbgscript smoke/ok.awdbg started: 1 steps from X\ndbgscript smoke/ok.awdbg done: completed (1 of 1 steps ended, 0 not completed) in 0.1 s\n' >> $R/awctl/console.log;;
    "dbgscript run smoke/bad"*) printf 'dbgscript smoke/bad.awdbg refused: an empty step (nothing of it runs)\n' >> $R/awctl/console.log;;
    "dbgscript run smoke/fail --continue") printf 'dbgscript smoke/fail.awdbg done: failed (1 of 2 steps ended, 1 not completed) in 1 s\n' >> $R/awctl/console.log;;
    "dbgscript run smoke/file") printf 'dbgscript smoke/file.awdbg started\nend\n' > $R/awctl/smoke-file.awdbg.result
      printf 'dbgscript smoke/file.awdbg done: completed (2 of 2 steps ended, 0 not completed) in 2 s\n' >> $R/awctl/smoke-file.awdbg.result;;
  esac; }
'''

        def run(script_lines, call):
            work = Path(tempfile.mkdtemp(prefix='macro-probe-'))
            self.addCleanup(shutil.rmtree, work, True)
            (work / 'awctl').mkdir()
            (work / 'logs').mkdir()
            (work / 'awctl/console.log').write_text('', encoding='utf-8')
            (work / 'script.txt').write_text('\n'.join(script_lines) + '\n', encoding='utf-8')
            sh = 'exec 3< "$1/script.txt"\n' + stubs + block + '\n' + call + '\necho DONE\n'
            out = subprocess.run(['sh', '-c', sh, 'probe', str(work)], capture_output=True, text=True, timeout=60)
            return work, out.stdout + out.stderr

        work, out = run(['#% macro 1', '  indented line kept', 'last'], 'awdbg_file smoke/ok 3')
        self.assertIn('LOG awdbg smoke/ok: 3 lines', out)
        self.assertEqual((work / 'awctl/awdbg/smoke/ok.awdbg').read_text(encoding='utf-8'),
                         '#% macro 1\n  indented line kept\nlast\n')
        _, out = run(['one'], 'awdbg_file smoke/ok 3')
        self.assertIn('FINISH FAIL awdbg smoke/ok: the script ended after 1 of its 3 lines', out)
        # a recorded macro's recording goes beside it, as it stands (awrec NAME N)
        work, out = run(['AWR2 3', 'TWFu', 'echo after'], 'awdbg_file mechanics/tooling/x 2 awr')
        self.assertIn('LOG awdbg mechanics/tooling/x: 2 lines in awdbg/mechanics/tooling/x.awr', out)
        self.assertEqual((work / 'awctl/awdbg/mechanics/tooling/x.awr').read_text(encoding='utf-8'), 'AWR2 3\nTWFu\n')
        self.assertIn('awrec\\ *) set -- ${line#awrec }; awdbg_file "$1" "$2" awr;;', self.probe)
        _, out = run([], 'awdbg_file ../etc 1')
        self.assertIn('FINISH FAIL awdbg: not a script name: ../etc', out)
        _, out = run([], 'script_run smoke/ok timeout 30')
        self.assertIn('LOG script smoke/ok: PASS', out)
        self.assertIn('DONE', out)
        _, out = run([], 'script_run smoke/bad')
        self.assertIn('FINISH FAIL script smoke/bad: dbgscript smoke/bad.awdbg refused: an empty step', out)
        work, out = run([], 'script_run smoke/fail continue')
        self.assertIn('FINISH FAIL script smoke/fail: dbgscript smoke/fail.awdbg done: failed', out)
        self.assertEqual((work / 'sent').read_text(encoding='utf-8'), 'dbgscript run smoke/fail --continue\n')
        work, out = run([], 'script_run smoke/file')
        self.assertIn('LOG script smoke/file: PASS', out)
        self.assertTrue((work / 'logs/script-smoke-file.result').is_file())
        _, out = run([], 'K=0; script_run smoke/silent timeout 1')
        self.assertIn('FINISH FAIL script smoke/silent: no end in', out)
        _, out = run([], 'script_run smoke/ok sometimes')
        self.assertIn('FINISH FAIL script smoke/ok: not an option: sometimes', out)


class CommandLineTests(unittest.TestCase):
    def run_tool(self, *args):
        return subprocess.run([sys.executable, '-B', str(ROOT / 'tools/macro_library.py')] + list(args),
                              capture_output=True, text=True, cwd=ROOT)

    def test_check_list_show_and_index(self):
        out = self.run_tool('check')
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIn('entries, ok', out.stdout)
        out = self.run_tool('list', '--register', 'WANDER-DOOR-RULE-66', '--json')
        names = [r['name'] for r in json.loads(out.stdout)]
        self.assertIn('regression/WANDER-DOOR-RULE-66', names)
        self.assertIn('routes/journey_opening', names)
        out = self.run_tool('show', 'smoke/in_play')
        self.assertEqual(json.loads(out.stdout)['header']['expect'], [{'cond': 'loaded'},
                                                                      {'cond': 'health', 'op': '>', 'number': 0.0}])
        self.assertEqual(self.run_tool('index', 'check').returncode, 0)

    def test_record_writes_the_last_pass_row_only(self):
        f = Fixture(self).add('smoke/ok.awdbg', GOOD)
        lib = ml.Library(ROOT, library=f.dir)
        ml.record(lib, 'smoke/ok', 'v0.0.73-dev6', '94e299a2c', 'run1', '2026-12-12')
        text = (f.dir / 'smoke/ok.awdbg').read_text(encoding='utf-8')
        self.assertIn('#% last-pass: v0.0.73-dev6 94e299a2c 2026-12-12 run1\n', text)
        self.assertEqual(ml.Library(ROOT, library=f.dir).check(), [])
        with self.assertRaises(ml.MacroError):
            ml.record(lib, 'smoke/ok', 'later', 'xyz', 'run2', 'today')


if __name__ == '__main__':
    unittest.main()
