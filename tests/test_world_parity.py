# SPDX-License-Identifier: GPL-3.0-only
"""The world object parity census (tools/world_parity.py, WORLD-OBJECT-PARITY-SWEEP-72): every placed reference of every
kind against the routes a build carries it by, and the reason class of each one it leaves out, judged on a small
fixture with one reference per reason class; the tally, the page, the water rooms, the run readers of the door table and
the narrower censuses' findings; the builder's report step after a passed full image (never failing a build) and its
numbers in the build summary (tools/build_digest.py)."""
import json
import math
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_digest  # noqa: E402
import world_parity as wp  # noqa: E402
from ref_identity import file_index  # noqa: E402

ROOM, BSP_ROOM, GONE_ROOM, LAVA_ROOM, DARK_ROOM = 7, 8, 9, 10, 11


def light(cls, radius=128):
    return {'class': cls, 'radius': radius}


# sprite frames (width, height, palette indexes): one with texels, one all hole (CENSUS-EFFECT-ROW-DRAWS-NOTHING-72)
FULL, EMPTY = (2, 2, bytes([1, 2, 3, 4])), (2, 2, bytes([wp.SPRITE_HOLE] * 4))


def efx_files(id1, designs, frames):
    """Write an image's effect table (world/efx.dat, world/efx.spr) with the builder's writer: DESIGNS (kind, look,
    first frame, frames[, variant]), FRAMES the sprite's."""
    from effect_kinds import efx_bytes
    table, sprite = efx_bytes([{'kind': d[0], 'look': d[1], 'frame0': d[2], 'frame_count': d[3], 'fps': 8,
                                'count': 4, 'rgb': (200, 200, 200), 'additive': False, 'width': 32.0, 'height': 0.0,
                                'centre': (0, 0, 0), 'rise': 10.0, 'life': 1.0, 'grow': 0.5, 'direction': (0, 0, 1),
                                'rate': 2.0, 'variant': d[4] if len(d) > 4 else 0} for d in designs], frames)
    (Path(id1) / 'world').mkdir(parents=True, exist_ok=True)
    (Path(id1) / wp.EFX_TABLE).write_bytes(table)
    (Path(id1) / wp.EFX_SPRITE).write_bytes(sprite)


def sprite_file(path, frames):
    """Write a Quake sprite of FRAMES at PATH with the glow's sprite writer (single frames, each its own size)."""
    from ghostfence_effects import sprite_bytes
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(sprite_bytes(frames))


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
        ref(32, 'LIGH', 'blue coast ref 1024', '', grid=[0, 0], position=[9.0, 9.0, 9.0], light=light('pure_light')),
        # light sources with no model (LIGHT-SOURCES-NO-MODEL-NOT-CARRIED-72): a room's light bake uses the first by
        # reference and the second by its moved position; the lamp table outdoors the third; the darkener outdoors and
        # the light of a room whose bake has no light at all are not lit; an off light gives none in the original
        ref(33, 'LIGH', 'bc mushroom 128', '', cell='Room A', key=ROOM, light=light('glow_plant')),
        ref(34, 'LIGH', 'blue water ref 256', '', cell='Room A', key=ROOM, position=[10.0, 20.0, 30.0],
            light=light('pure_light')),
        ref(35, 'LIGH', 'blue coast ref 1024', '', grid=[0, 0], position=[5.0, 6.0, 7.0], light=light('pure_light')),
        ref(36, 'LIGH', 'dark_256', '', grid=[0, 0], light=light('negative', 256)),
        ref(37, 'LIGH', 'bc mushroom 64', '', cell='Dark Cave', key=DARK_ROOM, light=light('glow_plant', 64)),
        ref(38, 'LIGH', 'light_unlit', '', grid=[0, 0], light=light('off')),
        # a lava pool drawn as its room's liquid; a molten pool not named lava (Sotha Sil's hot oil: its script hurts an
        # actor standing on it, the builder's own rule) the same
        ref(43, 'ACTI', 'in_lava_1024', 'i\\in_lava_1024.nif', cell='Lava Cave', key=LAVA_ROOM),
        ref(48, 'ACTI', 'act_hot_oil_512', 'i\\act_hot_oil_512.nif', cell='Lava Cave', key=LAVA_ROOM, molten=True),
        # outdoors (CENSUS-LAVA-ROUTE-MISSED-72): a lava pool the frame carves into its ground as lava liquid, one no
        # area's pool table names; an effect emitter its area keeps in its emitter table, a waterfall drawn by its model
        ref(44, 'ACTI', 'in_lava_1024', 'i\\in_lava_1024.nif', grid=[0, 0]),
        ref(45, 'ACTI', 'in_lava_256', 'i\\in_lava_256.nif', grid=[0, 0]),
        ref(46, 'ACTI', 'volcano_steam', 'x\\ex_volcano_steam.nif', grid=[0, 0]),
        ref(47, 'ACTI', 'ex_vivec_waterfall_01', 'x\\ex_vivec_waterfall_01.nif', grid=[0, 0]),
        # in the build, not usable: a load door without a door row, an item a census finds not takeable
        ref(40, 'DOOR', 'ex_door', 'd\\door.nif', grid=[0, 0], load_door=True),
        ref(41, 'MISC', 'misc_plate', 'm\\misc_plate.nif', cell='Room A', key=ROOM),
        ref(42, 'LIGH', 'light_lantern', 'l\\lantern.nif', cell='Room A', key=ROOM),
    ]
    run = {'routes': {1: {'CHIM piece'}, 2: {'room placement'}, 3: {'placed list'}, 4: {'actor table'},
                      40: {'CHIM piece'}, 41: {'placed list'}, 42: {'room placement', 'map entity'},
                      44: {'terrain liquid'}, 47: {'CHIM piece'}},
           'emitters': {46: 'effect emitter'},
           'unspawnable': {24}, 'masters_built': {file_index('Morrowind.esm'), file_index('Tribunal.esm')},
           'rooms': {ROOM: 'chim', BSP_ROOM: 'bsp', LAVA_ROOM: 'chim', DARK_ROOM: 'chim'}, 'doors': set(),
           'usable': {41: ['item census: its row does not take it (action N)']}, 'liquids': {LAVA_ROOM: (0, 5)},
           # the light bakes (light_bakes): Room A's index moved its cell by +100 x; its lantern (42) and its mushroom
           # (33) are named by reference, the meshless water light only by its moved position
           'lights': {'room_refs': {33, 42}, 'rooms': {'room a': [([(110.0, 20.0, 30.0)], [(33, (101.0, 2.0, 3.0))])],
                                                       'dark cave': [([], [])]},
                      'room_lights': {'room a': 3, 'dark cave': 0}, 'lamps': {(0, 0): {(5.0, 6.0, 7.0)}},
                      'room_indexes': 2},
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
        for n in (1, 2, 3, 4, 5, 33, 34, 35, 40, 41, 42, 43, 44, 47, 48):
            self.assertEqual(self.by[n]['state'], 'in build', n)
        self.assertEqual(self.by[5]['routes'], ['room bake'])
        self.assertEqual(self.by[43]['routes'], ['room liquid'])
        self.assertEqual(self.by[48]['routes'], ['room liquid'])
        self.assertEqual(self.by[42]['routes'], ['map entity', 'room placement'])

    def test_the_outdoor_lava_pools_are_the_grounds_liquid(self):
        # CENSUS-LAVA-ROUTE-MISSED-72: the frames carve the outdoor pools into their ground as lava liquid; a pool no
        # area's pool table names is missing for that reason
        self.assertEqual(self.by[44]['routes'], ['terrain liquid'])
        self.assertEqual(self.state(45), ('missing', "exterior lava pool: no frame carves it into its ground as lava "
                                                     "liquid (no area's pool table names it), and no table carries it "
                                                     "as a model"))
        t = wp.tally(['Morrowind.esm'], self.refs)
        self.assertEqual(t['lava_outdoors'], {'0,0': [2, 1]})
        page = wp.markdown(dict(t, run={'name': 'r1', 'terrain_liquid': {
            'pools': 1, 'frame_pools': 2, 'receipt_pools': 2, 'checked': True, 'cells_differ': []}}))
        self.assertIn('## Lava outdoors', page)
        self.assertIn('| 0,0 | 2 | 1 |', page)

    def test_the_effect_activators_and_their_emitter_table(self):
        self.assertEqual(self.state(46), ('missing', "exterior effect activator (waterfall, mist, steam, smoke, bubbles, "
                                                     "particles): an effect emitter (particles only, no drawn shape), "
                                                     "kept in its area's emitter table, which nothing draws yet"))
        self.assertEqual(self.by[47]['routes'], ['CHIM piece'])
        effects = wp.tally(['Morrowind.esm'], self.refs)['effects']
        self.assertEqual({side: {v: row['count'] for v, row in verdicts.items()} for side, verdicts in effects.items()},
                         {'exterior': {"an effect emitter (particles only, no drawn shape), kept in its area's emitter "
                                       "table, which nothing draws yet": 1, 'drawn by its model: CHIM piece': 1},
                          'interior': {'the interior converter leaves it out': 1}})
        self.assertEqual(effects['exterior']['drawn by its model: CHIM piece']['models'],
                         {'x/ex_vivec_waterfall_01.nif': 1})
        # a lava pool is the liquid routes', never an effect
        self.assertFalse(wp.effect_activator(self.by[44]))

    def test_the_engines_effect_tables_carry_their_emitters(self):
        # CENSUS-EFFECT-TABLES-MISSED-72: an outdoor steam emitter the smoke table has a row of at its own place (the
        # measured rows sit 0.1 from their placement) is drawn; a row elsewhere, in another cell or for a room's
        # emitter is not; the glow table carries by reference, with the image's switch as a usable note
        refs, run = fixture()
        run['smoke'] = {(0, 0): [(1.1, 2.0, 3.0), (50.0, 2.0, 3.0)], (1, 0): [(1.0, 2.0, 3.0)]}
        run['smoke_draws'] = (wp.DRAWS_ALL, None)
        wp.judge(refs, run)
        by = {p['reference']: p for p in refs}
        self.assertEqual((by[46]['state'], by[46]['routes']), ('in build', [wp.SMOKE_TABLE]))
        self.assertEqual(wp.effect_verdict(by[46]), 'drawn by an effect table: smoke table')
        self.assertEqual(by[31]['state'], 'missing')            # the room's bubbles at the same numbers
        # the waterfall at the same place is drawn by its model: without the models' emitters, the row at its origin
        # cannot be told to be its own and is not credited to it
        self.assertEqual(by[47]['routes'], ['CHIM piece'])
        self.assertNotIn('smoke_kinds', by[47])
        far = dict(by[46], position=[10.0, 2.0, 3.0])
        self.assertFalse(wp.smoke_row_at(far, run['smoke']))
        self.assertFalse(wp.smoke_row_at(dict(by[46], position=[1.0, 2.0, 3.0]), {(1, 0): [(1.0, 2.0, 3.0)]}))
        refs, run = fixture()
        run['routes'][46] = {wp.GLOW_TABLE}
        run['usable'][46] = [wp.GLOW_OFF]
        wp.judge(refs, run)
        by = {p['reference']: p for p in refs}
        self.assertEqual((by[46]['state'], by[46]['usable']), ('in build', [wp.GLOW_OFF]))
        self.assertEqual(wp.effect_verdict(by[46]), 'drawn by an effect table: glow table (%s)' % wp.GLOW_OFF)
        effects = wp.tally(['Morrowind.esm'], refs)['effects']
        self.assertEqual(effects['exterior']['drawn by an effect table: glow table (%s)' % wp.GLOW_OFF]['count'], 1)

    def test_the_effect_rows_and_the_effect_table_draw_the_effects(self):
        # EFFECT-ACTIVATORS-DRAWN-72: a room's effect row (its bubbles) and the outdoor effect placement table (a
        # waterfall's mist) put an effect activator in the build as an effect verdict. A sheet model (a lava vent) whose
        # only route is its emitter's row stays missing: the original draws its sheet, which the row is not; its reason
        # is the sheet's fine dressing reason with the row named. A sheet with no route at all has the dressing's reason
        refs, run = fixture()
        refs += [ref(50, 'ACTI', 'terrain_lava_ventlg', 'x\\terrain_lava_ventlg.nif', cell='Room A', key=ROOM),
                 ref(51, 'ACTI', 'ex_vivec_waterfall_01', 'x\\ex_vivec_waterfall_01.nif', cell='Room A', key=ROOM),
                 ref(52, 'ACTI', 'ex_waterfall_mist_01', 'x\\ex_waterfall_mist_01.nif', grid=[0, 0]),
                 ref(53, 'ACTI', 'furn_dwrv_steam_00', 'f\\furn_dwrv_steam_00.nif', cell='Room A', key=ROOM)]
        run['routes'].update({31: {wp.EFFECT_ROW}, 50: {wp.EFFECT_ROW}, 52: {wp.EFFECT_TABLE},
                              53: {wp.EFFECT_ROW, 'room placement'}})
        run['usable'][52] = [wp.EFX_OFF]
        run['dressing'] = {'method': 'dressing', 'refs': {50: ('room a', 'large', False), 51: ('room a', 'large', True)}}
        wp.judge(refs, run)
        by = {p['reference']: p for p in refs}
        self.assertEqual((by[31]['state'], by[31]['routes']), ('in build', [wp.EFFECT_ROW]))
        self.assertEqual(wp.effect_verdict(by[31]), 'drawn by an effect table: effect row')
        self.assertEqual((by[52]['state'], by[52]['routes'], by[52]['usable']), ('in build', [wp.EFFECT_TABLE],
                                                                                 [wp.EFX_OFF]))
        self.assertEqual(wp.effect_verdict(by[52]), 'drawn by an effect table: effect table (%s)' % wp.EFX_OFF)
        effect = 'interior effect activator (waterfall, mist, steam, smoke, bubbles, particles): its drawn sheet, '
        self.assertEqual((by[50]['state'], by[50]['routes'], by[50]['emitter_row']),
                         ('missing', [], 'its emitter drawn as an effect row'))
        self.assertEqual(by[50]['reason'], effect + "left out by its room's budget (a large room); its emitter drawn "
                                                    "as an effect row")
        self.assertEqual((by[51]['state'], by[51]['reason']), ('missing', effect + 'carried by the CHIM rooms stage, '
                                                                          'but in no room record of the image'))
        # a sheet the room carries as a placement is drawn by its model, its row beside it
        self.assertEqual((by[53]['state'], by[53]['routes']), ('in build', [wp.EFFECT_ROW, 'room placement']))
        self.assertEqual(wp.effect_verdict(by[53]), 'drawn by its model: effect row, room placement')
        self.assertTrue(wp.sheet_model(by[53]) and wp.sheet_model(by[51]))
        self.assertFalse(wp.sheet_model(by[31]) or wp.sheet_model(by[52]))
        effects = wp.tally(['Morrowind.esm'], refs)['effects']
        self.assertEqual(effects['interior']['drawn by an effect table: effect row']['count'], 1)
        self.assertEqual(effects['exterior']['drawn by an effect table: effect table (%s)' % wp.EFX_OFF]['count'], 1)
        # judged again with the room's method deferred: the sheet's reason follows it, the row still named
        run['dressing']['method'] = 'deferred'
        wp.judge(refs, run)
        self.assertEqual(by[50]['reason'], effect + 'left out (method deferred); its emitter drawn as an effect row')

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
            32: 'exterior light with no model (a light source only): the lamp table does not carry it',
            36: "exterior light with no model (a light source only): the lamp table carries no darkener (the engine's "
                "lights outdoors only add light)",
            37: "interior light with no model (a light source only): its room's light bake has no light at all",
        }
        for n, reason in want.items():
            self.assertEqual(self.state(n), ('missing', reason), n)

    def test_the_light_bakes_carry_the_light_sources(self):
        # LIGHT-SOURCES-NO-MODEL-NOT-CARRIED-72: the per-light table, read from the bakes' own inputs
        self.assertEqual(self.by[33]['routes'], ['room light bake'])        # by reference
        self.assertEqual(self.by[34]['routes'], ['room light bake'])        # by its position, moved back by 100 x
        self.assertEqual(self.by[35]['routes'], ['lamp table'])
        self.assertEqual(self.state(38), ('nothing to draw',
                                          'a light with no model that is off in the original (it gives no light)'))
        # a light with a model keeps its own routes; the table names the bake that lights with it as well
        self.assertEqual((self.by[42]['routes'], self.by[42]['bake']), (['map entity', 'room placement'],
                                                                        'room light bake'))
        self.assertIsNone(self.by[29]['bake'])
        t = wp.tally(['Morrowind.esm'], self.refs)
        self.assertEqual(t['lights']['counts'], {
            'exterior with a model': {'not lit': 1},
            'exterior with no model': {'lamp table': 1, 'not lit': 1, 'darkener, not lit': 1, 'off in the original': 1},
            'interior with a model': {'room light bake': 1},
            'interior with no model': {'room light bake': 2, 'not lit': 1}})
        rows = {r[0]: dict(zip(t['lights']['columns'], r)) for r in t['lights']['rows']}
        self.assertEqual(len(rows), 9)
        self.assertEqual((rows[34]['bake'], rows[34]['mesh'], rows[34]['class'], rows[34]['state']),
                         ('room light bake', 0, 'pure_light', 'in build'))
        page = wp.markdown(t)
        self.assertIn('## Light sources and the light bakes', page)
        self.assertIn('| interior with no model | room light bake | 2 |', page)
        self.assertTrue(any(line.startswith('  lights, interior with no model: room light bake 2')
                            for line in wp.lines(t)))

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
        self.assertEqual(total, {'placed': len(self.refs), 'in build': 15, 'nothing to draw': 4, 'missing': 17,
                                 'not usable': 2})
        self.assertEqual(sum(v['count'] for v in t['reasons'].values()), 17)
        self.assertEqual(len(t['missing']), 17)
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

    def test_the_light_bakes_are_read_from_the_run(self):
        # a room index (its "lighting" lights and its light references) and the image's lamp table
        from light_sources import LAMP_ROW
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            index = run / 'chim-room-batches/scene/area-work/ri0001/source/scenery-index.json'
            index.parent.mkdir(parents=True)
            index.write_text(json.dumps({
                'cell': 'Room A',
                'lighting': {'ambient': [10, 10, 10], 'lights': [
                    {'radius': 128, 'color': [255, 200, 100], 'flags': 0, 'position': [101.0, 2.0, 3.0]},
                    {'radius': 256, 'color': [100, 100, 255], 'flags': 0, 'position': [110.0, 20.0, 30.0]}]},
                'references': [{'number': 33, 'type': 'LIGH', 'position': [101.0, 2.0, 3.0]},
                               {'number': 50, 'type': 'STAT', 'position': [110.0, 20.0, 30.0]}]}), encoding='utf-8')
            lamps = run / 'image/boot/id1' / wp.LAMPS
            lamps.parent.mkdir(parents=True)
            lamps.write_bytes(b'AWL1' + struct.pack('<I', 2) + LAMP_ROW.pack(0, 0, 5.0, 6.0, 7.0, 1024, 6, 2) +
                              LAMP_ROW.pack(-2, -9, -11739.0, -70195.25, 385.375, 256, 1, 1))
            got = wp.light_bakes(run, jobs=1)
        self.assertEqual(got['room_refs'], {33})
        self.assertEqual(got['rooms'], {'room a': [([(110.0, 20.0, 30.0)], [(33, (101.0, 2.0, 3.0))])]})
        self.assertEqual((got['room_lights'], got['room_indexes']), ({'room a': 2}, 1))
        self.assertEqual(got['lamps'], {(0, 0): {(5.0, 6.0, 7.0)}, (-2, -9): {(-11739.0, -70195.2, 385.4)}})

    def test_the_area_tables_of_the_chim_stores(self):
        # CENSUS-LAVA-ROUTE-MISSED-72: the pools each area's source stage turned into lava liquid, by reference, for the
        # areas the store receipt names, checked by source cell against the receipt's lava cells; the emitter tables
        hull = [[100.0, 100.0], [300.0, 100.0], [300.0, 300.0], [100.0, 300.0]]
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            store = run / 'chim-world'
            (store / 'chim').mkdir(parents=True)
            (store / 'chim-receipt.json').write_text(json.dumps({
                'areas': ['a1', 'a2', 'a3'], 'lava': {'mode': 'quake', 'pools': 2, 'cells': {'0,0': 2}}}),
                encoding='utf-8')
            for area in ('a1', 'a2'):           # two frames reach the same pool; a3 has no pool table in the run
                (store / 'work' / area).mkdir(parents=True)
                (store / 'work' / area / wp.AREA_POOLS).write_text(json.dumps({'mode': 'quake', 'pools': [
                    {'reference': 2 << 22 | 44, 'id': 'in_lava_1024', 'hull': hull, 'top': 256.0}]}), encoding='utf-8')
            (store / 'work/a1' / wp.AREA_EMITTERS).write_text(json.dumps({'emitters': [
                {'reference': 46, 'kind': 'effect emitter'}, {'reference': 48, 'kind': 'sound emitter'}]}),
                encoding='utf-8')
            worlds = wp.chim_worlds(run, {})
            self.assertEqual(worlds, [str(store)])
            got = wp.area_tables(worlds)
            self.assertEqual(got['pools'], {2 << 20 | 44: ['chim-world/a1', 'chim-world/a2']})
            self.assertEqual(got['emitters'], {46: 'effect emitter', 48: 'sound emitter'})
            liquid = got['liquid']
            self.assertEqual((liquid['pools'], liquid['frame_pools'], liquid['receipt_pools'], liquid['checked'],
                              liquid['areas'], liquid['areas_without_pool_table']), (1, 2, 2, True, 3, 1))
            # a receipt that counts a pool no area table names is not checked, and says where
            (store / 'chim-receipt.json').write_text(json.dumps({
                'areas': ['a1', 'a2'], 'lava': {'mode': 'quake', 'pools': 3, 'cells': {'0,0': 2, '1,0': 1}}}),
                encoding='utf-8')
            liquid = wp.area_tables(worlds)['liquid']
            self.assertFalse(liquid['checked'])
            self.assertEqual(liquid['cells_differ'], ['chim-world 1,0: 1 in the receipt, 0 in the area tables'])

    def test_the_effect_tables_of_the_image(self):
        # CENSUS-EFFECT-TABLES-MISSED-72: the engine's smoke rows by cell and place, the glow rows by reference (the
        # merged master's form), and the image's switch of the glow
        with tempfile.TemporaryDirectory() as tmp:
            id1 = Path(tmp)
            self.assertEqual(wp.effect_tables(id1), {'smoke': {}, 'glow': set(), 'glow_on': True, 'places': set(),
                                                     'efx_on': True, 'smoke_rows': 0, 'glow_rows': 0, 'place_rows': 0,
                                                     'place_kinds': {}, 'glow_frames': {}})
            (id1 / 'world').mkdir()
            (id1 / wp.SMOKE_PATH).write_bytes(b'AWS1' + struct.pack('<I', 2) + b''.join(
                wp.SMOKE_ROW.pack(cx, cy, x, y, z, 64, 48, 20, 30, 200, 200, 200, 2)
                for cx, cy, x, y, z in ((0, 0, 1.0, 2.0, 3.0), (-1, 2, -100.5, 16400.0, 50.0))))
            (id1 / wp.GLOW_PATH).write_bytes(b'AWG1' + struct.pack('<I', 2) + b''.join(
                wp.GLOW_ROW.pack(0, 0, 1.0, 2.0, 3.0, 64, 128, 0, 0, 8, 0, reference)
                for reference in (49, 2 << 22 | 5)))
            # EFFECT-ACTIVATORS-DRAWN-72: the outdoor effect placement table (the waterfalls' mist, the pavilion's
            # spray), by reference in the merged master's form, and the image's switch of the effects
            (id1 / wp.EFX_PLACES).write_bytes(b'AWXP' + struct.pack('<I', 3) + b''.join(
                wp.PLACE_ROW.pack(0, 0, 1.0, 2.0, 3.0, 1, 127, 0, 0, 1000, reference)
                for reference in (52, 2 << 22 | 6, 52)))
            (id1 / wp.GAME_CFG).write_text('aw_atmos 2\naw_glow 0\naw_efx 0\n', encoding='latin-1')
            got = wp.effect_tables(id1)
            self.assertEqual(got['smoke'], {(0, 0): [(1.0, 2.0, 3.0)], (-1, 2): [(-100.5, 16400.0, 50.0)]})
            self.assertEqual((got['glow'], got['glow_on'], got['smoke_rows'], got['glow_rows']),
                             ({49, 2 << 20 | 5}, False, 2, 2))
            self.assertEqual((got['places'], got['efx_on'], got['place_rows']), ({52, 2 << 20 | 6}, False, 2))
            # CENSUS-EFFECT-ROW-DRAWS-NOTHING-72: each placement row's kind and each glow row's width and frames, the
            # inputs of what the engine draws of them
            self.assertEqual(got['place_kinds'], {52: [1, 1], 2 << 20 | 6: [1]})
            self.assertEqual(got['glow_frames'], {49: [(64, 0, 8)], 2 << 20 | 5: [(64, 0, 8)]})
            (id1 / wp.GAME_CFG).write_text('aw_glow "1"\naw_efx 1\n', encoding='latin-1')
            got = wp.effect_tables(id1)
            self.assertEqual((got['glow_on'], got['efx_on']), (True, True))
            # a table of another magic is not read
            (id1 / wp.EFX_PLACES).write_bytes(b'AWXQ' + struct.pack('<I', 1) + wp.PLACE_ROW.pack(
                0, 0, 1.0, 2.0, 3.0, 1, 127, 0, 0, 1000, 52))
            self.assertEqual(wp.effect_tables(id1)['places'], set())

    def test_the_effect_rows_of_the_room_maps_are_a_route_of_their_own(self):
        # EFFECT-ACTIVATORS-DRAWN-72: a room map's aw_efx entity carries its reference by the effect row route, every
        # other entity by the map entity route; the image's effect placement table by the effect table route; aw_efx 0
        # in the image's default-game.cfg puts a usable note on both
        from unittest import mock
        import room_item_census as ric
        sources = {'pieces': [], 'room_placements': {}, 'outdoors': {}, 'placed': {}, 'args': {'--none': []},
                   'table': 'table', 'stores': [], 'masters_built': [0],
                   'rooms': {ROOM: {'kind': 'chim', 'map': 'room7.bsp', 'record': None,
                                    'entities': {31: ['aw_efx', 'aw_efx'], 42: ['light_torch', 'aw_efx'],
                                                 3: ['func_wall']},
                                    'efx': {31: [1, 1], 42: [3]}}}}
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            id1 = run / ric.IMAGE_ID1
            (id1 / 'world').mkdir(parents=True)
            # the effect table the rows are drawn with: a mist and a steam design, every frame holding texels
            efx_files(id1, [('mist', 'plume', 0, 2), ('steam', 'puffs', 2, 1)], [FULL, FULL, FULL])
            (id1 / wp.EFX_PLACES).write_bytes(b'AWXP' + struct.pack('<I', 1) + wp.PLACE_ROW.pack(
                0, 0, 1.0, 2.0, 3.0, 1, 127, 0, 0, 1000, 2 << 22 | 52))
            with mock.patch.object(ric, 'run_sources', return_value=sources):
                got = wp.run_routes(run, jobs=1)
                self.assertEqual(got['routes'], {31: {wp.EFFECT_ROW}, 42: {wp.EFFECT_ROW, 'map entity'},
                                                 3: {'map entity'}, 2 << 20 | 52: {wp.EFFECT_TABLE}})
                self.assertEqual(got['usable'], {})
                self.assertEqual((got['facts']['effect_place_rows'], got['facts']['efx_on'],
                                  got['facts']['effect_row_references']), (1, True, 2))
                (id1 / wp.GAME_CFG).write_text('aw_efx 0\n', encoding='latin-1')
                got = wp.run_routes(run, jobs=1)
        self.assertEqual(got['usable'], {31: [wp.EFX_OFF], 42: [wp.EFX_OFF], 2 << 20 | 52: [wp.EFX_OFF]})
        self.assertFalse(got['facts']['efx_on'])

    def test_an_object_cut_into_moving_parts_is_carried_by_its_parts(self):
        # CENSUS-MOVER-PARTS-MISSED-72: a room cuts a listed object (Akulakhan, the rope bridge) into one placement per
        # part, numbered from object_movers.MOVER_BASE; its track file beside the room record names each part's object
        # reference. An object whose parts the record places is carried by the room parts route; one whose part the
        # record does not place, or a track file of a room with no record in the run, carries nothing.
        from unittest import mock
        import room_item_census as ric
        from object_movers import MOVER_BASE, STILL, room_track_file
        akulakhan, bridge, stray = 197818, 197672, 555
        rows = [(MOVER_BASE, akulakhan, STILL, 0), (MOVER_BASE + 1, akulakhan, 0, 1), (MOVER_BASE + 2, bridge, 1, 1),
                (MOVER_BASE + 3, stray, 2, 1)]
        placed = {ric.stable_of_merged(MOVER_BASE + k) for k in range(3)} | {2}
        sources = {'pieces': [], 'outdoors': {}, 'placed': {}, 'args': {'--none': []}, 'table': 'table',
                   'stores': ['chimi'], 'masters_built': [0], 'room_placements': {ROOM: placed},
                   'rooms': {ROOM: {'kind': 'chim', 'map': 'room7.bsp', 'record': ('chimi', 'ri0007'), 'entities': {}},
                             DARK_ROOM: {'kind': 'chim', 'map': 'room11.bsp', 'record': ('chimi', 'ri0011'),
                                         'entities': {}}}}
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            rooms = run / 'chim-interiors/chimi/rooms'
            rooms.mkdir(parents=True)
            (rooms / 'ri0007.awt').write_bytes(room_track_file({}, rows))
            (rooms / 'ri0011.awt').write_bytes(room_track_file({}, [(MOVER_BASE, 777, STILL, 0)]))
            self.assertEqual(wp.room_stores(run, {}), {'chimi': run / 'chim-interiors/chimi'})
            with mock.patch.object(ric, 'run_sources', return_value=sources):
                got = wp.run_routes(run, jobs=1)
        self.assertEqual(got['routes'][akulakhan], {wp.ROOM_PARTS})
        self.assertEqual(got['routes'][bridge], {wp.ROOM_PARTS})
        self.assertNotIn(stray, got['routes'])
        self.assertNotIn(777, got['routes'])
        self.assertEqual(got['routes'][2], {'room placement'})
        self.assertEqual((got['facts']['room_part_objects'], got['facts']['room_parts']), (2, 3))
        # judged: both objects are in the build by their parts, not missing as "not converted"
        refs = [ref(akulakhan, 'ACTI', 'in_akulakhan00', 'i\\in_akulakhan00.nif', cell='Room A', key=ROOM),
                ref(bridge, 'ACTI', 'in_dagoth_bridge00', 'i\\in_dagoth_bridge00.nif', cell='Room A', key=ROOM)]
        wp.judge(refs, dict(fixture()[1], routes=got['routes']))
        self.assertEqual([(p['state'], p['routes']) for p in refs], [('in build', [wp.ROOM_PARTS])] * 2)

    def test_the_death_sparkles_are_an_effect_activator(self):
        # the first form's death sparkles (i\active_dag_port10.nif) are a particle effect: the census puts them in its
        # effects table with what carries them
        sparkles = ref(262018, 'ACTI', 'dagoth ur death sparkles', 'i\\active_dag_port10.nif', cell='Room A', key=ROOM)
        self.assertTrue(wp.effect_activator(sparkles))
        self.assertFalse(wp.sheet_model(sparkles))

    def test_the_step_reports_and_never_raises(self):
        logged = []
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(wp.build_step(Path(tmp), '/no/data', log=logged.append))
            (Path(tmp) / 'image/boot/id1/maps').mkdir(parents=True)
            self.assertIsNone(wp.build_step(Path(tmp), '/no/data', log=logged.append))
        self.assertTrue(logged[0].startswith('World parity: skipped'))
        self.assertTrue(logged[-1].startswith('World parity: not made: '))


class EffectDrawTests(unittest.TestCase):
    """CENSUS-EFFECT-ROW-DRAWS-NOTHING-72: an effect route carries a reference only when what the engine draws of its rows
    holds texels over the life a row emits; the smoke table is matched at the place of the model's own emitters; the
    particle emitters no route draws are a usable gap of their own."""

    def test_what_each_effect_route_draws_over_a_life(self):
        with tempfile.TemporaryDirectory() as tmp:
            id1 = Path(tmp)
            got = wp.effect_draws(id1)
            self.assertEqual(got, {'efx': ({}, 'the image has no effect table (world/efx.dat, world/efx.spr)'),
                                   'smoke': (wp.DRAWS_NONE, 'the image has no smoke sprite (world/smoke.spr)'),
                                   'glow': None})
            self.assertEqual(wp.glow_draws((64, 0, 2), None),
                             (wp.DRAWS_NONE, 'the image has no glow sprite (world/glow.spr)'))
            # a plume shows every frame of its design, puffs every frame over a life, a bubble its first frame only
            efx_files(id1, [('mist', 'plume', 0, 2), ('steam', 'puffs', 2, 2), ('bubbles', 'rising', 4, 2),
                            ('mist', 'puffs', 3, 2)], [FULL, FULL, FULL, EMPTY, EMPTY, FULL])
            sprite_file(id1 / wp.SMOKE_SPRITE, [FULL, FULL, EMPTY, FULL, EMPTY])
            sprite_file(id1 / wp.GLOW_SPRITE, [FULL, EMPTY])
            got = wp.effect_draws(id1)
            kinds, why = got['efx']
            self.assertIsNone(why)
            self.assertEqual(kinds, {1: (wp.DRAWS_ALL, None),            # the first design of a kind draws its rows
                                     3: (wp.DRAWS_PART, "the steam design's frame 3 holds no texel"),
                                     5: (wp.DRAWS_NONE, "the bubbles design's frame 4 holds no texel")})
            self.assertEqual(wp.kind_draws(6, got['efx']),
                             (wp.DRAWS_NONE, 'no design of its kind (sparkle) in the effect table'))
            self.assertEqual(wp.kind_draws(0, got['efx']),
                             (wp.DRAWS_NONE, 'no design of its kind (kind 0) in the effect table'))
            # the smoke table's puffs show the sprite's frames 0 to 3 (the fifth is never drawn)
            self.assertEqual(got['smoke'], (wp.DRAWS_PART, "the smoke sprite's frame 2 holds no texel"))
            self.assertEqual(got['glow'], [4, 0])
            self.assertEqual(wp.glow_draws((64, 0, 1), got['glow']), (wp.DRAWS_ALL, None))
            self.assertEqual(wp.glow_draws((64, 0, 2), got['glow']),
                             (wp.DRAWS_PART, "the glow sprite's frame 1 holds no texel"))
            self.assertEqual(wp.glow_draws((0, 0, 1), got['glow']),
                             (wp.DRAWS_NONE, 'its glow row has no width or no frames (the engine skips it)'))
            self.assertEqual(wp.glow_draws((64, 0, 0), got['glow'])[0], wp.DRAWS_NONE)
            # a frame past the sprite's count is drawn as its frame 0
            self.assertEqual(wp.shown_verdict([5, 0], [3], 'x'), (wp.DRAWS_ALL, None))
            self.assertEqual(wp.shown_verdict([0, 5], [2, 3], 'x'), (wp.DRAWS_NONE, "x's frames 2, 3 hold no texel"))
            # a design past the table's frames: the engine refuses the whole table, so no row of any kind is drawn
            efx_files(id1, [('mist', 'plume', 0, 3)], [FULL, FULL])
            kinds, why = wp.effect_draws(id1)['efx']
            self.assertEqual((kinds, why), ({}, 'the engine refuses the effect table (a design past its bounds (kind 1))'))
            self.assertEqual(wp.kind_draws(1, (kinds, why)), (wp.DRAWS_NONE, why))
        # the rows of a reference together: none when no row draws, all when every row draws its whole life
        self.assertEqual(wp.combined([(wp.DRAWS_NONE, 'a'), (wp.DRAWS_NONE, 'b')]), (wp.DRAWS_NONE, 'a'))

    def test_a_variant_design_draws_its_own_rows(self):
        # PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72: a design's variant (the table's byte 29) keys it with its kind, as the
        # engine's AW_EfxDesignOf picks it; a row of the kind's own design (variant 0) is judged by the kind alone, as
        # before, a row of a variant by that variant's design, never by the kind's own
        with tempfile.TemporaryDirectory() as tmp:
            id1 = Path(tmp)
            efx_files(id1, [('mist', 'plume', 0, 2), ('mist', 'plume', 2, 1, 1), ('steam', 'puffs', 3, 1, 4)],
                      [FULL, FULL, EMPTY, FULL])
            got = wp.effect_draws(id1)['efx']
            kinds, why = got
            self.assertIsNone(why)
            self.assertEqual(kinds, {1: (wp.DRAWS_ALL, None),
                                     1 | 1 << wp.VARIANT_BITS: (wp.DRAWS_NONE,
                                                                "the mist variant 1 design's frame 2 holds no texel"),
                                     3 | 4 << wp.VARIANT_BITS: (wp.DRAWS_ALL, None)})
            self.assertEqual(wp.kind_draws(3, got), (wp.DRAWS_NONE, 'no design of its kind (steam) in the effect table'))
            self.assertEqual(wp.kind_draws(2 | 1 << wp.VARIANT_BITS, got),
                             (wp.DRAWS_NONE, 'no design of its kind (water spray variant 1) in the effect table'))
            # two designs of one kind and variant: the engine draws the first, so does the census
            efx_files(id1, [('mist', 'plume', 0, 1), ('mist', 'plume', 1, 1)], [FULL, EMPTY])
            self.assertEqual(wp.effect_draws(id1)['efx'], ({1: (wp.DRAWS_ALL, None)}, None))
        from room_item_census import EFFECT_VARIANT_BITS
        self.assertEqual(wp.VARIANT_BITS, EFFECT_VARIANT_BITS)
        self.assertEqual((wp.design_name(1), wp.design_name(1 | 2 << 8), wp.design_name(0)), ('mist', 'mist variant 2',
                                                                                              'kind 0'))

    def test_the_smoke_sprite_as_the_engine_reads_it(self):
        # SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: since v0.0.72 the engine reads the smoke's sprite as the effect kinds' frames
        # (aw_efx_rules.c AW_EfxFrames) and draws no puff at all from one it refuses or of fewer than four frames
        # (aw_atmos.c smoke_frames_load); before, a Quake sprite model drew a frame past its count as its frame 0
        from ghostfence_effects import sprite_bytes
        refused = 'the engine refuses the smoke sprite (%s)'
        raw = sprite_bytes([FULL] * 4)
        self.assertEqual(wp.smoke_draws(raw), (wp.DRAWS_ALL, None))
        self.assertEqual(wp.smoke_draws(sprite_bytes([FULL] * 3)),
                         (wp.DRAWS_NONE, 'the smoke sprite has 3 frames, fewer than the 4 a puff needs (the engine draws '
                                         'no puff)'))
        self.assertEqual(wp.smoke_draws(sprite_bytes([FULL, FULL, FULL, (129, 1, bytes(129))])),
                         (wp.DRAWS_NONE, refused % 'an effect frame past its bounds'))
        self.assertEqual(wp.smoke_draws(raw + b'\0'), (wp.DRAWS_NONE, refused % 'the effect frames have trailing bytes'))
        self.assertEqual(wp.smoke_draws(raw[:-1]), (wp.DRAWS_NONE, refused % 'an effect frame past its bounds'))
        self.assertEqual(wp.smoke_draws(b'IDSQ' + raw[4:]), (wp.DRAWS_NONE, refused % 'not the effect frames'))
        self.assertEqual(wp.smoke_draws(None), (wp.DRAWS_NONE, 'the image has no smoke sprite (world/smoke.spr)'))
        # four frames or more: frames 0 to 3 over a life, a fifth never drawn
        self.assertEqual(wp.smoke_draws(sprite_bytes([FULL, FULL, FULL, EMPTY, FULL])),
                         (wp.DRAWS_PART, "the smoke sprite's frame 3 holds no texel"))
        self.assertEqual(wp.smoke_draws(sprite_bytes([FULL] * 4 + [EMPTY])), (wp.DRAWS_ALL, None))
        # the bounds are the engine's
        head = (ROOT / 'engine' / 'aga' / 'src' / 'aw_efx.h').read_text(encoding='utf-8')
        for name, value in (('IDSP_HEAD', wp.IDSP_HEAD), ('IDSP_FRAME', wp.IDSP_FRAME), ('FRAMES_MAX', wp.EFX_FRAMES_MAX),
                            ('SIDE_MAX', wp.EFX_SIDE_MAX), ('BYTES_MAX', wp.EFX_BYTES_MAX)):
            self.assertRegex(head, r'#define AW_EFX_%s %d\b' % (name, value))
        atmos = (ROOT / 'engine' / 'aga' / 'src' / 'aw_atmos.c').read_text(encoding='utf-8')
        self.assertIn('#define SMOKE_FRAMES %d ' % wp.SMOKE_FRAMES, atmos)
        self.assertIn('if(AW_EfxFrames(smoke_spr,(unsigned long)size,smoke_table,NULL) && smoke_table->frames>=SMOKE_FRAMES)',
                      atmos)
        self.assertEqual(wp.combined([(wp.DRAWS_ALL, None)] * 2), (wp.DRAWS_ALL, None))
        self.assertEqual(wp.combined([(wp.DRAWS_ALL, None), (wp.DRAWS_NONE, 'b')]), (wp.DRAWS_PART, 'b'))

    def test_an_effect_route_whose_rows_draw_nothing_carries_nothing(self):
        from unittest import mock
        import room_item_census as ric
        sources = {'pieces': [], 'room_placements': {}, 'outdoors': {}, 'placed': {}, 'args': {'--none': []},
                   'table': 'table', 'stores': [], 'masters_built': [0],
                   'rooms': {ROOM: {'kind': 'chim', 'map': 'room7.bsp', 'record': None,
                                    'entities': {31: ['aw_efx'], 42: ['light_torch', 'aw_efx'], 44: ['aw_efx']},
                                    'efx': {31: [5], 42: [3], 44: [0]}}}}
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            id1 = run / ric.IMAGE_ID1
            efx_files(id1, [('mist', 'plume', 0, 2), ('steam', 'puffs', 2, 2), ('bubbles', 'rising', 4, 1)],
                      [FULL, FULL, FULL, EMPTY, EMPTY])
            sprite_file(id1 / wp.SMOKE_SPRITE, [FULL] * 4)
            sprite_file(id1 / wp.GLOW_SPRITE, [FULL, EMPTY])
            (id1 / wp.EFX_PLACES).write_bytes(b'AWXP' + struct.pack('<I', 2) + b''.join(
                wp.PLACE_ROW.pack(0, 0, 1.0, 2.0, 3.0, kind, 127, 0, 0, 1000, 2 << 22 | reference)
                for kind, reference in ((4, 52), (1, 53))))
            (id1 / wp.GLOW_PATH).write_bytes(b'AWG1' + struct.pack('<I', 2) + b''.join(
                wp.GLOW_ROW.pack(0, 0, 1.0, 2.0, 3.0, width, 128, 0, 0, 2, 0, reference)
                for width, reference in ((0, 49), (64, 2 << 22 | 5))))
            with mock.patch.object(ric, 'run_sources', return_value=sources):
                got = wp.run_routes(run, jobs=1)
        self.assertEqual(got['routes'], {42: {wp.EFFECT_ROW, 'map entity'}, 2 << 20 | 53: {wp.EFFECT_TABLE},
                                         2 << 20 | 5: {wp.GLOW_TABLE}})
        self.assertEqual(got['usable'], {
            42: ["its effect row draws only part of its life: the steam design's frame 3 holds no texel"],
            2 << 20 | 5: ["its glow table draws only part of its life: the glow sprite's frame 1 holds no texel"]})
        self.assertEqual(got['dead_effects'], {
            31: ["effect row: the bubbles design's frame 4 holds no texel"],
            44: ['effect row: no design of its kind (kind 0) in the effect table'],
            2 << 20 | 52: ['effect table: no design of its kind (smoke) in the effect table'],
            49: ['glow table: its glow row has no width or no frames (the engine skips it)']})
        self.assertEqual(got['facts']['effect_rows_dead'], {'effect row': 2, 'effect table': 1, 'glow table': 1})
        self.assertEqual(got['facts']['effect_draws'], {'efx': {'mist': 'all', 'steam': 'part', 'bubbles': 'none'},
                                                        'efx_why': None, 'smoke': 'all', 'smoke_why': None,
                                                        'glow_frames': 2})
        self.assertEqual(got['smoke_draws'], (wp.DRAWS_ALL, None))
        text = ('effect designs mist all, steam part, bubbles none; smoke sprite all; glow sprite 2 frames; references '
                'whose rows draw nothing: effect row 2, effect table 1, glow table 1')
        self.assertEqual(wp.effect_draws_text({'run': got['facts']}), text)
        self.assertIn('  effect routes over a life: ' + text, wp.lines(dict(wp.tally(['Morrowind.esm'], []),
                                                                            run=got['facts'])))
        # judged: the room's bubbles are missing because their rows draw nothing, said why
        refs, run = fixture()
        run['dead_effects'] = got['dead_effects']
        wp.judge(refs, run)
        by = {p['reference']: p for p in refs}
        self.assertEqual(by[31]['reason'], "interior effect activator (waterfall, mist, steam, smoke, bubbles, "
                                           "particles): its effect rows draw nothing (effect row: the bubbles design's "
                                           "frame 4 holds no texel)")

    def test_the_smoke_table_carries_a_model_by_its_emitters_place(self):
        refs, run = fixture()
        refs += [ref(54, 'STAT', 'ex_chimney_a', 'x\\chimney.nif', grid=[0, 0], position=[1000.0, 2000.0, 300.0],
                     rotation=[0.0, 0.0, math.pi / 2]),
                 ref(55, 'STAT', 'ex_chimney_b', 'x\\chimney.nif', grid=[0, 0], position=[3000.0, 0.0, 0.0]),
                 ref(56, 'STAT', 'in_mist_a', 'i\\mist.nif', cell='Room A', key=ROOM),
                 ref(57, 'STAT', 'in_mist_b', 'i\\mist.nif', cell='Room A', key=ROOM)]
        by = {p['reference']: p for p in refs}
        by[46].update(scale=2.0, rotation=[0.0, 0.0, 0.0])
        run['routes'].update({54: {'CHIM piece'}, 56: {'room placement'}, 57: {'room placement', wp.EFFECT_ROW}})
        run['model_emitters'] = {'x\\ex_volcano_steam.nif': [('steam', (0.0, 0.0, 100.0))],
                                 'x\\chimney.nif': [('smoke', (100.0, 0.0, 0.0))],
                                 'l\\lantern.nif': [('fire ash', (0.0, 0.0, 5.0)), ('spark', (0.0, 0.0, 5.0))],
                                 'i\\mist.nif': [('mist', (0.0, 0.0, 0.0))]}
        run['smoke'] = {(0, 0): [(1.0, 2.0, 3.0), (1.0, 2.0, 203.5), (1000.0, 1900.0, 300.0), (3100.0, 0.0, 0.0)]}
        run['smoke_draws'] = (wp.DRAWS_ALL, None)
        wp.judge(refs, run)
        # the volcano's steam rises from (0, 0, 100) of its model, placed at scale 2: its row at (1, 2, 203)
        self.assertEqual((by[46]['state'], by[46]['routes'], by[46]['smoke_kinds']),
                         ('in build', [wp.SMOKE_TABLE], ['steam']))
        self.assertNotIn('usable', by[46])
        # the chimney turned a quarter about the vertical: its emitter at +X of the model is at -Y of the world
        self.assertEqual([round(v, 6) for v in wp.emitter_place(by[54], (100.0, 0.0, 0.0))], [1000.0, 1900.0, 300.0])
        self.assertEqual((by[54]['state'], by[54]['routes']), ('in build', ['CHIM piece', wp.SMOKE_TABLE]))
        self.assertNotIn('usable', by[54])
        # a chimney no route carries: its smoke row is not its model
        self.assertEqual((by[55]['state'], by[55]['routes'], by[55]['emitter_row']),
                         ('missing', [], 'its emitter drawn by the smoke table'))
        self.assertEqual(by[55]['reason'], 'exterior static: carried by no table of the build; its emitter drawn by the '
                                           'smoke table')
        # a lantern's ash and sparks, a static's mist: in the build, their particles drawn by no route; an effect row
        # draws the object's effect
        self.assertEqual(by[42]['usable'], [wp.EMITTERS_UNDRAWN + 'fire ash, spark'])
        self.assertEqual(by[56]['usable'], [wp.EMITTERS_UNDRAWN + 'mist'])
        self.assertNotIn('usable', by[57])
        # the row at the volcano's origin is not its emitter's place
        refs, run2 = fixture()
        by = {p['reference']: p for p in refs}
        by[46].update(scale=2.0, rotation=[0.0, 0.0, 0.0])
        run2.update(model_emitters=run['model_emitters'], smoke={(0, 0): [(1.0, 2.0, 3.0)]},
                    smoke_draws=(wp.DRAWS_ALL, None))
        wp.judge(refs, run2)
        self.assertEqual(by[46]['state'], 'missing')
        # a smoke sprite drawing part of a puff's life is a usable gap; one drawing none carries nothing
        refs, run3 = fixture()
        by = {p['reference']: p for p in refs}
        by[46].update(scale=2.0, rotation=[0.0, 0.0, 0.0])
        run3.update(model_emitters=run['model_emitters'], smoke=run['smoke'],
                    smoke_draws=(wp.DRAWS_PART, "the smoke sprite's frame 3 holds no texel"))
        wp.judge(refs, run3)
        self.assertEqual(by[46]['usable'], ["its smoke table draws only part of its life: the smoke sprite's frame 3 "
                                            "holds no texel"])
        run3['smoke_draws'] = (wp.DRAWS_NONE, 'the image has no smoke sprite (world/smoke.spr)')
        wp.judge(refs, run3)
        self.assertEqual(by[46]['state'], 'missing')
        # a run that read no smoke sprite credits nothing
        del run3['smoke_draws']
        wp.judge(refs, run3)
        self.assertEqual(by[46]['state'], 'missing')

    def test_a_placements_frame_and_the_emitter_kinds(self):
        data = struct.pack('<6f', 1.0, 2.0, 3.0, 0.5, 0.0, 1.25)
        self.assertEqual(wp.placement_frame({'DATA': data, 'XSCL': struct.pack('<f', 0.5)}),
                         {'rotation_radians': [0.5, 0.0, 1.25], 'scale': 0.5})
        self.assertEqual(wp.placement_frame({'DATA': b'short'}), {'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0})
        # the builder's own emitter kinds, the flames left to their own rows; the smoke table's kinds
        import inspect
        import particle_emitters as pe
        self.assertEqual(set(wp.EMITTER_KINDS), {k for k, _ in pe.TEXTURE_KINDS + pe.KINDS} - {'fire'} | {'other'})
        self.assertEqual(wp.SMOKE_KINDS, inspect.signature(pe.smoke_table).parameters['kinds'].default)
        # a model whose bytes name no particle controller is not parsed; one that names a texture controller moves
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'plain.nif'
            path.write_bytes(b'NetImmerse File Format, Version 4.0.0.2\nNiNode')
            self.assertEqual(wp._model_effects_one(('m\\plain.nif', 'meshes/m/plain.nif', path)),
                             ('m\\plain.nif', [], False))
            for mark in wp.TEXTURE_MARKS:
                path.write_bytes(b'NetImmerse File Format, Version 4.0.0.2\nNiNode' + mark)
                self.assertEqual(wp._model_effects_one(('m\\fall.nif', 'meshes/m/fall.nif', path)),
                                 ('m\\fall.nif', [], True))

    def test_an_emitter_whose_texture_shows_nothing_is_not_the_models(self):
        # CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72: Caldera's green chimney smoke (chimney_smoke_green.nif) names
        # tx_poison_steam, whose .dds (the file the game draws, before the .tga of the same name) has no visible texel:
        # the game draws nothing of it, so the census expects no steam there (the smoke table leaves it out too), and a
        # texture the .dds of which shows keeps its emitter
        from unittest import mock
        import particle_emitters as pe

        def dds(block):
            return (b'DDS ' + struct.pack('<7I', 124, 0x81007, 8, 8, 32, 0, 0) + bytes(44) +
                    struct.pack('<2I4s5I', 32, 4, b'DXT1', 0, 0, 0, 0, 0) + struct.pack('<5I', 0x1000, 0, 0, 0, 0) +
                    block * 4)
        from PIL import Image
        import io
        tga = io.BytesIO()
        Image.new('RGBA', (8, 8), (73, 75, 33, 69)).save(tga, 'TGA')
        found = {'green.nif': [('steam', (0.0, 0.0, 10.0), 'tx_test_poison.tga')],
                 'plain.nif': [('smoke', (0.0, 0.0, 5.0), 'tx_test_smoke.tga'), ('fire', (1.0, 0.0, 0.0), '')]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {'meshes/green.nif': root / 'green.nif', 'meshes/plain.nif': root / 'plain.nif',
                     'textures/tx_test_poison.dds': root / 'poison.dds', 'textures/tx_test_poison.tga': root / 'p.tga',
                     'textures/tx_test_smoke.dds': root / 'smoke.dds'}
            files['textures/tx_test_poison.dds'].write_bytes(dds(bytes.fromhex('0000ffffffffffff')))  # all index 3
            files['textures/tx_test_poison.tga'].write_bytes(tga.getvalue())
            files['textures/tx_test_smoke.dds'].write_bytes(dds(bytes.fromhex('ffff000000000000')))  # opaque white
            self.assertIsNone(pe.texture_colour(files, 'tx_test_poison.tga', clear=None))
            self.assertEqual(pe.texture_colour(files, 'tx_test_smoke.tga'), (255, 255, 255))
            clear = {}
            with mock.patch('mwad.paths.resolve_data_files', side_effect=lambda p: p), \
                    mock.patch.object(pe, '_sources', return_value=([], files)), \
                    mock.patch('build_parallel.ordered_map', side_effect=lambda f, items, jobs=None: map(f, items)), \
                    mock.patch.object(wp, '_model_effects_one',
                                      side_effect=lambda task: (task[0], found[task[0]], False)):
                emitters, moving = wp.model_effects(tmp, {'green.nif', 'plain.nif', ''}, 1, clear=clear)
        self.assertEqual(emitters, {'plain.nif': [('smoke', (0.0, 0.0, 5.0)), ('fire', (1.0, 0.0, 0.0))]})
        self.assertEqual((moving, clear), (set(), {'green.nif': 1}))

    def test_the_world_effects_by_kind(self):
        # WORLD-EFFECTS-PARITY-TABLE-72: each kind of animated effect, the placements whose model carries it and the
        # ones a route draws by default
        refs, run = fixture()
        refs += [ref(54, 'STAT', 'ex_chimney_a', 'x\\chimney.nif', grid=[0, 0], position=[1000.0, 2000.0, 300.0],
                     rotation=[0.0, 0.0, math.pi / 2]),
                 ref(55, 'STAT', 'ex_chimney_b', 'x\\chimney.nif', grid=[0, 0], position=[3000.0, 0.0, 0.0]),
                 ref(56, 'STAT', 'in_mist_a', 'i\\mist.nif', cell='Room A', key=ROOM),
                 ref(57, 'STAT', 'in_mist_b', 'i\\mist.nif', cell='Room A', key=ROOM),
                 ref(58, 'ACTI', 'active_bubbles00', 'a\\bubbles.nif', cell='Room A', key=ROOM),
                 ref(59, 'STAT', 'ex_gg_particles_01', 'x\\ex_gg_particles_01.nif', grid=[0, 0]),
                 ref(60, 'STAT', 'ex_gg_particles_01', 'x\\ex_gg_particles_01.nif', grid=[0, 0])]
        by = {p['reference']: p for p in refs}
        by[46].update(scale=2.0, rotation=[0.0, 0.0, 0.0])
        run['routes'].update({54: {'CHIM piece'}, 56: {'room placement'}, 57: {'room placement', wp.EFFECT_ROW},
                              58: {wp.EFFECT_ROW}, 59: {wp.GLOW_TABLE}})
        run['model_emitters'] = {'x\\ex_volcano_steam.nif': [('steam', (0.0, 0.0, 100.0))],
                                 'x\\chimney.nif': [('smoke', (100.0, 0.0, 0.0))],
                                 'l\\lantern.nif': [('fire', (0.0, 0.0, 5.0)), ('fire ash', (0.0, 0.0, 5.0)),
                                                    ('spark', (0.0, 0.0, 5.0))],
                                 'i\\mist.nif': [('mist', (0.0, 0.0, 0.0))],
                                 'x\\ex_gg_particles_01.nif': [('other', (0.0, 0.0, 0.0))]}
        run['model_textures'] = {'x\\ex_vivec_waterfall_01.nif', 'i\\in_lava_256.nif'}
        run['smoke'] = {(0, 0): [(1.0, 2.0, 203.5), (1000.0, 1900.0, 300.0), (3100.0, 0.0, 0.0)]}
        run['smoke_draws'] = (wp.DRAWS_ALL, None)
        run['efx_kinds'] = {31: [5], 58: [5]}      # the bubbles' model is not read: their rows' kind
        run['glow_refs'] = {59}
        run['facts'].update(glow_on=False, efx_on=True)
        wp.judge(refs, run)
        got = wp.world_effects(refs, run)
        self.assertEqual(list(got), [k for k, _n, _kinds in wp.WORLD_EFFECTS])

        def row(key):
            r = got[key]
            return (r['placed'], r['rooms'], r['outdoors'], r['drawn'], r['drawn_rooms'], r['drawn_outdoors'],
                    r['off'], r['routes'])
        # the smoke table draws both chimneys' smoke at their emitters' place, the one whose model is left out too
        self.assertEqual(by[55]['state'], 'missing')
        self.assertEqual(row('smoke'), (2, 0, 2, 2, 0, 2, 0, {wp.SMOKE_TABLE: 2}))
        self.assertEqual(row('steam'), (1, 0, 1, 1, 0, 1, 0, {wp.SMOKE_TABLE: 1}))
        # a mist static drawn by its effect row, one by nothing; the bubbles by their rows' kind
        self.assertEqual(row('mist'), (2, 2, 0, 1, 1, 0, 0, {wp.EFFECT_ROW: 1}))
        self.assertEqual(got['mist']['not_drawn'], [['i\\mist.nif', 1]])
        self.assertEqual(row('bubbles'), (2, 2, 0, 1, 1, 0, 0, {wp.EFFECT_ROW: 1}))
        # the lanterns' ash and sparks are drawn by nothing; their flames are not counted
        self.assertEqual(row('ash'), (2, 1, 1, 0, 0, 0, 0, {}))
        self.assertEqual(row('sparks'), (2, 1, 1, 0, 0, 0, 0, {}))
        self.assertEqual(row('flames'), (2, 1, 1, None, None, None, 0, {}))
        self.assertEqual(got['flames']['not_drawn'], [])
        # the glow's objects only in the glow's row, carried but off by default
        self.assertEqual(row('glow'), (2, 0, 2, 0, 0, 0, 1, {}))
        self.assertEqual(row('other'), (0, 0, 0, 0, 0, 0, 0, {}))
        # a moving texture is drawn with its model: the waterfall's piece, not the lava pools no route carries
        self.assertEqual(row('textures'), (3, 1, 2, 1, 0, 1, 0, {'CHIM piece': 1}))
        self.assertEqual(got['textures']['not_drawn'], [['i\\in_lava_256.nif', 2]])
        # the effect rows switched off: carried, not drawn
        run['facts']['efx_on'] = False
        got = wp.world_effects(refs, run)
        self.assertEqual(row('mist'), (2, 2, 0, 0, 0, 0, 1, {}))
        self.assertEqual(row('bubbles'), (2, 2, 0, 0, 0, 0, 1, {}))
        # the record's lines; no count without the models' effects
        record = {'world_effects': got}
        self.assertIn('Smoke and chimney smoke: placed 2 (rooms 0, outdoors 2), drawn 2; smoke table 2',
                      wp.world_effects_text(record))
        self.assertIn('Flames of fires, torches and candles: placed 2 (rooms 1, outdoors 1), drawn not counted (%s)'
                      % wp.UNCOUNTED['flames'], wp.world_effects_text(record))
        del run['model_textures']
        self.assertIsNone(wp.world_effects(refs, run))


HINGED_TEXT = '\n'.join([
    'AWHD1', 'W sound/fx/door_open.wav 1.000000 1.500000', 'B 0 -1 ex_door',
    'D 100 0 40 0', 'D 101 0 0 0',
    'K 200 30 0 key_a', 'K 199 10 0 key_b',            # out of order: the engine's loader leaves it out
    'T 100 trap_fire', 'T 300 trap_fire', 'T 301 trap_frost',
    'O 100 1 fighters guild', 'O 200 0 manse andus', 'O 201 2 nobody',
    'R 100 2 -', 'R 200 0 rent_x', 'R 201 3 -']) + '\n'               # 201: its O row left out, so is its R row


def mech_ref(reference, tag, mech, state='in build', **more):
    p = ref(reference, tag, tag.lower(), grid=[0, 0], **more)
    p.update(mech=mech, state=state, routes=['CHIM piece'] if state == 'in build' else [])
    if state == 'missing':
        p['reason'] = 'its room is not in the build'
    if state == 'nothing to draw':
        p['reason'] = 'editor marker'
    return p


class MechanicsTests(unittest.TestCase):
    """WORLD-PARITY-TRAPS-SCRIPTS-72: the traps, locks, keys, owners, ranks, owners' globals and scripts of the placed
    references against the image's tables that carry them to the engine, read as the engine reads them."""

    def setUp(self):
        from mwscript.codegen import SCRIPT_BROKEN, SCRIPT_HANDWRITTEN, SCRIPT_INERT, SCRIPT_NOTYET
        self.tables = {
            'doors': wp.hinged_table(HINGED_TEXT),
            'areas': {'containers': {300: (8, 50, 1), 302: (0, 20, 0)},
                      'owned': {300: ('fighters guild', 1), 400: ('aunius', 0), 402: ('someone else', 0)},
                      'rules': {300: (1, ''), 400: (0, 'g')}},
            'beds': wp.rest_beds('AWRS1\nbed 500 -2|-|rent_x|ralaal\nbed 501 -2|mages guild|-|-\n'),
            'scripts': {'flags': {'bedscript': SCRIPT_HANDWRITTEN, 'plain_s': 0, 'notyet_s': SCRIPT_NOTYET,
                                  'inert_s': SCRIPT_INERT, 'broken_s': SCRIPT_BROKEN},
                        'bound': {600: 'plain_s', 601: 'notyet_s', 603: 'other_s', 703: 'plain_s'},
                        'spells': {'trap_fire'}}}
        self.refs = [
            mech_ref(100, 'DOOR', {'lock': 40, 'trap': 'trap_fire', 'faction': 'fighters guild', 'rank': 2}),
            mech_ref(101, 'DOOR', {'owner': 'someone'}),
            mech_ref(199, 'DOOR', {'lock': 10, 'key': 'key_b'}, load_door=True),
            mech_ref(200, 'DOOR', {'lock': 30, 'key': 'key_a', 'owner': 'manse andus', 'global': 'rent_x'},
                     load_door=True),
            mech_ref(201, 'DOOR', {'lock': 5, 'owner': 'nobody'}),
            mech_ref(300, 'CONT', {'lock': 50, 'key': 'k', 'trap': 'trap_fire', 'faction': 'fighters guild', 'rank': 1}),
            mech_ref(301, 'CONT', {'trap': 'trap_frost'}),
            mech_ref(302, 'CONT', {'lock': 25}),
            mech_ref(303, 'CONT', {'lock': 10, 'key': 'k'}),
            mech_ref(400, 'MISC', {'owner': 'aunius', 'global': 'g'}),
            mech_ref(401, 'MISC', {'owner': 'aunius'}),
            mech_ref(402, 'MISC', {'owner': 'aunius'}),
            mech_ref(500, 'ACTI', {'owner': 'ralaal', 'global': 'rent_x', 'script': 'bedscript'}),
            mech_ref(501, 'ACTI', {'faction': 'mages guild', 'rank': 0, 'script': 'bedscript'}),
            mech_ref(502, 'ACTI', {'owner': 'nobody', 'script': 'bedscript'}),
            mech_ref(503, 'ACTI', {'owner': 'x', 'script': 'sound_s'}),
            mech_ref(600, 'NPC_', {'script': 'plain_s'}),
            mech_ref(601, 'NPC_', {'script': 'notyet_s'}),
            mech_ref(602, 'NPC_', {'script': 'inert_s'}),
            mech_ref(603, 'CREA', {'script': 'plain_s'}),
            mech_ref(604, 'CREA', {'script': 'broken_s'}),
            mech_ref(605, 'ACTI', {'script': 'plain_s'}),
            mech_ref(700, 'CONT', {'lock': 10}, state='missing'),
            mech_ref(701, 'MISC', {'global': 'g'}),
            # a missing activator's script is judged all the same; an invisible sound activator is judged in full
            mech_ref(702, 'ACTI', {'owner': 'x', 'script': 'plain_s'}, state='missing'),
            mech_ref(703, 'ACTI', {'script': 'plain_s'}, state='nothing to draw'),
        ]
        wp.mechanics(self.refs, self.tables)
        self.by = {p['reference']: p['mechanics'] for p in self.refs}

    def test_the_door_table_is_read_as_the_engines_loader_keeps_it(self):
        doors = self.tables['doors']
        self.assertTrue(doors['read'])
        self.assertEqual(doors['D'], {100: 40, 101: 0})
        self.assertEqual(doors['K'], {200: (30, 'key_a')})
        self.assertEqual(doors['T'], {100: 'trap_fire', 300: 'trap_fire', 301: 'trap_frost'})
        self.assertEqual(doors['O'], {100: (1, 'fighters guild'), 200: (0, 'manse andus')})
        self.assertEqual(doors['R'], {100: (2, ''), 200: (0, 'rent_x')})
        self.assertEqual(doors['left_out'], {'K': {199}, 'O': {201}, 'R': {201}})
        # merged reference numbers name the stable ids (a Tribunal reference: master 1 in bits 22 up)
        self.assertEqual(wp.hinged_table('AWHD1\nT %d trap_fire\n' % (1 << 22 | 7))['T'], {1 << 20 | 7: 'trap_fire'})
        # a bound of the engine's table: the rows past it are left out
        from unittest import mock
        with mock.patch.dict(wp.HD, {'T': 2}):
            self.assertEqual(wp.hinged_table(HINGED_TEXT)['left_out']['T'], {301})
        # a row of no known kind empties the whole table; a table that is not AWHD1 is not read
        broken = wp.hinged_table(HINGED_TEXT + 'X 1\n')
        self.assertEqual((broken['read'], broken['D'], broken['T']), (False, {}, {}))
        self.assertFalse(wp.hinged_table('AWHD0\n')['read'])

    def test_the_rest_tables_beds(self):
        self.assertEqual(self.tables['beds'], {500: (-2, '', 'rent_x', 'ralaal'), 501: (-2, 'mages guild', '', '')})

    def test_a_references_mechanics_from_its_subrecords(self):
        raw = {'FLTV': struct.pack('<i', 40), 'KNAM': b'Key_A\0', 'TNAM': b'trap_fire\0', 'CNAM': b'Fighters Guild\0',
               'INDX': struct.pack('<i', 2), 'BNAM': b'Rent_X\0'}
        self.assertEqual(wp.ref_mechanics(raw, 'DOOR', 'bedscript'), {
            'lock': 40, 'key': 'key_a', 'trap': 'trap_fire', 'faction': 'fighters guild', 'rank': 2,
            'global': 'rent_x', 'script': 'bedscript'})
        # a lock, key and trap only on a door or a container; a lock level of 0 is no lock
        self.assertEqual(wp.ref_mechanics(raw, 'MISC'), {'faction': 'fighters guild', 'rank': 2, 'global': 'rent_x'})
        self.assertEqual(wp.ref_mechanics({'FLTV': struct.pack('<i', 0), 'KNAM': b'k\0'}, 'CONT'), {'key': 'k'})
        self.assertEqual(wp.ref_mechanics({}, 'STAT'), {})

    def test_traps(self):
        self.assertEqual(self.by[100]['trap'], 'carried: its trap row and its spell, sprung when it is opened')
        self.assertEqual(self.by[300]['trap'], 'carried: its trap row and its spell, sprung when it is opened')
        self.assertEqual(self.by[301]['trap'], "its trap spell is not in the actor table's spells: the engine cannot "
                                               "cast it")

    def test_locks_and_keys(self):
        self.assertEqual((self.by[100]['lock'], self.by[200]['lock'], self.by[200]['key']),
                         ('carried: the door table', 'carried: the door table', 'carried: its lock row'))
        left = wp.LEFT_OUT % 'lock'
        self.assertEqual((self.by[199]['lock'], self.by[199]['key']), (left, left))
        self.assertEqual((self.by[300]['lock'], self.by[300]['key']),
                         ("carried: its area record's lock", "carried: its area record's key"))
        self.assertEqual(self.by[302]['lock'], 'not carried: its area record holds another lock level')
        self.assertEqual((self.by[303]['lock'], self.by[303]['key']),
                         ('not carried: its area record has no container row',
                          'not carried: its area record names no key'))

    def test_owners_ranks_and_globals(self):
        # OWNED-FACTION-RANK-GLOBAL-IGNORED-67: a door's rank and global ride its R row, a container's or item's its
        # area owned row; DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75: an owned door neither locked nor trapped needs its
        # owner row too (a script or the Lock effect locks it in play)
        self.assertEqual(self.by[100]['owner'], 'carried: its owner row')
        self.assertEqual(self.by[100]['rank'], 'carried: its rank row')
        self.assertEqual(self.by[101]['owner'], 'not carried: no owner row in the door table')
        self.assertEqual(self.by[200]['owner'], 'carried: its owner row')
        self.assertEqual(self.by[200]['global'], 'carried: its rank row')
        self.assertEqual(self.by[201]['owner'], wp.LEFT_OUT % 'owner')
        self.assertEqual((self.by[300]['owner'], self.by[300]['rank']),
                         ('carried: its area owned row', "carried: its area owned row's rank"))
        self.assertEqual(self.by[400]['owner'], 'carried: its area owned row')
        self.assertEqual(self.by[400]['global'], "carried: its area owned row's global")
        # another rank or global, or none: not carried
        tables = dict(self.tables, areas=dict(self.tables['areas'], rules={300: (3, ''), 400: (0, 'h')}),
                      doors=wp.hinged_table(HINGED_TEXT.replace('R 100 2 -', 'R 100 1 -').replace('R 200 0 rent_x\n', '')))
        refs = [mech_ref(100, 'DOOR', {'lock': 40, 'faction': 'fighters guild', 'rank': 2}),
                mech_ref(200, 'DOOR', {'lock': 30, 'owner': 'manse andus', 'global': 'rent_x'}, load_door=True),
                mech_ref(300, 'CONT', {'faction': 'fighters guild', 'rank': 1}),
                mech_ref(400, 'MISC', {'owner': 'aunius', 'global': 'g'})]
        wp.mechanics(refs, tables)
        by = {p['reference']: p['mechanics'] for p in refs}
        self.assertEqual((by[100]['rank'], by[200]['global'], by[300]['rank'], by[400]['global']),
                         ('not carried: its rank row holds another rank', 'not carried: no rank row in the door table',
                          'not carried: its area owned row holds another rank',
                          'not carried: its area owned row names another global variable'))
        self.assertEqual(self.by[401]['owner'], 'not carried: its area record has no owned row')
        self.assertEqual(self.by[402]['owner'], 'not carried: its area owned row names another owner')
        # the beds: owner, rank and global in the rest table's bed rows
        self.assertEqual((self.by[500]['owner'], self.by[500]['global'], self.by[500]['script']),
                         ('carried: its bed row', 'carried: its bed row', 'carried: by hand in the engine'))
        self.assertEqual(self.by[501], {'owner': 'carried: its bed row', 'script': 'carried: by hand in the engine'})
        self.assertEqual(self.by[502]['owner'], 'not carried: no bed row in the rest table')
        self.assertTrue(self.by[503]['owner'].startswith(wp.NO_MATTER + ': a non-bed activator'))
        self.assertEqual(self.by[701], {'global': wp.NO_MATTER + ': a global variable with no owner'})

    def test_scripts(self):
        self.assertEqual(self.by[503]['script'], 'not carried: its script is not compiled into the image')
        self.assertEqual(self.by[600]['script'], 'carried: attached (its BIND row), every call carried')
        self.assertEqual(self.by[601]['script'], 'attached, with calls the engine does not carry yet')
        self.assertTrue(self.by[602]['script'].startswith(wp.INERT))
        self.assertEqual(self.by[603]['script'], 'not carried: its BIND row attaches another script')
        self.assertEqual(self.by[604]['script'], 'not carried: its script does not compile (an error in the original '
                                                 'data)')
        self.assertEqual(self.by[605]['script'], 'not carried: no BIND row attaches its script')

    def test_a_reference_not_in_the_build_is_counted_with_the_missing(self):
        self.assertEqual(self.by[700], {'lock': wp.NOT_BUILT})
        self.assertEqual(self.by[702], {'owner': wp.NOT_BUILT, 'script': 'not carried: no BIND row attaches its script'})
        self.assertEqual(self.by[703], {'script': 'carried: attached (its BIND row), every call carried'})

    def test_the_table_its_lines_and_its_page(self):
        t = wp.tally(['Morrowind.esm'], self.refs)
        mech = t['mechanics']
        self.assertEqual(list(mech), list(wp.MECH_FACETS))
        self.assertEqual({f: (r['placed'], r['carried'], r['not a gap'], r['gaps']) for f, r in mech.items()}, {
            'trap': (3, 2, 0, 1), 'lock': (8, 3, 1, 4), 'key': (4, 2, 0, 2), 'owner': (13, 6, 2, 5),
            'rank': (2, 2, 0, 0), 'global': (4, 3, 1, 0), 'script': (12, 5, 1, 6)})
        self.assertEqual(self.by[201]['lock'], 'not carried: no door row in the door table')
        self.assertTrue(mech['trap']['verdicts']["its trap spell is not in the actor table's spells: the engine cannot "
                                                 "cast it"]['gap'])
        self.assertFalse(mech['lock']['verdicts'][wp.NOT_BUILT]['gap'])
        page = wp.markdown(t)
        self.assertIn('## Traps, locks, keys, owners and scripts', page)
        self.assertIn('| trap | 3 | 2 | 0 | 1 |', page)
        self.assertIn('### rank', page)
        self.assertTrue(any(line.startswith('  trap: 3 placed, 2 carried, 0 not a gap, 1 gaps; 1 its trap spell')
                            for line in wp.lines(t)))
        # a census without any mechanics has no table
        self.assertNotIn('mechanics', wp.tally(['Morrowind.esm'], [mech_ref(1, 'STAT', {})]))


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
