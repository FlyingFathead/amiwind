#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Build the private Vivec route atlas from owned Data Files. See docs/VIVEC_MAP.md."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

import game_map as gm
import numpy as np
from mwad.esm import records, subrecords
from mwad.masters import master_path
from mwad.scene import unpack_geometry
from mwad.paths import child_ci
from path_grid_stats import parse_pgrd
from prepare_scenery import model_geometry, nif_reader, reference_rotation

WEST, NORTH, EAST, SOUTH = 15360, -68608, 50176, -112640
STEP = 16
WIDTH, HEIGHT = (EAST - WEST) // STEP, (NORTH - SOUTH) // STEP
KIT = gm.ROOT / 'amiwind-toolkit'
STRUCTURES = re.compile(
    r'ex_(vivec_(c_|b_|bt_|hf|pq|ps_|prisonmoon)|v_(dock|palace_steps)|'
    r'common_plat|de_docks|velothi_striderport)|furn_striderport',
    re.I,
)


def inside(x, y, *_):
    return WEST <= x < EAST and SOUTH < y <= NORTH


def samples(triangles, limit):
    """Surface hints only. Rasterize all upward faces in global XYZ, including overlapping decks."""
    a, b, c = triangles.transpose(1, 0, 2)
    normals = np.cross(b - a, c - a)
    use = (normals[:, 2] > 1e-6) & (normals[:, 2] >= limit * np.linalg.norm(normals, axis=1))
    for tri in triangles[use & (triangles[:, :, 2].max(axis=1) > -400)]:
        xy = (tri[:, :2] - [WEST, NORTH]) / [STEP, -STEP] - 0.5
        x0, y0 = np.maximum(np.ceil(xy.min(axis=0)).astype(int), 0)
        x1, y1 = np.minimum(np.floor(xy.max(axis=0)).astype(int), [WIDTH - 1, HEIGHT - 1])
        if x1 < x0 or y1 < y0:
            continue
        x = np.arange(x0, x1 + 1) - xy[0, 0]
        y = np.arange(y0, y1 + 1)[:, None] - xy[0, 1]
        (i, j), (k, l) = xy[1:] - xy[0]
        u = (l * x - k * y) / (i * l - j * k)
        v = (i * y - j * x) / (i * l - j * k)
        row, col = np.where((u >= -1e-7) & (v >= -1e-7) & (u + v <= 1.0000001))
        if len(row):
            d, e, f = tri[:, 2]
            z = np.rint(d + u[row, col] * (e - d) + v[row, col] * (f - d)).astype(np.int32)
            good = (z > -400) & (z < 6000)
            yield np.column_stack(((row[good] + y0) * WIDTH + col[good] + x0, z[good]))


def pack(array):
    return base64.b64encode(zlib.compress(array.tobytes(), 8)).decode('ascii')


def structures(world, data, masters):
    assets = gm._assets(data, masters)
    nif, cache, parts, rows = nif_reader(), {}, [], []
    limit = gm.engine_walkable_z() or 0.69
    for cell in world['cells'].values():
        for ref in cell['refs']:
            ident = ref['id']
            if not STRUCTURES.match(ident) or not inside(*ref['position']):
                continue
            model = world['objects'][ident.casefold()]['model'].replace('\\', '/')
            if model not in cache:
                name = model if model.lower().startswith('meshes/') else 'meshes/' + model
                packet = model_geometry(assets.read(name), nif)[0]
                verts, faces, _ = unpack_geometry(packet)
                cache[model] = np.array(verts)[:, :3], np.array(faces)[:, :3]
            verts, faces = cache[model]
            v = verts @ reference_rotation(ref).T * ref['scale'] + ref['position']
            spans = list(samples(v[faces], limit))
            if not spans:
                continue
            hits = np.concatenate(spans)
            rows.append(np.column_stack((hits, np.full(len(hits), len(parts), dtype=np.int32))))
            parts.append([ident, ref['number']])
    if not rows:
        raise ValueError('No Vivec structures could be read')
    a = np.concatenate(rows)
    a = a[np.lexsort((a[:, 1], a[:, 0]))]
    # (pixel index, signed height, part index), by pixel then height, one row a pixel and height
    return parts, a[np.r_[True, np.any(a[1:, :2] != a[:-1, :2], axis=1)]]


def pack_raster(a):
    """The raster as the page reads it: delta pixel index, signed height, part index. No meshes or textures."""
    a = a.copy()
    a[:, 0] = np.diff(a[:, 0], prepend=0)
    return pack(a.astype('<i4'))


def sample_points(a):
    """The global XYZ of each raster row A (pixel, height, part): its pixel's centre and its height."""
    pix = a[:, 0].astype(np.int64)
    return np.column_stack((WEST + (pix % WIDTH + 0.5) * STEP, NORTH - (pix // WIDTH + 0.5) * STEP,
                            a[:, 1])).astype(float)


# ---- the build's standing hull --------------------------------------------------------------------------------------
# Each sampled surface is checked against a built CHIM world's standing hull, the clipnodes the engine traces the
# player's box through, read as tools/walk_route.py reads it (walk_route.Baked: chim.collision.FrameScene of each
# frame): the box is set with its feet one step (player_hull.STEP_HEIGHT) above the sample and dropped two steps.
# A sample the hull does not hold is drawn as not walkable on that build and is never offered as a deck.
HULL_CODES = ('held', 'no room', 'steep', 'no floor', 'outside')
HELD, NO_ROOM, STEEP, NO_FLOOR, OUTSIDE = range(len(HULL_CODES))
HULL_CHUNK = 20000          # samples a task: a frame's samples split so every core has work
_BAKED = None               # a worker's walk_route.Baked


def stand_code(f, z):
    """(code, the hull's surface minus Z in whole units, the hull's reference) of one floor result F
    (audit_walkability.Scene.floor of the box set a step above the sample at Z and dropped two steps): HELD when
    the box comes to rest on a walkable surface within a step of it; NO_ROOM when the box set there is already
    inside a hull (a wall, a railing or a roof too near); STEEP when the surface it meets is steeper than the
    walkable slope; NO_FLOOR when the hull has no surface within a step of it."""
    from player_hull import MINS
    from walk_route import SCALE
    s = f['status']
    if s == 'supported':
        rise = (f['height'] + MINS[2]) / SCALE - z
        return HELD, int(max(-127, min(127, round(rise)))), f.get('reference')
    if s == 'blocked':
        return NO_ROOM, 0, f.get('reference')
    if s == 'steep':
        return STEEP, 0, f.get('reference')
    return NO_FLOOR, 0, None


def stand_at(baked, x, y, z):
    """stand_code of the box at the global sample (x, y, z) on the hull BAKED (walk_route.Baked)."""
    from player_hull import MINS, STEP_HEIGHT
    from walk_route import SCALE
    try:
        f = baked.floor((x * SCALE, y * SCALE, z * SCALE - MINS[2] + STEP_HEIGHT), 2 * STEP_HEIGHT)
    except SystemExit:                      # no frame of the world holds its cell
        return OUTSIDE, 0, None
    return stand_code(f, z)


def _hull_task(task):
    global _BAKED
    world, xyz = task
    import walk_route
    if _BAKED is None or str(_BAKED.world) != world:
        _BAKED = walk_route.Baked(world, keep=1)
    return [stand_at(_BAKED, x, y, z) for x, y, z in xyz]


def hull_check(points, world, jobs=1):
    """(codes uint8, rises int8, references) of each global sample POINTS (N x 3) on the standing hull of the CHIM
    world WORLD (a world folder, its chim folder or a build run folder: walk_route.world_folder): stand_at for each,
    the samples of a frame together, JOBS processes."""
    import walk_route
    world = walk_route.world_folder(world)
    baked = walk_route.Baked(world)
    cells = np.floor(points[:, :2] / walk_route.CELL).astype(np.int64)
    frame = np.full(len(points), -1, dtype=np.int64)
    for cx, cy in {tuple(c) for c in cells.tolist()}:
        try:
            k = baked.frame((cx + 0.5) * walk_route.CELL * walk_route.SCALE,
                            (cy + 0.5) * walk_route.CELL * walk_route.SCALE)
        except SystemExit:
            k = -1
        frame[(cells[:, 0] == cx) & (cells[:, 1] == cy)] = k
    order = np.lexsort((np.arange(len(points)), frame))
    tasks, spans = [], []
    for k in np.unique(frame[order]):
        idx = order[frame[order] == k]
        for s in range(0, len(idx), HULL_CHUNK):
            spans.append(idx[s:s + HULL_CHUNK])
            tasks.append((str(world), points[spans[-1]].tolist()))
    codes = np.zeros(len(points), dtype=np.uint8)
    rises = np.zeros(len(points), dtype=np.int8)
    refs = [None] * len(points)
    if jobs > 1 and len(tasks) > 1:
        from multiprocessing import get_context
        with get_context('fork').Pool(min(jobs, len(tasks))) as pool:
            results = pool.map(_hull_task, tasks, chunksize=1)
    else:
        results = [_hull_task(t) for t in tasks]
    for idx, got in zip(spans, results):
        for i, (c, r, ref) in zip(idx.tolist(), got):
            codes[i], rises[i], refs[i] = c, r, ref
    return codes, rises, refs


def hull_layer(a, world, jobs=1):
    """The atlas's hull fields for the raster rows A on WORLD: its build (the run folder's name), each row's code and
    rise packed as the page reads them, the count of each code and the step a sample is held within."""
    import walk_route
    from player_hull import STEP_HEIGHT
    codes, rises, _ = hull_check(sample_points(a), world, jobs)
    folder = walk_route.world_folder(world)
    build = folder.parent.name if folder.name == 'chim-world' else folder.name
    return dict(build=build, names=list(HULL_CODES), codes=pack(codes), rises=pack(rises),
                counts={name: int((codes == i).sum()) for i, name in enumerate(HULL_CODES)},
                step=round(STEP_HEIGHT / walk_route.SCALE))


def coast(world):
    land = np.full((HEIGHT // 8, WIDTH // 8), -1, dtype='<i2')
    for (cx, cy), (vhgt, _, _) in world['lands'].items():
        x, y = (cx * 8192 - WEST) // 128, (NORTH - (cy + 1) * 8192) // 128
        h, w = land.shape
        if x >= w or y >= h or x + 64 <= 0 or y + 64 <= 0:
            continue
        x0, y0, x1, y1 = max(0, x), max(0, y), min(w, x + 64), min(h, y + 64)
        v = gm.heights_of(vhgt)[::-1]
        mid = (v[1:, 1:] + v[:-1, :-1] + v[1:, :-1] + v[:-1, 1:]) / 4
        land[y0:y1, x0:x1] = mid[y0 - y : y1 - y, x0 - x : x1 - x]
    return pack(land)


def grid(fields):
    _, (cx, cy), _, pts, links = parse_pgrd(fields)
    nodes, edges, at = [], [], 0
    for i, (x, y, z, _, count, _) in enumerate(pts):
        nodes.append([cx * 8192 + x, cy * 8192 + y, z, f'{cx},{cy}/{i}'])
        for j in links[at : at + count]:
            if 0 <= j < len(pts):
                edges.append([i, j])
        at += count
    return nodes, edges


def index(raw, world):
    people, nodes, edges, rooms = {}, [], [], {}
    for tag, _, payload in records(raw):
        if tag == 'NPC_':
            s = dict(subrecords(payload))
            if 'NAME' in s and 'DELE' not in s:
                people[gm._z(s['NAME']).casefold()] = [gm._z(s.get(k, b'')) for k in ('FNAM', 'CNAM')]
        if tag == 'PGRD':
            fields = list(subrecords(payload))
            s = dict(fields)
            if 'DELE' in s or 'DATA' not in s or struct.unpack_from('<ii', s['DATA']) not in world['cells']:
                continue
            points, links = grid(fields)
            mapping = {}
            for i, p in enumerate(points):
                if inside(*p):
                    mapping[i] = len(nodes)
                    nodes.append(p)
            edges.extend([mapping[i], mapping[j]] for i, j in links if i in mapping and j in mapping)
        if tag == 'CELL':
            items = iter(subrecords(payload))
            name = next((gm._z(d) for k, d in items if k == 'NAME'), '')
            if not name.lower().startswith(('vivec,', 'ministry of truth,')):
                continue
            if not (next((struct.unpack_from('<I', d)[0] for k, d in items if k == 'DATA'), 0) & 1):
                continue
            # Keep directed interior door links. Coordinates in here are never exterior positions.
            exits, ref = [], {}
            for k, d in items:
                if k in ('FRMR', 'MVRF'):
                    if 'number' in ref and 'dest' in ref and 'deleted' not in ref and 'door' in ref:
                        exits.append([ref['dest'], ref['number']])
                    ref = {'number': struct.unpack_from('<I', d)[0]} if k == 'FRMR' else {}
                elif k == 'DNAM':
                    ref['dest'] = gm._z(d)
                elif k == 'DODT':
                    ref['door'] = True
                elif k == 'DELE':
                    ref['deleted'] = True
            if 'number' in ref and 'dest' in ref and 'deleted' not in ref and 'door' in ref:
                exits.append([ref['dest'], ref['number']])
            if exits:
                rooms[name] = exits
    actors = []
    for c in world['cells'].values():
        for r in c['refs']:
            name, job = people.get(r['id'].casefold(), ('', ''))
            if (
                name
                and inside(*r['position'])
                and (c['name'].startswith('Vivec') or job.lower() == 'caravaner')
            ):
                actors.append(
                    dict(
                        name=name,
                        job=job,
                        reference=r['number'],
                        id=r['id'],
                        **dict(zip('xyz', map(round, r['position']))),
                    )
                )
    doors = [
        d
        for d in gm.place_markers(world)['doors']
        if inside(d['x'], d['y']) and d['name'].lower().startswith(('vivec,', 'ministry of truth,'))
    ]
    return dict(doors=doors, actors=actors, rooms=rooms, nodes=nodes, edges=edges)


def make(data, masters, chim_world=None, jobs=1):
    raw = master_path(data, masters).read_bytes()
    world = gm.read_master(raw)
    world['cells'] = {k: c for k, c in world['cells'].items() if 1 <= k[0] <= 6 and -14 <= k[1] <= -9}
    info = index(raw, world)
    parts, a = structures(world, data, masters)
    out = dict(
        format='aw-vivec-1',
        west=WEST,
        north=NORTH,
        step=STEP,
        width=WIDTH,
        height=HEIGHT,
        masters=masters,
        parts=parts,
        raster=pack_raster(a),
        coast=coast(world),
        count=len(a),
        **info,
    )
    if chim_world:
        out['hull'] = hull_layer(a, chim_world, jobs)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--masters')
    p.add_argument('--html', type=Path, help='private offline HTML output')
    p.add_argument('--game-map', type=Path, help='existing private game-map folder for the optional layer')
    p.add_argument('--chim-world', type=Path,
                   help='a build run folder (or its chim-world): each sampled surface checked on its standing hull')
    p.add_argument('--jobs', type=int, default=gm.cores(), help='processes for the hull check (default: the cores)')
    a = p.parse_args()
    if not a.html and not a.game_map:
        p.error('give --html or --game-map or both')
    idx = None
    if a.game_map:
        idx = json.loads((a.game_map / 'index.json').read_text(encoding='utf-8'))
        if idx.get('format') != gm.FORMAT:
            p.error('not an AmiWind game-map')
    masters = gm.choose_masters(a.data_files, a.masters or (idx and [m['name'] for m in idx['masters']]))
    if idx:
        for field in ('masters', 'archives'):
            for m in idx[field]:
                if hashlib.sha256(child_ci(a.data_files, m['name']).read_bytes()).hexdigest() != m['sha256']:
                    p.error('map input mismatch: ' + m['name'])
        if list(masters) != [m['name'] for m in idx['masters']]:
            p.error('master list differs from game-map')
    d = make(a.data_files, masters, a.chim_world, a.jobs)
    print(
        {k: len(d[k]) for k in ('parts', 'doors', 'actors', 'nodes', 'edges', 'rooms')}, d['count'], 'samples'
    )
    if 'hull' in d:
        print('on the standing hull of %s:' % d['hull']['build'], d['hull']['counts'])
    text = json.dumps(d, separators=(',', ':')).replace('<', r'\u003c')
    if idx:
        out = a.game_map / idx['root'] / 'vivec.json'
        out.resolve().relative_to(a.game_map.resolve())
        temp = out.with_suffix('.json.part')
        temp.write_text(text, encoding='utf-8', newline='\n')
        temp.replace(out)
    if a.html:
        template = (KIT / 'vivec.html').read_text(encoding='utf-8')
        html = template.replace(
            '<script src="map-core.js"></script>',
            '<script>' + (KIT / 'map-core.js').read_text(encoding='utf-8') + '</script>',
        )
        html = html.replace('/*OFFLINE*/', 'startAtlas(' + text + ');')
        a.html.parent.mkdir(parents=True, exist_ok=True)
        a.html.write_text(html, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
