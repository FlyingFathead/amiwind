#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Sotha Sil's hot oil pools' own drift (OIL-POOL-SURFACE-LOOK-72, OIL-POOL-SURFACE-STATIC-72, v0.0.72).

THE ORIGINAL. A hot oil pool (meshes/i/act_hot_oil_512.nif on the activator act_hot_oil_512: 19 in Sotha Sil, Dome of
Udok, one in Sotha Sil, Central Gearworks) is a stack of flat layers, each with an NiUVController that slides its
texture over a 48 s loop: two layers of Tx_hot_oil (self-lit, emissive 1), the upper one covering the lower, drifting
diagonally two texture widths a loop, and on top Tx_oil_crust, blended over them by its alpha (source alpha, one minus
source alpha) and lit by the room, drifting one texture height a loop. OpenMW draws the slide as a texture matrix
(components/nifosg/controller.cpp UVController: the U translation negated, the V translation as it is).

THE BUILD BEFORE. The room batch (tools/chim_room_batches.py, tools/lava.py lava_texture) bakes the stack into one
64 x 64 "*lava" texture, which Quake's warp ripples: one still picture, no drift.

THIS MODULE. At image assembly, once the CHIM rooms are installed (their room maps final, after the palette overlay),
id1/world/oil.awo gives the engine (aw_oil.c) the pool's visible layers (the highest opaque one and the blended ones
over it) as 64 x 64 palette textures turned onto the room face's texture axes (the face's texture runs one texel a
Quake unit along +X and along -Y; the original's repeats every 256 units, 64 Quake units), each lit as the original
lights it in its room (its material's emissive, plus the cell's ambient light and its sunlight from the interior sun
direction: OpenMW mwrender/renderingmanager.cpp configureAmbient, tools/interior_lighting.py), the crust's alpha as a
4 x 4 ordered dither in its own texels; each layer's whole-texel offsets over the loop; and the checksums of the oil
rooms' "*lava" textures as the image's room maps hold them. With aw_oil 1 the engine composes the layers into the
pool's texture when an offset changes and draws it through Quake's turbulent warp, as Quake II's flowing warp
surfaces slide and ripple at once (d_edge.c; only the curtain's block is drawn straight). The setting's line goes
into default-game.cfg with the
image step's other settings (write_setting), before the boot configs are checked.

Kept in a module of its own: only the image step reads it (tools/build_aga.py write_oil), so a change here re-keys the
engine and image stages alone; no CHIM room or room batch unit is touched.

    python3 tools/oil_surface.py measure --data-files DIR --id1 IMAGE_ID1 --rooms CHIM_INTERIORS [--json OUT] [--png DIR]
"""
import argparse
import json
import math
from pathlib import Path
import struct
import sys

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'src'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

OIL_MODELS = ('i/act_hot_oil_512.nif',)
OIL_TABLE = 'world/oil.awo'
RECEIPT = 'oil-surface.json'
LAVA_TEXTURE = '*lava'      # tools/lava.py TEXTURE: the room maps' liquid texture

# id1/world/oil.awo (engine aw_oil_rules.c): HEAD ("AWO1", version 1, size, layers, textures, steps, 0, period ms);
# textures x <I> FNV-1a 32 of the 64 x 64 block the engine draws an oil texture from (a room map's "*lava" mip 0);
# layers, bottom first, x (size * size palette indices, CLEAR where an upper layer shows the one under it; steps x
# (<B> U, <B> V) the layer's offset in texels, 0 .. size - 1). Palette indices never name 255 or a sky bank index (the
# file is written after the palette overlay and never overlaid).
MAGIC = b'AWO1'
HEAD = struct.Struct('<4sHHHHHHI')
SIZE = 64
LAYERS_MAX = 2
TEXTURES_MAX = 16
STEPS_MAX = 256
CLEAR = 255
SCALE = 0.25                # Quake units an original unit (the room maps: point * 0.25)
AXIS_TOLERANCE = 0.02       # texels a Quake unit along an axis: within this of 1 or of 0
FLAT_TOLERANCE = 1.0        # original units: a layer's vertices lie within this of one height
BLEND_OVER = (6, 7)         # NiAlphaProperty source and destination factors: source alpha, one minus source alpha
BAYER4 = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
CONFIG_LINES = (b"// Sotha Sil's hot oil pools (OIL-POOL-SURFACE-LOOK-72): 1 the original's oil and crust drifting\n"
                b'// (id1/world/oil.awo), 0 the baked texture rippling as before (dbg oil).\naw_oil 1\n')


def _norm(model):
    name = (model or '').replace('\\', '/').casefold()
    return name[len('meshes/'):] if name.startswith('meshes/') else name


# ---------------------------------------------------------------- the pool mesh's layers

def _rgb(colour):
    return (float(colour.r), float(colour.g), float(colour.b))


def _keys(group):
    """NiUVData keys as (time, value, forward, backward) (ghostfence_effects.key_value reads them)."""
    return [(float(k.time), float(k.value), float(getattr(k, 'forward', 0.0)), float(getattr(k, 'backward', 0.0)))
            for k in group.keys]


def shape_records(raw, N):
    """{shape name: {'blend', 'emissive', 'ambient', 'diffuse', 'u', 'v', 'tiling', 'start', 'stop'}} of a NIF's
    NiTriShapes that carry an NiUVController: blend None for an opaque shape, else its NiAlphaProperty's (source,
    destination) factors; the material's colours; the controller's U and V translation keys with their tangents, its
    U and V tiling keys and its time range."""
    import io
    data = N.Data()
    data.read(io.BytesIO(raw))
    out = {}
    for block in data.blocks:
        if type(block).__name__ != 'NiTriShape':
            continue
        ctrl = block.controller
        while ctrl is not None and type(ctrl).__name__ != 'NiUVController':
            ctrl = ctrl.next_controller
        if ctrl is None or ctrl.data is None:
            continue
        name = block.name.decode('cp1252', 'replace')
        if name in out:
            raise ValueError('two scrolling shapes named %s' % name)
        row = {'blend': None, 'emissive': (0.0, 0.0, 0.0), 'ambient': (1.0, 1.0, 1.0), 'diffuse': (1.0, 1.0, 1.0)}
        for prop in block.properties or []:
            kind = type(prop).__name__ if prop is not None else ''
            if kind == 'NiAlphaProperty':
                flags = int(prop.flags)
                row['blend'] = ((flags >> 1) & 15, (flags >> 5) & 15) if flags & 1 else None
            elif kind == 'NiMaterialProperty':
                row.update(emissive=_rgb(prop.emissive_color), ambient=_rgb(prop.ambient_color),
                           diffuse=_rgb(prop.diffuse_color))
        groups = list(ctrl.data.uv_groups)
        row.update(u=_keys(groups[0]), v=_keys(groups[1]), tiling=[_keys(g) for g in groups[2:4]],
                   start=float(ctrl.start_time), stop=float(ctrl.stop_time))
        out[name] = row
    return out


def pool_layers(raw, N):
    """The scrolling layers of a pool mesh, bottom to top by height: shape_records' rows plus 'shape', 'texture', 'z'
    (mean height), 'height' (the spread of its heights) and 'points' (x, y, z, u, v rows of its vertices, placed as
    the converters place the mesh: prepare_scenery.model_geometry)."""
    import numpy as np
    from prepare_scenery import model_geometry
    from mwad.scene import unpack_geometry
    records = shape_records(raw, N)
    geometry, materials, _, _ = model_geometry(raw, N, repair_uv=True)
    vv, ff, _ = unpack_geometry(geometry)
    V = np.asarray(vv, dtype=float)
    F = np.asarray(ff, dtype=int)
    out = []
    for i, m in enumerate(materials):
        rec = records.get(m.get('source_shape'))
        if rec is None or not m.get('texture_source'):
            continue
        used = np.unique(F[F[:, 3] == i][:, :3])
        if not len(used):
            continue
        P = V[used][:, :5]
        out.append(dict(rec, shape=m['source_shape'], texture=m['texture_source'], z=float(P[:, 2].mean()),
                        height=float(np.ptp(P[:, 2])), points=P.tolist()))
    return sorted(out, key=lambda layer: layer['z'])


def visible_layers(layers):
    """(shown, covered): the layers the original shows from above, the highest opaque one and the blended ones over
    it, bottom first; and the layers under it (Tri Magma under Tri Magma01). Refuses what the engine cannot compose: no
    opaque layer, a blend other than source alpha over, more than LAYERS_MAX shown, a layer that is not flat, a tiling
    that changes."""
    opaque = [i for i, layer in enumerate(layers) if layer['blend'] is None]
    if not opaque:
        raise ValueError('hot oil: no opaque layer to draw the others over')
    shown, covered = layers[opaque[-1]:], layers[:opaque[-1]]
    for layer in shown[1:]:
        if tuple(layer['blend']) != BLEND_OVER:
            raise ValueError('hot oil: %s blends %s, not source alpha over' % (layer['shape'], layer['blend']))
    if len(shown) > LAYERS_MAX:
        raise ValueError('hot oil: %d layers shown, the engine composes %d' % (len(shown), LAYERS_MAX))
    for layer in shown:
        if layer['height'] > FLAT_TOLERANCE:
            raise ValueError('hot oil: %s is not flat (%.2f units)' % (layer['shape'], layer['height']))
        if any(abs(k[1] - 1.0) > 1e-6 for keys in layer['tiling'] for k in keys):
            raise ValueError('hot oil: %s changes its tiling' % layer['shape'])
    return shown, covered


def texel_axes(points, rotation=None, scale=1.0):
    """M (2 x 2 of -1, 0, 1, rows: texel column, texel row): the layer's texel steps for one step along the room face's
    texture axes (column: +X, row: -Y, one texel a Quake unit), from its vertices (x, y, z, u, v rows) placed by
    ROTATION and SCALE (prepare_scenery.reference_rotation; lava.footprint). Refuses a texture that is not laid one
    texel a Quake unit along those axes (a quarter turn or a mirror is fine) or not laid flat."""
    import numpy as np
    P = np.asarray(points, dtype=float)
    xyz = P[:, :3] if rotation is None else P[:, :3] @ np.asarray(rotation, dtype=float).T * float(scale)
    A = np.c_[xyz[:, 0], xyz[:, 1], np.ones(len(P))]
    rows = []
    for column in (3, 4):
        coef, *_ = np.linalg.lstsq(A, P[:, column], rcond=None)
        if np.abs(A @ coef - P[:, column]).max() > 1e-3:
            raise ValueError('hot oil: the texture is not laid flat on the layer')
        # texel = SIZE * (a x + b y + c) with x = column / SCALE, y = -row / SCALE
        rows.append([SIZE * coef[0] / SCALE, -SIZE * coef[1] / SCALE])
    M = [[int(round(v)) for v in row] for row in rows]
    if (any(abs(v - round(v)) > AXIS_TOLERANCE for row in rows for v in row) or
            sorted(abs(v) for row in M for v in row) != [0, 0, 1, 1] or abs(M[0][0] * M[1][1] - M[0][1] * M[1][0]) != 1):
        raise ValueError('hot oil: the texture is not one texel a Quake unit along the face axes: %s' %
                         [[round(v, 3) for v in row] for row in rows])
    return M


def loop_steps(layers, period):
    """The table's steps over the loop: one for every texel the fastest layer travels along an axis (at most
    STEPS_MAX), so no layer moves more than a texel from one step to the next."""
    from ghostfence_effects import key_value
    travel = 0.0
    for layer in layers:
        for keys in (layer['u'], layer['v']):
            values = [key_value(keys, layer['start'] + period * i / 1024) for i in range(1025)]
            travel = max(travel, SIZE * sum(abs(b - a) for a, b in zip(values, values[1:])))
    return max(1, min(STEPS_MAX, int(math.ceil(travel - 1e-6))))


def motion(layer, M, period, steps):
    """steps x (U, V) of LAYER: its keys (ghostfence_effects.key_value: OpenMW's Hermite) at each step of the loop as
    the texture matrix moves the texture (U negated, V as it is), turned onto the face's axes (M's transpose), in whole
    texels mod SIZE, a half texel rounded up (a layer moving a texel every second step moves on every second step).
    out[y][x] = layer[(y + V) mod SIZE][(x + U) mod SIZE]."""
    from ghostfence_effects import key_value
    rows = []
    for k in range(steps):
        t = layer['start'] + period * k / steps
        w = (-SIZE * key_value(layer['u'], t), SIZE * key_value(layer['v'], t))
        du = M[0][0] * w[0] + M[1][0] * w[1]
        dv = M[0][1] * w[0] + M[1][1] * w[1]
        rows.append((math.floor(du + 0.5 + 1e-9) % SIZE, math.floor(dv + 0.5 + 1e-9) % SIZE))
    return rows


# ---------------------------------------------------------------- light and texels

def room_light(ambi):
    """The cell's light as the original lights a flat upward face without lamps: (ambient, sunlight x its cosine from
    the interior sun direction), RGB 0..1 each (OpenMW renderingmanager.cpp configureAmbient: the AMBI ambient colour
    as the ambient light, its sunlight colour as a directional light from tools/interior_lighting.py
    INTERIOR_SUN_DIRECTION)."""
    from interior_lighting import INTERIOR_SUN_DIRECTION
    cos = max(0.0, float(INTERIOR_SUN_DIRECTION[2]))
    return [c / 255.0 for c in ambi['ambient']], [c / 255.0 * cos for c in ambi['sunlight']]


def layer_light(layer, light):
    """LAYER's colour factor per channel in that LIGHT (room_light): emissive + ambient x the material's ambient +
    sunlight x the material's diffuse, at most 1 (fixed-function lighting; a self-lit layer is at its texture's
    colour)."""
    ambient, sun = light
    return [min(1.0, e + a * ma + s * md) for e, a, ma, s, md in
            zip(layer['emissive'], ambient, layer['ambient'], sun, layer['diffuse'])]


def nearest(palette, rgb, exclude):
    """Palette indices nearest each RGB row (N x 3, 0..255), never one of EXCLUDE."""
    import numpy as np
    pal = np.frombuffer(bytes(palette[:768]), np.uint8).reshape(256, 3).astype(float)
    d = ((np.asarray(rgb, dtype=float)[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
    d[:, list(exclude)] = np.inf
    return d.argmin(axis=1).astype(np.uint8)


def layer_texels(rgba, M, factor, bottom, palette, exclude):
    """(SIZE x SIZE palette indices, report) of one layer on the face's axes: its texture averaged down to SIZE (an
    upper layer's colour weighted by its alpha), turned by M, times FACTOR (layer_light), the nearest palette entry
    that is not one of EXCLUDE; an upper layer shows where its alpha passes the 4 x 4 ordered dither in its own texels
    (CLEAR elsewhere), the BOTTOM one everywhere."""
    import numpy as np
    from PIL import Image
    img = Image.fromarray(np.asarray(rgba, dtype=np.uint8)).convert('RGBA')
    f = max(1, img.width // SIZE)
    if img.size != (SIZE * f, SIZE * f):
        img = img.resize((SIZE * f, SIZE * f), Image.Resampling.LANCZOS)
    a = np.asarray(img, dtype=float) / 255.0

    def down(x):
        return x.reshape(SIZE, f, SIZE, f, -1).mean(axis=(1, 3))
    alpha = down(a[:, :, 3:4])
    if bottom:
        rgb = down(a[:, :, :3])
    else:
        rgb = np.where(alpha > 1e-9, down(a[:, :, :3] * a[:, :, 3:4]) / np.maximum(alpha, 1e-9), down(a[:, :, :3]))
    ry, cx = np.mgrid[0:SIZE, 0:SIZE]
    col = (M[0][0] * cx + M[0][1] * ry) % SIZE
    row = (M[1][0] * cx + M[1][1] * ry) % SIZE
    rgb = np.clip(rgb[row, col] * 255.0 * np.asarray(factor, dtype=float), 0, 255)
    alpha = alpha[row, col, 0]
    idx = nearest(palette, rgb.reshape(-1, 3), exclude).reshape(SIZE, SIZE)
    shown = np.ones((SIZE, SIZE), dtype=bool)
    if not bottom:
        shown = alpha > (np.asarray(BAYER4, dtype=float)[ry & 3, cx & 3] + 0.5) / 16.0
        idx = np.where(shown, idx, CLEAR).astype(np.uint8)
    report = {'shown_share': round(float(shown.mean()), 3), 'colours': int(len(np.unique(idx[shown]))),
              'mean_rgb': [round(float(v), 1) for v in rgb[shown].mean(axis=0)] if shown.any() else None}
    return idx.astype(np.uint8).tobytes(), report


# ---------------------------------------------------------------- the table

def table_bytes(hashes, layers, steps, period_ms):
    """The AWO1 table: HASHES (FNV-1a of the oil textures' blocks), LAYERS [(texels, motion rows)] bottom first."""
    if not 1 <= len(layers) <= LAYERS_MAX or len(hashes) > TEXTURES_MAX or not 1 <= steps <= STEPS_MAX:
        raise ValueError('hot oil table out of bounds')
    head = HEAD.pack(MAGIC, 1, SIZE, len(layers), len(hashes), steps, 0, period_ms)
    body = b''.join(struct.pack('<I', h) for h in hashes)
    for texels, rows in layers:
        if len(texels) != SIZE * SIZE or len(rows) != steps:
            raise ValueError('hot oil layer of the wrong shape')
        body += bytes(texels) + bytes(v for row in rows for v in row)
    return head + body


def read_table(raw):
    """The parts of an AWO1 table (tests, the compose's Python twin)."""
    magic, version, size, nlayers, ntextures, steps, reserved, period_ms = HEAD.unpack_from(raw, 0)
    if magic != MAGIC or version != 1 or size != SIZE or reserved:
        raise ValueError('Not a hot oil table')
    at = HEAD.size
    hashes = list(struct.unpack_from('<%dI' % ntextures, raw, at))
    at += 4 * ntextures
    layers = []
    for _ in range(nlayers):
        texels = raw[at:at + SIZE * SIZE]
        at += SIZE * SIZE
        rows = [(raw[at + 2 * k], raw[at + 2 * k + 1]) for k in range(steps)]
        at += 2 * steps
        layers.append({'texels': texels, 'motion': rows})
    if at != len(raw):
        raise ValueError('Hot oil table has the wrong shape')
    return {'hashes': hashes, 'layers': layers, 'steps': steps, 'period_ms': period_ms}


def step_at(table, t_ms):
    """The engine's AW_OilStep: the loop's share of T_MS in whole steps."""
    return (t_ms % table['period_ms']) * table['steps'] // table['period_ms']


def compose(table, step):
    """The composed pool texture (SIZE x SIZE palette indices) of STEP: the engine's AW_OilCompose (aw_oil_rules.c),
    the bottom layer at its offset, each upper layer laid over it where it is not CLEAR."""
    out = bytearray(SIZE * SIZE)
    mask = SIZE - 1
    for n, layer in enumerate(table['layers']):
        du, dv = layer['motion'][step]
        src = layer['texels']
        for y in range(SIZE):
            row = ((y + dv) & mask) * SIZE
            for x in range(SIZE):
                p = src[row + ((x + du) & mask)]
                if not n or p != CLEAR:
                    out[y * SIZE + x] = p
    return bytes(out)


def make_table(pools, palette, hashes, exclude=None):
    """(AWO1 bytes, report) of POOLS (oil_pools: the mesh's layers with their textures, the references, the cells'
    light) for the oil textures HASHES, quantized to PALETTE without 255 and the sky bank (EXCLUDE to override)."""
    from collections import Counter
    if exclude is None:
        from sky_palette_overlay import BANK
        exclude = (CLEAR,) + tuple(sorted(BANK))
    shown, covered = visible_layers(pools['layers'])
    periods = {round(layer['stop'] - layer['start'], 4) for layer in shown}
    if len(periods) != 1 or min(periods) <= 0:
        raise ValueError('hot oil: the layers loop over %s seconds, not one period' % sorted(periods))
    period = periods.pop()
    # the face axes of each reference's placement; the most common one is drawn (every pool of the game is unturned)
    turns = Counter()
    for ref in pools['references']:
        turns[tuple(tuple(tuple(row) for row in texel_axes(layer['points'], ref.get('rotation'), ref.get('scale', 1.0)))
                    for layer in shown)] += 1
    axes, drawn = turns.most_common(1)[0] if turns else (
        tuple(tuple(tuple(row) for row in texel_axes(layer['points'])) for layer in shown), 0)
    # the light of the room holding the most pools (Dome of Udok); the others' light is listed
    cells = pools['cells']
    lit = max(sorted(cells), key=lambda name: cells[name]) if cells else None
    ambi = pools['light'].get(lit) if lit else None
    light = room_light(ambi) if ambi else ([0.0] * 3, [0.0] * 3)
    steps = loop_steps(shown, period)
    layers, reports = [], []
    for n, (layer, M) in enumerate(zip(shown, axes)):
        factor = layer_light(layer, light)
        texels, rep = layer_texels(layer['rgba'], M, factor, n == 0, palette, exclude)
        rows = motion(layer, M, period, steps)
        layers.append((texels, rows))
        reports.append(dict(rep, shape=layer['shape'], texture=layer['texture'], axes=[list(r) for r in M],
                            light=[round(v, 4) for v in factor], blend=layer['blend'],
                            motion_every_16=rows[::16]))
    hashes = sorted(set(hashes))
    raw = table_bytes(hashes, layers, steps, int(round(period * 1000)))
    report = {'model': pools['model'], 'references': len(pools['references']), 'cells': cells,
              'exterior_references': pools.get('exterior', 0),
              'light': {'cell': lit, 'ambi': ambi, 'others': {k: v for k, v in pools['light'].items() if v != ambi},
                        'rule': 'emissive + AMBI ambient x material ambient + AMBI sunlight x material diffuse x '
                                'the interior sun cosine (no lamps)'},
              'drawn_turn_references': drawn, 'other_turns': sum(turns.values()) - drawn,
              'covered_layers': [layer['shape'] for layer in covered], 'layers': reports, 'steps': steps,
              'period_s': period, 'textures': ['%08x' % h for h in hashes], 'bytes': len(raw)}
    return raw, report


# ---------------------------------------------------------------- the game data and the image

def cell_ambi(data_files, names_by_master):
    """{cell name: {'ambient', 'sunlight', 'fog', 'fog_density'}} of the named cells (AMBI), the last master's record
    winning. names_by_master: {master: {cell names}}."""
    from mwad.audit import records, subrecords
    from mwad.paths import child_ci
    out = {}
    for master, names in names_by_master.items():
        wanted = [n.encode('cp1252') for n in names]
        raw = child_ci(Path(data_files), master).read_bytes()
        for tag, _flags, payload in records(raw):
            if tag != 'CELL' or not any(n in payload for n in wanted):
                continue
            name = ambi = None
            for key, value in subrecords(payload):
                if key == 'NAME' and name is None:
                    name = value.split(b'\0')[0].decode('cp1252', 'replace')
                elif key == 'AMBI' and ambi is None:
                    ambi = value
                elif key == 'FRMR':
                    break
            if name in names and ambi is not None and len(ambi) >= 16:
                out[name] = {'ambient': list(ambi[0:3]), 'sunlight': list(ambi[4:7]), 'fog': list(ambi[8:11]),
                             'fog_density': round(struct.unpack_from('<f', ambi, 12)[0], 4)}
    return out


def oil_cells(data_files):
    """(model, references, {cell: pools}, {master: {cells}}, exterior references) of the game masters: the objects whose
    model is one of OIL_MODELS and where they stand (editor_markers.read_masters, read once per data folder)."""
    from editor_markers import read_masters
    _, objects, _, _, cells = read_masters(data_files, with_cells=True)
    oil = {k: _norm(v['model']) for k, v in objects.items() if _norm(v['model']) in OIL_MODELS}
    refs, counts, masters, exterior, models = [], {}, {}, 0, set()
    for master, cell in cells:
        for r in cell['refs']:
            if r.get('deleted') or r.get('id', '').casefold() not in oil:
                continue
            if not cell['flags'] & 1:
                exterior += 1
                continue
            models.add(oil[r['id'].casefold()])
            refs.append({'cell': cell['name'], 'number': r.get('number'), 'scale': r.get('scale', 1.0),
                         'rotation_radians': r.get('rotation_radians', [0.0, 0.0, 0.0])})
            counts[cell['name']] = counts.get(cell['name'], 0) + 1
            masters.setdefault(master, set()).add(cell['name'])
    if len(models) > 1:
        raise ValueError('hot oil: pools of %d models, the table holds one: %s' % (len(models), sorted(models)))
    return (models.pop() if models else None), refs, counts, masters, exterior


def oil_pools(data_files, cells=None):
    """Everything make_table reads from the game data, or None without an oil pool: the model, its layers (with
    their RGBA textures), the references (with their rotation), the pools by cell and the cells' AMBI. CELLS: the
    result of oil_cells when it was read already."""
    from mwad.archives import layered_bsa
    from npc_geometry import Assets
    from prepare_scenery import nif_reader, reference_rotation
    data_files = Path(data_files)               # the image step's option may be text
    model, refs, counts, masters, exterior = cells or oil_cells(data_files)
    if model is None:
        return None
    assets = Assets(data_files, layered_bsa(data_files))
    layers = pool_layers(assets.read('meshes/' + model), nif_reader())
    for layer in layers:
        layer['rgba'] = assets.texture(layer['texture'])
    for ref in refs:
        ref['rotation'] = reference_rotation(ref).tolist()
    return {'model': model, 'layers': layers, 'references': refs, 'cells': counts,
            'light': cell_ambi(data_files, masters), 'exterior': exterior}


def room_textures(id1, rooms_out, cells):
    """[{cell, room, fnv | note}] of the oil CELLS: the checksum (ghostfence_effects.fnv1a) of the 64 x 64 mip 0 of
    the "*lava" texture in each one's room map in the image (rooms_out/chim-rooms-receipt.json names the room of a
    cell; id1/maps/<room>.chim or .bsp), or why there is none."""
    from chim.interior import miptex_named
    from ghostfence_effects import fnv1a
    from map_files import map_files
    receipt = Path(rooms_out) / 'chim-rooms-receipt.json' if rooms_out else None
    rows = json.loads(receipt.read_text(encoding='utf-8')) if receipt and receipt.is_file() else {}
    rooms = {r['cell']: r['room'] for key in ('rooms', 'kept_room_maps') for r in rows.get(key, [])
             if r.get('cell') and r.get('room')}
    out = []
    for cell in sorted(cells):
        room = rooms.get(cell)
        if room is None:
            out.append({'cell': cell, 'note': 'no CHIM room of this image'})
            continue
        paths = map_files(Path(id1) / 'maps', room)
        if not paths:
            out.append({'cell': cell, 'room': room, 'note': 'no room map in this image'})
            continue
        mt = miptex_named(paths[-1].read_bytes(), (LAVA_TEXTURE,)).get(LAVA_TEXTURE)
        if mt is None:
            out.append({'cell': cell, 'room': room, 'note': 'no %s texture in its room map' % LAVA_TEXTURE})
            continue
        w, h, o0 = struct.unpack_from('<III', mt, 16)
        if (w, h) != (SIZE, SIZE) or o0 < 40 or o0 + SIZE * SIZE > len(mt):
            raise ValueError('hot oil: %s %s is %dx%d at %d, not %d square' % (paths[-1].name, LAVA_TEXTURE, w, h, o0,
                                                                              SIZE))
        out.append({'cell': cell, 'room': room, 'map': paths[-1].name, 'fnv': fnv1a(mt[o0:o0 + SIZE * SIZE])})
    return out


def write_setting(id1):
    """The image step's settings part (tools/build_aga.py, beside the Ghostfence's): aw_oil 1 at the end of
    id1/default-game.cfg (before the boot configs are checked). Returns the line."""
    path = Path(id1) / 'default-game.cfg'
    if path.is_file():
        raw = path.read_bytes()
        path.write_bytes(raw + (b'' if raw.endswith(b'\n') else b'\n') + CONFIG_LINES)
    return 'aw_oil 1'


def write(args, id1, out):
    """The image tail's part (tools/build_aga.py write_oil, after the CHIM rooms are installed): id1/world/oil.awo
    when the image holds an oil room, and the receipt OUT/oil-surface.json. Returns the receipt."""
    id1, out = Path(id1), Path(out)
    receipt = {'format': 'AmiWind hot oil surface 1', 'config': 'aw_oil 1 (default-game.cfg, write_setting)'}
    data = getattr(args, 'data_files', None)
    if data:
        cells = oil_cells(data)
        rooms = room_textures(id1, getattr(args, 'chim_interiors', None), cells[2])
        receipt['rooms'] = [dict(r, fnv='%08x' % r['fnv']) if 'fnv' in r else r for r in rooms]
        hashes = [r['fnv'] for r in rooms if 'fnv' in r]
        if hashes:
            raw, receipt['table'] = make_table(oil_pools(data, cells), (id1 / 'gfx/palette.lmp').read_bytes(), hashes)
            (id1 / 'world').mkdir(parents=True, exist_ok=True)
            (id1 / OIL_TABLE).write_bytes(raw)
        else:
            receipt['table'] = {'note': 'no oil room map in this image: no table'}
    (out / RECEIPT).write_text(json.dumps(receipt, indent=1, default=str) + '\n', encoding='utf-8', newline='\n')
    t = receipt.get('table') or {}
    print('Hot oil: %s' % ('%d bytes, %d layers, %d steps over %ss, %d room texture(s), lit as %s' % (
        t['bytes'], len(t['layers']), t['steps'], t['period_s'], len(t['textures']), t['light']['cell'])
        if t.get('bytes') else t.get('note', 'no game data: no table')), flush=True)
    return receipt


def early_layers(context):
    """The early check 'hot-oil-layers' (tools/build_preflight.py EARLY_CHECKS, phase inputs; tools/finalize_checks.py
    write_oil): the pool mesh turned into the table's layers, face axes, light and motion from the game data alone, as
    the image step's write does at its end with the room maps, so a mesh the engine cannot compose stops a build in its
    first minute instead of in the image step. The room maps' checksums need the rooms the image installs: not tried
    here. [problem]; nothing without game data or without an oil pool."""
    data = getattr(context, 'data_files', None)
    if not data:
        return []
    try:
        pools = oil_pools(data)
        if pools is not None:
            make_table(pools, bytes(v for i in range(256) for v in (i, i, i)), [])
    except ValueError as exc:
        return ['%s; the image step would stop on it (tools/oil_surface.py write, the hot oil pools)' % exc]
    return []


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    m = sub.add_parser('measure', help='the table of an image, printed (read only; PNGs of the composed pool with --png)')
    m.add_argument('--data-files', type=Path, required=True)
    m.add_argument('--id1', type=Path, required=True, help="an image's id1 (its maps and gfx/palette.lmp)")
    m.add_argument('--rooms', type=Path, help='the CHIM interiors stage (chim-rooms-receipt.json)')
    m.add_argument('--json', type=Path)
    m.add_argument('--png', type=Path, help='a folder for the composed pool at 0, 12, 24 and 36 s')
    a = ap.parse_args(argv)
    palette = (a.id1 / 'gfx/palette.lmp').read_bytes()
    cells = oil_cells(a.data_files)
    rooms = room_textures(a.id1, a.rooms, cells[2])
    result = {'rooms': [dict(r, fnv='%08x' % r['fnv']) if 'fnv' in r else r for r in rooms]}
    pools = oil_pools(a.data_files, cells)
    if pools is not None:
        raw, result['table'] = make_table(pools, palette, [r['fnv'] for r in rooms if 'fnv' in r])
        table = read_table(raw)
        if a.png:
            import numpy as np
            from PIL import Image
            a.png.mkdir(parents=True, exist_ok=True)
            pal = np.frombuffer(palette[:768], np.uint8).reshape(256, 3)
            for seconds in (0, 12, 24, 36):
                block = np.frombuffer(compose(table, step_at(table, seconds * 1000)), np.uint8).reshape(SIZE, SIZE)
                Image.fromarray(pal[np.tile(block, (2, 2))]).resize((512, 512), Image.Resampling.NEAREST).save(
                    a.png / ('oil_table_%02ds.png' % seconds))
    text = json.dumps(result, indent=1, default=str)
    if a.json:
        a.json.write_text(text + '\n', encoding='utf-8', newline='\n')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
