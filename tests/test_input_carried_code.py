# SPDX-License-Identifier: GPL-3.0-only
"""Input-carried code (tools/build_cache.py INPUT_CARRIED_CODE, BUILD-UNIT-KEYS-REACH-64 and BUILD-ROOM-ACTOR-REKEY-67):
the actor reduction methods (tools/seam_methods.py, tools/outer_reduce.py, config/actor-reduction-methods.json) run in
an NPC appearance, a creature model or a room resident only when the model's method is not method 1, and the unit's
inputs carry that choice (seam_methods.unit_inputs). A method-1 unit's key counts only the method-1 bake's code: a
change of the method code or of a method row re-keys no method-1 unit, a change of the method-1 code does, and a unit
of another method holds the method and the whole reach in its inputs. The rule holds only while the reach is exactly
that (any other reached unit that imports the method code or names the method file keeps the whole reach); stage keys
keep counting the method code."""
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

RULE = build_cache.INPUT_CARRIED_CODE['actor reduction method']
TABLE = 'config/actor-reduction-methods.json'
STOP = frozenset({('tools/seam_methods.py', '*'), ('tools/outer_reduce.py', '*')})
# The bake-reach keys of the three caches with the method code left out, measured in the container on this branch, and
# the keys the v0.0.72-dev2 build (15f8132db) stored its units under (the reach before the methods were merged); the
# default bake writes the same bytes with both codes (3 NPC appearances, 3 creature models on both creature routes, 2
# residents of two stages, every file and record identical; unit_store.LEGACY_SOURCES)
LEGACY = {
    'npc-appearance': ('32e5e542f191baef03fa068d8448983e554ed85f409925d3ac8fdb067f1c407a',
                       '80ebb0dbdacfbb1cc0bfca2da47eb8040e633fe54396db347f5ea5918d20fff3'),
    'creature-model': ('22e857c53e9f41bdb54fc60c9a3486415f6568474c6ab87ec5e1f72c49e3a829',
                       'ee3d2f8cbfaf4a2dc0a7db6c92a72bab0755574067a78ecf60781dd8c6c6a68d'),
    'resident-bake': ('941df4658e1efeeb2b8808616c598478dbf9f69c06ee161f25576dac615b02f7',
                      'b5063ea5ee3d7616bb968c4c5273b4c6204f3bd6fec007dd84352d85c4520728'),
}

METHODS = '''import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config' / 'actor-reduction-methods.json'
METHODS = {1: 'today', 5: 'whole', 9: 'dpstitch'}


def method_of(key=None):
    value = os.environ.get('AMIWIND_ACTOR_METHOD', '').strip()
    if value:
        return int(value)
    data = json.loads(CONFIG.read_text(encoding='utf-8'))
    entry = (data.get('overrides') or {}).get(str(key))
    return int(entry['method']) if entry else int(data['default'])


def reducer_for(key=None):
    if os.environ.get('AMIWIND_ACTOR_REDUCER', '').strip():
        import outer_reduce
        return outer_reduce.mode()
    return METHODS[method_of(key)]


def part_bake(points):
    return [round(p * 0.5, 3) for p in points]
'''
OUTER = '''import os


def mode():
    return os.environ.get('AMIWIND_ACTOR_REDUCER', '').strip() or 'today'


def outer_bake(points):
    return points[::2]
'''
SKELETAL = '''def _today(points):
    return [round(p, 3) for p in points]


def skeletal_from_shapes(points, reducer='today'):
    if reducer == 'today':
        return _today(points)
    if reducer == 'whole':
        from outer_reduce import outer_bake
        return outer_bake(_today(points))
    from seam_methods import part_bake
    return part_bake(_today(points))


def skeletal_resident(record, points):
    import seam_methods
    return skeletal_from_shapes(points, reducer=seam_methods.reducer_for(record))
'''
LIBRARY = '''import os


def bake_standing(task):
    import skeletal_actor
    record, points = task
    scale = float(os.environ.get('AMIWIND_NPC_SCALE', '1'))
    return skeletal_actor.skeletal_resident(record, [p * scale for p in points])


if __name__ == '__main__':
    print(bake_standing(('fargoth', [1.0, 2.0])))
'''
CONFIG = {'default': 1, 'methods': {'1': 'today', '5': 'whole', '9': 'dpstitch'}, 'overrides': {}}


class Repo:
    """A repository of the rule's shape: the NPC bake (a rule entry), the skeletal bake (its consumers) and the method
    code with its file."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for folder in ('tools', 'config'):
            (self.root / folder).mkdir()
        self.write('tools/seam_methods.py', METHODS)
        self.write('tools/outer_reduce.py', OUTER)
        self.write('tools/skeletal_actor.py', SKELETAL)
        self.write('tools/npc_library.py', LIBRARY)
        self.table(CONFIG)

    def write(self, rel, text):
        (self.root / rel).write_text(text, encoding='utf-8')

    def edit(self, rel, old, new):
        text = (self.root / rel).read_text(encoding='utf-8')
        assert old in text, (rel, old)
        self.write(rel, text.replace(old, new))

    def table(self, document):
        self.write(TABLE, json.dumps(document, indent=2) + '\n')

    def index(self, form=pass_cache.PASS_KEY_FORM):
        return build_cache.SourceIndex(self.root, top_format=form)

    def digest(self, carried=True):
        value, _, uncertain = self.index().entry_digest(self.root / 'tools/npc_library.py', 'bake_standing',
                                                        carried=carried)
        self.certain = not uncertain
        return value

    def stop(self):
        return self.index().input_carried(self.root / 'tools/npc_library.py', 'bake_standing')

    def settings(self, carried=True):
        index = self.index(build_cache.STAGE_TOP_FORMAT)
        return index.keyed_coverage([('tools/npc_library.py', 'bake_standing')], carried=carried)[3]

    def stage(self):
        selected, _ = self.index(build_cache.STAGE_TOP_FORMAT).selection(self.root / 'tools/npc_library.py')
        return selected


METHOD_EDITS = (
    ('tools/seam_methods.py', 'p * 0.5', 'p * 0.25'),                       # a per-part method
    ('tools/seam_methods.py', "9: 'dpstitch'}", "9: 'dpstitch', 10: 'next'}"),  # a new method
    ('tools/outer_reduce.py', 'points[::2]', 'points[::3]'),                # the whole-model reducer
)


class MethodOneKeys(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.tmp.cleanup()

    def test_the_rule_holds_for_the_shape(self):
        self.assertEqual(self.repo.stop(), STOP)
        self.repo.digest()
        self.assertTrue(self.repo.certain)

    def test_method_code_and_rows_rekey_no_method_one_unit(self):
        for rel, old, new in METHOD_EDITS:
            with self.subTest(rel=rel, edit=new):
                before, whole = self.repo.digest(), self.repo.digest(carried=False)
                self.repo.edit(rel, old, new)
                self.assertEqual(self.repo.digest(), before)
                self.assertNotEqual(self.repo.digest(carried=False), whole)
        before, whole = self.repo.digest(), self.repo.digest(carried=False)
        self.repo.table(dict(CONFIG, overrides={'fargoth': {'method': 5, 'reason': 'the A/B table'}}))
        self.assertEqual(self.repo.digest(), before)
        self.assertNotEqual(self.repo.digest(carried=False), whole)

    def test_method_one_code_rekeys(self):
        for rel, old, new in (('tools/skeletal_actor.py', 'round(p, 3)', 'round(p, 4)'),
                              ('tools/skeletal_actor.py', "if reducer == 'today':", "if reducer in ('today', 't'):"),
                              ('tools/npc_library.py', "'1'", "'1.0'")):
            with self.subTest(rel=rel, edit=new):
                before = self.repo.digest()
                self.repo.edit(rel, old, new)
                self.assertNotEqual(self.repo.digest(), before)

    def test_the_method_settings_leave_the_key_settings(self):
        narrow, whole = self.repo.settings(), self.repo.settings(carried=False)
        self.assertIn('AMIWIND_NPC_SCALE', narrow)
        self.assertFalse({'AMIWIND_ACTOR_METHOD', 'AMIWIND_ACTOR_REDUCER'} & set(narrow))
        self.assertTrue({'AMIWIND_ACTOR_METHOD', 'AMIWIND_ACTOR_REDUCER'} <= set(whole))

    def test_stage_keys_still_count_the_method_code(self):
        before = self.repo.stage()
        self.assertIn('tools/seam_methods.py', before)
        self.repo.edit('tools/seam_methods.py', 'p * 0.5', 'p * 0.25')
        self.assertNotEqual(self.repo.stage(), before)

    def broken_by(self, files):
        """True when, with FILES written over the repository, the rule no longer holds and a method edit re-keys."""
        for rel, text in files.items():
            self.repo.write(rel, text)
        if self.repo.stop():
            return False
        before = self.repo.digest()
        self.repo.edit('tools/seam_methods.py', 'p * 0.5', 'p * 0.25')
        return self.repo.digest() != before

    def test_another_unit_that_imports_the_method_code_keeps_the_whole_reach(self):
        library = LIBRARY.replace("    return skeletal_actor.skeletal_resident(",
                                  "    import seam_methods\n    seam_methods.part_bake(points)\n"
                                  "    return skeletal_actor.skeletal_resident(")
        self.assertTrue(self.broken_by({'tools/npc_library.py': library}))

    def test_a_module_that_imports_it_on_import_keeps_the_whole_reach(self):
        self.assertTrue(self.broken_by({'tools/skeletal_actor.py': 'import outer_reduce\n\n\n' + SKELETAL}))

    def test_code_that_names_the_method_file_keeps_the_whole_reach(self):
        library = LIBRARY.replace("    record, points = task\n",
                                  "    record, points = task\n"
                                  "    open('config/actor-reduction-methods.json').close()\n")
        self.assertTrue(self.broken_by({'tools/npc_library.py': library}))

    def test_another_entry_keeps_the_whole_reach(self):
        self.repo.write('tools/npc_library.py', LIBRARY + '\n\ndef bake_other(task):\n    return bake_standing(task)\n')
        index = self.repo.index()
        self.assertEqual(index.input_carried(self.repo.root / 'tools/npc_library.py', 'bake_other'), frozenset())
        python, _, _, _ = index.entry_units(self.repo.root / 'tools/npc_library.py', 'bake_other')
        self.assertIn('tools/seam_methods.py', python)


class UnitInputs(unittest.TestCase):
    """seam_methods.unit_inputs: nothing for method 1, the method and the whole reach for any other."""

    def setUp(self):
        import seam_methods
        self.seam_methods = seam_methods
        self.environ = mock.patch.dict(os.environ)
        self.environ.start()
        for name in ('AMIWIND_ACTOR_METHOD', 'AMIWIND_ACTOR_REDUCER'):
            os.environ.pop(name, None)
        seam_methods._CARRIED.clear()

    def tearDown(self):
        self.environ.stop()
        self.seam_methods._CARRIED.clear()

    def entries(self):
        return (str(ROOT / 'tools/npc_library.py'), 'bake_standing')

    def test_method_one_adds_nothing(self):
        with mock.patch.object(self.seam_methods, '_carried', side_effect=AssertionError('no whole reach')):
            self.assertEqual(self.seam_methods.unit_inputs('fargoth', self.entries()), {})

    def test_another_method_carries_the_method_and_the_whole_reach(self):
        calls, noted = [], []

        def whole(entries, root=None):
            calls.append(tuple(entries))
            return 'whole-digest', {'AMIWIND_ACTOR_METHOD': '5'}, ['@tools/seam_methods.py\tpart_bake']
        os.environ['AMIWIND_ACTOR_METHOD'] = '5'
        with mock.patch.object(build_cache, 'whole_reach', whole), \
                mock.patch.object(pass_cache, 'note_covered', noted.append):
            found = self.seam_methods.unit_inputs('fargoth', self.entries())
            self.assertEqual(self.seam_methods.unit_inputs('nedhelas', self.entries()), found)
        self.assertEqual(found, {'reducer': 'whole', 'reducer_code': 'whole-digest',
                                 'reducer_settings': {'AMIWIND_ACTOR_METHOD': '5'}})
        self.assertEqual(calls, [(self.entries(),)], 'the whole reach is worked out once per entry list')
        self.assertEqual(noted, [['@tools/seam_methods.py\tpart_bake']] * 2, 'the stage trace names the whole reach')

    def test_the_whole_reach_counts_the_method_code(self):
        """build_cache.whole_reach on the rule's shape: its digest moves for a method edit, the method-1 key does not;
        its settings hold the method settings and its trace lines the method code."""
        repo = Repo()
        try:
            entries = [(str(repo.root / 'tools/npc_library.py'), 'bake_standing')]
            before, settings, lines = build_cache.whole_reach(entries, repo.root)
            key = repo.digest()
            self.assertTrue({'AMIWIND_ACTOR_METHOD', 'AMIWIND_ACTOR_REDUCER', 'AMIWIND_NPC_SCALE'} <= set(settings))
            self.assertIn('@tools/seam_methods.py\tpart_bake', lines)
            self.assertIn('@tools/npc_library.py\tbake_standing', lines)
            self.assertIn('=' + TABLE, lines)
            repo.edit('tools/seam_methods.py', 'p * 0.5', 'p * 0.25')
            self.assertNotEqual(build_cache.whole_reach(entries, repo.root)[0], before)
            self.assertEqual(repo.digest(), key)
        finally:
            repo.tmp.cleanup()

    def test_an_override_row_carries_its_method(self):
        config = dict(self.seam_methods.load(), overrides={'fargoth': {'method': 6, 'reason': 'the A/B table'}})
        with mock.patch.object(self.seam_methods, 'load', return_value=config), \
                mock.patch.object(self.seam_methods, '_carried', return_value=('w', {}, [])):
            self.assertEqual(self.seam_methods.unit_inputs('fargoth', self.entries()),
                             {'reducer': 'needed', 'reducer_code': 'w', 'reducer_settings': {}})
            self.assertEqual(self.seam_methods.unit_inputs('nedhelas', self.entries()), {})

    def test_the_actor_inputs_of_method_one_are_as_before(self):
        import actor_units
        appearance = {'id': 'fargoth', 'race': 'wood elf'}
        inputs = actor_units.npc_inputs(appearance, 'key', {'profile': 1}, 'palette')
        self.assertEqual(sorted(inputs), ['appearance', 'entry', 'key', 'palette_sha256', 'profile'])
        # a creature without an override row (the guar has one since 5 December 2026)
        task = ('skeletal', None, None, {'id': 'kwama forager', 'mesh': 'r/kwama forager.nif'}, False, 1.0)
        creature = actor_units.creature_inputs(task, 'palette')
        self.assertEqual(sorted(creature), ['app', 'bipedal', 'entry', 'method', 'palette_sha256', 'scale'])
        os.environ['AMIWIND_ACTOR_METHOD'] = '5'
        with mock.patch.object(self.seam_methods, '_carried', return_value=('w', {}, [])):
            self.assertEqual(actor_units.npc_inputs(appearance, 'key', {'profile': 1}, 'palette'),
                             dict(inputs, reducer='whole', reducer_code='w', reducer_settings={}))
            self.assertEqual(actor_units.creature_inputs(task, 'palette'),
                             dict(creature, reducer='whole', reducer_code='w', reducer_settings={}))


class ActorUnitKeys(unittest.TestCase):
    """The rule on the repository's own code."""

    def test_the_rule_names_real_code(self):
        index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        for path, function in RULE['entries'] | RULE['consumers']:
            self.assertIn(function, index._module_symbols(path)['units'], (path, function))
        for path in RULE['modules']:
            self.assertTrue((ROOT / path).is_file(), path)
        for table in RULE['tables']:
            self.assertTrue((ROOT / table).is_file(), table)

    def test_the_rule_holds_for_every_entry(self):
        index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        for path, function in sorted(RULE['entries']):
            with self.subTest(entry=(path, function)):
                self.assertEqual(index.input_carried(ROOT / path, function), STOP)
                python, data, uncertain, _ = index.entry_units(ROOT / path, function)
                self.assertFalse(uncertain)
                self.assertFalse(set(RULE['modules']) & python)
                self.assertNotIn(TABLE, data)

    def test_the_dev2_units_are_found_under_their_key(self):
        import unit_store
        for cache, (new, dev2) in LEGACY.items():
            with self.subTest(cache=cache):
                self.assertEqual(unit_store.legacy_sources(cache, new), (dev2,))


if __name__ == '__main__':
    unittest.main()
