# SPDX-License-Identifier: GPL-3.0-only
"""Row-carried tables (tools/build_cache.py ROW_CARRIED_TABLES, BUILD-VISUAL-RECIPES-LAYER-ROWS-KEY-67): the CHIM area
source units (unit cache chim-area-source, import_town.collect) read config/visual-recipes.json only row by row, and the
rows they read are in their inputs (the receipt's fixed visibility cells, the area's settings). A changed row re-keys
no unit key, only the units whose inputs hold the row; the rule holds only while the reach reads the table so (any
other reader unit or consumer counts the table whole again); stage keys keep counting the table."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_cache  # noqa: E402
import pass_cache  # noqa: E402

TABLE = 'config/visual-recipes.json'
# the key of collect's reach with the table left out (measured in the container on the v0.0.72-dev2 line) and the key
# the v0.0.72-dev1 build (d47fca2) stored its 2,496 areas under, the table counted whole
AREA_SOURCE_KEY = '81fad0dc1fe5b0aa32002bf76e93b76820a2c7ae9ec03cd827aba07319a0c352'
DEV1_AREA_SOURCE_KEY = 'b2bd96cdd639184920fdc345c508d50f128954490ca17864532e42a6abca5ac4'

READER = '''import json
from pathlib import Path


def load_recipes(path=None):
    path = Path(path) if path else Path(__file__).resolve().parents[1] / 'config/visual-recipes.json'
    return json.loads(path.read_text(encoding='utf-8'))


def apply_recipe(name):
    return load_recipes()['recipes'].get(name)


def cell_settings(cell):
    key = '%d,%d' % tuple(cell)
    return load_recipes().get('cell_settings', {}).get(key, {})
'''
ENTRY = '''import json


def fixed_visibility_cells(settings):
    from visual_recipes import cell_settings
    x, y = settings['source_cell']
    rows = []
    for cx in range(x - 1, x + 2):
        for cy in range(y - 1, y + 2):
            state = cell_settings((cx, cy)).get('fixed_visibility_state')
            if state is not None:
                rows.append({'cell': [cx, cy], 'requested_state': state})
    return rows


def collect(settings):
    rows = fixed_visibility_cells(settings)
    return json.dumps(rows)


def other(settings):
    return fixed_visibility_cells(settings)


if __name__ == '__main__':
    collect({'source_cell': [0, 0]})
'''
DOCUMENT = {'format': 1, 'recipes': {'r': {'a': 1}},
            'cell_settings': {'10,1': {'visual_recipe': 'r', 'fixed_visibility_state': {'stronghold': 6},
                                       'clip_to_terrain': True},
                              '0,0': {'clip_to_terrain': True}}}


class Repo:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for folder in ('tools', 'config'):
            (self.root / folder).mkdir()
        self.write('tools/visual_recipes.py', READER)
        self.write('tools/import_town.py', ENTRY)
        self.table(DOCUMENT)

    def write(self, rel, text):
        (self.root / rel).write_text(text, encoding='utf-8')

    def table(self, document):
        self.write(TABLE, json.dumps(document, indent=2) + '\n')

    def drop_row_state(self):
        document = copy.deepcopy(DOCUMENT)
        del document['cell_settings']['10,1']['fixed_visibility_state']
        self.table(document)

    def index(self, form=pass_cache.PASS_KEY_FORM):
        return build_cache.SourceIndex(self.root, top_format=form)

    def digest(self, function='collect'):
        value, _, uncertain = self.index().entry_digest(self.root / 'tools/import_town.py', function)
        self.assert_certain = not uncertain
        return value

    def stage(self):
        selected, _ = self.index(build_cache.STAGE_TOP_FORMAT).selection(self.root / 'tools/import_town.py')
        return selected


class RowCarriedKeys(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.tmp.cleanup()

    def test_a_changed_row_rekeys_no_unit_key(self):
        before = self.repo.digest()
        self.assertTrue(self.repo.assert_certain)
        self.repo.drop_row_state()
        self.assertEqual(self.repo.digest(), before)
        index = self.repo.index()
        python, data, _, units = index.entry_units(self.repo.root / 'tools/import_town.py', 'collect')
        self.assertIn(TABLE, data)
        self.assertEqual(index.row_carried(self.repo.root / 'tools/import_town.py', 'collect', python, data, units),
                         {TABLE})

    def test_stage_keys_still_count_the_table(self):
        before = self.repo.stage()
        self.assertIn(TABLE, before)
        self.repo.drop_row_state()
        after = self.repo.stage()
        self.assertNotEqual(after[TABLE], before[TABLE])

    def test_the_reader_and_consumer_code_still_count(self):
        before = self.repo.digest()
        self.repo.write('tools/visual_recipes.py', READER.replace(".get(key, {})", ".get(key) or {}"))
        self.assertNotEqual(self.repo.digest(), before)
        middle = self.repo.digest()
        self.repo.write('tools/import_town.py', ENTRY.replace('range(x - 1, x + 2)', 'range(x - 2, x + 3)'))
        self.assertNotEqual(self.repo.digest(), middle)

    def test_another_entry_keeps_the_table_whole(self):
        before = self.repo.digest('other')
        self.repo.drop_row_state()
        self.assertNotEqual(self.repo.digest('other'), before)

    def rekeyed_by_the_row(self, files):
        """True when, with FILES written over the repository, the row change re-keys collect (the table counts whole)."""
        for rel, text in files.items():
            self.repo.write(rel, text)
        before = self.repo.digest()
        self.assertTrue(self.repo.assert_certain)
        self.repo.drop_row_state()
        return self.repo.digest() != before

    def test_a_reader_unit_outside_the_rule_keeps_the_table_whole(self):
        # the consumer also runs apply_recipe, which reads recipe blocks the inputs do not hold
        entry = ENTRY.replace('    from visual_recipes import cell_settings\n',
                              '    from visual_recipes import apply_recipe, cell_settings\n    apply_recipe("r")\n')
        self.assertTrue(self.rekeyed_by_the_row({'tools/import_town.py': entry}))

    def test_another_consumer_keeps_the_table_whole(self):
        entry = ENTRY.replace('def collect(settings):\n    rows = fixed_visibility_cells(settings)\n',
                              'def recipe_of(settings):\n    from visual_recipes import cell_settings\n'
                              '    return cell_settings(settings["source_cell"])\n\n\n'
                              'def collect(settings):\n    rows = fixed_visibility_cells(settings) + [recipe_of(settings)]\n')
        self.assertIn('recipe_of(settings)]', entry)
        self.assertTrue(self.rekeyed_by_the_row({'tools/import_town.py': entry}))

    def test_code_that_names_the_table_keeps_it_whole(self):
        entry = ENTRY.replace('    return json.dumps(rows)\n',
                              '    from pathlib import Path\n'
                              "    text = (Path(__file__).resolve().parents[1] / 'config/visual-recipes.json').read_text()\n"
                              '    return json.dumps(rows) + text\n')
        self.assertTrue(self.rekeyed_by_the_row({'tools/import_town.py': entry}))

    def test_a_module_that_reads_the_table_on_import_keeps_it_whole(self):
        helper = 'import visual_recipes\n\nHOME = visual_recipes.cell_settings((10, 1))\n\n\ndef home():\n    return HOME\n'
        entry = ENTRY.replace('    rows = fixed_visibility_cells(settings)\n',
                              '    from helper import home\n    rows = fixed_visibility_cells(settings) + [home()]\n')
        self.assertTrue(self.rekeyed_by_the_row({'tools/helper.py': helper, 'tools/import_town.py': entry}))


class AreaSourceUnits(unittest.TestCase):
    """The rule on the repository's own code."""

    def test_the_area_source_key_leaves_the_table_out(self):
        index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        script = ROOT / 'tools/import_town.py'
        python, data, uncertain, units = index.entry_units(script, 'collect')
        self.assertFalse(uncertain)
        self.assertIn(TABLE, data)
        self.assertEqual(index.row_carried(script, 'collect', python, data, units), {TABLE})

    def test_the_rules_name_real_code(self):
        index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        for (entry, function), tables in build_cache.ROW_CARRIED_TABLES.items():
            self.assertIn(function, index._module_symbols(entry)['units'], entry)
            for table, rule in tables.items():
                self.assertTrue((ROOT / table).is_file(), table)
                reader = index._module_symbols(rule['reader'])['units']
                self.assertTrue(rule['reads'] <= set(reader) | {'<top>'}, rule['reads'] - set(reader))
                for path, unit in rule['consumers']:
                    self.assertIn(unit, index._module_symbols(path)['units'], (path, unit))

    def test_the_dev1_areas_are_found_under_their_whole_table_key(self):
        import unit_store
        self.assertEqual(unit_store.legacy_sources('chim-area-source', AREA_SOURCE_KEY), (DEV1_AREA_SOURCE_KEY,))

    def test_a_changed_row_rebakes_only_the_frames_whose_radius_holds_it(self):
        """The v0.0.72-dev2 change: cell 10,1 lost its fixed visibility state. Of the frames around it, the units whose
        inputs differ are exactly the nine whose source radius (1) holds the cell: the cell's own frame (its settings
        and receipt) and its eight neighbours (their receipt's fixed visibility cells)."""
        import import_town
        import visual_recipes
        from chim import regions
        from chim import source_units
        real = visual_recipes.load_recipes()
        with_state = copy.deepcopy(real)
        with_state['cell_settings'].setdefault('10,1', {})['fixed_visibility_state'] = {'stronghold': 6}
        without = copy.deepcopy(real)
        without['cell_settings'].setdefault('10,1', {}).pop('fixed_visibility_state', None)
        frames = [(x, y) for x in range(6, 15) for y in range(-3, 6)]

        def inputs(document):
            out = {}
            with mock.patch.object(visual_recipes, 'load_recipes', lambda path=None: document), \
                    mock.patch.object(import_town, '_receipt_files', lambda data: {}), \
                    mock.patch.object(source_units, 'open_cache', lambda: (object(), 'game-data')):
                for cell in frames:
                    settings = regions.frame_settings(regions.frame_row(cell))
                    out[cell] = source_units.unit(settings, import_town.source_receipt('data', settings))[1]
            return out
        old, new = inputs(with_state), inputs(without)
        changed = {cell for cell in frames if old[cell] != new[cell]}
        self.assertEqual(changed, {(x, y) for x in (9, 10, 11) for y in (0, 1, 2)})
        self.assertNotEqual(old[(10, 1)]['settings'], new[(10, 1)]['settings'])
        self.assertEqual(old[(9, 0)]['settings'], new[(9, 0)]['settings'])
        self.assertNotEqual(old[(9, 0)]['receipt'], new[(9, 0)]['receipt'])


if __name__ == '__main__':
    unittest.main()
