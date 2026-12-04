# SPDX-License-Identifier: GPL-3.0-only
"""The CHIM stage's checks with one frame at a time in the main process (BUILD-TESTER-32GB-OOM-67,
tools/chim/validate_stream.py, AMIWIND_CHIM_VALIDATE_FRAMES).

The whole-world rerun of v0.0.72-dev1 measured the stage's main process at 14.8 GiB in its validation, which held the
source manifest as objects, every frame's chunks with their images and every frame's visibility at once, and kept
them through the stats and the gates. These tests fail when the disk method's failures (texts and order), report,
measurements, world parts or gate reports differ from the method before (tools/chim/validate.py, AMIWIND_CHIM_
VALIDATE_FRAMES=memory), when the source manifest read a section at a time differs from the document, and when the
main process's memory in the validation grows with the frames as the method before does (traced allocations, one
process). Synthetic data only (test_chim_frames' frames)."""
import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import tracemalloc
import unittest
from collections.abc import Sequence
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from build_parallel import stage_pool  # noqa: E402
from chim import heap, zone_sim  # noqa: E402
from chim import validate as V  # noqa: E402
from chim import validate_stream as S  # noqa: E402
from chim.world import build_frames  # noqa: E402
from test_chim_check_pool import COMPILER, quiet  # noqa: E402
from test_chim_format import CENTRE, ROWS, fixture  # noqa: E402
from test_chim_frames import OFFSET  # noqa: E402
from test_chim_heap import SIZES  # noqa: E402


def world_of(tmp, n):
    """A world of N frames from the fixture's units (frame j at cell (2j, 0), its references 100 j higher): (out,
    source document)."""
    captured = []

    def capture(out, specs, *a, **kw):
        captured.append(specs[0])
        return {}
    Path(tmp).mkdir(parents=True, exist_ok=True)
    sections = []
    with patch('chim.build.build_frames', side_effect=capture):
        for j in range(n):
            _, section = fixture(Path(tmp) / ('f%d' % j), placements=[dict(r, ref=r['ref'] + 100 * j) for r in ROWS])
            sections.append(dict(section, town='area%d' % j, cell=[2 * j, 0]))
    specs = [dict(s, frame=dict(s['frame'], cell=(2 * j, 0), centre=(CENTRE[0] + j * OFFSET, CENTRE[1])))
             for j, s in enumerate(captured)]
    out = Path(tmp) / ('world%d' % n)
    with quiet():
        build_frames(out, specs, {'grain': 256, 'sector_chunks': 2})
    return out, {'areas': ['area%d' % j for j in range(n)], 'frames': sections}


def write_manifest(path, source):
    """The manifest as the builder writes it (chim.world.write_json: json.dumps, indent 1, keys sorted)."""
    Path(path).write_text(json.dumps(source, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    return path


def digest(value):
    """SHA-256 of a world part: bytes by their own SHA-256, sets sorted, packed trees as their lists."""
    def plainer(v):
        if isinstance(v, (bytes, bytearray)):
            return 'bytes:' + hashlib.sha256(v).hexdigest()
        if isinstance(v, V.PackedNodes):
            return v.tolist()
        if isinstance(v, dict):
            return {repr(k) if not isinstance(k, str) else k: plainer(x) for k, x in v.items()}
        if isinstance(v, (set, frozenset)):
            return sorted((plainer(x) for x in v), key=repr)
        if isinstance(v, (list, tuple)) or (isinstance(v, Sequence) and not isinstance(v, str)):
            return [plainer(x) for x in v]
        return v.item() if hasattr(v, 'item') else v
    return hashlib.sha256(json.dumps(plainer(value), sort_keys=True).encode()).hexdigest()


def rows_of(frames):
    """Frame rows as plain data, without the shared terrain record copy the disk method does not keep."""
    return [[path, frame, [{k: v for k, v in c.items() if k != 'terrain_record'} for c in chunks]]
            for path, frame, chunks in frames]


class StreamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out, cls.source = world_of(cls.tmp.name, 2)
        cls.manifest_path = write_manifest(Path(cls.tmp.name) / 'chim-source.json', cls.source)
        cls.scratch = patch.dict(os.environ, {'AMIWIND_SCRATCH': str(Path(cls.tmp.name) / 'scratch')})
        cls.scratch.start()

    @classmethod
    def tearDownClass(cls):
        cls.scratch.stop()
        cls.tmp.cleanup()

    def manifest(self, source=None):
        if source is None:
            return S.SourceManifest(self.manifest_path)
        return S.SourceManifest(write_manifest(Path(self.tmp.name) / 'other-source.json', source))

    def both(self, source, jobs, cross_checks):
        """(report text, world) of the method before and of the disk method."""
        err = io.StringIO()
        with quiet(), contextlib.redirect_stderr(err), (stage_pool(jobs, 'test') if jobs > 1
                                                       else contextlib.nullcontext()):
            old, old_world, _ = V.report_world(self.out, source, jobs=jobs, cross_checks=cross_checks)
            new, new_world, _ = S.report_world(self.out, self.manifest(source), jobs=jobs, cross_checks=cross_checks)
        return V.report_text(old), old_world, V.report_text(new), new_world

    def test_the_manifest_reads_back_a_section_at_a_time(self):
        m = self.manifest()
        self.assertIsNotNone(m.ranges)                       # indexed, not read whole
        self.assertEqual(m.count(), len(self.source['frames']))
        for i, s in enumerate(self.source['frames']):
            self.assertEqual(m.section(i), s)
            self.assertEqual(S.load_section(m.ref(i)), s)
            self.assertEqual(m.fact(i)['refs'], [int(r['ref']) for r in s['placements']])
            self.assertEqual(m.fact(i)['terrain_tiles'], s['terrain_tiles'])
            self.assertEqual(m.fact(i)['doors'], s.get('doors'))
        self.assertEqual(m.get('areas'), self.source['areas'])
        self.assertEqual(m.by_cell(), {(0, 0): 0, (2, 0): 1})
        from chim.stats import source_cells
        self.assertEqual(m.cells_doc(), source_cells(self.source))
        self.assertIn('frames', m)
        self.assertNotIn('ownership_index_sha256', m)
        with self.assertRaises(KeyError):
            m.get('frames')
        # another layout (no indent): read whole, the same sections
        compact = Path(self.tmp.name) / 'compact.json'
        compact.write_text(json.dumps(self.source), encoding='utf-8')
        whole = S.SourceManifest(compact)
        self.assertIsNone(whole.ranges)
        self.assertEqual([whole.section(i) for i in range(whole.count())], self.source['frames'])
        self.assertEqual(whole.cells_doc(), m.cells_doc())

    def test_the_report_and_the_world_are_the_same_both_methods(self):
        for jobs, cross_checks in ((1, 'serial'), (2, 'pool'), (2, 'serial')):
            old, old_world, new, new_world = self.both(self.source, jobs, cross_checks)
            self.assertEqual(hashlib.sha256(new.encode()).hexdigest(), hashlib.sha256(old.encode()).hexdigest(),
                             (jobs, cross_checks))
            self.assertTrue(json.loads(new)['ok'])
            for key in ('settings', 'files', 'sizes', 'textures', 'models', 'chunks', 'leaf_counts', 'chunk_counts',
                        'seam_samples', 'variant_audit'):
                self.assertEqual(digest(new_world[key]), digest(old_world[key]), key)
            self.assertIsInstance(new_world['frames'], S.FrameRows)
            self.assertEqual(digest(rows_of(new_world['frames'])), digest(rows_of(old_world['frames'])))
            self.assertEqual(digest(list(new_world['visibility'])), digest(old_world['visibility']))
            folder = new_world['frames'].store.folder
            self.assertTrue(folder.is_dir())
            S.release(new_world)
            self.assertFalse(folder.exists())                 # the store goes with the world

    def test_big_frames_split_into_chunk_runs_give_the_same_report(self):
        with patch.object(V, 'CHUNK_GROUP', 3):
            old, _, new, world = self.both(self.source, 2, 'pool')
        S.release(world)
        self.assertEqual(new, old)

    def test_failures_keep_their_texts_order_and_frame_names(self):
        source = copy.deepcopy(self.source)
        for s in source['frames']:
            s['story_hidden'] = [r['ref'] for r in s['placements'][:2]]
        source['frames'][1]['placements'] = source['frames'][1]['placements'][1:]
        for jobs, cross_checks in ((1, 'serial'), (2, 'pool')):
            with quiet(), contextlib.redirect_stderr(io.StringIO()), (stage_pool(jobs, 'test') if jobs > 1
                                                                      else contextlib.nullcontext()):
                old, _ = V.validate(self.out, source, jobs=jobs, cross_checks=cross_checks)
                new, world = S.validate(self.out, self.manifest(source), jobs=jobs, cross_checks=cross_checks)
            S.release(world)
            self.assertGreater(len(old), 3)
            self.assertEqual(list(new), list(old))
            self.assertTrue(any('story-hidden' in f and 'area area1' in f for f in new))
        with self.assertRaises(ValueError):
            S.validate(self.out, self.manifest(), cross_checks='other')

    def test_a_broken_world_fails_the_same(self):
        # a frame file cut short and a sector's bytes changed: the load's failures in the same order
        broken = Path(self.tmp.name) / 'broken'
        shutil.copytree(self.out, broken)
        frame = sorted((broken / 'chim' / 'frames').rglob('frame.*'))[0]
        frame.write_bytes(frame.read_bytes()[:-9])
        sector = sorted(p for p in (broken / 'chim' / 'frames').rglob('*') if p.is_file() and p != frame)[0]
        data = bytearray(sector.read_bytes())
        data[-1] ^= 0xFF
        sector.write_bytes(bytes(data))
        with quiet(), contextlib.redirect_stderr(io.StringIO()):
            old, _ = V.validate(broken, self.source)
            new, world = S.validate(broken, self.manifest())
        S.release(world)
        self.assertTrue(old)
        self.assertEqual(list(new), list(old))

    def test_the_gates_and_the_stats_write_the_same_reports_on_the_streamed_world(self):
        from chim.collision import require_stairs
        from chim.stats import main as stats
        with quiet(), contextlib.redirect_stderr(io.StringIO()):
            old_report, old_world, _ = V.report_world(self.out, self.source)
            new_report, new_world, _ = S.report_world(self.out, self.manifest())
        try:
            with tempfile.TemporaryDirectory() as tmp:
                digests = {}
                for name, world, report in (('old', old_world, old_report), ('new', new_world, new_report)):
                    with quiet(), contextlib.redirect_stderr(io.StringIO()):
                        heap.require_heap(self.out, sizes=SIZES, report_path=Path(tmp) / ('heap-' + name),
                                          world=world)
                        require_stairs(self.out, report_path=Path(tmp) / ('stairs-' + name), world=world)
                        stats([str(self.out), '--json', str(Path(tmp) / ('stats-' + name))], world,
                              report['measured'], source={'frames': [{'town': s['town'], 'cell': s['cell']}
                                                                     for s in self.source['frames']]})
                    digests[name] = [hashlib.sha256((Path(tmp) / (k + '-' + name)).read_bytes()).hexdigest()
                                     for k in ('heap', 'stairs', 'stats')]
                self.assertEqual(digests['new'], digests['old'])
                # the heap gate's workers read a frame's chunks themselves (they go to them as the frame's file)
                with quiet(), stage_pool(2, 'test'):
                    heap.require_heap(self.out, sizes=SIZES, report_path=Path(tmp) / 'heap-pool', world=new_world,
                                      jobs=2)
                self.assertEqual(hashlib.sha256((Path(tmp) / 'heap-pool').read_bytes()).hexdigest(), digests['old'][0])
        finally:
            S.release(new_world)

    @unittest.skipIf(os.name == 'nt', 'the zone library is built and loaded on Linux, including the Docker gate')
    @unittest.skipUnless(COMPILER, 'install a host C compiler')
    def test_the_zone_walk_writes_the_same_report_on_the_streamed_world(self):
        with quiet(), contextlib.redirect_stderr(io.StringIO()):
            _, old_world = V.validate(self.out, self.source)
            _, new_world = S.validate(self.out, self.manifest())
        try:
            with tempfile.TemporaryDirectory() as tmp:
                first, second = Path(tmp) / 'old.json', Path(tmp) / 'new.json'
                with quiet(), contextlib.redirect_stderr(io.StringIO()):
                    zone_sim.require_zone_walk(self.out, sizes=SIZES, report_path=first, spacing=64.0, step=16.0,
                                               world=old_world)
                    with stage_pool(2, 'test'):
                        zone_sim.require_zone_walk(self.out, sizes=SIZES, report_path=second, spacing=64.0, step=16.0,
                                                   jobs=2, world=new_world)
                self.assertEqual(first.read_bytes(), second.read_bytes())
        finally:
            S.release(new_world)

    def test_the_method_is_a_machine_setting(self):
        import build_cache
        self.assertIn(S.MODE_ENV, build_cache.IGNORED_ENV)
        with patch.dict(os.environ, {S.MODE_ENV: ''}):
            self.assertEqual(S.mode(), 'disk')
        with patch.dict(os.environ, {S.MODE_ENV: 'memory'}):
            self.assertEqual(S.mode(), 'memory')
            self.assertEqual(S.open_source(self.manifest_path), self.source)
        with patch.dict(os.environ, {S.MODE_ENV: 'other'}), self.assertRaises(ValueError):
            S.mode()
        text = (ROOT / 'tools' / 'chim_build.py').read_text(encoding='utf-8')
        self.assertIn('validate_stream.mode()', text)
        self.assertIn('validate_stream.release(world)', text)


class MainProcessMemoryTests(unittest.TestCase):
    """The main process's memory in the validation does not grow with the frames (traced allocations of one process,
    jobs 1): the method before held every frame's chunks and visibility at once."""

    @staticmethod
    def validate_once(out, manifest, streamed, traced=False):
        """(no failures, traced peak while the validation runs and its world is held) of one validation."""
        with quiet(), contextlib.redirect_stderr(io.StringIO()):
            if streamed:
                fails, world = S.validate(out, S.SourceManifest(manifest))
            else:
                fails, world = V.validate(out, json.loads(Path(manifest).read_text(encoding='utf-8')))
        peak = tracemalloc.get_traced_memory()[1] if traced else None
        if streamed:
            S.release(world)
        return not fails, peak

    def peak(self, out, manifest, streamed):
        import gc
        gc.collect()
        tracemalloc.start()
        try:
            ok, peak = self.validate_once(out, manifest, streamed, traced=True)
            return peak, ok
        finally:
            tracemalloc.stop()

    def test_the_peak_does_not_grow_with_the_frames_as_before(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'AMIWIND_SCRATCH': str(Path(tmp) / 's')}):
            worlds = {}
            for n in (2, 6):
                out, source = world_of(Path(tmp) / str(n), n)
                worlds[n] = (out, write_manifest(Path(tmp) / ('source%d.json' % n), source))
            for streamed in (False, True):           # once untraced: imports and first-use tables out of the figures
                self.assertTrue(self.validate_once(*worlds[2], streamed)[0])
            growth, peaks = {}, {}
            for streamed in (False, True):
                peaks[streamed] = []
                for n in (2, 6):
                    peak, ok = self.peak(*worlds[n], streamed)
                    self.assertTrue(ok, (n, streamed))
                    peaks[streamed].append(peak)
                growth[streamed] = peaks[streamed][1] - peaks[streamed][0]
        print('traced peaks, 2 and 6 frames: before %s, one frame at a time %s (growth %d and %d bytes)'
              % (peaks[False], peaks[True], growth[False], growth[True]))
        # measured: before about 480 KB more a frame of this world, one frame at a time about 32 KB (its light
        # per-chunk entries and counts)
        self.assertGreater(growth[False], 0)
        self.assertLess(growth[True], 0.25 * growth[False])


if __name__ == '__main__':
    unittest.main()
