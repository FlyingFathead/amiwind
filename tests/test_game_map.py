# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit Map's map maker (tools/game_map.py) on a made-up master and archive: the pyramid and its index, the land
heights and ground squares, the road textures, the game's place markers and the known pins, the reuse key (a second
run reused, a loose texture making another map), the build stage that never fails the build, the cache link and the
still; a stair's axis and the objects' rows. No game data: every record and texture here is made by the test, except
RealStairs, which reads two of Balmora's stairs from the player's own master when it is there and skips otherwise."""
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import game_map  # noqa: E402
import map_paths  # noqa: E402

try:
    from PIL import Image
except ImportError:          # pragma: no cover
    Image = None


def rec(tag, subs, flags=0):
    payload = b''.join(struct.pack('<4sI', t, len(d)) + d for t, d in subs)
    return struct.pack('<4sIII', tag, len(payload), 0, flags) + payload


def z(text):
    return text.encode('cp1252') + b'\0'


def vhgt(base, rise_per_col=0):
    """A LAND's VHGT: height base x 8 at the first point; each column RISE_PER_COL x 8 higher than the last."""
    deltas = bytearray(65 * 65)
    for j in range(65):
        for i in range(1, 65):
            deltas[j * 65 + i] = rise_per_col & 0xff
    return struct.pack('<f', base) + bytes(deltas) + bytes(3)


def vtex(numbers):
    """A VTEX of the 16 x 16 squares NUMBERS[row south to north][col], in the file's 4 x 4 block order."""
    out = [0] * 256
    for y in range(16):
        for x in range(16):
            out[((y // 4) * 4 + x // 4) * 16 + (y % 4) * 4 + x % 4] = numbers[y][x]
    return struct.pack('<256H', *out)


def ref(number, ident, pos, door_dest=None, door_to=None):
    subs = [(b'FRMR', struct.pack('<I', number)), (b'NAME', z(ident)), (b'DATA', struct.pack('<6f', *pos, 0, 0, 0))]
    if door_dest is not None:
        subs.append((b'DODT', struct.pack('<6f', *door_dest, 0, 0, 0)))
    if door_to:
        subs.append((b'DNAM', z(door_to)))
    return subs


def write_bsa(path, files):
    names = list(files)
    blob, offsets, table, name_offsets = b'', [], b'', []
    for n in names:
        offsets.append((len(files[n]), len(blob)))
        blob += files[n]
        name_offsets.append(len(table))
        table += n.encode('ascii') + b'\0'
    directory = b''.join(struct.pack('<II', *o) for o in offsets) + b''.join(struct.pack('<I', o) for o in name_offsets) + table
    path.write_bytes(struct.pack('<III', 0x100, len(directory), len(names)) + directory + b'\0' * (8 * len(names)) + blob)


def png(rgb):
    buf = io.BytesIO()
    Image.new('RGB', (8, 8), rgb).save(buf, 'PNG')
    return buf.getvalue()


ROAD_COLUMN = 3          # the squares of this column of cell (0, 0) are the road texture


def make_data(folder, base=10.0):
    """A Data Files folder: Morrowind.esm with two land cells (0, 0) Seyda Neen and (1, 0) unnamed in one region, a
    door into the census office and one to the other cell, two land textures (one a road); Morrowind.bsa with them."""
    squares = [[1 if x == ROAD_COLUMN else 2 for x in range(16)] for y in range(16)]
    master = (
        rec(b'TES3', [(b'HEDR', bytes(300))])
        + rec(b'GMST', [(b'NAME', z('sDefaultCellname')), (b'STRV', z('Wilderness'))])
        + rec(b'LTEX', [(b'NAME', z('tx_road_cobble')), (b'INTV', struct.pack('<I', 0)), (b'DATA', z('tx_road.tga'))])
        + rec(b'LTEX', [(b'NAME', z('tx_grass')), (b'INTV', struct.pack('<I', 1)), (b'DATA', z('tx_grass.tga'))])
        + rec(b'REGN', [(b'NAME', z('test coast region')), (b'FNAM', z('Test Coast Region'))])
        + rec(b'DOOR', [(b'NAME', z('ex_test_door')), (b'MODL', z('x\\ex_test_door.nif'))])
        + rec(b'CELL', [(b'NAME', z('Seyda Neen')), (b'DATA', struct.pack('<Iii', 0, 0, 0)),
                        (b'RGNN', z('test coast region'))]
              + ref(1001, 'ex_test_door', (1000.0, 2000.0, 150.0), (10.0, 20.0, 30.0), 'Seyda Neen, Census and Excise Office')
              + ref(1002, 'ex_test_door', (3000.0, 4000.0, 90.0), (9000.0, 100.0, 80.0)))
        + rec(b'CELL', [(b'NAME', b'\0'), (b'DATA', struct.pack('<Iii', 0, 1, 0)), (b'RGNN', z('test coast region'))])
        + rec(b'LAND', [(b'INTV', struct.pack('<ii', 0, 0)), (b'DATA', struct.pack('<I', 0)), (b'VHGT', vhgt(base)),
                        (b'VTEX', vtex(squares))])
        + rec(b'LAND', [(b'INTV', struct.pack('<ii', 1, 0)), (b'DATA', struct.pack('<I', 0)), (b'VHGT', vhgt(base, 1)),
                        (b'VTEX', vtex(squares))]))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'Morrowind.esm').write_bytes(master)
    write_bsa(folder / 'Morrowind.bsa', {'textures\\tx_road.dds': png((200, 180, 60)),
                                         'textures\\tx_grass.dds': png((40, 140, 40)),
                                         'textures\\_land_default.dds': png((90, 90, 90))})


def run(*args, timeout=300):
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / 'src'), str(ROOT / 'tools')]))
    return subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'game_map.py'), *args], capture_output=True,
                          text=True, timeout=timeout, env=env)


@unittest.skipIf(Image is None, 'Pillow unavailable')
class MadeMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.data = cls.base / 'Data Files'
        make_data(cls.data)
        cls.out = cls.base / 'map'
        t0 = time.time()
        cls.first = run('make', '--data-files', str(cls.data), '--out', str(cls.out), '--cell-px', '256',
                        '--format', 'png', '--jobs', '2')
        cls.cold = time.time() - t0
        cls.index = json.loads((cls.out / 'index.json').read_text(encoding='utf-8')) if cls.first.returncode == 0 else None

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.assertEqual(self.first.returncode, 0, self.first.stdout + self.first.stderr)
        self.root = self.out / self.index['root']

    def test_index_and_pyramid(self):
        ix = self.index
        self.assertEqual(ix['format'], 'aw-game-map-1')
        self.assertEqual(ix['cells'], [[0, 0], [1, 0]])
        self.assertEqual(ix['cell_units'], 8192)
        self.assertEqual(ix['bounds_cells'], [0, 0, 2, 1])
        self.assertEqual([lv['px_per_cell'] for lv in ix['levels']], [128, 256])   # halving to one tile
        for lv in ix['levels']:
            self.assertEqual(lv['units_per_px'], 8192 / lv['px_per_cell'])
            self.assertEqual(lv['tile_units'], 256 * 8192 / lv['px_per_cell'])
        self.assertTrue((self.root / 'tiles' / '1' / '0_0.png').is_file())
        self.assertTrue((self.root / 'tiles' / '1' / '1_0.png').is_file())
        self.assertTrue((self.root / 'tiles' / '0' / '0_0.png').is_file())
        self.assertFalse((self.root / 'tiles' / '1' / '0_1.png').exists())               # no land, no tile
        self.assertTrue((self.root / 'complete').is_file())
        self.assertEqual(ix['overview']['bounds_cells'], [0, 0, 2, 1])
        self.assertEqual(ix['engine']['walkable_z'], map_paths.WALKABLE_Z)
        self.assertEqual(ix['masters'][0]['name'], 'Morrowind.esm')

    def test_deepest_tile_shows_the_textures_and_the_road(self):
        with Image.open(self.root / 'tiles' / '1' / '0_0.png') as im:
            im = im.convert('RGB')
            road = im.getpixel((ROAD_COLUMN * 16 + 8, 128))
            grass = im.getpixel((10 * 16 + 8, 128))
        self.assertGreater(road[0], road[2] + 40)             # the yellow road square
        self.assertGreater(grass[1], grass[0] + 40)           # green grass
        textures = {t['n']: t for t in self.index['textures']}
        self.assertTrue(textures[1]['road'])
        self.assertFalse(textures[2]['road'])
        self.assertTrue(textures[1]['used'] and textures[2]['used'])

    def test_heights_and_squares(self):
        h = (self.root / 'heights' / '0_0.f32').read_bytes()
        self.assertEqual(len(h), 65 * 65 * 4)
        self.assertEqual(struct.unpack_from('<f', h)[0], 80.0)                       # base 10 x 8
        land = game_map.LandHeights(self.root)
        self.assertAlmostEqual(land(100.0, 100.0), 80.0)
        self.assertAlmostEqual(land(8192 + 128 * 10, 50.0), 80.0 + 8 * 10, places=3)  # 8 units a column
        self.assertIsNone(land(-5.0, 5.0))
        sq = (self.root / 'squares.u16').read_bytes()
        self.assertEqual(len(sq), 2 * 256 * 2)
        self.assertEqual(struct.unpack_from('<H', sq, ROAD_COLUMN * 2)[0], 1)
        self.assertEqual(len((self.root / 'heights9.f32').read_bytes()), 2 * 81 * 4)
        self.assertEqual(len((self.root / 'heights17.f32').read_bytes()), 2 * 289 * 4)

    def test_place_markers_and_pins(self):
        places = json.loads((self.root / 'places.json').read_text(encoding='utf-8'))
        self.assertEqual([r['name'] for r in places['regions']], ['Test Coast Region'])
        self.assertEqual([p['name'] for p in places['places']], ['Seyda Neen'])
        doors = {d['reference']: d for d in places['doors']}
        self.assertEqual(doors[1001]['name'], 'Seyda Neen, Census and Excise Office')
        self.assertTrue(doors[1001]['interior'])
        self.assertEqual(doors[1002]['name'], 'Test Coast Region')         # an unnamed cell: its region's name
        self.assertFalse(doors[1002]['interior'])
        pins = json.loads((self.root / 'pins.json').read_text(encoding='utf-8'))['pins']
        census = [p for p in pins if p['label'].startswith('Seyda Neen, Census')]
        self.assertEqual(len(census), 1)
        self.assertEqual(census[0]['global'], [1000.0, 2000.0, 150.0])
        self.assertEqual(census[0]['far_off'], 0.0)
        self.assertEqual(census[0]['deep_off'], 0.0)
        self.assertEqual(census[0]['above_land'], 70.0)
        names = json.loads((self.root / 'names.json').read_text(encoding='utf-8'))
        self.assertEqual(names['cells'][0]['name'], 'Seyda Neen')

    def test_second_run_is_reused(self):
        t0 = time.time()
        again = run('make', '--data-files', str(self.data), '--out', str(self.out), '--cell-px', '256',
                    '--format', 'png', '--jobs', '2')
        seconds = time.time() - t0
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertIn('up to date', again.stdout)
        self.assertEqual(json.loads((self.out / 'index.json').read_text(encoding='utf-8'))['key'], self.index['key'])
        self.assertLess(seconds, max(10.0, self.cold))

    def test_a_loose_texture_makes_another_map(self):
        with tempfile.TemporaryDirectory() as t:
            data = Path(t) / 'Data Files'
            make_data(data)
            out = Path(t) / 'map'
            first = run('make', '--data-files', str(data), '--out', str(out), '--cell-px', '256', '--format', 'png',
                        '--jobs', '1', '--no-objects')
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            key = json.loads((out / 'index.json').read_text(encoding='utf-8'))['key']
            (data / 'Textures').mkdir()
            (data / 'Textures' / 'tx_road.dds').write_bytes(png((250, 0, 0)))
            second = run('make', '--data-files', str(data), '--out', str(out), '--cell-px', '256', '--format', 'png',
                         '--jobs', '1', '--no-objects')
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            index = json.loads((out / 'index.json').read_text(encoding='utf-8'))
            self.assertNotEqual(index['key'], key)
            self.assertEqual(index['loose_assets'], 1)
            with Image.open(out / index['root'] / 'tiles' / '1' / '0_0.png') as im:
                r, g, b = im.convert('RGB').getpixel((ROAD_COLUMN * 16 + 8, 128))
            self.assertGreater(r, 150)
            self.assertLess(g, 100)                           # the loose file, read before the archive's

    def test_cache_is_linked_into_out(self):
        with tempfile.TemporaryDirectory() as t:
            cache, out = Path(t) / 'cache', Path(t) / 'run' / 'game-map'
            got = run('make', '--data-files', str(self.data), '--out', str(out), '--cache', str(cache), '--cell-px',
                      '256', '--format', 'png', '--jobs', '1', '--no-objects')
            self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
            index = json.loads((out / 'index.json').read_text(encoding='utf-8'))
            a, b = cache / index['root'] / 'places.json', out / index['root'] / 'places.json'
            self.assertTrue(b.is_file())
            self.assertEqual(os.stat(a).st_ino, os.stat(b).st_ino)             # a hard link, not a copy

    def test_still(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'p.awpoint'
            f.write_text('AWPOINT 1\nEXTERIOR\n1000 1000 80\n9000 1000 88\n', encoding='utf-8')
            still = Path(t) / 's.png'
            got = run('still', '--map', str(self.out), '--awpoint', str(f), '--out', str(still), '--size', '400')
            self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
            with Image.open(still) as im:
                self.assertGreater(im.size[0], 10)


class Stage(unittest.TestCase):
    def test_no_game_data_no_map(self):
        with tempfile.TemporaryDirectory() as t:
            got = run('stage', '--data-files', str(Path(t) / 'none'), '--out', str(Path(t) / 'out'))
            self.assertEqual(got.returncode, 0)
            self.assertIn('no game data, no map', got.stdout)
            status = json.loads((Path(t) / 'out' / 'game-map-status.json').read_text(encoding='utf-8'))
            self.assertEqual(status['state'], 'no-data')

    def test_a_failure_never_fails_the_build(self):
        with tempfile.TemporaryDirectory() as t:
            data = Path(t) / 'Data Files'
            data.mkdir()
            (data / 'Morrowind.esm').write_bytes(b'not a master at all')
            got = run('stage', '--data-files', str(data), '--out', str(Path(t) / 'out'), '--jobs', '1')
            self.assertEqual(got.returncode, 0, got.stdout + got.stderr)
            self.assertIn('FAILED, the game build goes on without the map', got.stdout)
            status = json.loads((Path(t) / 'out' / 'game-map-status.json').read_text(encoding='utf-8'))
            self.assertEqual(status['state'], 'failed')


def data_files():
    """The player's own Data Files (AMIWIND_DATA_FILES, or the builder's /owned) when they hold Morrowind.esm."""
    for value in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if value and (Path(value) / 'Morrowind.esm').is_file():
            return Path(value)
    return None


def placed_from_the_master(wanted):
    """The objects map_paths.crossings reads, and the raw references, for the references WANTED ({number: id}) of
    Morrowind.esm: positions, rotations and models read from the records, the outlines from the models; a skip
    without the player's own data."""
    data = data_files()
    if data is None:
        raise unittest.SkipTest("requires the player's own Morrowind data")
    from mwad.esm import records, subrecords
    cells, models = {}, {}
    for tag, _, payload in records((data / 'Morrowind.esm').read_bytes()):
        if tag == 'CELL':
            cell = game_map._cell(payload, subrecords)
            refs = [r for r in cell['refs'] if r['number'] in wanted] if cell else []
            if refs:
                cells[cell['grid']] = dict(cell, refs=refs)
        elif tag == 'STAT':
            s = dict(subrecords(payload))
            ident = game_map._z(s.get('NAME', b'')).casefold()
            if ident in wanted.values():
                models[ident] = {'type': 'STAT', 'model': game_map._z(s.get('MODL', b'')), 'organic': False}
    outlines = {}
    for obj in models.values():
        model, outline, zmin, zmax, why, axis = game_map.model_outline((str(data), ['Morrowind.esm'], obj['model']))
        assert outline, why
        outlines[model] = (outline, zmin, zmax, axis)
    rows, _, _ = game_map.object_layers({'cells': cells, 'objects': models}, outlines)
    objects = map_paths.object_rows({'format': map_paths.OBJECTS_FORMAT, 'objects': rows})
    return objects, {r['number']: r for c in cells.values() for r in c['refs']}


class RealBridge(unittest.TestCase):
    """The bridge north out of Seyda Neen as the master places it (cell -2,-9: references 113919 and 113923,
    ex_common_plat_end, and 113920 to 113922, ex_common_plat_cent): a path along it at the deck's height passes; the
    same path with its points on the ground under the deck (as follow ground gave it) is flagged on every plank."""
    REFS = {113919: 'ex_common_plat_end', 113920: 'ex_common_plat_cent', 113921: 'ex_common_plat_cent',
            113922: 'ex_common_plat_cent', 113923: 'ex_common_plat_end'}

    @classmethod
    def setUpClass(cls):
        cls.objects, cls.placed = placed_from_the_master(cls.REFS)

    def test_on_the_deck_passes_and_under_it_is_flagged(self):
        self.assertEqual(sorted(o['ref'] for o in self.objects), sorted(self.REFS))
        self.assertEqual({o['kind'] for o in self.objects}, {'bridge'})
        pieces = sorted((self.placed[n]['position'] for n in self.REFS), key=lambda p: p[1])
        top = max(o['top'] for o in self.objects)
        south, north = pieces[0], pieces[-1]
        # a point on every piece, from the bank south of it to the bank north of it
        line = lambda z: [[south[0], south[1] - 300, z]] + [[p[0], p[1], z] for p in pieces] + [[north[0], north[1] + 300, z]]
        self.assertEqual(map_paths.crossings(line(top), self.objects), [], 'walked on the deck')
        under = map_paths.crossings(line(top - 200), self.objects)
        self.assertEqual(sorted({h['ref'] for h in under}), sorted(self.REFS))
        self.assertEqual({h['why'] for h in under}, {'goes under the deck of'})
        bank = [[south[0], south[1] - 300, top - 200], [north[0], north[1] + 300, top - 200]]
        self.assertEqual(map_paths.crossings(bank, self.objects), [], 'bank to bank: on and off by its ends')
        for p in pieces:                                 # follow ground takes the deck on every piece
            self.assertIsNotNone(map_paths.deck_at(p[0], p[1], self.objects))


class RealStairs(unittest.TestCase):
    """Two of Balmora's stairs as the master places them (references 22544, ex_hlaalu_dsteps_03, and 32634,
    ex_hlaalu_steps_04; positions and rotations read from the records, never typed in): walked along their axis a path
    passes, entered by their side it is flagged."""
    REFS = {22544: 'ex_hlaalu_dsteps_03', 32634: 'ex_hlaalu_steps_04'}

    @classmethod
    def setUpClass(cls):
        cls.objects, cls.placed = placed_from_the_master(cls.REFS)

    def test_along_passes_and_sideways_is_flagged(self):
        self.assertEqual(sorted(o['ref'] for o in self.objects), sorted(self.REFS))
        for o in self.objects:
            with self.subTest(ref=o['ref']):
                self.assertEqual(o['id'], self.REFS[o['ref']])
                self.assertTrue(o['stair'])
                self.assertIsNotNone(o['axis'], 'a stair\'s axis is read from its model')
                ax, ay = o['axis']
                cx, cy, z = self.placed[o['ref']]['position']
                proj = [p[0] * ax + p[1] * ay for p in o['poly']]
                half = (max(proj) - min(proj)) / 2 + 200
                mid = (max(proj) + min(proj)) / 2 - (cx * ax + cy * ay)
                ox, oy = cx + ax * mid, cy + ay * mid
                along = [[ox - ax * half, oy - ay * half, z], [ox + ax * half, oy + ay * half, z]]
                self.assertEqual(map_paths.crossings(along, self.objects), [], 'walked along its axis')
                side = [[ox + ay * 400, oy - ax * 400, z], [ox - ay * 400, oy + ax * 400, z]]
                hits = map_paths.crossings(side, self.objects)
                self.assertEqual([(h['ref'], h['why']) for h in hits], [(o['ref'], 'enters the stairs from the side')])


class Pieces(unittest.TestCase):
    def test_a_stairs_axis(self):
        import numpy as np
        steps = []
        for k in range(8):                  # eight steps of 24 units climbing along y, 256 wide in x
            for x in (-128, 128):
                for y in (k * 40, k * 40 + 40):
                    steps += [[x, y, 24 * (k + 1)], [x, y, 0]]
        v = np.array(steps, dtype=float)
        self.assertEqual(game_map.stair_axis(v), [0, 1])
        self.assertEqual(game_map.stair_axis(v[:, [1, 0, 2]]), [1, 0])
        flat = v.copy()
        flat[:, 2] = np.minimum(flat[:, 2], 20)
        self.assertIsNone(game_map.stair_axis(flat), 'no climb over a step: no axis')
        poly, top, bottom, axis = game_map.placed({'position': [100.0, 200.0, 50.0],
                                                   'rotation_radians': [0.0, 0.0, 1.5707963267948966]},
                                                  [[-128, 0], [128, 0], [128, 320], [-128, 320]], 0.0, 192.0, [0, 1])
        self.assertEqual((top, bottom), (242.0, 50.0))
        self.assertEqual([abs(v) for v in axis], [1.0, 0.0])
        self.assertNotIn('-0.0', json.dumps(axis))

    def test_the_walk_limit_is_the_engines(self):
        self.assertEqual(game_map.engine_walkable_z(), map_paths.WALKABLE_Z)

    def test_levels_halve_to_one_tile(self):
        lv = game_map.levels_for(1024, [-30, -20, 25, 30])
        self.assertEqual(lv[-1]['px_per_cell'], 1024)
        self.assertLessEqual(55 * lv[0]['px_per_cell'], 256)
        self.assertEqual([x['z'] for x in lv], list(range(len(lv))))

    def test_overview_pixel_and_back(self):
        ov = {'bounds_units': [-8192 * 30, -8192 * 20, 8192 * 25, 8192 * 30], 'size': [512, 465]}
        px, py = game_map.overview_pixel(ov, 0.0, 0.0)
        self.assertAlmostEqual(px, 30 * 512 / 55)
        self.assertAlmostEqual(py, 30 * 465 / 50)

    def test_door_pin_is_a_door(self):
        world = {'cells': {(0, 0): {'name': 'Seyda Neen', 'refs': [
            {'id': 'PrisonMarker', 'number': 1, 'position': [1, 2, 3], 'door_to': 'Seyda Neen, Census and Excise Office'}]}},
            'objects': {'prisonmarker': {'type': 'STAT'}}}
        self.assertEqual(game_map.find_pins(world), [])

    def test_flora_and_kinds(self):
        self.assertTrue(game_map.is_flora({'model': 'f\\flora_tree_01.nif', 'organic': False}))
        self.assertTrue(game_map.is_flora({'model': 'o\\contain_barrel.nif', 'organic': True}))
        self.assertFalse(game_map.is_flora({'model': 'x\\ex_hlaalu_b_01.nif', 'organic': False}))
        self.assertEqual(game_map.kind_of('ex_vivec_bridge_01', {'type': 'STAT', 'model': 'x\\a.nif'}), 'bridge')
        self.assertEqual(game_map.kind_of('ex_hlaalu_b_01', {'type': 'STAT', 'model': 'x\\a.nif'}), 'building')
        self.assertEqual(game_map.kind_of('anything', {'type': 'DOOR', 'model': 'x\\a.nif'}), 'door')
        for ident in ('ex_common_plat_end', 'ex_common_plat_cent', 'ex_t_platform_02'):     # a bridge's planks
            self.assertEqual(game_map.kind_of(ident, {'type': 'STAT', 'model': 'x\\%s.nif' % ident}), 'bridge', ident)
        for ident in ('misc_de_plate_01', 'ex_t_plateau'):
            self.assertNotEqual(game_map.kind_of(ident, {'type': 'STAT', 'model': 'x\\%s.nif' % ident}), 'bridge', ident)
        self.assertEqual(game_map.kind_of('ex_de_railing_02', {'type': 'STAT', 'model': 'x\\a.nif'}), 'wall')

    def test_the_map_is_not_in_the_repository(self):
        # game-derived files never ship: the public file list holds the tools, never a map folder's files
        listed = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        self.assertIn('tools/game_map.py', listed)
        for name in listed:
            self.assertFalse(name.endswith(('.f32', '.u16')) or '/maps/' in name and name.endswith('.webp'), name)


if __name__ == '__main__':
    unittest.main()
