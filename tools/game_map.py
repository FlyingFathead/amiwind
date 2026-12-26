#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The game's map for the Toolkit's Map page (amiwind-toolkit/map.html), made from your own game files: Vvardenfell and
Solstheim as a topographic map you can zoom into down to a road's edge, with the coordinates the debug HUD shows.

  game_map.py make --data-files "Data Files" --out FOLDER [--masters Morrowind.esm,Tribunal.esm,Bloodmoon.esm]
                   [--cell-px 1024] [--format webp|png] [--jobs N] [--cache DIR]
  game_map.py stage --data-files "Data Files" --out RUN/game-map --cache WORKSPACE/cache/game-map-v1   (the build's)
  game_map.py still --map FOLDER --out STILL.png [--awpoint F.awpoint ...] [--route F.route ...] [--trail trail.json ...]
                    [--around X Y RADIUS] [--size 1200]

MAKE reads the masters (merged by the builder's own rules, mwad.masters: later masters override a cell's land, the
land textures numbered per file) and the archives (Morrowind.bsa, then Tribunal.bsa, then Bloodmoon.bsa, later wins;
loose files in Data Files win over both, as in the game), and writes FOLDER/maps/ID/ and FOLDER/index.json (written
last; an earlier map's folder is kept). What a cell is drawn from, per 16 x 16 ground squares of 512 units each:
  - the ground textures: each square's texture (the LAND's VTEX through the LTEX records; 0 is the default texture)
    read from the archive and drawn once per square, blended into its neighbours over one square as the game's
    blend map is (bilinear between square centres);
  - the vertex colours (VCLR, 65 x 65 per cell) multiplied in;
  - the height (VHGT, 65 x 65 per cell, 128 units apart) as hill shading lit from the north-west;
  - the water: land under the cell's own water height (its CELL WHGT, else 0, the sea) is drawn under water, deeper is
    darker, to the open sea's colour (the colour of the game's own overview, tools/prepare_world_ui.py map_asset).
THE PYRAMID: 256-pixel tiles, from CELL_PX pixels per cell (default 1024: 64 pixels per ground square, 8 units per
pixel; the deepest level is drawn from the textures themselves) halving down to one tile for the whole map. A tile's
place: level z, tile (tx, ty) covers global x from tx * T to (tx + 1) * T and y from ty * T to (ty + 1) * T, T = 256 x
8192 / pixels per cell; its first pixel row is the north edge. Tiles exist only where there is land.
THE LAYERS beside the tiles (the page draws and switches them; none is baked into a tile):
  heights/CX_CY.f32     each land cell's 65 x 65 heights, float32 little-endian, rows south to north (the profile,
                        the height under the pointer, the contour lines);
  heights9.f32          every 8th of them (9 x 9 per cell) for all cells in the index's order (the far zoom);
  squares.u16           each cell's 16 x 16 ground squares' texture numbers, uint16, rows south to north (the road
                        highlight, the texture under the pointer);
  heights17.f32         every 4th of them (17 x 17 per cell), the same way (the Height layer at mid zoom);
  names.json            every exterior cell's name, region and water height;
  places.json           the game's place markers by its own rules (place_markers): the regions' names, the world
                        map's markers of the named exterior cells, the local map's door markers;
  objects.json          the placed objects that shape a way, as outlines on the ground: buildings, walls, bridges,
                        docks, doors and big rocks (each the convex outline of its model's points, as placed: the
                        reference's position, rotation and scale; tools/prepare_scenery.py model_geometry), each row
                        with its reference number, its bottom's and top's height and, for steps and stairs, the axis
                        they are walked along (OBJECT_ROW); the page's crossing check reads them
                        (tools/map_paths.py crossings);
  flora.json            trees, bushes and grass the same way (models under meshes/f/, flora_ models, organic
                        containers), its own layer: off by default on the page so it does not hide the ground;
  pins.json             known places from the master's references (the Seyda Neen census office's doors, Balmora's
                        silt strider, Pelagiad's tavern door, Fort Moonmoth's door) at their exact positions.
THE ROADS: each land texture whose record name or file name says road or cobble is a road (index "textures": road);
the page highlights those squares and lets you pick more from the same list.
THE OVERVIEW: the game's own world map (world/map.awm, tools/prepare_world_ui.py map_asset) covers the box of every
exterior cell record (record_bounds) at most 512 pixels a side, and the engine puts the player on it at
((x - x0) * w / (x1 - x0), (y1 - y) * h / (y1 - y0)) (the engine's world UI, map_player). The index carries that
box and size ("overview"), the page's far zoom is that box, and the page shows the overview pixel under the pointer:
one coordinate system, the global game units, 8192 to a cell, at every zoom.
REUSE: the map is keyed by the SHA-256 of every master and archive read, of every loose file under Data Files'
Textures and Meshes that it looks up (a land texture, a placed object's model: the game reads a loose file before the
archives' copy; a looked-up name with no loose file counts as none, so adding one makes another map), the options
and the code it is made with (CODE: this file and the modules it reads the game through), never by the version or a
build's label; a second run with the same inputs finds the key in FOLDER/index.json and stops (the hashes are kept
with each file's size and time, so an unchanged file is not read again). With --cache the map is made there and
hard-linked into --out.
STAGE is the build's form (tools/build.py "game-map"): the same make, but a builder without the game files gets "no
game data, no map" and any failure is said and written to OUT/game-map-status.json; it never fails the game build.
Nothing it makes is part of the repository or the game's image: it is made on the builder's machine from the
builder's own copy of the game, like every other game-derived input.
STILL draws a map picture around a path, a recorded walk or a run's trail (tools/map_paths.py reads them), with the
page's legend colours, for a failure message; with --objects the placed objects' outlines too, and every leg of a path
that runs into one (map_paths.crossings) in the failed colour with the object's name.
CROSSINGS checks paths against the placed objects (map_paths.crossings) and prints every leg that runs into one.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import datetime
import hashlib
import json
from multiprocessing import get_context
import math
import os
from pathlib import Path
import re
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):      # src first: tools/mwad.py is not the mwad package
    if str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))
# One BLAS thread a process (set before numpy is imported, so the workers start with it): the map's matrix products
# are small, and a pool of workers that each start a thread per core of the machine (not of the process's CPU quota)
# drew a cell 30 times slower and ran out of memory in a 2 GB container (measured 2026-12-26: 7 to 13 s of CPU a cell
# against 0.3 s).
for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')

import numpy as np  # noqa: E402

FORMAT = 'aw-game-map-1'
TOOL_VERSION = 2           # 2: the objects' rows carry the reference, the bottom and a stair's axis
CELL = 8192
TILE = 256
SQUARES = 16
VERTS = 65
VERTEX = 128               # units between two height points
SEA = (34, 66, 84)         # the open sea of the game's overview (tools/prepare_world_ui.py map_asset)
DEFAULT_TEXTURE = '_land_default.dds'
MISSING_RGB = (128, 128, 128)
SEA_LEVEL = 0.0             # the sea's height where an exterior cell names no water height of its own (CELL WHGT)
ROAD = re.compile(r'road|cobble', re.I)
CELL_PX = (256, 512, 1024, 2048)
OBJECT_TYPES = ('STAT', 'DOOR', 'ACTI', 'CONT')
KINDS = ('building', 'wall', 'bridge', 'dock', 'rock', 'door', 'other')
PLATFORM = re.compile(r'(?:^|[_/ ])plat(?:form)?(?:[_.\d ]|$)')   # a walk-on platform: a bridge's or a dock's deck
MIN_AREA = 64 * 64          # an object's outline smaller than this (square units) is left out (a crate, a lamp)
ROCK_AREA = 192 * 192       # a rock smaller than this is left out (the big rocks shape a way)
LIGHT = (-1.0, 1.0, 1.4142135623730951)   # from the north-west, 45 degrees up (normalised where used)
PINS = (
    ('Seyda Neen, Census and Excise Office door', {'cell': 'seyda neen', 'door_to': 'census and excise office'}),
    ('Balmora silt strider', {'cell': 'balmora', 'id': 'siltstrider'}),
    ('Pelagiad, Halfway Tavern door', {'cell': 'pelagiad', 'door_to': 'halfway tavern'}),
    ('Fort Moonmoth door', {'door_to': 'moonmoth legion fort'}),
)


def say(text):
    print('game_map.py: ' + text, flush=True)


# --- inputs and the key --------------------------------------------------------------------------------------------

def input_files(data_files, masters):
    from mwad.archives import archive_names
    from mwad.paths import child_ci
    files = [('master', name, child_ci(data_files, name)) for name in masters]
    files += [('archive', name, child_ci(data_files, name)) for name in archive_names(masters)]
    return files


def file_hashes(files, memo_path, jobs):
    """{path: sha256} of FILES, read again only when a file's size or time changed since MEMO_PATH recorded it."""
    try:
        memo = json.loads(memo_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        memo = {}
    out, todo = {}, []
    for _, _, path in files:
        st = path.stat()
        row = memo.get(str(path))
        if isinstance(row, list) and row[:2] == [st.st_size, st.st_mtime_ns]:
            out[str(path)] = row[2]
        else:
            todo.append(path)

    def digest(path):
        h = hashlib.sha256()
        with path.open('rb') as f:
            for block in iter(lambda: f.read(1 << 22), b''):
                h.update(block)
        return h.hexdigest()
    if todo:
        with ThreadPoolExecutor(max_workers=max(1, min(jobs, len(todo)))) as pool:
            for path, value in zip(todo, pool.map(digest, todo)):
                st = path.stat()
                out[str(path)] = value
                memo[str(path)] = [st.st_size, st.st_mtime_ns, value]
        memo_path.parent.mkdir(parents=True, exist_ok=True)
        part = memo_path.with_name(memo_path.name + '.%d.part' % os.getpid())
        part.write_text(json.dumps(memo, indent=1) + '\n', encoding='utf-8', newline='\n')
        os.replace(part, memo_path)
    return out


# The code the map is made with: this file and every module of the repository it reads the game through. The key holds
# their contents, never the version or the build's label (a VERSION change or a dev, rc or final build reuses the map).
CODE = ('tools/game_map.py', 'tools/map_paths.py', 'tools/player_hull.py', 'tools/npc_geometry.py', 'tools/resample.py',
        'tools/prepare_scenery.py', 'tools/prepare_world_ui.py', 'src/mwad/esm.py', 'src/mwad/audit.py',
        'src/mwad/masters.py', 'src/mwad/archives.py', 'src/mwad/scene.py', 'src/mwad/paths.py',
        'engine/aga/src/quakedef.h')


def code_digest(root=ROOT):
    h = hashlib.sha256()
    for name in CODE:
        p = Path(root) / name
        h.update(name.encode() + b'\0' + (hashlib.sha256(p.read_bytes()).digest() if p.is_file() else b'-'))
    return h.digest()


def cores():
    """The cores this process may use: the machine's, or fewer when its container's CPU quota (cgroup cpu.max) is
    smaller."""
    count = os.cpu_count() or 1
    try:
        quota, period = Path('/sys/fs/cgroup/cpu.max').read_text().split()[:2]
        if quota != 'max':
            count = min(count, max(1, math.ceil(int(quota) / int(period))))
    except (OSError, ValueError):
        pass
    try:
        count = min(count, len(os.sched_getaffinity(0)))
    except (AttributeError, OSError):
        pass
    return count


def map_key(files, hashes, options):
    """The key of the masters, the archives, the options and the code (the loose files are added by full_key)."""
    h = hashlib.sha256((FORMAT + '\0%d\0' % TOOL_VERSION).encode())
    h.update(code_digest())
    h.update(json.dumps(options, sort_keys=True).encode())
    for kind, name, path in files:
        h.update(('%s\0%s\0%s\0' % (kind, name.casefold(), hashes[str(path)])).encode())
    return h.hexdigest()


LOOSE_DIRS = ('textures', 'meshes')


def loose_files(data_files):
    """{asset name (lower case, forward slashes): path} of the loose files under the Data Files' Textures and Meshes
    folders: the game, and the map, read a loose file before the archives' copy of the same name."""
    out = {}
    try:
        tops = [p for p in Path(data_files).iterdir() if p.is_dir() and p.name.lower() in LOOSE_DIRS]
    except OSError:
        return out
    for top in tops:
        for folder, _, names in os.walk(top):
            for n in names:
                p = Path(folder) / n
                out[p.relative_to(data_files).as_posix().lower()] = p
    return out


def texture_candidates(name):
    """The names a land texture is looked up by (npc_geometry.Assets.texture): its .dds first, then its own name."""
    from pathlib import PurePosixPath
    n = name.replace('\\', '/').lower()
    if not n.startswith('textures/'):
        n = 'textures/' + n
    dds = str(PurePosixPath(n).with_suffix('.dds'))
    return [dds] if dds == n else [dds, n]


def model_candidate(model):
    n = model.replace('\\', '/').lower()
    return n if n.startswith('meshes/') else 'meshes/' + n


def asset_names(world, objects=True):
    """Every asset name the map looks up: the land textures' and (OBJECTS) the placed objects' models."""
    names = set(texture_candidates(DEFAULT_TEXTURE))
    for _, file in world['textures'].values():
        if file:
            names.update(texture_candidates(file))
    if objects:
        for c in world['cells'].values():
            for r in c['refs']:
                obj = world['objects'].get(r['id'].casefold())
                if obj and obj['model']:
                    names.add(model_candidate(obj['model']))
    return sorted(names)


def full_key(base, names, loose, memo_path, jobs):
    """BASE (map_key) with the state of every looked-up asset NAME that is a loose file (its SHA-256) or not (none):
    a loose texture or model added, changed or removed makes another map."""
    present = [('loose', n, loose[n]) for n in names if n in loose]
    hashes = file_hashes(present, memo_path, jobs) if present else {}
    h = hashlib.sha256(base.encode())
    for n in names:
        h.update(('%s\0%s\0' % (n, hashes[str(loose[n])] if n in loose else '-')).encode())
    return h.hexdigest(), len(present)


# --- the master ----------------------------------------------------------------------------------------------------

def _z(data):
    return data.split(b'\0', 1)[0].decode('cp1252', 'replace')


def read_master(raw):
    """One pass over the merged master RAW: {'textures': {n: (id, file)}, 'lands': {(x, y): (VHGT, VCLR, VTEX)},
    'cells': {(x, y): {name, region, water, refs}}, 'regions': {id: name}, 'objects': {id: {type, model, organic}}}.
    n is the land texture's number as a VTEX value names it (its LTEX INTV + 1); a VTEX of 0 is the default texture."""
    from mwad.esm import records, subrecords
    textures, lands, cells, regions, objects, settings = {}, {}, {}, {}, {}, {}
    for tag, flags, payload in records(raw):
        if tag == 'GMST':
            s = dict(subrecords(payload))
            if _z(s.get('NAME', b'')) == 'sDefaultCellname' and 'STRV' in s:
                settings['sDefaultCellname'] = _z(s['STRV'])
        elif tag == 'LTEX':
            s = dict(subrecords(payload))
            if 'DELE' in s or len(s.get('INTV', b'')) != 4:
                continue
            textures[struct.unpack('<I', s['INTV'])[0] + 1] = (_z(s.get('NAME', b'')), _z(s.get('DATA', b'')))
        elif tag == 'LAND':
            s = dict(subrecords(payload))
            if 'DELE' in s or len(s.get('INTV', b'')) != 8 or len(s.get('VHGT', b'')) != 4232:
                continue
            vclr = s.get('VCLR') if len(s.get('VCLR', b'')) == VERTS * VERTS * 3 else None
            vtex = s.get('VTEX') if len(s.get('VTEX', b'')) == 512 else None
            lands[struct.unpack('<ii', s['INTV'])] = (s['VHGT'], vclr, vtex)
        elif tag == 'CELL':
            cell = _cell(payload, subrecords)
            if cell is not None:
                cells[cell['grid']] = cell
        elif tag == 'REGN':
            s = dict(subrecords(payload))
            if 'NAME' in s and 'DELE' not in s:
                regions[_z(s['NAME']).casefold()] = _z(s.get('FNAM', s['NAME']))
        elif tag in OBJECT_TYPES:
            s = dict(subrecords(payload))
            if 'NAME' not in s or 'DELE' in s:
                continue
            organic = tag == 'CONT' and len(s.get('FLAG', b'')) == 4 and bool(struct.unpack('<I', s['FLAG'])[0] & 1)
            objects[_z(s['NAME']).casefold()] = {'type': tag, 'model': _z(s.get('MODL', b'')), 'organic': organic,
                                                 'name': _z(s.get('FNAM', b''))}
    return {'textures': textures, 'lands': lands, 'cells': cells, 'regions': regions, 'objects': objects,
            'settings': settings}


def _cell(payload, subrecords):
    """An exterior CELL's header and its references; None for an interior or a deleted cell."""
    header, refs, ref = {}, [], None
    for tag, data in subrecords(payload):
        if tag == 'FRMR':
            ref = {'number': struct.unpack('<I', data[:4])[0] if len(data) >= 4 else 0, 'scale': 1.0}
            refs.append(ref)
        elif tag == 'MVRF':
            ref = {'moved': True}
        elif ref is None:
            header.setdefault(tag, data)
        elif tag == 'NAME':
            ref['id'] = _z(data)
        elif tag == 'DATA' and len(data) == 24:
            values = struct.unpack('<6f', data)
            if all(math.isfinite(v) for v in values):
                ref['position'] = list(values[:3])
                ref['rotation_radians'] = list(values[3:])
        elif tag == 'XSCL' and len(data) == 4:
            ref['scale'] = struct.unpack('<f', data)[0]
        elif tag == 'DELE':
            ref['deleted'] = True
        elif tag == 'DNAM':
            ref['door_to'] = _z(data)
        elif tag == 'DODT' and len(data) == 24:
            values = struct.unpack('<6f', data)
            if all(math.isfinite(v) for v in values[:3]):
                ref['door_dest'] = list(values[:3])
    data = header.get('DATA', b'')
    if 'DELE' in header or len(data) != 12:
        return None
    bits, x, y = struct.unpack('<Iii', data)
    if bits & 1:
        return None
    water = SEA_LEVEL
    if len(header.get('WHGT', b'')) == 4:
        w = struct.unpack('<f', header['WHGT'])[0]
        water = w if math.isfinite(w) else SEA_LEVEL
    elif len(header.get('INTV', b'')) == 4:
        water = float(struct.unpack('<i', header['INTV'])[0])
    refs = [r for r in refs if 'id' in r and 'position' in r and not r.get('deleted') and not r.get('moved')]
    return {'grid': (x, y), 'name': _z(header.get('NAME', b'')), 'region': _z(header.get('RGNN', b'')).casefold(),
            'water': water, 'refs': refs}


def heights_of(vhgt):
    """The 65 x 65 heights of a VHGT (rows south to north, units): mwad.audit.decode_heights, in numpy."""
    base = struct.unpack_from('<f', vhgt)[0]
    d = np.frombuffer(vhgt, dtype=np.int8, count=VERTS * VERTS, offset=4).astype(np.float64).reshape(VERTS, VERTS)
    starts = base + np.cumsum(d[:, 0])
    rows = np.concatenate([np.zeros((VERTS, 1)), np.cumsum(d[:, 1:], axis=1)], axis=1)
    return (starts[:, None] + rows) * 8.0


def squares_of(vtex):
    """The 16 x 16 ground squares' texture numbers (rows south to north) of a VTEX: mwad.audit.decode_materials."""
    if vtex is None:
        return np.zeros((SQUARES, SQUARES), dtype=np.int64)
    from mwad.audit import decode_materials
    return np.array(decode_materials(vtex), dtype=np.int64)


def colours_of(vclr):
    if vclr is None:
        return np.full((VERTS, VERTS, 3), 255, dtype=np.float32)
    return np.frombuffer(vclr, dtype=np.uint8).reshape(VERTS, VERTS, 3).astype(np.float32)


# --- one cell ------------------------------------------------------------------------------------------------------

_WORKER = {}


def worker_start(parent):
    """A pool worker ends with the process PARENT that started it (Linux: the parent-death signal), so a map run that
    is stopped or killed leaves no workers behind."""
    try:
        import ctypes
        import signal
        ctypes.CDLL(None, use_errno=True).prctl(1, int(signal.SIGTERM), 0, 0, 0)    # PR_SET_PDEATHSIG
    except (OSError, AttributeError, TypeError):
        pass
    if os.getppid() != parent:          # it ended before the signal was asked for
        os._exit(1)


def _assets(data_files, masters):
    key = (str(data_files), tuple(masters))
    if _WORKER.get('key') != key:
        from mwad.archives import layered_bsa
        from npc_geometry import Assets
        _WORKER.update(key=key, assets=Assets(Path(data_files), layered_bsa(Path(data_files), masters)), tex={})
    return _WORKER['assets']


def _texture(data_files, masters, name, size):
    """(the texture NAME drawn SIZE x SIZE as RGB float32, its average colour, missing)."""
    assets = _assets(data_files, masters)
    key = (name.casefold(), size)
    if key not in _WORKER['tex']:
        from resample import resize_box
        try:
            rgba = assets.texture(name)
            rgb = np.ascontiguousarray(rgba[:, :, :3])
            small = resize_box(rgb, (size, size)).astype(np.float32)
            _WORKER['tex'][key] = (small, [int(v) for v in rgb.reshape(-1, 3).mean(axis=0).round()], False)
        except Exception:  # noqa: BLE001 (a missing or broken texture is drawn grey and listed)
            _WORKER['tex'][key] = (np.full((size, size, 3), MISSING_RGB, np.float32), list(MISSING_RGB), True)
    return _WORKER['tex'][key]


def lerp_matrix(n_out, n_in, start, step):
    """The (n_out x n_in) matrix that samples n_in values linearly at start + k * step (clamped to the ends)."""
    p = np.clip(start + np.arange(n_out) * step, 0.0, n_in - 1.0)
    i0 = np.minimum(np.floor(p).astype(np.int64), n_in - 2)
    f = (p - i0).astype(np.float32)
    m = np.zeros((n_out, n_in), np.float32)
    rows = np.arange(n_out)
    m[rows, i0] = 1.0 - f
    m[rows, i0 + 1] += f
    return m


def padded(centre, around, pick):
    """CENTRE (rows south to north) with one more row and column on each side from its 8 neighbours (AROUND: {(dx,
    dy): array}) where they exist, PICK(array, dx, dy) choosing the neighbour's row, column or corner; the edge
    repeated where they do not."""
    out = np.pad(centre, [(1, 1), (1, 1)] + [(0, 0)] * (centre.ndim - 2), mode='edge')
    for (dx, dy), other in around.items():
        if other is None or (dx, dy) == (0, 0):
            continue
        rows = {-1: 0, 0: slice(1, -1), 1: -1}[dy]
        cols = {-1: 0, 0: slice(1, -1), 1: -1}[dx]
        out[rows, cols] = pick(other, dx, dy)
    return out


def _height_pick(h, dx, dy):
    # neighbours share the edge row and column: the point past it is their index 1 (or 63)
    r = {-1: VERTS - 2, 0: slice(None), 1: 1}[dy]
    c = {-1: VERTS - 2, 0: slice(None), 1: 1}[dx]
    return h[r, c]


def _square_pick(s, dx, dy):
    r = {-1: SQUARES - 1, 0: slice(None), 1: 0}[dy]
    c = {-1: SQUARES - 1, 0: slice(None), 1: 0}[dx]
    return s[r, c]


def draw_cell(task):
    """One land cell as an RGB picture CELL_PX square (rows north first), its heights, squares and the textures'
    average colours and missing numbers."""
    n = task['cell_px']
    s = n // SQUARES
    raws = task['lands']
    hgt = {k: heights_of(v[0]) for k, v in raws.items()}
    sq = {k: squares_of(v[2]) for k, v in raws.items()}
    h = hgt[(0, 0)]
    hp = padded(h, hgt, _height_pick)
    # hill shading at the points (rows south to north: the next row is north)
    gx = (hp[1:-1, 2:] - hp[1:-1, :-2]) / (2 * VERTEX)
    gy = (hp[2:, 1:-1] - hp[:-2, 1:-1]) / (2 * VERTEX)
    lx, ly, lz = (np.array(LIGHT) / np.linalg.norm(LIGHT)).tolist()
    lit = (-gx * lx - gy * ly + lz) / np.sqrt(gx * gx + gy * gy + 1.0)
    shade = np.clip(1.0 + 1.1 * (lit - lz), 0.42, 1.35).astype(np.float32)
    # pixel centres: column i at point (i + .5) * 64 / n; row j (north first) at 64 - (j + .5) * 64 / n
    mu = lerp_matrix(n, VERTS, 0.5 * 64 / n, 64 / n)
    mv = lerp_matrix(n, VERTS, 64 - 0.5 * 64 / n, -64 / n)
    height = mv @ h.astype(np.float32) @ mu.T
    light = mv @ shade @ mu.T
    vc = colours_of(raws[(0, 0)][1]) / 255.0
    tint = np.stack([mv @ vc[:, :, k] @ mu.T for k in range(3)], axis=2)
    squares = padded(sq[(0, 0)], sq, _square_pick)
    # square k's centre (padded index k + 1) at pixel (k + .5) * s: pixel i samples (i + .5) / s - .5 + 1
    bu = lerp_matrix(n, SQUARES + 2, 0.5 / s + 0.5, 1.0 / s)
    bv = lerp_matrix(n, SQUARES + 2, SQUARES + 0.5 - 0.5 / s, -1.0 / s)
    colour = np.zeros((n, n, 3), np.float32)
    seen, missing = {}, []
    for number in np.unique(squares):
        number = int(number)
        name = DEFAULT_TEXTURE if number == 0 else (task['textures'].get(number) or (None, None))[1]
        if not name:
            small, avg, gone = np.full((s, s, 3), MISSING_RGB, np.float32), list(MISSING_RGB), True
        else:
            small, avg, gone = _texture(task['data_files'], task['masters'], name, s)
        if number in np.unique(sq[(0, 0)]):
            seen[number] = avg
            if gone:
                missing.append(number)
        weight = bv @ (squares == number).astype(np.float32) @ bu.T
        if weight.max() <= 0:
            continue
        colour += weight[:, :, None] * np.tile(small, (SQUARES, SQUARES, 1))
    rgb = colour * tint * light[:, :, None]
    depth = task['water'] - height
    wet = depth > 0
    if wet.any():
        a = (np.clip(0.42 + depth / 1600.0, 0.42, 0.9) * wet)[:, :, None]
        rgb = rgb * (1 - a) + np.array(SEA, np.float32) * a
    return np.clip(rgb + 0.5, 0, 255).astype(np.uint8), h, sq[(0, 0)], seen, missing


def shrink(img, size):
    f = img.shape[0] // size
    if f == 1:
        return img
    return img.reshape(size, f, size, f, img.shape[2]).mean(axis=(1, 3)).round().astype(np.uint8)


def render_cell(task):
    """Worker: one land cell drawn (draw_cell), its cell-aligned tiles written (the levels of 256 pixels a cell and
    more) and its heights file; returns its 128-pixel picture for the coarser levels, its 9 x 9 heights, its squares,
    the textures' average colours and the missing ones."""
    cx, cy = task['cell']
    img, h, squares, seen, missing = draw_cell(task)
    out = Path(task['out'])
    written = 0
    for z, ppc in task['aligned']:
        level = shrink(img, ppc)
        k = ppc // TILE
        for row in range(k):
            for col in range(k):
                tile = level[row * TILE:(row + 1) * TILE, col * TILE:(col + 1) * TILE]
                name = '%d_%d.%s' % (cx * k + col, cy * k + (k - 1 - row), task['ext'])
                written += save_tile(out / 'tiles' / str(z) / name, tile, task['quality'])
    (out / 'heights').mkdir(parents=True, exist_ok=True)
    (out / 'heights' / ('%d_%d.f32' % (cx, cy))).write_bytes(h.astype('<f4').tobytes())
    return {'cell': [cx, cy], 'small': shrink(img, 128), 'heights9': h[::8, ::8].astype('<f4'),
            'heights17': h[::4, ::4].astype('<f4'), 'squares': squares,
            'colours': seen, 'missing': missing, 'bytes': written}


def save_tile(path, array, quality):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.fromarray(array)
    part = path.with_name(path.name + '.part')
    if path.suffix == '.webp':
        image.save(part, 'WEBP', quality=quality, method=4)
    else:
        image.save(part, 'PNG', compress_level=6)
    os.replace(part, path)
    return path.stat().st_size


# --- the placed objects --------------------------------------------------------------------------------------------

def hull(points):
    """The convex hull of 2D POINTS (counter-clockwise, monotone chain)."""
    pts = sorted(set(map(tuple, points)))
    if len(pts) <= 2:
        return [list(p) for p in pts]

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return [list(p) for p in lower[:-1] + upper[:-1]]


def area(poly):
    return abs(sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly)))) / 2


STAIR = re.compile(r'step|stair', re.I)   # a model or record whose name says steps or stairs is walked up along its axis
STAIR_BINS = 8


def stair_axis(v):
    """The axis a stair is walked along, in the model's own units ([1, 0] or [0, 1], the model's x or y), from its
    points V (N x 3): along it the highest point of each of STAIR_BINS slices climbs (a staircase's steps, a double
    staircase's two flights); across it they stay level. None when neither axis climbs by more than a step
    (map_paths.STEP_UNITS) or both climb alike."""
    spread = []
    for k in (0, 1):
        lo, hi = float(v[:, k].min()), float(v[:, k].max())
        if hi - lo < 1:
            spread.append(0.0)
            continue
        slot = np.minimum(((v[:, k] - lo) / (hi - lo) * STAIR_BINS).astype(int), STAIR_BINS - 1)
        tops = [float(v[slot == s, 2].max()) for s in range(STAIR_BINS) if np.any(slot == s)]
        spread.append(max(tops) - min(tops))
    import map_paths
    best = int(spread[1] > spread[0])
    if spread[best] <= map_paths.STEP_UNITS or spread[best] < 2 * spread[1 - best]:
        return None
    return [1, 0] if best == 0 else [0, 1]


def model_outline(task):
    """Worker: (model, outline [[x, y], ...] in the model's own units, zmin, zmax, why, axis) of one model file, the
    convex outline of its drawn points (prepare_scenery.model_geometry, the scenery's root rule); AXIS the axis a
    stair is walked along (stair_axis) when the model's name says steps or stairs, else None."""
    data_files, masters, model = task
    try:
        from mwad.scene import unpack_geometry
        from prepare_scenery import model_geometry, nif_reader
        assets = _assets(data_files, masters)
        if 'nif' not in _WORKER:
            _WORKER['nif'] = nif_reader()
        name = model.replace('\\', '/')
        packet = model_geometry(assets.read(name if name.lower().startswith('meshes/') else 'meshes/' + name),
                                _WORKER['nif'])[0]
        v = np.array(unpack_geometry(packet)[0], dtype=np.float64)[:, :3]
        outline = hull(np.round(v[:, :2]).astype(np.int64).tolist())
        axis = stair_axis(v) if STAIR.search(name.rsplit('/', 1)[-1]) else None
        return model, outline, float(v[:, 2].min()), float(v[:, 2].max()), None, axis
    except Exception as error:  # noqa: BLE001 (listed per model)
        return model, None, 0.0, 0.0, '%s: %s' % (type(error).__name__, str(error)[:120]), None


def is_flora(obj):
    """Trees, bushes, grass and plants: a model under meshes/f/, a flora_ model, an organic container."""
    model = obj['model'].replace('\\', '/').lower()
    if model.startswith('meshes/'):
        model = model[7:]
    return bool(obj['organic']) or model.startswith('f/') or model.rsplit('/', 1)[-1].startswith('flora')


def kind_of(ident, obj):
    text = (ident + ' ' + obj['model']).lower().replace('\\', '/')
    if obj['type'] == 'DOOR':
        return 'door'
    if PLATFORM.search(text):           # ex_common_plat_end, _cent: the planks a bridge or a dock is made of
        return 'bridge'
    for kind, words in (('bridge', ('bridge',)), ('dock', ('dock', 'pier')), ('wall', ('wall', 'railing', 'fence')),
                        ('rock', ('rock',))):
        if any(w in text for w in words):
            return kind
    if ident.lower().startswith('ex_') or '/ex_' in text:
        return 'building'
    return 'other'


def placed(ref, outline, zmin, zmax, axis=None):
    """(outline, top, bottom, axis) of a model as placed by REF (position, rotation as the game reads it, scale): its
    outline on the ground, its top's and its bottom's height, and a stair's AXIS (stair_axis) turned the same way, a
    unit [x, y] in the world rounded to 4 places (None when there is none)."""
    from prepare_scenery import reference_rotation
    rotation = reference_rotation(ref)
    pts = np.array([[x, y, z] for x, y in outline for z in (zmin, zmax)], dtype=np.float64)
    world = pts @ rotation.T * ref.get('scale', 1.0) + np.array(ref['position'])
    turned = None
    if axis:
        d = rotation @ np.array([axis[0], axis[1], 0.0])
        n = math.hypot(d[0], d[1])
        turned = [round(float(d[0]) / n, 4) + 0.0, round(float(d[1]) / n, 4) + 0.0] if n > 1e-6 else None   # no -0.0
    return (hull(np.round(world[:, :2]).astype(np.int64).tolist()), float(world[:, 2].max()),
            float(world[:, 2].min()), turned)


OBJECT_ROW = ('kind, id, cell x, cell y, top z, outline x0 y0 x1 y1 ... (global units), reference number, bottom z, '
              'stair axis [x, y] or null (the way a stair is walked: tools/map_paths.py crossings)')


def object_layers(world, outlines):
    """(objects, flora, counts): every exterior reference whose record has a model with an outline, as
    [kind, id, cx, cy, top z, [x0, y0, x1, y1, ...], reference, bottom z, axis] rows (OBJECT_ROW); the flora in its
    own list. OUTLINES: {model: (outline, zmin, zmax[, axis])}."""
    objects, flora, counts = [], [], {'small': 0, 'no_outline': 0}
    for (cx, cy), cell in sorted(world['cells'].items()):
        for ref in cell['refs']:
            obj = world['objects'].get(ref['id'].casefold())
            if obj is None or not obj['model']:
                continue
            got = outlines.get(obj['model'])
            if not got or not got[0]:
                counts['no_outline'] += 1
                continue
            poly, top, bottom, axis = placed(ref, *got)
            flat = [v for p in poly for v in p]
            if is_flora(obj):
                flora.append(['flora', ref['id'], cx, cy, round(top), flat, ref.get('number', 0), round(bottom), None])
                continue
            kind = kind_of(ref['id'], obj)
            if kind != 'door' and area(poly) < (ROCK_AREA if kind == 'rock' else MIN_AREA):
                counts['small'] += 1
                continue
            objects.append([kind, ref['id'], cx, cy, round(top), flat, ref.get('number', 0), round(bottom), axis])
            counts[kind] = counts.get(kind, 0) + 1
    counts['flora'] = len(flora)
    return objects, flora, counts


# --- the known places and the overview -----------------------------------------------------------------------------

def find_pins(world, rules=PINS):
    out = []
    for label, rule in rules:
        for (cx, cy), cell in sorted(world['cells'].items()):
            if 'cell' in rule and cell['name'].casefold() != rule['cell']:
                continue
            for ref in cell['refs']:
                if 'id' in rule and rule['id'] not in ref['id'].casefold():
                    continue
                if 'door_to' in rule and (rule['door_to'] not in ref.get('door_to', '').casefold() or
                                          (world['objects'].get(ref['id'].casefold()) or {}).get('type') != 'DOOR'):
                    continue            # a door's pin is a door (not a marker that names the same room)
                x, y, z = ref['position']
                out.append({'label': label, 'id': ref['id'], 'reference': ref['number'], 'cell': [cx, cy],
                            'cell_name': cell['name'], 'global': [round(x, 2), round(y, 2), round(z, 2)],
                            'door_to': ref.get('door_to'),
                            'cell_from_position': [math.floor(x / CELL), math.floor(y / CELL)]})
    return out


def place_markers(world):
    """The game's own place markers, by its rules (OpenMW apps/openmw/mwgui/mapwindow.cpp; the engine's world map,
    docs/WORLD_MAP_AND_JOURNAL.md "Place markers"), every one of them (the page has no discovery):
      regions  each region's name (REGN FNAM) at the middle of its exterior cells (CELL RGNN);
      places   the world map's markers: every named exterior cell (CELL NAME) is one at its middle, and cells whose
               names share the part before the first comma are one marker at the average of their middles
               (MapWindow::addVisitedLocation); its name shows on hover in the game;
      doors    the local map's door markers: every placed door that leads somewhere (its DODT), named by where it
               leads as the game names a cell (Door::getDestination, World::getCellName): its DNAM (an interior's name),
               else the destination exterior cell's name, else its region's name, else the game's sDefaultCellname."""
    cells, regions = world['cells'], world['regions']
    wild = world.get('settings', {}).get('sDefaultCellname') or 'Wilderness'
    middle = {}
    for (cx, cy), c in cells.items():
        if c['region']:
            middle.setdefault(c['region'], []).append(((cx + 0.5) * CELL, (cy + 0.5) * CELL))
    region_rows = [{'name': regions.get(r, r), 'id': r, 'x': round(sum(p[0] for p in m) / len(m)),
                    'y': round(sum(p[1] for p in m) / len(m)), 'cells': len(m)}
                   for r, m in sorted(middle.items()) if regions.get(r)]
    groups = {}
    for (cx, cy), c in sorted(cells.items()):
        if c['name']:
            groups.setdefault(c['name'].split(',', 1)[0].strip(), []).append((cx, cy, c['name']))
    place_rows = []
    for name, members in sorted(groups.items()):
        xs = [(cx + 0.5) * CELL for cx, _, _ in members]
        ys = [(cy + 0.5) * CELL for _, cy, _ in members]
        place_rows.append({'name': name, 'x': round(sum(xs) / len(xs)), 'y': round(sum(ys) / len(ys)),
                           'cells': [[cx, cy] for cx, cy, _ in members],
                           'names': sorted({n for _, _, n in members})})

    def cell_name(x, y):
        c = cells.get((math.floor(x / CELL), math.floor(y / CELL)))
        if c is None:
            return wild
        return c['name'] or regions.get(c['region']) or wild
    doors = []
    for (cx, cy), c in sorted(cells.items()):
        for ref in c['refs']:
            obj = world['objects'].get(ref['id'].casefold())
            if not obj or obj['type'] != 'DOOR' or 'door_dest' not in ref:
                continue
            name = ref.get('door_to') or cell_name(ref['door_dest'][0], ref['door_dest'][1])
            x, y, z = ref['position']
            doors.append({'name': name, 'x': round(x, 1), 'y': round(y, 1), 'z': round(z, 1), 'cell': [cx, cy],
                          'id': ref['id'], 'reference': ref['number'], 'interior': bool(ref.get('door_to'))})
    return {'format': 'aw-game-map-places-1', 'default_cell_name': wild, 'regions': region_rows,
            'places': place_rows, 'doors': doors,
            'rules': {'regions': 'REGN FNAM at the middle of the exterior cells whose CELL RGNN names it',
                      'places': 'named exterior cells (CELL NAME), one marker per name before the first comma at the '
                                'average of their cell middles (OpenMW MapWindow::addVisitedLocation)',
                      'doors': 'placed doors with a destination (DODT), named DNAM, else the destination exterior '
                               'cell\'s name, else its region, else sDefaultCellname (OpenMW Door::getDestination)'}}


def overview_size(bounds):
    """tools/prepare_world_ui.py map_asset's size rule: 512 high and as wide as the box keeps; when that is not 1 to
    512, 512 wide and as high as it keeps."""
    dx, dy = bounds[2] - bounds[0], bounds[3] - bounds[1]
    height = 512
    width = round(height * dx / dy)
    if not 1 <= width <= 512:
        width = 512
        height = round(width * dy / dx)
    return width, height


def overview_box(raw):
    """The game's own overview (world/map.awm): the box of every exterior cell record (cells, the ends exclusive;
    tools/prepare_world_ui.py record_bounds) and its size in pixels."""
    from prepare_world_ui import record_bounds
    bounds = record_bounds(raw)
    if bounds is None:
        return None
    return {'file': 'world/map.awm', 'bounds_cells': list(bounds), 'bounds_units': [v * CELL for v in bounds],
            'size': list(overview_size(bounds)),
            'rule': 'x px = (x - x0) * w / (x1 - x0), y px = (y1 - y) * h / (y1 - y0) (the engine world UI map_player)'}


def overview_pixel(overview, x, y):
    """The engine's place on its overview for a global point (the engine world UI map_player), as floats."""
    b = overview['bounds_units']
    w, h = overview['size']
    return (x - b[0]) * w / (b[2] - b[0]), (b[3] - y) * h / (b[3] - b[1])


def tile_pixel(level, x, y):
    """(tile x, tile y, pixel column, pixel row) of a global point at LEVEL ({'tile_units', 'units_per_px'})."""
    t, u = level['tile_units'], level['units_per_px']
    tx, ty = math.floor(x / t), math.floor(y / t)
    return tx, ty, (x - tx * t) / u, ((ty + 1) * t - y) / u


def pin_checks(pins, index, land):
    """How far each pin lands from its own position on the far zoom (the overview's pixel, back to global units) and
    on the deepest level (its tile's pixel, back), and the land's height under it."""
    rows = []
    far, deep = index['overview'], index['levels'][-1]
    for p in pins:
        x, y, z = p['global']
        row = dict(p)
        if far:
            px, py = overview_pixel(far, x, y)
            b = far['bounds_units']
            bx = b[0] + px * (b[2] - b[0]) / far['size'][0]
            by = b[3] - py * (b[3] - b[1]) / far['size'][1]
            row.update(overview_pixel=[round(px, 3), round(py, 3)], far_off=round(math.hypot(bx - x, by - y), 6))
        tx, ty, col, row_px = tile_pixel(deep, x, y)
        dx = tx * deep['tile_units'] + col * deep['units_per_px']
        dy = (ty + 1) * deep['tile_units'] - row_px * deep['units_per_px']
        ground = land(x, y)
        row.update(tile=[deep['z'], tx, ty, round(col, 3), round(row_px, 3)],
                   deep_off=round(math.hypot(dx - x, dy - y), 6), same_cell=p['cell'] == p['cell_from_position'],
                   land=None if ground is None else round(ground, 1),
                   above_land=None if ground is None else round(z - ground, 1))
        rows.append(row)
    return rows


class LandHeights:
    """The land's height at a global point from a map's heights files (bilinear between the 128-unit points); None
    where the map has no land."""

    def __init__(self, folder):
        self.folder, self.cells = Path(folder), {}

    def grid(self, cx, cy):
        if (cx, cy) not in self.cells:
            path = self.folder / 'heights' / ('%d_%d.f32' % (cx, cy))
            self.cells[cx, cy] = (np.frombuffer(path.read_bytes(), dtype='<f4').reshape(VERTS, VERTS)
                                  if path.is_file() else None)
        return self.cells[cx, cy]

    def __call__(self, x, y):
        cx, cy = math.floor(x / CELL), math.floor(y / CELL)
        h = self.grid(cx, cy)
        if h is None:
            return None
        u, v = (x - cx * CELL) / VERTEX, (y - cy * CELL) / VERTEX
        i, j = min(int(u), VERTS - 2), min(int(v), VERTS - 2)
        fu, fv = u - i, v - j
        return float(h[j, i] * (1 - fu) * (1 - fv) + h[j, i + 1] * fu * (1 - fv) + h[j + 1, i] * (1 - fu) * fv +
                     h[j + 1, i + 1] * fu * fv)


# --- make ----------------------------------------------------------------------------------------------------------

def levels_for(cell_px, bounds):
    """The pyramid's levels, coarsest first: pixels per cell from CELL_PX halving until the map is one tile wide."""
    span = max(bounds[2] - bounds[0], bounds[3] - bounds[1], 1)
    ppc = cell_px
    out = [ppc]
    while ppc > 1 and span * ppc > TILE:
        ppc //= 2
        out.append(ppc)
    out.reverse()
    return [{'z': z, 'px_per_cell': p, 'units_per_px': CELL / p, 'tile_units': TILE * CELL / p}
            for z, p in enumerate(out)]


def coarse_tile(task):
    """One tile of a level under 256 pixels a cell, pasted from the cells' 128-pixel pictures (transparent where
    there is no land)."""
    z, ppc, tx, ty, cells, path, quality = task
    m = TILE // ppc
    canvas = np.zeros((TILE, TILE, 4), np.uint8)
    for (cx, cy), small in cells:
        col, row = (cx - tx * m) * ppc, (ty * m + m - 1 - cy) * ppc
        canvas[row:row + ppc, col:col + ppc, :3] = shrink(small, ppc)
        canvas[row:row + ppc, col:col + ppc, 3] = 255
    return save_tile(Path(path), canvas, quality)


def choose_masters(data, value):
    from mwad.esm import GAME_MASTERS
    from mwad.masters import selected_masters
    from mwad.paths import child_ci
    if value:
        return selected_masters(value)
    found = []
    for name in GAME_MASTERS:
        try:
            child_ci(data, name)
            found.append(name)
        except Exception:  # noqa: BLE001 (a master that is not there is not read)
            pass
    return selected_masters(found)


def make(a):
    t0 = time.time()
    from mwad.masters import master_path
    data = Path(a.data_files)
    masters = choose_masters(data, a.masters)
    out = Path(a.cache or a.out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = a.jobs or cores()
    files = input_files(data, masters)
    hashes = file_hashes(files, out / 'input-hashes.json', jobs)
    options = {'cell_px': a.cell_px, 'format': a.format, 'quality': a.quality, 'objects': not a.no_objects}
    base = map_key(files, hashes, options)
    loose = loose_files(data)
    try:
        old = json.loads((out / 'index.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        old = None
    if old and old.get('key_base') == base and isinstance(old.get('assets'), list) and \
            (out / old.get('root', '-') / 'complete').is_file():
        # the same masters: the same assets are looked up; only the loose files among them can have changed
        if full_key(base, old['assets'], loose, out / 'input-hashes.json', jobs)[0] == old.get('key'):
            if a.cache:
                publish(out, Path(a.out), old)
            say('the map %s is up to date (masters %s): reused in %.2f s' % (old['id'], ', '.join(masters),
                                                                              time.time() - t0))
            return 0
    say('reading the masters %s' % ', '.join(masters))
    raw = master_path(data, masters, merged_dir=out / 'merged-masters').read_bytes()
    world = read_master(raw)
    overview = overview_box(raw)
    del raw
    lands = world['lands']
    if not lands:
        raise SystemExit('game_map.py: the masters hold no land')
    assets = asset_names(world, not a.no_objects)
    key, loose_used = full_key(base, assets, loose, out / 'input-hashes.json', jobs)
    keys = sorted(lands)
    bounds = [min(k[0] for k in keys), min(k[1] for k in keys), max(k[0] for k in keys) + 1,
              max(k[1] for k in keys) + 1]
    levels = levels_for(a.cell_px, bounds)
    say('%d land cells, %d exterior cells, %d land textures, %d assets looked up (%d of them loose files); %d '
        'levels of %s pixels a cell; read in %.1f s' % (
            len(keys), len(world['cells']), len(world['textures']), len(assets), loose_used, len(levels),
            ' '.join(str(lv['px_per_cell']) for lv in levels), time.time() - t0))
    map_id = key[:16]
    folder = out / 'maps' / map_id
    folder.mkdir(parents=True, exist_ok=True)
    ext = a.format
    aligned = [(lv['z'], lv['px_per_cell']) for lv in levels if lv['px_per_cell'] >= TILE]
    tasks = []
    for k in keys:
        around = {(dx, dy): lands.get((k[0] + dx, k[1] + dy)) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        cell = world['cells'].get(k)
        tasks.append({'cell': k, 'lands': {d: v for d, v in around.items() if v is not None},
                      'water': cell['water'] if cell else SEA_LEVEL, 'textures': world['textures'], 'cell_px': a.cell_px,
                      'out': str(folder), 'ext': ext, 'quality': a.quality, 'aligned': aligned,
                      'data_files': str(data), 'masters': list(masters)})
    models = set()
    for c in world['cells'].values():
        for r in c['refs']:
            obj = world['objects'].get(r['id'].casefold())
            if obj and obj['model']:
                models.add(obj['model'])
    models = sorted(models) if not a.no_objects else []
    results, outlines, why = {}, {}, {}
    colours, missing, tile_bytes, done = {}, set(), 0, 0
    with ProcessPoolExecutor(max_workers=jobs, mp_context=get_context('spawn'), initializer=worker_start,
                             initargs=(os.getpid(),)) as pool:
        cell_futures = [pool.submit(render_cell, t) for t in tasks]
        model_futures = [pool.submit(model_outline, (str(data), list(masters), m)) for m in models]
        for f in cell_futures:
            r = f.result()
            results[tuple(r['cell'])] = r
            colours.update(r['colours'])
            missing.update(r['missing'])
            tile_bytes += r['bytes']
            done += 1
            if done % 250 == 0 or done == len(tasks):
                say('cells drawn: %d of %d (%.0f s)' % (done, len(tasks), time.time() - t0))
        for f in model_futures:
            model, outline, zmin, zmax, error, axis = f.result()
            if outline:
                outlines[model] = (outline, zmin, zmax, axis)
            else:
                why[model] = error
    t2 = time.time()
    work = []
    for lv in levels:
        if lv['px_per_cell'] >= TILE:
            continue
        m = TILE // lv['px_per_cell']
        groups = {}
        for k in keys:
            groups.setdefault((math.floor(k[0] / m), math.floor(k[1] / m)), []).append((k, results[k]['small']))
        for (tx, ty), cells in groups.items():
            work.append((lv['z'], lv['px_per_cell'], tx, ty, cells,
                         str(folder / 'tiles' / str(lv['z']) / ('%d_%d.%s' % (tx, ty, ext))), a.quality))
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tile_bytes += sum(pool.map(coarse_tile, work))
    counts = {}
    for lv in levels:
        d = folder / 'tiles' / str(lv['z'])
        counts[str(lv['z'])] = sum(1 for _ in d.glob('*.' + ext)) if d.is_dir() else 0
    say('coarse levels: %d tiles (%.1f s)' % (len(work), time.time() - t2))
    (folder / 'heights9.f32').write_bytes(b''.join(results[k]['heights9'].tobytes() for k in keys))
    (folder / 'heights17.f32').write_bytes(b''.join(results[k]['heights17'].tobytes() for k in keys))
    places = place_markers(world)
    write_json(folder / 'places.json', places)
    (folder / 'squares.u16').write_bytes(b''.join(results[k]['squares'].astype('<u2').tobytes() for k in keys))
    write_json(folder / 'names.json', {
        'format': 'aw-game-map-names-1', 'regions': world['regions'],
        'cells': [{'cell': list(k), 'name': c['name'], 'region': c['region'], 'water': c['water']}
                  for k, c in sorted(world['cells'].items())]})
    objects, flora, object_counts = object_layers(world, outlines)
    row = OBJECT_ROW
    write_json(folder / 'objects.json', {'format': 'aw-game-map-objects-1', 'kinds': list(KINDS), 'row': row,
                                         'objects': objects}, compact=True)
    write_json(folder / 'flora.json', {'format': 'aw-game-map-objects-1', 'kinds': ['flora'], 'row': row,
                                       'objects': flora}, compact=True)
    textures = []
    for number in sorted(set(world['textures']) | {0}):
        ident, name = ('(default)', DEFAULT_TEXTURE) if number == 0 else world['textures'][number]
        textures.append({'n': number, 'id': ident, 'texture': name, 'road': bool(ROAD.search(ident + ' ' + name)),
                         'rgb': colours.get(number), 'used': number in colours, 'missing': number in missing})
    index = {
        'format': FORMAT, 'tool': 'tools/game_map.py', 'tool_version': TOOL_VERSION, 'id': map_id, 'key': key,
        'key_base': base, 'assets': assets, 'loose_assets': loose_used,
        'root': 'maps/' + map_id, 'made': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
        'masters': [{'name': n, 'sha256': hashes[str(p)], 'bytes': p.stat().st_size}
                    for kind, n, p in files if kind == 'master'],
        'archives': [{'name': n, 'sha256': hashes[str(p)], 'bytes': p.stat().st_size}
                     for kind, n, p in files if kind == 'archive'],
        'cell_units': CELL, 'tile_px': TILE, 'cell_px': a.cell_px, 'square_px': a.cell_px // SQUARES,
        'tile_format': ext, 'levels': levels, 'bounds_cells': bounds, 'bounds_units': [v * CELL for v in bounds],
        'overview': overview,
        'cells': [list(k) for k in keys],
        'textures': textures,
        'road_rule': 'a land texture whose record name or file name holds road or cobble',
        'water': 'each exterior cell\'s own water height (its CELL WHGT, in names.json), else sea_level',
        'sea_level': SEA_LEVEL,
        'layers': {'tiles': 'tiles/{z}/{x}_{y}.' + ext, 'heights': 'heights/{x}_{y}.f32', 'heights9': 'heights9.f32',
                   'heights17': 'heights17.f32', 'places': 'places.json',
                   'squares': 'squares.u16', 'names': 'names.json', 'objects': 'objects.json', 'flora': 'flora.json',
                   'pins': 'pins.json'},
        'engine': engine_numbers(),
        'frames': None,
        'counts': {'tiles': counts, 'objects': object_counts, 'models': len(models),
                   'models_without_outline': len(why), 'textures_missing': sorted(missing)},
        'bytes': {'tiles': tile_bytes},
    }
    checked = pin_checks(find_pins(world), index, LandHeights(folder))
    write_json(folder / 'pins.json', {'format': 'aw-game-map-pins-1', 'pins': checked})
    index['pins'] = len(checked)
    index['seconds'] = round(time.time() - t0, 1)
    (folder / 'complete').write_text(key + '\n', encoding='utf-8', newline='\n')
    write_json(out / 'index.json', index)
    if a.cache:
        publish(out, Path(a.out), index)
    for p in checked:
        say('pin %s: %s ref %d at %.0f %.0f %.0f, cell %d,%d %s; far zoom off %s, deepest off %s; %s' % (
            p['label'], p['id'], p['reference'], *p['global'], *p['cell'],
            '(its record\'s cell)' if p['same_cell'] else '(NOT the cell of its position %s)' % p['cell_from_position'],
            p.get('far_off'), p['deep_off'],
            'no land under it' if p['land'] is None else '%.0f above the land' % p['above_land']))
    if not checked:
        say('no known place found (the masters hold none of them)')
    say('the map %s: %d tiles in %d levels, %.1f MB of tiles, %d objects, %d flora, %d models without an outline, '
        '%d missing textures; %.1f s' % (map_id, sum(counts.values()), len(levels), tile_bytes / 1e6, len(objects),
                                         len(flora), len(why), len(missing), time.time() - t0))
    return 0


def publish(cache, out, index):
    """The map INDEX made in the folder CACHE, put into the build's own folder OUT: its files hard-linked (copied where
    a link cannot be made), index.json written last. A folder already holding that map is left as it is."""
    out.mkdir(parents=True, exist_ok=True)
    try:
        if json.loads((out / 'index.json').read_text(encoding='utf-8')).get('key') == index['key'] and \
                (out / index['root'] / 'complete').is_file():
            return
    except (OSError, ValueError):
        pass
    import shutil
    src = cache / index['root']
    linked = copied = 0
    for path in sorted(src.rglob('*')):
        dst = out / index['root'] / path.relative_to(src)
        if path.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
            continue
        if path.name == 'complete':
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            continue
        try:
            os.link(path, dst)
            linked += 1
        except OSError:
            shutil.copy2(path, dst)
            copied += 1
    (out / index['root'] / 'complete').write_text(index['key'] + '\n', encoding='utf-8', newline='\n')
    write_json(out / 'index.json', index)
    say('the map %s put into %s: %d files linked, %d copied' % (index['id'], out, linked, copied))


def stage(a):
    """The build's map stage (tools/build.py "game-map"): make, and never fail the game build. A builder without the
    game's files gets "no game data, no map"; any failure is said and written to OUT/game-map-status.json."""
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    def status(state, **more):
        write_json(out / 'game-map-status.json', {'format': 'aw-game-map-status-1', 'state': state, **more})
    t0 = time.time()
    try:
        data = Path(a.data_files) if a.data_files else None
        if data is None or not data.is_dir() or not choose_masters(data, a.masters):
            say('no game data, no map (no Data Files with a master at %s)' % a.data_files)
            status('no-data', data_files=str(a.data_files))
            return 0
        make(a)
        index = json.loads((out / 'index.json').read_text(encoding='utf-8'))
        status('made', map=index['id'], seconds=round(time.time() - t0, 1))
    except Exception as error:  # noqa: BLE001 (the game does not need the map: said, never a failed build)
        import traceback
        say('FAILED, the game build goes on without the map: %s: %s' % (type(error).__name__, error))
        status('failed', error='%s: %s' % (type(error).__name__, error),
               trace=traceback.format_exc().splitlines()[-12:], seconds=round(time.time() - t0, 1))
    except SystemExit as error:
        say('FAILED, the game build goes on without the map: %s' % error)
        status('failed', error=str(error), seconds=round(time.time() - t0, 1))
    return 0


def engine_walkable_z(root=ROOT):
    """AW_WALKABLE_Z as the engine defines it (engine/aga/src/quakedef.h), or None when the source is not there."""
    try:
        text = (Path(root) / 'engine/aga/src/quakedef.h').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return None
    m = re.search(r'^\s*#define\s+AW_WALKABLE_Z\s+([0-9.]+)f?\b', text, re.M)
    return float(m.group(1)) if m else None


def engine_numbers():
    import map_paths
    return {'walkable_z': map_paths.WALKABLE_Z, 'walkable_z_source': 'engine/aga/src/quakedef.h AW_WALKABLE_Z',
            'walkable_z_engine': engine_walkable_z(), 'slope_rise': round(map_paths.SLOPE_RISE, 6),
            'slope_degrees': round(math.degrees(math.atan(map_paths.SLOPE_RISE)), 2),
            'step_units': map_paths.STEP_UNITS, 'map_scale': map_paths.MAP_SCALE,
            'local_rule': 'cell frame: local = (global - the cell\'s centre) x 0.25, z x 0.25 (tools/chim/regions.py)'}


def write_json(path, value, compact=False):
    part = path.with_name(path.name + '.%d.part' % os.getpid())
    text = json.dumps(value, separators=(',', ':')) if compact else json.dumps(value, indent=1)
    part.write_text(text + '\n', encoding='utf-8', newline='\n')
    os.replace(part, path)


# --- still ---------------------------------------------------------------------------------------------------------

LEGEND = (('drawn by hand', (77, 163, 255)), ('planned by the route check', (255, 121, 198)),
          ('recorded movement', (255, 214, 10)), ('verified walkable', (52, 199, 89)),
          ('failed or blocked', (255, 69, 58)), ('door, travel or map change', (191, 90, 242)),
          ('too steep', (255, 149, 0)))
COLOURS = dict(LEGEND)
# the placed objects' fill and edge by kind, the page's (amiwind-toolkit/map-core.js OBJ_STYLE)
OBJECT_STYLE = {'building': ((184, 164, 136), (58, 47, 34)), 'wall': ((154, 146, 134), (43, 39, 35)),
                'bridge': ((220, 192, 126), (74, 56, 22)), 'dock': ((173, 138, 98), (58, 41, 22)),
                'rock': ((133, 130, 123), (42, 41, 38)), 'door': ((191, 90, 242), (36, 9, 47)),
                'other': ((170, 164, 152), (52, 48, 42))}


def open_map(folder):
    folder = Path(folder)
    index = json.loads((folder / 'index.json').read_text(encoding='utf-8'))
    if index.get('format') != FORMAT:
        raise SystemExit('game_map.py: %s holds no game map index' % folder)
    return index, folder / index['root']


def map_objects(index, root):
    """The placed objects of a made map (map_paths.object_rows), or [] when it was made without them."""
    import map_paths
    name = (index.get('layers') or {}).get('objects')
    path = root / name if name else None
    if path is None or not path.is_file():
        return []
    return map_paths.object_rows(json.loads(path.read_text(encoding='utf-8')))


def crossings(a):
    """Print every leg of each .awpoint that runs into a placed object; exit 1 when one does, 2 without objects."""
    import map_paths
    index, root = open_map(a.map)
    objects = map_objects(index, root)
    if not objects:
        say('the map %s has no placed objects (made with --no-objects): nothing to check against' % index['id'])
        return 2
    bad = 0
    for f in a.awpoint:
        p = map_paths.parse_awpoint(Path(f).read_text(encoding='utf-8'))
        hits = map_paths.crossings(p['points'], objects)
        bad += len(hits)
        print('%s: %d legs, %s' % (f, len(p['points']) - 1, '%d crossing(s)' % len(hits) if hits else 'clear'))
        for h in hits:
            print('  %s, going in at %d %d, %d units inside (%s)' % (map_paths.crossing_text(h), h['at'][0], h['at'][1],
                                                                     h['inside'], h['kind']))
    return 1 if bad else 0


def still(a):
    import map_paths
    from PIL import Image, ImageDraw
    index, root = open_map(a.map)
    land = LandHeights(root)
    lines, marks = [], []     # (points, colour, width), (x, y, colour, label)
    objects = map_objects(index, root) if a.objects else []
    for f in a.awpoint or []:
        p = map_paths.parse_awpoint(Path(f).read_text(encoding='utf-8'))
        lines.append((p['points'], COLOURS['drawn by hand'], 3))
        for leg in map_paths.profile(p['points'], land)['legs']:
            if leg['steep']:
                lines.append((p['points'][leg['i']:leg['i'] + 2], COLOURS['too steep'], 5))
        for h in map_paths.crossings(p['points'], objects) if objects else []:
            lines.append((p['points'][h['leg']:h['leg'] + 2], COLOURS['failed or blocked'], 5))
            marks.append((h['at'][0], h['at'][1], COLOURS['failed or blocked'],
                          '%d-%d %s %d' % (h['leg'] + 1, h['leg'] + 2, h['id'], h['ref'])))
    for f in a.route or []:
        r = map_paths.parse_route(Path(f).read_text(encoding='utf-8'))
        for seg in r['segments']:
            if seg['world'] and seg['points']:
                pts = [s['p'] for s in seg['points']]
                lines.append((pts, COLOURS['recorded movement'], 3))
                if seg['left']:
                    marks.append((pts[-1][0], pts[-1][1], COLOURS['door, travel or map change'], seg['left']))
    for f in a.trail or []:
        t = map_paths.parse_trail(Path(f).read_text(encoding='utf-8'))
        pts = [p['global'] for p in t['points'] if p.get('type', 'exterior') != 'interior']
        if pts:
            lines.append((pts, COLOURS['recorded movement'], 3))
        for e in t['events']:
            g = e.get('global')
            if isinstance(g, list) and len(g) >= 2:
                bad = e['kind'] in ('goto-fail', 'stall', 'stop')
                colour = COLOURS['failed or blocked'] if bad else COLOURS['door, travel or map change'] \
                    if e['kind'] == 'place-change' else (230, 230, 230)
                marks.append((g[0], g[1], colour, e['kind']))
    xs = [p[0] for line in lines for p in line[0]] + [m[0] for m in marks]
    ys = [p[1] for line in lines for p in line[0]] + [m[1] for m in marks]
    if a.around:
        x, y, r = a.around
        box = [x - r, y - r, x + r, y + r]
    elif xs:
        box = [min(xs) - a.margin, min(ys) - a.margin, max(xs) + a.margin, max(ys) + a.margin]
    else:
        raise SystemExit('game_map.py: nothing to draw (give --awpoint, --route, --trail or --around)')
    span = max(box[2] - box[0], box[3] - box[1], 1)
    level = index['levels'][0]
    for lv in index['levels']:
        if span / lv['units_per_px'] <= a.size:
            level = lv
    u, t = level['units_per_px'], level['tile_units']
    w, h = max(1, int(math.ceil((box[2] - box[0]) / u))), max(1, int(math.ceil((box[3] - box[1]) / u)))
    canvas = Image.new('RGB', (w, h), SEA)
    for tx in range(math.floor(box[0] / t), math.floor(box[2] / t) + 1):
        for ty in range(math.floor(box[1] / t), math.floor(box[3] / t) + 1):
            path = root / ('tiles/%d/%d_%d.%s' % (level['z'], tx, ty, index['tile_format']))
            if path.is_file():
                with Image.open(path) as tile:
                    tile = tile.convert('RGBA')
                    canvas.paste(tile, (round((tx * t - box[0]) / u), round((box[3] - (ty + 1) * t) / u)), tile)
    draw = ImageDraw.Draw(canvas)

    def at(p):
        return ((p[0] - box[0]) / u, (box[3] - p[1]) / u)
    for o in sorted(objects, key=lambda o: o['top']):        # the lower first, as the page draws them
        if o['box'][2] < box[0] or o['box'][0] > box[2] or o['box'][3] < box[1] or o['box'][1] > box[3]:
            continue
        stair = o['stair'] and o['axis']
        fill, edge = OBJECT_STYLE.get(o['kind'], OBJECT_STYLE['other'])
        shade = max(-0.3, min(0.3, o['top'] / 6000))
        fill = tuple(round(v + (255 - v) * shade) if shade >= 0 else round(v * (1 + shade)) for v in fill)
        draw.polygon([at(p) for p in o['poly']], fill=fill, outline=(255, 200, 120) if stair else edge)
        if stair:
            cx = sum(p[0] for p in o['poly']) / len(o['poly'])
            cy = sum(p[1] for p in o['poly']) / len(o['poly'])
            r = 0.4 * max(o['box'][2] - o['box'][0], o['box'][3] - o['box'][1])
            draw.line([at((cx - o['axis'][0] * r, cy - o['axis'][1] * r)),
                       at((cx + o['axis'][0] * r, cy + o['axis'][1] * r))], fill=(255, 200, 120), width=1)
    for pts, colour, width in lines:
        if len(pts) > 1:
            draw.line([at(p) for p in pts], fill=colour, width=width)
        for p in pts[:1] + pts[-1:]:
            x, y = at(p)
            draw.ellipse([x - 4, y - 4, x + 4, y + 4], outline=(0, 0, 0), fill=colour)
    for x, y, colour, label in marks:
        px, py = at((x, y))
        draw.rectangle([px - 5, py - 5, px + 5, py + 5], outline=(0, 0, 0), fill=colour)
        draw.text((px + 7, py - 6), str(label), fill=(255, 255, 255))
    y = 6
    for label, colour in LEGEND:
        draw.rectangle([6, y + 2, 18, y + 10], fill=colour)
        draw.text((24, y), label, fill=(255, 255, 255))
        y += 14
    draw.text((6, h - 14), 'map %s, %g units a pixel, x %.0f..%.0f y %.0f..%.0f' % (
        index['id'], u, box[0], box[2], box[1], box[3]), fill=(255, 255, 255))
    canvas.save(a.out)
    say('a still of %d x %d pixels at level %d: %s' % (w, h, level['z'], a.out))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='command', required=True)
    m = sub.add_parser('make', help='make the map from your own game files')
    g = sub.add_parser('stage', help='the build\'s map stage: make, never failing the build ("no game data, no map" '
                                     'without the game files; a failure written to OUT/game-map-status.json)')
    for p, need in ((m, True), (g, False)):
        p.add_argument('--data-files', required=need, help='the game\'s Data Files folder')
        p.add_argument('--out', required=True, help='the folder the map is written to (index.json, maps/ID/)')
        p.add_argument('--cache', help='make the map in this folder (kept between builds, keyed by its inputs) and '
                                       'link it into --out')
        p.add_argument('--masters', help='a comma list in load order (default: every game master in Data Files)')
        p.add_argument('--cell-px', type=int, default=1024, choices=CELL_PX, help='pixels a cell at the deepest level')
        p.add_argument('--format', default='webp', choices=('webp', 'png'))
        p.add_argument('--quality', type=int, default=80, help='WebP quality (1 to 100)')
        p.add_argument('--jobs', type=int, default=0, help='workers (default: every core this process may use)')
        p.add_argument('--no-objects', action='store_true', help='leave the placed objects out (faster)')
    s = sub.add_parser('still', help='a map picture around a path, a recorded walk or a run\'s trail')
    s.add_argument('--map', required=True, help='the folder make wrote')
    s.add_argument('--out', required=True)
    s.add_argument('--awpoint', action='append')
    s.add_argument('--route', action='append')
    s.add_argument('--trail', action='append')
    s.add_argument('--around', nargs=3, type=float, metavar=('X', 'Y', 'RADIUS'))
    s.add_argument('--margin', type=float, default=1024.0)
    s.add_argument('--size', type=int, default=1200, help='the longest side in pixels at most')
    s.add_argument('--objects', action='store_true',
                   help='draw the placed objects\' outlines, and every leg of a path that runs into one in the failed '
                        'colour with its name')
    c = sub.add_parser('crossings', help='every leg of a path that runs into a placed object (map_paths.crossings)')
    c.add_argument('--map', required=True, help='the folder make wrote')
    c.add_argument('awpoint', nargs='+', help='.awpoint files')
    a = ap.parse_args(argv)
    if a.command in ('make', 'stage'):
        if not 1 <= a.quality <= 100:
            ap.error('--quality takes 1 to 100')
        return make(a) if a.command == 'make' else stage(a)
    if a.command == 'crossings':
        return crossings(a)
    return still(a)


if __name__ == '__main__':
    sys.exit(main())
