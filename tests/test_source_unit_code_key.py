# SPDX-License-Identifier: GPL-3.0-only
"""An area's source catalogue unit is keyed on the code collect runs, not on the whole code files its receipt lists
(tools/chim/source_units.py keyed_receipt; BUILD-UNIT-KEYS-BY-INPUT-BYTES-76).

The receipt (import_town.source_receipt) lists the SHA-256 of whole code files: tools/import_town.py, tools/lava.py,
src/mwad/script_visibility.py and the collision-source modules. Digested whole into the unit's inputs, an edit of any
function in them, one collect never runs included, made every area's catalogue again. The unit key's code part
(pass_cache.source_digest of import_town.collect) already counts what collect runs, so the inputs now hold the receipt
without those hashes; the receipt file the source stage writes keeps them. A unit stored under the earlier inputs (the
receipt whole) is found under them and stored again under the current ones. Synthetic files, no game data."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_cache  # noqa: E402
import import_town  # noqa: E402
import pass_cache  # noqa: E402
from chim import source_units  # noqa: E402

# the code files the receipt lists whole, and where in the receipt
LISTED = {'src/mwad/script_visibility.py': ('visibility_code_sha256',),
          'tools/import_town.py': ('conversion', 'code_sha256', 'import_town.py'),
          'tools/lava.py': ('conversion', 'code_sha256', 'lava.py'),
          'tools/collision_source.py': ('conversion', 'collision_source', 'code_sha256', 'collision_source.py'),
          'tools/collision_source_env.py': ('conversion', 'collision_source', 'code_sha256',
                                            'collision_source_env.py')}


def edited(receipt, field):
    """RECEIPT as source_receipt gives it after an edit of the code file whose hash is at FIELD."""
    out = json.loads(json.dumps(receipt))
    holder = out
    for name in field[:-1]:
        holder = holder[name]
    holder[field[-1]] = '0' * 64 if holder[field[-1]] != '0' * 64 else '1' * 64
    return out


class SourceUnitCodeKey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import known_inputs
        cls.shared = tempfile.TemporaryDirectory()
        lock = Path(cls.shared.name) / 'inputs.json'
        lock.write_text(json.dumps({'schema': known_inputs.LOCK_SCHEMA,
                                    'files': {'Morrowind.esm': {'sha256': '2' * 64}}}))
        cls.env = {'AMIWIND_PASS_CACHE': str(Path(cls.shared.name) / 'cache'), known_inputs.LOCK_ENV: str(lock),
                   'AMIWIND_LAVA': 'quake'}

    @classmethod
    def tearDownClass(cls):
        cls.shared.cleanup()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root / 'data'
        self.data.mkdir()
        for name in ('Morrowind.esm', 'Morrowind.bsa'):
            (self.data / name).write_bytes(b'synthetic ' + name.encode() + self.id().encode())
        self.settings = {'source_cell': [2, 8], 'source_radius': 0, 'centre': [0, 0], 'scale': 0.25,
                         'town': {'id': 'synthetic', 'title': 'Synthetic', 'visual_group': 'synthetic',
                                  'test': self.id()}}
        patcher = patch.dict(os.environ, self.env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.receipt = import_town.source_receipt(self.data, self.settings)

    def inputs(self, receipt):
        cache, inputs = source_units.unit(self.settings, receipt)
        self.assertIsNotNone(cache)
        return cache, inputs

    def test_an_edit_of_a_listed_code_file_keeps_the_unit(self):
        _, inputs = self.inputs(self.receipt)
        for path, field in LISTED.items():
            with self.subTest(path=path):
                self.assertEqual(self.inputs(edited(self.receipt, field))[1], inputs)

    def test_the_receipt_file_keeps_the_code_hashes(self):
        self.assertEqual(sorted(self.receipt['conversion']['code_sha256']), ['import_town.py', 'lava.py'])
        self.assertIn('visibility_code_sha256', self.receipt)
        self.assertNotIn('visibility_code_sha256', source_units.keyed_receipt(self.receipt))
        self.assertIn('visibility_code_sha256', self.receipt)              # the receipt itself is left as it is

    def test_a_changed_game_file_mode_or_geometry_still_makes_it_again(self):
        _, inputs = self.inputs(self.receipt)
        changes = []
        files = json.loads(json.dumps(self.receipt))
        name = sorted(files['files'])[0]
        files['files'][name] = '3' * 64
        changes.append(files)
        mode = json.loads(json.dumps(self.receipt))
        mode['conversion']['lava_mode'] = 'other'
        changes.append(mode)
        collision = json.loads(json.dumps(self.receipt))
        collision['conversion']['collision_source']['mode'] = 'other'
        changes.append(collision)
        geometry = json.loads(json.dumps(self.receipt))
        geometry['geometry']['scale'] = 0.5
        changes.append(geometry)
        for receipt in changes:
            self.assertNotEqual(self.inputs(receipt)[1], inputs)

    def test_a_unit_stored_under_the_earlier_inputs_is_found_and_stored_again(self):
        cache, inputs = self.inputs(self.receipt)
        earlier = dict(inputs, receipt=source_units._digest(self.receipt))
        self.assertNotEqual(earlier, inputs)
        contents = {'scenery/scenery-index.json': b'{"references": []}\n', 'audit/placements.json': b'[]\n'}
        cache.store_files(earlier, {'format': source_units.FORMAT, 'area': 'synthetic'}, contents)
        self.assertIsNone(cache.load_unit(inputs))
        work = self.root / 'work'
        work.mkdir()
        self.assertTrue(source_units.restore(cache, inputs, work, self.receipt))
        self.assertEqual((work / 'audit/placements.json').read_bytes(), b'[]\n')
        self.assertEqual(json.loads((work / source_units.RECEIPT).read_text()), self.receipt)
        row, files = cache.load_unit(inputs)
        self.assertEqual(files, contents)
        self.assertEqual(row, {'format': source_units.FORMAT, 'area': 'synthetic'})


class RepositorySourceUnitCodeKey(unittest.TestCase):
    def test_the_code_part_counts_what_collect_runs_of_the_listed_files(self):
        """Each listed code file collect runs is in the code part of the key (pass_cache.source_digest of collect);
        the rest of it is code collect never runs, which the receipt alone counted."""
        index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)
        python, _, uncertain, units = index.entry_units(ROOT / 'tools/import_town.py', 'collect')
        self.assertFalse(uncertain)
        for path in ('tools/import_town.py', 'tools/lava.py', 'tools/collision_source.py',
                     'tools/collision_source_env.py', 'src/mwad/script_visibility.py'):
            with self.subTest(path=path):
                self.assertIn(path, python)
                self.assertTrue(units.get(path))


if __name__ == '__main__':
    unittest.main()
