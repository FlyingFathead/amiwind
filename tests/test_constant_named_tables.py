# SPDX-License-Identifier: GPL-3.0-only
"""Constant-named tables (tools/build_cache.py CONSTANT_NAMED_TABLES; RESIDENT-KEY-MOVED-BY-REDUCTION-MEMO-76, the
family of UNIT-KEY-WHOLE-FILE-63): a table its module names only in a top-level constant that builds its path, which
nothing in a unit's reach can read, counts in that unit's key as its fixed value instead of its bytes. A room roof
table edit then re-keys the room unit (build_room reads the table) and no resident (build_resident and publish_resident
never do). Anything that could read the table keeps its bytes in the key: a reached unit that names the constant or the
file or a folder holding it, a whole-module read, an import of the constant, a broken module, an uncertain reach, a
second binding, a constant that does more than build a path. Stage keys and the earlier key form keep the bytes too,
and on the repository the resident keys count every other file exactly as before. (In this test's repository the room
unit keeps the table's bytes: the rule that carries the rows its room places, tests/test_room_roof_rows.py, holds only
for the repository's own room converters.)"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_cache  # noqa: E402
import pass_cache  # noqa: E402

TABLE = 'config/collision-room-roof.json'
# read when a test runs, so that a checkout without the rule fails the tests rather than their import
RULES = getattr(build_cache, 'CONSTANT_NAMED_TABLES', {})
RESIDENT = ('build_resident', 'publish_resident')

AREA = '''import json
from pathlib import Path

import residents

ROOM_ROOF_TABLE = Path(__file__).resolve().parents[1]/'config/collision-room-roof.json'


_ROOM_ROOF = {}


def room_roof_meshes(path=ROOM_ROOF_TABLE):
    if path in _ROOM_ROOF:
        return _ROOM_ROOF[path]
    _ROOM_ROOF[path] = frozenset(json.loads(Path(path).read_text(encoding='utf-8'))['meshes'])
    return _ROOM_ROOF[path]


def interior_visual_profile(model):
    if model in room_roof_meshes():
        return {'roof_collision_beyond': 8.5}
    return None


def build_room(task):
    return [interior_visual_profile(model) for model in task]


def build_resident(task):
    return residents.bake(task)


def publish_resident(folder, name):
    return Path(folder) / name
'''
RESIDENTS = '''def bake(task):
    return [len(name) for name in task]
'''
ROOF = {'schema': 'aw-collision-room-roof-1', 'meshes': ['meshes/x/ex_stronghold_pylon01.nif']}


class Repo:
    """A repository of the rule's shape: tools/prepare_area.py names the room roof table in its constant, reads it in
    room_roof_meshes for build_room, and its resident workers reach the module's import-time code only."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'tools').mkdir()
        (self.root / 'config').mkdir()
        self.write('tools/prepare_area.py', AREA)
        self.write('tools/residents.py', RESIDENTS)
        self.write(TABLE, json.dumps(ROOF, indent=1))

    def write(self, rel, text):
        (self.root / rel).write_text(text, encoding='utf-8')

    def edit(self, rel, old, new):
        text = (self.root / rel).read_text(encoding='utf-8')
        assert old in text, (rel, old)
        self.write(rel, text.replace(old, new, 1))

    def edit_table(self):
        """The dev4 line's kind of change: more meshes listed for the rule."""
        data = json.loads((self.root / TABLE).read_text(encoding='utf-8'))
        data['meshes'].append('meshes/x/ex_dwrv_bridge00.nif')
        self.write(TABLE, json.dumps(data, indent=1))

    def index(self, form=pass_cache.PASS_KEY_FORM, **options):
        return build_cache.SourceIndex(self.root, top_format=form, **options)

    def digest(self, function, uncertain=False, **options):
        value, _, found = self.index(**options).entry_digest(self.root / 'tools/prepare_area.py', function)
        assert found is uncertain, (function, found)
        return value

    def selection(self, function, form=pass_cache.PASS_KEY_FORM, **options):
        return self.index(form, **options).entry_selection(self.root / 'tools/prepare_area.py', function)[0]

    def table_sha(self):
        return hashlib.sha256((self.root / TABLE).read_bytes()).hexdigest()


class ConstantNamedTable(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.tmp.cleanup()

    def moves(self, function='build_resident', uncertain=False, **options):
        """True when a table edit re-keys FUNCTION's unit key (it counts the table's bytes)."""
        before = self.repo.digest(function, uncertain, **options)
        self.repo.edit_table()
        return self.repo.digest(function, uncertain, **options) != before

    def test_a_room_table_edit_rekeys_no_resident(self):
        before = {function: self.repo.digest(function) for function in RESIDENT + ('build_room',)}
        self.repo.edit_table()
        for function in RESIDENT:
            with self.subTest(entry=function):
                self.assertEqual(self.repo.digest(function), before[function])
        self.assertNotEqual(self.repo.digest('build_room'), before['build_room'], 'build_room reads the table')

    def test_the_table_counts_as_its_fixed_value(self):
        self.assertIn(TABLE, RULES)
        for function in RESIDENT:
            with self.subTest(entry=function):
                self.assertEqual(self.repo.selection(function)[TABLE], RULES[TABLE]['recorded'])
        self.assertEqual(self.repo.selection('build_room')[TABLE], self.repo.table_sha())

    def test_the_earlier_form_and_stage_keys_count_its_bytes(self):
        self.assertIn('constant_tables', build_cache.LATER_UNIT_KEY_RULES)
        self.assertEqual(self.repo.selection('build_resident', constant_tables=False)[TABLE], self.repo.table_sha())
        self.assertEqual(self.repo.selection('build_resident', build_cache.STAGE_TOP_FORMAT)[TABLE],
                         self.repo.table_sha())
        for options in build_cache.OLDER_UNIT_KEY_FORMS:
            with self.subTest(form=options):
                self.assertIs(self.repo.index(**options).constant_tables, False)
        self.assertTrue(self.moves(constant_tables=False))

    def broken_by(self, rel, old, new, uncertain=False):
        """True when, with OLD replaced by NEW in REL, a table edit re-keys build_resident again."""
        self.repo.edit(rel, old, new)
        return self.moves('build_resident', uncertain)

    def test_a_reached_unit_that_names_the_constant_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', 'def build_resident(task):\n',
                                       'def build_resident(task):\n    print(ROOM_ROOF_TABLE)\n'))

    def test_an_attribute_of_the_constant_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', 'def build_resident(task):\n',
                                       'def build_resident(task):\n    print(ROOM_ROOF_TABLE.parent)\n'))

    def test_a_reached_reader_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', '    return residents.bake(task)',
                                       '    return residents.bake(task), build_room(task)'))

    def test_a_reached_unit_that_names_the_file_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n',
                                       "from pathlib import Path\n\n\ndef bake(task):\n"
                                       "    Path('config/collision-room-roof.json').read_text()\n"))

    def test_a_reached_unit_that_names_its_folder_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n',
                                       "from pathlib import Path\n\n\ndef bake(task):\n"
                                       "    sorted((Path(__file__).resolve().parents[1] / 'config').glob('*.json'))\n"))

    def test_another_import_time_statement_that_names_the_file_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', '_ROOM_ROOF = {}',
                                       "_ROOM_ROOF = {}\nROOF_NAME = 'collision-room-roof.json'"))

    def test_a_default_that_uses_the_constant_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', 'def build_room(task):',
                                       'def roof_folder(path=ROOM_ROOF_TABLE.parent):\n    return path\n\n\n'
                                       'def build_room(task):'))

    def test_globals_in_the_module_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', 'def build_resident(task):\n',
                                       'def build_resident(task):\n    print(sorted(globals()))\n'))

    def test_a_star_import_of_the_module_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n',
                                       'from prepare_area import *\n\n\ndef bake(task):\n'))

    def test_the_module_used_as_a_value_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n',
                                       'def bake(task):\n    import prepare_area\n    print(prepare_area)\n'))

    def test_getattr_on_the_module_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n',
                                       "def bake(task):\n    import prepare_area\n"
                                       "    getattr(prepare_area, task[0])\n"))

    def test_an_import_of_the_constant_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n',
                                       'def bake(task):\n    from prepare_area import ROOM_ROOF_TABLE as roof\n'
                                       '    print(roof.parent)\n'))

    def test_the_constant_through_the_module_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n',
                                       'def bake(task):\n    import prepare_area\n'
                                       '    print(prepare_area.ROOM_ROOF_TABLE)\n'))

    def test_an_import_by_name_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n',
                                       "import importlib\n\n\ndef bake(task):\n"
                                       "    importlib.import_module('prepare_area')\n"))

    def test_a_second_binding_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', '_ROOM_ROOF = {}',
                                       '_ROOM_ROOF = {}\n\n\ndef reset():\n    global ROOM_ROOF_TABLE\n'
                                       '    ROOM_ROOF_TABLE = None'))

    def test_a_constant_that_reads_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/prepare_area.py', "'config/collision-room-roof.json'",
                                       "'config/collision-room-roof.json'.strip()"))

    def test_a_broken_module_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n', 'def bake(task:\n',
                                       uncertain=True))

    def test_an_uncertain_reach_keeps_the_bytes(self):
        self.assertTrue(self.broken_by('tools/residents.py', 'def bake(task):\n',
                                       'def bake(task):\n    eval(task)\n', uncertain=True))

    def test_each_keeping_case_says_why(self):
        self.repo.edit('tools/prepare_area.py', '    return residents.bake(task)',
                       '    return residents.bake(task), build_room(task)')
        index = self.repo.index()
        python, data, _, units = index.entry_units(self.repo.root / 'tools/prepare_area.py', 'build_resident')
        why = []
        self.assertFalse(index.constant_table_left(TABLE, python, data, units, why))
        self.assertTrue(why and 'ROOM_ROOF_TABLE' in why[0], why)


class OnTheRepository(unittest.TestCase):
    """The rule on the repository's own code: the resident workers' keys count the room roof table as its fixed value
    and every other file they count exactly as the earlier form does; the room converter is not left by it (it reads
    the table, by the rows of its room: tests/test_room_roof_rows.py)."""

    @classmethod
    def setUpClass(cls):
        cls.index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        cls.earlier = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM, constant_tables=False)

    def test_the_rule_names_real_code(self):
        for table, rule in RULES.items():
            with self.subTest(table=table):
                self.assertIn(table, self.index.files)
                self.assertIsNotNone(self.index.constant_split(rule['module'], rule['constant']))
                self.assertRegex(rule['recorded'], '^[0-9a-f]{64}$')

    def test_the_resident_keys_count_the_table_as_its_fixed_value(self):
        self.assertIn(TABLE, RULES)
        for function in RESIDENT:
            with self.subTest(entry=function):
                python, data, uncertain, units = self.index.entry_units(ROOT / 'tools/prepare_area.py', function)
                self.assertFalse(uncertain)
                self.assertIn(TABLE, data)
                self.assertEqual(self.index.constant_tables_left(python, data, units),
                                 {TABLE: RULES[TABLE]['recorded']})

    def test_nothing_else_the_residents_read_leaves_their_keys(self):
        for function in RESIDENT:
            with self.subTest(entry=function):
                now = self.index.entry_selection(ROOT / 'tools/prepare_area.py', function,
                                                 pass_cache.PASS_KEY_NEUTRAL)[0]
                before = self.earlier.entry_selection(ROOT / 'tools/prepare_area.py', function,
                                                      pass_cache.PASS_KEY_NEUTRAL)[0]
                self.assertEqual(sorted(now), sorted(before))
                self.assertEqual({path for path in now if now[path] != before[path]} - {TABLE}, set())
                self.assertEqual(now[TABLE], RULES[TABLE]['recorded'])

    def test_the_room_converter_is_not_left_by_this_rule(self):
        """build_room reads the table, so this rule never leaves it; its key counts the table by the rows its room
        places instead (build_cache ROOM_ROOF_ROWS, tests/test_room_roof_rows.py): as that rule's recorded value."""
        python, data, _, units = self.index.entry_units(ROOT / 'tools/prepare_area.py', 'build_room')
        why = []
        self.assertFalse(self.index.constant_table_left(TABLE, python, data, units, why))
        self.assertEqual(self.index.constant_tables_left(python, data, units), {})
        selected = self.index.entry_selection(ROOT / 'tools/prepare_area.py', 'build_room')[0]
        self.assertEqual(selected[TABLE], build_cache.ROOM_ROOF_ROWS['recorded'])


if __name__ == '__main__':
    unittest.main()
