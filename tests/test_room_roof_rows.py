# SPDX-License-Identifier: GPL-3.0-only
"""The room keys carry the rows of the room roof table their rooms place (tools/build_cache.py ROOM_ROOF_ROWS,
UNIT-KEY-WHOLE-FILE-63; read only, no build).

config/collision-room-roof.json lists the exterior meshes whose convex pieces may not stand a step over their own floor
in a room (ROOM-PYLON-ROOF-48). prepare_area.room_roof_meshes reads it, only prepare_area.interior_visual_profile asks
that, and only whether the one model it is given is listed; the room converters (prepare_area.build_room, the unit
cache interior-room, and chim_room_batches.build_shell, interior-room-chim) ask it about each model their room places.
The keys of both counted the table's bytes whole, so any edit of it, its survey notes included, made every room again
(1,120 in the CHIM room stage). Now:
- the key counts the table as the value it had when the room keys last counted it whole (the rule's 'recorded'), so the
  rooms stored then keep their keys;
- a unit's inputs carry the listed meshes its room places when they differ from those of the recorded rows
  (prepare_area.room_roof_inputs), so a newly listed mesh makes again the rooms that place it and no others;
- the rule holds only while the code is the code it was written for (reader_rows_hold); anything else counts the bytes.

The tests edit copies of the checkout and work the two keys out in each, and check the inputs with the table and the
cell given."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_cache  # noqa: E402
import pass_cache  # noqa: E402

TABLE = 'config/collision-room-roof.json'
ENTRIES = (('tools/prepare_area.py', 'build_room'), ('tools/chim_room_batches.py', 'build_shell'))
NEW = 'meshes/x/ex_probe_listed.nif'
PROBE = r'''
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path[:0] = [str(root / 'tools'), str(root / 'src')]
import build_cache, pass_cache
index = build_cache.SourceIndex(root, top_format=pass_cache.PASS_KEY_FORM)
out = {}
for script, function in %r:
    python, data, uncertain, units = index.entry_units(root / script, function)
    why = []
    holds = index.reader_rows_hold(build_cache.ROOM_ROOF_TABLE, build_cache.ROOM_ROOF_ROWS, python, data, units, why)
    out[function] = {'key': pass_cache.source_digest((str(root / script), function)), 'uncertain': uncertain,
                     'holds': holds, 'why': why}
print(json.dumps(out))
''' % (ENTRIES,)
SKIP = shutil.ignore_patterns('.git', '__pycache__', 'out', 'docs', 'tests', '*.pyc')


def insert_after(path, line_start, text):
    """TEXT as the first line of the body of the definition starting LINE_START (after its signature)."""
    source = path.read_text(encoding='utf-8')
    at = source.index('\n' + line_start) + 1
    end = source.index('):', at)
    end = source.index('\n', end) + 1
    path.write_text(source[:end] + text + source[end:], encoding='utf-8', newline='\n')


def replace(path, old, new):
    source = path.read_text(encoding='utf-8')
    assert source.count(old) == 1, (path, old)
    path.write_text(source.replace(old, new), encoding='utf-8', newline='\n')


def edit_table(root, change):
    data = json.loads((root / TABLE).read_text(encoding='utf-8'))
    change(data)
    (root / TABLE).write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8', newline='\n')


def prose(root):
    """A survey note: the listed meshes as they were."""
    edit_table(root, lambda data: data.update(probe_note='a survey note'))


def listed(root):
    edit_table(root, lambda data: data['meshes'].append(NEW))


# the code edits after which the rule must not hold: each tree is made with it alone and with it and a survey note
FAIL_CLOSED = {
    # the reader's code is not the code the rule was written for
    'loader': lambda root: insert_after(root / 'tools/prepare_area.py', 'def room_roof_meshes(', '    _probe = 1\n'),
    # the asker asks the reader more than whether its model is listed
    'asker': lambda root: replace(root / 'tools/prepare_area.py', '    if model in room_roof_meshes():\n',
                                  '    if model in room_roof_meshes() or not room_roof_meshes():\n'),
    # a converter asks about another model than the one its placement places
    'question': lambda root: replace(root / 'tools/chim_room_batches.py',
                                     "        model = 'meshes/' + ref['model'].replace('\\\\', '/').lower()\n"
                                     "        profile = interior_visual_profile(model, 'balmora')",
                                     "        model = 'meshes/' + ref['id'].lower()\n"
                                     "        profile = interior_visual_profile(model, 'balmora')"),
    # another unit of both reaches names a name the rows pass through
    'held-name': lambda root: insert_after(root / 'tools/prepare_area.py', 'def spawn_entrance(',
                                           '    _probe = room_roof_meshes\n'),
    # another unit of both reaches names the table
    'table-name': lambda root: insert_after(root / 'tools/prepare_area.py', 'def spawn_entrance(',
                                            "    _probe = 'config/collision-room-roof.json'\n"),
}


class RoomRoofRowKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='room-roof-rows-')
        top = Path(cls.temp.name)
        trees = {'base': top / 'base'}
        shutil.copytree(ROOT, trees['base'], ignore=SKIP)
        edits = {'prose': [prose], 'listed': [listed]}
        for name, edit in FAIL_CLOSED.items():
            edits[name] = [edit]
            edits[name + '+prose'] = [edit, prose]
        for name, steps in edits.items():
            trees[name] = top / name
            shutil.copytree(trees['base'], trees[name])
            for step in steps:
                step(trees[name])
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

    def key(self, tree, function):
        row = self.keys[tree][function]
        self.assertFalse(row['uncertain'], (tree, function))
        return row['key']

    def test_the_rule_holds_on_the_checkout(self):
        for tree in ('base', 'prose', 'listed'):
            for _, function in ENTRIES:
                with self.subTest(tree=tree, entry=function):
                    self.assertTrue(self.keys[tree][function]['holds'], self.keys[tree][function]['why'])

    def test_a_survey_note_keeps_the_room_keys(self):
        for _, function in ENTRIES:
            with self.subTest(entry=function):
                self.assertEqual(self.key('prose', function), self.key('base', function))

    def test_a_newly_listed_mesh_keeps_the_source_keys(self):
        """The rows the room places are in the unit's inputs (room_roof_inputs, tested below), not in the source key."""
        for _, function in ENTRIES:
            with self.subTest(entry=function):
                self.assertEqual(self.key('listed', function), self.key('base', function))

    def test_other_code_counts_the_table_whole_again(self):
        """With the rule's code changed, a survey note re-keys the rooms again: the key counts the table's bytes."""
        for name in FAIL_CLOSED:
            for _, function in ENTRIES:
                with self.subTest(edit=name, entry=function):
                    row = self.keys[name][function]
                    self.assertFalse(row['holds'])
                    self.assertTrue(row['why'], row)
                    self.assertNotEqual(self.key(name + '+prose', function), self.key(name, function))


class OnTheRepository(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        cls.rule = build_cache.ROOM_ROOF_ROWS

    def test_the_rule_names_real_code(self):
        rule = self.rule
        for entry in ENTRIES:
            with self.subTest(entry=entry):
                self.assertIs(build_cache.ROW_CARRIED_TABLES[entry][TABLE], rule)
                self.assertIn(entry, rule['consumers'])
                self.assertIn(entry, rule['held'][rule['asker']])
        self.assertEqual(build_cache.ROOM_ROOF_TABLE, TABLE)
        self.assertIn(TABLE, self.index.files)
        self.assertIsNotNone(self.index.constant_split(rule['reader'], rule['constant']))
        source = (ROOT / rule['reader']).read_text(encoding='utf-8')
        self.assertEqual(build_cache.function_code(source, rule['loader']), rule['code'])
        self.assertIsNone(self.index.reader_problem(rule))
        self.assertRegex(rule['recorded'], '^[0-9a-f]{64}$')
        for mesh in rule['recorded_rows']:
            self.assertEqual(mesh, mesh.replace('\\', '/').casefold())
            self.assertTrue(mesh.startswith('meshes/'), mesh)

    def test_the_recorded_rows_are_those_of_the_recorded_bytes(self):
        import prepare_area
        text = (ROOT / TABLE).read_bytes()
        if hashlib.sha256(text).hexdigest() != self.rule['recorded']:
            self.skipTest('the table has been edited since its value was recorded')
        self.assertEqual(prepare_area.room_roof_meshes(), self.rule['recorded_rows'])

    def test_the_room_keys_count_the_table_as_recorded(self):
        for script, function in ENTRIES:
            with self.subTest(entry=function):
                python, data, uncertain, units = self.index.entry_units(ROOT / script, function)
                self.assertFalse(uncertain)
                why = []
                self.assertTrue(self.index.reader_rows_hold(TABLE, self.rule, python, data, units, why), why)
                self.assertEqual(self.index.row_tables_recorded(ROOT / script, function, python, data, units),
                                 {TABLE: self.rule['recorded']})
                selected = self.index.entry_selection(ROOT / script, function)[0]
                self.assertEqual(selected[TABLE], self.rule['recorded'])

    def test_stored_rooms_keep_their_keys(self):
        """While the table has its recorded bytes, each key is the key it was without the rule: the rooms stored by
        the v0.0.77-dev1 build are found."""
        if self.index.files.get(TABLE) != self.rule['recorded']:
            self.skipTest('the table has been edited since its value was recorded')
        without = {entry: tables for entry, tables in build_cache.ROW_CARRIED_TABLES.items() if entry not in ENTRIES}
        for script, function in ENTRIES:
            with self.subTest(entry=function):
                now = self.index.entry_digest(ROOT / script, function)[0]
                with mock.patch.object(build_cache, 'ROW_CARRIED_TABLES', without):
                    before = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM).entry_digest(
                        ROOT / script, function)[0]
                self.assertEqual(now, before)

    def test_stage_keys_and_earlier_forms_count_the_bytes(self):
        stage = build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT)
        earlier = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM, constant_tables=False)
        for script, function in ENTRIES:
            for index in (stage, earlier):
                python, data, _, units = index.entry_units(ROOT / script, function)
                with self.subTest(entry=function, stage=index.stage_form):
                    self.assertEqual(index.row_tables_recorded(ROOT / script, function, python, data, units), {})
        for options in build_cache.OLDER_UNIT_KEY_FORMS:
            with self.subTest(form=options):
                options = dict(options)
                form = options.pop('form', pass_cache.PASS_KEY_FORM)
                self.assertIs(build_cache.SourceIndex(ROOT, top_format=form, **options).constant_tables, False)


def cell_of(*models):
    return {'name': 'Probe Room', 'refs': [{'number': n, 'id': 'probe_%d' % n, 'model': model}
                                           for n, model in enumerate(models, 1)]}


class RoomRoofInputs(unittest.TestCase):
    """prepare_area.room_roof_inputs: the rows a room unit's inputs carry, both ways."""

    def setUp(self):
        import prepare_area
        self.area = prepare_area
        self.recorded = build_cache.ROOM_ROOF_ROWS['recorded_rows']
        self.placed = sorted(self.recorded)[0]

    def inputs(self, listed, cell):
        with mock.patch.object(self.area, 'room_roof_meshes', return_value=frozenset(listed)):
            return self.area.room_roof_inputs(cell)

    def test_the_recorded_rows_carry_nothing_and_read_no_cell(self):
        def no_cell():
            raise AssertionError('the cell is read only when the listed meshes changed')
        self.assertEqual(self.inputs(self.recorded, no_cell), {})
        with mock.patch.object(self.area, 'room_roof_meshes', return_value=frozenset(self.recorded)):
            self.assertTrue(self.area.room_roof_unchanged())
        with mock.patch.object(self.area, 'room_roof_meshes', return_value=frozenset(self.recorded | {NEW})):
            self.assertFalse(self.area.room_roof_unchanged())

    def test_a_newly_listed_mesh_the_room_places_is_carried(self):
        cell = cell_of('x\\Ex_Probe_Listed.NIF', 'i\\in_wall_01.nif', self.placed[len('meshes/'):])
        self.assertEqual(self.inputs(self.recorded | {NEW}, lambda: cell), {'room_roof': sorted([NEW, self.placed])})

    def test_a_newly_listed_mesh_the_room_does_not_place_keeps_the_inputs(self):
        cell = cell_of('i\\in_wall_01.nif', self.placed[len('meshes/'):])
        self.assertEqual(self.inputs(self.recorded | {NEW}, lambda: cell), {})

    def test_a_mesh_left_out_that_the_room_places_is_carried(self):
        cell = cell_of(self.placed[len('meshes/'):])
        self.assertEqual(self.inputs(self.recorded - {self.placed}, lambda: cell), {'room_roof': []})
        other = cell_of('i\\in_wall_01.nif')
        self.assertEqual(self.inputs(self.recorded - {self.placed}, lambda: other), {})

    def test_without_the_cell_every_listed_mesh_is_carried(self):
        self.assertEqual(self.inputs(self.recorded | {NEW}, lambda: None),
                         {'room_roof_listed': sorted(self.recorded | {NEW})})

    def test_the_room_unit_carries_the_rows(self):
        """prepare_area.room_unit reads the cell as build_room reads it, only when the listed meshes changed."""
        temp = tempfile.TemporaryDirectory(prefix='room-roof-unit-')
        self.addCleanup(temp.cleanup)
        scene = Path(temp.name)
        (scene / 'id1/gfx').mkdir(parents=True)
        (scene / 'id1/gfx/palette.lmp').write_bytes(bytes(768))
        entry = {'map': 'probe', 'cell': 'Probe Room', 'original_door_arrivals': True}
        task = ('data', str(scene), entry, 'qbsp', 'vis', 'light', {})
        cell = cell_of('x\\ex_probe_listed.nif')
        reads = []

        def read_interior(master, name, include_interior_entrances=False):
            reads.append((master, name, include_interior_entrances))
            return cell
        patches = [mock.patch('unit_store.bake_keyed_cache', return_value='cache'),
                   mock.patch('pass_cache.source_digest', return_value='s' * 64),
                   mock.patch('pass_cache.previous_digests', return_value=()),
                   mock.patch('pass_cache.covered_lines', return_value={}),
                   mock.patch('pass_cache.game_data_digest', return_value='g' * 64),
                   mock.patch('pass_cache.tool_digest', return_value='t' * 64),
                   mock.patch.object(self.area, 'read_interior', read_interior),
                   mock.patch.object(self.area, 'master_path', lambda data: 'master:' + data)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        with mock.patch.object(self.area, 'room_roof_meshes', return_value=frozenset(self.recorded)):
            cache, inputs = self.area.room_unit(task)
        self.assertEqual(cache, 'cache')
        self.assertFalse({'room_roof', 'room_roof_listed'} & set(inputs))
        self.assertEqual(reads, [])
        with mock.patch.object(self.area, 'room_roof_meshes', return_value=frozenset(self.recorded | {NEW})):
            _, changed = self.area.room_unit(task)
        self.assertEqual(changed, dict(inputs, room_roof=[NEW]))
        self.assertEqual(reads, [('master:data', 'Probe Room', True)])


class ChimRoomInputs(unittest.TestCase):
    """chim_room_batches: the room units' inputs carry the rows with the cells the stage already holds."""

    def setUp(self):
        import chim_room_batches
        import prepare_area
        self.batches = chim_room_batches
        self.area = prepare_area
        self.recorded = build_cache.ROOM_ROOF_ROWS['recorded_rows']

    def listed(self, meshes):
        return mock.patch.object(self.area, 'room_roof_meshes', return_value=frozenset(meshes))

    def test_unit_inputs_with_the_cell(self):
        opened = ('cache', {'plants': 'p', 'game_data': 'g'})
        entry = {'map': 'probe'}
        cell = cell_of('x\\ex_probe_listed.nif')
        with self.listed(self.recorded):
            self.assertEqual(self.batches.unit_inputs(entry, 'scene', {}, opened, cell),
                             ('cache', {'plants': 'p', 'game_data': 'g', 'entry': entry}))
        with self.listed(self.recorded | {NEW}):
            self.assertEqual(self.batches.unit_inputs(entry, 'scene', {}, opened, cell)[1]['room_roof'], [NEW])
            self.assertEqual(self.batches.unit_inputs(entry, 'scene', {}, opened)[1]['room_roof_listed'],
                             sorted(self.recorded | {NEW}))

    def test_convert_reads_the_cells_only_when_the_listed_meshes_changed(self):
        rooms = [{'map': 'places'}, {'map': 'other'}]
        cells = {'places': cell_of('x\\ex_probe_listed.nif'), 'other': cell_of('i\\in_wall_01.nif')}
        asked = []

        class Cache:
            def restore_unit(self, inputs, folder):
                asked.append(inputs)
                return {'report': {'map': inputs['entry']['map']}, 'cell': {}}
        refresh = mock.Mock(side_effect=lambda todo: {e['map']: cells[e['map']] for e in todo})
        with mock.patch.object(self.batches, 'open_units', return_value=(Cache(), {'plants': 'p'})):
            with self.listed(self.recorded):
                results = self.batches.convert('data', 'scene', rooms, {}, 2, refresh=refresh)
            self.assertEqual(sorted(results), ['other', 'places'])
            refresh.assert_not_called()
            self.assertEqual([sorted(inputs) for inputs in asked], [['entry', 'plants']] * 2)
            asked.clear()
            with self.listed(self.recorded | {NEW}):
                self.batches.convert('data', 'scene', rooms, {}, 2, refresh=refresh)
        refresh.assert_called_once_with(rooms)
        by_room = {inputs['entry']['map']: inputs for inputs in asked}
        self.assertEqual(by_room['places']['room_roof'], [NEW])
        self.assertNotIn('room_roof', by_room['other'])


if __name__ == '__main__':
    unittest.main()
