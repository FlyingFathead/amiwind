# SPDX-License-Identifier: GPL-3.0-only
"""Nested key code (tools/build_cache.py NESTED_KEY_CODE; UNIT-KEY-WHOLE-FILE-63, its v0.0.76-dev2 sighting;
BUILD-UNIT-KEYS-BY-INPUT-BYTES-76): a function that only makes the key of a cache nested in a unit's bake
(npc_lod.code_identity, the resident asset pool's key: the source text of whole modules) leaves that unit's key. An edit
to a function the unit never runs then re-keys no unit, an edit on the unit's own path still does, the rule holds only
while no other reached unit names that function, stage keys keep it, the units stored under the earlier form are found
without being made again, and no unit key takes a repository module whole but the ones listed here, so a whole-module
key that comes back fails this test."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_cache  # noqa: E402
import pass_cache  # noqa: E402

NESTED = ('tools/npc_lod.py', 'code_identity')
RESIDENT = (('tools/prepare_area.py', 'build_resident'), ('tools/prepare_area.py', 'publish_resident'))

LOD = '''import inspect

import heavy

BAKE_MODULES = ('heavy',)


def code_identity():
    import heavy
    modules = {'heavy': heavy}
    return '\\n'.join(inspect.getsource(modules[name]) for name in BAKE_MODULES)


def _pool(settings):
    from file_cache import FileCache
    return FileCache(settings.get('pool'), 'resident-assets', {'code': code_identity()})


def resident_bake(points, settings):
    pool = _pool(settings)
    return pool, heavy.used(points)
'''
HEAVY = '''def used(points):
    return [p * 2 for p in points]


def unused(points):
    return [p * 3 for p in points]
'''
AREA = '''import npc_lod


def build_resident(task):
    points, settings = task
    return npc_lod.resident_bake(points, settings)
'''


class Repo:
    """A repository of the rule's shape: a unit worker (build_resident) whose bake opens a nested pool keyed on the
    whole source of a module (code_identity), of which the bake runs one function (heavy.used)."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'tools').mkdir()
        self.write('tools/npc_lod.py', LOD)
        self.write('tools/heavy.py', HEAVY)
        self.write('tools/prepare_area.py', AREA)

    def write(self, rel, text):
        (self.root / rel).write_text(text, encoding='utf-8')

    def edit(self, rel, old, new):
        text = (self.root / rel).read_text(encoding='utf-8')
        assert old in text, (rel, old)
        self.write(rel, text.replace(old, new))

    def index(self, form=pass_cache.PASS_KEY_FORM, **options):
        return build_cache.SourceIndex(self.root, top_format=form, **options)

    def units(self, form=pass_cache.PASS_KEY_FORM, **options):
        return self.index(form, **options).entry_units(self.root / 'tools/prepare_area.py', 'build_resident')[3]

    def digest(self, **options):
        value, _, uncertain = self.index(**options).entry_digest(self.root / 'tools/prepare_area.py', 'build_resident')
        assert not uncertain
        return value

    def stop(self, form=pass_cache.PASS_KEY_FORM):
        return self.index(form).nested_key_stop(self.root / 'tools/prepare_area.py', 'build_resident')


class NestedKeyCode(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.tmp.cleanup()

    def test_the_unit_key_leaves_the_nested_key_code(self):
        self.assertEqual(self.repo.stop(), frozenset({NESTED}))
        units = self.repo.units()
        self.assertIn('used', units['tools/heavy.py'])
        self.assertNotIn('unused', units['tools/heavy.py'])
        self.assertNotIn('code_identity', units['tools/npc_lod.py'])
        self.assertIn('_pool', units['tools/npc_lod.py'])

    def test_the_earlier_form_follows_it_whole(self):
        units = self.repo.units(nested_keys=False)
        self.assertIn('unused', units['tools/heavy.py'])
        self.assertIn('code_identity', units['tools/npc_lod.py'])
        self.assertIn({'nested_keys': False}, build_cache.OLDER_UNIT_KEY_FORMS)
        for form in build_cache.OLDER_UNIT_KEY_FORMS:
            value = form.get('nested_keys')
            self.assertTrue(value is False or value in build_cache.NESTED_KEY_RECORDED, form)

    def test_a_recorded_form_finds_the_units_stored_then(self):
        """A recorded form (NESTED_KEY_RECORDED) gives an entry the digest it had then while the code the unit runs is
        what it was, whatever the nested code holds now; once that code changes, it gives today's digest."""
        entry = ('tools/prepare_area.py', 'build_resident')
        then, now = self.repo.digest(nested_keys=False), self.repo.digest()
        self.assertNotEqual(then, now)
        with mock.patch.dict(build_cache.NESTED_KEY_RECORDED, {'recorded test': {entry: (now, then)}}):
            self.assertEqual(self.repo.digest(nested_keys='recorded test'), then)
            self.repo.edit('tools/heavy.py', 'p * 3', 'p * 4')              # code the unit never runs
            self.assertNotEqual(self.repo.digest(nested_keys=False), then)
            self.assertEqual(self.repo.digest(nested_keys='recorded test'), then)
            self.repo.edit('tools/heavy.py', 'p * 2', 'p * 5')              # code the unit runs
            self.assertEqual(self.repo.digest(nested_keys='recorded test'), self.repo.digest())
            self.assertNotEqual(self.repo.digest(), now)
        self.assertEqual(self.repo.digest(nested_keys='recorded test'), self.repo.digest(), 'no row: no other digest')

    def test_an_edit_the_unit_never_runs_rekeys_no_unit(self):
        for rel, old, new in (('tools/heavy.py', 'p * 3', 'p * 4'),                       # an unreached function
                              ('tools/npc_lod.py', "BAKE_MODULES = ('heavy',)",            # the pool's own key code
                               "BAKE_MODULES = ('heavy', 'inspect')")):
            with self.subTest(rel=rel, edit=new):
                before, whole = self.repo.digest(), self.repo.digest(nested_keys=False)
                self.repo.edit(rel, old, new)
                self.assertEqual(self.repo.digest(), before)
                self.assertNotEqual(self.repo.digest(nested_keys=False), whole)

    def test_an_edit_on_the_units_own_path_rekeys(self):
        for rel, old, new in (('tools/heavy.py', 'p * 2', 'p * 5'),
                              ('tools/npc_lod.py', 'return pool, heavy.used(points)', 'return pool, heavy.used(points)[::-1]'),
                              ('tools/prepare_area.py', 'points, settings = task', 'settings, points = task')):
            with self.subTest(rel=rel, edit=new):
                before = self.repo.digest()
                self.repo.edit(rel, old, new)
                self.assertNotEqual(self.repo.digest(), before)

    def broken_by(self, rel, text):
        """True when, with REL written as TEXT, the rule no longer holds and an unreached edit re-keys."""
        self.repo.write(rel, text)
        if self.repo.stop():
            return False
        before = self.repo.digest()
        self.repo.edit('tools/heavy.py', 'p * 3', 'p * 4')
        return self.repo.digest() != before

    def test_another_unit_that_names_it_keeps_the_whole_reach(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', AREA.replace(
            '    return npc_lod.resident_bake(points, settings)',
            '    npc_lod.code_identity()\n    return npc_lod.resident_bake(points, settings)')))

    def test_a_from_import_of_it_keeps_the_whole_reach(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', AREA.replace(
            'import npc_lod\n', 'import npc_lod\nfrom npc_lod import code_identity as ident\n').replace(
            '    points, settings = task\n', '    points, settings = task\n    ident()\n')))

    def test_a_bare_use_of_its_module_keeps_the_whole_reach(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', AREA.replace(
            '    points, settings = task\n', '    points, settings = task\n    print(npc_lod)\n')))

    def test_stage_keys_keep_it(self):
        self.assertEqual(self.repo.stop(build_cache.STAGE_TOP_FORMAT), frozenset())
        units = self.repo.units(build_cache.STAGE_TOP_FORMAT)
        self.assertIn('code_identity', units['tools/npc_lod.py'])


class ResidentKey(unittest.TestCase):
    """The rule on the repository's own code."""

    @classmethod
    def setUpClass(cls):
        cls.index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)

    def test_the_rule_names_real_code(self):
        for (path, unit), consumers in build_cache.NESTED_KEY_CODE.items():
            self.assertIn(unit, self.index._module_symbols(path)['units'], (path, unit))
            for consumer_path, consumer in consumers:
                self.assertIn(consumer, self.index._module_symbols(consumer_path)['units'], consumer)
        # the pool hands the identity to its own key and to nothing else
        pool = self.index._module_symbols('tools/npc_lod.py')['texts']['_pool']
        self.assertIn("{'code': code_identity()}", pool)
        self.assertEqual(pool.count('code_identity'), 1)

    def test_the_resident_key_runs_no_converter_flow(self):
        """v0.0.76-dev2: prepare_scenery.export_refs (the scenery converter's model export) re-keyed every resident,
        though no resident runs it; it was in the key only through code_identity's whole modules."""
        # build_resident reaches the pool (npc_lod.resident_bake); publish_resident never reaches npc_lod
        self.assertEqual(self.index.nested_key_stop(ROOT / RESIDENT[0][0], RESIDENT[0][1]), frozenset({NESTED}))
        self.assertEqual(self.index.nested_key_stop(ROOT / RESIDENT[1][0], RESIDENT[1][1]), frozenset())
        for path, function in RESIDENT:
            with self.subTest(entry=function):
                python, _, uncertain, units = self.index.entry_units(ROOT / path, function)
                self.assertFalse(uncertain)
                self.assertNotIn('code_identity', units.get('tools/npc_lod.py', ()))
                scenery = units.get('tools/prepare_scenery.py', set())
                self.assertFalse({'export_refs', 'prepare', 'main', '<main>'} & scenery, sorted(scenery))
                self.assertNotIn('tools/resample.py', python)
                self.assertNotIn('tools/texture_decode.py', python)

    def test_the_recorded_rows(self):
        """The digest of build_resident with the nested code left out is the same on the v0.0.76-dev1 build source,
        the v0.0.76-dev2 build source and the v0.0.76-dev3 line (worked out in the container), and the recorded forms
        give it the digest it had with the nested code followed in the dev2 and the dev1 build sources: the parts of
        the keys the dev2 build and the v0.0.73-dev6 builds stored their residents under."""
        rows = build_cache.NESTED_KEY_RECORDED
        self.assertEqual(rows['recorded v0.0.76-dev2'][RESIDENT[0]], (NEW_BUILD_RESIDENT, DEV2_BUILD_RESIDENT))
        self.assertEqual(rows['recorded v0.0.76-dev1'][RESIDENT[0]], (NEW_BUILD_RESIDENT, DEV1_BUILD_RESIDENT))
        for label in rows:
            self.assertIn({'nested_keys': label}, build_cache.OLDER_UNIT_KEY_FORMS)

    def test_the_stored_residents_are_found_while_their_code_is_the_same(self):
        """Among the keys the resident cache looks a unit up under (prepare_area.open_residents:
        unit_store.bake_keyed_cache, the older key forms and the LEGACY_SOURCES row of the key): the v0.0.76 release
        line's, under which the v0.0.76-dev4 build stored every resident (2326, the whole set; the release builds took
        them from there). The keys before it (the dev3 line's, the v0.0.76-dev2 build's, the v0.0.73-dev6 builds') are
        no longer among them: the LEGACY_SOURCES row is read for the cache's current key only, and their residents
        are older copies of the same set."""
        import prepare_area
        import unit_store
        scripts = [(str(ROOT / p), f) for p, f in RESIDENT]
        if pass_cache.source_digest(*scripts) != NEW_RESIDENT_KEY:
            self.skipTest('the code a resident runs changed since the recorded builds: their residents are made again')
        looked_up = pass_cache.previous_digests(*scripts) + unit_store.legacy_sources(prepare_area.RESIDENT_UNIT,
                                                                                      NEW_RESIDENT_KEY)
        self.assertIn(RELEASE_RESIDENT_KEY, looked_up)


# The resident unit key (the two workers' digests) with the nested code left out, and the keys stored residents carry
# (from the builds' provenance records): the v0.0.76-dev2 build's, and the v0.0.73-dev6 builds' (reused by v0.0.76-dev1).
# The dev3 line's key since the unit-key merge of v0.0.76-keycut (ce5836ffe6: unit keys on the engine files their
# readers read) was 20e0249463c7 (worked out in place on the line at 6d5e894f50, where both stored keys were among its
# previous digests). The reduction memo (ecf193dd5e, RESIDENT-BAKE-VIVEC-COST-59) moved it to b9dfc21985b7 and added
# the unit_store LEGACY_SOURCES row from it to the dev3 key and the keys that key looked up (54 residents compared byte
# for byte). The dev4 line's room roof rows (b8e782474, 735c35fbb) moved it to 2c0e931f5994 through the room roof
# table, which no resident reads: it counts as its fixed value since build_cache CONSTANT_NAMED_TABLES
# (RESIDENT-KEY-MOVED-BY-REDUCTION-MEMO-76), so the key is b9dfc21985b7 again (worked out in the container on the
# v0.0.76-reskey branch from the dev4 line head e6c7e1d3e5), and its row finds every stored key below. It was the key
# of the v0.0.76 release builds (RELEASE_RESIDENT_KEY), under which v0.0.76-dev4 stored all 2326 residents. The shared
# animation table cache's opening code (skeletal_actor.cached_table, UNIT-CACHE-SCRIPT-KEY-MISSES-BAKE-CODE-77), which
# a resident's bake reaches, moved it to d15866fb4637 (worked out in the container on the v0.0.77-unitkeys branch); the
# recorded form 'recorded v0.0.76' (build_cache NESTED_KEY_RECORDED) gives the release key among its previous digests.
NEW_RESIDENT_KEY = '053ae5a5ae36b0f71c8ac65a51fa9031b72e729252e0e0852a6b28d7fe7f0106'
RELEASE_RESIDENT_KEY = 'b9dfc21985b72ba40303e77e463a6c1036b3c97c3911bdf479dfce2d55e3b558'
DEV3_RESIDENT_KEY = '20e0249463c764ba258c33a0e209f09cc31dd0763e98da5ab73acae72ecb1927'
DEV2_RESIDENT_KEY = 'f03dbaa9f39c08d1937ac73afde15c9f457c834baed0ef34b6c32dd1416e1e43'
DEV6_RESIDENT_KEY = 'b31fe106d276657ac8a6e5ba924b4861c832d43246bbf5168bda068fc67050d3'
NEW_BUILD_RESIDENT = '17c03ede296059c839d93fe8f0aa82fc8684b8f49de264895246af6c449b57c9'
DEV2_BUILD_RESIDENT = 'fd0b8c65a52328734e1f0dca8616cc8ac9b18238f50c5dcdcb860c3c08af225f'
DEV1_BUILD_RESIDENT = '5932bffb412431b709b91355870733551bebe59a4d5c34d46c32cb0640dacb89'


class NoUnitIsMadeAgain(unittest.TestCase):
    """A cache as the v0.0.76-dev2 build left it (its residents stored under the earlier key form) and this key code:
    every resident is found, none is made again, and each is stored again under the new key."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.environ = mock.patch.dict(os.environ, {'AMIWIND_PASS_CACHE': self.tmp.name})
        self.environ.start()

    def tearDown(self):
        self.environ.stop()
        self.tmp.cleanup()

    def open(self, sources, previous):
        import prepare_area
        from unit_store import WORK_PLACE_SETTINGS, bake_keyed_cache
        entries = tuple((prepare_area.__file__, function) for _, function in RESIDENT)
        return bake_keyed_cache(prepare_area.RESIDENT_UNIT, {}, sources, previous, (prepare_area.__file__,),
                                neutral=WORK_PLACE_SETTINGS, entries=entries)

    def residents(self):
        return [({'entry': {'name': name}, 'format': 1, 'palette': 'p' * 64}, {'identifier': name},
                 {'progs/a_%s.mdl' % name: name.encode() * 40, 'sound/npc/%s.wav' % name: b'RIFF' + name.encode()})
                for name in ('fargoth', 'caius cosades', 'jobasha', 'elone')]

    def check_found(self, stored_under, previous):
        made = self.open(stored_under, ())
        for inputs, row, files in self.residents():
            made.store_files(inputs, row, files)
        cache = self.open(pass_cache.source_digest(*[(str(ROOT / p), f) for p, f in RESIDENT]), previous)
        remade = [inputs['entry']['name'] for inputs, row, files in self.residents() if cache.load_unit(inputs) is None]
        self.assertEqual(remade, [], 'residents made again')
        # stored again under the new key: found with no older key at all
        again = self.open(cache.sources, ())
        for inputs, row, files in self.residents():
            self.assertEqual(again.load_unit(inputs), (row, files))

    def test_the_earlier_form_of_this_checkout(self):
        scripts = [(str(ROOT / p), f) for p, f in RESIDENT]
        older = pass_cache.source_digest(*scripts, nested_keys=False)
        self.assertNotEqual(older, pass_cache.source_digest(*scripts))
        self.assertIn(older, pass_cache.previous_digests(*scripts))
        self.check_found(older, pass_cache.previous_digests(*scripts))

    def test_the_release_key(self):
        """The residents the v0.0.76 release builds took from the cache (stored by v0.0.76-dev4 under their key)."""
        scripts = [(str(ROOT / p), f) for p, f in RESIDENT]
        if pass_cache.source_digest(*scripts) != NEW_RESIDENT_KEY:
            self.skipTest('the code a resident runs changed since the recorded builds: their residents are made again')
        self.check_found(RELEASE_RESIDENT_KEY, pass_cache.previous_digests(*scripts))


# The unit caches whose keys this guard reads: (cache, its workers as the stage code keys them).
UNIT_CACHES = {
    'resident-bake': RESIDENT,
    'interior-room': (('tools/prepare_area.py', 'build_room'),),
    'interior-room-chim': (('tools/chim_room_batches.py', 'build_shell'),),
    'chim-area-source': (('tools/import_town.py', 'collect'),),
    'npc-appearance': (('tools/npc_library.py', 'bake_standing'),),
    'creature-model': (('tools/creature_library.py', '_unit'),),
    'room-actor': (('tools/room_actor_bake.py', '_fit_head'), ('tools/room_actor_bake.py', '_fit_search'),
                   ('tools/actor_grounding.py', 'finish')),
    'world-flora-region': (('tools/prepare_world_flora.py', 'convert_region'),),
    'world-scenery-region': (('tools/prepare_world_scenery.py', 'convert_region'),),
    'player-view': (('tools/prepare_player_view.py', 'bake_unit'), ('tools/player_inventory_pose.py', 'bake_body')),
    'npc-scene-actor': (('tools/npc_scene_bake.py', 'bake_actor'),),
    # keyed on their bake code since UNIT-CACHE-SCRIPT-KEY-MISSES-BAKE-CODE-77 (module paths as scripts before)
    'player-fp-parts': (('tools/prepare_player_fp_parts.py', '_safe_bake'),),
    'player-parts': (('tools/prepare_player_parts.py', '_safe_bake'),),
    'skeletal-table': (('tools/skeletal_actor.py', 'stick_table'),),
}
# The reached units that take a repository module whole into a unit key today, as found on the v0.0.76-dev3 line
# (2026-12-23), each with what takes it. Not narrowed here; listed so that any other whole-module take (the form of
# UNIT-KEY-WHOLE-FILE-63, back three times) fails this test.
KNOWN_WHOLE = {
    # `_call=dict(locals())` (the keep-whole retry's arguments): the walk reads locals() like globals()
    ('tools/npc_geometry.py', '_bake_once', 'tools/npc_geometry.py'),
    # the parameter `seams` falls back to the module-level binding `import npc_seam_audit as seams` of another function
    ('tools/npc_geometry.py', '_bake_once', 'tools/npc_seam_audit.py'),
    # `globals()['np'] = numpy` at import time
    ('tools/scenery_reduce.py', '<top>', 'tools/scenery_reduce.py'),
    # in the player part and first-person part keys since they hold their bake code (UNIT-CACHE-SCRIPT-KEY-MISSES-
    # BAKE-CODE-77; 2026-12-25): the reduction method code (seam_methods, outer_hull, outer_reduce), which the NPC
    # appearance key leaves out by the input-carried rule (build_cache.INPUT_CARRIED_CODE, whose entries the part bakes
    # are not), imports npc_seam_audit and npc_geometry inside functions under a short name (`import npc_seam_audit as
    # A`), read as the module taken whole. A whole take counts more than the bake reads, never less: these keys counted
    # the import-time code of their modules only before.
    ('tools/outer_hull.py', 'outermost', 'tools/npc_seam_audit.py'),
    ('tools/outer_reduce.py', '<top>', 'tools/npc_geometry.py'),
    ('tools/seam_methods.py', 'seamline_parts', 'tools/npc_seam_audit.py'),
}


def whole_takes(index, path, function):
    """{(reached path, unit, repository module it takes whole)} in the unit key reach of FUNCTION of PATH: the
    conditions under which build_cache's walk reads a whole module (a star import, globals() or a lookup like it, a
    module used as a value, a from-binding that names a submodule)."""
    python, _, _, units = index.entry_units(ROOT / path, function)
    found = set()
    for rel, names in units.items():
        symbols = index._module_symbols(rel)
        for unit in names:
            facts = symbols['units'].get(unit)
            if not facts:
                continue
            targets = set()
            for module, level in facts.get('star', ()):
                targets.add(module)
            if facts.get('globals'):
                found.add((rel, unit, rel))
            for name in facts['names'] | facts['whole']:
                if name in symbols['units']:
                    continue
                binding = facts['bindings'].get(name) or symbols['bindings'].get(name) or symbols['fallback'].get(name)
                if binding is None:
                    continue
                if name in facts['whole'] or binding[0] == 'module' or index._binding_is_module(rel, binding):
                    targets.add(binding[1] if binding[0] == 'module' or name in facts['whole'] and binding[0] == 'module'
                                else '%s.%s' % (binding[1], binding[3]) if index._binding_is_module(rel, binding)
                                else binding[1])
            for module in targets:
                for found_path in index._module_files(str(module), None):
                    if found_path in index.files:
                        found.add((rel, unit, found_path))
    return found


class NoWholeModuleKey(unittest.TestCase):
    def test_no_unit_key_takes_a_repository_module_whole(self):
        index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        for cache, entries in UNIT_CACHES.items():
            for path, function in entries:
                with self.subTest(cache=cache, entry=function):
                    self.assertEqual(sorted(whole_takes(index, path, function) - KNOWN_WHOLE), [])

    def test_the_guard_sees_the_dev2_whole_modules(self):
        """With the nested key code followed (the key form before this rule), the guard names code_identity's whole
        modules in the resident key: the test above fails if that comes back."""
        index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM, nested_keys=False)
        takes = whole_takes(index, 'tools/prepare_area.py', 'build_resident') - KNOWN_WHOLE
        self.assertIn(('tools/npc_lod.py', 'code_identity', 'tools/prepare_scenery.py'), takes)


if __name__ == '__main__':
    unittest.main()
