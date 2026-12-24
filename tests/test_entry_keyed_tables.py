# SPDX-License-Identifier: GPL-3.0-only
"""Entry-keyed tables (tools/build_cache.py ENTRY_KEYED_TABLES, UNIT-KEY-WHOLE-FILE-63, BUILD-UNIT-KEYS-REACH-64): the
gallery quality profiles (config/gallery_model_quality.json) are read only by the bake of the creature a profile names,
for that creature's own mesh. They used to count whole in every key whose reach imported their reader module for
anything, so one changed profile re-keyed every resident, item model, player view part and NPC appearance. Now the table
leaves a key whose reach holds no reader of it, decided from the code itself, and a creature model unit carries its own
row in its inputs (actor_units.profile_inputs). The rule fails closed: any new reader in the reach, the module imported
whole, by star or by a computed name, the table or a pattern that holds it named, the reader's file named as a script,
a reader module that reads the table on import or looks names up at run time, or a carried reader that reads more than
its own row, keeps the table in the key."""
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

TABLE = 'config/gallery_model_quality.json'
RACER = 'r/cliffracer.nif'
DOCUMENT = {'format': 1, 'profiles': {RACER: {'whole': True, 'budget': 480}, 'r/guar.nif': {'budget': 300}}}

READER = '''import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def quality_profiles():
    return json.loads((ROOT / 'config/gallery_model_quality.json').read_text())['profiles']


def model_quality(spec):
    return quality_profiles().get(spec.get('mesh', '')) if spec['kind'] == 'CREA' else None


def catalogue():
    return ['body', 'head']


def main():
    print(model_quality({'kind': 'CREA', 'mesh': 'r/cliffracer.nif'}), catalogue())


if __name__ == '__main__':
    main()
'''
LABEL = '''CONVERTER_ENTRY = 'tools/prepare_gallery.py'
NAME = 'gallery-models'


def previous_sources():
    return [CONVERTER_ENTRY]


def identity(mesh):
    from prepare_gallery import model_quality
    return {'mesh': mesh, 'quality': model_quality({'kind': 'CREA', 'mesh': mesh})}
'''
AUDIT = '''from prepare_gallery import catalogue
from gallery_cache import NAME


def audit(name):
    return [name, NAME] + catalogue()
'''
NPC = '''def bake_standing(npc):
    from npc_seam_audit import audit
    return {'npc': npc, 'parts': audit(npc)}
'''
CREATURE = '''def normpath(path):
    return str(path).replace('\\\\', '/').lower()


def bake_kf(app):
    from prepare_gallery import quality_profiles
    profile = quality_profiles().get(normpath(app['mesh']))
    return {'mesh': app['mesh'], 'budget': (profile or {}).get('budget')}


def _unit(task):
    return bake_kf(task['app'])
'''
FILES = {
    'tools/prepare_gallery.py': READER,
    'tools/gallery_cache.py': LABEL,
    'tools/npc_seam_audit.py': AUDIT,
    'tools/npc_library.py': NPC,
    'tools/creature_library.py': CREATURE,
    'tools/prepare_area.py': 'def build_resident(row):\n    from npc_library import bake_standing\n'
                             "    return bake_standing(row['npc'])\n",
    'tools/prepare_item_models.py': 'def _convert(mesh):\n    from npc_seam_audit import audit\n    return audit(mesh)\n',
    'tools/prepare_npcs.py': "from npc_library import bake_standing\n\n\ndef main():\n    print(bake_standing('fargoth'))"
                             "\n\n\nif __name__ == '__main__':\n    main()\n",
    'tools/actor_library.py': "from creature_library import _unit\n\n\ndef main():\n"
                              "    print(_unit({'app': {'mesh': 'r/cliffracer.nif'}}))\n\n\n"
                              "if __name__ == '__main__':\n    main()\n",
}
# the units whose bakes read no profile: an NPC appearance, a room resident, an item model
NO_READER = (('tools/npc_library.py', 'bake_standing'), ('tools/prepare_area.py', 'build_resident'),
             ('tools/prepare_item_models.py', '_convert'))


class Repo:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for folder in ('tools', 'config'):
            (self.root / folder).mkdir()
        for rel, text in FILES.items():
            self.write(rel, text)
        self.table(DOCUMENT)

    def write(self, rel, text):
        (self.root / rel).write_text(text, encoding='utf-8')

    def table(self, document):
        self.write(TABLE, json.dumps(document, indent=2) + '\n')

    def flip_racer(self):
        document = json.loads((self.root / TABLE).read_text(encoding='utf-8'))
        document['profiles'][RACER]['whole'] = not document['profiles'][RACER]['whole']
        self.table(document)

    def index(self, form=pass_cache.PASS_KEY_FORM, **options):
        return build_cache.SourceIndex(self.root, top_format=form, **options)

    def digest(self, entry, **options):
        path, function = entry
        value, _, uncertain = self.index(**options).entry_digest(self.root / path, function)
        return value, uncertain

    def reach_names_table(self, entry):
        path, function = entry
        return TABLE in self.index().entry_units(self.root / path, function)[1]

    def stage(self, script):
        selected, _ = self.index(build_cache.STAGE_TOP_FORMAT).selection(self.root / script)
        return selected


class EntryKeyedKeys(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.tmp.cleanup()

    def test_a_profile_change_rekeys_no_unit_that_reads_no_profile(self):
        # the reach names the table (the reader module's import-time code, the label followed as a script run), but no
        # reached unit reads it
        before = {}
        for entry in NO_READER:
            self.assertTrue(self.repo.reach_names_table(entry), entry)
            before[entry] = self.repo.digest(entry)
            self.assertFalse(before[entry][1], entry)
        self.repo.flip_racer()
        for entry in NO_READER:
            self.assertEqual(self.repo.digest(entry), before[entry], entry)

    def test_the_creature_unit_key_leaves_its_own_row_to_its_inputs(self):
        entry = ('tools/creature_library.py', '_unit')
        self.assertTrue(self.repo.reach_names_table(entry))
        before = self.repo.digest(entry)
        self.repo.flip_racer()
        self.assertEqual(self.repo.digest(entry), before)

    def test_the_older_key_form_counts_the_table_whole(self):
        # what pass_cache.previous_digests looks stored units up under (build_cache.OLDER_UNIT_KEY_FORMS)
        for entry in NO_READER + (('tools/creature_library.py', '_unit'),):
            before = self.repo.digest(entry, entry_tables=False)
            self.repo.flip_racer()
            self.assertNotEqual(self.repo.digest(entry, entry_tables=False), before, entry)
            self.repo.flip_racer()
            self.assertEqual(self.repo.digest(entry, entry_tables=False), before, entry)
        # the forms carry further fields since the resident key fix (nested_keys): one of them reads the table whole
        self.assertTrue(any(form.get('entry_tables') is False for form in build_cache.OLDER_UNIT_KEY_FORMS))

    def test_the_recorded_form_finds_the_units_stored_before_the_change(self):
        """A unit stored while the keys counted the table whole (its value then: the rule's 'recorded') is found
        under the 'recorded' form whatever the table holds now, and only where no unit reads it but for carried rows."""
        rule = build_cache.ENTRY_KEYED_TABLES[TABLE]
        then = self.repo.index().files[TABLE]
        with mock.patch.dict(rule, recorded=then):
            stored = {entry: self.repo.digest(entry, entry_tables=False)
                      for entry in NO_READER + (('tools/creature_library.py', '_unit'),)}
            for entry, value in stored.items():
                self.assertEqual(self.repo.digest(entry, entry_tables='recorded'), value, entry)
            self.repo.flip_racer()
            for entry, value in stored.items():
                self.assertEqual(self.repo.digest(entry, entry_tables='recorded'), value, entry)
                self.assertNotEqual(self.repo.digest(entry, entry_tables=False), value, entry)
            # a script key (a whole-file unit key) the same way
            script = self.repo.root / 'tools/prepare_npcs.py'
            selected, uncertain = self.repo.index(entry_tables='recorded').selection(script)
            self.assertFalse(uncertain)
            self.assertEqual(selected.get(TABLE), then)
            self.assertNotIn(TABLE, self.repo.index().selection(script)[0])
            # a reach that reads the table keeps today's value in every form
            npc = NPC.replace('    from npc_seam_audit import audit\n',
                              '    from npc_seam_audit import audit\n    from prepare_gallery import model_quality\n')
            self.repo.write('tools/npc_library.py', npc)
            entry = ('tools/npc_library.py', 'bake_standing')
            self.assertEqual(self.repo.digest(entry, entry_tables='recorded'), self.repo.digest(entry, entry_tables=False))
            self.assertNotEqual(self.repo.index(entry_tables='recorded').selection(script)[0].get(TABLE), then)
        self.assertTrue(any(form.get('entry_tables') == 'recorded' for form in build_cache.OLDER_UNIT_KEY_FORMS))

    def test_a_stage_that_runs_a_reader_still_counts_the_table(self):
        before = self.repo.stage('tools/actor_library.py')
        self.assertIn(TABLE, before)
        self.assertNotIn(TABLE, self.repo.stage('tools/prepare_npcs.py'))
        self.repo.flip_racer()
        self.assertNotEqual(self.repo.stage('tools/actor_library.py')[TABLE], before[TABLE])

    def test_the_code_still_counts(self):
        entry = ('tools/npc_library.py', 'bake_standing')
        before = self.repo.digest(entry)
        self.repo.write('tools/prepare_gallery.py', READER.replace("['body', 'head']", "['body', 'head', 'hair']"))
        self.assertNotEqual(self.repo.digest(entry), before)

    def test_a_recorded_stage_with_the_table_is_compared_without_it(self):
        old = {'sources': {'by_file': {TABLE: 'a' * 64, 'tools/x.py': 'units4:1'}, 'digest': 'd', 'files': 2}}
        new = {'sources': {'by_file': {'tools/x.py': 'units4:1'}, 'digest': 'e', 'files': 1}}
        seen = build_cache.entry_keyed_as_recorded(old, new)
        self.assertEqual(seen['sources']['by_file'], old['sources']['by_file'])
        self.assertEqual(seen['sources']['files'], 2)
        # a key that still counts the table is compared with its own value
        kept = {'sources': {'by_file': {TABLE: 'b' * 64, 'tools/x.py': 'units4:1'}, 'digest': 'f', 'files': 2}}
        self.assertIs(build_cache.entry_keyed_as_recorded(old, kept), kept)


class FailsClosed(unittest.TestCase):
    """Each change puts a reader of the table, or code whose reading of it the text cannot rule out, into a reach a key
    counts: the table is back in that key, so the profile change re-keys it."""

    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.tmp.cleanup()

    def rekeyed(self, files, entry=('tools/npc_library.py', 'bake_standing')):
        for rel, text in files.items():
            self.repo.write(rel, text)
        before, uncertain = self.repo.digest(entry)
        self.repo.flip_racer()
        return self.repo.digest(entry)[0] != before or uncertain

    def test_the_unchanged_tree_leaves_the_table_out(self):
        self.assertFalse(self.rekeyed({}))
        self.assertFalse(self.rekeyed({}, ('tools/creature_library.py', '_unit')))

    def test_a_new_reader_in_a_module_the_key_reaches(self):
        npc = NPC.replace('    from npc_seam_audit import audit\n',
                          '    from npc_seam_audit import audit\n    from prepare_gallery import model_quality\n'
                          "    model_quality({'kind': 'NPC_', 'mesh': npc})\n")
        self.assertTrue(self.rekeyed({'tools/npc_library.py': npc}))
        # the same reader one module further down: the resident and the item model keys reach it
        audit = AUDIT.replace('from prepare_gallery import catalogue\n',
                              'from prepare_gallery import catalogue, model_quality\n')
        self.assertTrue(self.rekeyed({'tools/npc_seam_audit.py': audit}, ('tools/prepare_item_models.py', '_convert')))

    def test_an_npc_bake_that_reads_its_entry(self):
        npc = NPC.replace('    from npc_seam_audit import audit\n',
                          '    from npc_seam_audit import audit\n    from prepare_gallery import quality_profiles\n'
                          '    quality_profiles().get(npc)\n')
        self.assertTrue(self.rekeyed({'tools/npc_library.py': npc}))

    def test_a_new_reader_function_in_the_reader_module(self):
        reader = READER.replace('def catalogue():\n    return',
                                "def budget(mesh):\n    return model_quality({'kind': 'CREA', 'mesh': mesh})\n\n\n"
                                'def catalogue():\n    return')
        audit = AUDIT.replace('import catalogue\n', 'import budget, catalogue\n')
        self.assertTrue(self.rekeyed({'tools/prepare_gallery.py': reader, 'tools/npc_seam_audit.py': audit}))

    def test_a_reader_that_was_not_one(self):
        reader = READER.replace("    return ['body', 'head']\n", "    return ['body', 'head'] + list(quality_profiles())\n")
        self.assertTrue(self.rekeyed({'tools/prepare_gallery.py': reader}))

    def test_the_reader_module_imported_whole(self):
        audit = AUDIT.replace('from prepare_gallery import catalogue\n', 'import prepare_gallery\n') \
            .replace('+ catalogue()', '+ prepare_gallery.catalogue()')
        self.assertTrue(self.rekeyed({'tools/npc_seam_audit.py': audit}))

    def test_every_name_of_the_reader_module(self):
        audit = AUDIT.replace('from prepare_gallery import catalogue\n', 'from prepare_gallery import *\n')
        self.assertTrue(self.rekeyed({'tools/npc_seam_audit.py': audit}))

    def test_the_reader_module_by_a_computed_name(self):
        npc = NPC.replace('    from npc_seam_audit import audit\n',
                          "    from npc_seam_audit import audit\n    import importlib\n"
                          "    importlib.import_module('prepare_' + 'gallery')\n")
        self.assertTrue(self.rekeyed({'tools/npc_library.py': npc}))

    def test_the_table_named(self):
        npc = NPC.replace('    from npc_seam_audit import audit\n',
                          '    from npc_seam_audit import audit\n    from pathlib import Path\n'
                          "    Path('config/gallery_model_quality.json').read_text()\n")
        self.assertTrue(self.rekeyed({'tools/npc_library.py': npc}))

    def test_a_config_file_by_a_computed_name(self):
        npc = NPC.replace('def bake_standing(npc):\n', 'def bake_standing(npc, name):\n') \
            .replace('    from npc_seam_audit import audit\n',
                     '    from npc_seam_audit import audit\n    from pathlib import Path\n'
                     "    (Path(__file__).resolve().parents[1] / 'config' / name).read_text()\n")
        self.assertTrue(self.rekeyed({'tools/npc_library.py': npc}))

    def test_a_reader_module_that_reads_the_table_on_import(self):
        reader = READER.replace('\n\ndef catalogue():', '\n\nPROFILES = quality_profiles()\n\n\ndef catalogue():')
        self.assertTrue(self.rekeyed({'tools/prepare_gallery.py': reader}))

    def test_a_reader_module_that_looks_names_up(self):
        reader = READER.replace('\n\ndef catalogue():', '\n\ndef named(name):\n    return globals()[name]\n\n\n'
                                                       'def catalogue():')
        self.assertTrue(self.rekeyed({'tools/prepare_gallery.py': reader}))

    def test_a_label_module_that_can_start_a_process(self):
        label = LABEL.replace('def previous_sources():\n    return [CONVERTER_ENTRY]\n',
                              'def previous_sources():\n    import subprocess\n'
                              "    subprocess.run(['python3', CONVERTER_ENTRY])\n    return [CONVERTER_ENTRY]\n")
        self.assertTrue(self.rekeyed({'tools/gallery_cache.py': label}))

    def test_the_reader_file_named_outside_a_label(self):
        audit = AUDIT.replace('    return [name, NAME]', "    script = 'tools/prepare_gallery.py'\n"
                                                          '    return [name, NAME, script]')
        self.assertTrue(self.rekeyed({'tools/npc_seam_audit.py': audit}))

    def test_a_carried_reader_that_reads_another_row(self):
        creature = CREATURE.replace(".get(normpath(app['mesh']))", ".get(normpath(app['base']))")
        self.assertTrue(self.rekeyed({'tools/creature_library.py': creature}, ('tools/creature_library.py', '_unit')))

    def test_a_carried_reader_that_reads_the_table_whole(self):
        creature = CREATURE.replace("    return {'mesh'", "    count = len(quality_profiles())\n    return {'mesh'")
        self.assertTrue(self.rekeyed({'tools/creature_library.py': creature}, ('tools/creature_library.py', '_unit')))

    def test_a_carried_reader_under_another_name(self):
        creature = CREATURE.replace('import quality_profiles\n', 'import quality_profiles as profiles\n') \
            .replace('quality_profiles().get', 'profiles().get')
        self.assertTrue(self.rekeyed({'tools/creature_library.py': creature}, ('tools/creature_library.py', '_unit')))

    def test_a_reader_outside_the_carried_ones(self):
        creature = CREATURE.replace("def _unit(task):\n    return bake_kf(task['app'])\n",
                                    "def _unit(task):\n    from prepare_gallery import model_quality\n"
                                    "    model_quality({'kind': 'CREA', 'mesh': task['app']['mesh']})\n"
                                    "    return bake_kf(task['app'])\n")
        self.assertTrue(self.rekeyed({'tools/creature_library.py': creature}, ('tools/creature_library.py', '_unit')))


class RepositoryRule(unittest.TestCase):
    """The rule on the repository's own code."""

    @classmethod
    def setUpClass(cls):
        cls.index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)

    def test_the_rule_names_real_code(self):
        # the row-keyed tables (row_flow) have their own rule and tests (tests/test_row_keyed_tables.py)
        for table, rule in build_cache.ENTRY_KEYED_TABLES.items():
            if rule.get('row_flow'):
                continue
            self.assertTrue((ROOT / table).is_file(), table)
            raw = (ROOT / rule['reader']).read_text(encoding='utf-8')
            readers = build_cache.table_readers(raw, table)
            self.assertTrue(readers and {'quality_profiles', 'model_quality'} <= readers, readers)
            for path, unit in rule['labels']:
                self.assertIn(unit, self.index._module_symbols(path)['units'], path)
                self.assertTrue(build_cache.runs_no_files((ROOT / path).read_text(encoding='utf-8')), path)
            for (entry, function), consumers in rule['carried'].items():
                self.assertIn(function, self.index._module_symbols(entry)['units'], entry)
                for path, unit in consumers:
                    text = (ROOT / path).read_text(encoding='utf-8')
                    self.assertTrue(build_cache.reads_own_entry(text, unit, readers, rule['entry_args']), (path, unit))
            hexadecimal = set('0123456789abcdef')
            self.assertTrue(len(rule['recorded']) == 64 and set(rule['recorded']) <= hexadecimal)
            for mesh, value in rule['recorded_rows'].items():
                self.assertEqual(mesh, mesh.replace('\\', '/').lower(), mesh)     # as the readers look rows up
                self.assertTrue(len(value) == 64 and set(value) <= hexadecimal, mesh)

    def test_one_profile_change_rekeys_no_resident_room_npc_item_or_player_view_unit(self):
        """The v0.0.72-dev7 racer check: of the unit keys that counted the table, only the creature model's reach reads
        it, and only for the unit's own mesh, which its inputs carry (actor_units.profile_inputs)."""
        entries = (('tools/npc_library.py', 'bake_standing'), ('tools/prepare_area.py', 'build_resident'),
                   ('tools/prepare_area.py', 'build_room'), ('tools/prepare_item_models.py', '_convert'),
                   ('tools/prepare_player_view.py', 'bake_unit'), ('tools/player_inventory_pose.py', 'bake_body'),
                   ('tools/prepare_combat.py', 'bake_fighter'), ('tools/creature_library.py', '_unit'))
        before = {entry: self.index.entry_digest(ROOT / entry[0], entry[1]) for entry in entries}
        saved = self.index.files[TABLE]
        try:
            self.index.files[TABLE] = 'f' * 64
            after = {entry: self.index.entry_digest(ROOT / entry[0], entry[1]) for entry in entries}
        finally:
            self.index.files[TABLE] = saved
        for entry in entries:
            self.assertFalse(before[entry][2], entry)
            self.assertEqual(after[entry], before[entry], entry)

    def test_the_creature_inputs_carry_only_a_changed_row_of_their_own(self):
        import actor_units
        rule = build_cache.ENTRY_KEYED_TABLES[TABLE]
        profiles = json.loads((ROOT / TABLE).read_text(encoding='utf-8'))['profiles']
        recorded = {mesh: pass_cache.input_digest(row) for mesh, row in profiles.items()}
        flipped = json.loads(json.dumps(profiles))
        flipped[RACER]['whole'] = not flipped[RACER]['whole']
        gone = {mesh: row for mesh, row in profiles.items() if mesh != RACER}
        meshes = sorted(profiles) + ['r/guar.nif', 'r\\CliffRacer.NIF']

        def inputs(table):
            with mock.patch('prepare_gallery.quality_profiles', lambda: table), \
                    mock.patch.dict(rule, recorded_rows=recorded):
                return {mesh: actor_units.profile_inputs(mesh) for mesh in meshes}
        same, changed = inputs(profiles), inputs(flipped)
        self.assertEqual(same, {mesh: {} for mesh in meshes})       # every row as recorded: the inputs units had then
        self.assertEqual({mesh for mesh in meshes if changed[mesh]}, {RACER, 'r\\CliffRacer.NIF'})
        self.assertEqual(changed[RACER], {'quality_profile': flipped[RACER]})
        self.assertEqual(inputs(gone)[RACER], {'quality_profile': None})    # a row taken out is a change too
        with mock.patch.dict(rule, recorded_rows={}):
            with mock.patch('prepare_gallery.quality_profiles', lambda: profiles):
                self.assertEqual(actor_units.profile_inputs(RACER), {'quality_profile': profiles[RACER]})
                self.assertEqual(actor_units.profile_inputs('r/guar.nif'), {})

    def test_the_whole_route_carries_no_row(self):
        import actor_units
        import creature_whole
        rule = build_cache.ENTRY_KEYED_TABLES[TABLE]
        task = (creature_whole.METHOD, 'data', 'palette', {'mesh': RACER, 'id': 'cliff racer'}, False, 1.0)
        with mock.patch('seam_methods.unit_inputs', lambda mesh, entry: {}), mock.patch.dict(rule, recorded_rows={}):
            whole = actor_units.creature_inputs(task, 'p' * 64)
            kf = actor_units.creature_inputs(('kf',) + task[1:], 'p' * 64)
        self.assertNotIn('quality_profile', whole)
        self.assertIn('quality_profile', kf)

    def test_whole_file_unit_keys_hold_only_the_tables_they_read(self):
        """A unit cache keyed on whole files (tests/test_unit_store.py WHOLE_FILE_KEYS) counts a table of the rule
        only when its reach reads it; the list of those that do can only shrink."""
        import reuse_all
        found = {}
        for opener in reuse_all.unit_cache_openers(ROOT):
            for script in opener['scripts'] or ():
                if isinstance(script, (list, tuple)):
                    continue
                rel = Path(script).resolve().relative_to(ROOT.resolve()).as_posix()
                _, data, uncertain = self.index.closure(Path(script))
                tables = {table for table, rule in build_cache.ENTRY_KEYED_TABLES.items()
                          if not rule.get('row_flow') and (table in data or uncertain)}
                if tables:
                    found[rel] = tables
        self.assertEqual(found, WHOLE_FILE_TABLE_READERS)


# The whole-file unit keys that still count a table of build_cache.ENTRY_KEYED_TABLES, each because its reach reads
# it: the town region cache keys all of tools/import_town.py, whose reach runs the creature residents' bake
# (creature_residents.bake_task reads the profile of each resident creature). Shrinks, never grows.
WHOLE_FILE_TABLE_READERS = {'tools/import_town.py': {TABLE}}


if __name__ == '__main__':
    unittest.main()
