# SPDX-License-Identifier: GPL-3.0-only
"""Row-keyed tables (tools/build_cache.py ROW_TABLES, BUILD-UNIT-KEYS-REACH-64, UNIT-KEY-WHOLE-FILE-63): the per-model
face entries (config/model-face-overrides.json), the seam baseline (config/mesh-seam-baseline.json) and the head floors
(config/model-head-floors.json), read through tools/model_face_overrides.py. Its module-level path constants made every
key whose reach held the module count the three files whole, so one changed row re-keyed every creature model, NPC
appearance, resident, arena fighter, guard, player view part and town region unit and 18 stage keys. Now each row key is
followed from the code (row_flow): a key leaves a table out when no reached code reads a row of it but through a row key
its unit's inputs carry (build_cache.row_inputs, only a row that differs from the row the keys last counted). Anything
the text does not show keeps the table whole: these tests change one row and check which keys move, and break the flow
one way at a time."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_cache  # noqa: E402
import pass_cache  # noqa: E402

FACE = 'config/model-face-overrides.json'
SEAM = 'config/mesh-seam-baseline.json'
FLOOR = 'config/model-head-floors.json'
TABLES = (FACE, SEAM, FLOOR)

READER = '''"""The per-model tables: config/model-face-overrides.json and the others."""
import json
from pathlib import Path

OVERRIDES_PATH = Path(__file__).resolve().parents[1] / 'config/model-face-overrides.json'
_cache = {}


def load(path=None):
    path = Path(path or OVERRIDES_PATH)
    if str(path) not in _cache:
        data = json.loads(path.read_text(encoding='utf-8'))
        _cache[str(path)] = {(e['kind'], e['model'].lower()): e for e in data['entries']}
    return _cache[str(path)]


SEAM_BASELINE_PATH = Path(__file__).resolve().parents[1] / 'config/mesh-seam-baseline.json'


def load_seam_baseline(path=None):
    path = Path(path or SEAM_BASELINE_PATH)
    return {k.lower(): v for k, v in json.loads(path.read_text(encoding='utf-8'))['models'].items()}


HEAD_FLOORS_PATH = Path(__file__).resolve().parents[1] / 'config/model-head-floors.json'


def load_head_floors(path=None):
    path = Path(path or HEAD_FLOORS_PATH)
    return {e['body'].lower(): e for e in json.loads(path.read_text(encoding='utf-8'))['entries']}


def body_key(appearance):
    parts = {p.get('slot'): str(p.get('id', '')).lower() for p in (appearance or {}).get('parts', [])}
    if not parts.get(0):
        return None
    return parts[0] + '|' + parts.get(1, '')


def head_floor(body, path=None):
    if not body:
        return None
    entry = load_head_floors(path).get(str(body).strip().lower())
    return int(entry['head_floor']) if entry else None


def extra_faces(model, kind='npc', path=None):
    if not model:
        return 0
    entry = load(path).get((kind, str(model).strip().lower()))
    return int(entry['extra_faces']) if entry else 0
'''
GEOMETRY = '''def seam_stop(model, uncovered, kind='npc', baseline=None):
    if baseline is None:
        from model_face_overrides import load_seam_baseline
        baseline = load_seam_baseline()
    key = '%s:%s' % (kind, str(model or '').strip().lower())
    line = baseline.get(key)
    if line is not None and uncovered > line['uncovered']:
        raise ValueError('seam stop: %s %s is past its line in config/mesh-seam-baseline.json' % (kind, model))
    return 'passing' if not uncovered else 'baselined'


def _bake_once(shapes, budget=480, model=None, body_key=None, extra_faces=0, keep_whole_retry=True,
               head_detail=None):
    _call = dict(locals())
    _call.pop('head_detail', None)
    from model_face_overrides import head_floor as _head_floor
    floor = _head_floor(body_key) if body_key else None
    faces = len(shapes) + extra_faces - (floor or 0)
    if keep_whole_retry and faces > budget:
        return bake(**dict(_call, model=None, keep_whole_retry=False))
    status = None
    if model and faces:
        status = seam_stop(model, faces)
    return {'faces': faces, 'status': status}


def bake(*args, head_detail=None, **kwargs):
    if head_detail is not None:
        kwargs['head_detail'] = head_detail
    return _bake_once(*args, **kwargs)
'''
SKELETAL = '''def skeletal_from_shapes(shapes, budgets=(480,), **bake_args):
    from npc_geometry import bake
    fit = bake_args.pop('fit_skin', False)
    bake_args.setdefault('budget', budgets[0])
    return dict(bake(shapes, **bake_args), fit=fit)


def skeletal_model(shapes, **options):
    return skeletal_from_shapes(shapes, **options)
'''
NPC = '''def _bake_standing(task):
    from npc_geometry import bake
    from model_face_overrides import extra_faces, body_key
    data, appearance = task
    if appearance.get('skeletal'):
        from skeletal_actor import skeletal_model
        return skeletal_model(appearance['parts'], fit_skin=True)
    return bake(appearance['parts'], budget=480, extra_faces=extra_faces(appearance['id']), model=appearance['id'],
                body_key=body_key(appearance))


def bake_standing(task):
    return _bake_standing(task)
'''
LOD = '''import hashlib
import inspect
from pathlib import Path

BAKE_DATA = ('config/model-face-overrides.json', 'config/model-head-floors.json')


def code_identity():
    import model_face_overrides
    texts = [inspect.getsource(model_face_overrides)]
    root = Path(__file__).resolve().parents[1]
    for name in BAKE_DATA:
        texts.append((root / name).read_text(encoding='utf-8'))
    return hashlib.sha256('\\0'.join(texts).encode()).hexdigest()


def _pool(settings):
    return {'pool': settings.get('pool'), 'code': code_identity()}
'''
AREA = '''def _bake_resident(task, profile_name):
    from npc_geometry import bake
    from model_face_overrides import extra_faces, body_key
    from npc_lod import _pool
    data, palette, appearance = task[:3]
    pool = _pool({'pool': None})
    return bake(appearance['parts'], extra_faces=extra_faces(appearance['id']), model=appearance['id'],
                body_key=body_key(appearance)), pool


def build_resident(task):
    return _bake_resident(task, 'idle')
'''
TABLE_MODELS = '''DAGOTH_BAKE = {'face_limit': 1024}


def model(shapes, budgets=None, **bake_args):
    from skeletal_actor import skeletal_from_shapes
    return skeletal_from_shapes(shapes, budgets or (480,), **bake_args)


def library_unit(task):
    if task.get('dagoth'):
        budgets, bake_args = (1024,), dict(DAGOTH_BAKE)
        bake_args.update(fit_skin=True)
    elif task.get('minimum'):
        bake_args = {'minimum_faces': task['minimum']} if task['minimum'] else {}
    else:
        budgets, bake_args = (480,), {}
    return model(task['parts'], **bake_args)
'''
CREATURE = '''def normpath(path):
    return str(path).replace('\\\\', '/').lower()


def checked_bake(shapes, model, budget=480):
    from npc_geometry import bake, seam_stop
    from model_face_overrides import extra_faces
    out = bake(shapes, budget=budget, extra_faces=extra_faces(model, 'creature'))
    seam_stop(model, out['faces'], kind='creature')
    return out


def bake_kf(data, palette, app):
    return checked_bake(app['parts'], normpath(app['mesh']))


def _unit(task):
    method, data, palette, app = task
    if method == 'table':
        from creature_tables import library_unit
        return library_unit(app)
    return bake_kf(data, palette, app)
'''
FIGHTER = '''def bake_fighter(task):
    from skeletal_actor import skeletal_model
    common = (task['parts'],)
    return skeletal_model(*common, fit_skin=False)
'''
FILES = {
    'tools/model_face_overrides.py': READER,
    'tools/npc_geometry.py': GEOMETRY,
    'tools/skeletal_actor.py': SKELETAL,
    'tools/npc_library.py': NPC,
    'tools/npc_lod.py': LOD,
    'tools/prepare_area.py': AREA,
    'tools/creature_tables.py': TABLE_MODELS,
    'tools/creature_library.py': CREATURE,
    'tools/prepare_combat.py': FIGHTER,
    'tools/actor_library.py': "from creature_library import _unit\nfrom npc_library import bake_standing\n\n\n"
                              "def main():\n    print(_unit(('kf', None, None, {'mesh': 'r/guar.nif', 'parts': []})), "
                              "bake_standing((None, {'id': 'fargoth', 'parts': []})))\n\n\n"
                              "if __name__ == '__main__':\n    main()\n",
    'tools/prepare_arena.py': "from prepare_combat import bake_fighter\n\n\n"
                              "def main():\n    print(bake_fighter({'parts': []}))\n\n\n"
                              "if __name__ == '__main__':\n    main()\n",
}
DOCUMENTS = {
    FACE: {'schema': 1, 'entries': [{'model': 'fargoth', 'kind': 'npc', 'extra_faces': 10},
                                    {'model': 'r/guar.nif', 'kind': 'creature', 'extra_faces': 5}]},
    SEAM: {'schema': 1, 'models': {'npc:fargoth': {'uncovered': 2}, 'creature:r/guar.nif': {'uncovered': 1}}},
    FLOOR: {'schema': 1, 'entries': [{'body': 'b_head|b_hair', 'head_floor': 80}]},
}
# the unit caches: each reads rows only through the row keys its inputs carry, or reads none
CREATURE_UNIT = ('tools/creature_library.py', '_unit')
NPC_UNIT = ('tools/npc_library.py', 'bake_standing')
RESIDENT_UNIT = ('tools/prepare_area.py', 'build_resident')
FIGHTER_UNIT = ('tools/prepare_combat.py', 'bake_fighter')
UNITS = (CREATURE_UNIT, NPC_UNIT, RESIDENT_UNIT, FIGHTER_UNIT)


class Repo:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for folder in ('tools', 'config'):
            (self.root / folder).mkdir()
        for rel, text in FILES.items():
            self.write(rel, text)
        for table, document in DOCUMENTS.items():
            self.write(table, json.dumps(document, indent=2) + '\n')

    def write(self, rel, text):
        (self.root / rel).write_text(text, encoding='utf-8')

    def change_row(self, table):
        """One row of TABLE changed (the NPC's face entry, seam line or the head floor)."""
        document = json.loads((self.root / table).read_text(encoding='utf-8'))
        if table == FACE:
            document['entries'][0]['extra_faces'] += 1
        elif table == SEAM:
            document['models']['npc:fargoth']['uncovered'] += 1
        else:
            document['entries'][0]['head_floor'] += 1
        self.write(table, json.dumps(document, indent=2) + '\n')

    def index(self, form=pass_cache.PASS_KEY_FORM, **options):
        return build_cache.SourceIndex(self.root, top_format=form, **options)

    def digest(self, entry, **options):
        path, function = entry
        value, _, uncertain = self.index(**options).entry_digest(self.root / path, function)
        return value, uncertain

    def reach_names(self, entry):
        path, function = entry
        return set(TABLES) & set(self.index().entry_units(self.root / path, function)[1])

    def stage(self, script):
        selected, _ = self.index(build_cache.STAGE_TOP_FORMAT).selection(self.root / script)
        return selected


class RowKeyedKeys(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.tmp.cleanup()

    def test_a_changed_row_rekeys_no_unit_key(self):
        """Every unit's reach names the three tables; a changed row of any of them moves no unit's code key (a unit that
        reads that row carries it in its inputs, build_cache.row_inputs)."""
        for entry in UNITS:
            self.assertEqual(self.repo.reach_names(entry), set(TABLES), entry)
        before = {entry: self.repo.digest(entry) for entry in UNITS}
        for entry, (_, uncertain) in before.items():
            self.assertFalse(uncertain, entry)
        for table in TABLES:
            self.repo.change_row(table)
            for entry in UNITS:
                self.assertEqual(self.repo.digest(entry), before[entry], (table, entry))

    def test_the_older_key_form_counts_the_tables_whole(self):
        for entry in UNITS:
            before = self.repo.digest(entry, entry_tables=False)
            self.repo.change_row(FACE)
            self.assertNotEqual(self.repo.digest(entry, entry_tables=False), before, entry)

    def test_the_recorded_form_finds_the_units_stored_before_the_change(self):
        index = self.repo.index()
        recorded = {table: index.files[table] for table in TABLES}
        stored = {entry: self.repo.digest(entry, entry_tables=False) for entry in UNITS}
        with mock.patch.dict(build_cache.ENTRY_KEYED_TABLES, {
                table: dict(build_cache.ENTRY_KEYED_TABLES[table], recorded=value) for table, value in recorded.items()}):
            for table in TABLES:
                self.repo.change_row(table)
                for entry, value in stored.items():
                    self.assertEqual(self.repo.digest(entry, entry_tables='recorded'), value, (table, entry))

    def test_a_stage_that_reads_rows_keeps_the_tables_and_one_that_does_not_leaves_them(self):
        library = self.repo.stage('tools/actor_library.py')
        self.assertTrue(set(TABLES) <= set(library))
        arena = self.repo.stage('tools/prepare_arena.py')
        self.assertFalse(set(TABLES) & set(arena))
        self.repo.change_row(FACE)
        self.assertNotEqual(self.repo.stage('tools/actor_library.py')[FACE], library[FACE])
        self.assertEqual(self.repo.stage('tools/prepare_arena.py'), arena)

    def test_the_code_still_counts(self):
        # the head floor reader is in the fighter's reach (the bake calls it behind its test of the body key)
        before = self.repo.digest(FIGHTER_UNIT)
        old = "return int(entry['head_floor']) if entry else None"
        self.assertIn(old, READER)
        self.repo.write('tools/model_face_overrides.py',
                        READER.replace(old, "return max(40, int(entry['head_floor'])) if entry else None"))
        self.assertNotEqual(self.repo.digest(FIGHTER_UNIT), before)


class FailsClosed(unittest.TestCase):
    """Each change puts code into a unit's reach whose row reads the text cannot follow to the unit's inputs: the tables
    are back in that unit's key, so a changed row re-keys it."""

    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.tmp.cleanup()

    def rekeyed(self, files, entry=FIGHTER_UNIT, table=FACE):
        for rel, text in files.items():
            self.repo.write(rel, text)
        before, uncertain = self.repo.digest(entry)
        self.repo.change_row(table)
        return self.repo.digest(entry)[0] != before or uncertain

    def replaced(self, rel, old, new):
        text = FILES[rel]
        self.assertIn(old, text)
        return {rel: text.replace(old, new)}

    def test_the_unchanged_tree_leaves_the_tables_out(self):
        for entry in UNITS:
            for table in TABLES:
                self.assertFalse(self.rekeyed({}, entry, table), (entry, table))

    # Each case re-keys the tables whose rows the broken flow can reach: a model handed to the bake reaches the seam
    # baseline line (seam_stop), a body key the head floor; the face entries are read only by the carried consumers.

    def test_a_row_key_computed_outside_a_carried_consumer(self):
        files = self.replaced('tools/prepare_combat.py', "fit_skin=False)", "fit_skin=False, model=task['id'])")
        self.assertTrue(self.rekeyed(files, table=SEAM))
        files = self.replaced('tools/prepare_combat.py', "fit_skin=False)", "fit_skin=False, body_key=task['body'])")
        self.assertTrue(self.rekeyed(files, table=FLOOR))

    def test_a_worker_that_takes_the_row_key_from_its_task(self):
        files = self.replaced('tools/creature_library.py', "return bake_kf(data, palette, app)",
                              "return checked_bake(app['parts'], task[3]['mesh'])")
        self.assertTrue(self.rekeyed(files, CREATURE_UNIT))

    def test_a_carried_consumer_that_rebinds_its_appearance(self):
        files = self.replaced('tools/npc_library.py', "    data, appearance = task\n",
                              "    data, appearance = task\n    appearance = dict(appearance, id='fargoth')\n")
        self.assertTrue(self.rekeyed(files, NPC_UNIT))
        files = self.replaced('tools/npc_library.py', "    data, appearance = task\n",
                              "    data, appearance = task\n    appearance['id'] = 'fargoth'\n")
        self.assertTrue(self.rekeyed(files, NPC_UNIT))

    def test_a_carried_consumer_that_reads_another_row(self):
        files = self.replaced('tools/creature_library.py', "normpath(app['mesh'])", "normpath(app['base'])")
        self.assertTrue(self.rekeyed(files, CREATURE_UNIT))

    def test_the_reader_handed_on_as_a_value(self):
        files = self.replaced('tools/prepare_combat.py', "    common = (task['parts'],)\n",
                              "    from model_face_overrides import extra_faces\n    handlers = [extra_faces]\n"
                              "    common = (task['parts'], handlers)\n")
        self.assertTrue(self.rekeyed(files))

    def test_the_reader_module_used_as_a_value(self):
        files = self.replaced('tools/prepare_combat.py', "    common = (task['parts'],)\n",
                              "    import model_face_overrides\n    common = (task['parts'], model_face_overrides)\n")
        self.assertTrue(self.rekeyed(files))

    def test_a_table_read_whole(self):
        files = self.replaced('tools/prepare_combat.py', "    common = (task['parts'],)\n",
                              "    from model_face_overrides import load\n    common = (task['parts'], len(load()))\n")
        self.assertTrue(self.rekeyed(files))

    def test_every_name_of_the_reader_module(self):
        files = self.replaced('tools/prepare_combat.py', "def bake_fighter(task):\n",
                              "from model_face_overrides import *\n\n\ndef bake_fighter(task):\n")
        self.assertTrue(self.rekeyed(files))

    def test_the_reader_module_by_a_computed_name(self):
        files = self.replaced('tools/prepare_combat.py', "    common = (task['parts'],)\n",
                              "    import importlib\n    importlib.import_module('model_face_' + 'overrides')\n"
                              "    common = (task['parts'],)\n")
        self.assertTrue(self.rekeyed(files))

    def test_names_looked_up_at_run_time(self):
        files = self.replaced('tools/skeletal_actor.py', "    fit = bake_args.pop('fit_skin', False)\n",
                              "    fit = bake_args.pop('fit_skin', False)\n    globals()['bake'] = bake\n")
        self.assertTrue(self.rekeyed(files))

    def test_the_table_named(self):
        files = self.replaced('tools/prepare_combat.py', "    common = (task['parts'],)\n",
                              "    from pathlib import Path\n    Path('config/model-head-floors.json').read_text()\n"
                              "    common = (task['parts'],)\n")
        self.assertTrue(self.rekeyed(files, table=FLOOR))

    def test_the_table_named_only_in_a_message_is_no_read(self):
        files = self.replaced('tools/prepare_combat.py', "    common = (task['parts'],)\n",
                              "    if not task['parts']:\n"
                              "        raise ValueError('no parts; see config/model-face-overrides.json')\n"
                              "    common = (task['parts'],)\n")
        self.assertFalse(self.rekeyed(files))

    def test_a_reader_module_that_reads_a_table_on_import(self):
        files = {'tools/model_face_overrides.py': READER + '\n\nFLOORS = load_head_floors()\n'}
        self.assertTrue(self.rekeyed(files, table=FLOOR))

    def test_a_reader_module_that_looks_names_up(self):
        files = {'tools/model_face_overrides.py': READER + '\n\ndef named(name):\n    return getattr(load, name)\n'}
        self.assertTrue(self.rekeyed(files))

    def test_a_row_key_default_that_a_caller_leaves_out(self):
        # the fighter never hands the bake a body key: a default that names a row is a fixed row read
        files = self.replaced('tools/npc_geometry.py', "model=None, body_key=None, extra_faces=0",
                              "model=None, body_key='b_head|b_hair', extra_faces=0")
        self.assertTrue(self.rekeyed(files, table=FLOOR))

    def test_keywords_handed_on_with_a_row_key_set(self):
        files = self.replaced('tools/skeletal_actor.py', "    bake_args.setdefault('budget', budgets[0])\n",
                              "    bake_args.setdefault('budget', budgets[0])\n    bake_args.setdefault('model', 'x')\n")
        self.assertTrue(self.rekeyed(files, table=SEAM))
        files = self.replaced('tools/skeletal_actor.py', "    bake_args.setdefault('budget', budgets[0])\n",
                              "    bake_args.setdefault('budget', budgets[0])\n    bake_args.update(other)\n")
        self.assertTrue(self.rekeyed(files, table=SEAM))

    def test_a_local_dict_given_a_row_key(self):
        files = self.replaced('tools/creature_tables.py', "        bake_args.update(fit_skin=True)\n",
                              "        bake_args.update(fit_skin=True)\n        bake_args['model'] = task['mesh']\n")
        self.assertTrue(self.rekeyed(files, CREATURE_UNIT, SEAM))
        files = self.replaced('tools/creature_tables.py', "        bake_args.update(fit_skin=True)\n",
                              "        bake_args.update(fit_skin=True, model=task['mesh'])\n")
        self.assertTrue(self.rekeyed(files, CREATURE_UNIT, SEAM))
        files = self.replaced('tools/creature_tables.py', "        bake_args.update(fit_skin=True)\n",
                              "        bake_args.update(fit_skin=True)\n        more(bake_args)\n")
        self.assertTrue(self.rekeyed(files, CREATURE_UNIT, SEAM))

    def test_a_module_constant_given_a_row_key(self):
        files = self.replaced('tools/creature_tables.py', "DAGOTH_BAKE = {'face_limit': 1024}\n",
                              "DAGOTH_BAKE = {'face_limit': 1024, 'model': 'r/dagoth.nif'}\n")
        self.assertTrue(self.rekeyed(files, CREATURE_UNIT, SEAM))
        files = {'tools/creature_library.py': CREATURE.replace(
            "        from creature_tables import library_unit\n",
            "        import creature_tables\n        creature_tables.DAGOTH_BAKE['model'] = 'r/dagoth.nif'\n"
            "        from creature_tables import library_unit\n")}
        self.assertTrue(self.rekeyed(files, CREATURE_UNIT, SEAM))

    def test_positional_arguments_by_a_star_the_text_cannot_count(self):
        files = self.replaced('tools/prepare_combat.py', "    return skeletal_model(*common, fit_skin=False)\n",
                              "    from npc_geometry import bake\n    return bake(*task['args'])\n")
        self.assertTrue(self.rekeyed(files, table=SEAM))

    def test_a_lambda_that_takes_a_row_key(self):
        files = self.replaced('tools/prepare_combat.py', "    common = (task['parts'],)\n",
                              "    from npc_geometry import bake\n    run = lambda m: bake([], model=m)\n"
                              "    run(task['id'])\n    common = (task['parts'],)\n")
        self.assertTrue(self.rekeyed(files, table=SEAM))

    def test_the_pool_key_used_by_another_unit(self):
        files = self.replaced('tools/prepare_combat.py', "    common = (task['parts'],)\n",
                              "    from npc_lod import code_identity\n    common = (task['parts'], code_identity())\n")
        self.assertTrue(self.rekeyed(files))


class RepositoryRule(unittest.TestCase):
    """The rule on the repository's own code."""

    @classmethod
    def setUpClass(cls):
        cls.index = build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM)

    def test_the_rule_names_real_code(self):
        self.assertEqual(build_cache.ROW_TABLES, TABLES)
        self.assertTrue((ROOT / build_cache.ROW_TABLES_READER).is_file())
        for table in TABLES:
            self.assertTrue((ROOT / table).is_file(), table)
            rule = build_cache.ENTRY_KEYED_TABLES[table]
            self.assertTrue(rule['row_flow'])
            self.assertEqual(rule['recorded'], build_cache.ROW_RECORDED[table]['recorded'])
        for (path, unit), consumers in build_cache.ROW_CARRIED.items():
            self.assertIn(unit, self.index._module_symbols(path)['units'], path)
            for (consumer, function), shapes in consumers.items():
                self.assertIn(function, self.index._module_symbols(consumer)['units'], consumer)
                text = (ROOT / consumer).read_text(encoding='utf-8')
                for shape in shapes:
                    self.assertIn(shape, text, (consumer, shape))
        for (path, unit), users in build_cache.ROW_KEY_ONLY.items():
            self.assertIn(unit, self.index._module_symbols(path)['units'], path)
            for user in users:
                self.assertIn(user[1], self.index._module_symbols(user[0])['units'], user)
        hexadecimal = set('0123456789abcdef')
        for table, record in build_cache.ROW_RECORDED.items():
            self.assertTrue(len(record['recorded']) == 64 and set(record['recorded']) <= hexadecimal, table)
            for key, value in record['rows'].items():
                self.assertEqual(key, key.strip().lower(), key)        # as the readers look rows up
                self.assertTrue(len(value) == 64 and set(value) <= hexadecimal, key)

    def test_one_changed_row_rekeys_no_actor_unit(self):
        """Of the unit keys that counted the three tables whole, none moves when one of them changes: the NPC
        appearance, the resident and the creature model read their own rows, which their inputs carry; the others read
        none (their bakes pass no model or body key)."""
        entries = (('tools/creature_library.py', '_unit'), ('tools/npc_library.py', 'bake_standing'),
                   ('tools/prepare_area.py', 'build_resident'), ('tools/prepare_combat.py', 'bake_fighter'),
                   ('tools/prepare_guard_torches.py', '_convert_guard'),
                   ('tools/prepare_guard_torches.py', '_try_candidate'),
                   ('tools/prepare_player_view.py', 'bake_unit'), ('tools/player_inventory_pose.py', 'bake_body'))
        before = {entry: self.index.entry_digest(ROOT / entry[0], entry[1]) for entry in entries}
        for table in TABLES:
            saved = self.index.files[table]
            try:
                self.index.files[table] = 'f' * 64
                after = {entry: self.index.entry_digest(ROOT / entry[0], entry[1]) for entry in entries}
            finally:
                self.index.files[table] = saved
            for entry in entries:
                self.assertFalse(before[entry][2], entry)
                self.assertEqual(after[entry][0], before[entry][0], (table, entry))

    def test_whole_file_unit_keys_hold_only_the_tables_they_read(self):
        """A unit cache keyed on whole files counts a row-keyed table only when its reach reads a row it does not
        carry; the list of those that do can only shrink (before: the player's first-person parts and the town
        region)."""
        import reuse_all
        found = {}
        for opener in reuse_all.unit_cache_openers(ROOT):
            for script in opener['scripts'] or ():
                if isinstance(script, (list, tuple)):
                    continue
                rel = Path(script).resolve().relative_to(ROOT.resolve()).as_posix()
                _, data, uncertain = self.index.closure(Path(script))
                tables = {table for table in TABLES if table in data or uncertain}
                if tables:
                    found[rel] = tables
        self.assertEqual(found, WHOLE_FILE_ROW_READERS)

    def test_stages_count_the_tables_only_where_they_read_rows(self):
        """The stage keys that still count the three tables are the stages whose own reach bakes a named actor (the
        rows of every actor they bake); the list can only shrink (before: 18 stages)."""
        sys.path[:0] = [str(ROOT / 'tests')]
        try:
            from test_build_defaults import steps
        finally:
            sys.path.remove(str(ROOT / 'tests'))
        stage = build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT)
        stage._files = self.index.files
        found = set()
        for name, command in steps():
            script = build_cache.stage_script([str(p) for p in command])
            if script is None or not script.is_file():
                continue
            selected, _ = stage.selection(script)
            if set(TABLES) & set(selected):
                found.add(name)
        self.assertLessEqual(found, STAGES_READING_ROWS)
        self.assertEqual(found, STAGES_READING_ROWS)


class CarriedRows(unittest.TestCase):
    """build_cache.row_inputs and the unit inputs that carry it: a row is carried only when it differs from the row
    the keys last counted, so the units stored then keep their inputs while their rows are unchanged."""

    def setUp(self):
        import model_face_overrides
        model_face_overrides._cache.clear()      # the loaders keep each file by its path: none from another test
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'config').mkdir()
        for table in TABLES:
            shutil.copyfile(ROOT / table, self.root / table)
        self.recorded = {table: {key: pass_cache.input_digest(row)
                                 for key, row in build_cache.table_rows(table, ROOT).items()} for table in TABLES}

    def tearDown(self):
        import model_face_overrides
        model_face_overrides._cache.clear()
        self.tmp.cleanup()

    def rules(self):
        return mock.patch.dict(build_cache.ENTRY_KEYED_TABLES, {
            table: dict(build_cache.ENTRY_KEYED_TABLES[table], recorded_rows=self.recorded[table]) for table in TABLES})

    def edit(self, table, change):
        """TABLE of the copy changed by CHANGE(document), before any read of the copy."""
        document = json.loads((self.root / table).read_text(encoding='utf-8'))
        change(document)
        (self.root / table).write_text(json.dumps(document, indent=2) + '\n', encoding='utf-8')

    def test_unchanged_rows_carry_nothing(self):
        appearances = [{'id': key.split(':', 1)[1], 'parts': []}
                       for key in self.recorded[FACE] if key.startswith('npc:')] + [{'id': 'no such npc', 'parts': []}]
        with self.rules():
            for appearance in appearances:
                self.assertEqual(build_cache.row_inputs(build_cache.npc_row_keys(appearance), self.root), {})
            for key in self.recorded[SEAM]:
                if key.startswith('creature:'):
                    self.assertEqual(build_cache.row_inputs(build_cache.creature_row_keys(key[9:]), self.root), {})

    def test_a_changed_row_is_carried_by_its_own_model_only(self):
        rows = build_cache.table_rows(FACE, ROOT)
        npc = sorted(key for key in rows if key.startswith('npc:'))[0]
        other = sorted(key for key in rows if key.startswith('npc:'))[-1]
        self.assertNotEqual(npc, other)

        def bump(document):
            for entry in document['entries']:
                if 'npc:' + entry['model'].strip().lower() == npc:
                    entry['reason'] = entry['reason'] + ' (changed)'
        self.edit(FACE, bump)
        with self.rules():
            got = build_cache.row_inputs(build_cache.npc_row_keys({'id': npc[4:], 'parts': []}), self.root)
            self.assertEqual(list(got), ['table_rows'])
            self.assertEqual(list(got['table_rows']), [FACE])
            self.assertEqual(list(got['table_rows'][FACE]), [npc])
            self.assertIn('(changed)', got['table_rows'][FACE][npc]['reason'])
            self.assertEqual(build_cache.row_inputs(build_cache.npc_row_keys({'id': other[4:], 'parts': []}),
                                                    self.root), {})

    def test_a_row_taken_out_or_added_is_a_change(self):
        floors = build_cache.table_rows(FLOOR, ROOT)
        body = sorted(floors)[0]
        head, _, hair = body.partition('|')
        appearance = {'id': 'someone', 'parts': [{'slot': 0, 'id': head}, {'slot': 1, 'id': hair}]}
        self.assertEqual(build_cache.npc_row_keys(appearance)[-1], (FLOOR, body))

        def take_out(document):
            document['entries'] = [e for e in document['entries'] if e['body'].strip().lower() != body]
        self.edit(FLOOR, take_out)
        with self.rules():
            self.assertEqual(build_cache.row_inputs(build_cache.npc_row_keys(appearance), self.root),
                             {'table_rows': {FLOOR: {body: None}}})
            newcomer = {'id': 'someone', 'parts': [{'slot': 0, 'id': 'b_no_head'}]}
            self.assertEqual(build_cache.row_inputs(build_cache.npc_row_keys(newcomer), self.root), {})

    def test_parts_that_are_not_part_records_name_no_head_floor(self):
        """The key is worked out before the bake: an appearance whose parts are not part records (the bake's own
        body_key call fails on it) gives its id rows and no head floor row, never an error of its own."""
        self.assertEqual(build_cache.npc_row_keys({'id': 'Anna', 'parts': ['x']}),
                         [(FACE, 'npc:anna'), (SEAM, 'npc:anna')])
        self.assertEqual(build_cache.npc_row_keys({'id': 'Anna', 'parts': None}),
                         [(FACE, 'npc:anna'), (SEAM, 'npc:anna')])
        self.assertEqual(build_cache.npc_row_keys(None), [])

    def test_the_unit_inputs_carry_the_rows(self):
        import actor_units
        import creature_whole
        npc = sorted(key for key in build_cache.table_rows(FACE, ROOT) if key.startswith('npc:'))[0]
        creature = sorted(key for key in build_cache.table_rows(FACE, ROOT) if key.startswith('creature:'))[0]
        appearance = {'id': npc[4:], 'parts': []}
        task = ('kf', 'data', 'palette', {'mesh': creature[9:], 'id': 'a creature'}, False, 1.0)
        with mock.patch('seam_methods.unit_inputs', lambda *a: {}), \
                mock.patch.object(actor_units, 'profile_inputs', lambda mesh: {}):
            with self.rules():
                self.assertNotIn('table_rows', actor_units.npc_inputs(appearance, 'key', 'idle', 'p' * 64))
                self.assertNotIn('table_rows', actor_units.creature_inputs(task, 'p' * 64))
            with mock.patch.dict(build_cache.ENTRY_KEYED_TABLES, {
                    table: dict(build_cache.ENTRY_KEYED_TABLES[table], recorded_rows={}) for table in TABLES}):
                self.assertIn(npc, actor_units.npc_inputs(appearance, 'key', 'idle', 'p' * 64)['table_rows'][FACE])
                self.assertIn(creature, actor_units.creature_inputs(task, 'p' * 64)['table_rows'][FACE])
                whole = (creature_whole.METHOD,) + task[1:]
                self.assertNotIn('table_rows', actor_units.creature_inputs(whole, 'p' * 64))

    def test_the_resident_inputs_carry_the_rows(self):
        import prepare_area
        npc = sorted(key for key in build_cache.table_rows(FACE, ROOT) if key.startswith('npc:'))[0]
        program = self.root / 'ffmpeg'
        program.write_bytes(b'tool')
        task = ('data', b'palette', {'id': npc[4:], 'parts': []}, {'greeting': None}, str(program))
        with mock.patch('seam_methods.unit_inputs', lambda *a: {}), \
                mock.patch.object(prepare_area, 'resident_reads', lambda data, appearance: ([], [])), \
                mock.patch('layer_view.identity', lambda data, records, assets, base=None: base):
            with self.rules():
                _, inputs = prepare_area.resident_unit(task, opened=(object(), 'game'), digests={})
                self.assertNotIn('table_rows', inputs)
            with mock.patch.dict(build_cache.ENTRY_KEYED_TABLES, {
                    table: dict(build_cache.ENTRY_KEYED_TABLES[table], recorded_rows={}) for table in TABLES}):
                _, inputs = prepare_area.resident_unit(task, opened=(object(), 'game'), digests={})
                self.assertIn(npc, inputs['table_rows'][FACE])

    def test_the_recorded_rows_are_the_rows_now(self):
        """The tables are as the v0.0.72-dev7 keys counted them: no unit carries a row yet, so every stored unit is
        found (a row changed later is carried by its own units)."""
        for table in TABLES:
            self.assertEqual(self.recorded[table], build_cache.ROW_RECORDED[table]['rows'], table)
            self.assertEqual(build_cache.sha256_file(ROOT / table), build_cache.ROW_RECORDED[table]['recorded'], table)


# The whole-file unit keys that still count a row-keyed table, each because its reach reads rows its inputs do not
# carry: the town region cache keys all of tools/import_town.py, whose reach runs the resident bake. Shrinks, never
# grows.
WHOLE_FILE_ROW_READERS = {'tools/import_town.py': set(TABLES)}
# The stages whose keys still count the three tables, each because its own reach bakes named actors (the intro's cast,
# the residents of the area, room and town stages, the actor library's NPCs and creatures; the engine and image stages
# reach the whole builder). Shrinks, never grows.
STAGES_READING_ROWS = frozenset({
    'intro', 'area', 'balmora-interiors', 'engine', 'actor-library', 'chim-town-balmora', 'chim-town-seyda',
    'chim-town-vivec_city', 'chim-rooms-vivec_city', 'chim-room-batches', 'image'})


if __name__ == '__main__':
    unittest.main()
