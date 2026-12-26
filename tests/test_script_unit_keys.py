# SPDX-License-Identifier: GPL-3.0-only
"""The player part, first-person part and shared animation table caches are keyed on the code their units run
(read only, no build; UNIT-CACHE-SCRIPT-KEY-MISSES-BAKE-CODE-77, UNIT-KEY-WHOLE-FILE-63).

The three caches were keyed on module paths as scripts. A module path counts as its script reach: its import-time code
and its main flow, never the functions nothing at import calls. So the player part key held 2 of the 65 units of
tools/prepare_player_parts.py and none of bake_part, the first-person key held 9 of 60 and the table key 6 of 73 of
tools/skeletal_actor.py and not stick_table; the bake code they run in other modules (the seam code, the reducers, the
skeletal encoder) and the settings it reads were in no key. An edit to any of them handed the stored parts, made by
the earlier code, to the next build: the v0.0.76-dev4 seam memo edit (tools/npc_seams.py) left the player part key as
it was. The first-person key also held the hands stage's own flow (tools/prepare_hands.py's prepare and what it
publishes), which no part runs. The caches are now keyed on _safe_bake (both part caches, actor_units.open_cache: its
reach and the settings it reads, with the game data) and on stick_table with the skeleton loader (the table).

This test reads each cache's key code from the tools' own opening code (reuse_all.unit_cache_openers), edits copies
of the checkout and works the keys out again in each:
- an edit to the bake code a part or a table runs changes that cache's key (on the code before this change it did
  not);
- an edit to code no unit runs (the hands stage's flow, the stage code that hands the units out, the resident bake
  beside the table) keeps the keys;
- the part keys hold the settings the bake reads.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

CACHES = ('player-fp-parts', 'player-parts', 'skeletal-table')
PROBE = r'''
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path[:0] = [str(root / 'tools'), str(root / 'src')]
import pass_cache
import reuse_all
out = {}
for opener in reuse_all.unit_cache_openers(root):
    if opener['name'] in %r and opener['scripts']:
        scripts = [tuple(s) if isinstance(s, list) else s for s in opener['scripts']]
        out[opener['name']] = pass_cache.source_digest(*scripts)
print(json.dumps(out))
''' % (CACHES,)
SKIP = shutil.ignore_patterns('.git', '__pycache__', 'out', 'docs', 'tests', '*.pyc')

# (tree, [(module, line the probe goes after)]): each tree is the checkout with one kind of edit
EDITS = {
    'fp-bake': [('tools/prepare_player_fp_parts.py', 'def bake_part(')],
    'pp-bake': [('tools/prepare_player_parts.py', 'def bake_part(')],
    'seams': [('tools/npc_seams.py', 'def simplify_body(')],
    'stick': [('tools/skeletal_actor.py', 'def stick_table(')],
    'hands-stage': [('tools/prepare_hands.py', 'def prepare(')],
    'stage-code': [('tools/prepare_player_fp_parts.py', 'def prepare('),
                   ('tools/prepare_player_parts.py', 'def prepare('),
                   ('tools/skeletal_actor.py', 'def skeletal_resident(')],
}


def insert_after(path, line_start, text):
    """TEXT as the first line of the body of the definition starting LINE_START (after its signature)."""
    source = path.read_text(encoding='utf-8')
    at = source.index('\n' + line_start) + 1
    end = source.index('):', at)
    end = source.index('\n', end) + 1
    path.write_text(source[:end] + text + source[end:], encoding='utf-8', newline='\n')


class ScriptUnitKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='script-keys-')
        top = Path(cls.temp.name)
        trees = {'base': top / 'base'}
        shutil.copytree(ROOT, trees['base'], ignore=SKIP)
        for name, edits in EDITS.items():
            trees[name] = top / name
            shutil.copytree(trees['base'], trees[name])
            for module, line in edits:
                insert_after(trees[name] / module, line, '    _probe = 1\n')
        # the trees' keys side by side (each probe analyses the whole checkout)
        runs = {name: subprocess.Popen([sys.executable, '-B', '-c', PROBE, str(tree)], stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, text=True) for name, tree in trees.items()}
        cls.keys = {}
        for name, run in runs.items():
            out, err = run.communicate()
            if run.returncode:
                raise AssertionError('probe %s: %s' % (name, err[-2000:]))
            cls.keys[name] = json.loads(out.strip().splitlines()[-1])

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def changed(self, tree):
        return sorted(name for name in CACHES if self.keys[tree].get(name) != self.keys['base'].get(name))

    def test_the_caches_open_on_the_code_their_units_run(self):
        import reuse_all
        openers = {o['name']: o['scripts'] for o in reuse_all.unit_cache_openers(ROOT) if o['name'] in CACHES}
        tools = ROOT / 'tools'
        self.assertEqual(openers, {
            'player-fp-parts': [[str(tools / 'prepare_player_fp_parts.py'), '_safe_bake']],
            'player-parts': [[str(tools / 'prepare_player_parts.py'), '_safe_bake']],
            'skeletal-table': [[str(tools / 'skeletal_actor.py'), 'stick_table'], str(tools / 'npc_geometry.py')]})
        self.assertEqual(sorted(self.keys['base']), sorted(CACHES))

    def test_an_edit_to_the_part_bake_rekeys_its_cache(self):
        self.assertIn('player-fp-parts', self.changed('fp-bake'))
        self.assertIn('player-parts', self.changed('pp-bake'))
        self.assertNotIn('skeletal-table', self.changed('fp-bake') + self.changed('pp-bake'))

    def test_an_edit_to_the_seam_code_rekeys_both_part_caches(self):
        """The v0.0.76-dev4 case: the seam code every part bake runs changed, the player part key did not."""
        self.assertEqual(self.changed('seams'), ['player-fp-parts', 'player-parts'])

    def test_an_edit_to_the_table_code_rekeys_the_table(self):
        self.assertIn('skeletal-table', self.changed('stick'))

    def test_an_edit_no_unit_runs_keeps_the_keys(self):
        """The hands stage's flow (in the first-person key before), the stage code that hands the units out and the
        resident bake beside the table."""
        self.assertEqual(self.changed('hands-stage'), [])
        self.assertEqual(self.changed('stage-code'), [])


# The bakes that play a shared table reach the line that opens its cache, so the opening change moved their keys once.
# (cache, its key code, this change's key, the v0.0.76 release build's key), worked out in the container on the
# dc3173656d tree and on this change; the stored units of the release line are found under the recorded form
# 'recorded v0.0.76' (build_cache.NESTED_KEY_RECORDED): the 2326 residents and the 575 appearances, counted against the
# stored records' keys.
RELEASE_KEYS = (
    ('npc-appearance', (('tools/npc_library.py', 'bake_standing'),),
     'c3b45ce00b20f8992634e52db4059d0bd98abfdb8c499bf3ad01824e9391b79f',
     'd50e7d948957f8f61da404e6c0ef5dc7df7ac7ccf0c10f18e9665df5e08cf2c8'),
    ('creature-model', (('tools/creature_library.py', '_unit'),),
     '571d3912e427d1b38edbf87362d212e41ae3d3c3d0faba9224ee3448f0e06bbb',
     '2d77fd28d9cf5b97f9ae6b798bdc5f9bf4c29a645c20816a5c7344a494564a3d'),
    ('resident-bake', (('tools/prepare_area.py', 'build_resident'), ('tools/prepare_area.py', 'publish_resident')),
     '053ae5a5ae36b0f71c8ac65a51fa9031b72e729252e0e0852a6b28d7fe7f0106',
     'b9dfc21985b72ba40303e77e463a6c1036b3c97c3911bdf479dfce2d55e3b558'),
    ('actor-hull-rows', (('tools/actor_hull_check.py', 'measure_task'),),
     '82b2442a83a22988318029bf00a5d2a211f7f344b1f768d58fa043b15ef131f8',
     '322815747d890e79d8f26d07e97198e149fdc333c26aa516c116a72f0a8969fd'),
)


class ReleaseUnitsFound(unittest.TestCase):
    """The units the v0.0.76 release line stored for the bakes that play a table are looked up while their code is
    as it was at this change: the opening line moved their keys, not what they make."""

    def test_the_release_keys_are_looked_up(self):
        import pass_cache
        for cache, entries, now, release in RELEASE_KEYS:
            with self.subTest(cache=cache):
                scripts = [(str(ROOT / path), function) for path, function in entries]
                if pass_cache.source_digest(*scripts) != now:
                    self.skipTest('the code %s runs changed since this change: its units are made again' % cache)
                self.assertIn(release, pass_cache.previous_digests(*scripts))


class PartKeySettings(unittest.TestCase):
    """The part caches hold the settings their bake reads (the body reducer, the seam stop, the root rule ...): with
    the module paths as scripts the key held none of them."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='part-settings-')
        self.addCleanup(self.temp.cleanup)
        environ = mock.patch.dict(os.environ, {'AMIWIND_PASS_CACHE': self.temp.name})
        environ.start()
        self.addCleanup(environ.stop)
        import pass_cache
        game = mock.patch.object(pass_cache, 'game_data_digest', lambda *a, **k: 'g' * 64)
        game.start()
        self.addCleanup(game.stop)

    def test_the_bake_settings_are_in_the_part_keys(self):
        import prepare_player_fp_parts
        import prepare_player_parts
        for module in (prepare_player_fp_parts, prepare_player_parts):
            with self.subTest(cache=module.UNIT_CACHE):
                cache = module._unit_cache()
                self.assertIsNotNone(cache)
                settings = cache.options['environment']
                for name in ('AMIWIND_NPC_BODY_REDUCER', 'AMIWIND_MESH_SEAM_STOP', 'AMIWIND_NPC_ROOT_RULE'):
                    self.assertIn(name, settings)
                with mock.patch.dict(os.environ, {'AMIWIND_NPC_BODY_REDUCER': 'probe-value'}):
                    other = module._unit_cache()
                self.assertNotEqual(cache.key('i' * 64), other.key('i' * 64))


if __name__ == '__main__':
    unittest.main()
