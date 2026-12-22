# SPDX-License-Identifier: GPL-3.0-only
"""HEART-CHAMBER-FLOOR-FALL-THROUGH-75: crossing the rope bridge of Akulakhan's Chamber (map rifa4ef181ed) to the Heart
of Lorkhan, the player fell through the drawn ground beside the Heart.

The cut of an animated object into its mover parts (tools/object_movers.py cut_room, ENDGAME-CHAMBER-COLLAPSE-63, since
v0.0.72-dev6) leaves Akulakhan's authored collision (its RootCollisionNode) whole on its still part, whose own faces are
a small part of the object at its base. The room record stored each placement's drawn box, and the engine moves a box
only against the placements whose record box the move meets (engine chim/chim_room.c ChimRoom_Clip; a mover part's box
widened about its origin in x and y only, RoomLoad with ChimChunks_HingeRadius): no move near the Heart came near the
still part's box, so its ground there was never traced. Before the cut Akulakhan was one placement whose drawn box held
its whole collision (the model's drawn faces reach past its collision on every side).

Here a synthetic copy of the chamber's layout (the v0.0.75 release build's room record and store models, room units:
the bridge's part, Akulakhan's still part with its record and collision extents, the Heart's place) is stored as the
builder stores a room (chim.interior.Store.add_room), read back, and the path from the bridge to the Heart is walked as
the engine's broadphase takes the placements, against the ground the collision itself holds."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / 'tools', ROOT / 'src'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
from chim import interior as I  # noqa: E402
from chim import placed as P  # noqa: E402
from chim.world import stored_box  # noqa: E402
from object_movers import MOVER_BASE  # noqa: E402

# the player's box (engine/aga/qc/world.qc PutClientInServer setsize) and the engine's step down onto the ground
PLAYER_MINS, PLAYER_MAXS = (-7.32, -7.12, -16.625), (7.32, 7.12, 16.625)
STEP_DOWN = 16.0                         # sv_phys.c AW_STEP_SNAP: a walker's ground test reaches this far down

# The layout as the v0.0.75 release build's room record and store models hold it (room units; the parts' small turns
# left out, so the pieces are boxes). Akulakhan's still part (placement 0xF00001, store model 7398, mover 65535 in the
# room's track file): its record origin, the model-frame box of its own drawn triangles (its record box less the
# stored unit) and two collision pieces: one under its drawn faces, and the ground in front of the Heart (its pieces
# 292, 294 and 460 there, room y 906 to 1000, z -45 at the top: the drawn platform the moving parts show)
STILL_ORIGIN = (-6.73, 1062.27, -1315.05)
STILL_DRAWN = ((-186.27, -64.27, 139.05), (244.73, 138.73, 481.05))
STILL_PIECES = [((-186.0, -64.0, 140.62), (244.0, 138.0, 470.0)),
                ((-53.27, -156.27, 1262.05), (66.73, -62.27, 1270.05))]
# the rope bridge's part (placement 0xF00000, store model 7397, the SOLID flag: its own faces are its collision): its
# deck's slats (pieces 0 to 67) from room y 349 to 906.5, z -60.06 at the top at its end
BRIDGE_ORIGIN = (-0.89, 313.36, 3.79)
BRIDGE_DRAWN = ((-43.11, 29.64, -96.79), (41.89, 598.64, -4.79))
BRIDGE_PIECES = [((-40.0, 35.38, -72.0), (36.0, 593.14, -63.85))]
HEART = (-2.90, 967.61, -67.44)          # heart_akulakhan, reference 197602 (the room map's entity)
PATH = [(0.0, float(y)) for y in range(860, 956, 5)]   # the bridge's last stretch to the Heart's front (in its reach)


def corners(lo, hi):
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def lumps_with(pieces):
    """A model image's lumps with only what this test reads: the piece table (lump 4) of PIECES."""
    lumps = [b''] * 15
    lumps[4] = P.piece_table([(corners(lo, hi),) for lo, hi in pieces])
    return lumps


class Chamber:
    """The synthetic chamber stored by Store.add_room: its placements as the record holds them, and the pieces of each
    placement's model placed in the room (axis-aligned: the parts' angles are 0 here)."""

    def __init__(self, parts):
        store = I.Store()
        self.pieces = {}

        def model_id(variant, textures):
            mid = len(self.pieces)
            self.pieces[mid] = variant['_pieces']
            return mid
        store.model_id = model_id
        variants, placements = {}, []
        for k, (ref, origin, drawn, pieces) in enumerate(parts):
            variants[(k,)] = {'name': 'part%d' % k, 'lo': drawn[0], 'hi': drawn[1], 'lumps': lumps_with(pieces),
                              '_pieces': pieces}
            placements.append({'ref': ref, 'variant': (k,), 'origin': origin, 'angles': (0.0, 0.0, 0.0)})
        room = {'room': 'rifa4ef181ed', 'cell': "Akulakhan's Chamber", 'bounds': ((-1100, -100, -1300), (1100, 1900, 900)),
                'spec': {'placements': placements, 'variants': variants, 'textures': {}},
                'levels': {}, 'tints': {}, 'fallbacks': []}
        data, _ = store.add_room(room)
        self.placements = I.read_room_record(data)['placements']

    @staticmethod
    def broadphase_box(p):
        """The box the engine tests a move against: the record's, a mover part's widened about its origin in x and y to
        the farthest corner's distance (chim_room.c RoomLoad, ChimChunks_HingeRadius: it answers the door hook)."""
        lo, hi = [list(v) for v in p['box']]
        if (p['ref'] & 0xFFFFFF) >= MOVER_BASE:
            r = math.sqrt(max(((hi[0] if i & 1 else lo[0]) - p['origin'][0]) ** 2 +
                              ((hi[1] if i & 2 else lo[1]) - p['origin'][1]) ** 2 for i in range(4)))
            for k in range(2):
                lo[k], hi[k] = p['origin'][k] - r, p['origin'][k] + r
        return lo, hi

    def ground(self, x, y, engine):
        """The top of the collision under (x, y) within the player's box: of every placement's pieces, or (ENGINE) of
        those of the placements whose broadphase box the walker's ground test meets (chim_room.c ChimRoom_Clip), the
        test going down STEP_DOWN from the feet standing on the collision's own ground."""
        tops = []
        for p in self.placements:
            for lo, hi in self.pieces[p['model']]:
                plo = [lo[k] + p['origin'][k] for k in range(3)]
                phi = [hi[k] + p['origin'][k] for k in range(3)]
                if plo[0] <= x <= phi[0] and plo[1] <= y <= phi[1]:
                    tops.append((phi[2], p))
        if not tops:
            return None
        top, _ = max(tops, key=lambda t: t[0])
        if not engine:
            return top
        feet = top + 0.25
        start, end = (x, y, feet - PLAYER_MINS[2]), (x, y, feet - PLAYER_MINS[2] - STEP_DOWN)
        low = [min(start[k], end[k]) + PLAYER_MINS[k] - 1 for k in range(3)]
        high = [max(start[k], end[k]) + PLAYER_MAXS[k] + 1 for k in range(3)]
        met = []
        for t, p in tops:
            blo, bhi = self.broadphase_box(p)
            if all(low[k] <= bhi[k] and high[k] >= blo[k] for k in range(3)):
                met.append(t)
        return max(met) if met else None


def chamber():
    return Chamber([(MOVER_BASE + 0, BRIDGE_ORIGIN, BRIDGE_DRAWN, BRIDGE_PIECES),
                    (MOVER_BASE + 1, STILL_ORIGIN, STILL_DRAWN, STILL_PIECES)])


class HeartChamberFloorTests(unittest.TestCase):
    def test_the_layout_is_the_chambers(self):
        # the collision itself holds the whole path: the bridge, then Akulakhan's ground to the Heart's front
        room = chamber()
        for x, y in PATH:
            self.assertIsNotNone(room.ground(x, y, engine=False), (x, y))
        self.assertAlmostEqual(room.ground(0.0, 900.0, engine=False), -60.06, places=1)
        self.assertAlmostEqual(room.ground(0.0, 950.0, engine=False), -45.0, places=1)
        # the path ends in the Heart's reach (the blow's 32 units between the boxes, aw_combat.c gap_to)
        self.assertLess(math.hypot(HEART[0] - PATH[-1][0], HEART[1] - PATH[-1][1]) - 2 * 7.32, 32)

    def test_the_engine_finds_the_ground_on_the_whole_path_from_the_bridge_to_the_heart(self):
        room = chamber()
        missing = [(x, y) for x, y in PATH if room.ground(x, y, engine=True) != room.ground(x, y, engine=False)]
        self.assertEqual(missing, [], 'the engine traces no ground here (the record boxes miss the collision)')

    def test_a_mover_parts_record_box_holds_its_collision_however_it_is_turned(self):
        lo, hi = STILL_DRAWN
        lumps = lumps_with(STILL_PIECES)
        for angles in ((0.0, 0.0, 0.0), (0.0, 90.0, 0.0), (12.0, 35.0, -5.73)):
            box = stored_box(*P.placed_box(STILL_ORIGIN, angles, *I.record_reach(lo, hi, lumps)))
            points = P.place_points([c for a, b in STILL_PIECES for c in corners(a, b)], STILL_ORIGIN, angles)
            for point in points:
                for k in range(3):
                    self.assertTrue(box[0][k] <= point[k] <= box[1][k], (angles, tuple(point), box))
            # and its drawn faces, as before
            drawn = stored_box(*P.placed_box(STILL_ORIGIN, angles, lo, hi))
            for k in range(3):
                self.assertLessEqual(box[0][k], drawn[0][k])
                self.assertGreaterEqual(box[1][k], drawn[1][k])

    def test_a_part_whose_collision_lies_inside_its_drawn_box_keeps_it(self):
        # since ROOM-COLLISION-OUTSIDE-RECORD-BOX-76 the rule holds for every placement, a mover part or not
        # (tests/test_room_collision_reach.py): a model whose collision lies inside its drawn box keeps the box given
        lo, hi = STILL_DRAWN
        self.assertIs(I.record_reach(lo, hi, lumps_with(STILL_PIECES[:1]))[0], lo)
        self.assertEqual(I.record_reach(lo, hi, lumps_with(STILL_PIECES[:1])), (lo, hi))
        # a nonsolid moving part (no pieces) and a model image without a piece table
        self.assertEqual(I.record_reach(lo, hi, lumps_with([])), (lo, hi))
        self.assertEqual(I.record_reach(lo, hi, [b''] * 15), (lo, hi))
        self.assertEqual(I.record_reach(lo, hi, None), (lo, hi))
        self.assertIsNone(I.collision_reach([b''] * 4 + [b'not a table'] + [b''] * 10))

    def test_the_rule_is_named_where_the_record_box_is_written(self):
        source = (ROOT / 'tools' / 'chim' / 'interior.py').read_text(encoding='utf-8')
        add_room = source[source.index('    def add_room(self, room):'):]
        add_room = add_room[:add_room.index('\n    def ')]
        self.assertIn("*record_reach(v['lo'], v['hi'], v.get('lumps'))", add_room)
        self.assertIn('HEART-CHAMBER-FLOOR-FALL-THROUGH-75', add_room)


if __name__ == '__main__':
    unittest.main()
