# SPDX-License-Identifier: GPL-3.0-only
"""dbg tp's categories and Beings (v0.0.66, TP-MENU-CATEGORY-FILTER-66, DBG-TP-TO-NPC-66) on synthetic masters: the
names list's four categories; a unique person (Fargoth) outdoors; a unique creature (Vivec) in a room, at its point in
the room's units; one name in two places (Dagoth Ur, listed once per place); a common kind (slaughterfish) listed
once with its placements file; a being whose room the image does not hold (left out, named); the expansion tags (a
tagged place, a tagged being, a tagged room; a base cell an expansion edits keeps its plain name); the search finds a
tagged label by its plain name. The engine's being route (DBG-TP-BEING-RESIDENT-NOT-FOUND-69, tests/aga_tpbeing_test.c):
a living person or creature found by its record id although its edict health is 0, the player stood beside it on its
floor and facing it, a being that joins the scene after the arrival found by the frame tick."""
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import tp_places_lut as T  # noqa: E402
from test_tp_places import SRC, UBSAN, cell, rec, ref, sub, z  # noqa: E402


def actor(tag, ident, name):
    return rec(tag, [sub('NAME', z(ident)), sub('FNAM', z(name))])


def head(masters=()):
    subs = [sub('HEDR', b'\0' * 300)]
    for m in masters:
        subs += [sub('MAST', z(m)), sub('DATA', struct.pack('<Q', 0))]
    return rec('TES3', subs)


def base():
    out = head()
    out += actor('NPC_', 'fargoth', 'Fargoth') + actor('CREA', 'vivec_god', 'Vivec')
    out += actor('CREA', 'dagoth_ur_1', 'Dagoth Ur') + actor('CREA', 'dagoth_ur_2', 'Dagoth Ur')
    out += actor('CREA', 'slaughterfish', 'Slaughterfish') + actor('NPC_', 'hidden_one', 'Hidden One')
    out += cell('Seyda Neen', -2, -9, False, [ref(1, 'fargoth', (-11000, -71000, 120))] +
                [ref(10 + i, 'slaughterfish', (-12000 - 500 * i, -72000, -300)) for i in range(4)])
    out += cell('Bitter Coast Region', -3, -9, False, [ref(20, 'slaughterfish', (-20000, -72000, -300))])
    out += cell('Vivec, Palace of Vivec', 0, 0, True, [ref(30, 'vivec_god', (400, 800, 80))])
    out += cell('Dagoth Ur, Facility Cavern', 0, 0, True, [ref(31, 'dagoth_ur_1', (40, 80, 0))])
    out += cell("Akulakhan's Chamber", 0, 0, True, [ref(32, 'dagoth_ur_2', (-40, 0, 16))])
    out += cell('Unbuilt Cave', 0, 0, True, [ref(33, 'hidden_one', (0, 0, 0))])
    return out


def tribunal():
    out = head(['Morrowind.esm'])
    out += actor('NPC_', 'almalexia', 'Almalexia')
    out += cell('Mournhold, Great Bazaar', 0, 0, True, [ref(40, 'almalexia', (0, 0, 0))])
    out += cell('Seyda Neen', -2, -9, False)                    # an edit of a base cell: stays untagged
    return out


def bloodmoon():
    return head(['Morrowind.esm']) + cell('Raven Rock', -25, 19, False)


ROOMS = {'vivec, palace of vivec': 'rvivec', 'dagoth ur, facility cavern': 'rdagoth1',
         "akulakhan's chamber": 'rakula', 'mournhold, great bazaar': 'mhbazaar'}


class Beings(unittest.TestCase):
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
        base_cells = T.exterior_cells(data / 'Morrowind.esm')
        cls.table, cls.report = T.build_master(cls.master, base_cells, {(-25, 19)}, tags)
        cls.table_places = cls.table
        cls.table, _ = T.add_rooms(cls.table, ROOMS, T.interior_names(cls.master), cls.report['room_tags'])
        cls.table, cls.beings = T.add_beings(cls.table, cls.master, ROOMS, cls.report['beings_exterior'],
                                             cls.report['record_tags'], offsets={})
        cls.rows = {r['name']: r for r in T.read_table(cls.table)}
        cls.id1 = Path(cls.tmp.name) / 'id1'
        cls.id1.mkdir()
        cls.held = T.write_list(cls.id1, cls.table, cls.beings['kind_files_data'])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_four_categories_in_the_names_list(self):
        names = T.read_names((self.id1 / T.NAMES).read_bytes())
        self.assertEqual([n for _, n in names], [r['name'] for r in T.read_table(self.table)])
        by = dict((n, c) for c, n in names)
        self.assertEqual(by['Seyda Neen'], T.CAT_EXTERIOR)
        self.assertEqual(by['Vivec, Palace of Vivec (interior)'], T.CAT_INTERIOR)
        self.assertEqual(by['Fargoth'], T.CAT_BEING)
        self.assertEqual(self.held, len((self.id1 / T.NAMES).read_bytes()) - T.HEADER + 4 * len(names))

    def test_unique_person_outdoors(self):
        r = self.rows['Fargoth']
        self.assertEqual((r['id'], r['map'], r['x'], r['y'], r['z']), ('fargoth', '', -11000, -71000, 120))
        self.assertTrue(r['flags'] & T.F_BEING and not r['flags'] & T.F_NEAREST)

    def test_unique_creature_in_a_room(self):
        r = self.rows['Vivec']
        self.assertEqual((r['id'], r['map']), ('vivec_god', 'rvivec'))
        self.assertEqual((r['x'], r['y'], r['z']), (100, 200, 20))          # the room's units (x 0.25)
        self.assertTrue(r['flags'] & T.F_ROOM)

    def test_one_name_in_two_places(self):
        self.assertEqual(self.rows['Dagoth Ur, Facility Cavern']['id'], 'dagoth_ur_1')
        self.assertEqual(self.rows["Dagoth Ur, Akulakhan's Chamber"]['map'], 'rakula')
        self.assertNotIn('Dagoth Ur', self.rows)

    def test_common_kind_to_the_nearest(self):
        r = self.rows['Slaughterfish']
        self.assertTrue(r['flags'] & T.F_NEAREST)
        self.assertEqual(r['map'], T.kind_file_name('Slaughterfish'))
        kind = (self.id1 / T.KIND_DIR / (r['map'] + '.tpk')).read_bytes()
        self.assertEqual(kind[:8], b'AWTK\x00\x01\x00\x40')
        self.assertEqual(struct.unpack_from('>I', kind, 8)[0], 5)
        self.assertEqual(len(kind), 16 + 5 * 64)
        self.assertEqual(sum(1 for n in self.rows if n.startswith('Slaughterfish')), 1)

    def test_being_outside_the_image_left_out_and_named(self):
        self.assertFalse(any(n.startswith('Hidden One') for n in self.rows))
        self.assertIn('Hidden One (Unbuilt Cave)', self.beings['beings_not_built'])

    def test_expansion_tags(self):
        self.assertIn('Raven Rock (Bloodmoon)', self.rows)                         # a tagged place
        self.assertIn('Almalexia (Tribunal)', self.rows)                           # a tagged being
        self.assertIn('Mournhold, Great Bazaar (Tribunal) (interior)', self.rows)  # a tagged room
        self.assertIn('Seyda Neen', self.rows)                                     # edited base cell: plain
        self.assertNotIn('Seyda Neen (Tribunal)', self.rows)
        self.assertEqual(T.untagged('Raven Rock (Bloodmoon)'), 'Raven Rock')

    def test_image_rooms_with_out_writes_its_report(self):
        """The image step's own route (build_aga write_world_doors: image_rooms with OUT set) on data with a common
        kind: the JSON report is written (no kind file bytes in it) and the kind file lands in id1/tpk."""
        import json
        work = Path(self.tmp.name) / 'image'
        id1, out = work / 'id1', work / 'out'
        id1.mkdir(parents=True)
        out.mkdir()
        (id1 / T.NAME).write_bytes(self.table_places)
        (out / 'tp-places-table.json').write_text(json.dumps(self.report), encoding='utf-8')
        report = T.image_rooms(id1, ROOMS, self.master, out)
        self.assertNotIn('kind_files_data', report)
        written = json.loads((out / 'tp-places-rooms.json').read_text(encoding='utf-8'))
        self.assertGreaterEqual(written['kinds'], 1)
        self.assertEqual(written['names_bytes_open'], report['names_bytes_open'])
        self.assertTrue((id1 / T.KIND_DIR / (T.kind_file_name('Slaughterfish') + '.tpk')).is_file())
        self.assertTrue((id1 / T.NAMES).is_file())

    def test_same_input_same_bytes(self):
        again, _ = T.add_beings(self.table, self.master, ROOMS, self.report['beings_exterior'],
                                self.report['record_tags'], offsets={})
        self.assertEqual(again, self.table)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class BeingArrivalNative(unittest.TestCase):
    def test_people_and_creatures_found_and_stood_beside(self):
        """DBG-TP-BEING-RESIDENT-NOT-FOUND-69: dbg tp lordvivec stands the player beside Vivec (a creature resident,
        edict health 0, a little in his floor, a wall and an Ordinator by him) on the floor, facing him; Dagoth Ur in
        the Facility Cavern the same; a dead being or a body of its id is none (the wait ends with one line); a person
        outdoors who joins after the arrival is found by the tick; leaving the scene or New Game drops a wait.
        DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74: dbg tp id stands the player only where the use key's focus is the
        object: the lighthouse's skill book on a slab (the first spot on the floor under its edge passed over), the
        tomb's scroll with an urn in front of the first spot; with no such spot nothing moves, the new count said.
        DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: dbg tp id ref <reference>: the table's placement by its reference (a
        copy of several by its own), else the map in play's own: a tree the table leaves out (a static of Solstheim,
        either numbering of its reference) teleported to and faced in reach of its drawn box, a room's table at once,
        a creature of the scene beside it; a reference nowhere said with what was looked through, nothing moved."""
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_tpbeing_test.c', [SRC / 'aw_tpplaces.c', SRC / 'aw_listbox_rules.c',
                                                                      SRC / 'aw_interact_rules.c'], cflags=UBSAN)


class BeingArrivalWiring(unittest.TestCase):
    def test_the_route_never_asks_the_edict_health_and_the_tick_is_wired(self):
        places = (SRC / 'aw_tpplaces.c').read_text(encoding='utf-8')
        beings = places[places.index('static int live_actor('):]
        self.assertNotIn('v.health<=0', beings)              # 0 is every living placed actor's edict health
        live = beings[:beings.index('static edict_t *player(void)')]
        self.assertIn('return !AW_ActorIsDead(e);', live)     # dead by its fight or its record (ACTOR-HEALTH-STATES-74)
        self.assertNotIn('v.health', live)
        self.assertEqual(beings.count('!live_actor(e)'), 2)  # the scene's being and the loaded exterior's
        self.assertIn('AW_TpBeingArrival(feet,p->v.mins[2],cand);', beings)   # the box on the being's floor
        self.assertIn('aw_tp_being_tick=being_tick;', places)
        # DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: the map's own placement is asked only when the table has no row of
        # the reference, and its box only for such a target (a table row's aim stays as it was)
        ref = places[places.index('static int ref_row('):]
        ref = ref[:ref.index('\n}\n')]
        self.assertLess(ref.index('AW_InteractRefFind('), ref.index('AW_TpMapRow('))
        self.assertIn('else if(tpid.maprow && reference==tpid.reference && AW_TpMapBox(reference,lo,hi))'
                      'box->from=TPID_BOX_MAP;', places)
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        tick = scene[scene.index('void AW_SceneTick(void) {'):]
        self.assertLess(tick.index('arrival_clear_tick();'), tick.index('if(aw_tp_being_tick)aw_tp_being_tick();'))
        self.assertLess(tick.index('if(aw_tp_being_tick)aw_tp_being_tick();'), tick.index('if(pending || !sv.active'))

    def test_the_standing_spot_asks_the_use_keys_own_focus(self):
        """DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74: the spot's focus is the frame's one focus (focus_kind) asked from
        that spot and view, with no hold of the frame before, and the player and the frame's focus put back; a being
        keeps the talk reach rule alone."""
        places = (SRC / 'aw_tpplaces.c').read_text(encoding='utf-8')
        spot = places[places.index('static int tpid_spot('):places.index('static int tpid_near(')]
        self.assertIn('if(focus && !tpid_focus_here(out,eye,aim)){*why=TPID_SPOT_FOCUS;continue;}', spot)
        self.assertIn('tpid_near(p,measured?&box:NULL,centre,hw,hh,measured,tpid_focus_rule());', places)
        self.assertIn('tpid_near(p,NULL,middle,half,(being->v.maxs[2]-being->v.mins[2])*.5f,1,0);', places)
        scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8')
        start = scene.index('int AW_SceneFocusFrom(const float *origin,const float *angles,unsigned *reference,edict_t **actor) {')
        body = scene[start:scene.index('\n}\n', start)]
        self.assertIn('focus_held_kind=AW_FOCUS_NONE;focus_actor=NULL;focus_stamp=-1;', body)
        self.assertIn('kind=focus_kind();', body)
        self.assertLess(body.index('kind=focus_kind();'), body.index('VectorCopy(was_origin,p->v.origin);'))
        self.assertIn('aw_focus_last=held_last;focus_stamp=-1;', body)
        # the placed rows stay those of where he stands while he is moved (an outdoor spot past a cell's edge would
        # read the next cells' rows and start the placed list again)
        self.assertLess(body.index('AW_PlacedFocusPin(1);'), body.index('VectorCopy(origin,p->v.origin);'))
        self.assertLess(body.index('VectorCopy(was_origin,p->v.origin);'), body.index('AW_PlacedFocusPin(0);'))
        inventory = (SRC / 'aw_inventory.c').read_text(encoding='utf-8')
        refresh = inventory[inventory.index('static void focus_refresh(const edict_t *p){'):]
        self.assertTrue(refresh.split('\n')[2].strip().startswith('if(focus_pinned && focus_world==sv.worldmodel)return;'))


if __name__ == '__main__':
    unittest.main()
