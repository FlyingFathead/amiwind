# SPDX-License-Identifier: GPL-3.0-only
"""The hidden surface, zone walk, settlements table, ambient table and CHIM validation caches are keyed on the code
their units run (read only, no build; UNIT-CACHE-PLAIN-PATH-KEYS-MISS-WORKER-77).

The five caches were opened on module paths. A module path counts as its script reach: its import-time code and its
main flow, never the functions nothing at import calls. So:
- hidden-surface-cull (tools/hidden_surface_build.py and tools/cull_bsp_hidden.py) held 2 of the first module's 12 units
  and 2 of the second's 3, not cull_bsp, the cull itself, nor _hidden_output, and none of 20 units in 8 files the cull
  runs (two of the files not at all);
- chim-zone-walk (tools/chim/zone_sim.py) held 3 of its 15 units, not _walk_route, the route worker, and 649 engine
  files no route reads (the zone library's bytes are in each route's own key);
- tp-places-table (tools/tp_places_lut.py) held 23 of its 52 units, not layer_inputs, layer_tags or exterior_cells,
  and none of the CHIM modules layer_inputs reads the frames with;
- npc-ambient-table (tools/ambient_lut.py) held 29 of its 32 units (its workers' code with them), and also a file its
  workers never read (src/mwad/masters.py) and a setting they never read (AMIWIND_ROOM_PLACED);
- chim-validate (tools/chim/validate.py) held 66 of its 72 units, not early_frame_failures or _early_chunks (the frame's
  early checks, one of its three units), nor build_parallel.live_jobs, and 23 files no unit reads; no setting at all.
An edit to code a unit runs handed the stored units, made by the earlier code, to the next build. Each cache is now
keyed on its workers (hidden_surface_build._hidden_output with cull_bsp_hidden.cull_bsp; zone_sim._walk_route;
tp_places_lut.layer_inputs, layer_tags and build_master; ambient_lut.room_table and build_master;
validate.early_frame_failures, _early_chunks, _chunk_checks and _model_checks) and on the settings that code reads.

This test reads each cache's key code from the tools' own opening code (reuse_all.unit_cache_openers with the pass
caches), edits copies of the checkout and works the keys out again in each:
- an edit to code a unit runs changes that cache's key (on the code before this change, only the ambient table's did);
- an edit to the stage code that opens the caches and hands the units out keeps every key (before, the validation's
  and the zone walk's flow were in their keys);
- the keys hold the settings their workers read.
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

CACHES = ('hidden-surface-cull', 'chim-zone-walk', 'tp-places-table', 'npc-ambient-table', 'chim-validate')
PROBE = r'''
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path[:0] = [str(root / 'tools'), str(root / 'src')]
import pass_cache
import reuse_all
out = {}
for opener in reuse_all.unit_cache_openers(root, passes=True):
    if opener['name'] in %r and opener['scripts']:
        scripts = [tuple(s) if isinstance(s, list) else s for s in opener['scripts']]
        value = pass_cache.source_digest(*scripts)
        if out.setdefault(opener['name'], value) != value:
            out[opener['name']] = 'two openers, two keys'
print(json.dumps(out))
''' % (CACHES,)
SKIP = shutil.ignore_patterns('.git', '__pycache__', 'out', 'docs', 'tests', '*.pyc')

# (tree, [(file, line the probe goes after, or None to append a line to a data file)]): each tree is the checkout
# with one kind of edit
EDITS = {
    'cull': [('tools/cull_bsp_hidden.py', 'def cull_bsp(')],
    'hidden-output': [('tools/hidden_surface_build.py', 'def _hidden_output(')],
    'walk-route': [('tools/chim/zone_sim.py', 'def _walk_route(')],
    'tp-layers': [('tools/tp_places_lut.py', 'def layer_inputs(')],
    'tp-tags': [('tools/tp_places_lut.py', 'def layer_tags(')],
    'tp-cells': [('tools/tp_places_lut.py', 'def exterior_cells(')],
    'ambient-rooms': [('tools/ambient_lut.py', 'def room_table(')],
    'early-checks': [('tools/chim/validate.py', 'def _early_chunks(')],
    'early-frame': [('tools/chim/validate.py', 'def early_frame_failures(')],
    'live-jobs': [('tools/build_parallel.py', 'def live_jobs(')],
    # the stage code: it opens the caches, hands the units out and reports them; no unit runs it
    'stage-code': [('tools/hidden_surface_build.py', 'def cull_staged_maps('),
                   ('tools/chim/zone_sim.py', 'def require_zone_walk('),
                   ('tools/tp_places_lut.py', 'def image_step('),
                   ('tools/ambient_lut.py', 'def image_step('),
                   ('tools/chim/validate.py', 'def validate(')],
}


def insert_after(path, line_start, text):
    """TEXT as the first line of the body of the definition starting LINE_START (after its signature)."""
    source = path.read_text(encoding='utf-8')
    at = source.index('\n' + line_start) + 1
    end = source.index('):', at)
    end = source.index('\n', end) + 1
    path.write_text(source[:end] + text + source[end:], encoding='utf-8', newline='\n')


class PlainPathUnitKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='plain-keys-')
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
        openers = {}
        for row in reuse_all.unit_cache_openers(ROOT, passes=True):
            if row['name'] in CACHES:
                openers.setdefault(row['name'], [])
                if row['scripts'] not in openers[row['name']]:
                    openers[row['name']].append(row['scripts'])
        tools = ROOT / 'tools'
        self.assertEqual(openers, {
            'hidden-surface-cull': [[[str(tools / 'hidden_surface_build.py'), '_hidden_output'],
                                     [str(tools / 'cull_bsp_hidden.py'), 'cull_bsp']]],
            'chim-zone-walk': [[[str(tools / 'chim/zone_sim.py'), '_walk_route']]],
            'tp-places-table': [[[str(tools / 'tp_places_lut.py'), function]
                                 for function in ('layer_inputs', 'layer_tags', 'build_master')]],
            'npc-ambient-table': [[[str(tools / 'ambient_lut.py'), function]
                                   for function in ('room_table', 'build_master')]],
            # both openers of the validation's cache (with a tally and without) key the same code
            'chim-validate': [[[str(tools / 'chim/validate.py'), function] for function in (
                'early_frame_failures', '_early_chunks', '_chunk_checks', '_model_checks')]]})
        self.assertEqual(sorted(self.keys['base']), sorted(CACHES))

    def test_an_edit_to_the_cull_rekeys_the_hidden_surface_cache(self):
        self.assertEqual(self.changed('cull'), ['hidden-surface-cull'])
        self.assertEqual(self.changed('hidden-output'), ['hidden-surface-cull'])

    def test_an_edit_to_the_route_worker_rekeys_the_zone_walk(self):
        self.assertEqual(self.changed('walk-route'), ['chim-zone-walk'])

    def test_an_edit_to_the_cell_sets_rekeys_the_settlements_table(self):
        """layer_inputs makes the base cells and the frames build_master reads; the inputs hold only the cells of
        the layers alone, so its code is in the key."""
        for tree in ('tp-layers', 'tp-tags', 'tp-cells'):
            with self.subTest(tree=tree):
                self.assertEqual(self.changed(tree), ['tp-places-table'])

    def test_an_edit_to_the_room_table_rekeys_the_ambient_table(self):
        self.assertEqual(self.changed('ambient-rooms'), ['npc-ambient-table'])

    def test_an_edit_to_the_early_frame_checks_rekeys_the_validation(self):
        """early_frame_failures stores the frame's early checks (the failures of _early_chunks, sorted, and the
        samples decided at a face edge); neither was in the key."""
        self.assertEqual(self.changed('early-checks'), ['chim-validate'])
        self.assertEqual(self.changed('early-frame'), ['chim-validate'])
        self.assertIn('chim-validate', self.changed('live-jobs'))

    def test_an_edit_to_the_stage_code_keeps_the_keys(self):
        """The code that opens the caches, hands the units out and reports them: the validation's and the zone walk's
        stage flow were in their keys before."""
        self.assertEqual(self.changed('stage-code'), [])


class PlainPathKeySettings(unittest.TestCase):
    """The caches hold the settings their workers read: the pass caches held none."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='plain-settings-')
        self.addCleanup(self.temp.cleanup)
        environ = mock.patch.dict(os.environ, {'AMIWIND_PASS_CACHE': self.temp.name})
        environ.start()
        self.addCleanup(environ.stop)

    def test_the_validation_key_holds_the_settings_its_checks_read(self):
        """The model conversion switches the checks' code reads (AMIWIND_TEXINFO_SNAP, AMIWIND_NO_EMISSIVE): each value
        is its own key, in both openers, and a changed value is seen at the next opening (which settings count is
        worked out once per process, their values at every opening)."""
        from chim import validate
        for counted in (False, True):
            with self.subTest(counted=counted):
                cache = validate.check_cache(counted=counted)
                self.assertIsNotNone(cache)
                for name in ('AMIWIND_TEXINFO_SNAP', 'AMIWIND_NO_EMISSIVE'):
                    self.assertIn(name, cache.options['environment'])
                    with mock.patch.dict(os.environ, {name: 'probe-value'}):
                        other = validate.check_cache(counted=counted)
                    self.assertEqual(other.options['environment'][name], 'probe-value')
                    self.assertNotEqual(cache.key('i' * 64), other.key('i' * 64))
                again = validate.check_cache(counted=counted)
                self.assertEqual(cache.key('i' * 64), again.key('i' * 64))
                if counted:
                    for opened in (cache, again):
                        opened.summary()

    def test_the_settings_no_check_reads_are_not_in_the_validation_key(self):
        """The stage's own settings (the lava, the collision tables, the frame's file kind) stay out: the frames'
        bytes in each unit's key hold what they change."""
        import pass_cache
        from chim import validate
        cache = validate.check_cache()
        offered = pass_cache.environment(validate.__file__)
        for name in ('AMIWIND_LAVA', 'AMIWIND_COLLISION_UNDERSIDE', 'AMIWIND_CHIM_FRAME_EXT'):
            self.assertIn(name, offered)
            self.assertNotIn(name, cache.options['environment'])

    def test_the_ambient_table_key_leaves_out_the_setting_its_workers_never_read(self):
        """The module's path offered AMIWIND_ROOM_PLACED (the placed creatures of the rooms, read by the actor table,
        not by the room table or the master's records): opened as image_step opens it, the key leaves it out."""
        import ambient_lut
        import pass_cache
        import unit_store
        entries = ((ambient_lut.__file__, 'room_table'), (ambient_lut.__file__, 'build_master'))
        cache = unit_store.bake_keyed_cache(
            'npc-ambient-table', {}, pass_cache.source_digest(*entries), pass_cache.previous_digests(*entries),
            (ambient_lut.__file__,), pass_cache.covered_lines(*entries), entries=entries)
        self.assertIn('AMIWIND_ROOM_PLACED', pass_cache.environment(ambient_lut.__file__))
        self.assertNotIn('AMIWIND_ROOM_PLACED', cache.options['environment'])

    def test_every_setting_the_workers_name_is_offered_to_the_key(self):
        """The settings named anywhere in each cache's worker reach (but those that never count in a key,
        build_cache.IGNORED_ENV) are all among the settings of the module paths the key's settings are taken from
        (pass_cache.environment), of which the key keeps those the workers' code reads (unit_store.keyed_environment);
        and no worker builds a setting's name at run time (that would put every setting into the stage keys)."""
        import build_cache
        import pass_cache
        import reuse_all
        import unit_store
        from build_scratch import ENV as SCRATCH_ENV
        index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        seen = set()
        for row in reuse_all.unit_cache_openers(ROOT, passes=True):
            if row['name'] not in CACHES or row['name'] in seen:
                continue
            seen.add(row['name'])
            entries = [tuple(s) for s in row['scripts']]
            constants, uncertain = [], False
            for path, function in entries:
                python, _, unsure, units = index.entry_units(Path(path).resolve(), function)
                uncertain |= unsure
                for module in python:
                    symbols = index._module_symbols(module)
                    for unit in units.get(module) or symbols['units']:
                        constants += list((symbols['units'].get(unit) or {}).get('constants') or ())
            named = build_cache.environment_names(constants, uncertain) - build_cache.IGNORED_ENV
            named.discard(SCRATCH_ENV)             # where scratch is never counts (pass_cache.environment)
            offered = pass_cache.environment(*sorted({p for p, _ in entries}))
            keyed, _ = unit_store.keyed_environment(offered, entries)
            with self.subTest(cache=row['name']):
                self.assertNotIn(build_cache.ENV_ANY, named)
                self.assertEqual(sorted(named - set(offered)), [])
                self.assertLessEqual(set(keyed), set(offered))


if __name__ == '__main__':
    unittest.main()
