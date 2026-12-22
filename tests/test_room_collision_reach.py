# SPDX-License-Identifier: GPL-3.0-only
"""ROOM-COLLISION-OUTSIDE-RECORD-BOX-76: a room placement whose collision reaches past its drawn box.

The engine moves a box in a CHIM room only against the placements whose RECORD box the move meets (engine/aga/src/chim/
chim_room.c ChimRoom_Clip, the collision broadphase; SightClip the same for the sight and the pick). The record box
was the placement's drawn box (its model's own faces, one unit outward), so collision a model carries past its faces
was traced only where a move also came near the faces. Of the v0.0.75 release build's 141,991 room placements, 3,767
in 510 of the 1,326 room records carried collision more than 2 units past their stored box (tools/chim/room_reach.py);
every such model measured takes its collision from the original's own collision node. Among them the floor plate of
the Dome of Serlyn in Sotha Sil (room ri2fc7e42bc8, reference 0x406457, act_sotha_collide00): drawn as a 6-unit block
at its origin, its collision a walkway 121 by 247 units at the height of the floor, 164 units past the box.

Here, on a synthetic copy of that plate (the release record's origin and turn, its model's drawn box and two of its
pieces): chim.interior.record_reach widens a placement's box to its collision whatever the placement is, and leaves a
model whose collision lies inside its faces as it was (its record byte for byte); the three writers of room record
boxes (Store.add_room, the fine dressing's store_dressing, the end-pose table's store_poses) use it; a walk over the
plate as the engine's broadphase takes the placements finds the plate's ground the whole way; and the measure reads a
record. The mover parts' case (HEART-CHAMBER-FLOOR-FALL-THROUGH-75) stays in tests/test_heart_chamber_floor.py."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / 'tools', ROOT / 'src'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
from chim import interior as I  # noqa: E402
from chim import placed as P  # noqa: E402
from chim.world import stored_box  # noqa: E402

# the player's box (engine/aga/qc/world.qc PutClientInServer setsize) and the engine's step down onto the ground
PLAYER_MINS, PLAYER_MAXS = (-7.32, -7.12, -16.625), (7.32, 7.12, 16.625)
STEP_DOWN = 16.0                         # sv_phys.c AW_STEP_SNAP: a walker's ground test reaches this far down

# The Dome of Serlyn's plate as the v0.0.75 release build holds it (room units): placement 0x406457, store model
# act_sotha_collide00@s1, origin and yaw from its record, the model-frame box of its drawn faces, and two of its eleven
# collision pieces (the walkway along its length and the square round the dome's centre the ring sits in)
PLATE_REF = 0x406457
PLATE_ORIGIN = (1088.0, 1280.0, 3120.25)
PLATE_ANGLES = (0.0, -270.0, 0.0)
PLATE_DRAWN = ((-3.0, -3.0, -3.0), (3.0, 3.0, 3.0))
PLATE_PIECES = [((-78.94, -26.0, 11.8), (167.98, 26.0, 12.2)),
                ((-54.02, -60.52, 12.05), (54.02, 60.52, 12.69))]
PLATE_BOX = ((1084, 1276, 3116), (1092, 1284, 3125))     # the release record's box (its drawn faces)
# a walk over the plate: along the walkway between the machine doors and round the centre to the levers
WALK = [(1088.0, float(y)) for y in range(1215, 1441, 15)] + [(1140.0, 1279.0), (1038.0, 1280.0)]


def corners(lo, hi):
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def lumps_with(pieces):
    """A model image's lumps with only what these tests read: the piece table (lump 4) of PIECES."""
    lumps = [b''] * 15
    lumps[4] = P.piece_table([(corners(lo, hi),) for lo, hi in pieces])
    return lumps


def placed_pieces(origin, angles, pieces):
    """Each piece's box placed in the room (exact for the quarter turns used here)."""
    return [P.placed_box(origin, angles, lo, hi) for lo, hi in pieces]


def holds(box, lo, hi):
    return all(box[0][k] <= lo[k] and hi[k] <= box[1][k] for k in range(3))


class Room:
    """A synthetic room stored by Store.add_room and read back: its placements as the record holds them, and each
    placement's pieces placed in the room."""

    def __init__(self, parts, name='ri2fc7e42bc8', cell='Sotha Sil, Dome of Serlyn'):
        store = I.Store()
        self.pieces = {}

        def model_id(variant, textures):
            mid = len(self.pieces)
            self.pieces[mid] = variant['_pieces']
            return mid
        store.model_id = model_id
        variants, placements = {}, []
        for k, (ref, origin, angles, drawn, pieces) in enumerate(parts):
            variants[(k,)] = {'name': 'part%d' % k, 'lo': drawn[0], 'hi': drawn[1], 'lumps': lumps_with(pieces),
                              '_pieces': pieces}
            placements.append({'ref': ref, 'variant': (k,), 'origin': origin, 'angles': angles})
        self.room = {'room': name, 'cell': cell, 'bounds': ((800, 1000, 3000), (1400, 1600, 3500)),
                     'spec': {'placements': placements, 'variants': variants, 'textures': {}},
                     'levels': {}, 'tints': {}, 'fallbacks': []}
        self.data, _ = store.add_room(self.room)
        self.placements = I.read_room_record(self.data)['placements']

    def placed(self, p):
        return placed_pieces(p['origin'], p['angles'], self.pieces[p['model']])

    def ground(self, x, y, engine):
        """The top of the collision under (x, y): of every placement's pieces, or (ENGINE) of those of the placements
        whose record box the walker's ground test meets (chim_room.c ChimRoom_Clip: the move from the feet standing
        on the collision's own ground STEP_DOWN down, widened by the player's box and one unit)."""
        tops = [(hi[2], p) for p in self.placements for lo, hi in self.placed(p)
                if lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1]]
        if not tops:
            return None
        top = max(t for t, _ in tops)
        if not engine:
            return top
        feet = top + 0.25
        start, end = (x, y, feet - PLAYER_MINS[2]), (x, y, feet - PLAYER_MINS[2] - STEP_DOWN)
        low = [min(start[k], end[k]) + PLAYER_MINS[k] - 1 for k in range(3)]
        high = [max(start[k], end[k]) + PLAYER_MAXS[k] + 1 for k in range(3)]
        met = [t for t, p in tops if all(low[k] <= p['box'][1][k] and high[k] >= p['box'][0][k] for k in range(3))]
        return max(met) if met else None


def plate():
    return Room([(PLATE_REF, PLATE_ORIGIN, PLATE_ANGLES, PLATE_DRAWN, PLATE_PIECES)])


class RecordReachTests(unittest.TestCase):
    def test_collision_past_the_drawn_box_widens_the_box_to_hold_it(self):
        lo, hi = PLATE_DRAWN
        reach = I.record_reach(lo, hi, lumps_with(PLATE_PIECES))
        self.assertEqual([[round(v, 2) for v in side] for side in reach],
                         [[-78.94, -60.52, -3.0], [167.98, 60.52, 12.69]])
        # placed and stored as the record stores it, at any turn: every piece corner inside, and the drawn faces
        for angles in (PLATE_ANGLES, (0.0, 0.0, 0.0), (12.0, 35.0, -5.73)):
            box = stored_box(*P.placed_box(PLATE_ORIGIN, angles, *reach))
            for point in P.place_points([c for a, b in PLATE_PIECES for c in corners(a, b)], PLATE_ORIGIN, angles):
                for k in range(3):
                    self.assertTrue(box[0][k] <= point[k] <= box[1][k], (angles, tuple(point), box))
            self.assertTrue(holds(box, *stored_box(*P.placed_box(PLATE_ORIGIN, angles, lo, hi))))

    def test_collision_inside_the_drawn_box_keeps_the_box_given(self):
        lo, hi = (-80.0, -62.0, -4.0), (170.0, 62.0, 14.0)
        reach = I.record_reach(lo, hi, lumps_with(PLATE_PIECES))
        self.assertIs(reach[0], lo)
        self.assertIs(reach[1], hi)
        # no collision at all: the drawn box
        for lumps in (lumps_with([]), [b''] * 15, None):
            self.assertEqual(I.record_reach(*PLATE_DRAWN, lumps), PLATE_DRAWN)

    def test_a_mover_part_and_any_other_placement_take_the_same_box(self):
        # the rule no longer asks what the placement is (HEART-CHAMBER-FLOOR-FALL-THROUGH-75 made it for the mover
        # parts only); a placement's box follows from its model alone
        from object_movers import MOVER_BASE
        boxes = set()
        for ref in (PLATE_REF, MOVER_BASE + 1, (5 << 24) | PLATE_REF):
            room = Room([(ref, PLATE_ORIGIN, PLATE_ANGLES, PLATE_DRAWN, PLATE_PIECES)])
            boxes.add(room.placements[0]['box'])
        self.assertEqual(len(boxes), 1)


class StoredRoomTests(unittest.TestCase):
    def test_the_plates_record_box_holds_its_collision(self):
        room = plate()
        p = room.placements[0]
        self.assertNotEqual(p['box'], PLATE_BOX)
        for lo, hi in room.placed(p):
            self.assertTrue(holds(p['box'], lo, hi), (p['box'], lo, hi))

    def test_the_engine_finds_the_plates_ground_on_the_whole_walk(self):
        room = plate()
        missing = [(x, y) for x, y in WALK if room.ground(x, y, engine=True) != room.ground(x, y, engine=False)]
        self.assertEqual(missing, [], 'the engine traces no ground here (the record box misses the collision)')
        for x, y in WALK:
            # the walkway's top, or the square's round the centre (the turn puts the model's y along the room's x)
            square = 1088 - 60.52 <= x <= 1088 + 60.52 and 1280 - 54.02 <= y <= 1280 + 54.02
            self.assertAlmostEqual(room.ground(x, y, engine=False), PLATE_ORIGIN[2] + (12.69 if square else 12.2),
                                   delta=0.01)

    def test_a_placement_whose_collision_lies_inside_its_faces_is_stored_as_before(self):
        # the same room stored with the model's collision (inside its faces) and without any: the same bytes
        drawn = ((-80.0, -62.0, -4.0), (170.0, 62.0, 14.0))
        with_pieces = Room([(PLATE_REF, PLATE_ORIGIN, PLATE_ANGLES, drawn, PLATE_PIECES)])
        without = Room([(PLATE_REF, PLATE_ORIGIN, PLATE_ANGLES, drawn, [])])
        self.assertEqual(with_pieces.data, without.data)


class DressingAndPoseTests(unittest.TestCase):
    """The two other writers of a room record box: the fine dressing's records (chim.room_dressing.store_dressing,
    written after the room's own) and the end-pose table's model rows (chim.anim_poses.store_poses, whose box the
    engine takes while the pose is shown, chim_room.c ChimRoom_PoseModel)."""

    def test_a_dressing_placements_box_holds_its_collision(self):
        from chim import room_dressing as D
        from chim.interior import STORE, Store
        from chim.room_records import read_room_record
        lumps = lumps_with(PLATE_PIECES)
        variants = {('wall',): {'name': 'wall', 'lo': (-8.0, -8.0, 0.0), 'hi': (8.0, 8.0, 64.0)},
                    ('plate',): {'name': 'plate', 'lo': PLATE_DRAWN[0], 'hi': PLATE_DRAWN[1], 'lumps': lumps}}
        placements = [{'ref': 1, 'variant': ('wall',), 'origin': (1000.0, 1200.0, 3100.0), 'yaw': 0.0},
                      {'ref': PLATE_REF, 'variant': ('plate',), 'origin': PLATE_ORIGIN, 'angles': PLATE_ANGLES}]
        room = {'room': 'ri2fc7e42bc8', 'cell': 'Sotha Sil, Dome of Serlyn',
                'bounds': ((800, 1000, 3000), (1400, 1600, 3500)),
                'spec': {'placements': placements, 'variants': variants, 'textures': {}},
                'levels': {1: 40, PLATE_REF: 41}, 'tints': {}, 'fallbacks': [], 'fine_dressing': [PLATE_REF]}

        def store():
            s = Store()

            def model_id(variant, textures):
                for i, (name, _, _) in enumerate(s.model_records):
                    if name == variant['name']:
                        return i
                s.model_records.append((variant['name'], variant['name'].encode(), None))
                s.current_bytes += 1
                return len(s.model_records) - 1
            s.model_id = model_id
            return s
        whole, _ = store().add_room(dict(room, fine_dressing=None))
        plain, part = D.split(room)
        s = store()
        data, row = s.add_room(plain)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / STORE / 'rooms' / 'ri2fc7e42bc8.crm'
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
            D.store_dressing(s, tmp, 'ri2fc7e42bc8', part, [('plate',)], {'ri2fc7e42bc8': row})
            dressed = path.read_bytes()
        back = read_room_record(dressed)['placements']
        self.assertEqual([p['ref'] for p in back], [1, PLATE_REF])
        for lo, hi in placed_pieces(back[1]['origin'], back[1]['angles'], PLATE_PIECES):
            self.assertTrue(holds(back[1]['box'], lo, hi), (back[1]['box'], lo, hi))
        # and the room dressed afterwards is the room stored with its dressing in one go
        self.assertEqual(dressed, whole)

    def test_an_end_pose_rows_box_holds_its_collision(self):
        from chim.anim_poses import read_pose_table, store_poses
        from chim.interior import STORE

        class FakeStore:
            def __init__(self):
                self.model_records, self.packs = [], []

            def close_pack(self):
                pass

            def model_id(self, variant, textures):
                for i, (name, image, _) in enumerate(self.model_records):
                    if image == variant['image']:
                        return i
                self.model_records.append((variant['name'], variant['image'], None))
                return len(self.model_records) - 1
        store = FakeStore()
        store.model_id({'name': 'plate', 'image': b'plate'}, {})
        records = [b'\x01' * 56]
        parts = {'ri2fc7e42bc8': (((800, 1000, 3000), (1400, 1600, 3500)), [0], records,
                                  {PLATE_REF: (0, PLATE_ORIGIN, PLATE_ANGLES, PLATE_BOX)})}
        spec = {'placements': [{'ref': PLATE_REF, 'variant': 0}], 'textures': {},
                'variants': [{'name': 'plate@idle2', 'image': b'posed', 'lo': PLATE_DRAWN[0], 'hi': PLATE_DRAWN[1],
                              'lumps': lumps_with(PLATE_PIECES)}]}
        room = {'poses': [{'ref': PLATE_REF, 'group': 'idle2', 'kind': 'model', 'pseudo': 0, 'seconds': 2.0,
                           'loop': 2.0, 'id': 'act_sotha_collide00'}], 'pose_spec': spec}
        rows = {'ri2fc7e42bc8': {'room': 'ri2fc7e42bc8', 'models': 1}}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / STORE / 'rooms').mkdir(parents=True)
            store_poses(store, tmp, [('ri2fc7e42bc8', room)], rows, parts)
            table = read_pose_table(Path(tmp) / STORE / 'poses.txt')
        self.assertEqual([(t[2], t[3]) for t in table], [('idle2', 'M')])
        box = table[0][7]
        for lo, hi in placed_pieces(PLATE_ORIGIN, PLATE_ANGLES, PLATE_PIECES):
            self.assertTrue(holds(box, lo, hi), (box, lo, hi))
        self.assertEqual(box, stored_box(*P.placed_box(PLATE_ORIGIN, PLATE_ANGLES,
                                                       *I.record_reach(*PLATE_DRAWN, lumps_with(PLATE_PIECES)))))


class MeasureTests(unittest.TestCase):
    """tools/chim/room_reach.py, the measure over a built store, on one placement of a record."""

    def test_a_placement_measured(self):
        from chim import room_reach as R
        reach = I.collision_reach(lumps_with(PLATE_PIECES))
        p = {'pid': 12, 'ref': PLATE_REF, 'model': 3605, 'origin': PLATE_ORIGIN, 'angles': PLATE_ANGLES,
             'box': PLATE_BOX}
        row = R.placement_row('ri2fc7e42bc8', p, PLATE_DRAWN, reach, {3605: 'i/act_sotha_collide00@s1'})
        self.assertEqual((row['side'], row['stored_as'], row['changes'], row['widens']), ('+y', 'drawn', True, True))
        self.assertAlmostEqual(row['past'], 1280 + 167.98 - 1284, delta=0.05)
        made = tuple(tuple(v) for v in row['made'])
        for lo, hi in placed_pieces(PLATE_ORIGIN, PLATE_ANGLES, PLATE_PIECES):
            self.assertTrue(holds(made, lo, hi))
        # stored with the rule: nothing left past it, nothing to change
        again = R.placement_row('ri2fc7e42bc8', dict(p, box=made), PLATE_DRAWN, reach)
        self.assertEqual((again['past'], again['stored_as'], again['changes']), (0.0, 'union', False))
        # a model without collision is not a row; the worst side and the union
        self.assertIsNone(R.placement_row('ri2fc7e42bc8', p, PLATE_DRAWN, None))
        self.assertEqual(R.past(((0, 0, 0), (10, 10, 10)), ((-1.0, 2.0, 3.0), (4.0, 5.0, 13.5))), (3.5, '+z'))
        self.assertEqual(R.past(((0, 0, 0), (10, 10, 10)), ((1.0, 2.0, 3.0), (4.0, 5.0, 6.0))), (0.0, ''))
        self.assertEqual(R.union(((0, 0, 0), (1, 1, 1)), ((-1, 0, 0), (1, 2, 1))), ((-1.0, 0.0, 0.0), (1.0, 2.0, 1.0)))


if __name__ == '__main__':
    unittest.main()
