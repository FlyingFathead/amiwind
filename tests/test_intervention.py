# SPDX-License-Identifier: GPL-3.0-only
"""Divine and Almsivi Intervention (DIVINE-ALMSIVI-INTERVENTION-74, docs/MAGIC_EFFECTS.md "Divine and Almsivi
Intervention").

Rules from OpenMW 0.53 (read, not copied): apps/openmw/mwmechanics/spelleffects.cpp 476-502 (on the player alone;
refused, and the player who cast it told sTeleportDisabled, while a script disables teleporting; else the nearest
"divinemarker" or "templemarker"), apps/openmw/mwworld/worldimp.cpp 3176-3230 (from an interior: the doors, cell by
cell, the cells of one step in the order of their names), 3232-3300 (outdoors: the smallest square ring of grid cells,
then the earliest place along it from its south-west corner) and 3323-3337 (the player put at the marker, nobody along;
none found: nothing). The engine's rules and its reading of the table run natively (tests/aga_intervention_test.c);
here the build's table (tools/intervention_markers.py), the engine read against the tool's own answers, the wiring and
the sounds; with AMIWIND_DATA_FILES set, also the masters' own markers and places."""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tests'))
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
NATIVE = os.name != 'nt' and shutil.which('cc')

import intervention_markers as im   # noqa: E402


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


def marker(kind, ref, cell, x, y, z=0.0, interior=False, rot=0.0):
    obj = 'divinemarker' if kind == 'D' else 'templemarker'
    return {'kind': kind, 'object': obj, 'reference': ref, 'cell': cell, 'interior': interior,
            'grid': [0, 0] if interior else [im.grid(x), im.grid(y)], 'position': [float(x), float(y), float(z)],
            'rotation_radians': [0.0, 0.0, rot]}


def door(source, destination, x=0.0, y=0.0, z=0.0):
    """A teleport door of SOURCE (an interior) to DESTINATION (an interior's name, or '' outdoors at x y z)."""
    return {'source_cell': source, 'source_interior': True, 'destination_cell': destination,
            'destination_interior': bool(destination), 'destination': {'position': [x, y, z],
                                                                       'rotation_radians': [0.0, 0.0, 0.0]}}


def graph(cells, doors):
    out = {name.casefold(): {'name': name, 'doors': []} for name in cells}
    for d in doors:
        out[d['source_cell'].casefold()]['doors'].append(d)
    return out


# the masters' twelve exterior markers (tools/intervention_markers.py show), their original x y
EXTERIOR = [marker('D', 8422231, 'Fort Frostmoth', -174583.7, 143874.7), marker('T', 270737, 'Gnisis', -86657.1, 93694.3),
            marker('D', 270736, 'Gnisis', -80346.6, 90558.0), marker('T', 270735, 'Balmora', -22130.6, -8582.8),
            marker('D', 270734, 'Buckmoth Legion Fort', -13359.7, 43071.2),
            marker('T', 270732, 'Ald-ruhn', -8583.3, 55240.6), marker('D', 270730, 'Moonmoth Legion Fort', -5074.9, -18578.3),
            marker('D', 270728, 'Pelagiad', 5738.1, -56058.8), marker('D', 270726, 'Ebonheart', 8703.1, -100602.0),
            marker('T', 270725, 'Vivec, Temple', 32878.6, -99093.0), marker('T', 481623, 'Molag Mar', 110666.0, -61664.9),
            marker('D', 270723, 'Wolverine Hall', 148881.7, 28453.8)]


def at(cell_x, cell_y):
    return (cell_x + 0.5) * im.CELL_UNITS, (cell_y + 0.5) * im.CELL_UNITS


@unittest.skipUnless(NATIVE, 'native fixtures run on Linux with a host C compiler, including the Docker gate')
class Rules(unittest.TestCase):
    def test_the_choice_the_ring_and_the_table(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_intervention_test.c', [SRC / 'aw_intervention_rules.c'],
                                               cflags=UBSAN)


class Outdoors(unittest.TestCase):
    """worldimp.cpp 3232-3300: the square ring, then the place along it; the original's own examples (the UESP pages
    on both effects): Gnaar Mok to Balmora, not Ald'ruhn; Telasero to Ebonheart, not Pelagiad; Solstheim's Almsivi
    Intervention to Gnisis, its Divine Intervention to Fort Frostmoth."""

    def pick(self, obj, cell):
        return im.destination(obj, EXTERIOR, {}, at=at(*cell))['cell']

    def test_the_ring_counts_from_the_south_west_corner(self):
        self.assertEqual(im.ring(0, 0), (0, 0))
        places = [im.ring(dx, dy)[1] for dx, dy in ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))]
        self.assertEqual(places, list(range(8)))
        self.assertEqual(im.ring(5, 5)[0], im.ring(5, 0)[0])         # the square measure, not the straight line
        self.assertEqual(im.grid(-0.5), -1)
        self.assertEqual(im.grid(8192), 1)

    def test_the_places_the_original_names(self):
        self.assertEqual(self.pick('templemarker', (-8, 3)), 'Balmora')          # Gnaar Mok
        self.assertEqual(self.pick('divinemarker', (9, -7)), 'Ebonheart')        # Telasero
        self.assertEqual(self.pick('templemarker', (-24, 19)), 'Gnisis')         # Raven Rock
        self.assertEqual(self.pick('divinemarker', (-24, 19)), 'Fort Frostmoth')
        self.assertEqual(self.pick('divinemarker', (-2, -9)), 'Pelagiad')        # Seyda Neen
        self.assertEqual(self.pick('templemarker', (-2, -9)), 'Vivec, Temple')

    def test_a_straight_line_would_choose_otherwise(self):
        # the first two cases above are the ones where the measure matters: the nearest cell by a straight line
        # between the cells differs
        def straight(obj, cell):
            rows = [m for m in EXTERIOR if m['object'] == obj]
            return min(rows, key=lambda m: (m['grid'][0] - cell[0]) ** 2 + (m['grid'][1] - cell[1]) ** 2)['cell']
        self.assertEqual(straight('templemarker', (-8, 3)), 'Ald-ruhn')
        self.assertEqual(straight('divinemarker', (9, -7)), 'Pelagiad')

    def test_one_ring_the_earlier_place_a_tie_the_first(self):
        rows = [marker('D', 1, 'north-west', -100, 8292), marker('D', 2, 'south-east', 8292, -100),
                marker('D', 3, 'south-east again', 8300, -50)]
        self.assertEqual(im.closest_outdoors(rows, 100, 100)['reference'], 2)
        rows.append(marker('D', 4, 'here', 10, 10))
        self.assertEqual(im.closest_outdoors(rows, 100, 100)['reference'], 4)
        self.assertIsNone(im.closest_outdoors([], 0, 0))


class Inside(unittest.TestCase):
    """worldimp.cpp 3176-3230: from an interior, the doors, cell by cell."""

    def test_the_first_door_outdoors_gives_the_place(self):
        cells = graph(['Seyda Neen, Census and Excise Office'],
                      [door('Seyda Neen, Census and Excise Office', '', *at(-2, -9))])
        self.assertEqual(im.destination('divinemarker', EXTERIOR, cells, cell='seyda neen, census and excise office')
                         ['cell'], 'Pelagiad')

    def test_a_marker_on_the_way_wins_over_a_door_further_on(self):
        rows = EXTERIOR + [marker('T', 9, 'Temple', 0, 0, interior=True)]
        cells = graph(['Plaza', 'Temple', 'Hall', 'Yard'], [door('Plaza', 'Hall'), door('Plaza', 'Temple'),
                                                            door('Hall', 'Yard'), door('Yard', '', *at(-8, 3))])
        self.assertEqual(im.destination('templemarker', rows, cells, cell='Plaza')['cell'], 'Temple')
        # the Divine one is not inside: one step further, the yard's door to Gnaar Mok gives Buckmoth
        self.assertEqual(im.destination('divinemarker', rows, cells, cell='Plaza')['cell'], 'Buckmoth Legion Fort')
        # with the door outdoors one step nearer, in a cell named before the temple's, that door wins
        cells = graph(['Plaza', 'Temple', 'Hall'], [door('Plaza', 'Hall'), door('Plaza', 'Temple'),
                                                    door('Hall', '', *at(-8, 3))])
        self.assertEqual(im.destination('templemarker', rows, cells, cell='Plaza')['cell'], 'Balmora')

    def test_the_cells_of_one_step_by_name_case_ignored(self):
        # two cells one step away, each with a door outdoors to another place: the first by name decides
        cells = graph(['Start', 'b hall', 'A Hall'], [door('Start', 'b hall'), door('Start', 'A Hall'),
                                                      door('b hall', '', *at(9, -7)), door('A Hall', '', *at(-24, 19))])
        self.assertEqual(im.destination('divinemarker', EXTERIOR, cells, cell='Start')['cell'], 'Fort Frostmoth')
        self.assertLess(im.name_order('A Hall'), im.name_order('b hall'))
        self.assertLess(im.name_order('_'), im.name_order('Z'))            # '_' before the letters, lowered
        self.assertLess(im.name_order('\xe9'), im.name_order('a'))           # a byte past 127 counts as negative

    def test_no_way_out_and_a_loop_find_nothing(self):
        cells = graph(['Halls', 'Vault'], [door('Halls', 'Vault'), door('Vault', 'Halls')])
        self.assertIsNone(im.destination('divinemarker', EXTERIOR, cells, cell='Halls'))
        self.assertIsNone(im.destination('divinemarker', EXTERIOR, {}, cell='Nowhere'))

    def test_the_interior_markers_are_never_the_ring_s(self):
        rows = EXTERIOR + [marker('D', 9, 'Court', *at(-2, -9), interior=True)]
        self.assertEqual(im.destination('divinemarker', rows, {}, at=at(-2, -9))['cell'], 'Pelagiad')


class Table(unittest.TestCase):
    def rows(self):
        return EXTERIOR + [marker('D', 4216534, 'Mournhold, Royal Palace: Courtyard', -879.8, -8.5, interior=True),
                           marker('T', 4216535, 'Mournhold, Temple Courtyard', -28.5, -1880.5, interior=True)]

    def test_the_letters_are_the_engine_s(self):
        engine = re.search(r'static const char letters\[\]="([^"]+)";', code('aw_intervention_rules.c')).group(1)
        self.assertEqual(engine, im.LETTERS)
        self.assertIn('#define AW_INTERVENTION_MARKERS %d' % len(im.LETTERS), code('aw_intervention.h'))
        self.assertIn('#define AW_INTERVENTION_FILE "%s"' % im.FILE, code('aw_intervention.h'))
        self.assertIn('#define AW_INTERVENTION_MAGIC "%s"' % im.FORMAT, code('aw_intervention.h'))

    def test_the_text_round_trips(self):
        rows = self.rows()
        landings = [(im.GLOBAL, [m['position'][0], m['position'][1], 32.0], 90.0) for m in rows[:-1]] + \
                   [(im.NOT_HELD, [0.0, 0.0, 0.0], 0.0)]
        raw = im.text(rows, landings, [([-12, -30], [1, 2], 3)], {1: '79', 3: 'CD'}, 4)
        back = im.parse(raw)
        self.assertEqual(back['presented'], [[-12, -30, 1, 2, 3]])
        self.assertEqual([m['reference'] for m in back['markers']], [m['reference'] for m in rows])
        self.assertEqual(back['markers'][-1]['map'], '-')
        self.assertEqual([m['outdoors'] for m in back['markers']], [1] * 12 + [0, 0])
        self.assertEqual(back['rooms'], ['79', '--', 'CD', '--'])
        self.assertTrue(raw.endswith(b'79\n--\nCD\n--\n'))
        self.assertNotIn(b'\r', raw)
        for line in raw.split(b'\n'):
            self.assertLess(len(line), 200)

    def test_room_letters_by_the_door_search(self):
        rows = self.rows()
        cells = graph(['Census', 'Mournhold, Great Bazaar', 'Mournhold, Temple Courtyard', 'Clockwork'],
                      [door('Census', '', *at(-2, -9)), door('Mournhold, Great Bazaar', 'Mournhold, Temple Courtyard'),
                       door('Mournhold, Temple Courtyard', 'Mournhold, Great Bazaar')])
        numbers = {'census': 1, 'mournhold, great bazaar': 2, 'mournhold, temple courtyard': 3, 'clockwork': 4,
                   'a cell of a master not selected': 5}
        letters = im.room_letters(rows, cells, numbers)
        # Census: Pelagiad (7) and Vivec (9); the bazaar: no Divine marker reached, the temple's own; none; none
        self.assertEqual(letters, {1: '79', 2: '-D', 3: '-D', 4: '--', 5: '--'})

    def test_landings_in_this_image(self):
        from town_interiors import arrival_yaw
        ext = marker('D', 1, 'Pelagiad', 5738.1, -56058.8, 1794.7, rot=1.5707963)
        self.assertEqual(im.landing(ext, {}, {}, lambda p: True, {}),
                         (im.GLOBAL, [5738.1, -56058.8, 1794.7 + im.LIFT], arrival_yaw(1.5707963)))
        self.assertEqual(im.landing(ext, {}, {}, lambda p: False, {})[0], im.NOT_HELD)
        room = marker('T', 2, 'Mournhold, Temple Courtyard', -28.5, -1880.5, 550.6, interior=True)
        self.assertEqual(im.landing(room, {}, {}, lambda p: True, {})[0], im.NOT_HELD)
        target, point, _yaw = im.landing(room, {'mournhold, temple courtyard': 'rid_temple'}, {}, lambda p: True, {})
        self.assertEqual(target, 'rid_temple')
        self.assertAlmostEqual(point[0], -28.5 * 0.25, places=3)
        places = {'mournhold, temple courtyard': {'cell': 'Mournhold, Temple Courtyard', 'block': [4, -30],
                                                  'size': [2, 2], 'offset': [40938.0, -237647.0]}}
        target, point, _yaw = im.landing(room, {}, places, lambda p: True, {})
        self.assertEqual((target, point), (im.GLOBAL, [40909.5, -239527.5, 550.6 + im.LIFT]))


@unittest.skipUnless(NATIVE, 'native fixtures run on Linux with a host C compiler, including the Docker gate')
class EngineReadsTheToolsTable(unittest.TestCase):
    """The engine's lookup in a table this tool wrote gives the tool's own answer, place by place."""

    def test_every_answer_the_same(self):
        import test_aga_native_source as native
        rows = Table().rows()
        cells = graph(['Census', 'Mournhold, Great Bazaar', 'Mournhold, Temple Courtyard', 'Clockwork'],
                      [door('Census', '', *at(-2, -9)), door('Mournhold, Great Bazaar', 'Mournhold, Temple Courtyard'),
                       door('Mournhold, Temple Courtyard', 'Mournhold, Great Bazaar')])
        numbers = {'census': 1, 'mournhold, great bazaar': 2, 'mournhold, temple courtyard': 3, 'clockwork': 4}
        letters = im.room_letters(rows, cells, numbers)
        landings = [(im.GLOBAL, [m['position'][0], m['position'][1], 32.0], 0.0) for m in rows]
        raw = im.text(rows, landings, [([-12, -30], [2, 1], 2)], letters, 4)
        index = {id(m): i for i, m in enumerate(rows)}
        runs = []
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / im.FILE
            path.write_bytes(raw)
            for cell in [(-2, -9), (-8, 3), (9, -7), (-24, 19), (-22, 17), (15, 5), (0, -40), (40, 40), (-60, -60)]:
                for obj, kind in im.KINDS:
                    found = im.destination(obj, rows, cells, at=at(*cell))
                    runs.append([str(path), kind, '1', str(cell[0]), str(cell[1]), '0',
                                 str(index[id(found)] if found else -1)])
            for number, key in [(1, 'census'), (2, 'mournhold, great bazaar'), (3, 'mournhold, temple courtyard'),
                                (4, 'clockwork')]:
                for obj, kind in im.KINDS:
                    found = im.destination(obj, rows, cells, cell=key)
                    runs.append([str(path), kind, '0', '0', '0', str(number), str(index[id(found)] if found else -1)])
            # the district's block (-12..-11, -30): the bazaar's search (number 2)
            for obj, kind in im.KINDS:
                found = im.destination(obj, rows, cells, cell='mournhold, great bazaar')
                runs.append([str(path), kind, '1', '-11', '-30', '0', str(index[id(found)] if found else -1)])
            native.NativeSourceTests().compile_run('aga_intervention_test.c', [SRC / 'aw_intervention_rules.c'],
                                                   cflags=UBSAN, argument_sets=runs)


class Landing(unittest.TestCase):
    """The one landing of every effect carries them out (a cast spell or power, a scroll, an enchanted item, a potion);
    the move is the Recall's; the refusal is the Mark's and Recall's; the table is read only as one lands."""

    def setUp(self):
        host = code('aw_mwhost.c')
        self.land = body(host, 'int AW_MwscriptLandFrom(', '#ifdef AW_COMBAT_EFFECT_MAGNITUDE')
        self.branch = body(self.land, 'if(e[i].effect==AW_EFFECT_DIVINE_INTERVENTION || '
                           'e[i].effect==AW_EFFECT_ALMSIVI_INTERVENTION){', 'continue;')
        self.glue = body(code('aw_spellmark.c'), '/* ---- Divine and Almsivi Intervention', 'void AW_SpellInterventionReport')

    def test_their_own_branch_hit_look_first(self):
        self.assertIn('#include "aw_intervention.h"', code('aw_mwhost.c'))
        self.assertIn('#define AW_EFFECT_DIVINE_INTERVENTION 62', code('aw_intervention.h'))
        self.assertIn('#define AW_EFFECT_ALMSIVI_INTERVENTION 63', code('aw_intervention.h'))
        self.assertLess(self.land.index('AW_CastProtection('), self.land.index(self.branch))
        self.assertLess(self.land.index(self.branch), self.land.index('mag=m[i].flags&AW_MGEF_NO_MAGNITUDE'))
        self.assertLess(self.branch.index('AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);'),
                        self.branch.index('AW_SpellInterventionLand(e[i].effect,on_player,caster==sv_player || '
                                          '(!caster && on_player))'))

    def test_refused_like_mark_and_recall(self):
        self.assertIn('AW_InterventionAction(effect,on_player,AW_ControlAllowed(AW_CONTROL_TELEPORTING))', self.glue)
        refused = body(self.glue, 'case AW_INTERVENTION_REFUSED:', 'case AW_INTERVENTION_GO:')
        self.assertIn('if(by_player)teleport_disabled_notice();', refused)

    def test_the_recall_s_route_and_the_table_read_only_now(self):
        self.assertIn('AW_SceneSpellRecall(strcmp(m.map,"global")?NULL:m.point,m.map,m.point,m.yaw,0)', self.glue)
        find = body(self.glue, 'static int intervention_find(', 'static const char *intervention_how(')
        self.assertIn('COM_FOpenFile(AW_INTERVENTION_FILE,&f)', find)
        self.assertIn('fclose(f);', find)
        self.assertIn('AW_HudPlayerCell(&x,&y,id,sizeof(id),&region)', find)   # the place the debug HUD shows
        self.assertIn('AW_HudRoomNumber()', find)
        for line in code('aw_spellmark.c').splitlines():
            if line.startswith('static ') and '(' not in line.split('=')[0]:
                # counts only, and the last travel spell's record (tests/test_spell_mark.py LastTravelSpell): no
                # table kept
                self.assertTrue(line.startswith('static unsigned long ') or line == 'static aw_spelltrip_t trip;',
                                line)

    def test_the_summon_look_once_there(self):
        # OpenMW: VFX_Summon_end on the caster after the move (Recall has none); the engine's summon look on arrival
        self.assertIn('AW_MwscriptArrivalFlash();', body(self.glue, 'interventions++;', 'return 1;'))
        self.assertNotIn('AW_MwscriptArrivalFlash', code('aw_spellmark.c').split('/* ---- Divine and Almsivi')[0])
        host = code('aw_mwhost.c')
        tick = body(host, 'static void arrival_flash_tick(void){', '/* the creature of S')
        self.assertIn('if(arrival_flash_moved && cls.signon==SIGNONS){', tick)
        self.assertIn('summon_flash(sv_player->v.origin);', tick)
        self.assertIn('if(arrival_flash_until>0)arrival_flash_tick();', host)
        self.assertIn('arrival_flash_until=0;arrival_flash_moved=0;',
                      body(host, 'void AW_MwscriptNewGameReset(void){', 'unsigned long AW_MwscriptDigest(void){'))

    def test_the_room_number_is_the_hud_s(self):
        hud = code('aw_hud.c')
        self.assertIn('long AW_HudRoomNumber(void) {\n    cell_load();\n    return cell_number;\n}', hud)
        # declared beside its maker and its caller: quakedef.h is keyed by CHIM world stages (an edit rebuilds the world)
        self.assertIn('long AW_HudRoomNumber(void);\nlong AW_HudRoomNumber(void) {', hud)
        self.assertIn('long AW_HudRoomNumber(void);', code('aw_spellmark.c'))
        self.assertNotIn('AW_HudRoomNumber', code('quakedef.h'))

    def test_dbg_mark_spell_shows_them(self):
        self.assertIn('AW_SpellInterventionReport();', body(code('aw_spellmark.c'), 'void AW_SpellMarkReport(void)',
                                                            '/* ---- Divine and Almsivi Intervention'))


class Sounds(unittest.TestCase):
    """Their records name no sound and no look of their own (CSND, BSND, HSND, ASND absent, read from the three
    masters 2026-12-15), so the school's sounds play, as for Mark and Recall: the look table has no row of theirs and
    falls back to the Mysticism row."""

    def test_the_school_s_row(self):
        import prepare_magic as pm
        rows = dict(pm.EFFECTS)
        self.assertNotIn(62, rows.values())
        self.assertNotIn(63, rows.values())
        data = json.loads((ROOT / 'docs' / 'magic-parity.json').read_text(encoding='utf-8'))['rows']
        schools = {r['effect']: r['masters']['school'] for r in data if r['effect'] in (62, 63)}
        self.assertEqual(schools, {62: 'Mysticism', 63: 'Mysticism'})


class Build(unittest.TestCase):
    def test_the_image_step_writes_the_table(self):
        build = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        doors = body(build, 'def write_world_doors(', 'def write_door_check(')
        self.assertIn('intervention_markers.image_step(id1, out, master_raw, args.data_files, rooms, places,', doors)
        self.assertIn('aw_intervention_rules.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))
        shipped = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for path in ('engine/aga/src/aw_intervention.h', 'engine/aga/src/aw_intervention_rules.c',
                     'tools/intervention_markers.py', 'tests/aga_intervention_test.c', 'tests/test_intervention.py'):
            self.assertIn(path, shipped)

    def test_the_image_step_on_a_small_master(self):
        rows = Table().rows()
        cells = graph(['Census'], [door('Census', '', *at(-2, -9))])
        with tempfile.TemporaryDirectory() as tmp:
            from unittest import mock
            with mock.patch.object(im, 'read_markers', return_value=rows), \
                    mock.patch.object(im, 'door_graph', return_value=cells), \
                    mock.patch('cell_numbers.load_table', return_value=([{'cell': 'Census', 'number': 1},
                                                                         {'cell': 'Other', 'number': 2}], {})):
                receipt = im.image_step(tmp, tmp, b'', tmp, {}, {}, lambda p: True, {})
            back = im.parse((Path(tmp) / im.FILE).read_bytes())
            self.assertEqual(back['rooms'], ['79', '--'])
            self.assertEqual(receipt['rooms_reaching'], {'divinemarker': {'Pelagiad': 1},
                                                         'templemarker': {'Vivec, Temple': 1}})
            self.assertTrue((Path(tmp) / 'intervention-markers.json').is_file())


@unittest.skipUnless(os.environ.get('AMIWIND_DATA_FILES'), "requires the tester's own Morrowind data")
class Masters(unittest.TestCase):
    """The markers and places of the game's own data (AMIWIND_DATA_FILES with the three masters)."""

    @classmethod
    def setUpClass(cls):
        from mwad.masters import master_bytes
        from mwad.paths import child_ci
        data = Path(os.environ['AMIWIND_DATA_FILES'])
        names = [n for n in ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm') if child_ci(data, n) is not None]
        if len(names) < 3:
            raise unittest.SkipTest('the three masters are needed')
        raw = master_bytes(data, names)
        cls.markers, cls.cells = im.read_markers(raw), im.door_graph(raw)

    def test_the_markers(self):
        self.assertEqual(len(self.markers), 14)
        self.assertEqual(sum(m['interior'] for m in self.markers), 2)
        # one of a kind per cell: the store's order never decides between two
        keys = [(m['object'], m['cell'].casefold()) for m in self.markers]
        self.assertEqual(len(keys), len(set(keys)))

    def test_the_places(self):
        def to(obj, cell=None, place=None):
            found = im.destination(obj, self.markers, self.cells, cell=cell, at=at(*place) if place else None)
            return found and found['cell']
        self.assertEqual(to('divinemarker', 'Seyda Neen, Census and Excise Office'), 'Pelagiad')
        self.assertEqual(to('templemarker', 'Seyda Neen, Census and Excise Office'), 'Vivec, Temple')
        self.assertEqual(to('templemarker', place=(-8, 3)), 'Balmora')
        self.assertEqual(to('divinemarker', place=(9, -7)), 'Ebonheart')
        self.assertEqual(to('divinemarker', 'Raven Rock, Bar'), 'Fort Frostmoth')
        self.assertEqual(to('templemarker', 'Raven Rock, Bar'), 'Gnisis')
        self.assertEqual(to('divinemarker', 'Mournhold, Great Bazaar'), 'Mournhold, Royal Palace: Courtyard')
        self.assertEqual(to('templemarker', 'Mournhold, Great Bazaar'), 'Mournhold, Temple Courtyard')
        self.assertIsNone(to('divinemarker', 'Magas Volar'))
        self.assertIsNone(to('templemarker', 'Sotha Sil, Outer Flooded Halls'))


if __name__ == '__main__':
    unittest.main()
