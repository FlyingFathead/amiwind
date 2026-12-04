# SPDX-License-Identifier: GPL-3.0-only
"""The world object parity census (tools/world_parity.py, WORLD-OBJECT-PARITY-SWEEP-72): every placed reference of every
kind against the routes a build carries it by, and the reason class of each one it leaves out, judged on a small
fixture with one reference per reason class; the tally, the page, the water rooms, the run readers of the door table and
the narrower censuses' findings; the builder's report step after a passed full image (never failing a build) and its
numbers in the build summary (tools/build_digest.py)."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_digest  # noqa: E402
import world_parity as wp  # noqa: E402
from ref_identity import file_index  # noqa: E402

ROOM, BSP_ROOM, GONE_ROOM, LAVA_ROOM = 7, 8, 9, 10


def ref(reference, tag, ident, model='m\\x.nif', master='Morrowind.esm', cell='', grid=None, key=None, **more):
    interior = grid is None
    if key is None and not interior:
        key = 0x80000000 | (grid[0] + 2048) << 12 | (grid[1] + 2048)
    out = {'reference': reference, 'master': master, 'cell': cell, 'grid': grid, 'interior': interior,
           'presented': False, 'key': key, 'id': ident, 'tag': tag, 'kind': wp.kind_of(tag, model), 'model': model,
           'position': [1.0, 2.0, 3.0], 'load_door': False}
    out.update(more)
    return out


def fixture():
    refs = [
        # carried: a CHIM piece outdoors, a room placement, a placed list row, an actor table row, a bake
        ref(1, 'STAT', 'ex_rock_01', 'ter\\ex_rock_01.nif', grid=[0, 0]),
        ref(2, 'STAT', 'in_wall_01', 'i\\in_wall_01.nif', cell='Room A', key=ROOM),
        ref(3, 'MISC', 'misc_cup', 'm\\misc_cup.nif', cell='Room A', key=ROOM),
        ref(4, 'CREA', 'rat', 'r\\rat.nif', grid=[0, 0]),
        ref(5, 'STAT', 'in_shelf', 'i\\in_shelf.nif', cell='Ship', key=BSP_ROOM),
        # nothing to draw in the original
        ref(10, 'STAT', 'northmarker', '', cell='Room A', key=ROOM),
        ref(11, 'ACTI', 'travel_marker_x', 'marker_travel.nif', grid=[0, 0]),
        ref(12, 'STAT', 'no_model_static', '', grid=[0, 0]),
        # missing, one per reason class
        ref(20, 'STAT', 'bm_rock', 'bm\\rock.nif', master='Bloodmoon.esm', grid=[-20, 20]),
        ref(21, 'STAT', 'in_wall_01', 'i\\in_wall_01.nif', cell='Nowhere'),
        ref(22, 'STAT', 'in_wall_01', 'i\\in_wall_01.nif', cell='Gone Room', key=GONE_ROOM),
        ref(23, 'STAT', 'ex_rock_01', 'ter\\ex_rock_01.nif', grid=[5, 5]),
        ref(24, 'NPC_', 'nobody', '', grid=[0, 0]),
        ref(25, 'MISC', 'misc_bowl', 'm\\misc_bowl.nif', cell='Room A', key=ROOM),
        ref(26, 'NPC_', 'guard', '', cell='Room A', key=ROOM),
        ref(27, 'ACTI', 'in_lava_256', 'i\\in_lava_256.nif', cell='Room A', key=ROOM),
        ref(28, 'STAT', 'ex_unique', 'x\\unique.nif', grid=[0, 0]),
        ref(29, 'LIGH', 'light_lantern', 'l\\lantern.nif', grid=[0, 0]),
        ref(30, 'STAT', 'ex_rock_01', 'ter\\ex_rock_01.nif', grid=[0, 0]),
        ref(31, 'ACTI', 'active_bubbles00', 'a\\bubbles.nif', cell='Room A', key=ROOM),
        ref(32, 'LIGH', 'blue coast ref 1024', '', grid=[0, 0]),
        # a lava pool drawn as its room's liquid
        ref(43, 'ACTI', 'in_lava_1024', 'i\\in_lava_1024.nif', cell='Lava Cave', key=LAVA_ROOM),
        # in the build, not usable: a load door without a door row, an item a census finds not takeable
        ref(40, 'DOOR', 'ex_door', 'd\\door.nif', grid=[0, 0], load_door=True),
        ref(41, 'MISC', 'misc_plate', 'm\\misc_plate.nif', cell='Room A', key=ROOM),
        ref(42, 'LIGH', 'light_lantern', 'l\\lantern.nif', cell='Room A', key=ROOM),
    ]
    run = {'routes': {1: {'CHIM piece'}, 2: {'room placement'}, 3: {'placed list'}, 4: {'actor table'},
                      40: {'CHIM piece'}, 41: {'placed list'}, 42: {'room placement', 'map entity'}},
           'unspawnable': {24}, 'masters_built': {file_index('Morrowind.esm'), file_index('Tribunal.esm')},
           'rooms': {ROOM: 'chim', BSP_ROOM: 'bsp', LAVA_ROOM: 'chim'}, 'doors': set(),
           'usable': {41: ['item census: its row does not take it (action N)']}, 'liquids': {LAVA_ROOM: (0, 5)},
           'facts': {'pieces': 2}}
    return refs, run


class JudgeTests(unittest.TestCase):
    def setUp(self):
        self.refs, self.run = fixture()
        wp.judge(self.refs, self.run)
        self.by = {p['reference']: p for p in self.refs}

    def state(self, n):
        p = self.by[n]
        return p['state'], p.get('reason')

    def test_every_route_puts_a_reference_in_the_build(self):
        for n in (1, 2, 3, 4, 5, 40, 41, 42, 43):
            self.assertEqual(self.by[n]['state'], 'in build', n)
        self.assertEqual(self.by[5]['routes'], ['room bake'])
        self.assertEqual(self.by[43]['routes'], ['room liquid'])
        self.assertEqual(self.by[42]['routes'], ['map entity', 'room placement'])

    def test_what_the_original_does_not_draw_is_not_missing(self):
        self.assertEqual(self.state(10), ('nothing to draw', 'editor marker'))
        self.assertEqual(self.state(11), ('nothing to draw', 'editor marker'))
        self.assertEqual(self.state(12), ('nothing to draw', 'no model in the original'))

    def test_each_reason_class_in_its_order(self):
        want = {
            20: 'its master is not read by this build',
            21: 'its room is not in the room number table',
            22: 'its room is not in the build',
            23: 'nothing of its exterior cell is in the build',
            24: 'npc: its actor table row names a base the engine cannot spawn (no model)',
            25: 'item: the interior converter defers it to the placed item list, which has no row of it',
            26: "npc: the interior converter defers it to the room's actors, and its room has no actor row of it",
            27: 'interior lava pool: its room has no lava faces',
            28: 'exterior static: its model is carried nowhere in the build (not converted)',
            30: 'exterior static: carried by no table of the build',
            31: 'interior effect activator (waterfall, mist, steam, smoke, bubbles, particles): the interior converter '
                'leaves it out',
            32: 'exterior light with no model (a light source only): no table of the build carries it',
        }
        for n, reason in want.items():
            self.assertEqual(self.state(n), ('missing', reason), n)

    def test_a_light_whose_model_the_build_carries_elsewhere_is_carried_by_no_table(self):
        self.assertEqual(self.state(29), ('missing', 'exterior light: carried by no table of the build'))

    def test_usable_answers_of_a_reference_in_the_build(self):
        self.assertEqual(self.by[40]['usable'], ['a load door with no row in the door table: it takes the player '
                                                 'nowhere'])
        self.assertEqual(self.by[41]['usable'], ['item census: its row does not take it (action N)'])
        self.assertNotIn('usable', self.by[1])

    def test_the_tally_and_its_page(self):
        t = wp.tally(['Morrowind.esm'], self.refs, {'pieces': 2}, '/runs/r1', None, 0, 1.5)
        total = {c: sum(v[c] for v in t['totals']['all'].values()) for c in ('placed', 'in build', 'nothing to draw',
                                                                             'missing', 'not usable')}
        self.assertEqual(total, {'placed': len(self.refs), 'in build': 9, 'nothing to draw': 3, 'missing': 13,
                                 'not usable': 2})
        self.assertEqual(sum(v['count'] for v in t['reasons'].values()), 13)
        self.assertEqual(len(t['missing']), 13)
        row = next(m for m in t['missing'] if m['reference'] == 23)
        self.assertEqual((row['cell'], row['id'], row['position'], row['side']), ('5,5', 'ex_rock_01',
                                                                                 [1.0, 2.0, 3.0], 'exterior'))
        self.assertEqual(t['routes']['static'], {'CHIM piece': 1, 'room placement': 1, 'room bake': 1})
        self.assertEqual(t['run']['name'], 'r1')
        counts = [v['count'] for v in t['reasons'].values()]
        self.assertEqual(counts, sorted(counts, reverse=True))
        page = wp.markdown(t)
        self.assertIn('| static | ', page)
        self.assertIn('### 1: its room is not in the build', page)
        self.assertIn('a load door with no row in the door table', page)
        self.assertTrue(any(re.match(r'\s+missing\s+1 \(1 cells\): its master', line) for line in wp.lines(t)))

    def test_kinds(self):
        self.assertEqual(wp.kind_of('STAT', 'f\\flora_tree_ac_01.nif'), 'flora')
        self.assertEqual(wp.kind_of('STAT', 'x\\ex_rock.nif'), 'static')
        self.assertEqual(wp.kind_of('CONT', 'f\\flora_bc_podplant_01.nif'), 'harvest plant')
        self.assertEqual(wp.kind_of('CONT', 'c\\com_chest_01.nif'), 'container')
        self.assertEqual(wp.kind_of('WEAP', 'w\\dagger.nif'), 'item')
        self.assertEqual(wp.kind_of('LEVC', ''), 'levelled creature')
        self.assertEqual(set(wp.kind_of(t, 'm\\x.nif') for t in wp.PLACEABLE) - set(wp.KINDS), set())


class RunReaderTests(unittest.TestCase):
    def test_water_rooms(self):
        w = wp.water_check({'pool room': 'Pool Room', 'dry room': 'Dry Room', 'unbuilt': 'Unbuilt'},
                           {'pool room': 1, 'dry room': 2, 'unbuilt': 3}, {1: 4, 2: 0})
        self.assertEqual(w, {'rooms': 2, 'with_water': 1, 'without': ['Dry Room']})

    def test_door_rows_and_the_censuses_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / 'doors.json').write_text(json.dumps({'rows': [{'reference': 1036}, {'reference': 2 << 22 | 5},
                                                                 {'kind': 'marker'}]}), encoding='utf-8')
            self.assertEqual(wp.door_rows(run / 'doors.json'), {1036, 2 << 20 | 5})
            (run / 'world-item-census-full.json').write_text(json.dumps({'failures': [
                {'reference': 7, 'gaps': ['its row does not take it (action 2)']}]}), encoding='utf-8')
            (run / 'container-census-full.json').write_text(json.dumps({'containers': [
                {'reference': 8, 'build': {'gaps': ['locked (level 40), no key']}},
                {'reference': 9, 'build': {'gaps': []}}]}), encoding='utf-8')
            self.assertEqual(wp.usable_gaps(run), {7: ['item census: its row does not take it (action N)'],
                                                   8: ['container census: locked (level N), no key']})

    def test_the_step_reports_and_never_raises(self):
        logged = []
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(wp.build_step(Path(tmp), '/no/data', log=logged.append))
            (Path(tmp) / 'image/boot/id1/maps').mkdir(parents=True)
            self.assertIsNone(wp.build_step(Path(tmp), '/no/data', log=logged.append))
        self.assertTrue(logged[0].startswith('World parity: skipped'))
        self.assertTrue(logged[-1].startswith('World parity: not made: '))


class BuilderTests(unittest.TestCase):
    def test_the_builder_runs_the_report_after_the_item_count(self):
        source = (ROOT / 'tools/build.py').read_text(encoding='utf-8')
        order = [source.index('        %s(args, run)' % name) for name in
                 ('container_count_step', 'world_item_count_step', 'world_parity_step', 'model_census_step')]
        self.assertEqual(order, sorted(order))
        body = source[source.index('def world_parity_step('):source.index('def model_census_step(')]
        self.assertIn('world_parity.build_step(run, args.data_files', body)
        self.assertIn("getattr(args, 'miniwind', False)", body)
        self.assertNotIn('raise', body)

    def test_the_summary_shows_the_numbers(self):
        record = {'schema': wp.SCHEMA, 'seconds': 80.0,
                  'totals': {'all': {'static': {'placed': 10, 'in build': 7, 'nothing to draw': 1, 'missing': 2,
                                                'not usable': 0},
                                     'light': {'placed': 4, 'in build': 1, 'nothing to draw': 0, 'missing': 3,
                                               'not usable': 1},
                                     'npc': {'placed': 0, 'in build': 0, 'nothing to draw': 0, 'missing': 0,
                                             'not usable': 0}}},
                  'reasons': {'exterior light: carried by no table of the build': {'count': 3},
                              'its room is not in the build': {'count': 2}}}
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            self.assertIsNone(build_digest.world_parity(run))
            (run / build_digest.PARITY).write_text(json.dumps(record), encoding='utf-8')
            parity = build_digest.world_parity(run)
            self.assertEqual(parity['missing'], 5)
            self.assertEqual(parity['reasons'][0], [3, 'exterior light: carried by no table of the build'])
            self.assertNotIn('npc', parity['kinds'])
            digest = build_digest.digest(run, receipt={'status': 'passed', 'steps': []}, previous=None)
            keys = [row['key'] for row in digest['needs_attention']]
            self.assertIn('world-parity:missing', keys)
            page = build_digest.markdown(digest)
            self.assertIn('## World object parity (world-parity.md)', page)
            self.assertIn('| light | 4 | 1 | 0 | 3 | 1 |', page)
            self.assertIn('- 3: exterior light: carried by no table of the build', page)


if __name__ == '__main__':
    unittest.main()
