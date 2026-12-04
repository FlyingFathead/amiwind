# SPDX-License-Identifier: GPL-3.0-only
"""The CHIM world's frames kept out of the world stage's main process (BUILD-CHIM-MAIN-MEMORY-46, chim.frame_store).

The outdoor world stage held every frame's input in its main process from the areas to the end: 25.5 GiB in the
v0.0.71 build from scratch, so a 32 GB machine could not build. The disk method (default) keeps each frame on disk and
loads one at a time; the intern method keeps them in memory with repeated bytes held once; the memory method is the
one before. These tests fail when a method writes other bytes than the method before (every world file, the receipt
and the streamed JSON compared), when a frame on disk is loaded where only its light fields are read, when a frame
changed in place is not written back, and when a phase stops recording the process memory. On the old code the module
did not exist."""
import copy
import json
import os
import pickle
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

from chim import frame_store as fs  # noqa: E402


def tree(root):
    """{relative path: bytes} of every file under ROOT."""
    root = Path(root)
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob('*')) if p.is_file()}


class WriteJsonTests(unittest.TestCase):
    """The streamed JSON is parallel_json.dumps's text byte for byte."""

    DOC = {'z': 1, 'frames': [{'b': [1, 2], 'a': {'x': 'é'}}, {'c': None}] * 40, 'files': [], 'm': {'deep': [1, 2]},
           'aliases': [['a', 'b']] * 7, 'b': 'text'}

    def check(self, split, jobs):
        import parallel_json
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'doc.json'
            fs.write_json(path, self.DOC, split, jobs=jobs)
            got = path.read_bytes()
            self.assertFalse((Path(tmp) / 'doc.json.part').exists())
        want = (parallel_json.dumps(self.DOC, split, jobs=1) + '\n').encode('utf-8')
        self.assertEqual(got, want)
        self.assertEqual(got, (json.dumps(self.DOC, indent=1, sort_keys=True) + '\n').encode('utf-8'))

    def test_lists_in_text_order_empty_and_nested(self):
        for split in ([('frames',)], [('frames',), ('files',), ('aliases',)], [('aliases',), ('frames',)],
                      [('m', 'deep')], []):
            self.check(split, 1)

    def test_on_workers(self):
        self.check([('frames',), ('files',), ('aliases',)], 2)

    def test_chim_world_write_json_streams_except_in_the_memory_method(self):
        from chim import world
        with tempfile.TemporaryDirectory() as tmp:
            for mode in fs.MODES:
                with mock.patch.dict(os.environ, {fs.MODE_ENV: mode}), \
                        mock.patch.object(fs, 'write_json', wraps=fs.write_json) as streamed:
                    world.write_json(Path(tmp) / ('%s.json' % mode), self.DOC, split=[('frames',)])
                self.assertEqual(streamed.called, mode != 'memory', mode)
            texts = {mode: (Path(tmp) / ('%s.json' % mode)).read_bytes() for mode in fs.MODES}
        self.assertEqual(len(set(texts.values())), 1)


class InternerTests(unittest.TestCase):
    def test_one_object_per_content_and_the_same_values(self):
        interner = fs.Interner()
        a = {'variants': {1: {'lumps': [b'x' * 10, b'y']}}, 'terrain': {(0, 0): {'lumps': [b'x' * 10]}},
             'textures': {'t': {'miptex': b'm' * 4}}}
        b = copy.deepcopy(a)
        before = copy.deepcopy(a)
        interner.spec(a)
        interner.spec(b)
        self.assertEqual(a, before)
        self.assertIs(a['variants'][1]['lumps'][0], b['variants'][1]['lumps'][0])
        self.assertIs(a['variants'][1]['lumps'][0], a['terrain'][(0, 0)]['lumps'][0])
        self.assertIs(a['textures']['t']['miptex'], b['textures']['t']['miptex'])
        self.assertEqual((interner.seen, interner.kept), (2 * (10 + 1 + 10 + 4), 10 + 1 + 4))
        self.assertIn('held as', interner.summary())


class LazySpecTests(unittest.TestCase):
    SPEC = {'frame': {'cell': (3, 4)}, 'placements': [{'ref': 1}, {'ref': 2, 'angles': (0, 1, 0)}],
            'terrain': {(0, 0): {'offset': 2}}, 'variants': {'v': {'lumps': [b'a']}}, 'fallbacks': ['m'],
            'routed_hulls': [], 'hull_checks': [], 'fallback_reasons': {}}

    def test_light_fields_without_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec = fs.spill(tmp, 'rcp0/p1', copy.deepcopy(self.SPEC))
            self.assertTrue(Path(spec.path).is_file())
            self.assertEqual(Path(spec.path).name, 'rcp0_p1.frame')
            with mock.patch.object(fs, 'read', side_effect=AssertionError('loaded')):
                self.assertEqual(spec['frame'], {'cell': (3, 4)})
                self.assertEqual(spec.get('routed_hulls', None), [])
                self.assertIn('fallbacks', spec)
                self.assertEqual((fs.placement_count(spec), fs.terrain_refs(spec), fs.has_angles(spec)), (2, True, True))
                copied = pickle.loads(pickle.dumps(spec))
                self.assertEqual((copied.path, copied.light, copied.loaded), (spec.path, spec.light, False))
            self.assertEqual(spec['variants'], self.SPEC['variants'])      # loads
            self.assertTrue(spec.loaded)
            spec.release()
            self.assertFalse(spec.loaded)

    def test_a_frame_changed_in_place_is_written_back_by_settle(self):
        with tempfile.TemporaryDirectory() as tmp:
            specs = [fs.spill(tmp, 'a', copy.deepcopy(self.SPEC)), fs.spill(tmp, 'b', copy.deepcopy(self.SPEC))]
            specs[0]['placements'].append({'ref': 3})
            specs[0]['variants'] = {}
            fs.settle(specs)
            self.assertFalse(specs[0].loaded)
            self.assertFalse(specs[1].loaded)
            self.assertEqual(fs.placement_count(specs[0]), 3)
            self.assertEqual(fs.read(specs[0].path)['variants'], {})
            self.assertEqual(fs.read(specs[1].path), self.SPEC)

    def test_the_counts_of_a_frame_in_memory(self):
        self.assertEqual((fs.placement_count(self.SPEC), fs.terrain_refs(self.SPEC), fs.has_angles(self.SPEC)),
                         (2, True, True))
        self.assertIsNone(fs.stored(self.SPEC))
        fs.release(self.SPEC)              # a frame in memory: nothing to do

    def test_the_mode_is_checked(self):
        with mock.patch.dict(os.environ, {fs.MODE_ENV: ''}):
            self.assertEqual(fs.mode(), 'disk')
        with mock.patch.dict(os.environ, {fs.MODE_ENV: 'cloud'}), self.assertRaises(ValueError):
            fs.mode()

    def test_the_method_keys_no_stage_and_the_module_ships(self):
        import build_cache
        self.assertIn(fs.MODE_ENV, build_cache.IGNORED_ENV)        # the same world files with each method
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('tools/chim/frame_store.py', 'tests/test_chim_frame_store.py'):
            self.assertIn(name, files)


class StoreTests(unittest.TestCase):
    def test_the_store_is_scratch_and_reads_one_frame_at_a_time(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {'AMIWIND_SCRATCH': tmp}):
            store = fs.Store()
            self.assertEqual(store.folder.parent, Path(tmp))
            path = store.parts_path('frame-0')
            fs.write(path, {'by_chunk': {'c': 1}, 'rows_in': [1], 'rows': ({'c': (b'', b'')}, {'n': 1})})
            frames = fs.StoredFrames(store, 'layout', [('stored', path, 5, 7), ('w', {}, [], 0, 0)], ['world', None])
            rows = fs.StoredFrames(store, 'rows', [('stored', path, 5, 7), ({}, {})])
            self.assertEqual(frames[0], ('world', {'c': 1}, [1], 5, 7))
            self.assertEqual(frames[1], ('w', {}, [], 0, 0))
            self.assertEqual(rows[0], ({'c': (b'', b'')}, {'n': 1}))
            self.assertTrue(rows.all_packed())
            self.assertEqual(len(list(rows)), 2)
            store.close()
            self.assertFalse(any(Path(tmp).iterdir()))


class PackPartsTests(unittest.TestCase):
    def test_terrain_totals_are_the_receipt_of_before(self):
        infos = {'0,0/0,0': {'tiles': 2, 'faces': 5, 'water_faces': 1, 'tree': object()},
                 '0,0/0,1': {'tiles': 3, 'faces': 7, 'water_faces': 0,
                             'hull_check': {'fallback': True, 'short': 1.5}},
                 '0,0/1,0': {'tiles': 1, 'faces': 1, 'water_faces': 2,
                             'hull_check': {'patched_rounds': 2, 'patched_nodes': 4}}}
        totals = fs.TerrainTotals()
        for key, info in infos.items():
            totals.add(key, info)
        before = {'tiles': 6, 'faces': 13, 'water_faces': 3, 'compiled_hull_fallbacks': ['0,0/0,1 1.5'],
                  'compiled_hull_patched': ['0,0/1,0 +4 nodes']}
        self.assertEqual(totals.receipt(), before)

    def test_the_writer_keeps_the_order_and_the_flags(self):
        from chim.world import write_if_changed
        for threads in (1, 4):
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / 'same').write_bytes(b'1')
                writer = fs.FileWriter(tmp, threads, write_if_changed)
                for name, data in (('same', b'1'), ('a/b', b'2'), ('new', b'3')):
                    writer.add(name, data)
                self.assertEqual(writer.finish(), [False, True, True])
                self.assertEqual(writer.names, ['same', 'a/b', 'new'])
                self.assertEqual((Path(tmp) / 'a' / 'b').read_bytes(), b'2')
        self.assertEqual(len(fs.Size(12)), 12)


class SameWorldEveryMethodTests(unittest.TestCase):
    """build_frames writes the same world files and receipt with each method (the fixture's two frames)."""

    @classmethod
    def setUpClass(cls):
        from test_chim_frames import frame_specs
        cls.tmp = tempfile.TemporaryDirectory()
        cls.a, cls.b, _ = frame_specs(Path(cls.tmp.name) / 'specs')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def build(self, mode, jobs):
        from chim.world import build_frames
        out = Path(self.tmp.name) / ('%s-%d' % (mode, jobs))
        a, b = copy.deepcopy(self.a), copy.deepcopy(self.b)
        with mock.patch.dict(os.environ, {fs.MODE_ENV: mode, 'AMIWIND_SCRATCH': str(Path(self.tmp.name) / 'scratch')}):
            store = fs.Store() if mode == 'disk' else None
            interner = fs.Interner() if mode != 'memory' else None
            frames = [fs.spill(store.folder, 'a', a), fs.spill(store.folder, 'b', b)] if store else [a, b]
            receipt = build_frames(out, frames, {'grain': 256, 'sector_chunks': 2}, jobs=jobs, store=store,
                                   interner=interner)
            if store is not None:
                self.assertFalse(any(f.loaded for f in frames))      # every frame dropped once packed
                store.close()
        return receipt, tree(out)

    def test_every_method_writes_the_same_world(self):
        want_receipt, want_files = self.build('memory', 1)
        self.assertTrue(want_files)
        for mode, jobs in (('intern', 1), ('disk', 1), ('disk', 2), ('intern', 2)):
            receipt, files = self.build(mode, jobs)
            self.assertEqual(files, want_files, (mode, jobs))
            self.assertEqual(receipt, want_receipt, (mode, jobs))


class PhaseMemoryTests(unittest.TestCase):
    def test_a_phase_records_the_process_memory(self):
        import build_profile
        found = build_profile.process_memory()
        if not Path('/proc/self/status').is_file():
            self.assertEqual(found, {})
            return
        self.assertGreater(found['rss_bytes'], 0)
        self.assertGreaterEqual(found['rss_peak_bytes'], found['rss_bytes'])
        with tempfile.TemporaryDirectory() as tmp, open(os.devnull, 'w') as null:
            sections = Path(tmp) / 'sections.jsonl'
            with mock.patch.object(build_profile, '_section_file', lambda: str(sections)):
                with build_profile.phase('probe', stream=null):
                    pass
            rows = build_profile.read_sections(sections)
        self.assertGreater(rows[0]['rss_bytes'], 0)
        self.assertGreaterEqual(rows[0]['rss_peak_bytes'], rows[0]['rss_bytes'])


if __name__ == '__main__':
    unittest.main()
