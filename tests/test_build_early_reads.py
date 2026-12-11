# SPDX-License-Identifier: GPL-3.0-only
"""The actor library starts before the CHIM towns a build takes from an earlier run (build_parallel.EARLY_READS,
BUILD-ACTOR-LIBRARY-WAITS-REUSED-TOWNS-72): in the v0.0.72-dev7 build it waited 28.7 minutes for towns reused on the
condition that the CHIM world wrote the same files again, while it reads only their residents.json.

Checked, with the real scheduler (tools/build_parallel.py execute_parallel) on synthetic stages: the library starts on
the stored copies of the towns' residents.json while the CHIM world still runs; its result is held (no stage after it
starts, its output record is not reusable) until the towns pass; towns that write the same files release it; a town
that writes other residents ends it or drops its result, moves its output aside and runs it again on the town's own
file, and the checks after it judge the new output; a check problem the towns' files cannot change (a creature model)
stops the build at once, one they can change (an NPC model) waits for them; a stored copy that is damaged keeps the
library waiting as before, and a town that runs in this build keeps it waiting for that town (once that town has
passed, it may start on the other town's stored copy: early_plan). And: the reader's own route to the copies
(actor_library.town_cast), the real plan's dependencies against the table, and that the towns' files choose only the
NPC records (the creature models come from the master alone). Synthetic data only.
"""
import ast
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import build_cache  # noqa: E402
import build_parallel  # noqa: E402

MANIFESTS = os.name == 'posix'
TOOLS = ROOT / 'tools'
# the stages read with the tree of the scheduler under test (the same folder, unless a check loads another one first)
STAGE_TOOLS = Path(build_parallel.__file__).resolve().parent
STAGE = 'actor-library'
TOWNS = ('chim-town-a', 'chim-town-b')
DEPS = {'census': (), 'chim': ('census',), 'chim-town-a': ('chim', 'census'), 'chim-town-b': ('chim', 'census'),
        STAGE: ('census', *TOWNS), 'after': (STAGE,)}


def residents(*ids):
    return json.dumps({'models': {i: {} for i in ids}, 'cast': [{'number': n} for n, _ in enumerate(ids, 1)]})


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


OUT = ('import json, os, pathlib, sys, time\n'
       'out = pathlib.Path(sys.argv[sys.argv.index("--out") + 1])\n')


def wait_for(path, seconds):
    return ('end = time.time() + %r\n'
            'while not os.path.exists(%r) and time.time() < end:\n'
            '    time.sleep(.05)\n' % (seconds, str(path)))


class Scheduler(unittest.TestCase):
    """The real scheduler on synthetic stages: census, a CHIM world, two reused towns, the library, a stage after it."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.run = self.root / 'workspace' / 'build' / 'new'
        self.old = self.root / 'workspace' / 'build' / 'old'
        self.stored = {'chim-town-a': residents('Villager A'), 'chim-town-b': residents('Guard B')}
        for town, text in self.stored.items():
            (self.old / town).mkdir(parents=True)
            (self.old / town / 'residents.json').write_text(text)

    def tearDown(self):
        build_cache.PLANS.pop(str(self.run), None)
        self.temp.cleanup()

    def command(self, code, name):
        return [sys.executable, '-c', code, '--out', str(self.run / name)]

    def steps(self, written=None, chim_after=.5, slow_early=False, early_exit=0, wait=15, hold=()):
        """The plan: CHIM waits until the scheduler has taken in the library's finished run (its output record is
        written), or until the library made its start mark (SLOW_EARLY: it then sleeps a minute; EARLY_EXIT: it then
        ends with that code), at most WAIT seconds, then CHIM_AFTER seconds; WRITTEN {town: residents text} what each
        town writes (default: its stored file); the towns in HOLD write theirs only once the library has made its
        start mark on stored copies (at most 15 seconds), so the library starts before them on purpose."""
        written = dict(self.stored, **(written or {}))
        marked = bool(slow_early or early_exit or hold)
        mark = self.run / STAGE / 'started'
        reader = (OUT + 'sys.path.insert(0, %r)\n' % str(STAGE_TOOLS) + 'import actor_library\n'
                  'early = os.environ.get("AMIWIND_EARLY_INPUTS")\n'
                  'out.mkdir(parents=True, exist_ok=True)\n'
                  'if early and %r:\n' % marked +
                  '    (out / "started").write_text("1")\n'
                  'if early and %r:\n' % early_exit +
                  '    sys.exit(%r)\n' % early_exit +
                  'if early and %r:\n' % slow_early +
                  '    time.sleep(60)\n'
                  'ids, refs = actor_library.town_cast(out.parent)\n'
                  '(out / "cast.json").write_text(json.dumps(sorted(ids)))\n')
        flag = mark if marked else (self.run / 'profile' / 'manifests' / (STAGE + '.json'))
        return [('census', self.command(OUT + 'out.mkdir(parents=True, exist_ok=True)\n'
                                        '(out / "palette").write_text("p")\n', 'census')),
                ('chim', self.command(OUT + wait_for(flag, wait) + 'time.sleep(%r)\n' % chim_after +
                                      'out.mkdir(parents=True, exist_ok=True)\n(out / "world").write_text("w")\n',
                                      'chim')),
                *[(town, self.command(OUT + (wait_for(mark, 15) if town in hold else '') +
                                      'out.mkdir(parents=True, exist_ok=True)\n'
                                      '(out / "residents.json").write_text(%r)\n' % written[town], town))
                  for town in TOWNS],
                (STAGE, self.command(reader, STAGE)),
                ('after', self.command(OUT + 'out.mkdir(parents=True, exist_ok=True)\n'
                                       '(out / "seen.json").write_text((out.parent / %r / "cast.json").read_text())\n'
                                       % STAGE, 'after'))]

    def metadata(self, steps, reused=TOWNS, damaged=()):
        commands = dict(steps)
        rows, plans = {}, {}
        for town in reused:
            text = self.stored[town]
            relative = town + '/residents.json'
            rows[town] = {'from': str(self.old), 'fingerprint': 'f' * 12, 'files': 1, 'bytes': len(text),
                          'original_command': commands[town]}
            plans[town] = {'from': str(self.old), 'fingerprint': 'f' * 64, 'mode': 'copy', 'conditional': True,
                           'rebuilt_ancestors': ['census', 'chim'], 'ancestors': ['census', 'chim'],
                           'files': {relative: {'size': len(text), 'sha256': sha(text), 'mode': 0o644}},
                           'links': {}, 'deleted': [], 'directories': [town], 'deleted_directories': []}
        for town in damaged:
            (self.old / town / 'residents.json').write_text('damaged')
        build_cache.PLANS[str(self.run)] = plans
        return {'compiler_jobs': 6, 'stage_cache': {'reused': rows}}

    def build(self, steps, metadata, verdicts=None):
        """Run the plan; VERDICTS(run, the library's cast text) -> [problem] stand for the checks after the library.
        (state, the casts the checks saw, the error or None, the printed text)."""
        import build_preflight          # the checks after a stage (EARLY_CHECKS, after:<stage>), stood in for here
        seen = []

        def after_stage_problems(name, run, log=None, checks=None):
            if name != STAGE:
                return []
            cast = (Path(run) / STAGE / 'cast.json').read_text()
            seen.append(json.loads(cast))
            return verdicts(Path(run), cast) if verdicts else []
        error, printed = None, io.StringIO()
        with patch.object(build_parallel, 'stage_dependencies', lambda steps, skipped=(): DEPS), \
                patch.object(build_preflight, 'after_stage_problems', side_effect=after_stage_problems), \
                contextlib.redirect_stdout(printed):
            try:
                build_parallel.execute_parallel(steps, self.run, metadata, self.root)
            except RuntimeError as exc:
                error = exc
        state = json.loads((self.run / 'build-state.json').read_text())
        return state, seen, error, printed.getvalue()

    @staticmethod
    def by_name(state):
        return {s['name']: s for s in state['steps']}

    @staticmethod
    def end(step):
        return step['started_seconds'] + step['elapsed_seconds']

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_the_library_starts_on_the_stored_files_and_is_released_when_the_towns_match(self):
        steps = self.steps()
        state, seen, error, printed = self.build(steps, self.metadata(steps))
        self.assertIsNone(error, printed)
        self.assertEqual(state['status'], 'passed')
        steps = self.by_name(state)
        library = steps[STAGE]
        # started on the stored copies while the CHIM world ran (it used to wait for both towns)
        self.assertLess(library['started_seconds'], self.end(steps['chim']))
        self.assertEqual(library['early_inputs'], {t + '/residents.json': sha(self.stored[t])[:16] for t in TOWNS})
        self.assertEqual(library['status'], 'passed')
        # held until both towns had passed with the same files; the stage after it started only then
        towns_end = max(self.end(steps[t]) for t in TOWNS)
        self.assertGreaterEqual(library['early_released_seconds'], towns_end - .01)
        self.assertGreaterEqual(steps['after']['started_seconds'], library['early_released_seconds'] - .01)
        self.assertEqual(json.loads((self.run / 'after' / 'seen.json').read_text()), ['guard b', 'villager a'])
        self.assertEqual(seen, [['guard b', 'villager a']])                    # the checks ran once, on the held result
        copy = self.run / 'profile' / 'early-inputs' / STAGE / 'chim-town-a' / 'residents.json'
        self.assertEqual(copy.read_text(), self.stored['chim-town-a'])
        manifest = build_cache.load_manifest(self.run, STAGE)
        self.assertTrue(manifest['reusable'], manifest['reasons'])           # released: its record may be reused
        self.assertEqual(sorted(manifest['files']), ['actor-library/cast.json'])
        self.assertNotIn('early_superseded', state)
        self.assertIn('Released actor-library', printed)

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_a_town_that_writes_other_residents_runs_the_library_again_on_them(self):
        new = residents('Guard B', 'Smith C')
        for how, options in (('held', {}), ('running', {'slow_early': True})):
            with self.subTest(how=how):
                self.tearDown()
                self.setUp()
                steps = self.steps({'chim-town-b': new}, **options)
                state, seen, error, printed = self.build(steps, self.metadata(steps))
                self.assertIsNone(error, printed)
                self.assertEqual(state['status'], 'passed')
                first = state['early_superseded']
                self.assertEqual([e['name'] for e in first], [STAGE])
                self.assertIn('chim-town-b wrote chim-town-b/residents.json other than the stored copy', first[0]['superseded'])
                self.assertEqual(first[0]['status'], 'superseded')
                steps = self.by_name(state)
                library = steps[STAGE]
                # the second run: after the towns, on their own files, not early
                self.assertGreaterEqual(library['started_seconds'], self.end(steps['chim-town-b']) - .01)
                self.assertNotIn('early_inputs', library)
                self.assertEqual(json.loads((self.run / STAGE / 'cast.json').read_text()),
                                 ['guard b', 'smith c', 'villager a'])
                self.assertEqual(json.loads((self.run / 'after' / 'seen.json').read_text()),
                                 ['guard b', 'smith c', 'villager a'])
                # the first output, its log and its record moved aside (never deleted)
                aside = self.run / 'profile' / 'early-superseded' / (STAGE + '-1')
                self.assertTrue((aside / STAGE).is_dir())
                self.assertTrue((aside / Path(library['log']).name).is_file())
                self.assertEqual(first[0]['moved_to'], str(aside))
                if how == 'held':
                    self.assertEqual(json.loads((aside / STAGE / 'cast.json').read_text()), ['guard b', 'villager a'])
                    self.assertTrue((aside / 'manifest.json').is_file())
                    # the checks judged the held result, then the new output
                    self.assertEqual(seen, [['guard b', 'villager a'], ['guard b', 'smith c', 'villager a']])
                else:
                    self.assertTrue((aside / STAGE / 'started').is_file())
                    self.assertEqual(seen, [['guard b', 'smith c', 'villager a']])
                self.assertTrue(build_cache.load_manifest(self.run, STAGE)['reusable'])

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_a_problem_the_towns_cannot_change_stops_the_build_at_once(self):
        def hull(run, cast):
            (run / 'outer-hull').mkdir(exist_ok=True)
            (run / 'outer-hull' / (STAGE + '.json')).write_text(json.dumps(
                {'mode': 'ratchet', 'failing': ['creature/r/guar.nif'],
                 'models': {'creature/r/guar.nif': {'kind': 'creature', 'verdict': 'worse'},
                                           'npc/x': {'kind': 'npc', 'verdict': 'unchanged'}}}))
            return ['actor-outer-hull: actor-library: 1 actor model(s) worse than their row: creature/r/guar.nif: '
                    '5 lost pieces (baseline 2)']

        def whole(run, cast):
            return ['whole-models: CLIFF-RACER-WHOLE (actor-library): 128 triangles']
        for name, verdicts in (('creature model', hull), ('creature-only check', whole)):
            with self.subTest(name=name):
                self.tearDown()
                self.setUp()
                steps = self.steps(chim_after=20)
                state, seen, error, printed = self.build(steps, self.metadata(steps), verdicts)
                self.assertIsNotNone(error, printed)
                self.assertIn('cannot depend on the files of chim-town-a, chim-town-b it started on: the build stops now',
                              str(error))
                steps = self.by_name(state)
                # stopped while the CHIM world still ran: minutes before the towns, not after them
                self.assertEqual(steps['chim']['status'], 'cancelled')
                self.assertEqual(sorted(set(state['not_started']) & set(TOWNS)), list(TOWNS))
                self.assertEqual(steps[STAGE]['status'], 'held')
                self.assertFalse(build_cache.load_manifest(self.run, STAGE)['reusable'])

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_a_problem_the_towns_can_change_waits_for_them(self):
        def npc(run, cast):
            if 'smith c' in cast:
                return []                                       # the new residents leave that NPC to the towns
            (run / 'outer-hull').mkdir(exist_ok=True)
            (run / 'outer-hull' / (STAGE + '.json')).write_text(json.dumps(
                {'mode': 'fail', 'failing': ['npc/x'],
                 'models': {'creature/r/guar.nif': {'kind': 'creature', 'verdict': 'unchanged'},
                                                  'npc/x': {'kind': 'npc', 'verdict': 'changed'}}}))
            return ['actor-outer-hull: actor-library: 1 actor model(s) fail the outer-hull check (mode fail): npc/x']
        with self.subTest(towns='the same files'):
            steps = self.steps()
            state, seen, error, printed = self.build(steps, self.metadata(steps), npc)
            self.assertIsNotNone(error, printed)
            self.assertIn('fail the outer-hull check (mode fail): npc/x', str(error))
            self.assertIn('judged once its early files were confirmed', str(error))
            steps = self.by_name(state)
            self.assertLess(steps[STAGE]['started_seconds'], self.end(steps['chim']))
            for town in TOWNS:
                self.assertEqual(steps[town]['status'], 'passed')       # the build went on to the towns
            self.assertIn('after', state['not_started'])
            self.assertFalse(build_cache.load_manifest(self.run, STAGE)['reusable'])
        with self.subTest(towns='other files'):
            self.tearDown()
            self.setUp()
            steps = self.steps({'chim-town-b': residents('Guard B', 'Smith C')})
            state, seen, error, printed = self.build(steps, self.metadata(steps), npc)
            self.assertIsNone(error, printed)
            self.assertEqual(seen, [['guard b', 'villager a'], ['guard b', 'smith c', 'villager a']])
            self.assertEqual(len(state['early_superseded']), 1)

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_a_failure_on_the_stored_files_stops_the_build_once_they_are_confirmed(self):
        steps = self.steps(early_exit=3)
        state, seen, error, printed = self.build(steps, self.metadata(steps))
        self.assertIsNotNone(error, printed)
        self.assertIn('actor-library failed', str(error))
        steps = self.by_name(state)
        for town in TOWNS:
            self.assertEqual(steps[town]['status'], 'passed')
        self.assertEqual(steps[STAGE]['status'], 'failed')

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_a_damaged_copy_or_a_town_that_runs_keeps_the_library_waiting(self):
        """A damaged stored copy keeps the library waiting for both towns. A town that runs in this build (chim-town-b;
        chim-town-a is reused) keeps it waiting for that town, always; once chim-town-b has passed, the library may
        start on chim-town-a's stored copy (early_plan), and whether chim-town-b passes before chim-town-a does is
        decided by the machine's load (TEST-EARLY-READS-TOWN-RUNS-FLAKY-72). So the invariant is asserted, never the
        order of the two towns; the last case holds chim-town-a until the library has started, so the early start
        happens on purpose and is checked the same way."""
        runs = {'reused': ['chim-town-a']}
        for name, options, hold in (('damaged stored file', {'damaged': ['chim-town-b']}, ()),
                                    ('a town runs in this build', runs, ()),
                                    ('a town runs in this build, the reused town ends after the library started',
                                     runs, ('chim-town-a',))):
            with self.subTest(name=name):
                self.tearDown()
                self.setUp()
                steps = self.steps(chim_after=.2, wait=0, hold=hold)
                state, seen, error, printed = self.build(steps, self.metadata(steps, **options))
                self.assertIsNone(error, printed)
                steps = self.by_name(state)
                library = steps[STAGE]
                after_both = max(self.end(steps[t]) for t in TOWNS) - .01
                if 'damaged' in options:
                    self.assertGreaterEqual(library['started_seconds'], after_both)
                    self.assertNotIn('early_inputs', library)
                    self.assertIn('their stored files are not usable', printed)
                    continue
                # the town that runs in this build: the library never starts before it has ended, never on its files
                self.assertGreaterEqual(library['started_seconds'], self.end(steps['chim-town-b']) - .01)
                starts = [line for line in printed.splitlines() if ' starts before ' in line]
                waited = [found for line in starts for found in
                          re.findall(r'Scheduler: %s starts before (.+?) on the stored copies' % STAGE, line)]
                self.assertEqual(len(waited), len(starts), printed)
                self.assertFalse([w for w in waited if 'chim-town-b' in w], printed)
                if hold:
                    self.assertIn('early_inputs', library, printed)
                if 'early_inputs' in library:
                    # started on chim-town-a's stored copy alone, after chim-town-b had passed
                    self.assertEqual(waited, ['chim-town-a'], printed)
                    self.assertEqual(library['early_inputs'],
                                     {t + '/residents.json': sha(self.stored[t])[:16] for t in TOWNS})
                else:
                    self.assertGreaterEqual(library['started_seconds'], after_both)
                    self.assertEqual(waited, [], printed)
                self.assertEqual(library['status'], 'passed')
                self.assertEqual(json.loads((self.run / 'after' / 'seen.json').read_text()), ['guard b', 'villager a'])


class Plan(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.run = Path(self.temp.name) / 'run'
        self.old = Path(self.temp.name) / 'old'
        (self.old / 'chim-town-a').mkdir(parents=True)
        (self.old / 'chim-town-a' / 'residents.json').write_text(residents('A'))
        self.run.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def plan(self, passed=('census',), reused=('chim-town-a', 'chim-town-b'), files=True):
        text = residents('A')
        plans = {t: {'from': str(self.old), 'files': {t + '/residents.json': {'sha256': sha(text), 'size': len(text),
                                                                               'mode': 0o644}} if files and t.endswith('a')
                     else {}} for t in reused}
        metadata = {'stage_cache': {'reused': {t: {'from': str(self.old)} for t in reused}}}
        return build_parallel.early_plan(STAGE, DEPS, set(passed), self.run, metadata, plans)

    def test_the_plan_names_the_stored_files_and_when_it_waits(self):
        plan, why = self.plan()
        self.assertEqual(why, '')
        self.assertEqual(plan['waiting'], list(TOWNS))
        self.assertEqual(plan['files']['chim-town-a/residents.json']['sha256'], sha(residents('A')))
        self.assertIsNone(plan['files']['chim-town-b/residents.json']['source'])   # the town writes none
        self.assertEqual(self.plan(passed=())[1], 'waits for census')
        self.assertEqual(self.plan(reused=('chim-town-a',))[1], 'chim-town-b runs in this build (no reuse plan)')
        self.assertEqual(self.plan(passed=('census',) + TOWNS)[1], 'every dependency has passed')
        (self.run / 'profile' / 'reuse-fallback').mkdir(parents=True)
        (self.run / 'profile' / 'reuse-fallback' / 'chim-town-a.txt').write_text('refused')
        self.assertEqual(self.plan()[1], 'chim-town-a runs again in this build (its reuse was refused)')
        metadata = {'stage_cache': {'reused': {STAGE: {'from': str(self.old)}}}}
        self.assertEqual(build_parallel.early_plan(STAGE, DEPS, {'census'}, self.run, metadata, {})[1],
                         'taken from an earlier run')

    def test_copies_are_checked_against_their_record(self):
        plan, _ = self.plan()
        folder = self.run / 'profile' / 'early-inputs' / STAGE
        given = build_parallel.copy_early_inputs(plan, folder)
        self.assertEqual(given, {'chim-town-a/residents.json': sha(residents('A')), 'chim-town-b/residents.json': None})
        self.assertEqual((folder / 'chim-town-a' / 'residents.json').read_text(), residents('A'))
        self.assertFalse((folder / 'chim-town-b').exists())
        (self.old / 'chim-town-a' / 'residents.json').write_text(residents('B'))
        with self.assertRaises(ValueError):
            build_parallel.copy_early_inputs(plan, folder)

    def test_firm_problems_by_check_and_by_model_kind(self):
        rows = Path(self.temp.name) / 'outer-hull'
        rows.mkdir()
        run = Path(self.temp.name)

        def record(mode, creature, failing):
            (rows / (STAGE + '.json')).write_text(json.dumps({
                'mode': mode, 'failing': failing, 'models': {'npc/a': {'kind': 'npc', 'verdict': 'changed'},
                                                             'creature/b': {'kind': 'creature', 'verdict': creature}}}))
        hull = ['actor-outer-hull: actor-library: 1 actor model(s) fail the outer-hull check (mode fail): npc/a']
        record('fail', 'unchanged', ['npc/a'])
        self.assertEqual(build_parallel.firm_problems(STAGE, run, hull), [])            # an NPC model: it waits
        self.assertEqual(build_parallel.firm_problems(STAGE, run, ['outdoor-creature-models: 2 missing']),
                         ['outdoor-creature-models: 2 missing'])                          # a creature-only check
        self.assertEqual(build_parallel.firm_problems(STAGE, run, ['frame-sky: x']), [])  # any other check waits
        # the v0.0.72-dev7 form: baselined creature models fail the check in mode ratchet, its stop names one worse
        # model; only the models the stop names count
        record('ratchet', 'unchanged', ['creature/b', 'npc/a'])
        self.assertEqual(build_parallel.firm_models(STAGE, run, 'outer-hull', 'creature'), [])
        self.assertEqual(build_parallel.firm_problems(STAGE, run, hull), [])
        record('fail', 'unchanged', ['creature/b', 'npc/a'])
        self.assertEqual(build_parallel.firm_problems(STAGE, run, hull), hull)
        record('ratchet', 'worse', [])
        self.assertEqual(build_parallel.firm_problems(STAGE, run, hull), hull)
        self.assertEqual(build_parallel.firm_models(STAGE, run, 'outer-hull', 'creature'), ['creature/b'])
        (rows / (STAGE + '.json')).write_text('not a record')
        self.assertEqual(build_parallel.firm_problems(STAGE, run, hull), [])            # no record: it waits


class Reader(unittest.TestCase):
    def test_town_cast_reads_the_copies_its_variable_names(self):
        import actor_library as AL
        env = build_parallel.EARLY_READS[STAGE]['env']
        self.assertIn(env, build_cache.IGNORED_ENV)          # where the copies are: no stage key
        with tempfile.TemporaryDirectory() as tmp:
            run, copies = Path(tmp) / 'run', Path(tmp) / 'copies'
            for folder, ident in ((run, 'In The Run'), (copies, 'Stored Copy')):
                (folder / 'chim-town-x').mkdir(parents=True)
                (folder / 'chim-town-x' / 'residents.json').write_text(residents(ident))
            with patch.dict(os.environ, {env: ''}):
                self.assertEqual(AL.town_cast(run)[0], {'in the run'})
            with patch.dict(os.environ, {env: str(copies)}):
                self.assertEqual(AL.town_cast(run)[0], {'stored copy'})

    def test_the_table_matches_the_real_plan_and_the_reader(self):
        import build
        from test_build_defaults import TOOLS as BUILD_TOOLS, RUN
        args = build.parser().parse_args([])
        args.data_files = Path('/owned/Data Files')
        args.sdk = Path('/sdk')
        with patch('build_jobs.auto_jobs', return_value=4):
            plan = build.commands(args, BUILD_TOOLS, RUN)
        spec = build_parallel.EARLY_READS[STAGE]
        deps = build_parallel.stage_dependencies(plan)[STAGE]
        early = [d for d in deps if d.startswith(spec['from'])]
        self.assertTrue(early)
        self.assertEqual([d for d in deps if d not in early], ['census'])   # the census palette, before every town
        command = [str(part) for part in dict(plan)[STAGE]]
        self.assertEqual(Path(command[command.index('--out') + 1]).name, spec['out'])
        source = (TOOLS / 'actor_library.py').read_text(encoding='utf-8')
        self.assertIn("glob('%s*/%s')" % (spec['from'], spec['files'][0]), source)

    def test_the_towns_choose_only_the_npc_records(self):
        # firm_checks / firm_kinds rest on this: plan() makes the creature meshes, their two-legged flags, scales, the
        # creature plan and the corpses from the master alone; the residents and cast change only the NPC records
        import actor_library as AL
        from test_chim_levelled import MASTER, cell, ref
        master = MASTER + cell('', False, 2, 0, ref(41, 'dead_rat', (2 * 8192.0 + 50.0, 60.0, 0.0)))
        plain = AL.plan(master)
        for town_ids, town_refs in (({'villager'}, None), ({'villager'}, {13}), ({'villager', 'rat'}, {99})):
            other = AL.plan(master, town_ids, town_refs)
            self.assertEqual([other[i] for i in (0, 1, 2, 4, 5)], [plain[i] for i in (0, 1, 2, 4, 5)])
        self.assertNotEqual(AL.plan(master, {'villager'}, {13})[3], plain[3])
        # and main() hands the towns' files to plan() alone (and counts them)
        tree = ast.parse((TOOLS / 'actor_library.py').read_text(encoding='utf-8'))
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
        names = ('residents', 'town_refs')
        reads = [n for n in ast.walk(main) if isinstance(n, ast.Name) and n.id in names and isinstance(n.ctx, ast.Load)]
        calls = [call.func.id for call in ast.walk(main) if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                 for arg in call.args if isinstance(arg, ast.Name) and arg.id in names]
        self.assertEqual(len(reads), len(calls))
        self.assertEqual(set(calls), {'plan', 'len'})


if __name__ == '__main__':
    unittest.main()
