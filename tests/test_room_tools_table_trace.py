# SPDX-License-Identifier: GPL-3.0-only
"""ROOM-TOOLS-TRACE-TURNED-HULL-76: the tools that stand something on a CHIM room trace the room as the engine does.

The engine traces a room placement by its model's piece table, placed by the record's matrix and expanded by the
world-aligned box (chim_chunks.c ChimChunks_ClipPlace, chim_placed_clip.c). The room actor bake (room_actor_bake), the
boot start check (direct_start.image_start_check) and the arrival check (tp_arrivals) traced it by the stored hull
turned with the model, so the standing box turned with the placement. Here: one slab placed in a room turned 45
degrees about the up axis, and a box standing 9 units outside the edge of its turned square. The engine's
world-aligned box reaches (7.32 + 7.12) / sqrt 2 = 10.21 units out along the edge's normal and stands on the slab; the
turned box reaches 7.32 and falls past it."""
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / 'tools', ROOT / 'src'):          # src before tools
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
if str(ROOT / 'tests') not in sys.path:
    sys.path.append(str(ROOT / 'tests'))
from chim import format as F  # noqa: E402
from chim import interior as I  # noqa: E402
from chim import placed as P  # noqa: E402
from chim.frame_map import empty_world, entity_text  # noqa: E402
from player_hull import MAXS, MINS  # noqa: E402
from test_actor_ground import actor, alias  # noqa: E402
from test_room_late_passes import BOUNDS, REF, SHELL, SLAB, room_rows, write_store  # noqa: E402

YAW = 45.0
OUT = 9.0                                    # the box's middle this far outside the turned slab's edge
EDGE = 64.0                                  # the slab's half side (test_room_late_passes.SLAB)
SPOT = (EDGE + OUT) / math.sqrt(2.0)         # on the diagonal: x = y, along the edge's normal
FEET = -MINS[2]                              # the box's middle over its feet: 16.625


def slab_image():
    """The store model: test_room_late_passes' slab with its piece table in lump 4, as the rooms stage writes a room's
    models (chim.placed.piece_tables)"""
    import numpy as np
    from chim.models import model_image_lumps
    lo, hi = SLAB
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
    parts = [(corners, None, [], 0.)]
    lumps = list(model_image_lumps([], parts, lo, hi, lambda m: 0)[0])
    lumps[4] = bytearray(P.piece_table(parts))
    return F.brush_image(lumps)[0]


def turned_room(tmp, angles=(0.0, YAW, 0.0)):
    """id1 of an image holding the fixture room with its slab placed at ANGLES (pitch, yaw, roll)"""
    id1 = Path(tmp) / 'chim' / 'id1'
    (id1 / 'maps').mkdir(parents=True)
    (id1 / 'progs').mkdir()
    (id1 / 'progs/test.mdl').write_bytes(alias())
    lumps = empty_world(*SHELL)
    write_store(id1, slab_image())
    reach = int(math.ceil(EDGE * math.sqrt(2.0))) + 1      # the record's drawn box (whole units)
    rec = P.placement(0, REF, 0, (0.0, 0.0, 0.0), angles, 0, 0, 0, ((-reach, -reach, -17), (reach, reach, 1)), 1,
                      False)
    (id1 / I.STORE / 'rooms/fixture.crm').write_bytes(I.room_record(BOUNDS, [0], [rec]))
    lumps[0] = entity_text(room_rows(actor(), True))
    from map_files import frame_map_path
    frame_map_path(id1, 'fixture', 'chim').write_bytes(F.brush_image(lumps)[0])
    return id1


class Fixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.id1 = turned_room(self._tmp.name)
        self.map = self.id1 / 'maps/fixture.chim'

    def tearDown(self):
        self._tmp.cleanup()


class TheFixture(Fixture):
    def test_the_engine_and_the_turned_hull_disagree_there(self):
        # the fixture itself: the slab has a piece table, the engine's trace stands the box on it, the turned hull not
        from chim.placed_clip import RoomTableScene, table_pieces
        from chim.room_scene import RoomScene
        self.assertTrue(table_pieces(F.read_brush_image(slab_image())[4]))
        start, end = (SPOT, SPOT, 40.0), (SPOT, SPOT, -40.0)
        table = RoomTableScene(self.map, hull=1).trace(start, end)
        self.assertIsNotNone(table)
        self.assertAlmostEqual(40.0 - 80.0 * table['fraction'], FEET, places=3)
        self.assertIsNone(RoomScene(self.map, hull=1).trace(start, end))
        # 2 units further out the engine's box misses it too (10.21 < 11)
        far = (EDGE + 11.0) / math.sqrt(2.0)
        self.assertIsNone(RoomTableScene(self.map, hull=1).trace((far, far, 40.0), (far, far, -40.0)))


class ArrivalCheck(Fixture):
    def test_the_arrival_check_stands_the_box_on_the_slab(self):
        import tp_arrivals
        collision = tp_arrivals.collision_of(self.map)
        self.assertAlmostEqual(collision.ground((SPOT, SPOT, 40.0), 64), FEET, places=3)
        verdict = tp_arrivals.judge(collision, (SPOT, SPOT, FEET + .25), 0.0)
        self.assertEqual(verdict['verdict'], 'on-floor')
        # the engine's search takes its first candidate, the arrival itself
        self.assertEqual(verdict['spot'][:2], [round(SPOT, 2), round(SPOT, 2)])

    def test_the_point_contents_are_the_room_map_s(self):
        import tp_arrivals
        collision = tp_arrivals.collision_of(self.map)
        self.assertTrue(collision.dry((SPOT, SPOT, FEET + .25)))


class BootStartCheck(Fixture):
    def test_a_start_there_stands_where_it_is_given(self):
        from direct_start import image_start_check
        record = image_start_check(self.id1, {'map': 'fixture', 'arrival': [SPOT, SPOT, FEET + .25], 'source': 'test'})
        self.assertTrue(record['ok'])
        self.assertEqual([round(v, 3) for v in record['standing_spot'][:2]], [round(SPOT, 3), round(SPOT, 3)])


class RoomActorBake(Fixture):
    def fitter(self):
        import room_actor_bake as R
        return R._RoomFitter(self.id1 / 'maps')

    def test_the_bake_traces_the_room_by_its_tables(self):
        from chim.placed_clip import RoomTableScene
        f = self.fitter()
        self.assertIsInstance(f.scene('fixture'), RoomTableScene)
        self.assertIsInstance(f.hull('fixture').whole, RoomTableScene)
        hit = f.hull('fixture').floor((SPOT, SPOT, 40.0), 64)
        self.assertEqual(hit['status'], 'supported')
        self.assertAlmostEqual(hit['height'], FEET, places=3)

    def test_the_near_scene_traces_as_the_whole_room(self):
        # the bake's probes read only the brushes near a spot (neighbourhood, hull: model boxes); traced by tables they
        # give what the whole room gives
        f = self.fitter()
        samples = [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0)]
        for x, y in ((SPOT, SPOT), (10.0, 10.0), (-SPOT, SPOT), (90.0, 0.0), (0.0, -91.0), (200.0, 200.0)):
            with self.subTest(x=x, y=y):
                near = f.neighbourhood('fixture', [x, y, 0.0], samples)
                for scene, whole in ((near, f.scene('fixture')), (f.hull('fixture'), f.hull('fixture').whole)):
                    a, b = scene.floor((x, y, 40.0), 64), whole.floor((x, y, 40.0), 64)
                    self.assertEqual(a['status'], b['status'])
                    if 'height' in b:
                        self.assertAlmostEqual(a['height'], b['height'], places=6)

    def test_a_stored_hull_scene_traces_as_before(self):
        # the support scene of a room traced by its stored hulls (chim.room_scene.RoomScene) is the method before
        import room_actor_bake as R
        from chim.room_scene import RoomScene
        whole = RoomScene(self.map, hull=1)
        near = R._RoomSupportScene(whole, [(brush, None) for brush in whole.brushes])
        self.assertIsNone(near.table_bounds)
        self.assertEqual(near.floor((SPOT, SPOT, 40.0), 64)['status'], 'unsupported')
        self.assertEqual(near.floor((10.0, 10.0, 40.0), 64)['status'], 'supported')


class TableScene(Fixture):
    def test_a_table_is_prepared_only_where_a_trace_meets_it(self):
        from chim.placed_clip import RoomTableScene
        scene = RoomTableScene(self.map, hull=1)
        shape = scene.places[0][0]
        self.assertTrue(all(row[3] is None for row in shape.pieces))
        scene.trace((500.0, 500.0, 40.0), (500.0, 500.0, -40.0))
        self.assertTrue(all(row[3] is None for row in shape.pieces))
        scene.trace((SPOT, SPOT, 40.0), (SPOT, SPOT, -40.0))
        self.assertTrue(any(row[3] is not None for row in shape.pieces))

    def test_room_collision(self):
        from chim.placed_clip import RoomTableScene, room_collision
        from chim.room_scene import RoomScene
        collision = room_collision(self.map)
        self.assertIsInstance(collision.hull, RoomTableScene)
        self.assertIsInstance(collision.point, RoomScene)
        self.assertEqual(collision.hull.box, (MINS, MAXS))
        self.assertIsNotNone(collision.ground((SPOT, SPOT, 40.0), 64))


if __name__ == '__main__':
    unittest.main()
