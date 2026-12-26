# SPDX-License-Identifier: GPL-3.0-only
"""dbg tp id <record id> [N] [god|vanish|photo|use] (DBG-TP-TARGET-SCRIPT-73): the id table id1/tp-ids.lut
(tools/tp_places_lut.py id_table, AWTI 1, the format in engine/aga/src/aw_listbox.h) on a synthetic base game with its
two expansions merged, and the command's wiring.

The table: every placed reference of a person, creature, container, door, activator, light, item or levelled spawn
point of the places the image holds (its rooms in the room's units, its outdoor cells in global units), by record id;
statics, deleted records and deleted references left out, a place the image does not hold counted, never listed; the
reference's stable id (tools/ref_identity.py) beside each; the layer of the place; ids in the engine's search order
(A-Z folded, nothing else). The engine side (the binary search, the copies list, beside a being within its talk reach
and tilted to it, an object within the activation reach with a clear line, the words after the arrival) runs in
tests/aga_tpbeing_test.c (tests/test_tp_beings.py BeingArrivalNative)."""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tests'))
import tp_places_lut as T  # noqa: E402
from ref_identity import stable_ref  # noqa: E402
from test_tp_places import SRC, cell, rec, ref, sub, z  # noqa: E402
from test_tp_beings import actor, head  # noqa: E402


def thing(tag, ident, flags=0):
    return rec(tag, [sub('NAME', z(ident))], flags)


def base():
    out = head()
    out += actor('NPC_', 'fargoth', 'Fargoth') + actor('NPC_', 'Caius Cosades', 'Caius Cosades')
    out += actor('CREA', 'mudcrab', 'Mudcrab')
    out += thing('CONT', 'chest_small_01') + thing('MISC', 'Misc_Com_Bottle_01') + thing('DOOR', 'in_door_01')
    out += thing('LEVC', 'in_cave_creature') + thing('LIGH', 'light_com_candle_01') + thing('ACTI', 'furn_bed_01')
    out += thing('STAT', 'ex_common_house')                       # a static: no id row
    out += thing('CONT', 'gone_chest', flags=0x20)                # a deleted record: no id row
    out += cell('Seyda Neen', -2, -9, False, [
        ref(1, 'fargoth', (-11000.4, -71000.6, 120.5)),
        ref(2, 'mudcrab', (-12000, -72000, -30)),
        ref(3, 'ex_common_house', (-11500, -71500, 0)),
        ref(4, 'gone_chest', (-11600, -71600, 0)),
        ref(5, 'misc_com_bottle_01', (-11700, -71700, 0), deleted=True),   # a deleted reference
        ref(6, 'MUDCRAB', (-14000, -73000, -30))])                         # the id as another case writes it
    out += cell("Balmora, Caius Cosades' House", 0, 0, True, [
        ref(10, 'caius cosades', (400, 800, 80)),
        ref(11, 'chest_small_01', (40, 80, 0)),
        ref(12, 'Misc_Com_Bottle_01', (0, 0, 0)),
        ref(13, 'in_door_01', (4, 4, 4)),
        ref(14, 'light_com_candle_01', (8, 8, 8)),
        ref(15, 'furn_bed_01', (12, 12, 12)),
        ref(16, 'in_cave_creature', (16, 16, 16))])
    out += cell('Unbuilt Cave', 0, 0, True, [ref(20, 'chest_small_01', (0, 0, 0))])   # not in the image
    return out


def tribunal():
    out = head(['Morrowind.esm'])
    out += actor('NPC_', 'almalexia', 'Almalexia')
    out += cell('Mournhold, Great Bazaar', 0, 0, True, [ref(40, 'almalexia', (0, 0, 0)),
                                                        ref(41, 'chest_small_01', (100, 100, 0))])
    return out


def bloodmoon():
    out = head(['Morrowind.esm'])
    out += cell('Raven Rock', -25, 19, False, [ref(50, 'mudcrab', (-204000, 157000, 10))])     # an image frame
    out += cell('Hirstaang Forest', -20, 25, False, [ref(51, 'mudcrab', (-163000, 205000, 10))])   # no frame
    return out


ROOMS = {"balmora, caius cosades' house": 'bmcaius', 'mournhold, great bazaar': 'mhbazaar'}


class IdTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        data = Path(cls.tmp.name) / 'Data Files'
        data.mkdir()
        (data / 'Morrowind.esm').write_bytes(base())
        (data / 'Tribunal.esm').write_bytes(tribunal())
        (data / 'Bloodmoon.esm').write_bytes(bloodmoon())
        from mwad.masters import master_path
        masters = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
        cls.master = master_path(data, masters, merged_dir=Path(cls.tmp.name) / 'merged').read_bytes()
        tags = T.layer_tags([(m, (data / m).read_bytes()) for m in masters])
        cls.places, cls.report = T.build_master(cls.master, T.exterior_cells(data / 'Morrowind.esm'), {(-25, 19)}, tags)
        cls.data, cls.ids = T.id_table(cls.master, ROOMS, cls.report['exterior_cells'], cls.report['room_tags'],
                                       cls.report['cell_tags'], offsets={})
        cls.rows = T.read_ids(cls.data)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def of(self, ident):
        return [r for r in self.rows if r['id'].casefold() == ident.casefold()]

    def test_a_person_outdoors_in_global_units_with_its_stable_reference(self):
        self.assertEqual(self.of('fargoth'), [{'id': 'fargoth', 'map': '', 'x': -11000, 'y': -71001, 'z': 120,
                                               'reference': stable_ref('Morrowind.esm', 1), 'kind': T.K_PERSON,
                                               'layer': 0}])

    def test_a_person_in_a_room_in_the_room_units(self):
        caius = self.of('caius cosades')
        self.assertEqual(len(caius), 1)
        self.assertEqual((caius[0]['id'], caius[0]['map'], caius[0]['x'], caius[0]['y'], caius[0]['z']),
                         ('Caius Cosades', 'bmcaius', 100, 200, 20))     # the room's units (x 0.25), the record's id
        self.assertEqual(caius[0]['reference'], stable_ref('Morrowind.esm', 10))

    def test_every_kind_a_reference_can_name(self):
        kinds = {r['id'].casefold(): r['kind'] for r in self.rows}
        self.assertEqual(kinds['chest_small_01'], T.K_CONTAINER)
        self.assertEqual(kinds['misc_com_bottle_01'], T.K_ITEM)
        self.assertEqual(kinds['in_door_01'], T.K_DOOR)
        self.assertEqual(kinds['light_com_candle_01'], T.K_LIGHT)
        self.assertEqual(kinds['furn_bed_01'], T.K_ACTIVATOR)
        self.assertEqual(kinds['in_cave_creature'], T.K_LEVELLED)
        self.assertEqual(kinds['mudcrab'], T.K_CREATURE)
        self.assertNotIn('ex_common_house', kinds)                     # a static
        self.assertNotIn('gone_chest', kinds)                          # a deleted record

    def test_copies_of_one_id_under_one_row_and_the_places_left_out_counted(self):
        crabs = self.of('mudcrab')
        # Seyda Neen's two (one written MUDCRAB) and Raven Rock's (an image frame); Hirstaang Forest has no frame
        self.assertEqual(sorted((r['x'], r['y']) for r in crabs), [(-204000, 157000), (-14000, -73000), (-12000, -72000)])
        self.assertEqual({r['layer'] for r in crabs if r['x'] == -204000}, {2})          # Bloodmoon
        self.assertEqual({r['layer'] for r in crabs if r['x'] != -204000}, {0})
        self.assertEqual(self.of('misc_com_bottle_01'), [r for r in self.rows if r['map'] == 'bmcaius'
                                                         and r['id'] == 'Misc_Com_Bottle_01'])   # the deleted one out
        chests = self.of('chest_small_01')
        self.assertEqual(sorted(r['map'] for r in chests), ['bmcaius', 'mhbazaar'])       # Unbuilt Cave: no room
        self.assertEqual([r['layer'] for r in chests if r['map'] == 'mhbazaar'], [1])     # Tribunal's room
        self.assertEqual(self.ids['left_out'], 2)                      # the Unbuilt Cave chest, Hirstaang's crab
        self.assertEqual(self.ids['rows'], len(self.rows))
        self.assertEqual(self.ids['resident_bytes'], 0)

    def test_an_expansion_reference_keeps_its_own_masters_stable_id(self):
        alma = self.of('almalexia')
        self.assertEqual([(r['map'], r['layer'], r['reference']) for r in alma],
                         [('mhbazaar', 1, stable_ref('Tribunal.esm', 40))])
        crab = [r for r in self.of('mudcrab') if r['x'] == -204000]
        self.assertEqual(crab[0]['reference'], stable_ref('Bloodmoon.esm', 50))

    def test_the_bytes_the_engine_reads(self):
        """aw_listbox.h: the 24-byte header, the id rows (32 bytes of id, first, count) in the order of id_order (A-Z
        folded, every other byte as it is), the maps (16 bytes, map 0 the outdoors), the 20-byte placements; big-endian;
        the size adds up."""
        d = self.data
        self.assertEqual(d[:4], b'AWTI')
        version, zero, ids, places, maps, last = struct.unpack_from('>HHIIII', d, 4)
        self.assertEqual((version, zero, last), (1, 0, 0))
        self.assertEqual(len(d), T.IDS_HEADER + ids * T.IDS_ID_ROW + maps * T.IDS_MAP_ROW + places * T.IDS_PLACE_ROW)
        keys = [d[24 + i * 40:24 + i * 40 + 32].split(b'\0')[0] for i in range(ids)]
        folded = [bytes(c + 32 if 65 <= c <= 90 else c for c in k) for k in keys]
        self.assertEqual(folded, sorted(folded))
        self.assertEqual(len(set(folded)), ids)
        names_at = 24 + ids * 40
        self.assertEqual(d[names_at:names_at + 16], b'\0' * 16)       # map 0: outdoors
        first, count = 0, 0
        for i in range(ids):
            f, n = struct.unpack_from('>II', d, 24 + i * 40 + 32)
            self.assertEqual(f, first + count)                        # the placements id by id, none skipped
            first, count = f, n
        self.assertEqual(first + count, places)

    def test_one_placement_byte_for_byte(self):
        data = T.encode_ids([{'id': 'Caius Cosades', 'map': 'bmcaius', 'x': -9, 'y': -48, 'z': 18,
                              'reference': 70000, 'kind': T.K_PERSON, 'layer': 0}])
        want = (b'AWTI' + bytes([0, 1, 0, 0]) + struct.pack('>IIII', 1, 1, 2, 0)
                + b'Caius Cosades'.ljust(32, b'\0') + struct.pack('>II', 0, 1)
                + b'\0' * 16 + b'bmcaius'.ljust(16, b'\0')
                + struct.pack('>HBBiiiI', 1, 1, 0, -9, -48, 18, 70000))
        self.assertEqual(data, want)
        self.assertEqual(T.id_key('Caius Cosades'), b'caius cosades')
        self.assertEqual(T.id_key('\xc4ra_X'), b'\xc4ra_x')             # only A-Z folded, as the engine does
        self.assertEqual(len(T.id_key('x' * 40)), 31)                  # the row's id, cut as the row holds it

    def test_same_input_same_bytes(self):
        again, _ = T.id_table(self.master, ROOMS, self.report['exterior_cells'], self.report['room_tags'],
                              self.report['cell_tags'], offsets={})
        self.assertEqual(again, self.data)

    def test_the_image_step_writes_it(self):
        """build_aga's room step (image_rooms with OUT): id1/tp-ids.lut beside the teleport list, its report in
        tp-places-rooms.json."""
        work = Path(self.tmp.name) / 'image'
        id1, out = work / 'id1', work / 'out'
        id1.mkdir(parents=True)
        out.mkdir()
        (id1 / T.NAME).write_bytes(self.places)
        (out / 'tp-places-table.json').write_text(json.dumps(self.report), encoding='utf-8')
        report = T.image_rooms(id1, ROOMS, self.master, out)
        written = (id1 / T.IDS).read_bytes()
        self.assertEqual(report['ids']['bytes'], len(written))
        self.assertEqual(report['ids']['sha256'], T.hashlib.sha256(written).hexdigest())
        self.assertTrue(any(r['id'] == 'fargoth' for r in T.read_ids(written)))
        saved = json.loads((out / 'tp-places-rooms.json').read_text(encoding='utf-8'))
        self.assertEqual(saved['ids']['rows'], report['ids']['rows'])


class Wiring(unittest.TestCase):
    def test_the_command_its_table_and_the_use_keys_own_command(self):
        places = (SRC / 'aw_tpplaces.c').read_text(encoding='utf-8')
        self.assertIn('Cmd_AddCommand("aw_tp_id",tp_id_command);', places)
        self.assertIn('Cmd_AddCommand("aw_tp_id_report",report_command);', places)
        self.assertEqual(places.count('"tp-ids.lut"'), 1)
        self.assertEqual(places.count('"tp-places.lut"'), 1)          # the teleport list's one name (test_tp_places)
        block = places[places.index('static void tp_id_command('):places.index('void AW_TpPlacesInit(')]
        self.assertNotIn('AW_TryMalloc', block)                        # read row by row, nothing held
        # use: the activate key's own command pressed and released, never a call into the use code
        self.assertIn('Cbuf_AddText("+aw_use\\n-aw_use\\naw_tp_id_report\\n");', places)
        self.assertNotIn('AW_SceneUse(', places)
        # god, vanish and photo through their own commands; no switch, stage or gear of the game touched
        for text in ('"aw_godmode on\\n"', '"aw_godmode vanish on\\n"', '"aw_photomode on\\n"'):
            self.assertIn(text, places)
        # photo with vanish: the one switch of both (dbg vanish photo, DBG-VANISH-PHOTO-MODE-72)
        self.assertIn('Cbuf_AddText(tpid.options&AW_TPID_VANISH?"aw_godmode vanish photo on\\n":"aw_photomode on\\n");',
                      places)
        for word in ('noteleport', 'nolevitat', 'SetJournalIndex', 'AW_QuestSet', 'AW_InvAdd', 'AW_InvRemove'):
            self.assertNotIn(word, block)

    def test_the_catalogue_row(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [r for r in rows if r.startswith('WORLD / TRAVEL|tp id|')]
        self.assertEqual(len(row), 1)
        self.assertEqual(row[0].split('|')[2], 'aw_tp_id')
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('`dbg tp id`', page)


if __name__ == '__main__':
    unittest.main()
