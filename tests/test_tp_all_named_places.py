# SPDX-License-Identifier: GPL-3.0-only
"""Every named place of the selected masters in dbg tp's table (DBG-TP-ALL-NAMED-PLACES-68; tools/tp_places_lut.py),
on synthetic masters with regions: every named exterior cell of the selected masters is a row (before v0.0.68 a
place of an expansion whose cells the image does not hold was left out, so its typed name was an unknown
destination); such a place is flagged not in this build yet (F_ABSENT), labelled so and of no button's category, so
the box never shows it (TP-LIST-UNBUILT-EXTERIORS-66), and the engine refuses it before any teleport when its name is
typed; one row per region with a named place, at its main named place's arrival (the held place with the most doors
first); the flags the same as the engine's (aw_listbox.h); the existing places' arrivals unchanged."""
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import tp_places_lut as T  # noqa: E402
from test_tp_places import rec, ref, sub, z  # noqa: E402
from mwad.masters import master_path  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'


def cell(name, x, y, region='', refs=(), interior=False):
    subs = [sub('NAME', z(name)), sub('DATA', struct.pack('<Iii', 1 if interior else 0, x, y))]
    if region:
        subs.append(sub('RGNN', z(region)))
    for r in refs:
        subs += r
    return rec('CELL', subs)


def region(ident, name):
    return rec('REGN', [sub('NAME', z(ident)), sub('FNAM', z(name))])


def head(masters=()):
    subs = [sub('HEDR', b'\0' * 300)]
    for m in masters:
        subs += [sub('MAST', z(m)), sub('DATA', struct.pack('<Q', 0))]
    return rec('TES3', subs)


def door(n, x, y, height=200):
    return ref(n, 'in_door_%d' % n, (0, 0, 0), destination=(x, y, height))


def base():
    """The Bitter Coast with Seyda Neen (two doors out into it) and Hla Oad (one); a region with no named cell."""
    out = head() + region('Bitter Coast Region', 'Bitter Coast Region') + region('Empty Region', 'Empty Region')
    out += cell('Seyda Neen', -2, -9, 'Bitter Coast Region')
    out += cell('Hla Oad', -6, -4, 'Bitter Coast Region')
    out += cell('', -3, -9, 'Bitter Coast Region')
    out += cell('', 10, 10, 'Empty Region')
    out += cell("Arrille's Tradehouse", 0, 0, refs=[door(1, -2 * 8192 + 500, -9 * 8192 + 500),
                                                     door(2, -2 * 8192 + 900, -9 * 8192 + 900),
                                                     door(3, -6 * 8192 + 500, -4 * 8192 + 500)], interior=True)
    return out


def bloodmoon():
    """The Moesring Mountains with Castle Karstaag (one door, in the image) and the Mortrag Glacier (over two cells and
    with three doors, but none of its cells in the image); Thirsk in a region of its own."""
    out = head(['Morrowind.esm']) + region('Moesring Mountains Region', 'Solstheim, Moesring Mountains')
    out += region('Thirsk Region', 'Thirsk Region')
    out += cell('Solstheim, Castle Karstaag', -23, 24, 'Moesring Mountains Region')
    out += cell('Solstheim, Mortrag Glacier', -20, 22, 'Moesring Mountains Region')
    out += cell('Solstheim, Mortrag Glacier', -19, 22, 'Moesring Mountains Region')
    out += cell('Thirsk', -21, 21, 'Thirsk Region')
    out += cell('Castle Karstaag, Throne Room', 0, 0, interior=True, refs=[
        door(10, -23 * 8192 + 400, 24 * 8192 + 400, 900),
        door(11, -20 * 8192 + 400, 22 * 8192 + 400, 900), door(12, -20 * 8192 + 800, 22 * 8192 + 800, 900),
        door(13, -19 * 8192 + 400, 22 * 8192 + 400, 900),
        door(14, -21 * 8192 + 400, 21 * 8192 + 400, 300)])
    return out


FRAMES = {(-23, 24), (-21, 21)}      # the image holds Castle Karstaag and Thirsk, not the glacier
BOTH = ('Morrowind.esm', 'Bloodmoon.esm')


def named_exterior_cells(raws):
    """The names of every named exterior cell of the masters RAWS (each read on its own)."""
    out = set()
    for raw in raws:
        for tag, flags, payload in T.records(raw):
            if tag != 'CELL' or flags & 0x20:
                continue
            c = T.cell_data(list(T.subrecords(payload)))
            if not c['flags'] & 1 and c['name'].strip():
                out.add(c['name'].strip())
    return out


class AllNamedPlaces(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.data = Path(cls.tmp.name) / 'Data Files'
        cls.data.mkdir()
        (cls.data / 'Morrowind.esm').write_bytes(base())
        (cls.data / 'Bloodmoon.esm').write_bytes(bloodmoon())
        cls.master = master_path(cls.data, BOTH, merged_dir=Path(cls.tmp.name) / 'merged').read_bytes()
        cls.tags = T.layer_tags([(m, (cls.data / m).read_bytes()) for m in BOTH])
        cls.base_cells = T.exterior_cells(cls.data / 'Morrowind.esm')
        cls.table, cls.report = T.build_master(cls.master, cls.base_cells, FRAMES, cls.tags)
        cls.rows = T.read_table(cls.table)
        cls.by = {r['name']: r for r in cls.rows}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_named_exterior_cell_of_the_selected_masters_is_a_row(self):
        # before v0.0.68 the Mortrag Glacier (no frame in the image) was left out of the table
        places = {T.untagged(r['name']) for r in self.rows if not r['flags'] & (T.F_ROOM | T.F_BEING | T.F_REGION)}
        self.assertEqual(places, named_exterior_cells([base(), bloodmoon()]))
        alone = {T.untagged(r['name']) for r in T.read_table(T.build_master(base())[0])
                 if not r['flags'] & T.F_REGION}
        self.assertEqual(alone, named_exterior_cells([base()]))

    def test_a_place_the_image_does_not_hold_is_listed_and_flagged(self):
        label = 'Solstheim, Mortrag Glacier (Bloodmoon)' + T.ABSENT_SUFFIX
        glacier = self.by[label]
        self.assertTrue(glacier['flags'] & T.F_ABSENT)
        self.assertEqual(glacier['cells'], 2)
        self.assertEqual(self.report['places_not_built'], ['Solstheim, Mortrag Glacier (Bloodmoon)'])
        self.assertEqual(self.report['places_absent'], 1)
        self.assertEqual(T.untagged(label), 'Solstheim, Mortrag Glacier')
        # the places the image holds carry no such flag; with the base game alone nothing is absent
        held = [r for r in self.rows if r['name'] != label and not r['flags'] & T.F_REGION]
        self.assertFalse(any(r['flags'] & T.F_ABSENT for r in held))
        self.assertFalse(any(r['flags'] & T.F_ABSENT for r in T.read_table(T.build_master(base())[0])))
        # the suffix only where it fits: the name is never cut for it (the flag says it in any case)
        self.assertEqual(T.absent_label('Thirsk'), 'Thirsk' + T.ABSENT_SUFFIX)
        self.assertEqual(T.absent_label('x' * 50), 'x' * 50)
        # the box never shows it: its category is no button's (tp-names.lut row for row as the table)
        names = dict((label, cat) for cat, label in T.read_names(T.encode_names(self.table)))
        self.assertEqual(names[label], T.CAT_UNBUILT)
        self.assertEqual(T.CAT_UNBUILT, 4)
        self.assertEqual({cat for name, cat in names.items() if name != label}, {T.CAT_EXTERIOR})

    def test_one_row_per_region_at_its_main_named_place(self):
        regions = {r['region']: r for r in self.report['regions']}
        self.assertEqual(set(regions), {'Bitter Coast Region', 'Solstheim, Moesring Mountains', 'Thirsk Region'})
        self.assertEqual(self.report['regions_without_place'], ['Empty Region'])
        coast = self.by['Bitter Coast Region (to Seyda Neen)']        # two doors against Hla Oad's one
        seyda = self.by['Seyda Neen']
        self.assertEqual((coast['x'], coast['y'], coast['z']), (seyda['x'], seyda['y'], seyda['z']))
        self.assertEqual(coast['flags'], seyda['flags'] | T.F_REGION)
        self.assertEqual(coast['cells'], 3)
        # the glacier has more doors and cells, but the image does not hold it: the castle is the main place
        mountains = self.by['Solstheim, Moesring Mountains (to Castle Karstaag) (Bloodmoon)']
        castle = self.by['Solstheim, Castle Karstaag (Bloodmoon)']
        self.assertEqual((mountains['x'], mountains['y'], mountains['z']), (castle['x'], castle['y'], castle['z']))
        self.assertFalse(mountains['flags'] & T.F_ABSENT)
        self.assertIn('Thirsk Region (to Thirsk) (Bloodmoon)', self.by)
        # the base game alone: its own regions only, untagged
        alone = [r['name'] for r in T.read_table(T.build_master(base())[0]) if r['flags'] & T.F_REGION]
        self.assertEqual(alone, ['Bitter Coast Region (to Seyda Neen)'])

    def test_a_region_whose_places_the_image_holds_none_of(self):
        table, report = T.build_master(self.master, self.base_cells, {(-21, 21)}, self.tags)
        rows = {r['name']: r for r in T.read_table(table)}
        # the region's row is the glacier's (the most doors), flagged; too long for the place and the suffix, its label
        # keeps the region's whole name and the tag
        label = 'Solstheim, Moesring Mountains (Bloodmoon)'
        self.assertTrue(rows[label]['flags'] & T.F_ABSENT and rows[label]['flags'] & T.F_REGION)
        glacier = rows['Solstheim, Mortrag Glacier (Bloodmoon)' + T.ABSENT_SUFFIX]
        self.assertEqual((rows[label]['x'], rows[label]['y']), (glacier['x'], glacier['y']))
        self.assertEqual([r['place'] for r in report['regions'] if r['region'] == 'Solstheim, Moesring Mountains'],
                         ['Solstheim, Mortrag Glacier (Bloodmoon)'])

    def test_region_labels_fit(self):
        self.assertEqual(T.region_label('Solstheim, Hirstaang Forest', 'Solstheim, Raven Rock', 'Bloodmoon'),
                         'Solstheim, Hirstaang Forest (to Raven Rock) (Bloodmoon)')
        # what does not fit goes: the place first, then the suffix, then the end of the region's name
        self.assertEqual(T.region_label('R' * 20, 'P' * 30, 'Bloodmoon', True),
                         'R' * 20 + ' (Bloodmoon)' + T.ABSENT_SUFFIX)
        self.assertEqual(T.region_label('R' * 40, 'P' * 30, 'Bloodmoon', True), 'R' * 40 + ' (Bloodmoon)')
        self.assertEqual(T.region_label('R' * 80, 'P', 'Bloodmoon'), 'R' * 51 + ' (Bloodmoon)')
        self.assertEqual(T.region_label('R' * 80, 'P'), 'R' * (T.NAME_BYTES - 1))

    def test_the_list_keeps_its_order_and_rooms(self):
        # the existing list as it is: sorted by name, the room step's rows beside the places
        names = [r['name'].casefold() for r in self.rows]
        self.assertEqual(names, sorted(names))
        rooms = {'castle karstaag, throne room': 'rkarstaag', "arrille's tradehouse": 'rarrille'}
        data, report = T.add_rooms(self.table, rooms, T.interior_names(self.master), self.report['room_tags'])
        rows = {r['name']: r for r in T.read_table(data)}
        self.assertEqual(report['rooms'], 2)
        self.assertIn('Castle Karstaag, Throne Room (Bloodmoon) (interior)', rows)
        self.assertTrue(rows['Solstheim, Mortrag Glacier (Bloodmoon)' + T.ABSENT_SUFFIX]['flags'] & T.F_ABSENT)
        self.assertEqual(len(rows), len(self.rows) + 2)

    def test_the_places_arrivals_do_not_move(self):
        # the look book's TELEPORT-ARRIVALS guards these arrivals: the regions and the absent flag add rows, never move one
        plain = T.build_master(self.master, self.base_cells, FRAMES | {(-20, 22), (-19, 22)}, self.tags)[0]
        before = {T.untagged(r['name']): r for r in T.read_table(plain) if not r['flags'] & T.F_REGION}
        for r in self.rows:
            if r['flags'] & T.F_REGION:
                continue
            old = before[T.untagged(r['name'])]
            self.assertEqual((r['x'], r['y'], r['z'], r['flags'] & ~T.F_ABSENT, r['cells']),
                             (old['x'], old['y'], old['z'], old['flags'], old['cells']))


class PresentedDistricts(unittest.TestCase):
    """Mournhold's districts, presented by the build as outdoor places (tools/presented_exterior.py): one outdoor row
    each, at its console name's arrival (the moved point of config/expansion-arrivals.json, lifted as the image's
    teleport-names.txt row) or else a door's into it; a district the build does not convert: not in this build yet."""
    PLACES = {'mournhold, godsreach': {'cell': 'Mournhold, Godsreach', 'block': [-12, -30], 'size': [2, 1],
                                       'offset': [-94464.0, -237312.0]},
              'mournhold, quiet square': {'cell': 'Mournhold, Quiet Square', 'block': [-8, -30], 'size': [1, 1],
                                          'offset': [-61440.0, -237312.0]}}
    DOORS = [{'destination_cell': 'Mournhold, Quiet Square', 'destination_interior': False,
              'destination': {'position': [-61000.0, -241000.0, 100.0]}},
             {'destination_cell': 'Mournhold, Quiet Square', 'destination_interior': False,
              'destination': {'position': [-58000.0, -243000.0, 50.0]}},
             {'destination_cell': 'Mournhold, Godsreach', 'destination_interior': True,     # not presented: no arrival
              'destination': {'position': [0.0, 0.0, 0.0]}}]
    CONFIG = [{'names': ['godsreach'], 'master': 'Tribunal.esm', 'place': 'Godsreach', 'cell': 'Mournhold, Godsreach',
               'at': [-2504.0, -232.0, 160.0], 'label': 'Mournhold, Godsreach'}]
    TAGS = {'mournhold, godsreach': 'Tribunal', 'mournhold, quiet square': 'Tribunal', 'mournhold, far gate': 'Tribunal'}

    def test_one_outdoor_row_each(self):
        arrivals = T.district_arrivals(self.PLACES, self.CONFIG)
        self.assertEqual(arrivals, {'mournhold, godsreach': (-96968, -237544, 192)})   # the image's godsreach row
        rows = {r['name']: r for r in T.presented_rows(self.PLACES, self.DOORS, ['Mournhold, Far Gate'], self.TAGS,
                                                       arrivals)}
        god = rows['Mournhold, Godsreach (Tribunal)']
        self.assertEqual((god['x'], god['y'], god['z'], god['flags'], god['cells']),
                         (-96968, -237544, 192, T.F_HAS_Z | T.F_DOOR, 2))
        square = rows['Mournhold, Quiet Square (Tribunal)']      # no console name: the door nearer its block's middle
        self.assertEqual((square['x'], square['y'], square['z'], square['flags']),
                         (-61000, -241000, 100 + T.LIFT, T.F_HAS_Z | T.F_DOOR))
        far = rows['Mournhold, Far Gate (Tribunal)' + T.ABSENT_SUFFIX]
        self.assertTrue(far['flags'] & T.F_ABSENT)
        self.assertEqual(T.category(far['flags']), T.CAT_UNBUILT)
        self.assertEqual({T.category(r['flags']) for r in rows.values() if r is not far}, {T.CAT_EXTERIOR})

    def test_the_image_writes_them_into_its_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            id1, out = Path(tmp) / 'id1', Path(tmp) / 'out'
            id1.mkdir()
            out.mkdir()
            T.write_list(id1, T.build_master(base())[0])
            report = T.image_presented(id1, self.PLACES, {'built': [], 'held': []}, self.DOORS, out, self.CONFIG)
            names = [n for _, n in T.read_names((id1 / T.NAMES).read_bytes())]
            self.assertIn('Mournhold, Godsreach', names)                  # no tags given here
            self.assertEqual(report['rows'], len(names))
            again = T.image_presented(id1, self.PLACES, {'built': [], 'held': []}, self.DOORS, out, self.CONFIG)
            self.assertEqual(again['sha256'], report['sha256'])         # the same rows replaced, never doubled
            self.assertIsNone(T.image_presented(id1, {}, None, [], out))  # without the presented-data stage
        build = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        doors = build[build.index('def write_world_doors('):]
        self.assertLess(doors.index('tp_places_rooms(id1, rooms, master_raw, out)'),
                        doors.index('tp_places_presented(id1, places, presented, doors, out, expansion_arrivals.load())'))
        self.assertLess(doors.index('doors = presented_exterior.present_doors('), doors.index('tp_places_presented('))


class EngineSide(unittest.TestCase):
    def test_the_flags_are_the_engine_s(self):
        header = (SRC / 'aw_listbox.h').read_text(encoding='utf-8')
        for name, value in (('AW_TP_ABSENT', T.F_ABSENT), ('AW_TP_REGION', T.F_REGION), ('AW_TP_ROOM', T.F_ROOM),
                            ('AW_TP_BEING', T.F_BEING), ('AW_TP_NEAREST', T.F_NEAREST)):
            self.assertEqual(int(re.search(r'#define %s (\d+)' % name, header).group(1)), value, name)

    def test_an_absent_row_is_refused_before_any_teleport(self):
        places = (SRC / 'aw_tpplaces.c').read_text(encoding='utf-8')
        chosen = places[places.index('static void chosen(void *ctx,int row){'):places.index('static void closed(')]
        absent = chosen.index('if(p.flags&AW_TP_ABSENT){')
        self.assertLess(absent, chosen.index('AW_TpBeingGo(&p)'))
        self.assertLess(absent, chosen.index('AW_TpPlacesCommand(&p,command,sizeof(command))'))
        self.assertIn('AW_SceneTpAbsent(plain);return;', chosen[absent:])
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        refusal = scene[scene.index('void AW_SceneTpAbsent(const char *place) {'):]
        self.assertIn('tp_refused(AW_LOADERR_NOT_ON_DISK,', refusal[:200])

    def test_a_name_after_its_land_is_found(self):
        rules = (SRC / 'aw_listbox_rules.c').read_text(encoding='utf-8')
        find = rules[rules.index('long AW_TpNamesFind('):rules.index('long AW_TpKindRows(')]
        self.assertIn('(r[0]==AW_TP_CAT_EXTERIOR || r[0]==AW_TP_CAT_UNBUILT) && AW_ListBoxNamesAfterLand(label,text)',
                      find)
        # an exact name first, the name after its land only when no row names the text
        self.assertLess(find.index('if(AW_ListBoxNames(label,text))'), find.index('AW_ListBoxNamesAfterLand'))
        self.assertLess(find.index('else full=1;'), find.index('if(after_count==1)'))


if __name__ == '__main__':
    unittest.main()
