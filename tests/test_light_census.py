# SPDX-License-Identifier: GPL-3.0-only
"""The light source census (LIGHT-SOURCE-PARITY-SWEEP-76): every placed light of the masters against the room bake
inputs and the lamp table of a run; a dropped light shows as missing, a wrong radius or colour as wrong."""
import json
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import light_census as LC  # noqa: E402
from light_sources import LAMP_ROW  # noqa: E402


def sub(tag, data): return tag.encode() + struct.pack('<I', len(data)) + data
def record(tag, body): return tag.encode() + struct.pack('<III', len(body), 0, 0) + body


def ligh(identifier, model, radius, colour, flags):
    lhdt = struct.pack('<fiiI', 1.0, 0, 0, radius) + bytes(colour) + b'\0' + struct.pack('<I', flags)
    return record('LIGH', sub('NAME', identifier + b'\0') + sub('MODL', model + b'\0') + sub('LHDT', lhdt))


def acti(identifier, model, script=b''):
    body = sub('NAME', identifier + b'\0') + sub('MODL', model + b'\0')
    return record('ACTI', body + (sub('SCRI', script + b'\0') if script else b''))


def stat(identifier, model):
    return record('STAT', sub('NAME', identifier + b'\0') + sub('MODL', model + b'\0'))


def npc(identifier, carried=()):
    body = sub('NAME', identifier + b'\0') + sub('MODL', b'b\\n.nif\0')
    for item in carried:
        body += sub('NPCO', struct.pack('<i', 1) + item.ljust(32, b'\0'))
    return record('NPC_', body)


def cell(name, flags, x, y, refs, ambi=None, first=1):
    """A CELL; REFS: (id, position) or (id, position, {subrecord: bytes})."""
    body = sub('NAME', name + b'\0') + sub('DATA', struct.pack('<Iii', flags, x, y))
    if ambi is not None:
        body += sub('AMBI', bytes(ambi[0]) + b'\0' + bytes(ambi[1]) + b'\0' + bytes((0, 0, 0, 0)) +
                    struct.pack('<f', 0.0))
    for n, ref in enumerate(refs, first):
        identifier, pos = ref[0], ref[1]
        extra = ref[2] if len(ref) > 2 else {}
        body += sub('FRMR', struct.pack('<I', n)) + sub('NAME', identifier + b'\0')
        for tag, value in extra.items():
            body += sub(tag, value)
        body += sub('DATA', struct.pack('<6f', *pos, 0, 0, 0))
    return record('CELL', body)


CANDLE = (b'light_com_candle_02', b'l\\c.nif', 64, (245, 140, 40), 0x53)
LANTERN = (b'light_de_lantern_10', b'l\\l.nif', 128, (0, 166, 255), 0x1)
DARK = (b'dark_128', b'', 128, (255, 255, 255), 0x4)
OFF = (b'light_com_candle_01_off', b'l\\c.nif', 64, (245, 140, 40), 0x21)
TORCH = (b'torch', b'l\\t.nif', 128, (255, 160, 60), 0x2 | 0x8 | 0x10)
STREET = (b'light_de_streetlight_01', b'l\\s.nif', 223, (245, 140, 40), 1)


def master():
    """A small base game master: a home by name, a home by its owned bed, a guild, a town cell outdoors."""
    lights = b''.join(ligh(*x) for x in (CANDLE, LANTERN, DARK, OFF, TORCH, STREET))
    actors = npc(b'arrille') + npc(b'guard', [b'torch']) + npc(b'nine')
    others = acti(b'active_de_bed_01', b'f\\bed.nif', b'Bed_Standard') + stat(b'in_window_01', b'i\\window.nif')
    owned = {'ANAM': b'nine\0'}
    return (lights + actors + others
            + cell(b"Seyda Neen, Arrille's House", 1, 0, 0,
                   [(b'light_com_candle_02', (10, 20, 30)), (b'light_de_lantern_10', (40, 50, 60)),
                    (b'dark_128', (70, 80, 90)), (b'light_com_candle_01_off', (1, 2, 3)),
                    (b'in_window_01', (0, 0, 0)), (b'arrille', (5, 5, 5))], ambi=((40, 40, 40), (90, 90, 90)), first=1)
            + cell(b'Balmora, Nine-toes', 1 | 4, 0, 0,
                   [(b'active_de_bed_01', (0, 0, 0), owned), (b'nine', (1, 1, 1)),
                    (b'light_com_candle_02', (3, 3, 3))], ambi=((20, 20, 20), (0, 0, 0)), first=20)
            + cell(b'Balmora, Fighters Guild', 1, 0, 0,
                   [(b'light_com_candle_02', (7, 7, 7)), (b'guard', (8, 8, 8))], ambi=((30, 30, 30), (0, 0, 0)),
                   first=40)
            + cell(b'', 0, -3, -2,
                   [(b'light_de_streetlight_01', (100, 200, 300)), (b'light_de_streetlight_01', (110, 210, 310)),
                    (b'dark_128', (120, 220, 320)), (b'light_com_candle_02', (130, 230, 330))], first=60))


def room_index(run, room, cell_name, lights, refs=()):
    path = run / 'stage' / 'scene' / 'area-work' / room / 'source' / 'scenery-index.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'cell': cell_name, 'errors': [], 'references': list(refs),
                                'lighting': {'ambient': [40, 40, 40], 'lights': lights}}), encoding='utf-8')


def light(radius, colour, flags, position):
    return {'radius': radius, 'color': list(colour), 'flags': flags, 'position': list(position)}


def lamps(run, rows):
    path = run / LC.LAMPS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'AWL1' + struct.pack('<I', len(rows)) + b''.join(LAMP_ROW.pack(*r) for r in rows))


def facts_of(raw):
    from flora_fauna_census import source_facts
    return source_facts([('Morrowind.esm', raw)])


class LightCensusTests(unittest.TestCase):
    def setUp(self):
        self.raw = master()
        self.source = LC.read_source(self.raw)
        self.tmp = tempfile.TemporaryDirectory()
        self.run = Path(self.tmp.name) / 'run'
        self.run.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def census(self):
        data = LC.read_run(self.run, jobs=1, log=lambda m: None)
        return LC.census(self.source, data, facts_of(self.raw), {'cells': {}}, ('Morrowind.esm',), self.run)

    def by(self, rows, ident, cell=None):
        return [r for r in rows if r['id'] == ident and (cell is None or r['cell'] == cell)]

    def test_source_reads_every_placed_light_with_its_values(self):
        rows = self.source['lights']
        self.assertEqual(len(rows), 10)
        candle = self.by(rows, 'light_com_candle_02', "Seyda Neen, Arrille's House")[0]
        self.assertEqual((candle['radius'], candle['colour'], candle['flags'], candle['side']),
                         (64, [245, 140, 40], 0x53, 'interior'))
        self.assertEqual(candle['position'], [10.0, 20.0, 30.0])
        street = self.by(rows, 'light_de_streetlight_01')
        self.assertEqual({r['side'] for r in street}, {'exterior'})
        self.assertEqual(street[0]['grid'], [-3, -2])

    def test_a_dropped_light_shows_as_missing(self):
        # the room's bake input holds the candle (by its own reference) and not the lantern
        room_index(self.run, 'rhouse', "Seyda Neen, Arrille's House",
                   [light(64, (245, 140, 40), 0x53, (10, 20, 30)), light(128, (255, 255, 255), 0x4, (70, 80, 90))],
                   refs=[{'type': 'LIGH', 'number': 1, 'position': [10, 20, 30]}])
        record, rows = self.census()
        house = "Seyda Neen, Arrille's House"
        self.assertEqual(self.by(rows, 'light_com_candle_02', house)[0]['state'], LC.CARRIED)
        lantern = self.by(rows, 'light_de_lantern_10', house)[0]
        self.assertEqual(lantern['state'], LC.MISSING)
        self.assertEqual(lantern['reason'], "its room's light bake input does not hold it")
        row = next(c for c in record['cells'] if c['cell'] == house)
        self.assertEqual((row['original'], row['ours'], row['missing'], row['off']), (4, 2, 1, 1))
        self.assertEqual(row['missing_at'][0]['position'], [40.0, 50.0, 60.0])
        self.assertEqual(row['map'], 'rhouse')
        # a room with no bake input at all: every light of it missing, said so
        guild = self.by(rows, 'light_com_candle_02', 'Balmora, Fighters Guild')[0]
        self.assertEqual((guild['state'], guild['reason']),
                         (LC.MISSING, 'no light bake input of its room is in this run'))
        self.assertIn(house, record['worst'])

    def test_a_wrong_radius_or_colour_shows_as_wrong(self):
        room_index(self.run, 'rhouse', "Seyda Neen, Arrille's House",
                   [light(32, (245, 140, 40), 0x53, (10, 20, 30)), light(128, (255, 0, 0), 0x1, (40, 50, 60))],
                   refs=[{'type': 'LIGH', 'number': 1, 'position': [10, 20, 30]},
                         {'type': 'LIGH', 'number': 2, 'position': [40, 50, 60]}])
        record, rows = self.census()
        house = "Seyda Neen, Arrille's House"
        candle = self.by(rows, 'light_com_candle_02', house)[0]
        lantern = self.by(rows, 'light_de_lantern_10', house)[0]
        self.assertEqual((candle['state'], candle['what']), (LC.WRONG, ['radius']))
        self.assertEqual((lantern['state'], lantern['what']), (LC.WRONG, ['colour']))
        row = next(c for c in record['cells'] if c['cell'] == house)
        self.assertEqual((row['wrong_radius'], row['wrong_colour'], row['wrong_flags'], row['wrong']), (1, 1, 0, 2))
        self.assertEqual(record['totals']['interior']['wrong_radius'], 1)
        self.assertEqual(row['wrong_at'][0]['original']['radius'], 64)

    def test_a_moved_room_matches_its_lights_by_the_index_offset(self):
        # the whole cell moved by (1000, 0, 0); the meshless darkener has no reference in the index
        room_index(self.run, 'rhouse', "Seyda Neen, Arrille's House",
                   [light(64, (245, 140, 40), 0x53, (1010, 20, 30)), light(128, (255, 255, 255), 0x4, (1070, 80, 90)),
                    light(256, (255, 100, 0), 0, (5000, 5000, 5000))],
                   refs=[{'type': 'LIGH', 'number': 1, 'position': [1010, 20, 30]}])
        record, rows = self.census()
        house = "Seyda Neen, Arrille's House"
        dark = self.by(rows, 'dark_128', house)[0]
        self.assertEqual(dark['state'], LC.CARRIED)
        self.assertEqual(dark['effects'], [LC.NEGATIVE_AS_LIGHT])       # LIGHT-NEGATIVE-31: baked as light
        self.assertEqual(self.by(rows, 'light_com_candle_02', house)[0]['effects'], [LC.BAKED_STILL])
        row = next(c for c in record['cells'] if c['cell'] == house)
        self.assertEqual(row['added'], 1)                               # the glow no light of the masters gives

    def test_the_lamp_table_side(self):
        # the first streetlight as written, the second with another radius; the darkener is left out; the candle
        # outdoors has no row; one row stands where the masters place nothing
        lamps(self.run, [(-3, -2, 100.0, 200.0, 300.0, 223, 1, 1), (-3, -2, 110.0, 210.0, 310.0, 64, 1, 1),
                         (-3, -2, 999.0, 999.0, 999.0, 64, 1, 1)])
        record, rows = self.census()
        street = sorted(self.by(rows, 'light_de_streetlight_01'), key=lambda r: r['position'])
        self.assertEqual([r['state'] for r in street], [LC.CARRIED, LC.WRONG])
        self.assertEqual(street[1]['what'], ['radius'])
        self.assertIn(LC.RADIUS_NOT_USED, street[0]['effects'])          # the engine lights with the torch radius
        dark = [r for r in self.by(rows, 'dark_128') if r['side'] == 'exterior'][0]
        self.assertEqual(dark['state'], LC.LEFT_OUT)
        candle = [r for r in self.by(rows, 'light_com_candle_02') if r['side'] == 'exterior'][0]
        self.assertEqual((candle['state'], candle['reason']), (LC.MISSING, 'the lamp table does not carry it'))
        self.assertEqual(record['totals']['exterior']['added'], 1)
        self.assertEqual(record['totals']['exterior']['wrong_radius'], 1)

    def test_an_off_light_is_a_pass_and_not_a_light_given(self):
        record, rows = self.census()
        off = self.by(rows, 'light_com_candle_01_off')[0]
        self.assertEqual(off['state'], LC.OFF)
        self.assertEqual(record['totals']['all']['giving_light'], record['totals']['all']['original'] - 1)

    def test_the_homes_and_their_toll(self):
        room_index(self.run, 'rhouse', "Seyda Neen, Arrille's House",
                   [light(64, (245, 140, 40), 0x53, (10, 20, 30))],
                   refs=[{'type': 'LIGH', 'number': 1, 'position': [10, 20, 30]}])
        (self.run / 'image').mkdir(exist_ok=True)
        (self.run / LC.INTERIORS).write_text(json.dumps({'rooms': [
            {'room': 'rhouse', 'flames': {'written': 2, 'entity_bytes': 268}}]}), encoding='utf-8')
        (self.run / LC.ROOM_HEAP).write_text(json.dumps({'rooms': {'rhouse': {'placements': 40,
                                                                               'record_bytes': 2000}}}),
                                             encoding='utf-8')
        record, _rows = self.census()
        homes = {h['cell']: h for h in record['homes']['rows']}
        self.assertEqual(set(homes), {"Seyda Neen, Arrille's House", 'Balmora, Nine-toes'})
        self.assertEqual(homes["Seyda Neen, Arrille's House"]['why'], 'name')
        self.assertEqual(homes['Balmora, Nine-toes']['why'], 'bed')          # its bed's owner is placed there
        house = homes["Seyda Neen, Arrille's House"]
        self.assertEqual((house['giving_light'], house['ours'], house['windows'], house['people']), (3, 1, 1, 1))
        self.assertEqual((house['flame_rows'], house['light_bytes'], house['placements']), (2, 268, 40))
        self.assertTrue(house['torches_out_original'])                       # sleeping allowed, dim
        self.assertFalse(homes['Balmora, Nine-toes']['torches_out_original'])  # no sleeping there
        self.assertEqual(record['homes']['toll_bytes'], 268)
        self.assertEqual(house['negative'], 1)

    def test_the_lights_people_carry(self):
        record, _rows = self.census()
        carried = record['carried']
        self.assertEqual(carried['records'], 1)                             # the guard's torch can be carried
        self.assertEqual(carried['light_ids'], ['torch'])
        self.assertEqual(carried['placed'], {'interior': 1})
        self.assertEqual(carried['indoors_out_original'], 1)
        self.assertIsNone(carried['table_carriers'])                        # this run has no actor table

    def test_the_outputs_and_the_run_ledger(self):
        record, rows = self.census()
        out = self.run / 'census' / LC.FILE_NAME
        LC.write(record, rows, out, md=out.parent / LC.MD_NAME)
        runs = out.parent / LC.RUNS_NAME
        LC.append_run(record, out, runs)
        LC.append_run(record, out, runs)
        lines = runs.read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(lines), 2)                                      # appended, never rewritten
        line = json.loads(lines[0])
        for key in ('when', 'run', 'source_commit', 'masters', 'totals', 'homes', 'toll_bytes', 'lights_json'):
            self.assertIn(key, line)
        self.assertEqual(line['totals']['original'], record['totals']['all']['original'])
        self.assertEqual(json.loads(out.read_text(encoding='utf-8'))['schema'], LC.SCHEMA)
        text = (out.parent / LC.MD_NAME).read_text(encoding='utf-8')
        for heading in ('## Totals per master', '## The homes at night', '## The memory a light costs'):
            self.assertIn(heading, text)

    def test_the_engine_numbers_match_the_engine_source(self):
        src = ROOT / 'engine' / 'aga' / 'src'
        text = {name: (src / name).read_text(encoding='latin-1') for name in
                ('client.h', 'aw_lamps.c', 'aw_torch.c', 'aw_torch.h', 'aw_guard_torch.c')}

        def define(name, key):
            return int(re.search(r'#define\s+%s\s+(\d+)' % key, text[name]).group(1))
        self.assertEqual(define('client.h', 'MAX_DLIGHTS'), LC.MAX_DLIGHTS)
        self.assertEqual(define('aw_lamps.c', 'LAMP_CACHE'), LC.LAMP_CACHE)
        self.assertEqual(define('aw_lamps.c', 'LAMP_ROW'), LC.LAMP_ROW_BYTES)
        self.assertEqual(LAMP_ROW.size, LC.LAMP_ROW_BYTES)
        self.assertEqual(define('aw_torch.h', 'AW_LAMP_LIGHT_COUNT'), LC.LAMP_LIGHTS_MAX)
        self.assertEqual(define('aw_torch.h', 'AW_GUARD_TORCH_LIGHT_COUNT'), LC.CARRIED_LIGHTS_MAX)
        self.assertEqual(define('aw_guard_torch.c', 'GUARD_VISIBLE'), LC.CARRIED_VISIBLE)
        self.assertRegex(text['aw_guard_torch.c'], r'int aw_carried_lights=%d;' % LC.CARRIED_LIGHTS)
        self.assertRegex(text['aw_torch.c'], r'"aw_torch_radius","%d"' % LC.TORCH_RADIUS)
        self.assertRegex(text['aw_lamps.c'], r'"aw_lamp_radius","%g"' % LC.LAMP_RADIUS)
        self.assertRegex(text['aw_lamps.c'], r'"aw_lamp_lights","%d"' % LC.LAMP_LIGHTS)
        # the cached lamp: every field 4 bytes on the 68k
        body = re.search(r'typedef struct \{([^}]*)\} lamp_t;', text['aw_lamps.c']).group(1)
        fields = 0
        for decl in body.split(';'):
            decl = decl.strip()
            if not decl:
                continue
            names = decl.split(None, 1)[1]
            fields += sum(int(m.group(1)) if m.group(1) else 1
                          for m in re.finditer(r'\w+(?:\[(\d+)\])?', names))
        self.assertEqual(4 * fields, LC.LAMP_BYTES)
        dlight = re.search(r'typedef struct\s*\{([^}]*)\}\s*dlight_t;', text['client.h']).group(1)
        dlight = re.sub(r'#ifdef QUAKE2.*?#endif', '', dlight, flags=re.S)
        dlight = re.sub(r'//[^\n]*', '', dlight)
        sizes = {'vec3_t': 12, 'float': 4, 'int': 4}
        self.assertEqual(sum(sizes[d.split()[0]] for d in dlight.split(';') if d.strip()), LC.DLIGHT_BYTES)

    def test_each_effect_with_its_places_and_what_openmw_does(self):
        room_index(self.run, 'rhouse', "Seyda Neen, Arrille's House",
                   [light(64, (245, 140, 40), 0x53, (10, 20, 30))],
                   refs=[{'type': 'LIGH', 'number': 1, 'position': [10, 20, 30]}])
        lamps(self.run, [(-3, -2, 100.0, 200.0, 300.0, 223, 1, 1)])
        record, _rows = self.census()
        fx = record['effects']
        self.assertEqual(set(fx), set(LC.EFFECTS) | {LC.DARKENER_OUTDOORS})
        still = fx[LC.BAKED_STILL]
        self.assertEqual((still['count'], still['cells']), (1, 1))
        sample = still['samples'][0]
        self.assertEqual((sample['map'], sample['cell'], sample['id'], sample['position'], sample['side']),
                         ('rhouse', "Seyda Neen, Arrille's House", 'light_com_candle_02', [10.0, 20.0, 30.0],
                          'interior'))
        self.assertIn('lightcontroller.cpp', still['openmw'])
        self.assertEqual(still['openmw_commit'], LC.OPENMW_COMMIT)
        dark = fx[LC.DARKENER_OUTDOORS]
        self.assertEqual(dark['count'], 1)
        self.assertEqual(dark['samples'][0]['map'], 'exterior cell -3,-2')
        self.assertEqual(fx[LC.RADIUS_NOT_USED]['samples'][0]['radius'], 223)
        text = LC.markdown(record)
        self.assertIn('### %s: sample places' % LC.BAKED_STILL, text)

    def test_every_light_of_a_home_as_its_own_dynamic_light(self):
        self.assertEqual(LC.as_dynamic(3, 0)['over_slots'], 0)
        many = LC.as_dynamic(40, 2)
        self.assertEqual(many['slots_free'], LC.MAX_DLIGHTS - LC.PLAYER_TORCH - 2)
        self.assertEqual(many['over_slots'], 40 - many['slots_free'])
        self.assertEqual(many['added_bytes'], many['over_slots'] * LC.DLIGHT_BYTES)
        self.assertEqual(many['lamp_route_bytes'], 40 * (LC.LAMP_BYTES + LC.LAMP_LINK_BYTES))
        self.assertEqual(LC.as_dynamic(10, 99)['slots_free'], LC.MAX_DLIGHTS - 1 - LC.CARRIED_LIGHTS_MAX)
        record, _rows = self.census()
        homes = record['homes']
        self.assertEqual(len(homes['costliest']), min(LC.COSTLIEST, homes['count']))
        self.assertIn('as_dynamic', homes['rows'][0])

    def test_the_unified_tracker_figures_and_row(self):
        record, _rows = self.census()
        record['run']['name'] = '2026_12_23_v0.0.76-dev2_full-v0.0.76-dev2-try2_84e7854'
        figures = LC.tracker_figures(record)
        self.assertEqual(figures['build'], 'v0.0.76-dev2 (84e7854)')
        self.assertEqual(figures['measured']['placed'], record['totals']['all']['original'])
        self.assertEqual(figures['measured']['missing'], record['totals']['all']['missing'])
        self.assertTrue(all(isinstance(v, int) for v in figures['measured'].values()))
        self.assertIn('in a room the build made no light bake input for', [g['what'] for g in figures['gaps']])
        import complete_game as CG
        row = CG.light_record(figures)
        self.assertEqual(row['state'], 'partial')
        self.assertEqual(row['source'], {'tracker': 'lights', 'ref': 'census'})
        self.assertEqual(row['measured'], figures['measured'])
        schema = json.loads(CG.SCHEMA.read_text(encoding='utf-8'))
        self.assertEqual(CG.validate(dict(key=CG.LIGHTS_KEY, todo=CG.zero(), **row), schema['$defs']['feature'],
                                     schema), [])
        clean = dict(figures, gaps=[], measured={k: (v if k in ('placed', 'giving_light', 'ours', 'homes',
                                                                 'home_light_bytes', 'off') else 0)
                                                 for k, v in figures['measured'].items()})
        self.assertEqual(CG.light_record(clean)['state'], 'not-checked')     # never plays: a census is no play
        self.assertEqual(CG.light_record(clean, ['SOME-FAULT-76'])['state'], 'partial')
        # the row exists only with the figures file in the tree; a release before v0.0.76 refuses its tracker name
        figures_file = Path(self.tmp.name) / 'light-sources.json'
        LC.write_tracker(record, figures_file)
        with mock.patch.object(CG, 'LIGHTS', figures_file):
            self.assertIn(CG.LIGHTS_KEY, CG.tracker_records())
        with mock.patch.object(CG, 'LIGHTS', Path(self.tmp.name) / 'none.json'):
            self.assertNotIn(CG.LIGHTS_KEY, CG.tracker_records())
        old = json.loads((ROOT / 'tests' / 'compat_v0.0.72_complete_game.schema.json').read_text(encoding='utf-8'))
        self.assertNotIn('lights', old['$defs']['tracker']['enum'])

    def test_a_home_by_name_and_by_bed_and_never_a_public_place(self):
        facts = {'people': {'nine'}, 'beds': ['nine']}
        self.assertEqual(LC.is_home("Seyda Neen, Arrille's House", None), (True, 'name'))
        self.assertEqual(LC.is_home('Balmora, Nine-toes', facts), (True, 'bed'))
        self.assertEqual(LC.is_home('Balmora, Fighters Guild', facts), (False, None))
        self.assertEqual(LC.is_home('Balmora, Nine-toes', {'people': set(), 'beds': ['nine']}), (False, None))


if __name__ == '__main__':
    unittest.main()
