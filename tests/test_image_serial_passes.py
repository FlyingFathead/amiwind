# SPDX-License-Identifier: GPL-3.0-only
"""BUILD-IMAGE-SERIAL-32: the image step's two long one-core stretches of a full build, measured on the v0.0.70-dev6
build (948.8 s image step): the CHIM room actor bake with every resident cached (109 s on one core, its unit inputs:
IMAGE-ROOM-RESIDENTS-CACHED-ONE-CORE-66) and the room heap gate (61 s on one core: IMAGE-ROOM-HEAP-ONE-CORE-66). Both
read a room's store models through chim.room_records.store_model_images, which reads every pack those models are in
whole (about 68 MB each) for a few kilobytes of models: the image step read about 807 GB (its rchar), 301.6 GB of it
for the 1,321 rooms of the heap gate alone.

- store_model_ranges reads each model at its own offset: the same bytes and the same errors, no pack read whole;
- the room actor bake's unit inputs read the store models so, with the store index read once a bake: the same
  inputs (so the same unit keys); and the bake keys each resident once, beside its entities on the workers (a key
  reads the town table: about 6 ms, which it paid twice per resident on one core);
- the room heap gate runs its rooms on the image's pool (room_map_heap jobs, require_room_map_heap jobs, build_aga
  passes the image's jobs): the same report as one room after the other."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
from chim import format as F  # noqa: E402
from chim import interior as I  # noqa: E402
from chim import placed as P  # noqa: E402
from chim.frame_map import empty_world, entity_text  # noqa: E402

SIZES = {'pointer': 4, 'short': 2, 'int': 4, 'hunk': 16, 'dvertex': 12, 'dedge': 4, 'dplane': 20, 'dnode': 24,
         'dclipnode': 8, 'clipnode': 8, 'dleaf': 28, 'texinfo': 40, 'dface': 20, 'dmodel': 64, 'mvertex': 12,
         'medge': 8, 'mplane': 20, 'mtexinfo': 52, 'msurface': 68, 'mnode': 40, 'mleaf': 48, 'texture': 100,
         'entity': 400, 'scenery': 120, 'model': 300}
SHELL = ([-128.0, -128.0, -64.0], [128.0, 128.0, 128.0])
BOUNDS = ((-64.0, -64.0, -16.0), (64.0, 64.0, 64.0))
# four store models in two packs; three rooms placing different ones (room_c's models only in the second pack)
SLABS = [((-64.0, -64.0, -16.0), (64.0, 64.0, 0.0)), ((-32.0, -32.0, -8.0), (32.0, 32.0, 0.0)),
         ((-16.0, -48.0, -4.0), (16.0, 48.0, 0.0)), ((-8.0, -8.0, -2.0), (8.0, 8.0, 0.0))]
PACKS = [[0, 1], [2, 3]]
ROOMS = {'room_a': [0, 2], 'room_b': [3, 1, 0], 'room_c': [3]}


def slab_image(lo, hi):
    """A store model: a solid slab, point hull and standing hull, as the placed models' writer makes it."""
    import numpy as np
    from chim.models import model_image_lumps
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
    return F.brush_image(model_image_lumps([], [(corners, None, [], 0.)], lo, hi, lambda m: 0)[0])[0]


def make_image(tmp):
    """id1 of an image with the interior store (two packs, four models) and the three CHIM rooms of ROOMS."""
    from chim.world import DEFAULT_SETTINGS
    from map_files import frame_map_path
    id1 = Path(tmp) / 'id1'
    (id1 / 'maps').mkdir(parents=True)
    root = id1 / I.STORE
    (root / 'rooms').mkdir(parents=True)
    images = [slab_image(lo, hi) for lo, hi in SLABS]
    files, rows = [], {}
    for number, members in enumerate(PACKS):
        blob = F.sector_file([(b'MODL', m, images[m]) for m in members], I.FORMAT_VERSION)
        name = 'p%02d.ccs' % number
        (root / name).write_bytes(blob)
        for m, entry in zip(members, F.read_sector(blob)):
            rows[m] = ('m%d' % m, number, entry['offset'], len(images[m]), 0)
        files.append({'kind': b'SECT', 'sector': number, 'cell': (0, 0), 'bytes': len(blob), 'crc': F.crc32(blob),
                      'entries': len(members), 'path': name})
    settings = dict(DEFAULT_SETTINGS, terrain_light=0, placements=0, models=len(images), textures=0, frames=0)
    (root / 'world.cwi').write_bytes(F.index_file(settings, files, [rows[m] for m in range(len(images))], [],
                                                   I.FORMAT_VERSION))
    for room, models in ROOMS.items():
        records = [P.placement(n, 4000001 + n, m, (8.0 * n, 0.0, 0.0), (0.0, 0.0, 0.0), 0, 0, 0,
                               ((-65, -65, -17), (65, 65, 1)), 1, False) for n, m in enumerate(models)]
        (root / 'rooms' / (room + '.crm')).write_bytes(I.room_record(BOUNDS, models, records))
        lumps = empty_world(*SHELL)
        lumps[0] = entity_text([{'classname': 'worldspawn', 'message': room, '_chim_world': I.STORE,
                                 '_chim_room': room},
                                {'classname': 'info_player_start', 'origin': '0 0 24', 'angle': '0'}])
        frame_map_path(id1, room, 'chim').write_bytes(F.brush_image(lumps)[0])
    return id1, images


@contextlib.contextmanager
def pack_reads(root):
    """[pack file names read whole] while it is open (Path.read_bytes of a file in ROOT ending in .ccs)."""
    real = Path.read_bytes
    seen = []

    def read_bytes(self):
        if self.suffix == '.ccs' and Path(self).parent == Path(root):
            seen.append(self.name)
        return real(self)
    with mock.patch.object(Path, 'read_bytes', read_bytes):
        yield seen


@contextlib.contextmanager
def recorded_pools():
    """The builder's pool factory as thread pools that record their size (as tests/test_build_jobs_workers.py)."""
    import build_parallel
    sizes = []

    def factory(count):
        sizes.append(count)
        return ThreadPoolExecutor(max_workers=count)
    with mock.patch.object(build_parallel, 'process_pool', side_effect=factory):
        yield sizes


class StoreModelRanges(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.id1, self.images = make_image(self.tmp.name)

    def test_the_same_bytes_as_whole_packs_and_no_pack_read_whole(self):
        from chim.room_records import store_model_images, store_model_ranges
        index = F.read_index((self.id1 / I.STORE / 'world.cwi').read_bytes())
        for ids in ([0], [3, 1, 0], [2, 2, 3], [1, 0, 3, 2], []):
            with self.subTest(ids=ids):
                with pack_reads(self.id1 / I.STORE) as whole:
                    expected = store_model_images(self.id1, I.STORE, ids)
                self.assertEqual(sorted(set(whole)), sorted({'p%02d.ccs' % (m // 2) for m in ids}))
                self.assertEqual(expected, {m: self.images[m] for m in ids})
                for given in (None, index):
                    with pack_reads(self.id1 / I.STORE) as whole:
                        self.assertEqual(store_model_ranges(self.id1, I.STORE, ids, given), expected)
                    self.assertEqual(whole, [], 'a pack was read whole')

    def test_the_same_errors(self):
        from chim.room_records import store_model_images, store_model_ranges
        for ids in ([4], [0, 9]):
            errors = []
            for reader in (store_model_images, store_model_ranges):
                with self.assertRaises(ValueError) as caught:
                    reader(self.id1, I.STORE, ids)
                errors.append(str(caught.exception))
            self.assertEqual(errors[0], errors[1])
            self.assertIn('is not in the store (4 models)', errors[0])
        # a pack cut short: the model that runs past it
        pack = self.id1 / I.STORE / 'p01.ccs'
        pack.write_bytes(pack.read_bytes()[:-8])
        errors = []
        for reader in (store_model_images, store_model_ranges):
            with self.assertRaises(ValueError) as caught:
                reader(self.id1, I.STORE, [2, 3])
            errors.append(str(caught.exception))
        self.assertEqual(errors[0], errors[1])
        self.assertIn('model 3 runs past its pack p01.ccs', errors[0])
        # a pack missing: the same OSError text
        pack.rename(pack.with_suffix('.gone'))
        errors = []
        for reader in (store_model_images, store_model_ranges):
            with self.assertRaises(OSError) as caught:
                reader(self.id1, I.STORE, [2])
            errors.append(str(caught.exception))
        self.assertEqual(errors[0], errors[1])


class RoomActorInputs(unittest.TestCase):
    def test_the_unit_inputs_are_the_same_and_read_no_pack_whole(self):
        """IMAGE-ROOM-RESIDENTS-CACHED-ONE-CORE-66: the cached room actor bake spent about 110 s on one core making
        its unit inputs, the store models of each of 835 rooms read through whole packs. The inputs (so the keys of
        every unit stored before) stay the same."""
        import actor_units
        from chim.room_records import installed_room, store_model_images
        with tempfile.TemporaryDirectory() as tmp:
            id1, images = make_image(tmp)
            maps = id1 / 'maps'
            (id1 / 'progs').mkdir()
            (id1 / 'progs/n.mdl').write_bytes(b'model')
            tasks = [('tok', str(maps), room, {'aw_ref': str(n), 'model': 'progs/n.mdl', 'origin': '0 0 %d' % n},
                      [0.0, 0.0, float(n)], (0.0, 0.0, 0.0)) for room in ROOMS for n in range(2)]
            memo = {}
            with pack_reads(id1 / I.STORE) as whole:
                got = [actor_units.room_actor_inputs(maps, task, memo) for task in tasks]
            self.assertEqual(whole, [], 'a pack was read whole')
            for task, inputs in zip(tasks, got):
                room = installed_room(maps / (task[2] + '.chim'))
                models = store_model_images(id1, room['store'], [p['model'] for p in room['placements']])
                self.assertEqual(inputs['room']['store'], {str(m): actor_units._sha(data)
                                                           for m, data in sorted(models.items())})
                self.assertEqual(set(models), set(ROOMS[task[2]]))
                self.assertEqual(inputs['room']['map'], actor_units._sha((maps / (task[2] + '.chim')).read_bytes()))
            # the store index is read once for the bake, not once a room
            self.assertEqual(sum(1 for key in memo if key[0] == 'store index'), 1)


class RoomActorBakeKeys(unittest.TestCase):
    def test_each_resident_is_keyed_once_beside_its_entities(self):
        """A resident's key reads the town table (check_actor_ground.owner, about 6 ms): the bake keyed every
        resident twice on one core (2 x 2,614 in the dev6 build, about 32 s); now once, on the workers that read the
        residents (room_actor_bake._ground_entities_keyed), the same keys."""
        import room_actor_bake as RB
        from test_actor_ground import actor
        from test_room_late_passes import make_image as one_room
        real = RB._ground_key
        calls = []

        def counted(maps, stem, e):
            calls.append((stem, e.get('aw_ref')))
            return real(maps, stem, e)
        with tempfile.TemporaryDirectory() as tmp:
            id1 = one_room(tmp, 'chim', actor(z=6))
            with mock.patch.object(RB, '_ground_key', counted), contextlib.redirect_stdout(io.StringIO()):
                report = RB.bake_room_ground(id1 / 'maps')
            self.assertEqual(calls, [('fixture', '123')])
            self.assertEqual((report['residents'], report['refused']), (1, 0))
            self.assertEqual(RB.unfitted_ground_residents(id1 / 'maps'), [])


class RoomHeapGateOnThePool(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.id1, _ = make_image(self.tmp.name)

    def test_the_rooms_run_on_the_pool_with_the_report_of_one_room_after_another(self):
        from chim import heap as H
        serial = H.room_map_heap(self.id1, SIZES, heap_mb=96)
        self.assertEqual(list(serial), sorted(ROOMS))
        # the fixture rooms fit one bank: no allocator walk, whose library state the test's thread pools would share
        # (the builder's pool is processes, each with its own)
        self.assertEqual({r['walk_32mb'] for r in serial.values()} | {r['walk_16mb'] for r in serial.values()},
                         {'one bank: the sum decides'})
        self.assertEqual({n: r['models'] for n, r in serial.items()}, {n: len(set(m)) for n, m in ROOMS.items()})
        with recorded_pools() as sizes:
            pooled = H.room_map_heap(self.id1, SIZES, heap_mb=96, jobs=3)
        self.assertEqual(sizes, [3])
        self.assertEqual(list(pooled), list(serial))
        self.assertEqual(json.dumps(pooled, sort_keys=True), json.dumps(serial, sort_keys=True))
        with recorded_pools() as sizes:
            only = H.room_map_heap(self.id1, SIZES, heap_mb=96, stems={'room_b'}, jobs=8)
        self.assertEqual(sizes, [], 'one room is measured in order, without a pool')
        self.assertEqual(only, {'room_b': serial['room_b']})

    def test_the_gate_hands_its_jobs_to_both_measurements(self):
        """Every room, then the rooms it marked for 32 MB measured again as they ship: both on the pool."""
        from chim import heap as H
        from test_chim_room_fast_ram import ZONE_16, fake_heap, write_room
        heap = fake_heap({'small': (3 << 20, 1 << 20), 'big': (ZONE_16 + (1 << 20), 2 << 20)})
        calls = []

        def counted(id1, sizes, heap_mb=None, stems=None, jobs=1):
            calls.append((None if stems is None else sorted(stems), jobs))
            return heap(id1, sizes, heap_mb, stems, jobs)
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('small', 'big'):
                write_room(tmp, name)
            with mock.patch.object(H, 'room_map_heap', counted):
                report = H.require_room_map_heap(tmp, sizes={'hunk': 16}, jobs=3)
        self.assertEqual(calls, [(None, 3), (['big'], 3)])
        self.assertEqual(report['marked_32mb'], ['big'])
        # the image step hands the gate its own jobs: tests/test_build_jobs_workers.py PASSES


if __name__ == '__main__':
    unittest.main()
