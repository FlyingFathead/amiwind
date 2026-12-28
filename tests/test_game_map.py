# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit Map's map maker (tools/game_map.py) on a made-up master and archive: the pyramid and its index, the land
heights and ground squares, the road textures, the game's place markers and the known pins, the reuse key (a second
run reused, a loose texture making another map), the build stage that never fails the build, the cache link and the
still; a stair's axis and the objects' rows. No game data: every record and texture here is made by the test, except
RealStairs, which reads two of Balmora's stairs from the player's own master when it is there and skips otherwise."""
import io
import json
import math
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


def master_land(data, cells, folder):
    """The land's height (game_map.LandHeights) of the CELLS ({(x, y), ...}) and the cells around them, from
    Morrowind.esm's own land records, written into FOLDER as a made map holds them."""
    lands = game_map.read_master((data / 'Morrowind.esm').read_bytes())['lands']
    (Path(folder) / 'heights').mkdir(parents=True, exist_ok=True)
    for cx, cy in {(x + dx, y + dy) for x, y in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1)}:
        if (cx, cy) in lands:
            (Path(folder) / 'heights' / ('%d_%d.f32' % (cx, cy))).write_bytes(
                game_map.heights_of(lands[cx, cy][0]).astype('<f4').tobytes())
    return game_map.LandHeights(folder)


def placed_from_the_master(wanted, land_folder=None, doors=False, lava=False, switches=False):
    """The objects map_paths.crossings reads, and the raw references, for the references WANTED ({number: id}) of
    Morrowind.esm: positions, rotations and models read from the records, the outlines and the walking surfaces from
    the models, with LAND_FOLDER the land under steps and stairs (master_land), with DOORS the doors that lead
    somewhere in their cells and the cells around (their names and where they lead: the titles), with LAVA the
    lava pools (the activators whose script hurts, tools/lava.py, by their lava faces: make's own steps), and with
    SWITCHES the switches (tools/world_mechanisms.py switches, as make reads them); a skip without the player's own
    data."""
    data = data_files()
    if data is None:
        raise unittest.SkipTest("requires the player's own Morrowind data")
    from mwad.esm import records, subrecords
    every, known = {}, {}
    raw = (data / 'Morrowind.esm').read_bytes()
    for tag, _, payload in records(raw):
        if tag == 'CELL':
            cell = game_map._cell(payload, subrecords)
            if cell:
                every[cell['grid']] = cell
        elif tag == 'STAT' or (doors and tag == 'DOOR') or ((lava or switches) and tag == 'ACTI'):
            s = dict(subrecords(payload))
            ident = game_map._z(s.get('NAME', b'')).casefold()
            if tag == 'DOOR' or ident in wanted.values():
                known[ident] = {'type': tag, 'model': game_map._z(s.get('MODL', b'')), 'organic': False,
                                'name': game_map._z(s.get('FNAM', b''))}
    grids = {k for k, c in every.items() if any(r['number'] in wanted for r in c['refs'])}
    if doors:
        grids = {(x + dx, y + dy) for x, y in grids for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    cells = {}
    for k in sorted(grids):
        refs = [r for r in every.get(k, {'refs': []})['refs'] if r['number'] in wanted or (
            doors and known.get(r['id'].casefold(), {}).get('type') == 'DOOR' and 'door_dest' in r)]
        if refs:
            cells[k] = dict(every[k], refs=refs)
    models = {i: known[i] for i in {r['id'].casefold() for c in cells.values() for r in c['refs']}}
    outlines = {}
    for ident, obj in models.items():
        model, outline, zmin, zmax, why, axis, walk, collision = game_map.model_outline((
            str(data), ['Morrowind.esm'], obj['model'], obj['type'] == 'STAT', game_map.kind_of(ident, obj) == 'rock'))
        assert outline, why
        outlines[model] = (outline, zmin, zmax, axis, walk, collision)
    land = master_land(data, set(cells), land_folder) if land_folder else None
    world, pools = {'cells': cells, 'objects': models}, None
    if switches:
        import world_mechanisms
        world['switches'] = world_mechanisms.switches(raw)
    if lava:
        import lava as lava_module
        world['molten'] = lava_module.molten_objects(raw)
        pools = {}
        for ident, obj in models.items():
            if ident in world['molten']:
                model, points, why = game_map.lava_surface((str(data), ['Morrowind.esm'], obj['model']))
                assert points, why
                pools[model] = points
    rows, _, _ = game_map.object_layers(world, outlines, land, pools)
    objects = [o for o in map_paths.object_rows({'format': map_paths.OBJECTS_FORMAT, 'objects': rows})
               if o['ref'] in wanted]
    return objects, {r['number']: r for c in cells.values() for r in c['refs'] if r['number'] in wanted}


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
        planks = []
        for p in pieces:                                 # follow ground takes the deck on every piece: its planks
            deck = map_paths.deck_at(p[0], p[1], self.objects)
            self.assertIsNotNone(deck)
            self.assertIsNotNone(deck['walk'], 'its walking surface is read from its model')
            planks.append(map_paths.deck_height(deck, p[0], p[1]))
        for z in planks:                                 # the planks, 120 to 140 under the posts' tops
            self.assertTrue(top - 140 <= z <= top - 120, (top, planks))
        self.assertEqual(map_paths.crossings(line(min(planks)), self.objects), [], 'walked on its planks')


class RealRocks(unittest.TestCase):
    """THE KINDS on the master: the West Gash rock on the way into Balmora (reference 32893, terrain_rock_wg_02, cell
    -3,-3) and a Red Mountain rock (reference 247856, terrain_rock_rm_14, cell 5,9), both with their models under
    meshes/f/ beside the plants, are rocks (they were drawn as trees and never checked): solid, drawn by their part
    above the land; a leg through each at the land's height runs into it, the same leg high over it passes."""
    REFS = {32893: 'terrain_rock_wg_02', 247856: 'terrain_rock_rm_14'}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        objects, cls.placed = placed_from_the_master(cls.REFS, cls.tmp.name)
        cls.rows = {o['ref']: o for o in objects}
        cls.land = game_map.LandHeights(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_rocks_in_the_way(self):
        self.assertEqual(sorted(self.rows), sorted(self.REFS))
        for n, ident in self.REFS.items():
            o = self.rows[n]
            self.assertEqual((o['kind'], o['id'].casefold(), o['solid']), ('rock', ident, True), n)
            x0, y0, x1, y1 = o['box']
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            ground = self.land(cx, cy)
            self.assertGreater(o['top'], ground + map_paths.STEP_UNITS, 'it stands above the land')
            through = [[x0 - 600, cy, ground], [x1 + 600, cy, ground]]
            self.assertEqual([(h['ref'], h['why']) for h in map_paths.crossings(through, list(self.rows.values()))],
                             [(n, 'runs into')], n)
            over = [[x0 - 600, cy, o['top'] + 400], [x1 + 600, cy, o['top'] + 400]]
            self.assertEqual(map_paths.crossings(over, list(self.rows.values())), [], n)


class PlaceIndex(unittest.TestCase):
    """The place index of a made map (place_index): the place markers' regions and places, and the checklist's places
    and interiors, each at its door from outside (or that of the interior it is reached through), each name and kind
    once, sorted by name."""

    def test_rows(self):
        poi = [{'kind': 'exterior place', 'name': 'Ald Redaynia', 'region': 'Sheogorad', 'grids': [[-4, 21], [-3, 21]],
                'converted': False},
               {'kind': 'tomb', 'name': "Uvirith's Grave", 'region': 'Molag Amur Region', 'settlement': '',
                'entrances': [{'grid': [9, -1], 'position': [77000.04, -3000.0, 700.06], 'exterior': '',
                               'region': 'Molag Amur Region'}], 'reached_through': None, 'unreachable': False},
               {'kind': 'tomb', 'name': "Uvirith's Grave, Lower", 'region': 'Molag Amur Region', 'settlement': '',
                'entrances': [], 'reached_through': "Uvirith's Grave", 'unreachable': False},
               {'kind': 'interior', 'name': 'Test Cell', 'region': '', 'settlement': '', 'entrances': [],
                'reached_through': None, 'unreachable': True},
               {'kind': 'exterior place', 'name': 'Molag Mar', 'region': 'Molag Amur Region', 'grids': [[13, -8]]}]
        places = {'regions': [{'name': 'Molag Amur Region', 'x': 102400, 'y': 4096}],
                  'places': [{'name': 'Molag Mar', 'x': 110592, 'y': -61440}]}
        rows = game_map.place_index(poi, places, lambda x, y: 12.34 if x > 0 else None)
        self.assertEqual(rows, [
            ['Ald Redaynia', 'place', 'Sheogorad', -3, 21, -24576.0, 176128.0, None, False, None],
            ['Molag Amur Region', 'region', 'Molag Amur Region', 12, 0, 102400, 4096, 12.3, False, None],
            ['Molag Mar', 'place', 'Molag Amur Region', 13, -8, 110592, -61440, 12.3, False, None],
            ['Test Cell', 'interior', '', None, None, None, None, None, True, None],
            ["Uvirith's Grave", 'tomb', 'Molag Amur Region', 9, -1, 77000.0, -3000.0, 700.1, True, None],
            ["Uvirith's Grave, Lower", 'tomb', 'Molag Amur Region', 9, -1, 77000.0, -3000.0, 700.1, True,
             "Uvirith's Grave"]])
        got = map_paths.place_index_rows({'format': map_paths.PLACE_INDEX_FORMAT, 'places': rows})
        self.assertEqual([r['name'] for r in got], [r[0] for r in rows])
        self.assertIn('place-index.json', game_map.__doc__)
        self.assertIn('tools/poi_checklist.py', game_map.CODE)


class RealPlaceIndex(unittest.TestCase):
    """The place index made from the player's own masters (every one there of Morrowind, Tribunal and Bloodmoon, merged
    as make merges them): the save form's cases give the game's own spelling."""

    @classmethod
    def setUpClass(cls):
        data = data_files()
        if data is None:
            raise unittest.SkipTest("requires the player's own Morrowind data")
        import poi_checklist
        from mwad.masters import master_path
        cls.tmp = tempfile.TemporaryDirectory()
        masters = [m for m in ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm') if (data / m).is_file()]
        cls.bloodmoon = 'Bloodmoon.esm' in masters
        raw = master_path(data, masters, merged_dir=Path(cls.tmp.name) / 'merged-masters').read_bytes()
        import world_mechanisms
        world = game_map.read_master(raw)
        world['switches'] = world_mechanisms.switches(raw)              # as make reads them (the places' switches)
        cls.places = places = game_map.place_markers(world)
        cls.rows = game_map.place_index(poi_checklist.build(raw, set()), places)
        cls.index = map_paths.PlaceIndex(map_paths.place_index_rows({'format': map_paths.PLACE_INDEX_FORMAT,
                                                                       'places': cls.rows}))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_places(self):
        by_name = {}
        for r in self.index.rows:
            by_name.setdefault(r['name'], r)
        self.assertGreater(len(self.rows), 1200)
        self.assertEqual(by_name['Erabenimsun Camp']['kind'], 'place')
        self.assertIsNotNone(by_name['Erabenimsun Camp']['cell'])
        graves = [r for r in self.index.rows if r['name'] == "Uvirith's Grave"]     # a named place outside
        self.assertTrue(graves and all(r['at'] is not None and r['cell'] for r in graves), graves)
        yurts = [r for r in self.index.rows if r['name'].startswith('Erabenimsun Camp, ')]
        self.assertTrue(yurts and all(r['interior'] and r['at'] for r in yurts), yurts)    # interiors at their doors
        for name in ('Rotheran', 'Dagon Fel', 'Ald Redaynia', 'Tel Vos', 'Ahemmusa Camp', 'Molag Mar', 'Suran'):
            self.assertIn(name, by_name)
        if self.bloodmoon:
            self.assertIn('Raven Rock, Bar', by_name)                    # a Bloodmoon interior
            self.assertIn('Fort Frostmoth, Armory', by_name)

    def test_his_cases(self):
        title = self.index.title
        self.assertEqual(title('Tel_Vos_to_Ahemmusa_Camp')['suggested'], 'Tel Vos to Ahemmusa Camp')
        self.assertEqual(title("Uvirith's grave")['suggested'], "Uvirith's Grave")
        self.assertEqual(self.index.check("Uvirith's grave")['how'], 'spelling')
        self.assertEqual(self.index.check('Molag Maar')['place'], 'Molag Mar')
        self.assertEqual(self.index.check('Erabenimsum')['place'], 'Erabenimsun Camp')
        self.assertEqual(title('Erabenimsum Camp to Molag Maar')['suggested'], 'Erabenimsun Camp to Molag Mar')
        self.assertEqual(title('Molag Mar to Suran')['parts'][1]['how'], 'same')
        for name in ('Rotheran', 'Dagon Fel', 'Ald Redaynia'):
            self.assertEqual(self.index.check(name)['how'], 'same', name)

    def test_landmarks_regions_and_islands(self):
        """MAP-PLACE-CHECK-FLAGS-LANDMARKS-77 on the game's own names: the save check reads the index with
        map_paths.place_extras of the same map's place markers, as map_paths.place_index_of does."""
        index = map_paths.PlaceIndex(map_paths.with_place_extras(self.index.rows, self.places))
        for name in ('West Gash', 'Bitter Coast', 'Ashlands', 'Vvardenfell'):
            self.assertEqual(index.check(name)['how'], 'same', name)
        self.assertIn('title: "Vvardenfall" names no place; the nearest: Vvardenfell',
                      index.lines('North Vvardenfall Coast Pathway'))
        self.assertFalse([t for t in index.lines('Another route to Tin-Ahhe, from North') if '"Another"' in t])
        if self.bloodmoon:
            for name in ('Wind Stone', 'Beast Stone', 'Solstheim', 'Brodir Grove'):
                self.assertEqual(index.check(name)['how'], 'same', name)
            self.assertEqual(index.lines('', 'Wind Stone (Solstheim)', 'Wind Stone, Solstheim'), [])
            self.assertEqual(index.lines('', 'Windstone'), ['from: "Windstone" is "Wind Stone" in the game'])


class RealLavaPools(unittest.TestCase):
    """Three of the Molag Amur lava pools as the master places them (in_lava_1024 and in_lava_256, script lava):
    each a row of the kind lava, 20 damage a second, its surface its top; 396172 (at 84288 20672) lies wholly over
    the land, 379121 (at 91008 2976) partly, and 240384 (at 88576 21952) wholly under it. A leg through the open
    pool at the lava's height crosses lava; the same leg high over it, and a leg over the buried one, do not."""
    REFS = {396172: 'in_lava_1024', 379121: 'in_lava_1024', 240384: 'in_lava_256'}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        objects, cls.placed = placed_from_the_master(cls.REFS, cls.tmp.name, lava=True)
        cls.rows = {o['ref']: o for o in objects}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @staticmethod
    def share(o):
        box = o['box']
        return sum((r[2] - r[0]) * (r[3] - r[1]) for r in o['lava']['visible']) / ((box[2] - box[0]) * (box[3] - box[1]))

    def test_the_rows(self):
        self.assertEqual(sorted(self.rows), sorted(self.REFS))
        for ref, o in self.rows.items():
            self.assertEqual((o['kind'], o['id'], o['lava']['dps']), ('lava', self.REFS[ref], 20.0), ref)
            self.assertEqual(o['top'], round(self.placed[ref]['position'][2]), ref)   # the lava's surface
        self.assertEqual([round(v) for v in self.rows[396172]['box']], [83776, 20160, 84800, 21184])
        self.assertGreater(self.share(self.rows[396172]), 0.95)
        self.assertTrue(0.4 < self.share(self.rows[379121]) < 0.95, self.share(self.rows[379121]))
        self.assertEqual(self.rows[240384]['lava']['visible'], [])

    def test_crossing_it(self):
        objects = list(self.rows.values())
        open_pool = self.rows[396172]
        z = open_pool['top'] - 40
        hits = map_paths.crossings([[83600, 20672, z], [85000, 20672, z]], objects)
        self.assertEqual([(h['leg'], h['ref'], h['why']) for h in hits], [(0, 396172, map_paths.LAVA)])
        self.assertTrue(900 <= hits[0]['inside'] <= 1100, hits[0])
        self.assertEqual(map_paths.crossing_text(hits[0]), 'leg 1-2 crosses lava: in_lava_1024 (ref 396172)')
        self.assertEqual(map_paths.crossings([[83600, 20672, z + 600], [85000, 20672, z + 600]], objects), [])
        buried = self.rows[240384]
        self.assertEqual(map_paths.crossings([[88400, 21952, buried['top']], [88750, 21952, buried['top']]],
                                             objects), [])


class Switches(unittest.TestCase):
    """THE SWITCHES on a made-up Ghostgate: the place markers list each placed switch with its game name, record id,
    reference, script and what it acts on (the nearest placed reference of that record within SWITCH_REACH; a far
    one is not named); an activator that is no switch is not listed; make reads them (world_mechanisms in CODE)."""

    @staticmethod
    def world():
        def ref(number, ident, x, y, z):
            return {'number': number, 'id': ident, 'position': [x, y, z], 'rotation_radians': [0.0, 0.0, 0.0],
                    'scale': 1.0}
        acti = {'type': 'ACTI', 'organic': False}
        return {'cells': {(2, 4): {'name': 'Ghostgate', 'region': 'red mountain region', 'water': 0.0, 'refs': [
                    ref(296005, 'ex_gg_gateswitch_01', 20736.0, 38817.0, 1326.0),
                    ref(248226, 'ex_gg_portcullis_01', 20736.0, 39380.0, 1408.0),
                    ref(7, 't_lever_01', 20900.0, 38817.0, 1326.0)]},
                          (5, 4): {'name': '', 'region': 'red mountain region', 'water': 0.0, 'refs': [
                              ref(9, 'ex_gg_portcullis_01', 20736.0 + 3 * game_map.CELL, 39380.0, 1408.0)]}},
                'regions': {'red mountain region': 'Red Mountain Region'},
                'objects': {'ex_gg_gateswitch_01': dict(acti, model='x\\ex_gg_gateswitch_01.nif', name='Switch'),
                            'ex_gg_portcullis_01': dict(acti, model='x\\ex_gg_portcullis_01.nif', name=''),
                            't_lever_01': dict(acti, model='x\\t_lever.nif', name='Lever')},
                'switches': {'ex_gg_gateswitch_01': {'id': 'ex_gg_gateswitch_01', 'name': 'Switch',
                                                     'script': 'GG_OpenGate1',
                                                     'acts': [('moves', 'ex_gg_portcullis_01')]}}}

    def test_the_place_markers(self):
        places = game_map.place_markers(self.world())
        self.assertEqual(places['switches'], [{
            'name': 'Switch', 'x': 20736.0, 'y': 38817.0, 'z': 1326.0, 'cell': [2, 4], 'id': 'ex_gg_gateswitch_01',
            'reference': 296005, 'script': 'GG_OpenGate1',
            'acts': [{'verb': 'moves', 'id': 'ex_gg_portcullis_01', 'ref': 248226}]}])
        self.assertIn('switches', places['rules'])
        self.assertEqual(game_map.place_markers(dict(self.world(), switches={}))['switches'], [])

    def test_what_it_acts_on(self):
        world = self.world()
        mechanism = world['switches']['ex_gg_gateswitch_01']
        switch = world['cells'][2, 4]['refs'][0]
        far = dict(world, cells={k: c for k, c in world['cells'].items() if k != (2, 4)})   # only the one 3 cells off
        self.assertEqual(game_map.switch_acts(mechanism, switch, game_map.switch_targets(far)),
                         [{'verb': 'moves', 'id': 'ex_gg_portcullis_01', 'ref': None}])
        self.assertEqual(game_map.switch_targets(world)['ex_gg_portcullis_01'],
                         [(20736.0, 39380.0, 1408.0, 248226), (20736.0 + 3 * game_map.CELL, 39380.0, 1408.0, 9)])
        self.assertEqual(game_map.switch_targets(dict(world, switches={})), {})

    def test_the_rows(self):
        square = [[-12, -12], [12, -12], [12, 12], [-12, 12]]
        outlines = {'x\\ex_gg_gateswitch_01.nif': (square, 0.0, 120.0, None),
                    'x\\ex_gg_portcullis_01.nif': ([[-256, -16], [256, -16], [256, 16], [-256, 16]], -100.0, 400.0,
                                                   None),
                    'x\\t_lever.nif': (square, 0.0, 120.0, None),
                    'f\\Act_BM_stone_earth_01.NIF': ([[-100, -100], [100, -100], [100, 100], [-100, 100]], 0.0, 300.0,
                                                     None)}
        # a switch whose model is under meshes/f/ (a Skaal stone) is a switch, never flora (nor would it be flora
        # without its script: the folder decides no kind)
        world = self.world()
        world['cells'][2, 4]['refs'].append({'number': 8399524, 'id': 'Act_BM_stone_earth_01',
                                              'position': [21500.0, 38817.0, 1326.0],
                                              'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0})
        stone = {'type': 'ACTI', 'organic': False, 'model': 'f\\Act_BM_stone_earth_01.NIF', 'name': 'Earth Stone'}
        world['objects']['act_bm_stone_earth_01'] = stone
        world['switches']['act_bm_stone_earth_01'] = {'id': 'Act_BM_stone_earth_01', 'name': 'Earth Stone',
                                                      'script': 'stoneEarthScript',
                                                      'acts': [('enables', 'act_bm_earth_parts')]}
        self.assertFalse(game_map.is_flora(stone, 'Act_BM_stone_earth_01'))
        rows, flora, counts = game_map.object_layers(world, outlines)
        by_ref = {r[6]: r for r in rows}
        self.assertEqual(sorted(by_ref), [9, 248226, 296005, 8399524])  # the lever, as small: left out
        self.assertEqual(flora, [])
        switch = by_ref[296005]
        self.assertEqual((switch[0], switch[1], switch[9]), ('switch', 'ex_gg_gateswitch_01',
                                                             {'name': 'Switch', 'from': 'record'}))
        self.assertEqual(switch[12], {'script': 'GG_OpenGate1',
                                      'acts': [{'verb': 'moves', 'id': 'ex_gg_portcullis_01', 'ref': 248226}]})
        self.assertEqual((by_ref[8399524][0], by_ref[8399524][12]),
                         ('switch', {'script': 'stoneEarthScript',
                                     'acts': [{'verb': 'enables', 'id': 'act_bm_earth_parts', 'ref': None}]}))
        self.assertEqual(by_ref[248226][0], 'building')
        self.assertEqual((counts['switch'], counts['switch_big'], counts['switch_flora'], counts['small']),
                         (2, 1, 0, 1))      # the stone, 200 wide: an object of another kind in the way before
        self.assertIn('switch', game_map.KINDS)
        self.assertIn('switch', game_map.OBJECT_STYLE)
        self.assertIn('tools/world_mechanisms.py', game_map.CODE)
        self.assertGreaterEqual(game_map.TOOL_VERSION, 6)
        self.assertIn('THE SWITCHES', game_map.__doc__)


class RealGhostgateSwitches(unittest.TestCase):
    """The Ghostgate's gate switches as the master places them (cells 2,4 and 2,5): ex_gg_gateswitch_01 at 296005 and
    296007, one on each side of the first gate, moves ex_gg_portcullis_01 (248226); ex_gg_gateswitch_02 at 437731
    and 296004, on each side of the second, moves ex_gg_portcullis_02 (248225). Each is a row of the kind switch with
    its game name, record id and reference, never in the way; the portcullis it moves is."""
    REFS = {296005: 'ex_gg_gateswitch_01', 296007: 'ex_gg_gateswitch_01', 437731: 'ex_gg_gateswitch_02',
            296004: 'ex_gg_gateswitch_02', 248226: 'ex_gg_portcullis_01', 248225: 'ex_gg_portcullis_02'}
    MOVES = {296005: 248226, 296007: 248226, 437731: 248225, 296004: 248225}

    @classmethod
    def setUpClass(cls):
        objects, cls.placed = placed_from_the_master(cls.REFS, switches=True)
        cls.rows = {o['ref']: o for o in objects}
        cls.objects = objects

    def test_the_rows(self):
        self.assertEqual(sorted(self.rows), sorted(self.REFS))
        for ref, target in self.MOVES.items():
            o = self.rows[ref]
            self.assertEqual((o['kind'], o['id'], o['title']['name']), ('switch', self.REFS[ref], 'Switch'), ref)
            self.assertEqual(o['switch']['acts'], [{'verb': 'moves', 'id': self.REFS[target], 'ref': target}], ref)
            self.assertFalse(o['gate'], ref)
        for ref in (248226, 248225):
            self.assertNotEqual(self.rows[ref]['kind'], 'switch', ref)

    def test_never_in_the_way(self):
        switch = self.placed[296005]['position']
        z = switch[2]
        past = map_paths.crossings([[switch[0] - 300, switch[1], z], [switch[0] + 300, switch[1], z]], self.objects)
        self.assertFalse([h for h in past if h['kind'] == 'switch'], past)
        gate = self.placed[248226]['position']
        through = map_paths.crossings([[gate[0], gate[1] - 400, z], [gate[0], gate[1] + 400, z]], self.objects)
        self.assertIn(248226, [h['ref'] for h in through], through)       # the closed portcullis is in the way


class RealCantons(unittest.TestCase):
    """Vivec's Foreign Quarter canton (reference 82613, ex_vivec_c_02) and Molag Mar's (186122, ex_vivec_c_01, the
    same kind of model), each with the bridge piece that reaches it (82731 and 186125, ex_vivec_b_wb_01), as the master
    places them, with the doors around them: their platforms are walked on (map_paths WALKED_BUILDING), a path from a
    bridge onto a platform passes once its last point is on the platform, and each is titled by the interior most of
    its doors lead into."""
    REFS = {82613: 'ex_vivec_c_02', 82731: 'ex_vivec_b_wb_01', 186122: 'ex_vivec_c_01', 186125: 'ex_vivec_b_wb_01'}
    # paths as they were drawn on the map, from a bridge to the canton: their last points on the water (0), as a map
    # without the canton's platforms gave them
    VIVEC = [[29968, -74734, 529], [29892, -76920, 0]]
    MOLAG_MAR = [[105202, -61864, 575], [107654, -61889, 0]]

    @classmethod
    def setUpClass(cls):
        cls.objects, cls.placed = placed_from_the_master(cls.REFS, doors=True)
        cls.by_ref = {o['ref']: o for o in cls.objects}

    def follow_ground(self, path):
        """PATH's last point put where follow ground puts it, coming from the point before (map_paths.deck_at)."""
        x, y = path[-1][:2]
        deck = map_paths.deck_at(x, y, self.objects, path[-2][2])
        self.assertIsNotNone(deck)
        return path[:-1] + [[x, y, map_paths.deck_height(deck, x, y, path[-2][2])]], deck

    def test_platforms_walked_on_and_titles(self):
        self.assertEqual(sorted(self.by_ref), sorted(self.REFS))
        for n in (82613, 186122):
            o = self.by_ref[n]
            self.assertEqual((o['kind'], o['walked'], o['deck'], o['ground']), ('building', True, False, None), n)
            self.assertIsNotNone(o['walk'], 'its walking surface is read from its model')
        self.assertEqual(map_paths.object_title(self.by_ref[82613]),
                         {'text': 'Vivec, Foreign Quarter Upper Waistworks', 'from': 'door', 'more': 3, 'to': None})
        self.assertEqual(map_paths.object_title(self.by_ref[186122]),
                         {'text': 'Molag Mar, Waistworks', 'from': 'door', 'more': 4, 'to': None})
        # as drawn: the last point on the water, under the end of the bridge piece; the canton has nothing to stand on
        # there in the game (its walking surface read from its collision: tool version 8; its drawn faces had levels
        # 530 and 548 there, which its collision does not hold)
        self.assertEqual(map_paths.walk_levels(self.by_ref[82613], 29892, -76920), [])
        self.assertIn((82731, 'goes under the deck of'),
                      [(h['ref'], h['why']) for h in map_paths.crossings(self.VIVEC, self.objects)])
        self.assertEqual([(h['ref'], h['why']) for h in map_paths.crossings(self.MOLAG_MAR, self.objects)],
                         [(186122, 'runs into')])
        # follow ground again: the Vivec point on the end of the bridge's ramp over the platform, Molag Mar's on the
        # canton's platform; both pass
        vivec, on = self.follow_ground(self.VIVEC)
        self.assertEqual(on['ref'], 82731)
        self.assertTrue(650 < vivec[-1][2] < 750, vivec)
        self.assertEqual(map_paths.crossings(vivec, self.objects), [])
        molag, on = self.follow_ground(self.MOLAG_MAR)
        self.assertEqual(on['ref'], 186122)
        self.assertTrue(540 < molag[-1][2] < 620, molag)
        self.assertEqual(map_paths.crossings(molag, self.objects), [])
        for n, path in ((82613, vivec), (186122, molag)):    # on into the canton's body at the platform's height
            mid = self.placed[n]['position']
            hits = map_paths.crossings([path[-1], [mid[0], mid[1], path[-1][2]]], self.objects)
            self.assertIn((n, 'runs into'), [(h['ref'], h['why']) for h in hits], n)
        # where a walkway stands over the platform, the level the walker comes from (32 units north of the square the
        # drawn faces had it at: the platform's collision ends a square before its drawn edge, at -77532 the walkway
        # alone)
        c = self.by_ref[82613]
        levels = map_paths.walk_levels(c, 29892, -77500)
        self.assertEqual(len(levels), 2, levels)
        low, high = sorted(levels)
        self.assertTrue(560 < low < 600 and 1750 < high < 1850, levels)
        self.assertEqual((map_paths.deck_height(c, 29892, -77500, 576), map_paths.deck_height(c, 29892, -77500, 1800)),
                         (low, high))


class RealRedoranSteps(unittest.TestCase):
    """Ald'ruhn's Redoran steps as the master places them (references 4640, ex_redoran_steps_01, and 4641,
    ex_redoran_steps_02): no axis is read from their models (a broad flight with a parapet along each side, and one
    that turns), so their walking surface and the land under them decide (game_map.py walk_grid, land_grid): a path
    down both flights as it was drawn on the map passes; one straight across each, over its parapets, is flagged."""
    REFS = {4640: 'ex_redoran_steps_01', 4641: 'ex_redoran_steps_02'}
    DOWN = [[-12446, 56745, 2582], [-12518, 54197, 2343], [-12782, 53048, 2150], [-13720, 52447, 2087]]

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.objects, cls.placed = placed_from_the_master(cls.REFS, cls.tmp.name)
        cls.land = game_map.LandHeights(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_down_the_flights_passes_and_across_is_flagged(self):
        self.assertEqual(sorted(o['ref'] for o in self.objects), sorted(self.REFS))
        for o in self.objects:
            self.assertEqual((o['stair'], o['axis'], o['deck']), (True, None, False), o['ref'])
            self.assertIsNotNone(o['walk'], 'its walking surface is read from its model')
            self.assertIsNotNone(o['ground'], 'and the land under it')
        self.assertEqual(map_paths.crossings(self.DOWN, self.objects), [], 'down both flights')
        old = [dict(o, walk=None, ground=None) for o in self.objects]
        self.assertEqual([(h['leg'], h['ref'], h['why']) for h in map_paths.crossings(self.DOWN, old)],
                         [(0, 4640, 'runs into the stairs (their axis unknown)'),
                          (1, 4641, 'runs into the stairs (their axis unknown)'),
                          (2, 4641, 'runs into the stairs (their axis unknown)')], 'before the walking surface')
        for o in self.objects:
            with self.subTest(ref=o['ref']):
                x0, y0, x1, y1 = o['box']
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                a, b = [cx - 1200, cy], [cx + 1200, cy]
                across = [a + [self.land(*a)], b + [self.land(*b)]]
                self.assertEqual([(h['ref'], h['why']) for h in map_paths.crossings(across, self.objects)],
                                 [(o['ref'], 'enters the stairs from the side')], 'across, from the land')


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

    def test_a_walking_surface(self):
        import numpy as np
        # a plank 256 x 64 at z 10, a rail 8 wide at z 100 over its north edge (90 over the plank: no head room under
        # it) and a roof at z 400 over its west half (head room under it), each two faces with the up side
        # counter-clockwise
        v = np.array([[-128, -32, 10], [128, -32, 10], [128, 32, 10], [-128, 32, 10],
                      [-128, 24, 100], [128, 24, 100], [128, 32, 100], [-128, 32, 100],
                      [-128, -32, 400], [0, -32, 400], [0, 32, 400], [-128, 32, 400]], dtype=float)
        faces = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7), (8, 9, 10), (8, 10, 11)]
        s = game_map.walk_samples(v, faces)
        got = {(float(x), float(y), float(z)) for x, y, z in s}
        self.assertEqual(len(s), 32 * 7 + 32 + 16 * 8)          # the plank but under the rail, the rail, the roof
        self.assertIn((-124.0, -28.0, 10.0), got)              # the plank under the roof
        self.assertNotIn((-124.0, 28.0, 10.0), got)            # the plank under the rail
        self.assertIn((-124.0, 28.0, 100.0), got)
        self.assertIsNone(game_map.walk_samples(v, [(0, 2, 1)]))     # a face upside down: nothing to stand on
        grid = game_map.walk_grid({'position': [1000.0, 2000.0, 50.0], 'rotation_radians': [0.0, 0.0, 0.0]}, s)
        self.assertEqual(grid[:5], [864, 1952, 32, 9, 3])
        deck = {'walk': grid}
        self.assertEqual(map_paths.walk_levels(deck, 900, 1980), [60.0, 450.0])    # the plank first, then the roof
        self.assertEqual(map_paths.walk_levels(deck, 1100, 1980), [60.0])
        self.assertEqual(map_paths.walk_levels(deck, 1100, 2030), [60.0, 150.0])   # the plank's edge and the rail
        self.assertEqual(map_paths.walk_levels(deck, 1100, 2100), [])
        turned = game_map.walk_grid({'position': [0.0, 0.0, 0.0], 'rotation_radians': [0.0, 0.0, 1.5707963267948966]}, s)
        self.assertLess(turned[3], turned[4], 'turned a quarter: its length along y')
        self.assertIsNone(game_map.walk_grid({'position': [0.0, 0.0, 0.0], 'rotation_radians': [0.0, 0.0, 0.0]}, None))
        self.assertEqual(game_map.land_grid(grid, lambda x, y: 5.4), [5] * 27)
        self.assertIsNone(game_map.land_grid(grid, lambda x, y: None))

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
        # an organic container is no plant by that alone (Ahnassi's food barrel); a harvested plant is one by its name
        self.assertFalse(game_map.is_flora({'type': 'CONT', 'model': 'o\\contain_barrel_01.nif', 'organic': True},
                                           'barrel_01_ahnassi_food'))
        self.assertTrue(game_map.is_flora({'type': 'CONT', 'model': 'o\\contain_saltrice_01.nif', 'organic': True},
                                          'flora_saltrice_01'))
        self.assertFalse(game_map.is_flora({'model': 'x\\ex_hlaalu_b_01.nif', 'organic': False}))
        self.assertEqual(game_map.kind_of('ex_vivec_bridge_01', {'type': 'STAT', 'model': 'x\\a.nif'}), 'bridge')
        self.assertEqual(game_map.kind_of('ex_hlaalu_b_01', {'type': 'STAT', 'model': 'x\\a.nif'}), 'building')
        self.assertEqual(game_map.kind_of('anything', {'type': 'DOOR', 'model': 'x\\a.nif'}), 'door')
        for ident in ('ex_common_plat_end', 'ex_common_plat_cent', 'ex_t_platform_02'):     # a bridge's planks
            self.assertEqual(game_map.kind_of(ident, {'type': 'STAT', 'model': 'x\\%s.nif' % ident}), 'bridge', ident)
        for ident in ('misc_de_plate_01', 'ex_t_plateau'):
            self.assertNotEqual(game_map.kind_of(ident, {'type': 'STAT', 'model': 'x\\%s.nif' % ident}), 'bridge', ident)
        self.assertEqual(game_map.kind_of('ex_de_railing_02', {'type': 'STAT', 'model': 'x\\a.nif'}), 'wall')

    def test_the_kinds_by_record_and_model(self):
        """THE KINDS: the record id and the model's name decide (KIND_RULES), never the model's folder: the game keeps
        its rocks, Solstheim's ice and snow, signposts, logs and furniture under meshes/f/ beside its plants, and
        the map drew every one of them as a plant (Red Mountain's rocks among its trees, the West Gash rock on the
        way into Balmora unseen by the crossing check)."""
        stat = lambda model: {'type': 'STAT', 'model': model, 'organic': False}
        cases = {
            'rock': [('terrain_rock_rm_17', 'f\\Terrain_rock_RM_17.NIF'), ('terrain_rock_wg_02', 'f\\Terrain_rock_WG_02.NIF'),
                     ('terrain_rocks_wg_01', 'f\\Terrain_rocks_WG_01.NIF'), ('terrain_rock_ai_01', 'f\\terrain_rock_AI_01.NIF'),
                     ('terrain_rock_ac_01', 'f\\terrain_rock_AC_01.nif'), ('terrain_rock_bc_01', 'f\\terrain_rock_BC_01.nif'),
                     ('terrain_rock_gl_01', 'f\\terrain_rock_GL_01.nif'), ('terrain_rock_bm_01', 'f\\terrain_rock_BM_01.nif'),
                     ('terrain_bm_ice_01', 'f\\terrain_bm_ice_01.nif'), ('terrain_bm_snow_01', 'f\\terrain_bm_snow_01.nif'),
                     ('terrain_cairn_al_01', 'f\\terrain_cairn_al_01.nif'), ('terrain_boulder_01', 'f\\terrain_boulder_01.nif'),
                     ('in_dae_rubble_01a', 'f\\furn_dae_rubble_01a.nif'), ('ex_t_menhir_l_01', 'x\\Ex_T_menhir_L_01.NIF'),
                     ('ex_ai_boulder07', 'x\\ex_boulder_07.nif'), ('act_bm_stone_erlendr', 'f\\terrain_rock_BM_09.nif'),
                     ('terrain_rock_ma_550', 'x\\terrain_rock_ma_550.nif'), ('ex_snow_drift', 'x\\ex_snow_pile.nif'),
                     ('bm_ic_sno_mound_01', 'i\\bm_ic_sno_mound_01.nif'),
                     ('act_terrain_lava_ventlg', 'x\\terrain_lava_ventlg.nif')],
            'ground': [('terrain_bm_icelayer_01', 'f\\terrain_bm_icelayer_01.nif'),
                       ('terrain_bm_icechunk_01', 'f\\terrain_bm_icechunk_01.nif'),
                       ('terrain_bc_scum_01', 'f\\terrain_bc_scum_01.nif'), ('furn_de_rug_big_04', 'f\\furn_rug_big_04.nif'),
                       ('furn_rug_redwolf', 'f\\furn_redwolf_rug.nif'), ('furn_mist256', 'f\\furn_mist.nif'),
                       ('ex_barnacles_02', 'x\\ex_barnacles_02.nif')],
            'flora': [('flora_kelp_01', 'f\\flora_kelp_01.nif'), ('flora_ashtree_04', 'f\\flora_ashtree_04.nif'),
                      ('colony flora_tree_bm_snow_01_f3', 'f\\flora_tree_bm_snow_01.nif'),
                      ('kollop_01_pearl', 'f\\furn_shell00.nif'), ('tramaroot_01', 'f\\contain_tramaroot_01.nif'),
                      ('contain_trama_shrub_01', 'f\\contain_trama_shrub_01.nif'),
                      ('contain_bm_hollowstump', 'f\\flora_bm_snowstump_01.nif'), ('act_bm_tree_01', 'f\\act_bm_tree_01.nif'),
                      ('in_cave_plant00', 'o\\in_cave_plant00.nif'), ('furn_log_01', 'f\\furn_log_01.nif')],
            'bridge': [('terrain_natural_bridge_01', 'f\\terrain_natural_bridge_01.nif'), ('ex_common_plat_end', 'x\\ex_common_plat_end.nif'),
                       ('ex_ropebridge_stake_01', 'x\\ex_ropebridge_stake_01.nif')],
            'building': [('ex_hlaalu_b_01', 'x\\ex_hlaalu_b_01.nif'), ('bm_ex_cave_mouth', 'x\\bm_ex_cave_mouth.nif'),
                         ('ex_t_root_03', 'x\\ex_t_root_03.nif'), ('ex_dwrv_steamstack00', 'x\\ex_dwrv_steamstack00.nif')],
            'other': [('active_sign_ald-ruhn_01', 'f\\active_signpost_ald-ruhn_01.nif'),
                      ('furn_de_pathspear_01', 'f\\furn_pathspear_01.nif'),
                      ('furn_bone_01', 'f\\furn_bone_01.nif'), ('furn_imp_flag_01', 'f\\furn_imp_flag_01.nif'),
                      ('act_bm_earth_parts', 'f\\act_bm_earth_parts.nif'), ('ex_ashl_banner', 'f\\ex_ashl_banner.nif'),
                      ('furn_banner_tavern_southwall', 'f\\furn_banner_tavern_01.nif'),
                      ('ex_h_pcfort_bench_01', 'f\\furn_de_ex_bench_01.nif'),
                      ('volcano_steam', 'x\\ex_volcano_steam.nif'), ('ex_gg_particles_01', 'x\\ex_gg_particles_01.nif'),
                      ('ex_balmora_roadmarker_01', 'x\\ex_gnisis_roadmarker_01.nif'),
                      ('sound_boat_creak00', 'editormarker.nif'), ('ex_v_ban_vivec_01', 'x\\ex_v_ban_vivec_01.nif'),
                      ('ex_vivec_waterfall_01', 'x\\ex_vivec_waterfall_01.nif'), ('ex_rope_short', 'x\\ex_rope_short.nif')]}
        for kind, pairs in cases.items():
            for ident, model in pairs:
                self.assertEqual(game_map.kind_of(ident, stat(model)), kind, ident)
                self.assertEqual(game_map.is_flora(stat(model), ident), kind == 'flora', ident)
        # the model's name alone decides as well (a record id that says nothing), its folder never does
        self.assertEqual(game_map.kind_of('act_bm_snowdoor2', stat('f\\terrain_rock_BM_12.nif')), 'rock')
        self.assertEqual(game_map.kind_of('thing_01', stat('f\\thing_01.nif')), 'other')
        self.assertEqual(game_map.model_name('meshes\\f\\Terrain_rock_WG_02.NIF'), 'terrain_rock_wg_02')
        # every rule names a kind the map draws (or the plants' layer), and says what it names
        for kind, pattern, what in game_map.KIND_RULES:
            self.assertIn(kind, game_map.KINDS + ('flora',), pattern)
            self.assertTrue(what)
        self.assertIn('ground', game_map.KINDS)
        self.assertIn('tools/collision_source.py', game_map.CODE)
        self.assertGreaterEqual(game_map.TOOL_VERSION, 7)
        self.assertIn('THE KINDS', game_map.__doc__)
        self.assertIn('THE COLLISION', game_map.__doc__)

    def test_the_collision_field(self):
        """collision_field: 0 for a model with no collision, its collision outline as placed when that reaches past
        the drawn one's box by more than COLLISION_SLACK, else None (also for a collision not read)."""
        ref = {'position': [1000.0, 2000.0, 0.0], 'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0}
        drawn = [800, 1800, 1200, 2200]
        none = {'source': 'none', 'reason': 'NC', 'outline': None, 'zmin': None, 'zmax': None, 'points': None}
        post = {'source': 'rcn', 'reason': 'rcn', 'outline': [[-50, -50], [50, -50], [50, 50], [-50, 50]],
                'zmin': 0.0, 'zmax': 100.0, 'points': None}
        near = dict(post, outline=[[-190, -190], [190, -190], [190, 190], [-190, 190]])
        self.assertEqual(game_map.collision_field(ref, none, drawn), 0)
        self.assertEqual(sorted(zip(*[iter(game_map.collision_field(ref, post, drawn))] * 2)),
                         [(950, 1950), (950, 2050), (1050, 1950), (1050, 2050)])
        self.assertIsNone(game_map.collision_field(ref, near, drawn))     # within 16 units on every side
        self.assertIsNone(game_map.collision_field(ref, dict(post, source='visual', outline=None), drawn))
        self.assertIsNone(game_map.collision_field(ref, dict(none, source='unread'), drawn))
        self.assertIsNone(game_map.collision_field(ref, None, drawn))
        # a diamond inside a square: the same box, another shape (its corners 200 outside the diamond); with the drawn
        # outline given the shapes are compared, and the near square still is the drawn one
        square = [[800, 1800], [1200, 1800], [1200, 2200], [800, 2200]]
        diamond = dict(post, outline=[[0, -200], [200, 0], [0, 200], [-200, 0]])
        self.assertIsNone(game_map.collision_field(ref, diamond, drawn), 'by its box alone')
        self.assertEqual(sorted(zip(*[iter(game_map.collision_field(ref, diamond, drawn, square))] * 2)),
                         [(800, 2000), (1000, 1800), (1000, 2200), (1200, 2000)])
        self.assertIsNone(game_map.collision_field(ref, near, drawn, square))

    def test_a_deck_is_walked_on_its_collision(self):
        """collision_shape with the drawn faces: the walking surface (walk_samples) of the collision triangles the game
        stands the player on, not of the drawn planks; the drawn ones when the collision is the drawn faces; none for a
        model with no collision. A deck's planks drawn at 100 over its collision box at 60: the walk is at 60."""
        from unittest import mock
        import collision_source
        import mwad.scene
        square = lambda z: [[-64.0, -64.0, z], [64.0, -64.0, z], [64.0, 64.0, z], [-64.0, 64.0, z]]   # noqa: E731
        up = [(0, 1, 2), (0, 2, 3)]                                   # counter-clockwise seen from above
        np = game_map.np
        drawn, box = np.array(square(100.0)), (square(60.0), up)

        def shape(source, faces=up):
            result = None if source != 'rcn' else ('packet',)
            with mock.patch.object(collision_source, 'model_collision', return_value=(source, result, source)), \
                    mock.patch.object(mwad.scene, 'unpack_geometry', return_value=box):
                return game_map.collision_shape(b'nif', None, drawn, faces=faces)

        heights = lambda s: sorted({round(float(z)) for z in s[:, 2]})                         # noqa: E731
        rcn, visual, none = shape('rcn'), shape('visual'), shape('none')
        self.assertEqual(heights(rcn['walk']), [60], 'its collision, where the game stands the player')
        self.assertEqual((rcn['zmin'], rcn['zmax']), (60.0, 60.0))
        self.assertEqual(heights(visual['walk']), [100], 'the collision is the drawn faces')
        self.assertIsNone(none['walk'], 'no collision: nothing to stand on')
        self.assertNotIn('walk', shape('rcn', faces=None), 'not a deck: no walking surface asked')
        self.assertGreaterEqual(game_map.TOOL_VERSION, 8)

    def test_a_rock_above_the_land(self):
        """exposed_outline: a rock's collision points more than a step over the land under them; None when fewer than
        three are (a rock under the land)."""
        ref = {'position': [1000.0, 2000.0, 0.0], 'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0}
        # a pyramid 400 wide at -300, its tip at 300
        points = [[x, y, -300] for x in (-200, 200) for y in (-200, 200)] + [[0, 0, 300], [-50, -50, 100],
                                                                             [50, -50, 100], [50, 50, 100],
                                                                             [-50, 50, 100]]
        poly, top = game_map.exposed_outline(ref, points, lambda x, y: 0.0)
        self.assertEqual((sorted(map(tuple, poly)), top), ([(950, 1950), (950, 2050), (1050, 1950), (1050, 2050)], 300.0))
        self.assertIsNone(game_map.exposed_outline(ref, points, lambda x, y: 280.0))     # only the tip shows
        self.assertEqual(len(game_map.exposed_outline(ref, points, None)[0]), 4)          # no land: all of it
        self.assertEqual(len(game_map.exposed_outline(ref, points, lambda x, y: None)[0]), 4)

    def test_a_hidden_marker_is_left_out(self):
        """A hidden marker (a DivineMarker: no model in the game, OpenMW's isHiddenMarker) is never drawn nor in the
        way, though its model has drawn triangles; a barnacle patch beside it is ground, and a placed thing no rule
        names is other."""
        square = [[-200, -200], [200, -200], [200, 200], [-200, 200]]
        outlines = {'marker_divine.nif': (square, -114.0, 112.0, None),
                    'x\\ex_barnacles_02.nif': (square, -5.0, 5.0, None),
                    'f\\furn_de_signpost_02.nif': (square, 0.0, 200.0, None)}
        place = lambda n, ident, x: {'number': n, 'id': ident, 'position': [x, 100.0, 0.0],
                                     'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0}
        world = {'cells': {(0, 0): {'refs': [place(1, 'DivineMarker', 1000.0), place(2, 'ex_barnacles_02', 2000.0),
                                             place(3, 'furn_de_signpost_02', 3000.0)]}},
                 'objects': {'divinemarker': {'type': 'STAT', 'organic': False, 'model': 'marker_divine.nif'},
                             'ex_barnacles_02': {'type': 'STAT', 'organic': False, 'model': 'x\\ex_barnacles_02.nif'},
                             'furn_de_signpost_02': {'type': 'STAT', 'organic': False,
                                                     'model': 'f\\furn_de_signpost_02.nif'}}}
        rows, flora, counts = game_map.object_layers(world, outlines)
        self.assertEqual([(r[6], r[0]) for r in rows], [(2, 'ground'), (3, 'other')])
        self.assertEqual((flora, counts['hidden_marker']), ([], 1))
        self.assertIn('src/mwad/markers.py', game_map.CODE)

    def test_the_map_is_not_in_the_repository(self):
        # game-derived files never ship: the public file list holds the tools, never a map folder's files
        listed = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        self.assertIn('tools/game_map.py', listed)
        for name in listed:
            self.assertFalse(name.endswith(('.f32', '.u16')) or '/maps/' in name and name.endswith('.webp'), name)


def box_mesh(x0, y0, z0, x1, y1, z1):
    """A closed box's points and triangles, each face counter-clockwise seen from outside."""
    v = [[x, y, z] for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return v, [(4, 5, 6), (4, 6, 7), (0, 2, 1), (0, 3, 2), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7),
               (2, 7, 6), (3, 0, 4), (3, 4, 7)]


def pyramid_mesh(half, z0, z1):
    """A closed pyramid: a square base HALF units out each way at Z0, its tip at Z1 over the middle."""
    return ([[-half, -half, z0], [half, -half, z0], [half, half, z0], [-half, half, z0], [0, 0, z1]],
            [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (0, 2, 1), (0, 3, 2)])


def joined(*parts):
    """Several closed parts (box_mesh, pyramid_mesh) as one model's points and triangles."""
    v, f = [], []
    for pv, pf in parts:
        f += [tuple(i + len(v) for i in t) for t in pf]
        v += pv
    return v, f


def rock_model(mesh, triangles=True):
    """A rock model's entry of object_layers' OUTLINES (its collision the drawn triangles, as collision_shape gives
    it) from MESH (points, triangles); without TRIANGLES, its collision points only, as a map made before
    TOOL_VERSION 9 kept them."""
    np = game_map.np
    v = np.array(mesh[0], dtype=np.float64)
    zmin, zmax = float(v[:, 2].min()), float(v[:, 2].max())
    collision = {'source': 'visual', 'reason': 'drawn triangles', 'outline': None, 'zmin': zmin, 'zmax': zmax,
                 'points': game_map.collision_points(v)}
    if triangles:
        collision['triangles'] = game_map.collision_triangles(v, mesh[1])
    return game_map.hull(np.round(v[:, :2]).astype(np.int64).tolist()), zmin, zmax, None, None, collision


class SeaRocks(unittest.TestCase):
    """A rock standing in the water is drawn and checked by its part at the water line (sea_band): from a swimmer's
    depth under the surface (map_paths.SWIM_DEPTH) to the top of his box; its base down to the seabed goes to the
    seabed layer, drawn only; a rock on the land is read as before."""

    def layers(self, meshes, places, land, water=None):
        """(rows, seabed, counts, crossing) for rocks of MESHES {record: (points, triangles)} placed at PLACES
        [(number, record, x, y, z)] over LAND(x, y) with each cell's WATER {(cx, cy): level}; CROSSING(points) the
        crossing check's [(ref, why, inside)] on the rows."""
        cells = {}
        for n, ident, x, y, z in places:
            cells.setdefault((math.floor(x / game_map.CELL), math.floor(y / game_map.CELL)), {'refs': []})['refs'].append(
                {'number': n, 'id': ident, 'position': [float(x), float(y), float(z)],
                 'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0})
        for key, level in (water or {}).items():
            cells.setdefault(key, {'refs': []})['water'] = level
        world = {'cells': cells, 'objects': {k: {'type': 'STAT', 'organic': False, 'model': 'f\\%s.nif' % k, 'name': ''}
                                             for k in meshes}}
        outlines = {'f\\%s.nif' % k: rock_model(m) for k, m in meshes.items()}
        seabed = []
        rows, _, counts = game_map.object_layers(world, outlines, land, None, seabed)
        objects = map_paths.object_rows({'format': map_paths.OBJECTS_FORMAT, 'objects': rows})
        return rows, seabed, counts, lambda points: [(h['ref'], h['why'], h['inside'])
                                                     for h in map_paths.crossings(points, objects)]

    @staticmethod
    def box(row):
        xs, ys = row[5][::2], row[5][1::2]
        return [min(xs), min(ys), max(xs), max(ys)]

    def test_the_swimming_depth_is_an_estimate_from_the_engines_rule(self):
        """The map takes a swimmer at the surface to float with the middle of his box at the water line (SWIM_DEPTH
        66.5, half his height): an estimate. The engine's lines say when the player swims (the middle of his box in the
        water, engine/aga/src/sv_phys.c SV_CheckWater) and that a swimmer has no gravity (aw_walk.c AW_WalkPlayer);
        they do not fix how deep he floats, which is not measured here."""
        self.assertEqual((map_paths.SWIM_DEPTH, map_paths.WALKER_HEIGHT), (66.5, 133.0))
        phys = (ROOT / 'engine' / 'aga' / 'src' / 'sv_phys.c').read_text(encoding='utf-8', errors='replace')
        walk = (ROOT / 'engine' / 'aga' / 'src' / 'aw_walk.c').read_text(encoding='utf-8', errors='replace')
        self.assertIn('point[2] = ent->v.origin[2] + (ent->v.mins[2] + ent->v.maxs[2])*0.5;', phys)
        self.assertIn('return ent->v.waterlevel > 1;', phys)
        self.assertIn('swimming=SV_CheckWater(p);', walk)
        self.assertIn('if(!air && !swimming && !waterjump) {', walk)          # gravity only when not swimming
        self.assertGreaterEqual(game_map.TOOL_VERSION, 9)

    def test_a_sea_stack_is_cut_at_the_water_line(self):
        """A pyramid 400 wide at -200, its tip at 200, on a seabed at -500: at the water line it is about 233 wide
        (116.25 each way at the swimmer's lowest reach plus a step, -32.5; its squares, each held where a face passes
        through it, 880 to 1120 by 1872 to 2128), so a swim leg 150 off its middle passes it and one through it does
        not; its outline before was its base (exposed_outline: every point over the seabed). A stack 800 wide at -2000
        tapering to 200 is cut the same way: a swim leg 100 off its narrow top passes."""
        land = lambda x, y: -500.0                                                          # noqa: E731
        meshes = {'terrain_rock_t_stack': pyramid_mesh(200, -200, 200),
                  'terrain_rock_t_spire': pyramid_mesh(400, -2000, 200)}
        rows, seabed, counts, crossing = self.layers(meshes, [(1, 'terrain_rock_t_stack', 1000, 2000, 0),
                                                              (2, 'terrain_rock_t_spire', 10000, 2000, 0)],
                                                     lambda x, y: -500.0 if x < 5000 else -2100.0)
        self.assertEqual((counts['rock_sea'], counts.get('rock_under_water', 0), counts['seabed']), (2, 0, 2))
        stack, spire = rows
        self.assertEqual(self.box(stack), [880, 1872, 1120, 2128], 'its squares at the water line')
        self.assertEqual(self.box(spire), [9952, 1952, 10048, 2048])
        self.assertEqual(stack[14][:5], [784, 1792, 16, 27, 26],
                         'the grid (its base\'s west side on the line at 800: a square past it, as past its east side)')
        self.assertEqual({stack[14][k] for k in range(8, len(stack[14]), 4)}, {0.0}, 'each run\'s water: the sea')
        self.assertEqual((stack[4], spire[4]), (200, 200), 'its own top')
        ref = {'position': [1000.0, 2000.0, 0.0], 'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0}
        old = game_map.exposed_outline(ref, meshes['terrain_rock_t_stack'][0], land)[0]
        self.assertEqual(sorted(map(tuple, old)), [(800, 1800), (800, 2200), (1200, 1800), (1200, 2200)],
                         'the rule before: its base on the seabed')
        self.assertEqual([r[0] for r in seabed], ['seabed', 'seabed'])
        self.assertEqual((seabed[0][4], seabed[0][5], seabed[0][6], seabed[0][7]),
                         (200, [v for p in old for v in p], 1, -200), 'the base kept for the seabed layer only')
        self.assertEqual(crossing([[600, 2150, 0], [1400, 2150, 0]]), [], 'swum 150 off its middle: past it')
        self.assertEqual(crossing([[600, 2000, 0], [1400, 2000, 0]]), [(1, 'runs into', 240)])
        self.assertEqual(crossing([[600, 2110, 0], [1400, 2110, 0]]), [(1, 'runs into', 240)])
        self.assertEqual(crossing([[9500, 2100, 0], [10500, 2100, 0]]), [], 'swum 100 off the narrow top: past it')
        self.assertEqual(crossing([[9500, 2000, 0], [10500, 2000, 0]]), [(2, 'runs into', 96)])

    def test_a_rock_under_the_water_is_not_in_the_way(self):
        """A rock wholly deeper than a swimmer reaches (its top at -100) is left out of the objects, counted
        rock_under_water as a buried rock is counted rock_buried, and drawn only in the seabed layer."""
        rows, seabed, counts, crossing = self.layers({'terrain_rock_t_reef': box_mesh(-200, -200, -300, 200, 200, -100)},
                                                     [(1, 'terrain_rock_t_reef', 1000, 2000, 0)], lambda x, y: -500.0)
        self.assertEqual((rows, counts['rock_under_water'], counts.get('rock_buried', 0)), ([], 1, 0))
        self.assertEqual([(r[0], r[4], r[6]) for r in seabed], [('seabed', -100, 1)])
        self.assertEqual(crossing([[600, 2000, 0], [1400, 2000, 0]]), [])

    def test_a_tip_at_the_surface_is_in_the_way(self):
        """A rock whose tip breaks the surface (20 over it, 25 wide at the swimmer's reach) is kept however small, and
        a swim leg through it is in the way: the swimmer floats 66.5 deep and steps up 34 at most. Before, its top was
        within a step of the leg and it was passed."""
        rows, seabed, counts, crossing = self.layers({'terrain_rock_t_tip': pyramid_mesh(100, -400, 20)},
                                                     [(1, 'terrain_rock_t_tip', 1000, 2000, 0)], lambda x, y: -500.0)
        self.assertEqual(len(rows), 1)
        x0, y0, x1, y1 = self.box(rows[0])
        self.assertEqual([x0, y0, x1, y1], [976, 1984, 1024, 2016], 'the squares 12.5 each way of its middle reach')
        self.assertLess((x1 - x0) * (y1 - y0), game_map.MIN_AREA, 'smaller than an object the map keeps on the land')
        self.assertEqual(crossing([[600, 1995, 0], [1400, 1995, 0]]), [(1, 'runs into', 48)])
        self.assertEqual(crossing([[600, 2000, 0], [1400, 2000, 0]]), [(1, 'runs into', 48)],
                         'a leg on the line between two rows of squares: counted once')

    def test_a_rock_on_the_land_is_as_before(self):
        """A rock with no point over water (the land at the water's level counts as dry) keeps today's row exactly:
        its part more than a step over the land, no squares; nothing in the seabed layer."""
        world = {'cells': {(0, 0): {'refs': [{'number': 1, 'id': 'terrain_rock_t_land', 'position': [1000.0, 2000.0, 0.0],
                                              'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0}]}},
                 'objects': {'terrain_rock_t_land': {'type': 'STAT', 'organic': False,
                                                     'model': 'f\\terrain_rock_t_land.nif', 'name': ''}}}
        mesh = box_mesh(-200, -200, -100, 200, 200, 300)
        outlines = {'f\\terrain_rock_t_land.nif': rock_model(mesh, triangles=False)}
        today = ['rock', 'terrain_rock_t_land', 0, 0, 300, [800, 1800, 1200, 1800, 1200, 2200, 800, 2200], 1, -100, None]
        for level in (0.0, 100.0):
            rows, _, counts = game_map.object_layers(world, outlines, lambda x, y: level)
            self.assertEqual(rows, [today], level)
            self.assertEqual(rows[0][5], [v for p in game_map.exposed_outline(world['cells'][(0, 0)]['refs'][0],
                                                                                mesh[0], lambda x, y: level)[0]
                                          for v in p])

    def test_a_rock_on_the_land_with_its_triangles_is_as_before(self):
        """The same rock with its collision triangles read (TOOL_VERSION 9): the same row, nothing in the seabed
        layer, no squares."""
        rows, seabed, counts, _ = self.layers({'terrain_rock_t_land': box_mesh(-200, -200, -100, 200, 200, 300)},
                                              [(1, 'terrain_rock_t_land', 1000, 2000, 0)], lambda x, y: 0.0)
        self.assertEqual((rows, seabed, counts.get('rock_sea', 0)),
                         ([['rock', 'terrain_rock_t_land', 0, 0, 300, [800, 1800, 1200, 1800, 1200, 2200, 800, 2200], 1,
                            -100, None]], [], 0))

    def test_a_lake_rock_is_cut_at_its_cells_water(self):
        """The water level is the cell's own (CELL WHGT, world 'cells' 'water'): a pyramid on the land at 0, its tip at
        400, stands in a lake at 150 and is cut there (141.25 each way at 117.5, its squares 848 to 1152); the same rock
        in a cell with no water of its own (the sea at 0) stands on dry land, its part above the land only its tip:
        buried, as before."""
        mesh = {'terrain_rock_t_lake': pyramid_mesh(200, 0, 400)}
        rows, seabed, counts, crossing = self.layers(mesh, [(1, 'terrain_rock_t_lake', 1000, 2000, 0),
                                                            (2, 'terrain_rock_t_lake', 9192, 2000, 0)],
                                                     lambda x, y: 0.0, water={(0, 0): 150.0})
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0][6], self.box(rows[0]), {rows[0][14][k] for k in range(8, len(rows[0][14]), 4)}),
                         (1, [848, 1856, 1152, 2144], {150.0}))
        self.assertEqual((counts['rock_sea'], counts['rock_buried']), (1, 1))
        self.assertEqual(crossing([[600, 2000, 150], [1400, 2000, 150]]), [(1, 'runs into', 304)])
        self.assertEqual(crossing([[600, 2000, 0], [1400, 2000, 0]]), [(1, 'runs into', 304)],
                         'a leg off the water level: its top and bottom against the squares, as any object')
        self.assertEqual(game_map.CellWater({'cells': {(0, 0): {'water': 150.0}}})(9192, 0), game_map.SEA_LEVEL)

    def test_an_inlet_an_arch_and_two_lobes_stay_open(self):
        """Its squares keep a rock's gaps: a leg into a U-shaped rock's inlet that stops short of its back is not in
        the way (its convex outline holds the inlet); a leg under an arch whose lintel is over the swimmer's head
        passes; a leg between two lobes passes, and one across both is one crossing with the length inside both
        added up (a leg 10 units into each of two thin lobes: 20, more than INSIDE_MIN, though each alone is not). A
        square is held where a face passes through it, so a part's squares reach the next line of the grid past its
        side (the U's back, its side on the line at 2000, holds the row above it too: 116 to its back, not 100)."""
        meshes = {'terrain_rock_t_u': joined(box_mesh(-300, 0, -300, -100, 600, 200), box_mesh(100, 0, -300, 300, 600, 200),
                                             box_mesh(-300, -200, -300, 300, 0, 200)),
                  'terrain_rock_t_arch': joined(box_mesh(-300, -50, -300, -200, 50, 400),
                                                box_mesh(200, -50, -300, 300, 50, 400),
                                                box_mesh(-300, -50, 100, 300, 50, 400)),
                  'terrain_rock_t_lobes': joined(box_mesh(-400, -100, -300, -200, 100, 200),
                                                 box_mesh(200, -100, -300, 400, 100, 200)),
                  'terrain_rock_t_thin': joined(box_mesh(-100, -100, -300, -84, 100, 200),
                                                box_mesh(84, -100, -300, 100, 100, 200))}
        rows, _, counts, crossing = self.layers(meshes, [(1, 'terrain_rock_t_u', 1000, 2000, 0),
                                                         (2, 'terrain_rock_t_arch', 10000, 2000, 0),
                                                         (3, 'terrain_rock_t_lobes', 20004, 2000, 0),
                                                         (4, 'terrain_rock_t_thin', 30000, 2000, 0)],
                                                lambda x, y: -500.0)
        self.assertEqual(counts['rock_sea'], 4)
        self.assertEqual(crossing([[1000, 3000, 0], [1000, 2100, 0]]), [], 'into the inlet')
        self.assertEqual(crossing([[1000, 3000, 0], [1000, 1900, 0]]), [(1, 'runs into', 116)], 'to its back')
        self.assertEqual(crossing([[10000, 1500, 0], [10000, 2500, 0]]), [], 'under the arch')
        # the pillars' squares 9696 to 9808 and 10192 to 10304
        self.assertEqual(crossing([[9500, 2000, 0], [10500, 2000, 0]]), [(2, 'runs into', 224)],
                         'across its two pillars, not under its lintel')
        self.assertEqual(crossing([[20004, 1000, 0], [20004, 3000, 0]]), [], 'between the lobes')
        # the lobes' squares 19600 to 19808 and 20192 to 20416
        self.assertEqual(crossing([[19000, 2000, 0], [21000, 2000, 0]]), [(3, 'runs into', 432)], 'across both')
        # the thin lobes' squares 29888 to 29920 and 30080 to 30112: 10 units in each, 20 in both
        self.assertEqual(crossing([[29000, 2000, 0], [31000, 2000, 0]]), [(4, 'runs into', 64)], 'two thin lobes')
        self.assertEqual(crossing([[29910, 2000, 0], [30090, 2000, 0]]), [(4, 'runs into', 20)], 'in both, added up')
        self.assertEqual(crossing([[29800, 2000, 0], [29898, 2000, 0]]), [], '10 units in one alone')

    def test_one_thin_lobe_alone(self):
        """A fin 12 wide, inside one column of squares: drawn as that column, and a leg across it squarely is in the
        way (16 units: from INSIDE_MIN on, map_paths.BAND_SLACK, not past it as for an outline); a leg 10 units into it
        is not (under INSIDE_MIN: the tolerance for a leg that only grazes a square)."""
        rows, _, counts, crossing = self.layers({'terrain_rock_t_fin': box_mesh(-6, -100, -300, 6, 100, 200)},
                                                [(1, 'terrain_rock_t_fin', 40008, 2000, 0)], lambda x, y: -500.0)
        self.assertEqual((counts['rock_sea'], self.box(rows[0])[::2]), (1, [40000, 40016]))
        self.assertEqual(crossing([[39900, 2004, 0], [40100, 2004, 0]]), [(1, 'runs into', 16)], 'across it squarely')
        self.assertEqual(crossing([[39900, 2004, 0], [40010, 2004, 0]]), [], '10 units into it')

    def test_a_rock_thinner_than_a_square(self):
        """A box 6 wide (x 0 to 6), 1024 long, from -200 to 100 over a seabed at -500: the line read through its column
        of squares (8.2 units in) misses it, and every face but its upright sides is outside the swimmer's reach.
        Before, no face met a line, and the map stopped (an empty list joined) or the rock counted as under the water;
        now its upright sides hold the squares they pass through, wherever it lies: at x 5 to 11 (the line in it) and 9
        to 15 one column; at x 0 to 6 its west side lies on the line at 0 and holds the column past it too, as a side on
        any line of the grid does (its south end on the line at y 0 the row past it, as each placement's south end on
        a line), so a swim leg across it squarely is in the way for 32 units there and 16 elsewhere. The same box from
        -400 to -100 (wholly deeper than a swimmer reaches) is under the water: in the seabed layer only."""
        thin = box_mesh(-3, -512, -200, 3, 512, 100)
        rows, seabed, counts, crossing = self.layers({'terrain_rock_t_thin': thin,
                                                      'terrain_rock_t_low': box_mesh(-3, -512, -400, 3, 512, -100)},
                                                     [(1, 'terrain_rock_t_thin', 3, 512, 0),
                                                      (2, 'terrain_rock_t_thin', 8, 2512, 0),
                                                      (3, 'terrain_rock_t_thin', 12, 4512, 0),
                                                      (4, 'terrain_rock_t_low', 3, 6512, 0)], lambda x, y: -500.0)
        self.assertEqual((counts['rock_sea'], counts['rock_under_water']), (3, 1))
        self.assertEqual([(r[6], self.box(r)) for r in rows],
                         [(1, [-16, -16, 16, 1040]), (2, [0, 1984, 16, 3040]), (3, [0, 3984, 16, 5040])])
        self.assertEqual([(r[6], r[0]) for r in seabed], [(1, 'seabed'), (2, 'seabed'), (3, 'seabed'), (4, 'seabed')])
        for ref, y, units in ((1, 500, 32), (2, 2500, 16), (3, 4500, 16)):
            self.assertEqual(crossing([[-100, y, 0], [100, y, 0]]), [(ref, 'runs into', units)], ref)
        # the same at the grid's west edge and its east edge: a side on the line holds the square past it both ways
        rows, _, _, crossing = self.layers({'terrain_rock_t_thin': thin}, [(1, 'terrain_rock_t_thin', 3, 512, 0),
                                                                           (2, 'terrain_rock_t_thin', 13, 2512, 0)],
                                           lambda x, y: -500.0)
        self.assertEqual([self.box(r)[::2] for r in rows], [[-16, 16], [0, 32]], 'x 0 to 6 and 10 to 16')
        self.assertEqual([crossing([[-100, y, 0], [100, y, 0]]) for y in (500, 2500)],
                         [[(1, 'runs into', 32)], [(2, 'runs into', 32)]])
        self.assertEqual(crossing([[-100, 6500, 0], [100, 6500, 0]]), [], 'the box under the water')
        ref = {'position': [3.0, 512.0, 0.0], 'rotation_radians': [0.0, 0.0, 0.0], 'scale': 1.0}
        tri = game_map.collision_triangles(game_map.np.array(thin[0], dtype=float), thin[1])
        self.assertIsNotNone(game_map.sea_band(ref, tri, lambda x, y: -500.0, 0.0))
        self.assertEqual(game_map.faces_in_band(game_map.np.zeros((0, 3, 3)), 0, 0, 16, 2, 2,
                                                game_map.np.zeros(4), game_map.np.ones(4)).tolist(), [False] * 4)

    def test_a_rock_across_two_cells_of_different_water(self):
        """A box 128 by 256, from -200 to 170, across the line between the cells 0,0 (water 0) and 1,0 (water 150) over
        a seabed at -500, its reference in the first: each square is read for its own cell's water and each run of
        squares carries it (a run ends at the line between the cells). A swim at the second cell's surface (150) runs
        into it both ways: its top (170) is more than a step over the swimmer's feet there (83.5). Before, the whole
        rock carried its reference's water (0), the leg was not at that surface, and its top within a step of the leg
        passed it."""
        rows, _, counts, crossing = self.layers({'terrain_rock_t_box': box_mesh(-64, -128, -200, 64, 128, 170)},
                                                [(1, 'terrain_rock_t_box', 8180, 1024, 0)], lambda x, y: -500.0,
                                                water={(0, 0): 0.0, (1, 0): 150.0})
        band = map_paths.band_field(rows[0][14])
        self.assertEqual(sorted({(band['x0'] + r[1] * 16 >= 8192, r[3]) for r in band['runs']}),
                         [(False, 0.0), (True, 150.0)])
        self.assertTrue(all(band['x0'] + (r[1] + r[2]) * 16 <= 8192 or band['x0'] + r[1] * 16 >= 8192
                            for r in band['runs']), 'each run within one cell')
        # its squares 880 to 1168 along y (its south and north sides on the lines at 896 and 1152 hold the rows past
        # them)
        self.assertEqual(crossing([[8216, 800, 150], [8216, 1280, 150]]), [(1, 'runs into', 288)])
        self.assertEqual(crossing([[8216, 1280, 150], [8216, 800, 150]]), [(1, 'runs into', 288)])
        objects = map_paths.object_rows({'format': map_paths.OBJECTS_FORMAT, 'objects': rows})
        one = [dict(objects[0], band=dict(objects[0]['band'], runs=[r[:3] + [0.0] for r in objects[0]['band']['runs']]))]
        self.assertEqual(map_paths.crossings([[8216, 800, 150], [8216, 1280, 150]], one), [],
                         'by its reference\'s water alone: passed')

    def test_the_squares_and_their_row_field(self):
        """map_paths.band_field reads the row's band field (each run with its water) and refuses one that is not;
        band_parts cuts the leg where runs meet, counts a length once and says which waters lie over each piece;
        band_holds says a point lies in a square, on any of its four sides."""
        band = map_paths.band_field([0, 0, 16, 4, 2, 0, 0, 2, 0.0, 0, 1, 3, 0.0, 1, 3, 1, 0.0])
        self.assertEqual(band['runs'], [[0, 0, 2, 0.0], [0, 1, 3, 0.0], [1, 3, 1, 0.0]])
        self.assertEqual(map_paths.band_parts([-16, 8], [80, 8], band), [[1 / 6, 5 / 6, [0.0]]])
        self.assertTrue(map_paths.band_holds(band, 60, 20) and not map_paths.band_holds(band, 20, 20))
        strip = map_paths.band_field([0, 0, 16, 4, 1, 0, 0, 4, 0.0])
        for x, y in ((32, 16), (32, 0), (0, 8), (64, 8), (64, 16), (0, 0)):
            self.assertTrue(map_paths.band_holds(strip, x, y), (x, y))
        for x, y in ((64.5, 8), (32, 16.5), (-0.5, 8)):
            self.assertFalse(map_paths.band_holds(strip, x, y), (x, y))
        cells = map_paths.band_field([0, 0, 16, 4, 1, 0, 0, 2, 0.0, 0, 2, 2, 150.0])
        self.assertEqual(map_paths.band_parts([-16, 8], [80, 8], cells), [[1 / 6, 1 / 2, [0.0]], [1 / 2, 5 / 6, [150.0]]])
        rows = map_paths.band_field([0, 0, 16, 2, 2, 0, 0, 2, 0.0, 1, 0, 2, 150.0])
        self.assertEqual(map_paths.band_parts([-8, 16], [40, 16], rows), [[1 / 6, 5 / 6, [0.0, 150.0]]],
                         'a leg on the line between two rows: once, with both waters')
        for bad in (None, [0, 0, 16, 4, 2], [0, 0, 16, 4, 2, 0, 3, 2, 0.0], [0, 0, 0, 4, 2, 0, 0, 1, 0.0],
                    [0, 0, 16, 4, 2, 2, 0, 1, 0.0], [0, 0, 16, 4, 2, 0, 0, True, 0.0], [0, 0, 16, 4, 2, 0, 0, 1],
                    [0, 0, 16, 4, 2, 0.0, 0, 0, 2]):
            self.assertIsNone(map_paths.band_field(bad), bad)


if __name__ == '__main__':
    unittest.main()
