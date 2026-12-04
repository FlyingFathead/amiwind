# SPDX-License-Identifier: GPL-3.0-only
"""The outer-hull check of the build's actor models as a build check (tools/actor_hull_check.py; SEAM-STOP-MODE-FLAG-62,
ACTOR-BAKE-NO-SEAM-STOP-68): the builder's two options and the receipt's block, the models a stage wrote, the
verdict against the baseline in each mode (an unchanged file is never measured; a changed one that fails and is worse
stops a ratchet build; warn prints; fail stops every failing model), the rows file a stage's check writes, the early
checks it is registered as, and the baseline in the repository. Synthetic stage folders and rows, no game files."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import actor_hull_check as A  # noqa: E402
import build_preflight  # noqa: E402

PASS = {'triangles': 100, 'source_triangles': 400, 'extent': [1.0, 1.0, 1.0], 'least_girth': 0.9, 'hull': 1.0,
        'open': 0, 'lost': 0, 'seam_gap': 0.0, 'seam_open': 0.0, 'problems': 0}
FAIL = dict(PASS, least_girth=0.3, open=8, hull=0.95, problems=2)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()[:A.SHA_CHARS]


def actor_library(folder, models):
    """An actor-library output folder: creature-library.json with MODELS {mesh: model bytes}, a corpse and a scaled
    copy beside them, and an NPC library of one model worn by two records."""
    id1 = Path(folder) / 'id1' / 'progs'
    id1.mkdir(parents=True)
    records = {}
    for i, (mesh, raw) in enumerate(sorted(models.items())):
        (id1 / ('c_%d.mdl' % i)).write_bytes(raw)
        records[mesh] = {'model': 'progs/c_%d.mdl' % i, 'method': 'skeletal'}
    (id1 / 'corpse.mdl').write_bytes(b'corpse')
    records['r/guar.nif#corpse'] = {'model': 'progs/corpse.mdl', 'corpse': True}
    records['r/guar.nif@1.2000'] = {'model': 'progs/corpse.mdl'}
    (Path(folder) / 'creature-library.json').write_text(json.dumps({'models': records}), encoding='utf-8')
    (id1 / 'n_1.mdl').write_bytes(b'npc model')
    (Path(folder) / 'npc-library.json').write_text(json.dumps({
        'models': {'01786a68de877ed9': {'model': 'progs/n_1.mdl'}},
        'npcs': {'fargoth': {'key': '01786a68de877ed9'}, 'arrille': {'key': '01786a68de877ed9'}}}), encoding='utf-8')


def residents(folder, models):
    """A room batches output folder: scene/room-batches-residents.json with MODELS {record id: model bytes}."""
    id1 = Path(folder) / 'id1' / 'progs'
    id1.mkdir(parents=True)
    records = {}
    for i, (ident, raw) in enumerate(sorted(models.items())):
        (id1 / ('r_%d.mdl' % i)).write_bytes(raw)
        records[ident] = {'model': 'progs/r_%d.mdl' % i, 'appearance': {'id': ident}}
    records['no appearance'] = {'model': 'progs/r_0.mdl'}
    (Path(folder) / 'scene').mkdir()
    (Path(folder) / 'scene' / 'room-batches-residents.json').write_text(json.dumps({'models': records}),
                                                                        encoding='utf-8')


def measurer(rows, calls):
    def run(tasks, data, jobs=None):
        calls.extend(key for key, _, _, _ in tasks)
        return {key: (rows.get(key), None if key in rows else 'ValueError: not readable')
                for key, _, _, _ in tasks}
    return run


class Options(unittest.TestCase):
    def setUp(self):
        self.saved = {k: os.environ.get(k) for k in (A.ENV, A.MESH_SEAM_ENV)}

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def parse(self, *argv):
        import argparse
        p = argparse.ArgumentParser()
        A.add_options(p)
        return p.parse_args(list(argv))

    def test_the_default_build_sets_nothing_and_runs_the_ratchet(self):
        os.environ.pop(A.ENV, None)
        os.environ[A.MESH_SEAM_ENV] = 'warn'
        record = A.export(self.parse())
        self.assertNotIn(A.ENV, os.environ)
        self.assertEqual(os.environ[A.MESH_SEAM_ENV], 'warn')
        self.assertEqual((record['actor_hull_stop'], record['mesh_seam_stop']), ('ratchet', 'warn'))
        self.assertEqual(A.mode(), 'ratchet')
        self.assertEqual(record['actor_hull_baseline']['file'], 'config/outer-hull-baseline.json')

    def test_the_options_win_over_the_environment(self):
        os.environ[A.ENV] = 'warn'
        os.environ[A.MESH_SEAM_ENV] = 'warn'
        record = A.export(self.parse('--actor-hull-stop', 'ratchet', '--mesh-seam-stop', 'ratchet'))
        self.assertNotIn(A.ENV, os.environ)              # the default mode: the variable removed
        self.assertEqual(os.environ[A.MESH_SEAM_ENV], 'ratchet')
        self.assertEqual(record['actor_hull_stop'], 'ratchet')
        A.export(self.parse('--actor-hull-stop', 'fail'))
        self.assertEqual((os.environ[A.ENV], A.mode()), ('fail', 'fail'))

    def test_an_unknown_mode_is_refused(self):
        os.environ[A.ENV] = 'loose'
        with self.assertRaises(ValueError):
            A.mode()
        with self.assertRaises(SystemExit):
            with mock.patch('sys.stderr'):
                self.parse('--actor-hull-stop', 'loose')

    def test_the_builder_takes_the_options_and_records_them(self):
        text = (ROOT / 'tools' / 'build.py').read_text(encoding='utf-8')
        self.assertIn('actor_hull_check.add_options(p)', text)
        start = text.index('def export_option_environment(')
        body = text[start:text.index('\ndef ', start + 10)]
        self.assertLess(body.index('apply_shipped_bake_defaults()'), body.index('actor_hull_check.export(args)'))
        self.assertIn('"seam_checks": __import__(\'actor_hull_check\').record(args)', text)


class Worse(unittest.TestCase):
    def test_a_passing_model_is_never_worse(self):
        self.assertEqual(A.worse(dict(PASS, least_girth=0.81), dict(PASS, least_girth=0.95)), [])

    def test_a_failing_model_worse_than_its_row(self):
        reasons = A.worse(FAIL, dict(FAIL, open=0, hull=0.99, least_girth=0.5))
        self.assertEqual(len(reasons), 3)
        self.assertIn('new open edges 8 (baseline 0)', reasons)

    def test_a_failing_model_within_the_margins_is_not_worse(self):
        self.assertEqual(A.worse(FAIL, dict(FAIL, least_girth=0.31, hull=0.952)), [])

    def test_the_box_and_the_lost_pieces_and_the_seams(self):
        reasons = A.worse(dict(FAIL, extent=[0.9, 1.0, 1.0], lost=2, seam_open=0.4),
                          dict(FAIL, extent=[0.99, 1.0, 1.0], lost=0, seam_open=0.1))
        self.assertEqual(len(reasons), 3)

    def test_the_summary_keeps_numbers_only(self):
        row = dict(FAIL, lost=['Tri Claw 1'], problems=['girth', 'open'], girth={'bip01 l calf': 0.3},
                   open_at=[[0, 0, 0]], tear=0.1)
        out = A.summary(row)
        self.assertEqual((out['lost'], out['problems']), (1, 2))
        self.assertNotIn('girth', out)
        self.assertNotIn('open_at', out)


class Models(unittest.TestCase):
    def test_the_actor_library_creatures_and_npc_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            actor_library(tmp, {'r/guar.nif': b'guar', 'r/alit.nif': b'alit'})
            found = A.stage_models(tmp, 'actor-library')
        self.assertEqual([(k, kind) for k, kind, _, _ in found],
                         [('creature/r/alit.nif', 'creature'), ('creature/r/guar.nif', 'creature'),
                          ('npc/01786a68de877ed9', 'npc')])
        self.assertEqual(found[2][3], {'ident': 'arrille'})       # the first record that wears it

    def test_the_room_residents_with_their_appearance(self):
        with tempfile.TemporaryDirectory() as tmp:
            residents(tmp, {'fargoth': b'f', 'jiub': b'j'})
            found = A.stage_models(tmp, 'chim-room-batches')
        self.assertEqual([k for k, _, _, _ in found], ['resident/fargoth', 'resident/jiub'])
        self.assertEqual(found[0][3], {'appearance': {'id': 'fargoth'}})

    def test_a_stage_without_actor_records_has_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(A.stage_models(tmp, 'chim-town-seyda'), [])


class Verdict(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / 'actor-library'
        actor_library(self.folder, {'r/guar.nif': b'guar now', 'r/alit.nif': b'alit', 'r/rat.nif': b'rat'})
        self.baseline = {'format': 1, 'release': 'v0.0.67', 'models': {
            'actor-library/creature/r/alit.nif': {'sha256': sha(b'alit'), 'row': FAIL},       # unchanged
            'actor-library/creature/r/guar.nif': {'sha256': sha(b'guar then'), 'row': dict(FAIL, open=0)}}}

    def tearDown(self):
        self.tmp.cleanup()

    def judge(self, check_mode, rows):
        calls = []
        problems, record = A.judge('actor-library', self.folder, '/data', check_mode, self.baseline,
                                   log=lambda *a, **k: None, measurer=measurer(rows, calls))
        return problems, record, calls

    def test_ratchet_measures_only_the_changed_baselined_model_and_stops_on_it(self):
        problems, record, calls = self.judge('ratchet', {'creature/r/guar.nif': FAIL})
        self.assertEqual(calls, ['creature/r/guar.nif'])
        self.assertEqual(len(problems), 1)
        self.assertIn('creature/r/guar.nif: new open edges 8 (baseline 0)', problems[0])
        self.assertEqual(record['models']['creature/r/alit.nif']['verdict'], 'unchanged')
        self.assertEqual(record['models']['creature/r/rat.nif']['verdict'], 'not in the baseline')
        self.assertEqual(record['models']['creature/r/guar.nif']['verdict'], 'worse')

    def test_a_changed_model_that_passes_or_is_no_worse_goes_on(self):
        for row in (PASS, dict(FAIL, open=0)):
            problems, _, _ = self.judge('ratchet', {'creature/r/guar.nif': row})
            self.assertEqual(problems, [])

    def test_warn_prints_the_same_verdict_and_stops_nothing(self):
        problems, record, _ = self.judge('warn', {'creature/r/guar.nif': FAIL})
        self.assertEqual(problems, [])
        self.assertEqual(len(record['worse']), 1)

    def test_fail_measures_every_model_without_a_row_and_stops_every_failing_one(self):
        problems, record, calls = self.judge('fail', {'creature/r/guar.nif': FAIL, 'creature/r/rat.nif': FAIL,
                                                      'npc/01786a68de877ed9': PASS})
        self.assertEqual(sorted(calls), ['creature/r/guar.nif', 'creature/r/rat.nif', 'npc/01786a68de877ed9'])
        text = ' '.join(problems)
        self.assertIn('worse than their row', text)
        self.assertIn('2 actor model(s) fail the outer-hull check (mode fail): creature/r/alit.nif, '
                      'creature/r/rat.nif', text)

    def test_a_model_the_check_cannot_read_is_listed_never_a_stop(self):
        problems, record, _ = self.judge('ratchet', {})
        self.assertEqual(problems, [])
        self.assertEqual(list(record['unread']), ['creature/r/guar.nif'])
        problems, record, _ = self.judge('fail', {'creature/r/rat.nif': PASS, 'npc/01786a68de877ed9': PASS})
        self.assertEqual(list(record['unread']), ['creature/r/guar.nif'])
        self.assertFalse(any('could not read' in p for p in problems))
        self.assertTrue(any('creature/r/alit.nif' in p for p in problems))      # the failing baselined model


class EarlyChecks(unittest.TestCase):
    def test_registered_after_every_actor_stage_and_on_stored_output(self):
        rows = {phase for name, phase, target in build_preflight.EARLY_CHECKS if name == 'actor-outer-hull'}
        self.assertEqual(rows, {'stored'} | {build_preflight.AFTER + s for s in A.STAGES})

    def test_after_writes_the_verdicts_into_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'
            actor_library(run / 'actor-library', {'r/guar.nif': b'guar'})
            (run / 'build-state.json').write_text(json.dumps({'data_files': tmp}), encoding='utf-8')
            context = build_preflight.EarlyContext('after:actor-library', run=run, steps=['actor-library'],
                                                   log=lambda *a, **k: None)
            empty = {'format': 1, 'models': {}}
            with mock.patch.object(A, 'load_baseline', return_value=empty):
                self.assertEqual(A.after(context), [])
            record = json.loads((run / 'outer-hull' / 'actor-library.json').read_text(encoding='utf-8'))
        self.assertEqual(record['counts'], {'not in the baseline': 2})
        self.assertEqual(record['mode'], 'ratchet')

    def test_stored_checks_a_stage_taken_from_an_earlier_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            older = Path(tmp) / 'older'
            residents(older / 'chim-room-batches', {'fargoth': b'f'})
            context = build_preflight.EarlyContext('stored', reused={'chim-room-batches': older},
                                                   steps=['chim-room-batches', 'image'], log=lambda *a, **k: None)
            context.data_files = tmp
            base = {'format': 1, 'release': 'v0.0.67', 'models': {
                'chim-room-batches/resident/fargoth': {'sha256': sha(b'then'), 'row': dict(FAIL, open=0)}}}
            calls = []
            with mock.patch.object(A, 'load_baseline', return_value=base), \
                    mock.patch.object(A, 'measure', measurer({'resident/fargoth': FAIL}, calls)):
                problems = A.stored(context)
        self.assertEqual(calls, ['resident/fargoth'])
        self.assertEqual(len(problems), 1)
        self.assertIn('the chim-room-batches output this build takes from older', problems[0])


class TheBaseline(unittest.TestCase):
    def test_the_repository_baseline_reads_and_names_its_release(self):
        base = A.load_baseline()
        self.assertEqual(base['format'], 1)
        self.assertTrue(base['release'])
        creatures = [k for k in base['models'] if k.startswith('actor-library/creature/')]
        self.assertGreater(len(creatures), 50)
        for key, entry in base['models'].items():
            self.assertEqual(len(entry['sha256']), A.SHA_CHARS, key)
            self.assertTrue(set(A.ROW_FIELDS) <= set(entry['row']), key)
        # the cliff racer, baked whole (the look book's page CLIFF-RACER-WHOLE), passes in the baseline
        self.assertEqual(base['models']['actor-library/creature/r/cliffracer.nif']['row']['problems'], 0)

    def test_a_missing_baseline_is_empty_not_an_error(self):
        self.assertEqual(A.load_baseline(Path(tempfile.gettempdir()) / 'no-such-baseline.json')['models'], {})


if __name__ == '__main__':
    unittest.main()
