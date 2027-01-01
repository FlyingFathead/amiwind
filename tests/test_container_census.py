# SPDX-License-Identifier: GPL-3.0-only
"""tools/container_census.py: the world-wide container count (CONTAINER-WINDOW-59): the box count
(OUTDOOR-CONTAINER-AIM-66), the engine rules it judges by against the engine's source, the area records' keys, the
verdict, and the committed measurement (docs/performance/CONTAINERS.json): a container that stops opening fails here."""
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

MEASUREMENT = ROOT / 'docs' / 'performance' / 'CONTAINERS.json'


class ContainerCensusTests(unittest.TestCase):
    def test_box_field_is_told_from_a_record_id(self):
        import container_census as cc
        box = struct.pack('<7f', 30, 20, 10, 1, 0, 0, 0) + bytes(4)
        self.assertTrue(cc.is_box(box))
        self.assertFalse(cc.is_box(b'contain_com_sack_01'.ljust(32, b'\0')))
        self.assertFalse(cc.is_box(bytes(32)))

    def test_window_counts_boards_and_boxed_containers(self):
        import container_census as cc
        import prepare_focus as pf
        box = struct.pack('<7f', 30, 20, 10, 1, 0, 0, 0) + bytes(4)

        def row(kind, action, field):
            return bytes([ord(kind), 0, action, 0]) + bytes(60) + field

        cells = [(pf.exterior_key(0, 0), [row('C', 1, box), row('N', 0, box), row('C', 1, b'odd'.ljust(32, b'\0'))]),
                 (pf.exterior_key(5, 5), [row('C', 1, box)])]
        index, body, at = [], [], 0
        for key, rows in cells:
            index.append(struct.pack('<III', key, at, len(rows))); body += rows; at += len(rows)
        payload = b'AWF3' + struct.pack('<I', len(cells)) + b''.join(index) + b''.join(body)
        got = cc.window_boxes(payload)
        self.assertEqual((got['exterior_containers_boxed'], got['exterior_containers_unboxed']), (2, 1))
        self.assertEqual(got['most_boxes_in_a_window'], 2)

    def test_engine_holds_the_most_boxes_counted(self):
        # the census of the original data (13 November 2026): at most 154 boards and boxed containers in a 3 x 3 window;
        # PLANT-BOX-AIM-69 (27 November 2026): with the boxes of the plants that open, 1,183, past the 256 of before: as
        # many boxes as rows, so the box table never runs out before the rows (every box belongs to a row)
        import prepare_focus as pf
        inventory = (ROOT / 'engine/aga/src/aw_inventory.c').read_text(encoding='utf-8')
        self.assertIn('#define FOCUS_BOARDS 1536', inventory)
        self.assertIn('#define FOCUS_ROWS 1536', inventory)
        self.assertEqual(pf.WINDOW_BOXES, 1536)
        self.assertEqual(pf.WINDOW_BOXES, pf.WINDOW_ROWS)

    def test_the_rules_judged_by_are_the_engines(self):
        # the count judges by this tree's engine: each rule the census names is the one the engine source has
        import container_census as cc
        inventory = (ROOT / 'engine/aga/src/aw_inventory.c').read_text(encoding='utf-8')
        room = (ROOT / 'engine/aga/src/chim/chim_room.c').read_text(encoding='utf-8')
        self.assertTrue(cc.CONTAINER_EDICT_ROWS_KEPT)
        self.assertIn("else if(focus_rows[j].kind=='C' && focus_rows[j].reference!=AW_REF_COURTYARD_BARREL)"
                      "focus_rows[j].live=1;", inventory)
        self.assertIn("if((row->kind=='I' || row->kind=='C') && row->live && view_ref && row->reference==view_ref){",
                      inventory)
        self.assertTrue(cc.CONTAINER_KEY_OPENS)
        self.assertIn('aw_lock_pass(row->reference,AW_AreaContainerKey(row->reference,key,sizeof(key))?key:NULL)',
                      inventory)
        self.assertTrue(cc.ROOM_STABLE_IDS)
        # LOCKPICK-OPEN-67: a pick in the right hand, or a Touch Open, on the aimed container unlocks it for good
        security = (ROOT / 'engine/aga/src/aw_security.c').read_text(encoding='utf-8')
        self.assertTrue(cc.CONTAINER_PICK_OPENS)
        self.assertIn('if(AW_InventoryAimedContainer(&t->reference,t->origin,t->name,sizeof(t->name),&t->level,'
                      '&t->original,&t->owned))', security)
        self.assertIn('if(r==AW_SEC_SUCCESS && aw_object_lock)aw_object_lock(t->reference,0,0);', security)
        # ChimRoom_Has, ChimRoom_RefLight (MIST-STATIC-WHITE-SCREEN-79), ChimRoom_RayRef, ChimRoom_Hide,
        # ChimRoom_PoseModel (MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68) and ChimRoom_Adopt (MWSCRIPT-ROTATE-NO-ENTITY-59: a
        # placement a script names), every one by the same rule
        self.assertEqual(room.count('RoomRefIs (i, reference)'), 6)
        self.assertEqual((cc.FOCUS_ROWS, cc.FOCUS_BOARDS), (1536, 1536))

    def test_merged_room_numbers_read_as_stable_ids(self):
        # REF-IDENTITY-MERGED-MASTER-66: a room record's merged number (2^22 x master + number) is the stable id
        # (2^20 x master + number) of tools/ref_identity.py; the base game's numbers are both
        import container_census as cc
        from ref_identity import stable_ref
        self.assertEqual(cc.stable_of_merged((1 << 22) | 1003), (1 << 20) | 1003)
        self.assertEqual(cc.stable_of_merged((2 << 22) | 26190), stable_ref('Bloodmoon.esm', 26190))
        self.assertEqual(cc.stable_of_merged(484481), 484481)
        self.assertEqual(cc.stable_of_merged((1 << 24) | 1002), 1002)      # a cut piece's bits left out

    def test_area_record_names_the_containers_key(self):
        # LOCKED-CONTAINERS-NEVER-OPEN-67: the key of a container travels in its area record (index + 1, 0 none)
        import container_census as cc
        import prepare_area_tables as pat
        rows = [bytes([ord('C'), 0, 1, 40]) + struct.pack('<I', ref) + bytes(88) for ref in (7000, 7001)]
        items = {}
        for ident in ('chest_key', 'gold_001'):
            row = bytearray(pat.ITEM_ROW); row[0:len(ident)] = ident.encode(); row[64:68] = b'Name'
            items[ident] = bytes(row)
        containers = {7000: (0, [('gold_001', 5)]), 7001: (0, [('gold_001', 1)])}
        record, _ = pat.area(rows, {}, containers, {}, {'7000': [0, 'chest_key']}, items, {})
        index, at = pat.pack_index([(11, record)], 24 + 12)
        payload = b'AWA1' + struct.pack('<IIIII', 1, 0, 0, 0, 0) + index + record
        got = cc.read_area_containers(payload)[1]
        self.assertEqual(got[7000][:3], (1, 0, 40))
        self.assertEqual(got[7000][3], sorted(items).index('chest_key') + 1)
        self.assertEqual(got[7001][3], 0)

    def test_verdict_refuses_a_new_gap_and_a_larger_one(self):
        import container_census as cc
        known = {'locked': ('LOCKED-CONTAINERS-NEVER-OPEN-67', 10)}
        self.assertEqual(cc.verdict({'gaps': {'locked': {'containers': 10}}}, known), [])
        self.assertEqual(len(cc.verdict({'gaps': {'locked': {'containers': 11}}}, known)), 1)
        self.assertEqual(len(cc.verdict({'gaps': {'drawn as a brush': {'containers': 1}}}, known)), 1)

    def test_committed_measurement_holds(self):
        # the newest measurement of docs/performance/CONTAINERS.json: every gap has its register entry and stays
        # within its count (a container that stops opening, or a new reason, fails the gate)
        import container_census as cc
        data = json.loads(MEASUREMENT.read_text(encoding='utf-8'))
        newest = data['measurements'][-1]
        self.assertEqual(newest['schema'], cc.SCHEMA)
        self.assertEqual(cc.verdict(newest), [])
        bugs = {b['id'] for b in json.loads((ROOT / 'docs/bugs/bugs.json').read_text(encoding='utf-8'))}
        for reason, (ids, _count) in cc.KNOWN_GAPS.items():
            for ident in ids.split():
                self.assertIn(ident, bugs, reason)
        # the totals add up: what opens is aimable, what is aimable is drawn, what is drawn is in the build
        for master, sides in newest['totals'].items():
            for side, v in sides.items():
                self.assertTrue(v['opens'] <= v['aimable'] <= v['drawn'] <= v['in_build'] <= v['to_open'],
                                (master, side))

    def test_outdoors_drawn_is_what_every_stores_frames_draw(self):
        # CENSUS-LOCKED-STALE-REASON-72: the count read the scenery indexes of the island's store alone (its regions and
        # Seyda Neen's own exports, SEYDA-CONTAINERS-NOT-DRAWN-67), so Solstheim's 452 containers and 15 near Seyda
        # Neen that the frames draw counted as not drawn. Outdoors drawn is now the frames' own placements of every CHIM
        # world store of the run, the plant count's route (flora_draw_census.chim_static), read on the build's workers.
        from unittest import mock
        import container_census as cc
        import flora_draw_census
        seen = {}

        def frames(run, jobs, log):
            seen['args'] = (run, jobs)
            return {cc.stable_ref('Bloodmoon.esm', 26190): [('bloodmoon-solstheim', (-20, 23))]}, 7
        with mock.patch.object(flora_draw_census, 'chim_static', frames):
            drawn, count = cc.world_drawn('/run', jobs=3)
        self.assertEqual(seen['args'], ('/run', 3))
        self.assertEqual((set(drawn), count), ({cc.stable_ref('Bloodmoon.esm', 26190)}, 7))

    def test_a_lock_a_pick_can_open_opens(self):
        # CENSUS-LOCKED-STALE-REASON-72: since v0.0.70 a lockpick or the Open spell opens a container's lock
        # (LOCKPICK-OPEN-67); the count still said "lockpicks and the Open spell are not in the game yet" of 1,142. A
        # lock opens by its key (named by its area record), else by a pick when the data's best one can pick its level;
        # a lock past every pick with no key is a class of its own; a key the area record does not name stays a gap.
        import container_census as cc

        def box(lock, keyed=False, pickable=True):
            return {'lock': lock, 'keyed': keyed, 'pickable': pickable}
        self.assertEqual(cc.lock_verdict(box(0), 0), ('unlocked', None))
        self.assertEqual(cc.lock_verdict(box(40, keyed=True), 3), ('key', None))
        self.assertEqual(cc.lock_verdict(box(40), 0), ('pick', None))
        self.assertEqual(cc.lock_verdict(box(100), 0), ('pick', None))
        how, gap = cc.lock_verdict(box(40, pickable=False), 0)
        self.assertIsNone(how)
        self.assertIn('past every lockpick and no key', gap)
        how, gap = cc.lock_verdict(box(40, keyed=True), 0)
        self.assertEqual(how, 'pick')
        self.assertIn('the area record does not name it', gap)
        # the rules of before: the v0.0.69 engine (key only) and the v0.0.66 one (nothing opens a lock)
        self.assertIn('not in the game yet', cc.lock_verdict(box(40), 0, key_opens=True, pick_opens=False)[1])
        self.assertIn('the engine has no key use', cc.lock_verdict(box(40), 0, **{
            k: v for k, v in cc.RULES_V066.items() if k in ('key_opens', 'pick_opens')})[1])

    def test_the_pick_reach_is_the_originals_chance(self):
        # the highest level a lockpick of the data can pick at all: (0.2 agility + 0.1 luck + Security) x quality x
        # fFatigueBase + fPickLockMult x level above 0 at the natural cap (aw_security_rules.c AW_SecurityPickChance)
        import container_census as cc

        def record(tag, fields):
            body = b''.join(k.encode() + struct.pack('<I', len(v)) + v for k, v in fields)
            return tag.encode() + struct.pack('<III', len(body), 0, 0) + body

        def lock(ident, quality):
            return record('LOCK', [('NAME', ident.encode() + b'\0'), ('LKDT', struct.pack('<fifi', 1, 10, quality, 25))])

        def gmst(name, value):
            return record('GMST', [('NAME', name.encode() + b'\0'), ('FLTV', struct.pack('<f', value))])
        self.assertIsNone(cc.pick_reach(gmst('fPickLockMult', -1)))
        self.assertEqual(cc.pick_reach(lock('pick_apprentice_01', 1.0)), 162)          # 130 x 1.25 = 162.5
        # the game data's best tool: the Skeleton Key, quality 5: every lock of the data (at most 100) can be picked
        self.assertEqual(cc.pick_reach(lock('pick_apprentice_01', 1.0) + lock('skeleton_key', 5.0)), 812)
        self.assertEqual(cc.pick_reach(lock('p', 1.0) + gmst('fPickLockMult', -2.0) + gmst('fFatigueBase', 1.0)), 64)
        self.assertGreater(cc.pick_reach(lock('p', 1.0) + gmst('fPickLockMult', 0.0)), 100000)

    def test_a_room_record_is_read_from_the_interiors_stage_when_the_image_holds_none(self):
        # CONTAINER-COUNT-LOOSE-ROOM-PATH-68: an image whose room store sits on the world partition has no chimi/ in its
        # boot id1; the count read only id1 and stopped at the first room map (the v0.0.68 release build's report was
        # not made). The record is found in the run's CHIM interiors stage, and a missing one is still refused.
        import tempfile
        import container_census as cc
        from chim import format as F
        from chim.room_records import ROOM_BLOCK, ROOM_KIND, FORMAT_VERSION
        maps_entities = '{\n"classname" "worldspawn"\n"_aw_cell_int" "12"\n"_chim_world" "chimi"\n"_chim_room" "r"\n}\n'
        body = maps_entities.encode('latin-1') + b'\0'
        bsp = struct.pack('<i', 29) + struct.pack('<ii', 4 + 15 * 8, len(body)) + bytes(14 * 8) + body
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / cc.MAPS).mkdir(parents=True)
            (run / cc.MAPS / 'r.chim').write_bytes(bsp)
            with self.assertRaises(ValueError):
                cc.room_record_of(run, run / cc.MAPS / 'r.chim')
            at = F.HEADER.size + ROOM_BLOCK.size
            record = F.header(ROOM_KIND, 0, at, at, at, version=FORMAT_VERSION) + ROOM_BLOCK.pack(0, 0, 0, 1, 1, 1, 0, 0)
            (run / cc.STAGE_ROOMS / 'chimi/rooms').mkdir(parents=True)
            (run / cc.STAGE_ROOMS / 'chimi/rooms/r.crm').write_bytes(record)
            got = cc.room_record_of(run, run / cc.MAPS / 'r.chim')
            self.assertEqual(got['placements'], [])

    def test_open_container_ids_leave_out_plants_and_unnamed(self):
        import open_containers as oc

        def sub(tag, data):
            return tag.encode() + struct.pack('<I', len(data)) + data

        def cont(ident, name, flag):
            body = sub('NAME', ident.encode() + b'\0') + (sub('FNAM', name.encode() + b'\0') if name else b'') + \
                sub('FLAG', struct.pack('<I', flag))
            return b'CONT' + struct.pack('<III', len(body), 0, 0) + body

        raw = cont('Crate_01', 'Crate', 8) + cont('flora_kelp', 'Kelp', 9) + cont('hidden', '', 8)
        self.assertEqual(oc.open_container_ids(raw), frozenset({'crate_01'}))


if __name__ == '__main__':
    unittest.main()
