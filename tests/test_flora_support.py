# SPDX-License-Identifier: GPL-3.0-only
"""Plants that grow on trees (FLORA-FLOATING-DEV1-66): the seat table, the mesh hosts and the audit's geometry."""
import json
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]

import numpy as np                                   # noqa: E402

import flora_support                                 # noqa: E402
from chim import flora_support_audit as audit        # noqa: E402


class FloraSupportTable(unittest.TestCase):
    def test_shipped_table_loads(self):
        data = json.loads(flora_support.CONFIG.read_text(encoding='utf-8'))
        self.assertEqual(data['format'], 'AmiWind flora support 1')
        seats = flora_support.seats()
        self.assertEqual(len(seats), len(data['seats']))
        for shift in seats.values():
            self.assertEqual(len(shift), 3)
            self.assertLess(max(abs(v) for v in shift), 256)
        for number, reason in flora_support.known_floating().items():
            self.assertTrue(reason.strip(), number)

    def test_mesh_host_is_drawn_as_mesh(self):
        from prepare_world_flora import effective_representation
        host = next(iter(flora_support.mesh_hosts()))
        self.assertEqual(effective_representation({'number': host, 'renderer_policy': 'sprite'}), 'mesh')
        self.assertEqual(effective_representation({'number': 1, 'renderer_policy': 'sprite'}), 'sprite')
        self.assertEqual(effective_representation({'renderer_policy': 'sprite'}), 'sprite')

    def test_supported_plants(self):
        self.assertTrue(audit.is_supported_plant('f\\Flora_BC_Shelffungus_03.NIF'))
        self.assertTrue(audit.is_supported_plant('f/flora_t_shelffungus_01.nif'))
        self.assertFalse(audit.is_supported_plant('f/flora_bc_mushroom_01.nif'))


class Geometry(unittest.TestCase):
    def test_point_triangle_distance(self):
        tri = np.array([[[0, 0, 0], [10, 0, 0], [0, 10, 0]]], float)
        d, p, q = audit.point_triangle_closest(np.array([[1, 1, 3.0]]), tri)
        self.assertAlmostEqual(d, 3.0)
        self.assertTrue(np.allclose(q, [1, 1, 0]))
        d, _, q = audit.point_triangle_closest(np.array([[-2, 0, 0.0]]), tri)        # beyond a corner
        self.assertAlmostEqual(d, 2.0)
        self.assertEqual(audit.point_triangle_closest(np.zeros((1, 3)), np.zeros((0, 3, 3)))[0], math.inf)

    def test_placed_triangles_yaw(self):
        tri = np.array([[[1, 0, 0], [0, 0, 0], [0, 0, 1]]], float)
        out = audit.placed_triangles(tri, (10, 0, 0), 90)
        self.assertTrue(np.allclose(out[0, 0], [10, 1, 0]))

    def test_classify(self):
        base = dict(original_gap=0.2, built_gap=8.0, support_gap=8.0, support_moved=0.0, support_built='f/t@s2')
        self.assertEqual(audit.classify(base, 2.0), 'floating: support reduced away')
        self.assertEqual(audit.classify(dict(base, built_gap=1.0), 2.0), 'seated')
        self.assertEqual(audit.classify(dict(base, support_built='f/t.nif#collision_only@s2'), 2.0),
                         'floating: support drawn as a sprite')
        self.assertEqual(audit.classify(dict(base, original_gap=9.0), 2.0), 'unsupported-in-original')


QUAKE = audit.QUAKE
# the first reported spot (HARVEST-HYPHA-FACIA-FLOATING-65): Seyda Neen, the town frame of cell -2,-9 (centre in
# original units)
# and the fungi 266734/266735 on tree 266728 by the shore, measured on the v0.0.72-dev4 world
SEYDA_CENTRE = np.array([-11264.0 * QUAKE, -71680.0 * QUAKE, 0.0])
SPOT1_AXIS = (-11600.0, -71460.0)


def prism(apothem, axis, n=16, z0=0.0, z1=400.0):
    """A vertical trunk (original units): n side faces `apothem` from the axis, one of them centred on +x."""
    r = apothem / math.cos(math.pi / n)
    tris = []
    for k in range(n):
        a0, a1 = (k - 0.5) * 2 * math.pi / n, (k + 0.5) * 2 * math.pi / n
        p0 = (axis[0] + r * math.cos(a0), axis[1] + r * math.sin(a0))
        p1 = (axis[0] + r * math.cos(a1), axis[1] + r * math.sin(a1))
        tris += [[[*p0, z0], [*p1, z0], [*p1, z1]], [[*p0, z0], [*p1, z1], [*p0, z1]]]
    return np.array(tris, float)


def drawn(tris):
    """Original-unit triangles as the CHIM frame draws them: frame-local Quake units."""
    return np.asarray(tris, float) * QUAKE - SEYDA_CENTRE


def plant(points, axis=SPOT1_AXIS, face=40.0):
    """Plant points given against the trunk's +x face (original units)."""
    return np.asarray(points, float) + np.array([axis[0] + face, axis[1], 0.0])


# a bracket fungus on the face, sticking out of it, and one set into the bark (its centre behind the face it touches);
# heights off the face's diagonal edge, so each line meets one triangle inside
OUTSIDE = [[0, 0, 150], [10, -3, 150], [10, 3, 150], [20, 0, 148], [15, 0, 153]]
INTO_BARK = [[0, 0, 260], [-12, -3, 260], [-12, 3, 260], [-8, 0, 262]]


def gap(points, seat, tris):
    local = np.asarray(points, float) * QUAKE - SEYDA_CENTRE + np.asarray(seat, float) * QUAKE
    return audit.point_triangle_closest(local, tris)[0]


class SeatRule(unittest.TestCase):
    """HARVEST-HYPHA-FACIA-FLOATING-65: a plant that sits on a support in the original sits on the reduced support the
    CHIM world draws: moved along the original's surface normal onto it, a quarter unit short."""

    original = prism(40.0, SPOT1_AXIS)
    reduced = drawn(prism(8.0, SPOT1_AXIS))

    def test_ray_hit(self):
        tri = np.array([[[0, 0, 0], [10, 0, 0], [0, 10, 0]]], float)
        self.assertAlmostEqual(audit.ray_hit(np.array([1.0, 1, 5]), np.array([0.0, 0, -1]), tri), 5.0)
        self.assertIsNone(audit.ray_hit(np.array([1.0, 1, 5]), np.array([0.0, 0, 1]), tri))
        self.assertIsNone(audit.ray_hit(np.array([20.0, 20, 5]), np.array([0.0, 0, -1]), tri))
        self.assertIsNone(audit.ray_hit(np.array([1.0, 1, 5]), np.array([1.0, 0, 0]), tri))

    def test_spot1_plant_goes_along_the_normal_onto_the_reduced_trunk(self):
        pw = plant(OUTSIDE)
        self.assertLess(audit.point_triangle_closest(pw, self.original)[0], 1e-6)     # touches in the original
        self.assertGreater(gap(pw, (0, 0, 0), self.reduced), audit.TOLERANCE)        # floats on today's build
        seat, how = audit.snap_seat(pw, self.original, SEYDA_CENTRE, self.reduced)
        self.assertEqual(how, 'normal')
        # inward along the face's normal (-x), (40 - 8) units less the quarter Quake unit; no height change
        self.assertTrue(np.allclose(seat, [-31.0, 0.0, 0.0], atol=0.01), seat)
        after = gap(pw, seat, self.reduced)
        self.assertLessEqual(after, audit.TOLERANCE)
        self.assertAlmostEqual(after, audit.SHORT, places=3)

    def test_a_cluster_stays_a_cluster(self):
        """Two fungi touching the same face of the original, one with its centre behind the face (266734 beside
        266735 in the first reported spot): the same seat for both, so the cluster keeps its shape on the reduced
        trunk."""
        a = audit.snap_seat(plant(OUTSIDE), self.original, SEYDA_CENTRE, self.reduced)
        b = audit.snap_seat(plant(INTO_BARK), self.original, SEYDA_CENTRE, self.reduced)
        self.assertEqual(a[1], 'normal')
        self.assertEqual(b[1], 'normal')
        self.assertTrue(np.allclose(a[0], b[0], atol=0.01), (a, b))
        self.assertLessEqual(gap(plant(INTO_BARK), b[0], self.reduced), audit.TOLERANCE)

    def test_a_long_or_missing_normal_line_takes_the_nearest_point(self):
        pw = plant(OUTSIDE)
        # beside the plant, a drawn face nearer than the trunk along the normal: the line runs over twice as far
        x0, x1, y = SPOT1_AXIS[0] + 30, SPOT1_AXIS[0] + 50, SPOT1_AXIS[1] + 12
        side = drawn([[[x0, y, 100], [x1, y, 100], [x1, y, 200]], [[x0, y, 100], [x1, y, 200], [x0, y, 200]]])
        seat, how = audit.snap_seat(pw, self.original, SEYDA_CENTRE, np.concatenate([self.reduced, side]))
        self.assertEqual(how, 'closest')
        self.assertLessEqual(gap(pw, seat, np.concatenate([self.reduced, side])), audit.TOLERANCE)
        # the reduced trunk off to the side of the normal line: no drawn face on it
        off = drawn(prism(8.0, (SPOT1_AXIS[0], SPOT1_AXIS[1] + 60)))
        seat, how = audit.snap_seat(pw, self.original, SEYDA_CENTRE, off)
        self.assertEqual(how, 'closest')
        self.assertLessEqual(gap(pw, seat, off), audit.TOLERANCE)

    def test_no_seat_beyond_the_bound(self):
        far = drawn(prism(8.0, (SPOT1_AXIS[0] + 2000, SPOT1_AXIS[1])))
        self.assertIsNone(audit.snap_seat(plant(OUTSIDE), self.original, SEYDA_CENTRE, far))
        self.assertIsNone(audit.snap_seat(plant(OUTSIDE), self.original, SEYDA_CENTRE, np.zeros((0, 3, 3))))


class FrameOfAPlant(unittest.TestCase):
    """HARVEST-HYPHA-FACIA-FLOATING-65: a plant in a cell without its own frame (the cells a town frame covers) is
    measured in the frame that holds it. Looked up by its cell alone, the 101 plants of those cells (the second
    reported spot, cell -2,-8 in Seyda Neen, among them) were never measured."""
    AREAS = [
        # Seyda Neen's town frame (cell -2,-9, 42 x 39 chunks) and the region frame of cell -2,-7 (15 x 15), as the
        # v0.0.72-dev4 world's frame headers give them (original units); the third an illustrative region frame
        dict(index=3, cell=(-2, -9), chunks=42 * 39, box=(-29696.0, 13312.0, -93184.0, -53248.0)),
        dict(index=4, cell=(-2, -7), chunks=225, box=(-19968.0, -4608.0, -60928.0, -45568.0)),
        dict(index=5, cell=(9, 9), chunks=225, box=(-11776.0, 3584.0, -69120.0, -53760.0)),
    ]

    def test_spot2_is_measured_in_the_seyda_neen_frame(self):
        self.assertEqual(audit.frame_candidates((-2, -8), (-13837.1, -61783.3, 611.0), self.AREAS), [3])

    def test_a_cell_with_its_own_frame_takes_it(self):
        self.assertEqual(audit.frame_candidates((-2, -7), (-13000.0, -55000.0, 0.0), self.AREAS), [4])

    def test_the_largest_holding_frame_first(self):
        self.assertEqual(audit.frame_candidates((-1, -9), (-4000.0, -60000.0, 0.0), self.AREAS), [3, 5])

    def test_the_frame_that_owns_the_support(self):
        frames = {3: dict(owned={7}, placed={7, 8}), 5: dict(owned={8}, placed={8})}
        self.assertEqual(audit.choose_frame([3, 5], {'number': 8}, frames.__getitem__), 5)
        self.assertEqual(audit.choose_frame([3, 5], {'number': 9}, frames.__getitem__), 3)
        self.assertEqual(audit.choose_frame([5, 3], {'number': 7}, frames.__getitem__), 3)
        self.assertEqual(audit.choose_frame([3, 5], None, frames.__getitem__), 3)


class ReportedSpots(unittest.TestCase):
    """The shipped table for the two reported spots: their trees are drawn as meshes, and no fungus of theirs is
    excused."""

    def test_spot_trees_are_drawn_as_meshes(self):
        from prepare_world_flora import effective_representation
        for tree in (266728, 266627):          # spot 1 (cell -2,-9) and spot 2 (cell -2,-8)
            self.assertIn(tree, flora_support.mesh_hosts())
            self.assertEqual(effective_representation({'number': tree, 'renderer_policy': 'sprite'}), 'mesh')

    def test_no_fungus_of_the_reported_spots_is_excused(self):
        known = flora_support.known_floating()
        for number in (266734, 266735, 266634, 266635):
            self.assertNotIn(number, known)


class NotPredictedYet(unittest.TestCase):
    """The six fungi whose support no v0.0.72-dev4 world drew (the tilted log 266921, the grass clump 309542) are
    reported, not counted, until the first build that draws those supports measures them; every other fungus stays
    strict, so a floating one stops the build."""
    LOG = {266925, 266926, 266927, 266928, 266929}
    GRASS = {309526}

    def test_exactly_the_six_are_known_floating(self):
        known = flora_support.known_floating()
        self.assertEqual(set(known), self.LOG | self.GRASS)
        for number in self.LOG:
            self.assertIn('266921', known[number])
            self.assertIn('v0.0.72-dev5', known[number])
        for number in self.GRASS:
            self.assertIn('309542', known[number])
            self.assertIn('v0.0.72-dev5', known[number])
        self.assertLessEqual({266921, 309542}, set(flora_support.mesh_hosts()))   # drawn as meshes from dev5


class EarlyCheckAfterChim(unittest.TestCase):
    """The audit is an early check of the builder (tools/build_preflight.py EARLY_CHECKS): it runs the moment the chim
    stage has passed, on RUN/chim-world, as the image step runs it, so a floating fungus stops the build about a minute
    after that stage instead of at the image step's start."""

    def test_registered_after_the_chim_stage(self):
        import build_preflight
        self.assertIn(('flora-support', build_preflight.AFTER + 'chim', 'chim.flora_support_audit:after_chim'),
                      build_preflight.EARLY_CHECKS)

    @staticmethod
    def run_folder(tmp, data=True, world=True):
        run = Path(tmp) / 'run'
        run.mkdir()
        if data:
            (run / 'build-state.json').write_text(json.dumps({'data_files': str(Path(tmp) / 'data')}),
                                                  encoding='utf-8')
        if world:
            index = run / 'chim-world' / 'chim' / 'world.cwi'
            index.parent.mkdir(parents=True)
            index.write_bytes(b'')
        return run

    @staticmethod
    def check(run, stdout='', returncode=0, stderr=''):
        import subprocess
        import build_preflight
        asked, lines = [], []

        def fake(command, **kwargs):
            asked.append(command)
            return subprocess.CompletedProcess(command, returncode, stdout, stderr)
        with mock.patch('subprocess.run', side_effect=fake):
            problems = build_preflight.after_stage_problems('chim', run, log=lines.append)
        return problems, asked, lines

    def test_a_floating_fungus_stops_the_build_after_the_chim_stage(self):
        import tempfile
        out = ('KNOWN flora_bc_shelffungus_03 ref 266925 cell -2,-10 floating: support drawn as a sprite: measured on '
               'v0.0.72-dev5\n'
               'FLOATING flora_bc_shelffungus_03 ref 266634 cell -2,-8 gap 9.1 (original 0.1) support flora_bc_tree_08 '
               'built f/flora_bc_tree_08.nif#collision_only@s1 -> floating: support drawn as a sprite\n'
               'FLORA SUPPORT FAIL: 1 of 735 plants floating (allowed 0), 40.0 s\n')
        with tempfile.TemporaryDirectory() as tmp:
            run = self.run_folder(tmp)
            problems, asked, lines = self.check(run, out, 1)
            data = str(Path(tmp) / 'data')
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith('flora-support: a bracket fungus floats'), problems[0])
        self.assertIn('ref 266634', problems[0])
        command = asked[0]
        self.assertEqual(command[2], str(Path(audit.__file__).resolve()))
        self.assertEqual(command[3], str(run / 'chim-world'))
        self.assertEqual(command[command.index('--data-files') + 1], data)
        self.assertIn('--known-from-config', command)
        self.assertTrue(any('KNOWN' in line and '266925' in line for line in lines))

    def test_known_and_seated_fungi_pass(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            problems, asked, _ = self.check(self.run_folder(tmp), 'FLORA SUPPORT PASS: 0 of 735 plants floating\n', 0)
        self.assertEqual(problems, [])
        self.assertEqual(len(asked), 1)

    def test_no_game_data_no_world_or_a_failed_audit_is_a_problem(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            problems, asked, _ = self.check(self.run_folder(tmp, data=False))
        self.assertEqual(asked, [])
        self.assertIn('no game data folder', problems[0])
        with tempfile.TemporaryDirectory() as tmp:
            problems, asked, _ = self.check(self.run_folder(tmp, world=False))
        self.assertEqual(asked, [])
        self.assertIn('no CHIM world index', problems[0])
        with tempfile.TemporaryDirectory() as tmp:
            problems, _, _ = self.check(self.run_folder(tmp), '', 2, 'Traceback\nValueError: bad index\n')
        self.assertEqual(problems, ['flora-support: the flora support audit stopped (exit 2): ValueError: bad index'])


class TableWriter(unittest.TestCase):
    def rows(self):
        support = lambda n, model: dict(number=n, id=model.split('/')[-1].split('.')[0], model=model)  # noqa: E731
        return [
            dict(number=1, cell=[-2, -8], original_gap=0.1, verdict='floating: support drawn as a sprite',
                 support=support(11, 'f/flora_bc_tree_08.nif')),
            dict(number=2, cell=[-3, -10], original_gap=0.1, verdict='floating: support not placed',
                 support=support(12, 'f/flora_bc_grass_01.nif')),
            dict(number=3, cell=[0, 0], original_gap=0.1, verdict='floating: support drawn as a sprite',
                 support=support(13, 'x/ex_rock_01.nif')),           # not a plant model: no flora route draws it
            dict(number=4, cell=[0, 0], original_gap=5.0, verdict='floating: support drawn as a sprite',
                 support=support(14, 'f/flora_bc_tree_02.nif')),     # did not touch it in the original
            dict(number=5, cell=[0, 0], original_gap=0.1, verdict='seated', support=support(15, 'f/t.nif')),
            dict(number=6, cell=[0, 0], original_gap=0.1, verdict='floating: support reduced away',
                 support=support(16, 'f/t.nif')),
        ]

    def test_hosts_needed(self):
        self.assertEqual([audit.host_needed(r)['number'] if audit.host_needed(r) else None for r in self.rows()],
                         [11, 12, None, None, None, None])

    def test_write_config(self):
        import tempfile
        old = {'format': 'AmiWind flora support 1', 'about': 'x',
               'seats': [{'reference': 6, 'shift': [1.0, 0.0, 0.0]}, {'reference': 5, 'shift': [0.0, 2.0, 0.0]}],
               'mesh_hosts': [{'reference': 99, 'id': 'flora_bc_tree_08', 'cell': [-2, -9], 'plant': 98}],
               'known_floating': [{'reference': 6, 'reason': 'still floats'}, {'reference': 5, 'reason': 'seated now'}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'flora-support.json'
            path.write_text(json.dumps(old), encoding='utf-8')
            with mock.patch('builtins.print'):
                audit.write_config(path, self.rows())
            new = json.loads(path.read_text(encoding='utf-8'))
            again = path.read_bytes()
            with mock.patch('builtins.print'):
                audit.write_config(path, self.rows())
            self.assertEqual(path.read_bytes(), again)                             # byte-stable
        self.assertEqual(new['seats'], sorted(old['seats'], key=lambda s: s['reference']))
        self.assertEqual([h['reference'] for h in new['mesh_hosts']], [11, 12, 99])
        self.assertEqual(new['known_floating'], [{'reference': 6, 'reason': 'still floats'}])
        self.assertEqual(new['about'], audit.ABOUT)


class MeasuredSeats(unittest.TestCase):
    """The image's measured seats place the harvest catalogues' plants (the seat rule on the build's own world)."""

    def test_plant_shift(self):
        table = flora_support.seats()
        number, shift = next(iter(table.items()))
        self.assertEqual(flora_support.plant_shift(number), shift)
        self.assertEqual(flora_support.plant_shift(number, {number: (1.0, 2.0, 3.0)}), (1.0, 2.0, 3.0))
        self.assertEqual(flora_support.plant_shift(number, {}), shift)
        self.assertIsNone(flora_support.plant_shift(1))
        self.assertEqual(flora_support.plant_shift(1, {1: (0.5, 0.0, 0.0)}), (0.5, 0.0, 0.0))

    def test_measured_seats_reads_the_report(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'flora-support.json'
            self.assertIsNone(flora_support.measured_seats(path))
            path.write_text(json.dumps({'format': flora_support.REPORT_FORMAT,
                                        'seats': {'266734': [58.63, -6.34, 10.55]}}), encoding='utf-8')
            self.assertEqual(flora_support.measured_seats(path), {266734: (58.63, -6.34, 10.55)})
            path.write_text(json.dumps({'format': flora_support.REPORT_FORMAT, 'seats': {'1': [300, 0, 0]}}),
                            encoding='utf-8')
            with self.assertRaises(ValueError):
                flora_support.measured_seats(path)
            path.write_text(json.dumps({'format': 'AmiWind flora support audit 1', 'rows': []}), encoding='utf-8')
            with self.assertRaises(ValueError):
                flora_support.measured_seats(path)

    def test_the_audit_writes_the_report_the_reader_takes(self):
        text = (ROOT / 'tools' / 'chim' / 'flora_support_audit.py').read_text(encoding='utf-8')
        self.assertIn('format=REPORT_FORMAT', text)
        self.assertIn('seats=seats', text)

    def test_the_catalogues_take_the_measured_seats(self):
        import ast
        import inspect
        import harvest_build
        import prepare_harvest_alias
        self.assertIn('seats', inspect.signature(prepare_harvest_alias.catalogue).parameters)
        self.assertIn('seats', inspect.signature(harvest_build.install).parameters)
        self.assertIn('seats', inspect.signature(harvest_build.image_step).parameters)
        self.assertIn('plant_shift(ref[', inspect.getsource(prepare_harvest_alias.catalogue))
        self.assertIn('seats=seats', inspect.getsource(harvest_build.install))
        self.assertIn('seats=seats', inspect.getsource(harvest_build.image_step))
        tree = ast.parse((ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8'))
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'finalize_image')
        calls = [c for c in ast.walk(node) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                 and c.func.id == 'harvest_image_step']
        self.assertEqual(len(calls), 1)
        seats = {k.arg: k.value for k in calls[0].keywords}['seats']
        self.assertEqual(seats.func.id, 'measured_seats')
        self.assertEqual(ast.unparse(seats.args[0]), "out / 'flora-support.json'")


class ImageCheckReport(unittest.TestCase):
    """BUILD-CELL-PROGRESS-UNDECLARED-OUTPUT-67: the image step's flora support check writes flora-support.json into
    the image's own folder. Written into the run folder's root it was outside every declared stage path, and the stages
    running beside the image (cell-progress in the v0.0.67-dev1 build) recorded it as an undeclared output of their
    own, their records refused for reuse."""

    def test_the_measurements_go_into_the_image_folder(self):
        import tempfile
        from types import SimpleNamespace
        from unittest import mock
        import build_aga
        import build_cache
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'build' / 'run'
            out = run / 'image'
            out.mkdir(parents=True)
            args = SimpleNamespace(chim_world=run / 'chim-world', data_files=Path(tmp) / 'data')
            asked = []
            with mock.patch.object(audit, 'main', side_effect=lambda argv: asked.append(argv) or 0), \
                    mock.patch.object(build_aga, 'image_jobs', return_value=2):
                build_aga.flora_support_check(args, out)
            argv = asked[0]
            report = Path(argv[argv.index('--json') + 1])
            self.assertEqual(report, out / 'flora-support.json')
            # under the image stage's declared path (its --out), never an entry of the run folder's root
            image_command = ['python3', 'tools/build_aga.py', 'image', '--out', str(out), '--chim-world',
                             str(args.chim_world)]
            roots = build_cache.output_roots(image_command, run)
            self.assertIn(report.relative_to(run).parts[0], {root.split('/')[0] for root in roots})
            self.assertNotEqual(report.parent, run)

    def test_the_check_runs_once_the_image_folder_is_made(self):
        text = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        body = text[text.index('\ndef image(args):'):]
        self.assertLess(body.index('out=new_output(args.out)'), body.index('flora_support_check(args, out)'))
        self.assertLess(body.index('flora_support_check(args, out)'), body.index("copy_tree(scene/'id1'"))


if __name__ == '__main__':
    unittest.main()
