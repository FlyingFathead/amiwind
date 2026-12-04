# SPDX-License-Identifier: GPL-3.0-only
"""OUTDOOR-PLANTS-NOT-DRAWN-69: every outdoor plant of Seyda Neen's frame is drawn by a route, and a picked one leaves
the view by the same rule as every other CHIM-drawn plant.

The v0.0.69-dev7 world drew 546 outdoor plant and muck pond placements by no route (tools/flora_draw_census.py on its
run): 534 in Seyda Neen's own cells, which the frame's dressing rule (prepare_mesh_bsp.DRESSING_EXCLUDED: flora_,
scum_) and its statics-only selection left out while the aim offered them (the Draggle-Tails north of the town), and 12
at Tel Uvirith: 11 stage pieces of its fixed stronghold state (carried since v0.0.72) and an ash tree. These tests
hold the frame's rules (tools/chim/seyda.py
restored_plants, plant_container_refs), its declared additions (tools/chim_town.py), the switch of
config/outdoor-plants.json, the census and its known gaps, and the hide on pick of the plants the frame now places."""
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

SETTINGS = {'owned_cells': [[-3, -11], [1, -7]]}      # config/seyda_area.json's owned cells


def sub(tag, data):
    data = data.encode('cp1252') + b'\0' if isinstance(data, str) else data
    return tag.encode('ascii') + struct.pack('<I', len(data)) + data


def record(tag, *subs, flags=0):
    payload = b''.join(subs)
    return tag.encode('ascii') + struct.pack('<III', len(payload), 0, flags) + payload


def cell(x, y, *refs):
    out = [sub('NAME', ''), sub('DATA', struct.pack('<Iii', 0, x, y))]
    for number, ident in refs:
        out += [sub('FRMR', struct.pack('<I', number)), sub('NAME', ident),
                sub('DATA', struct.pack('<6f', x * 8192.0 + 100, y * 8192.0 + 200, 50.0, 0, 0, 0))]
    return record('CELL', *out)


ORGANIC = struct.pack('<I', 1 | 2)


def master():
    """A base master: a Draggle-Tail, a kollop, a small mushroom (a harvest kind), Fargoth's stash stump, a crate that
    opens, all placed in Seyda Neen's cell (-2, -8), and one Draggle-Tail outside the frame's owned cells."""
    return b''.join([
        record('TES3', sub('HEDR', bytes(300))),
        record('CONT', sub('NAME', 'flora_bc_podplant_01'), sub('FNAM', 'Draggle-Tail'),
               sub('MODL', 'f\\flora_bc_podplant_01.nif'), sub('FLAG', ORGANIC)),
        record('CONT', sub('NAME', 'kollop_03_pearl'), sub('FNAM', 'Small Kollop'), sub('MODL', 'f\\furn_shell20.nif'),
               sub('FLAG', ORGANIC)),
        record('CONT', sub('NAME', 'flora_bc_mushroom_01'), sub('FNAM', 'Luminous Russula'),
               sub('MODL', 'f\\flora_bc_mushroom_01.nif'), sub('FLAG', ORGANIC)),
        record('CONT', sub('NAME', 'flora_treestump_unique'), sub('FNAM', 'Hollow Treestump'),
               sub('MODL', 'f\\flora_treestump_wg_01.nif'), sub('FLAG', ORGANIC)),
        record('CONT', sub('NAME', 'com_chest_01'), sub('FNAM', 'Chest'), sub('MODL', 'o\\contain_com_chest_01.nif'),
               sub('FLAG', struct.pack('<I', 0))),
        cell(-2, -8, (266400, 'flora_bc_podplant_01'), (462200, 'kollop_03_pearl'), (248920, 'flora_bc_mushroom_01'),
             (479183, 'flora_treestump_unique'), (297457, 'com_chest_01')),
        cell(5, -8, (300001, 'flora_bc_podplant_01'))])


def audit_rows():
    """The town audit's rows (work/generated/seyda-neen/placements.json) for master()'s placements."""
    rows = []
    for (x, y), refs in (((-2, -8), ((266400, 'flora_bc_podplant_01', 'f\\flora_bc_podplant_01.nif'),
                                     (462200, 'kollop_03_pearl', 'f\\furn_shell20.nif'),
                                     (248920, 'flora_bc_mushroom_01', 'f\\flora_bc_mushroom_01.nif'),
                                     (479183, 'flora_treestump_unique', 'f\\flora_treestump_wg_01.nif'),
                                     (297457, 'com_chest_01', 'o\\contain_com_chest_01.nif'))),
                         ((5, -8), ((300001, 'flora_bc_podplant_01', 'f\\flora_bc_podplant_01.nif'),))):
        for number, ident, model in refs:
            rows.append({'cell': [x, y], 'number': number, 'id': ident, 'type': 'CONT', 'model': model, 'scale': 1.0,
                         'position': [x * 8192.0 + 100, y * 8192.0 + 200, 50.0], 'rotation_radians': [0, 0, 0]})
    return rows


class Data:
    """A Data Files folder holding master() as Morrowind.esm, with the base game alone selected."""

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        (Path(self.tmp.name) / 'Morrowind.esm').write_bytes(master())
        self.env = mock.patch.dict(os.environ, {'AMIWIND_MASTERS': ''})
        self.env.start()
        return Path(self.tmp.name)

    def __exit__(self, *a):
        self.env.stop()
        self.tmp.cleanup()


class SeydaPlantRoutes(unittest.TestCase):
    def test_the_frame_keeps_the_flora_and_muck_ponds_nothing_else_draws(self):
        from chim import seyda_plants as seyda
        index = {'models': [{'source': 'meshes/f/flora_bc_lilypad_01.nif'}, {'source': 'meshes/f/flora_bc_knee_01.nif'},
                            {'source': 'meshes/f/terrain_bc_scum_01.nif'}, {'source': 'meshes/f/flora_bc_grass_01.nif'},
                            {'source': 'meshes/l/lantern_hook_01.nif'}],
                 'references': [{'number': n, 'model_index': mi, 'position': [x * 8192.0 + 10, -8 * 8192.0 + 10, 0]}
                                for n, mi, x in ((1, 0, -2), (2, 1, -2), (3, 2, -2), (4, 3, -2), (5, 4, -2),
                                                 (6, 1, 3))]}
        rule = 'dressing excluded by the mesh converter (%s)'
        omitted = [{'reference': 1, 'reason': rule % 'flora_'}, {'reference': 2, 'reason': rule % 'flora_'},
                   {'reference': 3, 'reason': rule % 'scum_'}, {'reference': 4, 'reason': rule % 'flora_'},
                   {'reference': 5, 'reason': rule % 'lantern_hook'}, {'reference': 6, 'reason': rule % 'flora_'},
                   {'reference': 7, 'reason': 'outside runtime coverage'}]
        # 4: the town flora draws it (a grass sprite); 5: a lantern hook (SEYDA-FRAME-DEFERRED-REFS-69, not a plant);
        # 6: outside the frame's owned cells (its neighbour frame draws it)
        got = seyda.restored_plants(index, omitted, drawn={4}, settings=SETTINGS)
        self.assertEqual([r['number'] for r in got], [1, 2, 3])
        # under method 2 the roots become sprites; the lily pad and the muck pond's disc are flat and keep their mesh
        self.assertEqual([seyda.sprite_plant(index['models'][r['model_index']]['source']) for r in got],
                         [False, True, False])

    def test_the_frame_places_the_organic_containers_nothing_else_draws(self):
        from chim import seyda_plants as seyda
        with Data() as data:
            # DRAWN: the stash stump (the town flora draws it) and the mushroom (the harvest's own entity); the chest is
            # no organic container (the containers that open place it); 300001: outside the owned cells
            got = seyda.plant_container_refs(data, audit_rows(), have=set(), drawn={479183, 248920}, settings=SETTINGS)
        self.assertEqual(sorted(r['number'] for r in got), [266400, 462200])

    def test_a_plant_the_frame_places_is_hidden_on_the_pick_by_its_p_rows(self):
        # one rule with every CHIM-drawn plant (PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69): the frame places each such plant as
        # a CHIM placement of its own number, so effect_links gives its pieces 'P' rows, which plant_hide and
        # focus_respawn switch (aw_inventory.c)
        import effect_links as L
        from chim import seyda_plants as seyda
        from ref_identity import stable_ref
        with Data() as data:
            placed = seyda.plant_container_refs(data, audit_rows(), have=set(), drawn={479183, 248920},
                                                settings=SETTINGS)
            plants = L.picked_plants(data)
        numbers = sorted(r['number'] for r in placed)
        self.assertEqual(numbers, [266400, 462200])
        self.assertTrue({stable_ref('Morrowind.esm', n) for n in numbers} <= set(plants))
        world = {'frames': [(0, {'cell': (-2, -8)}, [{'owned': [{'pid': 700 + k, 'ref': n}
                                                                for k, n in enumerate(numbers)]}])], 'models': []}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'maps').mkdir()
            saved = L.map_entities
            L.map_entities = lambda p: []
            try:
                rows = L.area_rows(Path(tmp), world, {}, {}, plants=plants)
            finally:
                L.map_entities = saved
        got = sorted(r for v in rows.values() for r in v)
        self.assertEqual(got, [(L.KIND_PLACE, 0, 700 + k, stable_ref('Morrowind.esm', n)) for k, n in enumerate(numbers)])

    def test_the_switch_is_a_content_input_with_its_public_default(self):
        from chim import seyda_plants
        from prepare_focus import PLANT_PICK
        value = json.loads((ROOT / 'config/outdoor-plants.json').read_text(encoding='utf-8'))
        got = seyda_plants.methods()
        self.assertEqual((got['seyda_plants'], got['stash_stump'], value['format']), (1, 1, 1))
        # the stashes the switch means are the pick's stashes (a stash keeps its window)
        self.assertEqual(got['stashes'], frozenset(s.casefold() for s in PLANT_PICK['stashes']))
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'config').mkdir()
            (Path(tmp) / 'config/outdoor-plants.json').write_text(json.dumps(dict(value, seyda_plants=3)))
            with self.assertRaises(ValueError):
                seyda_plants.methods(tmp)

    def test_the_town_stage_counts_the_plants_as_the_frames_own(self):
        import chim_town
        from chim.seyda_plants import ADDITIONS
        self.assertEqual(ADDITIONS, ('plants_restored', 'plant_containers', 'plant_collision_only'))
        maps = {'sn000': [{'classname': 'func_wall', 'model': '*1', 'aw_ref': '100'}]}
        parity = {'plants_restored': [266881], 'plant_containers': [266400]}
        refused, record = chim_town.seyda_static_check(maps, ['sn000'], [100, 266881, 266400], parity)
        self.assertEqual((refused, record['chim_only']), ([], []))
        # undeclared, the same placements are CHIM statics the town does not hold
        _, record = chim_town.seyda_static_check(maps, ['sn000'], [100, 266881, 266400], {})
        self.assertEqual(record['chim_only'], [266400, 266881])

    def test_a_declared_plant_is_bound_to_its_rule(self):
        from chim import seyda_plants as chim_town
        with tempfile.TemporaryDirectory() as tmp:
            catalogue = Path(tmp) / 'source-catalogue.json'
            rows = [{'number': 266400, 'type': 'CONT', 'model': 'f\\flora_bc_podplant_01.nif',
                     'position': [-16243.9, -61735.1, -30.2]},
                    {'number': 266881, 'type': 'STAT', 'model': 'f\\terrain_bc_scum_03.nif',
                     'position': [-13000.0, -76000.0, 1.0]},
                    {'number': 300001, 'type': 'STAT', 'model': 'f\\flora_bc_knee_01.nif',
                     'position': [5 * 8192.0 + 100, -8 * 8192.0, 0.0]}]
            catalogue.write_text(json.dumps({'references': rows}))
            got = chim_town.seyda_plant_check(catalogue, {'plants_restored': [266881], 'plant_containers': [266400]},
                                              [266881, 266400])
            self.assertEqual(got['plants_restored'], [266881])
            with self.assertRaises(ValueError) as e:
                chim_town.seyda_plant_check(catalogue, {'plants_restored': [300001]}, [300001])
            self.assertIn('outside the owned cells', str(e.exception))
            with self.assertRaises(ValueError) as e:
                chim_town.seyda_plant_check(catalogue, {'plant_containers': [266400]}, [])
            self.assertIn('not a placement of the frame', str(e.exception))


class SpriteMethod(unittest.TestCase):
    def test_method_2_writes_a_sprite_row_and_its_file(self):
        # config/outdoor-plants.json method 2: a root the frame leaves to a sprite is an aw_flora row of the town frame
        # map with its reference, from a sprite file of its own under the stage's id1 (the room plants' bake)
        from chim import seyda_plants as P
        raw = b'IDSP' + bytes(52) + bytes([7, 255, 7, 7])
        with tempfile.TemporaryDirectory() as tmp:
            parts, id1 = Path(tmp) / 'scenery', Path(tmp) / 'id1'
            parts.mkdir()
            ref = {'number': 266895, 'model_index': 0, 'scale': 1.0, 'position': [-13000.0, -76000.0, -31.0],
                   'rotation_radians': [0.0, 0.0, 0.5]}
            (parts / 'scenery-index.json').write_text(json.dumps(
                {'models': [{'source': 'meshes/f/flora_bc_knee_01.nif'}], 'references': [ref]}))
            with mock.patch('interior_plants.bake_models',
                            return_value={'meshes/f/flora_bc_knee_01.nif': (raw, (2.0, -1.0))}), \
                    mock.patch('prepare_tree_sprites.validate_sprite'):
                rows, record = P.seyda_plant_sprites({'plant_sprites': [266895]}, parts / 'scenery-index.json', None,
                                                     bytes(768), [-2816.0, -17920.0, 0.0], id1)
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual((row['classname'], row['aw_ref'], row['angles']), ('aw_flora', '266895', '0 0 0'))
            self.assertRegex(row['model'], r'^progs/aw_flora/f_[0-9a-f]{16}\.spr$')
            self.assertEqual((id1 / row['model']).read_bytes(), raw)
            self.assertEqual(record['sprites'][0]['reference'], 266895)
            # nothing under method 1: the parity record names no sprite
            self.assertEqual(P.seyda_plant_sprites({}, parts / 'scenery-index.json', None, bytes(768), [0, 0, 0],
                                                   id1)[0], [])


class FloraDrawCensus(unittest.TestCase):
    def rows(self):
        def row(model, routes, organic=False, marker=False):
            return {'model': model, 'kind': None, 'type': 'CONT' if organic else 'STAT', 'id': model, 'organic': organic,
                    'routes': routes, 'master': 'Morrowind.esm', 'presented': False, 'marker': marker}
        return ([row('f\\flora_bc_podplant_01.nif', [], organic=True)] * 3 +
                [row('f\\flora_bc_podplant_01.nif', ['chim_static'], organic=True)] * 5 +
                [row('f\\flora_bc_grass_01.nif', ['flora_sprite'])] * 2 +
                [row('x\\flora_ashtree_07.nif', [])] +
                [row('marker_divine.nif', [], marker=True)])

    def test_a_plant_drawn_by_no_route_fails_the_count(self):
        import flora_draw_census as C
        t = C.tally(self.rows())
        self.assertEqual((t['not_drawn'], t['not_drawn_organic']), (4, 3))
        problems = C.verdict(t)
        self.assertEqual(len(problems), 1)
        self.assertIn('3 of 8 placements of f\\flora_bc_podplant_01.nif are drawn by no route', problems[0])
        # the markers are counted, never judged; the one ash tree of cell 10,1 is a known gap with its entry
        self.assertEqual(t['markers'], {'marker_divine.nif': {'none': 1}})
        self.assertEqual(C.verdict(C.tally(self.rows()[3:])), [])

    def test_a_stronghold_stage_piece_drawn_by_no_route_is_named(self):
        # UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72: every stage part of the stronghold at Uvirith's Grave is carried
        # since v0.0.72, so its pod buds and mushrooms are no known gap any more: a build that leaves one out is named
        import flora_draw_census as C
        rows = [dict(r, model='x\\flora_t_podbud_01.nif', id='flora_t_pc_hold_podbud_01') for r in self.rows()[-2:-1]]
        problems = C.verdict(C.tally(rows * 2))
        self.assertEqual(len(problems), 1)
        self.assertIn('2 of 2 placements of x\\flora_t_podbud_01.nif are drawn by no route', problems[0])
        for model in ('x\\flora_t_podbud_01.nif', 'x\\flora_t_podbud_02.nif', 'x\\flora_t_podbud_03.nif',
                      'x\\flora_t_podbud_04.nif', 'x\\flora_t_mushroom_01.nif', 'x\\flora_t_mushroom_02.nif'):
            self.assertNotIn(model, C.KNOWN_GAPS)

    def test_the_dev7_world_fails_the_count(self):
        # the v0.0.69-dev7 run's measurement (tools/flora_draw_census.py summary, by model): 546 placements drawn by
        # no route; since v0.0.72 the stronghold's stage pieces are no known gap (UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72)
        import flora_draw_census as C
        dev7 = {'models': [{'model': m, 'placed': p, 'not_drawn': n} for m, p, n in (
            ('f\\flora_bc_lilypad_01.nif', 1049, 170), ('f\\flora_bc_podplant_01.nif', 137, 22),
            ('f\\terrain_bc_scum_01.nif', 136, 16), ('x\\flora_t_podbud_01.nif', 269, 2))]}
        problems = C.verdict(dev7)
        self.assertEqual(len(problems), 4)
        self.assertTrue(any('flora_t_podbud_01' in p for p in problems))

    def test_every_known_gap_names_its_register_entry(self):
        import flora_draw_census as C
        register = (ROOT / 'docs/bugs/bugs.json').read_text(encoding='utf-8')
        for model, (entry, count) in C.KNOWN_GAPS.items():
            self.assertIn('"%s"' % entry, register, model)
            self.assertGreater(count, 0)
        self.assertEqual(sum(c for _, c in C.KNOWN_GAPS.values()), 1)

    def test_the_census_reads_the_subjects_by_the_dressing_rules_fragments(self):
        import flora_draw_census as C
        from prepare_mesh_bsp import DRESSING_EXCLUDED
        self.assertTrue(set(C.SUBJECT_TERMS) <= set(DRESSING_EXCLUDED))
        self.assertTrue(C.flora_model('f\\terrain_bc_scum_02.nif'))
        self.assertTrue(C.flora_model('x\\flora_t_podbud_01.nif'))
        self.assertFalse(C.flora_model('x\\ex_gnisis_roadmarker_01.nif'))
        self.assertEqual(C.stable((2 << 22) + 33009), (2 << 20) + 33009)    # a merged number of Bloodmoon's
        self.assertEqual(C.stable(266400), 266400)

    def test_the_builder_runs_the_count_after_a_passed_image(self):
        src = (ROOT / 'tools/build.py').read_text(encoding='utf-8')
        self.assertIn('        container_count_step(args, run)\n        flora_count_step(args, run)\n', src)


if __name__ == '__main__':
    unittest.main()
