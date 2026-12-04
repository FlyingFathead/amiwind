# SPDX-License-Identifier: GPL-3.0-only
"""The rooms' fine dressing (WORLD-OBJECT-PARITY-SWEEP-72, PRISON-SHIP-DRESSING-LEFT-OUT-69; tools/chim/room_dressing.py).

The interior converter leaves a room's small decorations out ('fine dressing deferred': bones, skulls, ropes, hooks,
hanging baskets). The CHIM rooms stage carries them back by a method: deferred (none, the method up to v0.0.72-dev1),
carried (all) and budget (the default: per room the cheapest first, within the room's own headroom at its Fast RAM
class, measured by the room heap gate's own figures). Checked here on fixtures: the method and its option, the room
input taking a room's dressing (a decoration of a room with headroom is carried: fails on the code before), the order
of carrying, that the budget never moves a room past its class, the three methods, the records the stage writes
(the same bytes as a room stored with its dressing in one go), the stage's and the image's class checks and the
census's reason classes per method."""
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

from chim import heap as H  # noqa: E402
from chim import room_dressing as D  # noqa: E402
import room_dressing_env as E  # noqa: E402

MIB = 1 << 20
SIZES = {'entity': 412, 'hunk': 16}
# what a room is given (chim.heap.room_zone_limits' keys): a 7 MiB zone at 16 MB, 17 MiB at the 32 MB minimum
LIMITS = {'zone_bytes': 7 * MIB, 'hunk_rest_bytes': 0, 'zone_room_bytes': 7 * MIB - 32768, 'buffer_bytes': 32768,
          'zone_32mb_zone_bytes': 7 * MIB, 'bank_bytes': 7 * MIB, 'room_bank_bytes': 3 * MIB,
          'hunk_rest_32mb_bytes': 0, 'min_fast_room_bytes': 17 * MIB, 'block_bytes_min_fast': 7 * MIB}


PLACEMENTS = 10


def blocks(model_bytes, others=()):
    """A measured room (chim.heap.room_blocks' form): a model of MODEL_BYTES (and OTHERS) with its texture, a record of
    PLACEMENTS placements (its request as the gate counts it) and the store index."""
    models = [(1, model_bytes, [1])] + list(others)
    return {'record': D.record_request(4096, PLACEMENTS, len(models), SIZES), 'record_file_bytes': 4096,
            'models': models, 'textures': {1: 21000}, 'index': 8192, 'buffer': 32768,
            'prefetch_table': H.ROOM_PREFETCH_TABLE}


def room_with_free(free, cls=D.SIXTEEN):
    """A measured room with about FREE bytes over the dressing reserve at its class: (report, blocks, placements). A
    32 MB room holds two more models of 5 MiB (more than the 16 MB zone, each within one block)."""
    others = [(2, 5 * MIB, []), (3, 5 * MIB, [])] if cls == D.THIRTY_TWO else []
    probe = H.room_heap(blocks(0, others), LIMITS, False)
    if cls == D.SIXTEEN:
        room = LIMITS['zone_room_bytes'] - probe['need_16mb_bytes']
    else:
        room = LIMITS['min_fast_room_bytes'] - probe['need_bytes']
    base = blocks(room - D.ROOM_MAP_RESERVE - free, others)
    return H.room_heap(base, LIMITS, False), base, PLACEMENTS


MODEL_IDS = {'skull': 101, 'rope': 102, 'bones': 103, 'bone': 104, 'a': 105, 'b': 106}


def item(key, model_bytes, placements, first=None):
    """A dressing variant as chim.room_dressing.costs makes it: its own store model of MODEL_BYTES, PLACEMENTS."""
    first = first or 1000 * MODEL_IDS[key]
    return {'key': key, 'model': MODEL_IDS[key], 'bytes': model_bytes, 'textures': {}, 'placements': placements,
            'refs': list(range(first, first + placements))}


ITEMS = [item('skull', 60000, 1), item('rope', 10000, 2), item('bones', 20000, 5)]


class MethodTests(unittest.TestCase):
    def setUp(self):
        self.saved = os.environ.pop(E.FINE_DRESSING_VARIABLE, None)

    def tearDown(self):
        os.environ.pop(E.FINE_DRESSING_VARIABLE, None)
        if self.saved is not None:
            os.environ[E.FINE_DRESSING_VARIABLE] = self.saved

    def test_the_shipped_method_is_the_budget(self):
        config = json.loads((ROOT / 'config/room-fine-dressing.json').read_text(encoding='utf-8'))
        self.assertEqual(config['method'], 'budget')
        self.assertEqual(E.room_fine_dressing(), 'budget')
        # its own file: config/chim-rooms.json is read by stages outside the rooms (the actor contact check and the
        # outdoor chain behind it), so the method is not there, and its file is named only by the setting's module
        self.assertNotIn('fine_dressing', (ROOT / 'config/chim-rooms.json').read_text(encoding='utf-8'))
        named = [p.relative_to(ROOT).as_posix() for p in (ROOT / 'tools').rglob('*.py')
                 if 'room-fine-dressing.json' in p.read_text(encoding='utf-8', errors='replace')]
        self.assertEqual(sorted(named), ['tools/build_parser.py', 'tools/room_dressing_env.py'])

    def test_the_builder_option_overrides_it_and_refuses_others(self):
        self.assertEqual(E.export_room_fine_dressing('deferred'), 'deferred')
        self.assertEqual(os.environ[E.FINE_DRESSING_VARIABLE], 'deferred')
        self.assertEqual(E.export_room_fine_dressing('carried'), 'carried')
        with self.assertRaises(ValueError):
            E.export_room_fine_dressing('some')
        self.assertEqual(E.export_room_fine_dressing(None), 'budget')
        os.environ[E.FINE_DRESSING_VARIABLE] = 'all'
        with self.assertRaises(ValueError):
            E.room_fine_dressing()

    def test_the_option_is_recorded_and_read_by_the_rooms_stage_alone(self):
        parser = (ROOT / 'tools/build_parser.py').read_text(encoding='utf-8')
        self.assertIn("'--room-fine-dressing', choices=('deferred', 'carried', 'budget'), default=None", parser)
        self.assertIn('export_room_fine_dressing(getattr(args, "room_fine_dressing", None))',
                      (ROOT / 'tools/build.py').read_text(encoding='utf-8'))
        changes = json.loads((ROOT / 'config/option-changes.json').read_text(encoding='utf-8'))
        self.assertIsNone(changes['current']['options']['room_fine_dressing'])
        self.assertIn('room_fine_dressing', {c['option'] for c in changes['changes']})
        # the rule itself stays in the interior converter, which every room stage reaches: unchanged there
        interior = (ROOT / 'src/mwad/interior.py').read_text(encoding='utf-8')
        self.assertIn("return 'fine dressing deferred'", interior)
        self.assertNotIn('AMIWIND_ROOM_FINE_DRESSING', interior)
        import re
        call = re.compile(r'\broom_fine_dressing\(\)')
        users = [p.relative_to(ROOT).as_posix() for p in (ROOT / 'tools').rglob('*.py')
                 if call.search(p.read_text(encoding='utf-8', errors='replace'))]
        # the CHIM rooms stage and, since PRISON-SHIP-DRESSING-LEFT-OUT-69, the interior stage's classic room map (the
        # prison ship's hold, tools/room_map_dressing.py): no other stage reads the method
        self.assertEqual(sorted(users), ['tools/chim/interior.py', 'tools/prepare_interior.py',
                                         'tools/room_dressing_env.py', 'tools/room_map_dressing.py'])


class RoomInputTests(unittest.TestCase):
    """A decoration of a room joins the room's input (chim.interior.room_input's merge): on the code before, the room
    stages' rule left it out of every room."""

    def setUp(self):
        self.saved = os.environ.pop(E.FINE_DRESSING_VARIABLE, None)

    def tearDown(self):
        if self.saved is not None:
            os.environ[E.FINE_DRESSING_VARIABLE] = self.saved

    def index(self):
        model = {'source': 'meshes/i/in_wall.nif', 'materials': [{'texture_index': 1}, {'texture_index': None}],
                 'textures': [0, 1], 'offset': 1024, 'triangles': 12}
        return {'cell': 'Falas Ancestral Tomb', 'models': [model, dict(model, source='meshes/i/in_door.nif')],
                'textures': [{'sha256': 'a'}, {'sha256': 'b'}, {'sha256': 'c'}],
                'references': [{'number': 1, 'model_index': 0, 'bounds': [[0, 0, 0], [1, 1, 1]]},
                               {'number': 2, 'model_index': 1, 'bounds': [[0, 0, 0], [2, 2, 2]]}],
                'groups': {'room': {'references': [1, 2], 'visual_profiles': {}}}}

    def part(self):
        bone = {'source': 'meshes/f/furn_bone_01.nif', 'materials': [{'texture_index': 0}], 'textures': [0],
                'offset': 512, 'triangles': 96}
        return {'archive': '/run/chim-interiors/work/fine-dressing/source/scenery.mwpak', 'models': [bone],
                'textures': [{'sha256': 'bone'}], 'profiles': {},
                'references': [{'number': 335390, 'model_index': 0, 'bounds': [[5, 5, 0], [6, 6, 1]],
                                'scene_groups': ['ri306894df9c']}]}

    def test_a_decoration_of_a_room_with_headroom_is_carried(self):
        from chim.interior import room_selection
        index, numbers = D.merge(self.index(), self.part())
        self.assertEqual(numbers, [335390])
        every, selected, _ = room_selection('ri306894df9c', index['references'], {1, 2} | set(numbers))
        self.assertIn(335390, [r['number'] for r in selected])
        bone = index['models'][index['references'][-1]['model_index']]
        self.assertEqual(bone['source'], 'meshes/f/furn_bone_01.nif')
        # its own archive, its texture after the room's three
        self.assertEqual(bone['_archive'], self.part()['archive'])
        self.assertEqual((bone['materials'][0]['texture_index'], bone['textures']), (3, [3]))
        self.assertEqual(index['textures'][3], {'sha256': 'bone'})
        # and with its room's headroom, the shipped method (the budget) carries it
        method = E.room_fine_dressing()
        self.assertEqual(method, 'budget')
        report, base, placements = room_with_free(100000)
        chosen, _rows, _status = D.choose(method, {'ri306894df9c': [item('bone', 4000, 1, 335390)]},
                                          {'ri306894df9c': (report, base, placements)}, SIZES, 0, walk=False,
                                          limits=LIMITS)
        self.assertEqual(chosen, {'ri306894df9c': ['bone']})

    def test_the_rooms_own_models_and_references_keep_their_indices(self):
        before = self.index()
        index, _ = D.merge(before, self.part())
        self.assertEqual(index['models'][:2], before['models'])
        self.assertEqual(index['references'][:2], before['references'])
        self.assertEqual(index['textures'][:3], before['textures'])
        self.assertEqual(index['groups']['room'], before['groups']['room'])
        self.assertEqual(index['groups'][D.RULE]['references'], [335390])

    def test_the_candidates_are_the_room_stages_own_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / 'ri306894df9c'
            work.mkdir()
            (work / 'conversion.json').write_text(json.dumps({'cell': 'Falas Ancestral Tomb', 'omitted': [
                {'reference': 335390, 'id': 'furn_bone_01', 'reason': D.RULE},
                {'reference': 335389, 'id': 'furn_bone_skull_01', 'reason': D.RULE},
                {'reference': 7, 'id': 'NorthMarker', 'reason': 'editor marker'}]}))
            self.assertEqual(D.candidates(work), [335389, 335390])
            self.assertEqual(D.candidates(Path(tmp) / 'none'), [])
            report = D.deferred_report([work])
        self.assertEqual((report['method'], report['candidates'], report['carried'], report['left_out']),
                         ('deferred', 2, 0, 2))

    def test_the_rooms_recentring_moves_its_dressing(self):
        exported = [{'number': 1, 'position': [10.0, 20.0, 30.0]}]
        cell = {1: {'number': 1, 'position': [1010.0, 2020.0, 30.0]}}
        self.assertEqual(D.recentring(exported, cell), [1000.0, 2000.0, 0.0])
        self.assertIsNone(D.recentring(exported, {}))


class SelectionTests(unittest.TestCase):
    def test_cheapest_a_placement_first(self):
        ordered = D.order(ITEMS, {}, SIZES)
        self.assertEqual([i['key'] for i in ordered], ['bones', 'rope', 'skull'])
        # a texture the room lists already costs nothing; one it does not, its block
        textured = [dict(item('a', 1000, 1), textures={1: 21000}), dict(item('b', 1000, 1), textures={9: 21000})]
        self.assertEqual([i['key'] for i in D.order(textured, {1: 21000}, SIZES)], ['a', 'b'])

    def assertKeeps(self, report, cls, before):
        self.assertTrue(D.keeps_class(report, cls, before, D.ROOM_MAP_RESERVE, walked=False), report)

    def test_the_budget_never_moves_a_room_past_its_class(self):
        for cls in (D.SIXTEEN, D.THIRTY_TWO):
            before, base, placements = room_with_free(30000, cls)
            self.assertEqual(D.class_of(before), cls)
            chosen, after = D.select(base, placements, D.order(ITEMS, base['textures'], SIZES), LIMITS, cls, before, 0,
                                     SIZES, walk=False)
            self.assertEqual([i['key'] for i in chosen], ['bones'], cls)
            self.assertEqual(D.class_of(after), cls)
            self.assertKeeps(after, cls, before)
            # every item passed over would have moved it past its class (or into the reserve)
            for other in ITEMS:
                if other not in chosen:
                    trial = H.room_heap(D.extend(base, placements, chosen + [other], 0, SIZES), LIMITS, False)
                    self.assertFalse(D.keeps_class(trial, cls, before, D.ROOM_MAP_RESERVE, walked=False), other)

    def test_the_store_index_growth_counts_against_the_budget(self):
        # 8,000 bytes more index: the bones (about 23 KB) no longer fit the 30,000, the rope (about 11 KB) does
        before, base, placements = room_with_free(30000)
        chosen, _ = D.select(base, placements, D.order(ITEMS, base['textures'], SIZES), LIMITS, D.SIXTEEN, before,
                             8000, SIZES, walk=False)
        self.assertEqual([i['key'] for i in chosen], ['rope'])
        chosen, _ = D.select(base, placements, D.order(ITEMS, base['textures'], SIZES), LIMITS, D.SIXTEEN, before,
                             30000, SIZES, walk=False)
        self.assertEqual(chosen, [])

    def test_the_blocks_grow_as_the_record_does(self):
        before, base, placements = room_with_free(30000)
        grown = D.extend(base, placements, [ITEMS[2], dict(ITEMS[2], key='bones2', placements=1)], 100, SIZES)
        from chim import placed as P
        self.assertEqual(grown['record_file_bytes'], base['record_file_bytes'] + 6 * P.PLACEMENT.size + 4)
        self.assertEqual(grown['record'], D.record_request(grown['record_file_bytes'], placements + 6, 2, SIZES))
        self.assertEqual(len(grown['models']), 2)            # the same store model once
        self.assertEqual(grown['index'], base['index'] + 100)

    def test_the_record_request_is_the_gates(self):
        """record_request and extend against chim.heap.room_blocks on records written by the stage's own writer."""
        from chim import placed as P
        from chim.interior import room_record
        from chim.room_records import read_room_record
        rec = b'\0' * P.PLACEMENT.size

        def gate(tmp, models, n):
            path = Path(tmp) / 'chimi' / 'rooms' / 'r.crm'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(room_record(((0, 0, 0), (1, 1, 1)), models, [rec] * n))
            room = dict(read_room_record(path.read_bytes()), store='chimi', room='r')
            with mock.patch('chim.interior.store_model_images', return_value={m: b'x' for m in models}), \
                    mock.patch('chim.format.read_brush_image', return_value=[b''] * 15), \
                    mock.patch('chim.format.read_texture_refs', return_value=[]), \
                    mock.patch('chim.heap.image_bytes', return_value=1000):
                return H.room_blocks(tmp, room, SIZES, (None, [], [], {}), buffer_bytes=32768), path.stat().st_size
        with tempfile.TemporaryDirectory() as tmp:
            base, size = gate(tmp, [], 2)
            self.assertEqual(base['record'], D.record_request(size, 2, 0, SIZES))
            grown = D.extend(base, 2, [item('bone', 1000, 3)], 0, SIZES)
            real, size = gate(tmp, [item('bone', 1000, 3)['model']], 5)
        self.assertEqual((grown['record_file_bytes'], grown['record']), (real['record_file_bytes'], real['record']))
        self.assertEqual(grown['record_file_bytes'], size)


class MethodChoiceTests(unittest.TestCase):
    """The three methods on one store: a dressed room with 30,000 bytes over its reserve and a room without dressing."""

    def measured(self, plain_free=MIB):
        """The dressed room, and a room without dressing with about PLAIN_FREE bytes free at its class past one zone
        step (what the store index may grow by for it)."""
        return {'dressed': room_with_free(30000),
                'plain': room_with_free(plain_free + D.ZONE_STEP - D.ROOM_MAP_RESERVE)}

    def test_three_methods(self):
        items = {'dressed': ITEMS}
        carried, _, _ = D.choose('carried', items, self.measured(), SIZES, 0, walk=False, limits=LIMITS)
        self.assertEqual(sorted(carried['dressed']), ['bones', 'rope', 'skull'])
        budget, rows, status = D.choose('budget', items, self.measured(), SIZES, 0, walk=False, limits=LIMITS)
        self.assertEqual(budget, {'dressed': ['bones']})
        self.assertEqual(rows['dressed']['class'], D.SIXTEEN)
        self.assertTrue(status.startswith('budget'))
        deferred, _, _ = D.choose('deferred', items, self.measured(), SIZES, 0, walk=False, limits=LIMITS)
        self.assertEqual(deferred, {})

    def test_the_budget_carries_nothing_unmeasured(self):
        chosen, _, status = D.choose('budget', {'dressed': ITEMS}, {}, None, 0)
        self.assertEqual(chosen, {})
        self.assertIn('not measured', status)

    def test_a_room_without_dressing_keeps_its_class_too(self):
        # the store index every room loads grows by 4,000 bytes: a room with less free (past one zone step) stops it
        chosen, _, status = D.choose('budget', {'dressed': ITEMS}, self.measured(plain_free=3000), SIZES, 4000,
                                     walk=False, limits=LIMITS)
        self.assertEqual(chosen, {})
        self.assertIn('plain', status)


class StoreTests(unittest.TestCase):
    """The records the stage writes: a room stored without its dressing and then given it (split, store_dressing) is
    the room stored with its dressing in one go (chim.interior.Store.add_room)."""

    def room(self):
        variants = {('wall',): {'name': 'wall', 'lo': (-8.0, -8.0, 0.0), 'hi': (8.0, 8.0, 64.0)},
                    ('bone',): {'name': 'bone', 'lo': (-2.0, -2.0, 0.0), 'hi': (2.0, 2.0, 1.0)},
                    ('rope',): {'name': 'rope', 'lo': (-1.0, -1.0, -20.0), 'hi': (1.0, 1.0, 0.0)}}
        placements = [{'ref': 1, 'variant': ('wall',), 'origin': (0.0, 0.0, 0.0), 'yaw': 90.0},
                      {'ref': 2, 'variant': ('wall',), 'origin': (32.0, 0.0, 0.0), 'yaw': 0.0},
                      {'ref': 335390, 'variant': ('bone',), 'origin': (4.0, 5.0, 0.0), 'angles': (10.0, 30.0, 5.0)},
                      {'ref': 335391, 'variant': ('bone',), 'origin': (6.0, 5.0, 0.0), 'angles': (0.0, 80.0, 0.0)},
                      {'ref': 335392, 'variant': ('rope',), 'origin': (9.0, 9.0, 40.0), 'yaw': 0.0}]
        return {'room': 'ri306894df9c', 'cell': 'Falas Ancestral Tomb', 'bounds': ((-64, -64, -64), (64, 64, 64)),
                'spec': {'placements': placements, 'variants': variants, 'textures': {}},
                'levels': {1: 40, 2: 41, 335390: 50, 335391: 51, 335392: 52}, 'tints': {335392: 3},
                'fallbacks': [], 'fine_dressing': [335390, 335391, 335392]}

    def store(self):
        from chim.interior import Store
        store = Store()

        def model_id(variant, textures):
            for i, (name, _, _) in enumerate(store.model_records):
                if name == variant['name']:
                    return i
            store.model_records.append((variant['name'], variant['name'].encode(), None))
            store.current_bytes += 1
            return len(store.model_records) - 1
        store.model_id = model_id
        return store

    def test_split_keeps_what_storing_the_dressing_needs(self):
        room, part = D.split(self.room())
        self.assertEqual([p['ref'] for p in room['spec']['placements']], [1, 2])
        self.assertEqual([p['ref'] for p in part['placements']], [335390, 335391, 335392])
        self.assertEqual(sorted(part['variants']), [('bone',), ('rope',)])
        self.assertEqual((part['levels'][335390], part['tints'][335392], part['numbers']), (50, 3, [335390, 335391,
                                                                                                   335392]))
        self.assertEqual(D.split(dict(self.room(), fine_dressing=[]))[1], None)

    def test_the_dressed_record_is_the_room_stored_with_it(self):
        from chim.interior import STORE
        whole, _ = self.store().add_room(dict(self.room(), fine_dressing=None))
        room, part = D.split(self.room())
        store = self.store()
        data, row = store.add_room(room)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / STORE / 'rooms' / 'ri306894df9c.crm'
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
            rows = {'ri306894df9c': row}
            added = D.store_dressing(store, tmp, 'ri306894df9c', part, [('bone',), ('rope',)], rows)
            self.assertEqual(path.read_bytes(), whole)
        self.assertEqual(added, [1, 2])
        self.assertEqual((rows['ri306894df9c']['placements'], rows['ri306894df9c']['models']), (5, 3))
        # a part of the dressing: only the chosen variants' placements
        store = self.store()
        data, row = store.add_room(room)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / STORE / 'rooms' / 'ri306894df9c.crm'
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
            D.store_dressing(store, tmp, 'ri306894df9c', part, [('rope',)], {})
            from chim.room_records import read_room_record
            back = read_room_record(path.read_bytes())
        self.assertEqual([p['ref'] for p in back['placements']], [1, 2, 335392])


class CheckTests(unittest.TestCase):
    def write(self, tmp, report):
        from chim.interior import Store
        Store().write(tmp)                                        # an empty store's index (verify reads its rows)
        D.write_report(tmp, dict({'format': D.FORMAT, 'records': {}}, **report))

    def test_the_stage_stops_a_budget_that_moved_a_room(self):
        heap = {'rooms': {'a': {'fits_zone': False, 'ok': True}, 'b': {'fits_zone': True, 'ok': True}}}
        report = {'method': 'budget', 'classes_before': {'a': D.SIXTEEN, 'b': D.SIXTEEN},
                  'records': {'a': {'carried': [1], 'candidates': [1]}}}
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, report)
            with self.assertRaises(ValueError):
                D.verify(tmp, heap)
            self.write(tmp, dict(report, method='carried'))
            self.assertEqual(D.verify(tmp, heap), ['a'])
            back = json.loads((Path(tmp) / D.REPORT).read_text())
            self.assertEqual(back['records']['a']['class_after'], D.THIRTY_TWO)
            self.write(tmp, report)
            heap['rooms']['a']['fits_zone'] = True
            self.assertEqual(D.verify(tmp, heap), [])

    def test_the_images_gate_checks_every_room(self):
        zone = 7 * MIB
        rooms = {'a': {'room': 'a', 'fits_zone': True, 'ok': True, 'need_16mb_bytes': zone - 50000,
                       'zone_room_bytes': zone},
                 'b': {'room': 'b', 'fits_zone': False, 'ok': True, 'need_16mb_bytes': zone + 10,
                       'zone_room_bytes': zone}}
        report = {'method': 'budget', 'classes_before': {'a': D.SIXTEEN, 'b': D.SIXTEEN},
                  'records': {'a': {'carried': [1]}}, 'index_request_bytes': 300000, 'index_growth_bytes': 4000}
        with tempfile.TemporaryDirectory() as tmp:
            D.write_report(tmp, report)
            with self.assertRaises(ValueError) as e:
                D.image_check(tmp, {'rooms': rooms})
            self.assertIn('b (16 MB -> 32 MB by the store index rows', str(e.exception))
            rooms['b']['need_16mb_bytes'] = zone + 10 * MIB             # a 32 MB room without the dressing too
            self.assertEqual(D.image_check(tmp, {'rooms': rooms}), ['a', 'b'])
            rooms['a']['fits_zone'] = False
            with self.assertRaises(ValueError):
                D.image_check(tmp, {'rooms': rooms})
            D.write_report(tmp, dict(report, method='carried'))
            self.assertEqual(D.image_check(tmp, {'rooms': rooms}), [])
        self.assertEqual(D.index_block_growth(report), H.room_block(300000) - H.room_block(296000))

    def test_the_stage_and_the_image_run_the_checks(self):
        interior = (ROOT / 'tools/chim/interior.py').read_text(encoding='utf-8')
        main = interior[interior.index('def main('):]
        self.assertLess(main.index('early_room_heap(args.out, args.sdk, args.jobs)'), main.index('verify(args.out, heap)'))
        image = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        self.assertLess(image.index("report_path=out/'chim-room-heap.json'"),
                        image.index('image_check(args.chim_interiors, room_heap)'))


class CensusTests(unittest.TestCase):
    """tools/world_parity.py: the fine dressing's reason class by the method and the room's class."""

    def test_the_reason_class_per_method(self):
        import world_parity as wp
        from room_item_census import stable_of_merged
        report = {'method': 'budget', 'candidates': 3, 'carried': 1, 'left_out': 2, 'status': 'budget',
                  'records': {'r16': {'class': D.SIXTEEN, 'candidates': [11, 12], 'carried': [11], 'left_out': [12],
                                      'class_after': D.SIXTEEN},
                              'r32': {'class': D.THIRTY_TWO, 'candidates': [21], 'carried': [], 'left_out': [21]},
                              'r32t1': {'class': D.THIRTY_TWO, 'candidates': [21], 'carried': [], 'left_out': [21]}}}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'chim-interiors').mkdir()
            (Path(tmp) / wp.DRESSING_REPORT).write_text(json.dumps(report))
            dressing = wp.fine_dressing(tmp)
            self.assertIsNone(wp.fine_dressing(Path(tmp) / 'none'))
        self.assertEqual(dressing['summary']['by_class'], {
            D.SIXTEEN: {'rooms': 1, 'candidates': 2, 'carried': 1, 'left out': 1, 'class moved': 0},
            D.THIRTY_TWO: {'rooms': 1, 'candidates': 1, 'carried': 0, 'left out': 1, 'class moved': 0}})
        run = {'dressing': dressing}
        self.assertEqual(wp.dressing_reason({'reference': stable_of_merged(12)}, run),
                         "interior fine dressing: left out by its room's budget (a 16 MB room)")
        self.assertEqual(wp.dressing_reason({'reference': stable_of_merged(21)}, run),
                         "interior fine dressing: left out by its room's budget (a 32 MB room)")
        self.assertIsNone(wp.dressing_reason({'reference': stable_of_merged(99)}, run))
        run['dressing'] = dict(dressing, method='deferred')
        self.assertEqual(wp.dressing_reason({'reference': stable_of_merged(12)}, run),
                         'interior fine dressing: left out (method deferred)')
        t = wp.tally(['Morrowind.esm'], [], dressing=dressing['summary'])
        page = wp.markdown(t)
        self.assertIn("## The rooms' fine dressing", page)
        self.assertIn('| 16 MB | 1 | 2 | 1 | 1 | 0 |', page)
        self.assertTrue(any('method budget: 1 of 3 carried' in line for line in wp.lines(t)))


if __name__ == '__main__':
    unittest.main()
