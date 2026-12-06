# SPDX-License-Identifier: GPL-3.0-only
"""The look book's whole models (tools/whole_model_check.py; docs/lookbook/CLIFF-RACER-WHOLE.md,
CREATURE-RACER-MESH-SPIKE-58, LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72): the builder stops when a model of the cliff racer's
mesh in the actor library is not its source's whole model, whatever route baked it, and no reduction route is ever
given the racer.

Synthetic data, no game files: a closed source mesh (a box, each side a grid), its whole model written as an alias
file, and the form the plain skeletal route gave the racer from v0.0.66-dev3 to v0.0.67-dev2 (on the real racer: 474
of its 965 triangles, every triangle on three vertices of its own, open edges, two pieces): here fewer triangles, every
triangle on vertices of its own, a band taken out so the rest is two pieces with open rims. The poses: the box with
its top half on vertices of its own (a ring of joins at half height) as a two-bone skeletal model with its own
animation table, the ring's copies on one bone (closed in every pose) or on two (a seam that opens only in the poses,
which no measure of the rest frame sees)."""
import ast
import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import build_preflight as bp  # noqa: E402
import whole_model_check as W  # noqa: E402

GEOMETRY = all(importlib.util.find_spec(n) for n in ('scipy', 'PIL'))
RACER = 'r/cliffracer.nif'
RACER_RECORDS = ['cliff racer', 'cliff racer_blighted', 'cliff racer_diseased']
MESH = 'r/box.nif'
MODEL = 'progs/c_box.mdl'


def box_surface(n=4, size=16.0):
    """(points, faces) of a closed box surface, each side a grid of N x N squares of two triangles, on shared
    vertices: 12 N^2 triangles, one piece, no open edge."""
    index, points, faces = {}, [], []

    def vertex(p):
        key = tuple(round(c, 6) for c in p)
        if key not in index:
            index[key] = len(points)
            points.append(p)
        return index[key]
    step = size / n
    for axis in range(3):
        u, v = [a for a in range(3) if a != axis]
        for side in (0.0, size):
            for i in range(n):
                for j in range(n):
                    quad = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        p = [0.0, 0.0, 0.0]
                        p[axis], p[u], p[v] = side, (i + di) * step, (j + dj) * step
                        quad.append(vertex(p))
                    a, b, c, d = quad
                    faces += [(a, b, c), (a, c, d)]
    return np.array(points, float), np.array(faces, int)


def soup(points, faces):
    """Every triangle on three vertices of its own (the plain route's form)."""
    tris = np.asarray(points, float)[np.asarray(faces)]
    return tris.reshape(-1, 3), np.arange(3 * len(tris)).reshape(-1, 3)


def plain_route_form(points, faces):
    """The racer's v0.0.66-dev3 form on the box: the band of the sides between heights 4 and 12 taken out (fewer
    triangles, two pieces, an open rim at each cut) and every triangle on vertices of its own."""
    centre = np.asarray(points, float)[np.asarray(faces)].mean(axis=1)
    keep = ~((centre[:, 2] > 4) & (centre[:, 2] < 12))
    return soup(points, np.asarray(faces)[keep])


def alias(points, faces):
    """An alias model file of one frame (npc_geometry.animated_mdl, the library's model writer)."""
    from PIL import Image
    from npc_geometry import animated_mdl
    return animated_mdl(np.asarray(points, float)[None], np.asarray(faces), np.zeros((len(points), 2), int),
                        Image.new('P', (8, 8)))


def seamed_box(n=4, size=16.0):
    """The box with its top half on vertices of its own: (points, faces, top). The ring at half height has two copies
    of each of its 16 points, one in each half (the joins a source's parts meet on: 114 vertices, 16 joins); TOP marks
    the top half's vertices."""
    points, faces = box_surface(n, size)
    upper = points[faces].mean(axis=1)[:, 2] > size / 2
    ring = np.unique(faces[upper])
    ring = ring[np.isclose(points[ring, 2], size / 2)]
    copy = {int(v): len(points) + k for k, v in enumerate(ring.tolist())}
    faces = faces.copy()
    faces[upper] = [[copy.get(int(v), int(v)) for v in tri] for tri in faces[upper].tolist()]
    points = np.concatenate((points, points[ring]))
    top = np.zeros(len(points), bool)
    top[np.unique(faces[upper])] = True
    return points, faces, top


TABLE = 'progs/k_box.awsk'


def skeletal_box(points, faces, on_child, turns=(30.0, 60.0)):
    """(model bytes, table bytes): a skeletal model (skeletal_actor's writers, as the whole route writes one) with
    POINTS on the root bone and ON_CHILD's on its child, which turns by TURNS degrees about the x axis through the
    origin in the table's frames after the first."""
    import skeletal_actor as S
    from PIL import Image
    frames = 1 + len(turns)
    rot = np.zeros((frames, 2, 4))
    rot[..., 0] = 1.0
    for f, angle in enumerate(turns, 1):
        rot[f, 1] = [np.cos(np.radians(angle) / 2), np.sin(np.radians(angle) / 2), 0.0, 0.0]
    q, p, scale = S.quantise_table(rot, np.zeros((frames, 2, 3)))
    table = S.write_table([-1, 0], {'idle': (0, frames - 1)}, q, p, scale)
    t = S.read_table(table)
    n = len(points)
    bone, second, weight = np.asarray(on_child, int), np.full(n, -1), np.zeros(n)
    posed = np.concatenate([S.skin_many(points, bone, second, weight, points, S.table_world(t, f))
                            for f in range(frames)])
    lo, hi = posed.min(axis=0) - 0.5, posed.max(axis=0) + 0.5
    step = (hi - lo) / 255
    blob, rest_scale = S.write_verts(bone, second, weight, points, points)
    block = S.write_block(TABLE, blob, rest_scale, n, frames, lo, step)
    return S.skeletal_mdl(points, np.asarray(faces), np.zeros((n, 2), int), Image.new('P', (8, 8)), lo, step,
                          block), table


SPEC = {'mesh': MESH, 'records': ['box', 'box_blighted'], 'triangles': 192, 'vertices': 98, 'open_edges': 0,
        'pieces': 1, 'within': 0.5, 'surface': 1.0, 'joins': 0, 'open_joins': 0}
SEAMED = dict(SPEC, vertices=114, joins=16)


def joined(points, top):
    """The top half on the child bone, the ring's top copies on the root bone with their bottom copies."""
    return top & (np.arange(len(points)) < 98)


def parted(points, top):
    """The whole top half on the child bone, the ring's top copies with it: the ring parts when the child turns."""
    return top


def book(spec=SPEC, page_id='CLIFF-RACER-WHOLE', **extra):
    page = dict({'id': page_id, 'title': 'A box drawn whole', 'kind': 'image', 'status': 'active',
                 'register': ['CREATURE-RACER-MESH-SPIKE-58'], 'model': spec}, **extra)
    return {'schema': 1, 'pages': [page]}


def library(folder, models, bases=None, left_out=None, files=None):
    """A creature library folder: its manifest and its model files {path: bytes}."""
    lib = Path(folder) / 'actor-library'
    (lib / 'id1').mkdir(parents=True, exist_ok=True)
    manifest = {'format': 'AmiWind creature library 1', 'models': models,
                'bases': bases if bases is not None else {'box': {'mesh': MESH}, 'box_blighted': {'mesh': MESH}},
                'left_out': left_out or {}}
    (lib / 'creature-library.json').write_text(json.dumps(manifest), encoding='utf-8')
    for path, raw in (files or {}).items():
        (lib / 'id1' / path).parent.mkdir(parents=True, exist_ok=True)
        (lib / 'id1' / path).write_bytes(raw)
    return lib


@unittest.skipUnless(GEOMETRY, 'optional geometry dependencies')
class Measures(unittest.TestCase):
    def setUp(self):
        self.points, self.faces = box_surface()
        patches = [mock.patch.object(W, 'source_mesh', return_value=(self.points, self.faces)),
                   mock.patch.object(W, 'biped_of', return_value=False)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def check(self, models, files, spec=SPEC, **kw):
        lib = library(self.tmp.name, models, files=files, **kw)
        results, problems = W.check_library(lib, '/data', book(spec), log=lambda line: None)
        return results['CLIFF-RACER-WHOLE'], problems

    def test_the_source_box(self):
        self.assertEqual((len(self.faces), len(self.points)), (192, 98))
        self.assertEqual((W.count_open_edges(self.points, self.faces), W.count_pieces(self.points, self.faces)), (0, 1))

    def test_the_whole_model_passes(self):
        res, problems = self.check({MESH: {'model': MODEL, 'scale': 1.0}}, {MODEL: alias(self.points, self.faces)})
        self.assertEqual(problems, [])
        (label, row, found), = res['rows']
        self.assertEqual((row['triangles'], row['vertices'], row['open_edges'], row['pieces']), (192, 98, 0, 1))
        self.assertEqual((row['surface'], row['back'], found), (1.0, 1.0, []))
        self.assertEqual(res['source'], {'triangles': 192, 'vertices': 98, 'open_edges': 0, 'pieces': 1, 'joins': 0})
        self.assertEqual((row['joins'], row['open_joins']), (0, 0))

    def test_the_plain_route_form_stops(self):
        # the old behaviour: the racer baked by the skeletal method's plain route, which did not read the profile
        p, f = plain_route_form(self.points, self.faces)
        res, problems = self.check({MESH: {'model': MODEL, 'scale': 1.0}}, {MODEL: alias(p, f)})
        (label, row, found), = res['rows']
        self.assertEqual((row['triangles'], row['vertices'], row['open_edges'], row['pieces']), (128, 384, 32, 2))
        self.assertLess(row['surface'], 0.75)
        text = '\n'.join(problems)
        for word in ('128 triangles, the whole model has 192', '384 vertices, the whole model has 98',
                     '32 open edges, the whole model has 0', '2 pieces, the whole model has 1',
                     'of the source surface within 0.5 units'):
            self.assertIn(word, text)
        self.assertTrue(all(p.startswith('CLIFF-RACER-WHOLE (actor-library): %s %s: ' % (MESH, MODEL)) for p in problems))

    def test_every_triangle_kept_on_vertices_of_its_own_stops_on_the_vertices(self):
        p, f = soup(self.points, self.faces)
        res, problems = self.check({MESH: {'model': MODEL}}, {MODEL: alias(p, f)})
        (label, row, found), = res['rows']
        self.assertEqual((row['triangles'], row['open_edges'], row['pieces']), (192, 0, 1))
        self.assertEqual(found, ['576 vertices, the whole model has 98'])

    def test_a_spike_stops_on_the_model_surface(self):
        p = self.points.copy()
        p[np.argmax(p[:, 0] + p[:, 1] + p[:, 2])] += 3.0          # one corner pulled 5.2 units out
        res, problems = self.check({MESH: {'model': MODEL}}, {MODEL: alias(p, self.faces)})
        (label, row, found), = res['rows']
        self.assertLess(row['back'], 1.0)
        self.assertGreater(row['back_worst'], 1.0)
        self.assertTrue(any('of the model surface within 0.5 units of the source' in x for x in found), found)

    def test_the_line_is_inclusive(self):
        tri = np.array([[[0, 0, 0], [4, 0, 0], [0, 4, 0]]], float)
        at = tri + [0, 0, 0.5]
        over = tri + [0, 0, 0.5 + 1e-6]
        self.assertEqual(W.surface_share(tri, at, 0.5)[0], 1.0)              # exactly at the line: kept
        self.assertEqual(W.surface_share(tri, over, 0.5)[0], 0.0)            # just past it: not
        self.assertEqual(W.surface_share(tri, tri[:0], 0.5)[:2], (0.0, float('inf')))   # nothing to measure against

    def seamed(self, on_child, turns=(30.0, 60.0), spec=SEAMED, table=True):
        sp, sf, top = seamed_box()
        model, tab = skeletal_box(sp, sf, on_child(sp, top), turns)
        files = {MODEL: model, TABLE: tab} if table else {MODEL: model}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(W, 'source_mesh', return_value=(sp, sf)):
            lib = library(tmp, {MESH: {'model': MODEL}}, files=files)
            results, problems = W.check_library(lib, '/data', book(spec), log=lambda line: None)
        return results['CLIFF-RACER-WHOLE'], problems

    def test_the_seamed_source(self):
        sp, sf, top = seamed_box()
        self.assertEqual((len(sf), len(sp), int(top.sum())), (192, 114, 16 + 41))
        self.assertEqual((W.count_open_edges(sp, sf), W.count_pieces(sp, sf), len(W.copy_pairs(sp)[0])), (0, 1, 16))

    def test_the_joins_stay_closed_in_every_pose(self):
        res, problems = self.seamed(joined)
        self.assertEqual(problems, [])
        (label, row, found), = res['rows']
        self.assertEqual((row['joins'], row['open_joins'], row['drawn_frames']), (16, 0, 3))
        self.assertEqual(res['source']['joins'], 16)
        self.assertEqual(row['posed'], 'every frame of its table %s' % TABLE)

    def test_a_join_that_opens_only_in_the_poses_stops(self):
        # the rest frame is the whole model (every measure of it passes); only the poses part the ring: the form of a
        # copy carried onto another bone than its twin
        res, problems = self.seamed(parted)
        (label, row, found), = res['rows']
        self.assertEqual((row['triangles'], row['vertices'], row['open_edges'], row['pieces'], row['surface'],
                          row['back']), (192, 114, 0, 1, 1.0, 1.0))
        self.assertEqual((row['parted'], row['unproven'], row['parted_frames'], row['gap_frame']), (16, 0, 2, 2))
        self.assertGreater(row['join_gap'], 4.0)
        self.assertEqual(len(found), 1, found)
        self.assertIn('16 of the 16 joins of the source open in the poses the engine draws (every frame of its table '
                      '%s, 3 poses: 2 with an open join' % TABLE, found[0])

    def test_a_join_on_two_bones_is_not_proven_between_frames(self):
        # no frame of this table turns the child bone, so the ring's copies coincide in every whole frame; on two
        # bones they part as soon as the bone moves, which the engine's blend between frames can do: not proven
        res, problems = self.seamed(parted, turns=(0.0,))
        (label, row, found), = res['rows']
        self.assertEqual((row['parted'], row['unproven'], row['open_joins'], row['drawn_frames']), (0, 16, 16, 2))
        self.assertEqual(len(found), 1, found)
        self.assertIn('not proven to stay together', found[0])

    def test_joins_that_cannot_be_posed_are_a_problem(self):
        _res, problems = self.seamed(joined, table=False)
        self.assertIn('not measured (FileNotFoundError', '\n'.join(problems))
        _res, problems = self.seamed(joined, spec=dict(SEAMED, joins=15))
        self.assertIn('the source r/box.nif has 16 joins, the page 15', '\n'.join(problems))
        sp, sf, _top = seamed_box()
        with mock.patch.object(W, 'source_mesh', return_value=(sp, sf)):
            _res, problems = self.check({MESH: {'model': MODEL}}, {MODEL: alias(*soup(sp, sf))}, spec=SEAMED)
        self.assertIn('the joins are not measured: the model has 576 vertices, the source 114', '\n'.join(problems))

    def test_every_model_file_of_the_mesh_is_measured(self):
        whole, broken = alias(self.points, self.faces), alias(*plain_route_form(self.points, self.faces))
        scaled = alias(self.points * 1.25, self.faces)
        models = {MESH: {'model': MODEL, 'mover': 'progs/c_box_m.mdl', 'scale': 1.0},
                  MESH + '@1.2500': {'model': 'progs/c_box_s125.mdl', 'scale': 1.25}}
        files = {MODEL: whole, 'progs/c_box_m.mdl': whole, 'progs/c_box_s125.mdl': scaled,
                 'methods/5/' + MODEL: broken}
        res, problems = self.check(models, files)
        labels = [label for label, _row, _found in res['rows']]
        self.assertEqual(labels, ['%s %s' % (MESH, MODEL), '%s method 5 %s' % (MESH, MODEL),
                                  '%s progs/c_box_m.mdl' % MESH, '%s@1.2500 progs/c_box_s125.mdl' % MESH])
        bad = sorted({p.split(': ')[1] for p in problems})
        self.assertEqual(bad, ['%s method 5 %s' % (MESH, MODEL)])        # only the test build's broken copy

    def test_what_is_not_measured_is_a_problem(self):
        whole = alias(self.points, self.faces)
        cases = [
            ({MESH: {'model': MODEL}}, {}, 'the file is not in the library: not measured'),
            ({}, {}, 'no model of r/box.nif in the library'),
            ({MESH: {'model': MODEL}, MESH + '#dead': {'model': 'progs/c_box_d.mdl'}}, {MODEL: whole},
             'a corpse model of the mesh'),
            ({MESH: {'model': MODEL}}, {MODEL: b'not a model'}, 'not measured'),
        ]
        for models, files, want in cases:
            with self.subTest(want=want), tempfile.TemporaryDirectory() as tmp:
                lib = library(tmp, models, files=files)
                _res, problems = W.check_library(lib, '/data', book(), log=lambda line: None)
                self.assertTrue(any(want in p for p in problems), problems)
        with tempfile.TemporaryDirectory() as tmp:
            lib = library(tmp, {MESH: {'model': MODEL}}, files={MODEL: whole})
            quiet = lambda line: None  # noqa: E731
            self.assertIn('no game data folder', '\n'.join(W.check_library(lib, None, book(), log=quiet)[1]))
            self.assertIn('has no creature-library.json',
                          '\n'.join(W.check_library(Path(tmp) / 'none', '/data', book(), log=quiet)[1]))
            with mock.patch.object(W, 'source_mesh', side_effect=ValueError('no idle group')):
                self.assertIn('not measured (ValueError: no idle group)',
                              '\n'.join(W.check_library(lib, '/data', book(), log=quiet)[1]))

    def test_the_records_must_be_drawn_with_the_mesh(self):
        whole = alias(self.points, self.faces)
        for bases, left, want in (({'box': {'mesh': MESH}}, None, 'the record box_blighted is not in the library'),
                                  ({'box': {'mesh': MESH}, 'box_blighted': {'mesh': 'r/other.nif'}}, None,
                                   'is drawn with r/other.nif'),
                                  (None, {'box': 'ValueError: x'}, 'the record box was left out')):
            with self.subTest(want=want), tempfile.TemporaryDirectory() as tmp:
                lib = library(tmp, {MESH: {'model': MODEL}}, bases=bases, left_out=left, files={MODEL: whole})
                self.assertIn(want, '\n'.join(W.check_library(lib, '/data', book(), log=lambda line: None)[1]))

    def test_the_source_must_have_the_page_triangles(self):
        res, problems = self.check({MESH: {'model': MODEL}}, {MODEL: alias(self.points, self.faces)},
                                   spec=dict(SPEC, triangles=191))
        self.assertIn('the source r/box.nif has 192 triangles, the page 191', '\n'.join(problems))

    def test_the_build_stops_after_the_actor_library(self):
        # the registered check, through the stage scheduler's own call (build_preflight.after_stage_problems)
        checks = [e for e in bp.EARLY_CHECKS if e[0] == 'whole-models']
        for raw, stops in ((alias(self.points, self.faces), False),
                           (alias(*plain_route_form(self.points, self.faces)), True)):
            with self.subTest(stops=stops), tempfile.TemporaryDirectory() as run:
                library(run, {MESH: {'model': MODEL}}, files={MODEL: raw})
                (Path(run) / 'build-state.json').write_text(json.dumps({'data_files': '/owned'}), encoding='utf-8')
                lines = []
                with mock.patch.object(W, 'load_book', return_value=book()):
                    problems = bp.after_stage_problems('actor-library', run, log=lines.append, checks=checks)
                self.assertEqual(bool(problems), stops, problems)
                self.assertTrue(all(p.startswith('whole-models: CLIFF-RACER-WHOLE') for p in problems))
                # the plain form: triangles, vertices, pieces, open edges, the source's surface (its own surface lies
                # on the source: the band is missing, nothing sticks out)
                self.assertIn('Early check whole-models (after:actor-library): %s' % (
                    '5 problems' if stops else 'ok'), '\n'.join(lines))
                W.source_mesh.assert_called_with(Path('/owned'), MESH, False)

    def test_no_option_or_setting_turns_the_stop_into_a_warning(self):
        # the stage scheduler's own call (build_parallel.after_stage_checks) raises on the plain form with the
        # builder's defaults and with every setting the other geometry stops read at its softest (--actor-hull-stop
        # warn sets AMIWIND_ACTOR_HULL_STOP, --mesh-seam-stop warn AMIWIND_MESH_SEAM_STOP): this stop reads none of
        # them, and the problems are the measured ones, not a failure of the check
        import build_parallel
        rows = [e for e in bp.EARLY_CHECKS if e[0] == 'whole-models']
        soft = {'AMIWIND_ACTOR_HULL_STOP': 'warn', 'AMIWIND_MESH_SEAM_STOP': 'warn', 'AMIWIND_NPC_BODY_CHECK': '0',
                'AMIWIND_MEMORY_CHECK': '0'}
        with tempfile.TemporaryDirectory() as run:
            library(run, {MESH: {'model': MODEL}}, files={MODEL: alias(*plain_route_form(self.points, self.faces))})
            (Path(run) / 'build-state.json').write_text(json.dumps({'data_files': '/owned'}), encoding='utf-8')
            for env in ({}, soft):
                with self.subTest(env=sorted(env)), mock.patch.dict(os.environ, env), \
                        mock.patch.object(bp, 'EARLY_CHECKS', rows), \
                        mock.patch.object(W, 'load_book', return_value=book()), mock.patch('builtins.print'):
                    with self.assertRaises(RuntimeError) as caught:
                        build_parallel.after_stage_checks('actor-library', run, {})
                    text = str(caught.exception)
                    self.assertIn('actor-library passed, but the checks after it found 5 problem(s)', text)
                    self.assertIn('whole-models: CLIFF-RACER-WHOLE (actor-library): %s %s: 128 triangles' % (MESH, MODEL),
                                  text)
                    self.assertNotIn('the check itself failed', text)

    def test_the_stored_library_of_an_earlier_run_is_measured(self):
        with tempfile.TemporaryDirectory() as older:
            library(older, {MESH: {'model': MODEL}}, files={MODEL: alias(*plain_route_form(self.points, self.faces))})
            (Path(older) / 'build-state.json').write_text(json.dumps({'data_files': '/owned'}), encoding='utf-8')
            ctx = bp.EarlyContext('stored', reused={'actor-library': older}, steps=['actor-library'],
                                  log=lambda line: None)
            with mock.patch.object(W, 'load_book', return_value=book()):
                problems = W.stored(ctx)
        self.assertTrue(problems and all('(actor-library)' in p for p in problems), problems)


class Wiring(unittest.TestCase):
    def test_registered_early_in_every_phase_that_writes_a_library(self):
        rows = [(n, p, t) for n, p, t in bp.EARLY_CHECKS if n == 'whole-models']
        self.assertEqual(rows, [('whole-models', 'stored', 'whole_model_check:stored'),
                                ('whole-models', 'after:actor-library', 'whole_model_check:after'),
                                ('whole-models', 'after:actor-methods', 'whole_model_check:after')])
        names = [n for n, p, _t in bp.EARLY_CHECKS if p == 'after:actor-library']
        self.assertEqual(names[0], 'whole-models')            # first of the checks on the library: fail fast
        self.assertEqual(W.STAGES, ('actor-library', 'actor-methods'))

    def test_a_library_this_build_makes_is_measured_after_its_stage(self):
        lines = []
        ctx = bp.EarlyContext('stored', steps=['actor-library'], log=lines.append)
        self.assertEqual(W.stored(ctx), [])
        self.assertIn('measured the moment it has passed', lines[0])
        self.assertEqual(W.stored(bp.EarlyContext('stored', steps=['image'])), [])

    def test_no_switch_and_no_warning_mode(self):
        # a measure that does not decide is not a check: no mode, no flag, no setting turns the stop into a report
        tree = ast.parse((ROOT / 'tools' / 'whole_model_check.py').read_text(encoding='utf-8'))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)} | \
            {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
            {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        words = {w for x in names for w in x.casefold().split('_')}
        self.assertFalse(words & {'warn', 'warning', 'warnings', 'mode', 'modes', 'skip', 'allow', 'allowed', 'lenient',
                                  'tolerance', 'soft', 'report_only', 'baseline', 'override', 'overrides'})
        settings = re.findall(r"environ(?:\.get)?\(?\[?'([A-Z_]+)'", (ROOT / 'tools' / 'whole_model_check.py')
                              .read_text(encoding='utf-8'))
        self.assertEqual(set(settings), {'AMIWIND_DATA_FILES'})
        options = [n.args[0].value for n in ast.walk(tree) if isinstance(n, ast.Call)
                   and getattr(n.func, 'attr', '') == 'add_argument' and isinstance(n.args[0], ast.Constant)]
        self.assertEqual(options, ['run', '--data-files', '--stage', '--page', '--out'])

    def test_the_page_must_be_in_the_book(self):
        _res, problems = W.check_library('/none', '/data', {'schema': 1, 'pages': []}, log=lambda line: None)
        self.assertEqual(problems, ['CLIFF-RACER-WHOLE: the look book has no such page with a "model" entry: its '
                                    'whole model is not measured'])
        self.assertEqual(W.REQUIRED_PAGES, ('CLIFF-RACER-WHOLE',))

    def test_a_malformed_model_entry_is_a_problem(self):
        self.assertTrue(W.spec_problems({'id': 'X-Y', 'kind': 'image', 'model': dict(SPEC, pieces=-1)}))
        self.assertTrue(W.spec_problems({'id': 'X-Y', 'kind': 'image', 'model': dict(SPEC, surface=1.5)}))
        self.assertTrue(W.spec_problems({'id': 'X-Y', 'kind': 'session', 'model': SPEC}))
        self.assertTrue(W.spec_problems({'id': 'X-Y', 'kind': 'image', 'model': dict(SPEC, mesh='R/Box.NIF')}))
        self.assertEqual(W.spec_problems({'id': 'X-Y', 'kind': 'image', 'model': SPEC}), [])

    def test_the_racer_page_has_its_numbers(self):
        page = next(p for p in W.load_book()['pages'] if p['id'] == 'CLIFF-RACER-WHOLE')
        self.assertEqual((page['kind'], page['status']), ('image', 'active'))
        self.assertEqual(page['model'], {'mesh': RACER, 'records': RACER_RECORDS, 'triangles': 965, 'vertices': 667,
                                         'open_edges': 0, 'pieces': 1, 'within': 0.5, 'surface': 1.0, 'joins': 244,
                                         'open_joins': 0})
        self.assertEqual(W.spec_problems(page), [])
        files = {c['file'] for c in page['code']}
        self.assertTrue({'tools/creature_library.py', 'tools/creature_whole.py', 'tools/whole_model_check.py'} <= files)
        self.assertIn('LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72', page['register'])


class NoReducerForTheRacer(unittest.TestCase):
    """No reduction route is ever given the racer: every numbered method (tools/seam_methods.py METHODS, whatever it
    holds), every reducer setting (tools/outer_reduce.py MODES) and none sends it anywhere but the whole route."""

    def routes(self, method='skeletal', env=None):
        import actor_units
        import creature_library as L
        import creature_surface
        import pass_cache
        calls = []

        def bake_creatures(tasks, jobs, cache, inputs, log=print, worker=None):
            calls.append((list(tasks), worker))
            return [], 0
        clean = {k: v for k, v in os.environ.items() if k not in ('AMIWIND_ACTOR_METHOD', 'AMIWIND_ACTOR_REDUCER')}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, dict(clean, **(env or {})), clear=True), \
                mock.patch.object(actor_units, 'open_cache', return_value=None), \
                mock.patch.object(actor_units, 'bake_creatures', side_effect=bake_creatures), \
                mock.patch.object(pass_cache, 'source_digest', return_value='0' * 64), \
                mock.patch.object(pass_cache, 'previous_digests', return_value=()), \
                mock.patch.object(pass_cache, 'covered_lines', return_value=[]), \
                mock.patch.object(creature_surface, 'check_library',
                                  return_value={'rows': {}, 'unchecked': {}, 'stops': []}), \
                mock.patch('builtins.print'):
            L.bake('/no-data', b'\0' * 768, {RACER: ['cliff racer'], 'r/guar.nif': ['guar']}, tmp, method=method,
                   scales={RACER: [1.2]})
        return calls

    def assert_whole_route_only(self, calls):
        import creature_whole
        whole = [t for tasks, worker in calls if worker is creature_whole.unit for t in tasks]
        plain = [t for tasks, worker in calls if worker is not creature_whole.unit for t in tasks]
        self.assertEqual([(t[0], t[3]['mesh'], t[5]) for t in whole], [(creature_whole.METHOD, RACER, 1.0)])
        self.assertNotIn(RACER, [t[3]['mesh'] for t in plain])
        self.assertIn('r/guar.nif', [t[3]['mesh'] for t in plain])

    def test_every_numbered_method_leaves_the_racer_whole(self):
        import seam_methods
        self.assert_whole_route_only(self.routes())
        for number in sorted(seam_methods.METHODS):
            with self.subTest(method=number):
                self.assert_whole_route_only(self.routes(env={'AMIWIND_ACTOR_METHOD': str(number)}))

    def test_every_reducer_setting_leaves_the_racer_whole(self):
        import outer_reduce
        for mode in outer_reduce.MODES:
            with self.subTest(reducer=mode):
                self.assert_whole_route_only(self.routes(env={'AMIWIND_ACTOR_REDUCER': mode}))

    def test_the_kf_method_bakes_it_whole_too(self):
        calls = self.routes(method='kf')
        racer = [t for tasks, _w in calls for t in tasks if t[3]['mesh'] == RACER]
        self.assertEqual({t[0] for t in racer}, {'kf'})
        text = (ROOT / 'tools' / 'creature_library.py').read_text(encoding='utf-8')
        body = text[text.index('def bake_kf('):text.index('\ndef ', text.index('def bake_kf(') + 1)]
        self.assertIn("whole=bool((profile or {}).get('whole'))", body)

    @unittest.skipUnless(GEOMETRY, 'optional geometry dependencies')
    def test_a_whole_bake_never_calls_the_reducer(self):
        import creature_library as L
        p, f = box_surface()
        shapes = [{'name': 'body', 'positions': p[None], 'faces': f}]

        def reducer(*args, **kw):
            raise AssertionError('the reducer was given a whole-profile model')
        frames, faces, _uv, _skin, check = L.checked_bake(
            reducer, shapes, [], {}, None, 480, None, whole=True,
            whole_model=lambda s, m, t, pal: (p[None], f, np.zeros((len(p), 2)), None))
        self.assertEqual((len(faces), check['kept_whole']), (192, ['all']))

    def test_the_whole_route_imports_no_reducer(self):
        tree = ast.parse((ROOT / 'tools' / 'creature_whole.py').read_text(encoding='utf-8'))
        modules, aliases, names = set(), {}, set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    modules.add(a.name)
                    aliases[a.asname or a.name] = a.name
            elif isinstance(node, ast.ImportFrom):
                modules.add(node.module)
                names |= {(node.module, a.name) for a in node.names}
        self.assertEqual(modules, {'hashlib', 'numpy', 'mwad.audit', 'prepare_gallery', 'skeletal_actor',
                                   'creature_tables', 'halloween_cast', 'prepare_scenery', 'npc_geometry',
                                   'creature_library', 'time'})
        self.assertEqual({n for m, n in names if m == 'npc_geometry'}, {'shared_vertex_mdl'})
        used = {(aliases[n.value.id], n.attr) for n in ast.walk(tree)
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in aliases}
        reducers = {('skeletal_actor', 'skeletal_from_shapes'), ('skeletal_actor', 'skeletal_resident'),
                    ('creature_tables', 'model'), ('creature_tables', 'seam_model'), ('creature_tables', 'unit'),
                    ('creature_tables', 'library_unit'), ('creature_library', 'bake_skeletal'),
                    ('creature_library', 'bake_kf'), ('creature_library', 'checked_bake'),
                    ('creature_library', '_unit'), ('halloween_cast', 'creature_model')}
        self.assertFalse(used & reducers, used & reducers)

    def test_the_builder_offers_only_methods_that_keep_it_whole(self):
        text = (ROOT / 'tools' / 'actor_library.py').read_text(encoding='utf-8')
        self.assertIn("p.add_argument('--creature-method', choices=('kf', 'skeletal')", text)
        self.assertIn("L.bake(a.data_files, palette, rooms_only, id1, a.jobs, 'skeletal', bipedal)", text)
        methods = (ROOT / 'tools' / 'actor_methods.py').read_text(encoding='utf-8')
        self.assertIn("L.bake(data, palette, meshes, id1, jobs, 'skeletal', bipedal)", methods)

    def test_no_setting_names_the_racer_for_a_reducer(self):
        import creature_whole
        self.assertEqual(creature_whole.whole_meshes({RACER: RACER_RECORDS}), {RACER})
        methods = json.loads((ROOT / 'config' / 'actor-reduction-methods.json').read_text(encoding='utf-8'))
        named = {k.casefold() for k in methods.get('overrides') or {}}
        self.assertFalse(named & {RACER} | (named & set(RACER_RECORDS)))
        # the rooms' resident route (creature_residents, creature_tables.unit) does not read the profile's whole:
        # no racer is placed through it
        rooms = json.loads((ROOT / 'config' / 'interior_creatures.json').read_text(encoding='utf-8'))
        self.assertFalse({k.casefold() for k in rooms['creatures']} & set(RACER_RECORDS))
        self.assertNotIn('cliffracer', json.dumps(rooms).casefold())


if __name__ == '__main__':
    unittest.main()
