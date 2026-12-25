"""A stage is passed over for an earlier stage's other outputs only when it read one of the files that differ
(BUILD-CUTOFF-WHOLE-ANCESTOR-51, BUILD-ACTOR-METHODS-REBAKE-SHARED-SCENE-TREE-76).

The v0.0.76-dev3 build's reading stage wrote two font files of the opening scene anew. The actor library and actor
method stages, which take from that scene its palette and its resident records only, were passed over because "reading
comes from another run with other outputs", and the per-item actor bakes ran again for about an hour. Each stage's
record now names what it took of the run folder (the read trace's '+' lines, build_cache.run_reads_record); an earlier
stage whose outputs differ only in the content of files the stage never read, wrote, listed or made leaves it reused,
at plan time (reuse_all.combine with spared_by_reads) and at run time (build_cache.apply_stage). A palette or a
resident record that differs still rebuilds it, and so does any difference in which files an earlier stage holds, a
record without the reads, and a stage whose reads the trace could not follow."""
import contextlib
import hashlib
import inspect
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build  # noqa: E402
import build_cache  # noqa: E402
import build_eta  # noqa: E402
import build_parallel  # noqa: E402
import build_profile  # noqa: E402
import reuse_all as RA  # noqa: E402
from unit_tree import of_manifest  # noqa: E402

POSIX = os.name == 'posix'


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def manifest(files, reads=None, links=None, deleted=None, mode=0o644, status='complete'):
    """A stage output record as build_cache.Recorder writes it (the fields the comparisons read)."""
    record = {'schema': build_cache.MANIFEST_SCHEMA, 'status': status, 'reusable': True, 'reasons': [],
              'files': {path: {'size': len(text), 'sha256': digest(text), 'mode': mode} for path, text in files.items()},
              'links': dict(links or {}), 'directories': [], 'deleted': list(deleted or []), 'deleted_directories': []}
    if reads is not None:
        record['run_reads'] = reads
    record['tree'] = of_manifest(record)
    return record


def reads(paths=(), listed=(), written=(), complete=True, why=()):
    return {'schema': build_cache.RUN_READS_SCHEMA, 'complete': complete, 'why': list(why), 'paths': sorted(paths),
            'listed': sorted(listed), 'written': sorted(written)}


def store(run, stage, record):
    folder = Path(run) / 'profile' / 'manifests'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f'{stage}.json').write_text(json.dumps(dict(record, stage=stage)))


class TraceHookRunReads(unittest.TestCase):
    @unittest.skipUnless(POSIX, 'the read trace runs with the stage wrapper on POSIX')
    def test_the_hook_lists_run_folder_reads_listings_and_takes(self):
        """A child process run with the generated hook: its opens for reading, listings, hard-link and rename sources
        and a path through a symbolic link are '+' lines; writes, diagnostics and appends are not reads."""
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp).resolve() / 'run'
            repo = Path(temp).resolve() / 'repo'
            repo.mkdir()
            for folder in ('profile', 'scene/id1', 'lib', 'tmp', 'out'):
                (run / folder).mkdir(parents=True, exist_ok=True)
            for path in ('scene/palette.lmp', 'scene/id1/m.nif', 'scene/target.json', 'lib/a.bin', 'tmp/x.dat',
                         'scene/append.txt', 'scene/font.json'):
                (run / path).write_text(path)
            os.symlink('../scene/target.json', run / 'out' / 'link.json')
            self.assertTrue(build_cache.write_trace_hook(run, repo))
            target = run / 'profile' / build_profile.READS_FOLDER / 'stage.txt'
            code = ("import os\nfrom pathlib import Path\nr = Path(os.environ['R'])\n"
                    "(r / 'scene' / 'palette.lmp').read_bytes()\n"
                    "os.listdir(r / 'scene' / 'id1')\n"
                    "list((r / 'lib').glob('*.bin'))\n"
                    "os.link(r / 'lib' / 'a.bin', r / 'out' / 'a.bin')\n"
                    "os.replace(r / 'tmp' / 'x.dat', r / 'out' / 'x.dat')\n"
                    "(r / 'out' / 'link.json').read_text()\n"
                    "(r / 'out' / 'w.txt').write_text('w')\n"
                    "(r / 'out' / 'x.log').write_text('l')\n(r / 'out' / 'x.log').read_text()\n"
                    "open(r / 'scene' / 'append.txt', 'a').close()\n")
            env = dict(os.environ, R=str(run), PYTHONPATH=str(run / 'profile' / build_profile.TRACE_HOOK_FOLDER),
                       **{build_profile.TRACE_ENV: str(target)})
            subprocess.run([sys.executable, '-c', code], env=env, check=True, cwd=str(repo))
            lines = target.read_text().splitlines()
            self.assertIn('#runreads1', lines)
            self.assertEqual(build_cache.RUN_READS_MARK, '#runreads1')
            record = build_cache.run_reads_record(lines, 'stage')
            self.assertTrue(record['complete'], record['why'])
            self.assertLessEqual({'scene/palette.lmp', 'lib/a.bin', 'tmp/x.dat', 'out/link.json', 'scene/target.json'},
                                 set(record['paths']))
            for never in ('scene/font.json', 'scene/id1/m.nif', 'out/x.log', 'scene/append.txt', 'out/w.txt'):
                self.assertNotIn(never, record['paths'])
            self.assertLessEqual({'scene/id1', 'lib'}, set(record['listed']))
            self.assertLessEqual({'out/a.bin', 'out/x.dat', 'out/w.txt', 'scene/append.txt'}, set(record['written']))
            # the '+' lines are no repository reads
            self.assertEqual([line for line in lines if line.startswith('+')
                              and not line.startswith(build_cache.TRACE_MARKS)], [])
            # the stage's own outputs stay out of the lists (always counted as touched: run_reads_of)
            own = build_cache.run_reads_record(lines, 'stage', outputs=['out/a.bin', 'lib/a.bin'])
            self.assertNotIn('lib/a.bin', own['paths'])
            self.assertNotIn('out/a.bin', own['written'])


class RunReadsRecord(unittest.TestCase):
    MARKS = ['#v2', '#runreads1']      # build_cache.RUN_READS_MARK (the hook test checks the hook writes it)

    def test_an_older_trace_form_names_no_reads(self):
        record = build_cache.run_reads_record(['#v2', '@tools/x.py\tmain'], 'stage')
        self.assertFalse(record['complete'])
        self.assertIn('older trace form', record['why'][0])
        self.assertNotIn('paths', record)

    def test_what_the_trace_cannot_follow_leaves_it_incomplete(self):
        for line, why in (('~scene', 'does not follow'), ('$python3\tpy,untraced', 'without the trace'),
                          ('+?', 'could not be listed')):
            record = build_cache.run_reads_record(self.MARKS + ['+scene/a.json', line], 'stage')
            self.assertFalse(record['complete'], line)
            self.assertIn(why, record['why'][0])
        # a traced Python process and a program not pointed at the run folder leave it complete
        record = build_cache.run_reads_record(self.MARKS + ['$python3\tpy', '$ffmpeg\t', '+scene/a.json'], 'stage')
        self.assertTrue(record['complete'])
        self.assertEqual(record['paths'], ['scene/a.json'])

    def test_an_early_readers_stored_copies_are_the_files_they_copy(self):
        lines = self.MARKS + ['+profile/early-inputs/actor-library/chim-town-a/residents.json',
                              '+profile/early-inputs/actor-library/', '+profile/early-inputs/other/x.json']
        record = build_cache.run_reads_record(lines, 'actor-library')
        self.assertEqual(record['paths'], ['chim-town-a/residents.json', 'profile/early-inputs/other/x.json'])
        self.assertEqual(record['listed'], [''])
        # the folder the scheduler lays them out in (build_parallel execute_parallel start_early)
        self.assertEqual(build_cache.EARLY_INPUTS, 'profile/early-inputs')
        self.assertIn("run / 'profile' / 'early-inputs' / name", inspect.getsource(build_parallel))

    def test_the_run_folder_itself(self):
        record = build_cache.run_reads_record(self.MARKS + ['+', '+/'], 'stage')
        self.assertEqual((record['paths'], record['listed']), ([''], ['']))


class OutputDelta(unittest.TestCase):
    def test_content_and_mode_differences_only(self):
        old = manifest({'scene/gfx/font.json': 'f1', 'scene/gfx/palette.lmp': 'p', 'scene/run.log': 'a'})
        new = manifest({'scene/gfx/font.json': 'f2', 'scene/gfx/palette.lmp': 'p', 'scene/run.log': 'b'})
        self.assertEqual(build_cache.output_delta(new, old), (['scene/gfx/font.json'], None))   # the log: uncompared
        new = manifest({'scene/gfx/font.json': 'f1', 'scene/gfx/palette.lmp': 'p', 'scene/run.log': 'a'}, mode=0o755)
        self.assertEqual(build_cache.output_delta(new, old)[0], ['scene/gfx/font.json', 'scene/gfx/palette.lmp'])
        read_only = manifest({'scene/gfx/font.json': 'f1', 'scene/gfx/palette.lmp': 'p', 'scene/run.log': 'a'},
                             mode=0o444)
        self.assertEqual(build_cache.output_delta(read_only, old), ([], None))               # the write bits only

    def test_any_other_difference_is_a_whole_difference(self):
        old = manifest({'scene/a': 'a'})
        cases = (manifest({'scene/a': 'a', 'scene/b': 'b'}), manifest({}), manifest({'scene/a': 'a'},
                 links={'scene/l': 'a'}), manifest({'scene/a': 'a'}, deleted=['scene/z']),
                 manifest({'scene/a': 'a'}, status='failed'))
        for new in cases:
            changed, why = build_cache.output_delta(new, old)
            self.assertIsNone(changed)
            self.assertTrue(why)


class ReadsSpare(unittest.TestCase):
    CHANGED = ['intro-scene/id1/gfx/paper-font-conversion.json', 'intro-scene/id1/gfx/reading-letters13.awr']

    def methods(self, **kw):
        """The actor method stage's record: the palette, the resident records and the actor library."""
        given = dict(paths=['intro-scene/id1/gfx/palette.lmp', 'intro-scene/area-report.json',
                            'actor-library/npc-library.json'], listed=['', 'actor-library/id1'])
        given.update(kw)
        return manifest({'actor-methods/id1/a.mdl': 'm'}, reads=reads(**given))

    def test_differences_in_files_it_never_took_spare_it(self):
        fine, note = build_cache.reads_spare(self.methods(), self.CHANGED)
        self.assertTrue(fine, note)
        self.assertIn('2 files differ, none of them read by it', note)

    def test_a_file_it_read_wrote_listed_or_made_does_not(self):
        palette = ['intro-scene/id1/gfx/palette.lmp']
        cases = {'read': (self.methods(), palette),
                 'resident': (self.methods(), ['intro-scene/area-report.json']),
                 'written': (self.methods(written=self.CHANGED[:1]), self.CHANGED),
                 'listed': (self.methods(listed=['intro-scene/id1/gfx']), self.CHANGED),
                 'folder above opened': (self.methods(paths=['intro-scene']), self.CHANGED),
                 'own output': (manifest({self.CHANGED[0]: 'x'}, reads=reads()), self.CHANGED)}
        for case, (record, changed) in cases.items():
            fine, note = build_cache.reads_spare(record, changed)
            self.assertFalse(fine, case)
            self.assertIn('it read', note, case)
        # a listing of the run folder covers its top-level entries only
        self.assertFalse(build_cache.reads_spare(self.methods(), ['top.json'])[0])
        self.assertTrue(build_cache.reads_spare(self.methods(), ['other/top.json'])[0])

    def test_a_record_without_complete_reads_keeps_the_whole_rule(self):
        old = manifest({'actor-methods/id1/a.mdl': 'm'})
        fine, note = build_cache.reads_spare(old, self.CHANGED)
        self.assertFalse(fine)
        self.assertIn('names no run-folder reads', note)
        partial = manifest({'actor-methods/id1/a.mdl': 'm'}, reads=reads(complete=False, why=['started x']))
        fine, note = build_cache.reads_spare(partial, self.CHANGED)
        self.assertFalse(fine)
        self.assertIn('incomplete: started x', note)
        fine, note = build_cache.reads_spare(self.methods(), None, 'its outputs differ in which files they hold')
        self.assertEqual((fine, note), (False, 'its outputs differ in which files they hold'))


def plan(run):
    return {'from': str(run), 'fingerprint': 'x', 'files': {}, 'links': {}, 'skipped': {},
            'rebuild_hazard_stages': {}, 'rebuild_hazard': []}


class CombineSparedByReads(unittest.TestCase):
    """The dev3 case in miniature, on records: the scene chain (census, reading, area) comes from the newer run, whose
    reading stage wrote two font files anew; the actor library and method stages hold only an older run."""
    ORDER = ['census', 'reading', 'area', 'actor-library', 'actor-methods']
    DEPS = {'census': [], 'reading': ['census'], 'area': ['reading'], 'actor-library': ['census', 'area'],
            'actor-methods': ['census', 'actor-library', 'area']}
    PALETTE, AREA = 'intro-scene/id1/gfx/palette.lmp', 'intro-scene/area-report.json'
    FONT, LETTERS = 'intro-scene/id1/gfx/paper-font-conversion.json', 'intro-scene/id1/gfx/reading-letters13.awr'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.old = Path(self.temp.name) / 'build' / 'dev2'
        self.new = Path(self.temp.name) / 'build' / 'dev3'
        for run, font in ((self.old, 'f1'), (self.new, 'f2')):
            store(run, 'census', manifest({self.PALETTE: 'p'}))
            store(run, 'reading', manifest({self.FONT: font, self.LETTERS: font + 'l'}))
            store(run, 'area', manifest({self.AREA: 'r1'}))
        store(self.old, 'actor-library', manifest({'actor-library/npc-library.json': 'L'},
                                                   reads=reads(paths=[self.PALETTE], listed=[''])))
        store(self.old, 'actor-methods', manifest({'actor-methods/id1/a.mdl': 'M'}, reads=reads(
            paths=[self.PALETTE, self.AREA, 'actor-library/npc-library.json'], listed=['', 'actor-library/id1'])))

    def options(self):
        newest = [(str(self.new), plan(self.new)), (str(self.old), plan(self.old))]
        return {'census': newest, 'reading': newest[:1], 'area': newest,
                'actor-library': newest[1:], 'actor-methods': newest[1:]}

    def combine(self, spared=True):
        return RA.combine(self.ORDER, self.DEPS, self.options(), RA.outputs_equal_from_records(),
                          RA.spared_by_reads() if spared else None)

    def test_a_font_change_in_reading_keeps_the_actor_stages(self):
        taken, over = self.combine()
        self.assertEqual({name: Path(run).name for name, (run, _) in taken.items()},
                         {'census': 'dev3', 'reading': 'dev3', 'area': 'dev3', 'actor-library': 'dev2',
                          'actor-methods': 'dev2'})
        self.assertEqual(over, {})
        kept = RA.spared_ancestors(taken, self.DEPS, RA.outputs_equal_from_records(), RA.spared_by_reads())
        self.assertEqual(sorted(kept), ['actor-library', 'actor-methods'])
        self.assertEqual(sorted(kept['actor-methods']), ['reading'])
        self.assertIn('dev3: 2 files differ, none of them read by it', kept['actor-methods']['reading'])
        # without the reads (the method before): both passed over, as in the dev3 check
        taken, over = self.combine(spared=False)
        self.assertNotIn('actor-methods', taken)
        self.assertIn('reading comes from dev3 with other outputs', over['actor-methods'][0])

    def test_a_palette_change_still_rebuilds_them(self):
        store(self.new, 'reading', manifest({self.FONT: 'f2', self.LETTERS: 'f2l', self.PALETTE: 'p2'}))
        store(self.old, 'reading', manifest({self.FONT: 'f1', self.LETTERS: 'f1l', self.PALETTE: 'p'}))
        taken, over = self.combine()
        self.assertNotIn('actor-library', taken)
        self.assertNotIn('actor-methods', taken)
        self.assertIn('it read 1 of them (first: intro-scene/id1/gfx/palette.lmp)', over['actor-library'][0])

    def test_a_resident_record_change_still_rebuilds_the_methods(self):
        store(self.new, 'area', manifest({self.AREA: 'r2'}))
        taken, over = self.combine()
        self.assertEqual(Path(taken['actor-library'][0]).name, 'dev2')     # it reads no resident record
        self.assertNotIn('actor-methods', taken)
        self.assertIn('area comes from dev3 with other outputs', over['actor-methods'][0])
        self.assertIn('first: intro-scene/area-report.json', over['actor-methods'][0])

    def test_an_older_record_and_a_new_file_keep_the_whole_rule(self):
        store(self.old, 'actor-methods', manifest({'actor-methods/id1/a.mdl': 'M'}))
        taken, over = self.combine()
        self.assertNotIn('actor-methods', taken)
        self.assertIn('names no run-folder reads', over['actor-methods'][0])
        self.assertEqual(Path(taken['actor-library'][0]).name, 'dev2')
        store(self.new, 'reading', manifest({self.FONT: 'f2', self.LETTERS: 'f2l', 'intro-scene/new.json': 'n'}))
        taken, over = self.combine()
        self.assertNotIn('actor-library', taken)
        self.assertIn('differ in which files they hold', over['actor-library'][0])

    def test_the_minute_one_line_names_it_and_keeps_the_plan_row_form(self):
        taken, _ = self.combine()
        plans = RA.finish_plans(taken, self.DEPS)
        for name, found in RA.spared_ancestors(taken, self.DEPS, RA.outputs_equal_from_records(),
                                               RA.spared_by_reads()).items():
            plans[name]['spared_ancestors'] = found
        steps = [(name, []) for name in self.ORDER]
        lines = RA.minute_one_lines(steps, plans, {}, {})
        row = next(line for line in lines if line.startswith('   actor-methods:'))
        self.assertTrue(build_eta.RE_PLAN_ROW.match(row))
        extra = lines[lines.index(row) + 1]
        self.assertTrue(extra.startswith('      taken although reading comes from dev3: 2 files differ'))
        self.assertIsNone(build_eta.RE_PLAN_ROW.match(extra))     # not a stage row of its own


# A two-stage builder: the scene stage writes the palette, a font and the resident records from its settings; the
# method stage reads the palette (named on its command line) and the resident records (through the scene folder).
STAGE_SCENE = '''
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SETTINGS = 'config/scene.json'
def main():
    settings = json.loads((ROOT / SETTINGS).read_text())
    out = Path(sys.argv[sys.argv.index('--out') + 1])
    (out / 'gfx').mkdir(parents=True, exist_ok=True)
    (out / 'gfx' / 'palette.lmp').write_text(settings['palette'])
    (out / 'gfx' / 'font.json').write_text(settings['font'])
    (out / 'residents.json').write_text(settings['residents'])
main()
'''
STAGE_METHODS = '''
import sys
from pathlib import Path
def given(name):
    return Path(sys.argv[sys.argv.index(name) + 1])
def main():
    palette = given('--palette').read_text()
    residents = (given('--scene') / 'residents.json').read_text()
    out = given('--out')
    out.mkdir(parents=True, exist_ok=True)
    (out / 'methods.txt').write_text(palette + ':' + residents + '\\n')
main()
'''


@unittest.skipUnless(POSIX, 'the stage wrapper, its read trace and the manifests run on POSIX')
class BuildsWithRunReads(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.repository = self.root / 'repo'
        (self.repository / 'tools').mkdir(parents=True)
        (self.repository / 'config').mkdir()
        (self.repository / 'tools' / 'stage_scene.py').write_text(STAGE_SCENE)
        (self.repository / 'tools' / 'stage_methods.py').write_text(STAGE_METHODS)
        self.workspace = self.root / 'workspace'
        patcher = mock.patch.dict(os.environ, {'AMIWIND_PASS_CACHE': 'off'})
        patcher.start()
        self.addCleanup(patcher.stop)

    def settings(self, font='f1', palette='p1', residents='r1'):
        (self.repository / 'config' / 'scene.json').write_text(json.dumps(
            {'font': font, 'palette': palette, 'residents': residents}))

    def steps(self, run, only=None):
        tools = self.repository / 'tools'
        steps = [('scene', [sys.executable, str(tools / 'stage_scene.py'), '--out', str(run / 'scene')]),
                 ('methods', [sys.executable, str(tools / 'stage_methods.py'),
                              '--palette', str(run / 'scene' / 'gfx' / 'palette.lmp'), '--scene', str(run / 'scene'),
                              '--out', str(run / 'methods')])]
        return [step for step in steps if only is None or step[0] in only]

    def build(self, name, reuse_from=None, reuse_all=False, only=None):
        run = self.workspace / 'build' / name
        meta = {'compiler_jobs': 1, 'input_sha256': {'Morrowind.esm': 'aa'}, 'tools': {}, 'tool_sha256': {},
                'version_comparison': [], 'runtime_version': '0.0.0-dev1'}
        request = {'workspace': str(self.workspace), 'allowed': {}, 'strict': False} if reuse_all else None
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            steps = build_cache.prepare(self.steps(run, only), run, meta, reuse_from, 'copy',
                                        build_cache.SourceIndex(self.repository), reuse_all=request)
            build.execute(steps, run, meta)
        build_cache.PLANS.pop(str(run), None)
        return run, json.loads((run / 'build-state.json').read_text()), output.getvalue()

    def reused(self, state):
        return sorted(name for name, row in state['stage_cache']['reused'].items() if not row.get('refused'))

    def test_the_record_names_what_the_stage_took_of_the_run_folder(self):
        self.settings()
        first, _, _ = self.build('first')
        record = build_cache.load_manifest(first, 'methods')
        self.assertTrue(record['reusable'], record['reasons'])
        self.assertTrue(record['run_reads']['complete'], record['run_reads']['why'])
        self.assertLessEqual({'scene/gfx/palette.lmp', 'scene/residents.json'}, set(record['run_reads']['paths']))
        self.assertNotIn('scene/gfx/font.json', record['run_reads']['paths'])
        self.assertTrue(build_cache.load_manifest(first, 'scene')['reusable'])

    def test_a_rebuilt_stage_that_changes_only_files_it_never_read_keeps_it(self):
        """--reuse-from: the scene stage runs again (its settings changed) and writes another font; the method stage
        is reused at run time, byte for byte as a fresh build. A resident record or the palette that changes, and a
        record without the reads, still rebuild it."""
        self.settings()
        first, _, _ = self.build('first')
        self.settings(font='f2')
        second, state, _ = self.build('second', reuse_from=first)
        self.assertIn('changed: sources', state['stage_cache']['not_reused']['scene'])
        self.assertEqual(self.reused(state), ['methods'])
        self.assertFalse((second / 'profile' / 'reuse-fallback' / 'methods.txt').exists())
        log = (second / 'logs' / '02-methods.log').read_text()
        self.assertIn('methods: scene ran again with other outputs; this stage is reused: 1 file differs, none of them '
                      'read by it (first: scene/gfx/font.json)', log)
        fresh, _, _ = self.build('fresh')
        self.assertEqual((second / 'methods' / 'methods.txt').read_text(), (fresh / 'methods' / 'methods.txt').read_text())
        # a resident record that changes: rebuilt, with what it read
        self.settings(font='f2', residents='r2')
        third, state, _ = self.build('third', reuse_from=second)
        self.assertTrue((third / 'profile' / 'reuse-fallback' / 'methods.txt').is_file())
        self.assertIn('it read 1 of them (first: scene/residents.json)', (third / 'logs' / '02-methods.log').read_text())
        self.assertEqual((third / 'methods' / 'methods.txt').read_text(), 'p1:r2\n')
        # the palette, named on its command line: rebuilt
        self.settings(font='f2', palette='p2', residents='r2')
        fourth, state, _ = self.build('fourth', reuse_from=third)
        self.assertTrue((fourth / 'profile' / 'reuse-fallback' / 'methods.txt').is_file())
        self.assertEqual((fourth / 'methods' / 'methods.txt').read_text(), 'p2:r2\n')
        # a record written before the reads were traced: compared whole, as before
        path = first / 'profile' / 'manifests' / 'methods.json'
        old = json.loads(path.read_text())
        old.pop('run_reads')
        path.write_text(json.dumps(old))
        self.settings(font='f3')
        fifth, state, _ = self.build('fifth', reuse_from=first)
        self.assertTrue((fifth / 'profile' / 'reuse-fallback' / 'methods.txt').is_file())
        self.assertIn('names no run-folder reads', (fifth / 'logs' / '02-methods.log').read_text())

    def test_every_earlier_build_combines_a_newer_scene_with_an_older_method_stage(self):
        """--reuse-all-available, the dev3 case: the newest build holds the scene stage only (its font changed), the
        older one both. The method stage is taken from the older build with the newer scene; a resident change is
        still a reason to pass it over."""
        self.settings()
        self.build('a')
        self.settings(font='f2')
        self.build('b', only={'scene'})
        c, state, out = self.build('c', reuse_all=True)
        reused = state['stage_cache']['reused']
        self.assertEqual({name: Path(row['from']).name for name, row in reused.items() if not row.get('refused')},
                         {'scene': 'b', 'methods': 'a'})
        self.assertIn('      taken although scene comes from b: 1 file differs, none of them read by it', out)
        self.assertEqual((c / 'methods' / 'methods.txt').read_text(), 'p1:r1\n')
        self.settings(font='f2', residents='r2')
        self.build('d', only={'scene'})
        e, state, out = self.build('e', reuse_all=True)
        self.assertNotIn('methods', self.reused(state))
        over = state['stage_cache']['reuse_all']['passed_over']['methods']
        self.assertEqual(over[0].split(':', 1)[0], 'c')        # the newest run holding it (its method stage from a)
        for note in over:
            self.assertIn('scene comes from d with other outputs', note)
            self.assertIn('first: scene/residents.json', note)
        self.assertEqual((e / 'methods' / 'methods.txt').read_text(), 'p1:r2\n')


if __name__ == '__main__':
    unittest.main()
