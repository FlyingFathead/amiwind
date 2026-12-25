# SPDX-License-Identifier: GPL-3.0-only
"""CHIM visibility units keyed by what their sight lines read (BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76).

Up to v0.0.76-dev3 every visibility unit of a frame held the whole frame's ground, occluders and tops in its key, so
one ground change anywhere in a frame made all of its units again. chim/pvs_reach.py keys each unit by the ground
tiles, occluder cells and chunk tops its sight lines read. These tests decide it on a synthetic 8 x 8 chunk frame:

- a ground change out of a unit's sight keeps its key (the whole-frame key of the form before moves every key);
- a ground change, an occluder or a top in its sight moves it, and a cached build then gives the same rows as one
  without a cache (a key without the tops, kept here as a check, does not: it gives other rows);
- a change of the grain or the frame corner moves every key;
- every ground tile and occluder cell a unit's sight lines read lies in its key's region (traced);
- the rows are the same under both key forms, and the first build with the reach key makes no unit of a frame whose
  inputs did not change (the units of the form before are put together);
- the visibility rows phase counts the chunks of the frames done, and the build's progress record paces the phase
  by them (before, it took one frame's unit line from the log for the stage's counter)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402

from chim import pvs_reach as R  # noqa: E402
from chim import units as U  # noqa: E402
from chim import visibility as V  # noqa: E402
from chim.world import World, chunk_visibility  # noqa: E402

SPAN = 2048.0
STEP = 64.0


def box_points(x0, y0, x1, y1, z1):
    return np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (0.0, z1)], float)


def hills(low=(0.0, 0.0), n=33):
    """Corner heights (rows by y) of rolling ground: low enough to see over, high enough to hide some lines."""
    xs = low[0] + np.arange(n) * STEP
    ys = low[1] + np.arange(n) * STEP
    X, Y = np.meshgrid(xs, ys)
    return 40.0 * np.sin(X / 310.0) * np.cos(Y / 270.0) + 20.0


def raised(heights, x0, x1, y0, y1, dz, low=(0.0, 0.0)):
    """HEIGHTS with the corners inside [x0, x1] x [y0, y1] raised by DZ."""
    h = np.array(heights, float)
    for j in range(h.shape[0]):
        for i in range(h.shape[1]):
            x, y = low[0] + i * STEP, low[1] + j * STEP
            if x0 <= x <= x1 and y0 <= y <= y1:
                h[j, i] += dz
    return h


def triangles_of(heights, low=(0.0, 0.0), material=0):
    """The ground of HEIGHTS as format 0.5 triangles (two per tile, 0-1-2 and 0-2-3)."""
    out = []
    ny, nx = heights.shape[0] - 1, heights.shape[1] - 1
    for j in range(ny):
        for i in range(nx):
            x0, y0 = low[0] + i * STEP, low[1] + j * STEP
            c = [(x0, y0, heights[j, i]), (x0 + STEP, y0, heights[j, i + 1]),
                 (x0 + STEP, y0 + STEP, heights[j + 1, i + 1]), (x0, y0 + STEP, heights[j + 1, i])]
            out.append(([c[0], c[1], c[2]], material))
            out.append(([c[0], c[2], c[3]], material))
    return out


def frame(heights=None, zmax=None, rock=300.0, low=(0.0, 0.0), grain=256, triangles=False, material=0):
    """(world, terrain, by_chunk, variants, visibility): a frame of 8 x 8 chunks of 256 units (or GRAIN) with a
    long wall across its middle, a rock near one corner (its solid ROCK units high) and posts."""
    world = World({'cell': (0, 0), 'centre': (low[0] + SPAN / 2, low[1] + SPAN / 2), 'low': low, 'span': (SPAN, SPAN)},
                  {'grain': grain, 'sector_chunks': 2})
    variants = {'post': {'lo': [-8.0, -8.0, 0.0], 'hi': [8.0, 8.0, 96.0], 'occluders': []},
                'wall': {'lo': [-16.0, -600.0, 0.0], 'hi': [16.0, 600.0, 400.0],
                         'occluders': [box_points(-16.0, -600.0, 16.0, 600.0, 400.0)]},
                'rock': {'lo': [-48.0, -48.0, 0.0], 'hi': [48.0, 48.0, 320.0],
                         'occluders': [box_points(-48.0, -48.0, 48.0, 48.0, rock)]}}
    rows = [('wall', (1024.0, 1024.0)), ('rock', (1900.0, 150.0))] + [
        ('post', (x + 40.0, y + 40.0)) for x in range(0, 2048, 384) for y in range(0, 2048, 512)]
    by_chunk = {c: {'owned': [], 'reach': []} for c in world.order}
    for ref, (variant, (x, y)) in enumerate(rows):
        x, y = x + low[0], y + low[1]
        v = variants[variant]
        box = ((int(x + v['lo'][0]) - 1, int(y + v['lo'][1]) - 1, -1),
               (int(x + v['hi'][0]) + 1, int(y + v['hi'][1]) + 1, int(v['hi'][2]) + 1))
        p = {'ref': ref, 'variant': variant, 'origin': (x, y, 0.0), 'yaw': 0.0, '_box': box,
             '_owner': world.chunk_of(x, y), '_touched': world.touched(*box) | {world.chunk_of(x, y)}}
        by_chunk[p['_owner']]['owned'].append(p)
    pid = 0
    for c in world.order:
        for p in sorted(by_chunk[c]['owned'], key=lambda q: q['ref']):
            p['_pid'] = pid
            pid += 1
            for t in sorted(p['_touched'] - {c}):
                by_chunk[t]['reach'].append(p)
    terrain = {c: {'info': {'zmax': (zmax or {}).get(c, 60.0)}} for c in world.order}
    h = hills(low) if heights is None else heights
    if triangles:
        visibility = {'triangles': triangles_of(h, low, material), 'step': STEP, 'low': low, 'size': (32, 32)}
    else:
        visibility = {'heights': h, 'step': STEP, 'low': low}
    return world, terrain, by_chunk, variants, visibility


def keyed(fixture, form='reach', run=False, cache=None):
    """({'pvs': [(key, sources)], 'pvl': [(key, viewers)]}, rows) of FIXTURE's visibility units in FORM. RUN False:
    the units are not made (empty rows), only their keys taken."""
    taken = {}

    def name(worker):
        return 'pvs' if worker is V.pvs_unit else 'pvl'

    def dummy(worker, items):
        if worker is V.pvs_unit:
            return [{'pairs': [], 'stats': {'pairs_tested': 0, 'pairs_blocked': 0}} for _ in items]
        return [{'visible': {}, 'stats': {'placements_tested': 0, 'placements_blocked': 0}} for _ in items]
    real_units, real_earlier = U.run_units, R.run_with_earlier

    def units_spy(kind, items, worker, jobs, cache, soft=None):
        taken.setdefault(name(worker), [(str(fp), task.get('sources', task.get('viewers'))) for fp, task in items])
        return real_units(kind, items, worker, jobs, cache, soft) if run else dummy(worker, items)

    def earlier_spy(kind, items, worker, jobs, cache, earlier):
        taken[name(worker)] = [(str(fp), task.get('sources', task.get('viewers'))) for fp, task in items]
        return real_earlier(kind, items, worker, jobs, cache, earlier) if run else dummy(worker, items)
    with patch.dict(os.environ, {R.KEY_ENV: form}), patch.object(U, 'run_units', units_spy), \
            patch.object(R, 'run_with_earlier', earlier_spy):
        rows = chunk_visibility(*fixture, jobs=1, cache=cache)
    return taken, rows


def holder(taken, kind, chunk):
    """The key of the KIND unit that holds CHUNK."""
    return next(key for key, chunks in taken[kind] if tuple(chunk) in {tuple(c) for c in chunks})


def moved(before, after, kind):
    return sum(a[0] != b[0] for a, b in zip(before[kind], after[kind]))


class ReachKeyTests(unittest.TestCase):
    def test_blocks_are_runs_of_the_pack_order(self):
        order = list(range(225))
        blocks = R.contiguous_blocks(order, 32)
        self.assertEqual([c for b in blocks for c in b], order)
        self.assertLessEqual(max(map(len, blocks)) - min(map(len, blocks)), 1)
        self.assertEqual(sorted(c for b in R.strided_blocks(order, 32) for c in b), order)

    def test_a_ground_change_out_of_sight_keeps_the_key(self):
        before, _ = keyed(frame())
        after, _ = keyed(frame(heights=raised(hills(), 1856.0, 2048.0, 1856.0, 2048.0, 50.0)))
        self.assertEqual(holder(after, 'pvs', (0, 0)), holder(before, 'pvs', (0, 0)))
        self.assertEqual(holder(after, 'pvl', (0, 0)), holder(before, 'pvl', (0, 0)))
        self.assertGreater(moved(before, after, 'pvs'), 0)            # the change is read by some units
        self.assertLess(moved(before, after, 'pvs'), len(before['pvs']))
        self.assertLess(moved(before, after, 'pvl'), len(before['pvl']))
        # the form before (the whole frame in every key) moves every key: this test fails on it
        old_before, _ = keyed(frame(), 'frame')
        old_after, _ = keyed(frame(heights=raised(hills(), 1856.0, 2048.0, 1856.0, 2048.0, 50.0)), 'frame')
        self.assertEqual(moved(old_before, old_after, 'pvs'), len(old_before['pvs']))
        self.assertEqual(moved(old_before, old_after, 'pvl'), len(old_before['pvl']))

    def test_a_ground_change_in_sight_moves_the_key_and_the_rows_follow(self):
        changed = raised(hills(), 640.0, 768.0, 256.0, 384.0, 400.0)        # a mound in chunk (2, 1)
        before, _ = keyed(frame())
        after, _ = keyed(frame(heights=changed))
        self.assertNotEqual(holder(after, 'pvs', (0, 0)), holder(before, 'pvs', (0, 0)))
        self.assertNotEqual(holder(after, 'pvl', (0, 0)), holder(before, 'pvl', (0, 0)))
        with tempfile.TemporaryDirectory() as folder:
            cache = U.UnitCache(folder)
            keyed(frame(), run=True, cache=cache)
            cache.stats = {}
            _, cached = keyed(frame(heights=changed), run=True, cache=cache)
            self.assertEqual(cache.stats['pvs']['built'], moved(before, after, 'pvs') + moved(before, after, 'pvl'))
        _, fresh = keyed(frame(heights=changed), run=True)
        self.assertEqual(cached, fresh)
        self.assertNotEqual(keyed(frame(), run=True)[1], fresh)          # the mound changes the rows

    def test_an_occluder_in_sight_moves_the_key(self):
        before, _ = keyed(frame())
        after, _ = keyed(frame(rock=200.0))
        self.assertNotEqual(holder(after, 'pvs', (6, 0)), holder(before, 'pvs', (6, 0)))
        self.assertEqual(holder(after, 'pvs', (0, 0)), holder(before, 'pvs', (0, 0)))
        self.assertEqual(holder(after, 'pvl', (0, 0)), holder(before, 'pvl', (0, 0)))
        self.assertGreater(moved(before, after, 'pvl'), 0)

    def test_a_top_in_sight_moves_the_key_and_a_key_without_tops_is_stale(self):
        tall = {(5, 3): 2000.0}             # behind the wall from (2, 3): seen only over it once it is tall
        before, plain = keyed(frame(), run=True)
        after, _ = keyed(frame(zmax=tall))
        self.assertNotEqual(holder(after, 'pvs', (2, 3)), holder(before, 'pvs', (2, 3)))
        self.assertEqual(holder(after, 'pvs', (7, 7)), holder(before, 'pvs', (7, 7)))
        self.assertEqual(moved(before, after, 'pvl'), 0)                  # placement rows read no tops
        _, fresh = keyed(frame(zmax=tall), run=True)
        self.assertNotEqual(fresh[0], plain[0])                           # the tall top is seen over the wall
        with tempfile.TemporaryDirectory() as folder:
            cache = U.UnitCache(folder)
            keyed(frame(), run=True, cache=cache)
            _, cached = keyed(frame(zmax=tall), run=True, cache=cache)
        self.assertEqual(cached, fresh)

        # the check that decides it: a key without the tops misses the change and gives stale rows
        real = R.Reach.pvs_parts

        def without_tops(self, sources, offsets):
            parts = real(self, sources, offsets)
            parts[5] = []
            return parts
        with patch.object(R.Reach, 'pvs_parts', without_tops):
            broken_before, _ = keyed(frame())
            broken_after, _ = keyed(frame(zmax=tall))
            self.assertEqual(moved(broken_before, broken_after, 'pvs'), 0)
            with tempfile.TemporaryDirectory() as folder:
                cache = U.UnitCache(folder)
                keyed(frame(), run=True, cache=cache)
                _, stale = keyed(frame(zmax=tall), run=True, cache=cache)
        self.assertNotEqual(stale, fresh)

    def test_the_grain_or_the_frame_corner_moves_every_key(self):
        base, _ = keyed(frame())
        for other in (frame(low=(16.0, 0.0)), frame(grain=128)):
            taken, _ = keyed(other)
            for kind in ('pvs', 'pvl'):
                self.assertFalse({k for k, _ in base[kind]} & {k for k, _ in taken[kind]}, kind)

    def test_a_material_of_the_ground_keeps_the_key(self):
        # sight lines read the triangles, never their materials (the form before held them)
        a, _ = keyed(frame(triangles=True, material=0))
        b, _ = keyed(frame(triangles=True, material=3))
        self.assertEqual(a, b)
        self.assertNotEqual(keyed(frame(triangles=True, material=0), 'frame')[0],
                            keyed(frame(triangles=True, material=3), 'frame')[0])

    def test_every_read_lies_in_the_key(self):
        for triangles in (False, True):
            fixture = frame(triangles=triangles)
            made = []

            class Recording(R.Reach):
                def __init__(self, *args):
                    super().__init__(*args)
                    made.append(self)
            items = {}
            real_earlier = R.run_with_earlier

            def spy(kind, units, worker, jobs, cache, earlier):
                items[worker] = units
                return real_earlier(kind, units, worker, jobs, cache, earlier)
            with patch.object(R, 'Reach', Recording), patch.object(R, 'run_with_earlier', spy):
                chunk_visibility(*fixture, jobs=1, cache=None)
            reach = made[0]
            self.check_reads(reach, items[V.pvs_unit], V.pvs_unit, triangles)
            self.check_reads(reach, items[V.pvl_unit], V.pvl_unit, triangles)
            if not triangles:
                # the check that decides it: a region of the units' own chunks alone misses reads
                real = R.Reach.pvs_region
                with patch.object(R.Reach, 'pvs_region', lambda self, sources, offsets: real(self, sources, [])), \
                        self.assertRaises(AssertionError):
                    self.check_reads(reach, items[V.pvs_unit][:4], V.pvs_unit, triangles)

    def check_reads(self, reach, units, worker, triangles):
        """Every tile and cell a unit's sight lines read (and the chunks of their end points) is in its region."""
        real = V.sight_clear
        offsets = units[0][1]['args'][7] if worker is V.pvs_unit else None
        checked = 0
        for _, task in units:
            points = []

            def tracing(P, Q, ground, occluders):
                P, Q = np.asarray(P, float), np.asarray(Q, float)
                length = np.linalg.norm(Q - P, axis=1)
                K = max(2, int(np.ceil(float(length.max()) / V.STEP)))
                t = (np.arange(K) + 0.5) / K
                points.append((np.concatenate([P[:, :2], Q[:, :2]]),
                               (P[:, None, :] + (Q - P)[:, None, :] * t[None, :, None])[..., :2].reshape(-1, 2)))
                return real(P, Q, ground, occluders)
            with patch.object(V, 'sight_clear', tracing):
                worker(task)
            if worker is V.pvs_unit:
                (tiles, cells), read = reach.pvs_region(task['sources'], offsets)
            else:
                tiles, cells = reach.pvl_region(task['viewers'], task['candidates'], task['near'], task['boxes'])
                read = None
            for ends, samples in points:
                xy = np.concatenate([ends, samples])
                gi = np.clip(np.floor((xy[:, 0] - reach.glow[0]) / reach.step).astype(int), 0, reach.size[0] - 1)
                gj = np.clip(np.floor((xy[:, 1] - reach.glow[1]) / reach.step).astype(int), 0, reach.size[1] - 1)
                self.assertTrue(tiles[gj, gi].all(), 'a ground tile read out of the key')
                oi = np.clip(np.floor((samples[:, 0] - reach.olow[0]) / R.OCCLUDER_CELL).astype(int), 0,
                             reach.occ.nx - 1)
                oj = np.clip(np.floor((samples[:, 1] - reach.olow[1]) / R.OCCLUDER_CELL).astype(int), 0,
                             reach.occ.ny - 1)
                self.assertTrue(cells[oj, oi].all(), 'an occluder cell read out of the key')
                if read is not None:        # the targets' tops (the placement rows read none)
                    chunks = {(int((x - reach.low[0]) // reach.grain), int((y - reach.low[1]) // reach.grain))
                              for x, y in ends}
                    self.assertLessEqual(chunks, read, 'a chunk top read out of the key')
                checked += len(xy)
        self.assertGreater(checked, 0)

    def test_the_rows_are_the_same_under_both_forms(self):
        for triangles in (False, True):
            _, reach = keyed(frame(triangles=triangles), 'reach', run=True)
            _, whole = keyed(frame(triangles=triangles), 'frame', run=True)
            self.assertEqual(reach, whole)
            self.assertGreater(reach[2]['pairs_blocked'], 0)
            self.assertGreater(reach[2]['placements_blocked'], 0)

    def test_the_first_build_with_the_reach_key_makes_no_unit(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = U.UnitCache(folder)
            _, whole = keyed(frame(), 'frame', run=True, cache=cache)
            units = cache.stats['pvs']['built']
            cache.stats = {}
            _, reach = keyed(frame(), 'reach', run=True, cache=cache)
            self.assertEqual(reach, whole)
            self.assertEqual(cache.stats['pvs'].get('built', 0), 0, cache.stats)
            self.assertEqual(cache.stats['pvs']['reused_earlier_key'], units)
            cache.stats = {}
            _, again = keyed(frame(), 'reach', run=True, cache=cache)
            self.assertEqual(again, whole)
            self.assertEqual(cache.stats['pvs'], {'built': 0, 'reused': units}, cache.stats)

    def test_a_frame_with_an_earlier_unit_missing_makes_its_units(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = U.UnitCache(folder)
            taken, whole = keyed(frame(), 'frame', run=True, cache=cache)
            cache._path('pvs', taken['pvs'][3][0]).unlink()
            cache.stats = {}
            _, reach = keyed(frame(), 'reach', run=True, cache=cache)
            self.assertEqual(reach, whole)
            self.assertEqual(cache.stats['pvs']['built'], len(taken['pvs']))          # the chunk-pair units
            self.assertEqual(cache.stats['pvs']['reused_earlier_key'], len(taken['pvl']))   # the placement units


class VisibilityProgressTests(unittest.TestCase):
    """The visibility rows phase counts the chunks of the frames whose rows are done, so the build's progress record
    paces the phase by its frames; before, the phase had no counter and the record took a unit line of the log."""

    def test_the_rows_phase_counts_the_chunks_of_the_frames_done(self):
        import build_profile
        from test_chim_frames import frame_specs
        from chim.world import build_frames
        settings = {'grain': 256, 'sector_chunks': 2}
        with tempfile.TemporaryDirectory() as folder:
            a, b, _ = frame_specs(Path(folder) / 'specs')
            chunks = sum(World(spec['frame'], settings).nx * World(spec['frame'], settings).ny for spec in (a, b))
            for jobs in (1, 2):
                states = []
                with patch.object(build_profile, '_write_now', states.append):
                    build_frames(Path(folder) / ('out-%d' % jobs), [dict(a), dict(b)], settings, jobs=jobs)
                rows = [s for s in states if s['name'] == 'CHIM world: visibility rows']
                self.assertIsNone(rows[0]['total'])                 # the phase opens, then the rows count
                rows = rows[1:]
                self.assertEqual({s['total'] for s in rows}, {chunks}, jobs)
                self.assertEqual({s['unit'] for s in rows}, {'chunks'})
                self.assertEqual((rows[0]['done'], rows[0]['label']), (0, '0/2 frames'))
                self.assertEqual((rows[-1]['done'], rows[-1]['label']), (chunks, '2/2 frames'))

    def test_the_progress_record_paces_the_phase_by_its_frames_not_a_unit_line(self):
        import json
        import time
        import build_progress
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder) / 'now'
            (run / 'logs').mkdir(parents=True)
            (run / 'profile' / 'sections').mkdir(parents=True)
            (run / 'logs' / '45-chim.log').write_text(
                '[650/1893 frames] CHIM visibility rows: frames: layout and rows, one frame per worker\n'
                'CHIM pvs units [0/32] cached, 32 to make\n'
                'CHIM pvs units [2/32] 00858a645f778046fa94f7480e4fc5d0acc1886d7c49f9e5c7558fe716039e47 15s\n',
                encoding='utf-8')
            now_file = run / 'profile' / 'sections' / ('45-chim.jsonl' + build_profile_now())

            def record(total, done):
                now_file.write_text(json.dumps({'name': 'CHIM world: visibility rows', 'started_at': time.time() - 3600,
                                                'done': done, 'total': total, 'unit': 'chunks' if total else None,
                                                'label': '650/1893 frames'}), encoding='utf-8')
                tracker = build_progress.Tracker(run, ['chim'], {}, {'compiler_jobs': 8}, interval=3600)
                try:
                    tracker.stage_started('chim', 45, 8)
                    progress = json.loads((run / build_progress.PROGRESS_NAME).read_text(encoding='utf-8'))
                finally:
                    tracker.close('cancelled')
                return next(row for row in progress['stages'] if row['name'] == 'chim')
            # the phase without a counter (the method before): the stage's counter is one frame's unit line
            before = record(None, 0)
            self.assertEqual((before['counter']['name'], before['counter']['done'], before['counter']['total']),
                             ('CHIM pvs units', 2, 32))
            # counted in the frames' chunks: the pace of the frames done (an hour for 650 frames' chunks)
            done, total = 650 * 225, 1700 * 225 + 193 * 900
            after = record(total, done)
            self.assertEqual(after['counter']['source'], 'phase timer')
            self.assertEqual((after['counter']['done'], after['counter']['total'], after['counter']['unit']),
                             (done, total, 'chunks'))
            self.assertAlmostEqual(after['live']['measured'], 3600.0 / done * (total - done), delta=60)


class ForecastTests(unittest.TestCase):
    """The start-up plan's line and field for the chim stage's visibility units (tools/chim_visibility_forecast.py)."""

    COMMAND = ['python3', 'tools/chim_build.py', '--chim-regions-cells', '0,0 1,0 2,0']

    def workspace(self, folder):
        import json
        earlier = Path(folder) / 'run-a'                 # a finished chim stage: 1,000 units made in 3,000 CPU s
        (earlier / 'chim-world').mkdir(parents=True)
        (earlier / 'chim-world' / 'chim-timing.json').write_text(json.dumps({
            'units': {'pvs': {'built': 1000, 'reused': 64}}, 'unit_codes': {'pvs': 'code-a'},
            'timing': {'sections': [{'section': 'visibility rows', 'seconds': 300.0, 'cpu_seconds': 3000.0}]}}))
        stopped = Path(folder) / 'run-b'                 # newer, stopped in the visibility rows: its unit lines
        (stopped / 'logs').mkdir(parents=True)
        (stopped / 'logs' / '45-chim.log').write_text(''.join(
            'CHIM pvs units [%d/32] %064x %s\n' % (k % 32 + 1, k, '1m03s' if k % 2 else '15s') for k in range(200)))
        os.utime(earlier, (1000, 1000))
        os.utime(stopped, (2000, 2000))
        return Path(folder) / 'now'

    def test_the_plan_bounds_the_units_and_prices_them_from_the_last_runs(self):
        import chim_visibility_forecast as F
        with tempfile.TemporaryDirectory() as folder:
            run = self.workspace(folder)
            field = F.forecast(run, self.COMMAND, 'changed: tools/chim/land_fit.py', 10, code='code-a')
            changed = F.forecast(run, self.COMMAND, 'changed: tools/chim/visibility.py', 10, code='code-b')
            bare = F.forecast(run, self.COMMAND, 'changed', 10, code='code-a', runs=[])
        self.assertEqual((field['frames'], field['units']), (3, 3 * 2 * 32))
        self.assertEqual((field['unit_code'], field['made_again']), ('unchanged', 'up to all'))
        self.assertEqual(field['code_compared_with'], 'run-a')
        self.assertEqual(field['cost']['run'], 'run-b')                    # the newest run with unit times
        self.assertAlmostEqual(field['cost']['cpu_seconds_per_unit'], (15 + 63) / 2.0)
        self.assertAlmostEqual(field['cost']['bound_seconds'], 192 * 39.0 / 10, delta=0.1)
        self.assertEqual((changed['unit_code'], changed['made_again']), ('changed', 'all'))
        self.assertIsNone(bare['cost'])
        self.assertEqual(bare['unit_code'], 'not recorded')
        text = '\n'.join(F.lines(field))
        self.assertIn('192 (3 frames x 64)', text)
        self.assertIn('up to all of them', text)
        self.assertIn('39.00 CPU s per unit made (run-b: 200 made', text)
        self.assertIn('every unit is made again', '\n'.join(F.lines(changed)))
        self.assertIn('no measured cost', '\n'.join(F.lines(bare)))

    def test_the_start_up_plan_prints_it_only_when_the_stage_is_made_again(self):
        import build_cache
        import chim_visibility_forecast as F
        with tempfile.TemporaryDirectory() as folder:
            run = self.workspace(folder)
            steps = [('setup', ['true']), ('chim', self.COMMAND)]
            with patch.object(F, 'unit_code', lambda: 'code-a'):
                lines, field = build_cache.chim_visibility_plan(steps, run, {'compiler_jobs': 10},
                                                                {'chim': 'changed: x'}, {'chim'})
                self.assertEqual(build_cache.chim_visibility_plan(steps, run, {}, {}, {'setup'}), ([], None))
        self.assertEqual(field['units'], 192)
        self.assertTrue(lines[0].startswith('   chim visibility units: 192'))


def build_profile_now():
    import build_profile
    return build_profile.NOW_SUFFIX


if __name__ == '__main__':
    unittest.main()
