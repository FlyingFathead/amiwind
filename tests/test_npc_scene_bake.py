# SPDX-License-Identifier: GPL-3.0-only
"""The npcs stage's actor models are units on the stage's worker pool, kept by what each bake reads
(tools/npc_scene_bake.py, BUILD-UNIT-KEYS-BY-INPUT-BYTES-76).

The stage baked its two actors one after the other on one core (325 s in the v0.0.76-dev2 build, on the critical
path), and baked them again whenever the scene it copies changed: that build made both models byte for byte as the
build before it. Runs without game data: the bake is replaced by a function of the appearance and the palette, the
worker pool by thread pools that record their size (as tests/test_build_jobs_workers.py does).
(a) the units run on the pool: two actors, two workers, results in input order, the same as with one worker;
(b) a stored unit is taken from the cache byte for byte: the second run bakes nothing;
(c) a changed palette byte bakes both again, a changed appearance bakes that actor alone, and a stage run whose
    palette and appearances are unchanged bakes nothing (the rest of the scene is no input of a unit);
(d) --rebuild-unit npc-scene-actor:NAME bakes that actor again;
(e) the key is the bake: bake_actor's reach holds none of the scheduling and storing code of tools/npc_scene_bake.py
    and nothing of tools/prepare_npcs.py, and no whole repository module;
(f) the stage is pooled: its script takes --jobs and hands it to the bakes.
"""
from concurrent.futures import ThreadPoolExecutor
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / 'src', ROOT / 'tools'):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import build_parallel  # noqa: E402
import npc_scene_bake  # noqa: E402
import pass_cache  # noqa: E402

PALETTE = bytes(range(256)) * 3
ACTORS = [('fargoth', {'name': 'Fargoth', 'parts': ['a', 'b']}),
          ('imperial guard', {'name': 'Guard', 'parts': ['c']})]


class FakeBake:
    """A bake of the appearance and the palette only, counting its calls (thread-safe)."""

    def __init__(self):
        self.calls = []
        self.lock = threading.Lock()

    def __call__(self, task):
        data, appearance, palette = task
        with self.lock:
            self.calls.append(appearance['name'])
        body = json.dumps(appearance, sort_keys=True).encode() + hashlib.sha256(palette).digest()
        return {'model': b'IDPO' + body, 'frames': 8, 'vertices': len(body), 'triangles': 2 * len(body),
                'bounds': [[-1.5, -2.0, 0.0], [1.5, 2.0, 64.25]]}


@contextlib.contextmanager
def recorded_pools():
    sizes = []

    def factory(count):
        sizes.append(count)
        return ThreadPoolExecutor(max_workers=count)
    with mock.patch.object(build_parallel, 'process_pool', side_effect=factory):
        yield sizes


def quiet(*args, **kwargs):
    return None


class Units(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        environment = mock.patch.dict(os.environ)     # restored after the test
        environment.start()
        self.addCleanup(environment.stop)
        import build_costs
        for name in (build_parallel.ALLOWANCE_ENV, build_parallel.BUDGET_ENV, pass_cache.REBUILD_ENV, build_costs.ENV,
                     'AMIWIND_BUILD_JOBS'):
            os.environ.pop(name, None)

    def cache(self):
        return pass_cache.UnitCache(npc_scene_bake.UNIT_CACHE, {'game_data': 'test'}, 'test-sources',
                                    Path(self.temp.name) / 'cache')

    def bake(self, actors=ACTORS, palette=PALETTE, jobs=4, cache=None):
        fake = FakeBake()
        with recorded_pools() as sizes, contextlib.redirect_stdout(io.StringIO()):
            results = npc_scene_bake.bake_all('/owned', actors, palette, jobs, cache=cache or self.cache(), bake=fake,
                                              log=quiet)
        return results, fake.calls, sizes

    def test_units_run_on_the_pool_in_input_order(self):
        results, calls, sizes = self.bake()
        self.assertEqual(sorted(calls), ['Fargoth', 'Guard'])
        self.assertEqual(sizes, [2])                 # two actors, two workers of the four the stage holds
        expected = [FakeBake()((None, appearance, PALETTE)) for _, appearance in ACTORS]
        self.assertEqual(results, expected)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        serial, calls, sizes = self.bake(jobs=1, cache=pass_cache.UnitCache(
            npc_scene_bake.UNIT_CACHE, {'game_data': 'test'}, 'test-sources', Path(temp.name)))
        self.assertEqual((serial, sizes), (results, []))     # one worker: in the stage's process, the same results

    def test_stored_units_come_back_byte_for_byte(self):
        cache = self.cache()
        first, calls, _ = self.bake(cache=cache)
        self.assertEqual(len(calls), 2)
        again, calls, sizes = self.bake(cache=cache)
        self.assertEqual((calls, sizes), ([], []))
        self.assertEqual(again, first)
        self.assertIsInstance(again[0]['model'], bytes)

    def test_a_changed_input_byte_bakes_again_and_nothing_else_does(self):
        cache = self.cache()
        self.bake(cache=cache)
        palette = bytearray(PALETTE)
        palette[700] ^= 1
        changed, calls, _ = self.bake(palette=bytes(palette), cache=cache)
        self.assertEqual(sorted(calls), ['Fargoth', 'Guard'])
        self.assertEqual(changed, [FakeBake()((None, appearance, bytes(palette))) for _, appearance in ACTORS])
        other = [ACTORS[0], ('imperial guard', dict(ACTORS[1][1], parts=['c', 'd']))]
        _, calls, _ = self.bake(actors=other, cache=cache)
        self.assertEqual(calls, ['Guard'])
        _, calls, _ = self.bake(actors=other, cache=cache)
        self.assertEqual(calls, [])

    def test_rebuild_unit_names_one_actor(self):
        cache = self.cache()
        self.bake(cache=cache)
        with mock.patch.dict(os.environ, {pass_cache.REBUILD_ENV: 'npc-scene-actor:imperial guard'}):
            _, calls, _ = self.bake(cache=cache)
        self.assertEqual(calls, ['Guard'])

    def test_a_failed_actor_is_named_after_the_other_is_kept(self):
        cache = self.cache()
        fake = FakeBake()

        def bake(task):
            if task[1]['name'] == 'Guard':
                raise ValueError('seam stop')
            return fake(task)
        with recorded_pools(), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, 'imperial guard: ValueError: seam stop'):
                npc_scene_bake.bake_all('/owned', ACTORS, PALETTE, 4, cache=cache, bake=bake, log=quiet)
        _, calls, _ = self.bake(cache=cache)
        self.assertEqual(calls, ['Guard'])

    def test_no_cache_bakes_every_actor(self):
        fake = FakeBake()
        with mock.patch.object(npc_scene_bake, 'unit_cache', return_value=None), recorded_pools(), \
                contextlib.redirect_stdout(io.StringIO()):
            results = npc_scene_bake.bake_all('/owned', ACTORS, PALETTE, 2, bake=fake, log=quiet)
        self.assertEqual(len(fake.calls), 2)
        self.assertEqual(len(results), 2)

    def test_unit_inputs_hold_what_the_bake_reads(self):
        inputs = npc_scene_bake.unit_inputs('fargoth', ACTORS[0][1], PALETTE)
        self.assertEqual(inputs['palette_sha256'], hashlib.sha256(PALETTE).hexdigest())
        self.assertEqual(inputs['appearance'], ACTORS[0][1])
        self.assertEqual(inputs['idle_frames'], 8)
        self.assertIn(inputs['root_rule'], ('legacy', 'morrowind'))
        self.assertEqual(inputs['format'], npc_scene_bake.FORMAT)


class UnitKey(unittest.TestCase):
    """The unit key is what bake_actor runs: never the stage script, the scheduling or the storing."""

    @classmethod
    def setUpClass(cls):
        from build_cache import SourceIndex
        cls.index = SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        cls.python, _, cls.uncertain, cls.units = cls.index.entry_units(ROOT / 'tools/npc_scene_bake.py', 'bake_actor')

    def test_the_reach_is_the_bake(self):
        self.assertFalse(self.uncertain)
        own = set(self.units.get('tools/npc_scene_bake.py', ()))
        self.assertIn('bake_actor', own)
        self.assertFalse(own & {'bake_all', 'unit_cache', 'unit_inputs', 'pack', 'unpack'}, own)
        self.assertNotIn('tools/prepare_npcs.py', self.python)
        for module in ('tools/npc_geometry.py', 'src/mwad/audit.py'):
            self.assertIn(module, self.python)

    def test_the_cache_is_keyed_on_bake_actor(self):
        with mock.patch.object(pass_cache, 'game_data_digest', return_value='g' * 64), \
                mock.patch.object(pass_cache, 'folder', return_value=Path(tempfile.gettempdir())):
            cache = npc_scene_bake.unit_cache()
        entry = (str(ROOT / 'tools/npc_scene_bake.py'), 'bake_actor')
        self.assertEqual(cache.sources, pass_cache.source_digest(entry))
        self.assertEqual(cache.name, npc_scene_bake.UNIT_CACHE)

    def test_no_input_lock_no_cache(self):
        with mock.patch.object(pass_cache, 'game_data_digest', return_value=None):
            self.assertIsNone(npc_scene_bake.unit_cache())


class PooledStage(unittest.TestCase):
    def test_the_script_takes_jobs_and_hands_them_on(self):
        import prepare_npcs
        seen = {}

        def prepare(data, scene, out, ffmpeg='ffmpeg', jobs=None):
            seen['jobs'] = jobs
            return {}
        # main() sets the NPC root rule's variable for the stage (npc_geometry.ROOT_RULE_ENV): kept inside the test
        with mock.patch.object(prepare_npcs, 'prepare', side_effect=prepare), mock.patch.dict(os.environ), \
                mock.patch.object(sys, 'argv', ['prepare_npcs.py', '--data-files', '/owned', '--scene', '/s', '--out',
                                                '/o', '--jobs', '5']), contextlib.redirect_stdout(io.StringIO()):
            prepare_npcs.main()
        self.assertEqual(seen['jobs'], 5)

    def test_the_stage_bakes_through_the_units(self):
        text = (ROOT / 'tools/prepare_npcs.py').read_text(encoding='utf-8')
        body = text[text.index('def prepare('):text.index('def main(')]
        self.assertIn('bake_all(data,', body)
        for serial in ('assemble(', 'bake(shapes', 'animated_mdl('):
            self.assertNotIn(serial, body)


if __name__ == '__main__':
    unittest.main()
