# SPDX-License-Identifier: GPL-3.0-only
"""CHIM-LONG-UNITS-SIDE-BY-SIDE-67, CHIM-STAIR-UNIT-MADE-PER-FRAME-72: the stair collision units of the outdoor
converter's areas go to the stage's workers together, each once, longest first.

Before: each area (a region frame or a town) was prepared on one worker and made its own stair collision units one
after another (chim.build.gated_mesh_units), and areas that share a model each made the same unit at the same time
(the v0.0.71 build from scratch: Solstheim's eight glacier frames each made the same 54-minute unit, and the stage
ended on the last of them on one core). Now an area that finds one of its units not stored stops after its plain
meshes and their gate and hands its units back; chim.build.prepare_areas_parallel sends every distinct unit to the
workers once, before any other job, longest first (build_parallel.growing_map), and prepares the area again once its
units are stored. The units, their keys and the world files stay the same; these tests pin the order the pool gets
the jobs in, and the cost history the next build orders them by (BUILD-POOL-COST-HISTORY-NEVER-WRITTEN-72)."""
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]


def plain_environment(folder):
    """os.environ without the scheduler's allowance (a pool of exactly the asked size) and with the cost history in
    FOLDER (never a build's own)."""
    import build_parallel
    environment = {k: v for k, v in os.environ.items()
                   if k not in (build_parallel.ALLOWANCE_ENV, build_parallel.BUDGET_ENV, 'AMIWIND_BUILD_JOBS')}
    environment['AMIWIND_COST_HISTORY'] = str(folder)
    return mock.patch.dict(os.environ, environment, clear=True)


class GrowingMapTests(unittest.TestCase):
    """build_parallel.growing_map: the lowest key first, ties in the order added, and units the caller adds while it
    runs are handed out too."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_one_worker_runs_the_lowest_key_first_and_takes_units_added_on_the_way(self):
        from build_parallel import growing_map
        ran = []

        def work(item):
            ran.append(item)
            return item.upper()
        queue = [((2,), 'b'), ((1,), 'a'), ((2,), 'c')]
        got = []
        with plain_environment(self.tmp.name):
            for item, result in growing_map(work, queue, 1):
                got.append((item, result))
                if item == 'a':
                    queue.append(((0,), 'z'))       # a unit added while the map runs: before the rest
        self.assertEqual(ran, ['a', 'z', 'b', 'c'])
        self.assertEqual(got, [('a', 'A'), ('z', 'Z'), ('b', 'B'), ('c', 'C')])
        self.assertEqual(queue, [])

    def test_a_pool_hands_back_every_unit_once_including_the_added_ones(self):
        from build_parallel import growing_map
        queue = [((0, -n), -n) for n in range(1, 7)]
        got = []
        with plain_environment(self.tmp.name):
            for item, result in growing_map(abs, queue, 2):
                got.append((item, result))
                if item == -6:
                    queue.extend([((0, 0), -7), ((0, 0), -8)])
        self.assertEqual(sorted(got), sorted((-n, n) for n in range(1, 9)))

    def test_an_empty_queue_ends_at_once(self):
        from build_parallel import growing_map
        with plain_environment(self.tmp.name):
            self.assertEqual(list(growing_map(abs, [], 1)), [])
            self.assertEqual(list(growing_map(abs, [], 2)), [])


MODELS = {'U': {'source': 'meshes/x/Big.nif', 'triangles': 900},
          'V': {'source': 'meshes/x/small.nif', 'triangles': 30}}


class AreaUnitsTests(unittest.TestCase):
    """chim.build.prepare_areas_parallel with stand-ins for one area (_prepare_area_task) and one stair collision unit
    (mesh_units_with_method2): which job the workers get when."""
    UNITS = {'rcp1_p1': ['U'], 'rcp2_p1': ['U', 'V'], 'rcp3_p1': []}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name) / 'item-costs'
        self.history.mkdir()
        (self.history / 'chim-region-frames.json').write_text(json.dumps(
            {'format': 'AmiWind item costs 1', 'seconds': {'rcp1_p1': 10.0, 'rcp2_p1': 50.0, 'rcp3_p1': 100.0}}),
            encoding='utf-8')
        (self.history / 'chim-mesh-stair-units.json').write_text(json.dumps(
            {'format': 'AmiWind item costs 1', 'seconds': {'meshes/x/big.nif': 600.0}}), encoding='utf-8')
        self.events, self.stored, self.first, self.gap = [], set(), set(), False
        self.now = 0.0          # the stand-in clock: an area pass 1 s, unit U 100 s, unit V 10 s

    def tearDown(self):
        self.tmp.cleanup()

    def area_task(self, task, defer=False):
        """An area: two plain meshes, then its stair collision units (UNITS); DEFER: it stops before units not stored."""
        town = task[0]
        self.now += 1.0
        units = self.UNITS[town]
        missing = [u for u in units if u not in self.stored]
        sections = [{'section': 'meshes', 'seconds': 1.0, 'cpu_seconds': 1.0}]
        again = town in self.first
        # three plain meshes, one of them stored before: the second pass reads all three back
        plain = {'built': 0, 'reused': 3} if again else {'built': 2, 'reused': 1}
        if defer and missing:
            self.first.add(town)
            self.events.append(('first pass', town))
            return None, [(u, (0, MODELS[u], {}, 'archive', {})) for u in missing], sections, {'mesh': plain}, None
        for u in missing:                               # made on the area's own worker, one after another
            self.events.append(('unit', u))
            self.stored.add(u)
        self.events.append(('area', town))
        stats = {'mesh': plain}
        if units:
            stats['mesh-stair'] = {'built': len(missing), 'reused': len(units) - len(missing)}
        return ({'frame': town}, {'town': town}, {}, 1), [], sections, stats, None

    def make_units(self, kind, items, worker, jobs, cache):
        """The stair collision unit: made and stored once (a key gap: made, not stored)."""
        for fp, _ in items:
            self.events.append(('unit', fp))
            self.now += 100.0 if fp == 'U' else 10.0
            if self.gap:
                cache.stats.setdefault(kind, {})['key_gap'] = 1
            else:
                self.stored.add(fp)
        cache.count(kind, len(items), 0)
        return [object() for _ in items]

    def run_world(self, jobs=1, pool=None):
        import chim.build as B
        generated = {t: {'town': {'id': t}} for t in ('rcp1_p1', 'rcp2_p1', 'rcp3_p1')}
        try:
            import stair_mesh  # noqa: F401  (the unit's worker the stage names; never run here)
        except ImportError:
            self.skipTest('needs numpy and scipy (stair_mesh)')
        cache = B.UnitCache(Path(self.tmp.name) / 'units')     # a cache folder: units are shared through it
        timer = B.Timer()
        clock = types.SimpleNamespace(monotonic=lambda: self.now, perf_counter=lambda: self.now)
        patches = [mock.patch.object(B, '_prepare_area_task', self.area_task),
                   mock.patch.object(B, 'mesh_units_with_method2', self.make_units),
                   mock.patch.object(B, 'time', clock)]
        if pool is not None:
            patches.append(mock.patch('build_parallel.growing_map', pool))
        with plain_environment(self.history):
            for patch in patches:
                patch.start()
            try:
                result = B.prepare_areas_parallel(list(generated), generated, None, Path(self.tmp.name), b'', None,
                                                  jobs, cache, timer, None, (), True, set(), None)
            finally:
                for patch in reversed(patches):
                    patch.stop()
        return result, cache, timer

    @staticmethod
    def side_by_side(function, queue, jobs=None):
        """growing_map with as many workers as jobs: everything queued starts before any result comes back."""
        while queue:
            batch = sorted(queue, key=lambda entry: entry[0])
            queue.clear()
            done = [(item, function(item)) for _, item in batch]
            yield from done

    def test_one_worker_makes_units_before_the_areas_not_started_and_longest_first(self):
        result, cache, timer = self.run_world()
        self.assertEqual(self.events, [
            ('area', 'rcp3_p1'),                       # the longest area first (its seconds in the history)
            ('first pass', 'rcp2_p1'),                 # stops before its two stair collision units
            ('unit', 'U'), ('unit', 'V'),              # they go out before any other job, the longest first
            ('area', 'rcp2_p1'),                       # prepared again before the area not started yet
            ('area', 'rcp1_p1')])                      # finds U stored
        self.assertEqual(list(result), ['rcp1_p1', 'rcp2_p1', 'rcp3_p1'])           # in the stage's area order
        self.assertEqual(result['rcp2_p1'], ({'frame': 'rcp2_p1'}, {'town': 'rcp2_p1'}, {}, 1))

    def test_a_unit_two_areas_share_is_made_once(self):
        result, cache, timer = self.run_world(jobs=3, pool=self.side_by_side)
        self.assertEqual(self.events, [
            ('area', 'rcp3_p1'), ('first pass', 'rcp2_p1'), ('first pass', 'rcp1_p1'),
            ('unit', 'U'), ('unit', 'V'),              # U once, though both areas wait for it
            ('area', 'rcp2_p1'), ('area', 'rcp1_p1')])
        self.assertEqual(list(result), ['rcp1_p1', 'rcp2_p1', 'rcp3_p1'])
        # counted as made once and read back once; an area's plain meshes are counted once, as in one pass
        self.assertEqual(cache.stats['mesh'], {'built': 6, 'reused': 3})
        self.assertEqual(cache.stats['mesh-stair'], {'built': 2, 'reused': 1})
        sections = {s['section'] for s in timer.sections}
        self.assertIn('stair collision unit (mesh-stair meshes/x/Big.nif)', sections)
        self.assertIn('meshes (rcp2_p1)', sections)

    def test_the_times_are_recorded_for_the_next_build(self):
        self.run_world(jobs=3, pool=self.side_by_side)
        frames = json.loads((self.history / 'chim-region-frames.json').read_text(encoding='utf-8'))['seconds']
        # an area: both its passes and the longest unit it waited for (its path through the phase), so the next
        # build sends the areas with long units out first
        self.assertEqual(frames, {'rcp1_p1': 102.0, 'rcp2_p1': 102.0, 'rcp3_p1': 1.0})
        units = json.loads((self.history / 'chim-mesh-stair-units.json').read_text(encoding='utf-8'))['seconds']
        self.assertEqual(units, {'meshes/x/big.nif': 100.0, 'meshes/x/small.nif': 10.0})

    def test_a_unit_that_cannot_be_stored_leaves_the_areas_to_make_their_own(self):
        self.gap = True
        result, cache, timer = self.run_world(jobs=3, pool=self.side_by_side)
        self.assertEqual(list(result), ['rcp1_p1', 'rcp2_p1', 'rcp3_p1'])
        self.assertEqual([e for e in self.events if e[0] == 'area'],
                         [('area', 'rcp3_p1'), ('area', 'rcp2_p1'), ('area', 'rcp1_p1')])

    def test_without_a_cache_folder_every_area_makes_its_own_as_before(self):
        import chim.build as B
        self.assertFalse(B.stored_units(B.UnitCache(None), 'mesh-stair', ['ab12']))
        seen = []

        def task(task, defer=False):
            seen.append(defer)
            return self.area_task(task, defer)
        generated = {t: {'town': {'id': t}} for t in self.UNITS}
        with plain_environment(self.history), mock.patch.object(B, '_prepare_area_task', task):
            result = B.prepare_areas_parallel(list(generated), generated, None, Path(self.tmp.name), b'', None, 1,
                                              B.UnitCache(None), B.Timer(), None, (), True, set(), None)
        self.assertEqual(list(result), list(generated))
        self.assertEqual(seen, [False, False, False])
        self.assertNotIn('first pass', [e[0] for e in self.events])


class StoredUnitsTests(unittest.TestCase):
    """chim.build.stored_units: a unit is stored under its key or a form run_units falls back to, judged by the file."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_key_and_its_fallback_forms(self):
        import chim.build as B

        class Key(str):
            reader_code = None
            previous = None
        cache = B.UnitCache(self.tmp.name)
        key = Key('ab12' * 16)
        key.previous = 'cd34' * 16
        self.assertFalse(B.stored_units(cache, 'mesh-stair', [key]))
        path = cache._path('mesh-stair', key.previous)
        path.parent.mkdir(parents=True)
        path.write_bytes(b'')
        self.assertTrue(B.stored_units(cache, 'mesh-stair', [key]))
        self.assertFalse(B.stored_units(cache, 'mesh-stair', [key, 'ef56' * 16]))
        self.assertFalse(B.stored_units(cache, 'mesh', [key]))


try:
    import numpy  # noqa: F401
    import scipy  # noqa: F401
    READY = True
except ImportError:
    READY = False


class GatedDeferTests(unittest.TestCase):
    """chim.build.gated_mesh_units DEFER: the plain meshes and their gate run; a stair collision unit not stored yet is
    handed back instead of made on the area's worker."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def area(self, cache, defer):
        from chim import build as cb
        ran, gated = [], []

        def run(kind, items, worker, jobs, cache):
            ran.append((kind, [task[0] for _, task in items]))
            return [('v', 'f', [], [], {'unit': kind}) for _ in items]

        def gate(area, models, prepared, keys, archive, mode, jobs, cache):
            gated.append(sorted(prepared))
            return []
        models = [{'source': 'meshes/x/a.nif'}, {'source': 'meshes/x/b.nif'}, {'source': 'meshes/x/stairs.nif'}]
        items = [(('%02d' % mi) * 32, (mi, models[mi], {}, 'archive', {})) for mi in range(3)]
        with mock.patch.object(cb, 'mesh_result_keys',
                               side_effect=lambda items, prepared, indices, tag=None: {mi: 'key%d' % mi for mi in indices}):
            result = cb.gated_mesh_units('rcp1_p1', items, {2}, models, 'archive', 'table', 1, cache, run=run,
                                         gate=gate, defer=defer)
        return result, ran, gated, items

    def test_a_unit_not_stored_is_handed_back_after_the_plain_gate(self):
        from chim import build as cb
        held = []
        result, ran, gated, items = self.area(cb.UnitCache(self.tmp.name), held)
        self.assertEqual(result, (None, None))
        self.assertEqual(ran, [('mesh', [0, 1])])                 # no stair collision unit made here
        self.assertEqual(gated, [[0, 1]])                         # the plain meshes passed their gate first
        self.assertEqual(held, [items[2]])

    @unittest.skipUnless(READY, 'needs numpy and scipy')
    def test_a_stored_unit_is_read_where_it_was_made_before(self):
        from chim import build as cb
        cache = cb.UnitCache(self.tmp.name)
        path = cache._path('mesh-stair', '02' * 32)
        path.parent.mkdir(parents=True)
        path.write_bytes(b'')
        held = []
        (prepared, keys), ran, gated, _ = self.area(cache, held)
        self.assertEqual(ran, [('mesh', [0, 1]), ('mesh-stair', [2])])
        self.assertEqual(gated, [[0, 1], [2]])
        self.assertEqual(held, [])
        self.assertEqual(sorted(prepared), [0, 1, 2])


if __name__ == '__main__':
    unittest.main()
