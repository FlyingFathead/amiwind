# SPDX-License-Identifier: GPL-3.0-only
"""CHIM builder for one converted town's exterior (format 0.2: Balmora's 3 x 3 cell frame).

From your own Morrowind files, with the legacy converter's source stage and
geometry functions (one shared implementation):

1. source: import_town.collect (audit of the town's cells, every placed
   static exported to the scenery archive), the town's visual profiles;
2. units, each fingerprinted, cached and built in parallel (chim.units):
   meshes (prepare_mesh_bsp._prepare_model), model variants (mesh, scale,
   tilt, flattening and visual offset: the legacy variant key without
   lighting; _prepare_placement and the CHIM model writer), textures, chunk
   terrain, visibility rows;
3. chim.world writes the index, the frame file and the sector files; chim-source.json records what
   the validator must find (every placement, the ground heights, the doors).

Nothing derived from your files is part of this repository.
"""
import hashlib
import json
import math
import os
import shutil
import struct
import time
from pathlib import Path

import numpy as np

from chim import BUILDER, CHIM_VERSION, FORMAT_VERSION
from chim.terrain import TERRAIN_LIGHT, WATER_LEVEL, chunk_ceiling, frame_ceiling, terrain_unit
from chim.texfx import apply_effects, load_effect
from chim.units import Timer, UnitCache, content_key, fingerprint, result_key, run_units
from chim.world import build_frames, write_json


def _log(msg):
    print('[chim] ' + msg, flush=True)


def wad_lumps(wad):
    """{name: data} of a WAD2 file (prepare_quake.wad)."""
    magic, count, table = struct.unpack_from('<4sii', wad)
    if magic != b'WAD2':
        raise ValueError('Not a WAD2 file')
    out = {}
    for i in range(count):
        pos, disk, size, kind, comp, _, name = struct.unpack_from('<iiiBBH16s', wad, table + 32 * i)
        out[name.split(b'\0')[0].decode('ascii')] = wad[pos:pos + disk]
    return out


# local units: placements of wider models are cut by chunk (chim.cut). 0 = off by default until the cut is
# measured on Balmora and Seyda Neen (their rings have little headroom); an area turns it on with its
# settings (cut_models_over, e.g. 512: district-size bodies such as the Vivec cantons).
CUT_MODELS_OVER = 0.0
# Meshes the large-model cut keeps whole even when they are wider than cut_models_over: variant name prefixes
# (the mesh path without 'meshes/'). Project decision 2026-10-10 (Vivec M3): flora stays whole until tiling it is
# measured (24 wide trees and 31 parasols around Vivec). An area may set its own list (cut_keep_whole).
CUT_KEEP_WHOLE = ('f/flora_',)
# Area config keys of the cut (config/<town>.json): the area's own value unless the build names one for every
# area (chim_build --cut-models-over).
# detail_budget: a named per-mesh triangle budget (config/chim-detail-budgets.json) as an area setting, so one area
# (all of Vivec in one frame: 'vivec-deep') takes it and the others stay whole; the build-wide --detail-budget wins
AREA_CUT_KEYS = ('cut_models_over', 'cut_mode', 'cut_keep_whole', 'detail_budget', 'clip_to_terrain', 'draw_tiles')
# Draw tiles for named models (PRISON-SHIP-POLY-COLLISION-65): {variant name prefix: grain}. A listed model is stored
# as the large-model cut's tiles (mode tiles: every face and convex piece whole in the tile of its centre, at the
# listed grain in the model's own frame), whatever its width, so the engine's per-model frustum test leaves out the
# parts behind the view. Empty by default (nothing changes); the builder option --chim-draw-tiles on sets
# DRAW_TILES_ON: the Seyda Neen ship (one model, in view at every heading from its deck) and the silt strider, at a
# 128 grain (measured offline from the deck and the pier, docs/SHIP_INTERIOR.md). It re-keys their tile units only.
DRAW_TILES_ON = {'x/ex_de_ship@': 128.0, 'r/siltstrider@': 128.0}   # '@': the mesh itself, not ex_de_ship_door


def draw_tile_grain(variant, draw_tiles):
    """The draw-tile grain of a variant (its name starts with a key of draw_tiles), or None."""
    if not draw_tiles or variant.get('over_budget'):
        return None
    name = str(variant.get('name', '')).lower()
    for prefix, grain in sorted(draw_tiles.items()):
        if name.startswith(prefix.lower()) and float(grain) > 0:
            return float(grain)
    return None


def cut_candidate(variant, cut_over, keep_whole=CUT_KEEP_WHOLE):
    """True when the large-model cut stores this variant in pieces: wider than cut_over (local units) and not
    named by keep_whole."""
    if cut_over <= 0 or max(variant['hi'][0] - variant['lo'][0], variant['hi'][1] - variant['lo'][1]) <= cut_over:
        return False
    if variant.get('over_budget'):
        return False            # no whole image to cut: frame_input tiles it to fit (chim.budget_tiles)
    return not str(variant.get('name', '')).lower().startswith(tuple(p.lower() for p in keep_whole))


def area_cut_settings(area_settings, settings_override):
    """The frame settings of one area: the build-wide settings with the area's own cut keys added where the
    build does not set them."""
    out = dict(settings_override or {})
    for key in AREA_CUT_KEYS:
        if key in (area_settings or {}) and key not in out:
            out[key] = area_settings[key]
    return out
# Worker count, unit cache hits and wall time of a CHIM build (a diagnostic, build_cache.DIAGNOSTIC_NAMES).
TIMING_FILE = 'chim-timing.json'


def variant_name(model, key):
    """Readable unique name: mesh, scale, tilt (and yaw when tilted), flattening, visual offset."""
    stem = model['source'].replace('\\', '/')
    stem = stem[len('meshes/'):] if stem.startswith('meshes/') else stem
    stem = stem[:-4] if stem.lower().endswith('.nif') else stem
    _, scale, r0, r1, *rest = key[:-2]
    name = '%s@s%g' % (stem.lower(), scale)
    if r0 or r1 or rest:
        name += '@t%.6g,%.6g' % (r0, r1) + (',%.6g' % rest[0] if rest else '')
    if key[-2]:
        name += '@f%g' % key[-2]
    if any(key[-1]):
        name += '@v%g,%g,%g' % key[-1]
    return name


def variant_key(ref):
    """The legacy variant identity without lighting (prepare_mesh_bsp placement groups)."""
    from prepare_mesh_bsp import _instance_key
    from visual_offsets import visual_key
    return (*_instance_key(ref, None), round(ref.get('_flatten_shift', 0), 5), visual_key(ref))


def sky_bank_textures(textures, palette):
    """Every texture's pixels moved off the sky bank (sky_palette_overlay.remap_miptex), as the image's
    sky overlay moves the region maps' pixels before it repaints those palette entries as sky colours
    (CHIM-TEXTURE-SPECKS-33: left on them, CHIM texels showed as bright specks). Applied when the
    palette passes the overlay's own guard (each banked colour within two units of its replacement),
    so the translation never changes a colour visibly, banked image or not."""
    from sky_palette_overlay import bank_safe, remap_miptex
    if not bank_safe(palette):
        return textures
    return {k: dict(v, miptex=remap_miptex(v['miptex'])) for k, v in textures.items()}


def texture_source(texture_records, key):
    """The source texture path of a model texture key (('model', texture index, size, diffuse, glow);
    flattened panels have 'flatten' for the index), else None: texture effects (chim.texfx) match their
    targets against it."""
    if len(key) > 1 and isinstance(key[1], int) and 0 <= key[1] < len(texture_records):
        return texture_records[key[1]].get('source')
    return None


def mesh_unit(task):
    """prepare_mesh_bsp._prepare_model as a unit worker (the prepared mesh only)."""
    from prepare_mesh_bsp import _prepare_model
    return _prepare_model(task)[1]


# Fields of a scenery-index record that describe where the stage stored a mesh, not what it is: archive
# offsets and positions in the stage's texture list. A unit key never includes them, so the same mesh from
# two source stages (two towns, two CHIMport cells) is one unit (CHIM-UNIT-FP-SOURCE-LAYOUT-33).
LAYOUT_KEYS = ('offset',)


def canonical_materials(materials, texture_records):
    """A model's materials with each texture_index replaced by that texture's content hash."""
    out = []
    for m in materials:
        m = dict(m)
        ti = m.pop('texture_index', None)
        m['texture'] = texture_records[ti].get('sha256') if ti is not None else None
        out.append(m)
    return out


def canonical_model(model, texture_records):
    """A scenery-index model record by content: no archive offsets, textures by content hash."""
    m = {k: v for k, v in model.items() if k not in LAYOUT_KEYS and not k.startswith('_')}
    m['materials'] = canonical_materials(model['materials'], texture_records)
    if 'textures' in m:
        m['textures'] = [texture_records[i].get('sha256') for i in m['textures']]
    if isinstance(m.get('collision'), dict):
        m['collision'] = {k: v for k, v in m['collision'].items() if k not in LAYOUT_KEYS}
    return m


HULL_SURFACE_TABLE = Path(__file__).resolve().parents[2] / 'config/collision-hull-surface.json'


def hull_surface_table(path=HULL_SURFACE_TABLE):
    """The meshes whose convex pieces keep their source surface (hull_surface_loss; CHIM-VIVEC-DOCK-WALKWAY-43): the
    measured table, source paths in lower case."""
    from mesh_tables import tracked      # each cached result keys the rows it reads (BUILD-KEY-MESH-TABLE-WHOLE-54)
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return tracked({m.replace(chr(92), '/').casefold() for m in data['meshes']}, path)


def hull_surface_recipe_table(path=HULL_SURFACE_TABLE):
    """{visual recipe: meshes} that keep their source surface only where a cell's visual recipe reduces them (config
    recipe_meshes; CHIM-HULL-SURFACE-RESURVEY-48: ex_de_ship under the Telvanni coast recipe), source paths in lower
    case."""
    from mesh_tables import tracked
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return {r: tracked({m.replace(chr(92), '/').casefold() for m in ms}, path)
            for r, ms in data.get('recipe_meshes', {}).items()}


def hull_surface_known(path=HULL_SURFACE_TABLE):
    """The measured meshes the collision surface gate does not fail: still over a step with the rule (another converter
    path), each with its depth and reason (config known_over_step)."""
    from mesh_tables import tracked
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    return tracked({m.replace(chr(92), '/').casefold() for m in data.get('known_over_step', {})}, path)


def hull_surface_unit(task):
    """How far a mesh's walkable collision surface lies outside its prepared convex pieces
    (mesh_geometry.surface_loss_depth; a pool worker): task (archive path, scenery index record, pieces[, removed]).
    removed: the collision triangles stair collision method 1 replaced by its stairway mesh (lod
    'stair_removed_triangles', stair_mesh.mesh_unit_stair): not walked, so not measured; the stair check is their gate
    (CHIM-HULL-SURFACE-RESURVEY-48: the removed treads of ex_hlaalu_b_06 counted 64 units deep)."""
    from mesh_geometry import surface_loss_depth
    from mwad.scene import read_asset, unpack_geometry
    archive, model, pieces, *rest = task
    removed = rest[0] if rest else ()
    if not pieces:
        return 0.
    with Path(archive).open('rb') as stream:
        v, f, _ = unpack_geometry(read_asset(stream, model.get('collision') or model))
    f = np.array(f)
    if len(removed):
        f = np.delete(f, np.asarray(removed, int), axis=0)
    return surface_loss_depth(np.array(v, float), f, [(np.asarray(p, float), None, i, e) for p, _, i, e in pieces])


def hull_surface_gate(area, models, prepared, mesh_fps, archive, mode, jobs, cache):
    """The collision surface gate (CHIM-VIVEC-DOCK-WALKWAY-43): every prepared CHIM mesh's walkable collision surface
    lies within a step (STEP_HEIGHT) of its convex pieces, else the player sinks into it and the next edge is a step
    too high (the Vivec canton docks: 18.7 units). A unit per mesh, keyed by its mesh unit. A mesh over the step fails
    the build, named with its depth; the fix is its row in config/collision-hull-surface.json. Mode 'extremes' (the
    method before, A/B tests) reports the meshes without failing."""
    from player_hull import STEP_HEIGHT
    order = sorted(prepared)
    items = [(fingerprint('hull-surface', mesh_fps[mi], 'surface-loss-v2'),
              (str(models[mi].get('_archive') or archive), models[mi], prepared[mi][3],
               tuple((prepared[mi][4] or {}).get('stair_removed_triangles', ())))) for mi in order]
    depths = run_units('hull-surface', items, hull_surface_unit, jobs, cache)
    # the visible-tread rule replaces an authored ramp over a visible flight by the flight on purpose
    # (mesh_geometry.clear_visible_treads): the ramp's surface is not walked, so it is not measured
    replaced = {mi for mi in order if 'visible plates' in str((prepared[mi][4] or {}).get('collision', ''))
                and ' 0 ramp plates' not in str(prepared[mi][4].get('collision', ''))}
    # the measured meshes still over a step with the rule (another converter path; config known_over_step)
    known = hull_surface_known()
    over = sorted(((round(d, 2), models[mi]['source']) for mi, d in zip(order, depths)
                   if d > STEP_HEIGHT and mi not in replaced
                   and models[mi]['source'].replace(chr(92), '/').casefold() not in known), reverse=True)
    print('[chim] %s: collision surface gate: %d meshes (%d with ramps the visible-tread rule replaced, not measured; '
          '%d known), %d with walkable collision more than a step (%.1f) over the pieces%s' % (
              area, len(order), len(replaced), len(known), len(over), STEP_HEIGHT,
              ''.join('; %s %.2f' % (m, d) for d, m in over)), flush=True)
    if over and mode != 'extremes':
        raise ValueError('%s: collision surface gate: walkable collision more than %.1f units under the convex pieces '
                         '(CHIM-VIVEC-DOCK-WALKWAY-43; add the mesh to config/collision-hull-surface.json): %s'
                         % (area, STEP_HEIGHT, ', '.join('%s %.2f' % (m, d) for d, m in over)))
    return over


def mesh_units_with_method2(kind, items, worker, jobs, cache):
    """run_units, with the method-2 meshes of the plain 'mesh' pass on their own unit kind and worker
    (model_method2.run_mesh_units, MODEL-REPLACEMENT-OBJ-67) and the meshes whose profile has floor_room on their
    floor-room kind and worker (floor_room.unit_kind, floor_room.WORKERS; BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75);
    every other mesh and every other kind as run_units."""
    floor = [i for i, (_, task) in enumerate(items) if task[2].get('floor_room') is not None] \
        if kind in ('mesh', 'mesh-stair') else []
    if floor:
        from floor_room import unit_kind as floor_kind, WORKERS
        chosen = set(floor)
        rest = [i for i in range(len(items)) if i not in chosen]
        out = [None] * len(items)
        floor_kind_ = floor_kind(items[floor[0]][1][2], kind)
        for i, result in zip(floor, run_units(floor_kind_, [items[i] for i in floor], WORKERS[floor_kind_], jobs,
                                              cache)):
            out[i] = result
        if rest:
            for i, result in zip(rest, mesh_units_with_method2(kind, [items[i] for i in rest], worker, jobs, cache)):
                out[i] = result
        return out
    if kind == 'mesh':
        from model_method2 import run_mesh_units
        return run_mesh_units(items, worker, jobs, cache, kind)
    return run_units(kind, items, worker, jobs, cache)


def stored_units(cache, kind, keys):
    """True when CACHE holds a KIND unit for every one of KEYS, under the key itself or a form run_units falls back to
    (its reader-code and previous forms), judged by the stored file (for chim.units.PooledUnitCache also the storage
    pool's key) alone, without reading the unit or counting a reuse: a scheduling hint only (gated_mesh_units DEFER,
    CHIM-LONG-UNITS-SIDE-BY-SIDE-67); a unit found here that then cannot be read is made where it is needed, as
    before. False for a cache without a folder."""
    if getattr(cache, 'folder', None) is None:
        return False
    index = getattr(cache, '_index', None)
    for key in keys:
        forms = [k for k in (key, getattr(key, 'reader_code', None), getattr(key, 'previous', None)) if k]
        if not any(cache._path(kind, k).is_file() or (index is not None and index(kind).lookup(k) is not None)
                   for k in forms):
            return False
    return True


def gated_mesh_units(area, items, flight_meshes, models, archive, mode, jobs, cache, run=None, gate=None, defer=None):
    """(prepared, mesh_fps) of an area's meshes, each set behind the collision surface gate as soon as it is made (fail
    fast, CHIM-MESH-STAIR-UNIT-SLOW-67, BUILD-STAIR-MESH-UNIT-SLOW-67): the plain mesh units, the gate on them, then
    the stair collision mesh units of the meshes that hold a flight (stair_mesh.mesh_unit_stair: minutes on one core for
    a large mesh) and the gate on those. A plain mesh over the step stops the area in seconds, before any stair unit
    runs: the Mortrag Glacier cell (-26,26) ran two stair units of 19 min 33 s and 41 min 55 s and then stopped at the
    gate on an iceberg shard that holds no flight. The units, their keys and the gate's verdict are as before; only
    the order changes. ITEMS: [(fp, (mi, model, profile, archive, textures))] by model index; RUN and GATE stand in
    for run_units and hull_surface_gate in tests.
    DEFER (a list; prepare_areas_parallel, CHIM-LONG-UNITS-SIDE-BY-SIDE-67): when a stair collision unit is not stored
    in CACHE yet (stored_units), the area stops after the plain units and their gate: the items of those stair units
    are appended to DEFER and (None, None) is returned, so the stage makes them on its workers side by side, each once,
    and prepares the area again when they are stored."""
    run = run or mesh_units_with_method2
    gate = gate or hull_surface_gate
    prepared, mesh_fps = {}, {}
    plain = [mi for mi in range(len(items)) if mi not in flight_meshes]
    stairs = sorted(flight_meshes)
    for kind, chosen in (('mesh', plain), ('mesh-stair', stairs)):
        if kind == 'mesh-stair' and not chosen:
            continue                      # (the plain pass runs, and gates, even when empty: its line as before)
        if kind == 'mesh':
            worker = mesh_unit
        else:
            if defer is not None:
                from floor_room import unit_kind as floor_kind
                missing = [items[mi] for mi in chosen
                           if not stored_units(cache, floor_kind(items[mi][1][2], kind), [items[mi][0]])]
                if missing:
                    print('[chim] %s: %d stair collision unit(s) not stored yet: made on the stage\'s workers, side by '
                          'side; the area is prepared again when they are stored (CHIM-LONG-UNITS-SIDE-BY-SIDE-67)'
                          % (area, len(missing)), flush=True)
                    defer.extend(missing)
                    return None, None
            from stair_mesh import mesh_unit_stair as worker
        prepared.update(zip(chosen, run(kind, [items[mi] for mi in chosen], worker, jobs, cache)))
        keys = mesh_result_keys([items[mi] for mi in chosen], prepared, chosen)
        gate(area, models, {mi: prepared[mi] for mi in chosen}, keys, archive, mode, jobs, cache)
        mesh_fps.update(keys)
    return prepared, mesh_fps


def mesh_fingerprint(model, profile, texture_records, kind='mesh'):
    """A mesh unit by content: its record without layout (mesh and collision hashes, materials with their
    textures' hashes), and its profile. KIND 'mesh-stair': the stair collision method 1 worker's code key
    (chim.units.CODE_ENTRIES), so method 1's code never enters a default mesh unit's key."""
    # the collision mesh setting (collision_source_env.collision_mesh_mode, COLLISION-WORLDWIDE-REDUCTION-64) changes
    # the prepared collision pieces: keyed only when not the default, so default units keep their keys
    from collision_mesh_env import collision_mesh_mode, DEFAULT_COLLISION_MESH
    mode = collision_mesh_mode()
    if mode != DEFAULT_COLLISION_MESH:
        return fingerprint(kind, canonical_model(model, texture_records), profile, ('collision_mesh', mode))
    return fingerprint(kind, canonical_model(model, texture_records), profile)


def mesh_result_keys(items, prepared, indices, tag=None):
    """{model index: the key of its prepared mesh for the units it feeds} (the variants and the collision surface
    gate): the mesh's input content and the SHA-256 of the prepared mesh (chim.units.result_key), so a mesh unit
    rebuilt for a code change with a byte-identical result keeps every variant's key (early cutoff in the unit
    layer, BUILD-CHIM-CONVERTER-CHANGE-FULL-REBUILD-46). ITEMS: run_units' [(fp, (mi, model, profile, archive,
    textures))] in the order of INDICES; TAG: the mesh key's own tag ('town flora', 'opening')."""
    keys = {}
    for mi, (fp, task) in zip(indices, items):
        _, model, profile, _, texture_records = task
        keys[mi] = result_key('mesh', content_key(tag, canonical_model(model, texture_records), profile),
                              prepared[mi], fp)
    return keys


# Placements of a mesh without collision (kelp, grass, ferns) are scaled to the nearest SCALE_SNAP: every distinct
# scale is a model of its own in CHIM (the placement record holds a position and a yaw), and the game scatters such
# flora at scales two decimals apart (kelp at 1.20, 1.22 and 1.24 by the Khuul coast: three models of 10-20 KB in one
# ring). At most 0.05 of the scale (5 % at scale 1), nothing to collide with (CHIM-HULL-SURFACE-HEAP-46: x-11 y+15
# from 6,284,592 to 6,217,088 bytes). AMIWIND_SCALE_SNAP: off keeps every scale (A/B), or another step.
SCALE_SNAP = 0.1
SCALE_SNAP_VARIABLE = 'AMIWIND_SCALE_SNAP'


def scale_snap_step():
    value = os.environ.get(SCALE_SNAP_VARIABLE, '').strip()
    if not value:
        return SCALE_SNAP
    if value == 'off':
        return 0.
    step = float(value)
    if not 0 < step <= 0.25:
        raise ValueError(SCALE_SNAP_VARIABLE + ' must be off or a step in (0, 0.25], not %r' % value)
    return step


def snap_scales(references, prepared, step=None):
    """The placements of meshes without collision pieces (prepared[model][3] empty) with their scale rounded to the
    nearest step (scale_snap_step; SCALE_SNAP); other placements as they are. step 0: unchanged."""
    step = scale_snap_step() if step is None else step
    if not step:
        return references
    out = []
    for ref in references:
        data = prepared.get(ref['model_index'])
        if data is not None and not data[3]:
            ref = dict(ref, scale=round(max(step, round(float(ref['scale']) / step) * step), 6))
        out.append(ref)
    return out


def build_frame(out, **kw):
    """A world of one frame from prepared inputs (frame_input, then chim.world.build_frames); the receipt."""
    spec = frame_input(**kw)
    receipt = build_frames(out, [spec], kw.get('settings'), TERRAIN_LIGHT, jobs=kw.get('jobs', 1),
                           cache=kw.get('cache'), timer=kw.get('timer'))
    receipt['collision_union_fallbacks'] = spec['fallbacks']
    receipt['collision_union_fallback_reasons'] = spec.get('fallback_reasons', {})
    receipt['routed_hulls'] = spec.get('routed_hulls', [])
    return receipt


def frame_input(*, frame, centre, models, references, prepared, profiles, mesh_fps, texture_records,
                archive, palette, heights, materials, step, floor, ceiling, ground_textures,
                qbsp=None, collision_cache=None, jobs=1, cache=None, timer=None, settings=None,
                mesh_occluders=True, ground=None, liquids=None, height_at=None, terrain_on=True):
    """Units of one frame from prepared inputs (shared by the area build and the tests): the frame
    input of chim.world.build_frames, plus 'fallbacks' (meshes whose collision union fell back).

    references: placed statics (scenery index rows after window mounting and
    visual offsets); prepared: {model index: _prepare_model result};
    profiles: {mesh source: converter profile}; mesh_fps: {model index:
    fingerprint}; heights: tile corner heights over the frame (rows by y);
    materials: tile materials (rows by y); ground_textures: {texture name
    ('gN', '*water'): miptex bytes}; ground (format 0.5): a chim.ground.TriangleGround over
    the frame's tiles, the converter's own triangles, instead of heights and materials;
    liquids: lava prisms in frame-local units (tools/lava.py, docs/LAVA.md), carved into the chunks
    they reach (chim.terrain.chunk_terrain); a chunk without one keeps its task, so its unit is reused.
    height_at (terrain references): the ground height at any frame-local corner, also one tile past the
    frame, so a chunk at the frame's edge gets the whole ring of its standing hull and the same content as
    the same ground inside a neighbouring frame.
    terrain_on=False (a CHIM room, chim.interior): no ground at all; the models, textures and placements only.
    Returns the receipt."""
    from chim.models import texture_unit, variant_ref, variant_unit, yaw_degrees, depth_compile_candidate
    from chim import fence
    timer = timer or Timer()
    cache = cache or UnitCache()
    references = snap_scales(references, prepared)
    # The surface route (tools/surface_extent.py, ENGINE-SURFACE-EXTENT-67): a routed mesh whose texel density or
    # repeat bake changed a surface's texture names derived materials (lod 'texel_materials'); they and their derived
    # texture records join this frame's lists here. Without a routed mesh both lists come back as they were.
    import surface_extent
    models, texture_records = surface_extent.extend_records(models, prepared, texture_records)
    # EXPERIMENTAL world format 0.8 (build setting placement_format, chim.placed): one model per mesh + scale, the
    # full rotation in the record; off (default), nothing below changes
    placed = None
    if (settings or {}).get('placement_format', '0.7') != '0.7':
        from chim import placed
        placed.placement_format(settings)               # refused before any unit (fail fast)
        if float((settings or {}).get('cut_models_over', CUT_MODELS_OVER)) > 0 and \
                (settings or {}).get('cut_mode', 'tiles') != 'tiles':
            raise ValueError('World format 0.8 cuts large models only by tiles (cut_mode tiles)')
        if str((settings or {}).get('model_bevels', 'profile')).startswith('tol:'):
            raise ValueError('World format 0.8 does not take model_bevels tol:N (its collision is the placed pieces)')

    def clips(ref):
        return models[ref['model_index']].get('_clip_to_terrain', (settings or {}).get('clip_to_terrain', False))

    def shared(ref):
        # drawn by the mesh + scale model of format 0.8 (a model clipped to the terrain keeps its tilt baked)
        return placed is not None and not clips(ref)

    def vkey(ref):
        return variant_key(placed.untilt(ref)) if shared(ref) else variant_key(ref)
    firsts = {}
    for ref in references:
        firsts.setdefault(vkey(ref), placed.untilt(ref) if shared(ref) else ref)
    order = list(firsts)
    clip_spec = None
    if any(models[r['model_index']].get('_clip_to_terrain', (settings or {}).get('clip_to_terrain', False))
           for r in references):
        if (settings or {}).get('cut_models_over', 0):
            raise ValueError('Terrain clipping requires whole shared models')
        triangles = []
        if ground is not None:
            triangles = [t for j in range(ground.size[1]) for i in range(ground.size[0])
                         for t, material in ground.tile_list(i, j)]
        elif heights is not None:
            from chim.terrain import tile_polygons
            for j in range(len(heights)-1):
                for i in range(len(heights[0])-1):
                    corners = [[frame['low'][0]+(i+dx)*step, frame['low'][1]+(j+dy)*step,
                                heights[j+dy][i+dx]] for dx,dy in ((0,0),(1,0),(1,1),(0,1))]
                    for poly in tile_polygons(corners):
                        triangles.extend([[poly[0],poly[k],poly[k+1]] for k in range(1,len(poly)-1)])
        triangles = np.asarray(triangles, dtype=float).tolist()
        if not triangles:
            raise ValueError('No authoritative terrain for clip_to_terrain')
        clip_spec = dict(triangles=triangles, bottom=float(floor), overlap=0.5)
    qbsp_hash = hashlib.sha256(Path(qbsp).read_bytes()).hexdigest() if qbsp else None
    # texture keys in unit results are content hashes; index_of_sha maps them back to this stage's list
    texture_shas = [t.get('sha256') for t in texture_records]
    index_of_sha = {sha: i for i, sha in enumerate(texture_shas)}
    with timer.section('model variants'):
        items = []
        for k in order:
            ref = firsts[k]
            mi = ref['model_index']
            model = models[mi]
            profile = model['_profile'] if '_profile' in model else profiles[model['source']]
            size = profile.get('texture_size', 64)
            exact = model_exact_bevels(prepared[mi][4])
            if (settings or {}).get('model_bevels', 'profile') != 'profile':
                # EXPERIMENTAL edge bevels on every model (chim.bevels; CHIM-COMPILED-HULL-OVERFILL-46)
                from chim.bevels import model_bevels_mode
                bevels = model_bevels_mode(settings)
                exact = exact or bevels == 'exact'
            # the bevels of hollow collision plates in a room (chim.interior passes hollow_bevels: the room's own from
            # config/chim-rooms.json, a room or room type opts back in with 0, else the universal default
            # mesh_geometry_env.hollow_bevels_default, 2; COLLISION-WORLDWIDE-REDUCTION-64): 1 = exact on the
            # walkable plates only, 2 = approximate everywhere, 0 = the profile's (exact, the method before).
            # Exterior frames pass none: their hollow profiles keep their bevels (authored underpasses and walkways,
            # CHIM-VOS-TEMPLE-WALKWAY-41) until their own sweep.
            wall = int((settings or {}).get('hollow_bevels') or 0) if profile.get('hollow_collision') else 0
            if wall:
                from chim.models import WALKABLE_EXACT
                exact = WALKABLE_EXACT if wall == 1 else False
            task = {'ref': ref, 'data': prepared[mi], 'texsize': size, 'centre': list(centre), 'model': model,
                    'texture_shas': texture_shas,
                    'exact': exact, 'hollow': bool(profile.get('hollow_collision')),
                    'qbsp': str(qbsp) if qbsp else None,
                    'collision_cache': str(collision_cache) if collision_cache else None,
                    'hull_patch': model_hull_patch_on(settings), 'weld': model_weld_mode(settings),
                    'uv_scroll': uv_scroll_mode(settings)}
            if (settings or {}).get('model_bevels', 'profile') != 'profile' and not exact:
                task['bevel_tolerance'] = model_bevels_mode(settings)
            # the hull mode changes the model's collision bytes (routed_hull): part of its identity
            from mesh_geometry_env import model_hull_mode
            from routed_hull import chain_depth_limit, keep_chain_set, mesh_stem
            # the heap fallback's keep-chain list (chim_build): this mesh's hull stays the chain
            task['keep_chain'] = mesh_stem(model['source']) in keep_chain_set()
            # with model_hull_patch on (the default), a model whose standing hull may be compiled (exact, or the
            # compiled model hull mode) gets the lost pieces patched in (CHIM-COMPILED-HULL-SHORT-36): other bytes,
            # another key. Off, the compiled bytes are unchanged and so is the key; the check is recorded when built.
            checked = (('hull-check-1', 'patch') if task['hull_patch'] and qbsp_hash
                       and (exact or model_hull_mode() == 'compiled'
                            or depth_compile_candidate(model['source'], model_hull_mode(), task['keep_chain'])) else None)
            fp = fingerprint('variant', mesh_fps[mi], list(k), size, exact, task['hollow'], qbsp_hash, model_hull_mode(), chain_depth_limit(),
                             task['keep_chain'], 'hull-form-v1',
                             model.get('flames'), canonical_materials(model['materials'], texture_records),
                             ref['scale'], (variant_ref(ref) if task['weld'] == 'base' else ref)['rotation_radians'],
                             ref.get('_flatten_shift', 0), ref.get('_visual_offset', [0, 0, 0]))
            if checked:
                fp = fingerprint('variant', fp, *checked)
            if 'bevel_tolerance' in task:
                # other standing hulls, another key; without the setting every key is as before
                fp = fingerprint('variant', fp, 'bevel-tolerance', task['bevel_tolerance'])
            if task['uv_scroll'] != 'off' and any(m.get('uv_scroll') for m in model['materials']):
                # a scrolling texture drawn turbulent (GHOSTFENCE-NO-ANIMATION-46): other texture names, another key;
                # every other model keeps its key
                fp = fingerprint('variant', fp, 'uv-scroll-1', task['uv_scroll'])
            if task['weld'] == 'base':
                # vertices shared as in the base (chim.models.base_frame, CHIM-STRIDER-SCALED-SEAMS-36): other bytes
                # than the placed-position sharing for most scaled and tilted variants, so another key
                fp = fingerprint('variant', fp, 'weld-base-1')
            if clip_spec is not None and model.get('_clip_to_terrain', (settings or {}).get('clip_to_terrain', False)):
                poses = [(tuple(float(v) for v in (np.array(r['position'])-np.array([*centre,0]))*.25), yaw_degrees(r))
                         for r in references if vkey(r)==k]
                task['terrain_clip'] = dict(clip_spec, placements=poses)
                fp = fingerprint('variant', fp, 'terrain-render-clip-v1', task['terrain_clip'])
            extent = surface_extent.variant_limit(profile)
            if extent:
                # a routed model at a limit over 256: its faces may pass 256 texels, so its variant (and tiles) run on
                # the twin kinds with the brush check at that limit (surface_extent.run_twinned); other keys unchanged
                task['surface_extent'] = extent
                fp = fingerprint('variant', fp, 'surface-extent', extent)
            if shared(ref):
                # format 0.8: the untilted model with its piece table (chim.placed; own unit kind and key)
                task['placed'] = True
                fp = fingerprint('variant-placed', fp, 'piece-table-1')
            items.append((fp, task))
        from chim.budget_tiles import run_fitting

        def fitting(units, kind, group, worker, j, c):
            return run_fitting(units, kind, group, worker, j, c, _log)
        if any('bevel_tolerance' in t for _, t in items):
            from chim.bevels import variant_unit_bevels
            results = surface_extent.run_twinned(run_units, 'variant-bevels', items, variant_unit_bevels, jobs, cache)
        elif placed is not None:
            results = [None] * len(items)
            for kind, run in (('variant', variant_unit), ('variant-placed', placed.variant_unit_placed)):
                at = [i for i, (_, t) in enumerate(items) if bool(t.get('placed')) == (kind == 'variant-placed')]
                if at:
                    for i, res in zip(at, surface_extent.run_twinned(run_units, kind, [items[i] for i in at], run,
                                                                     jobs, cache, runner=fitting)):
                        results[i] = res
        else:
            results = surface_extent.run_twinned(run_units, 'variant', items, variant_unit, jobs, cache, runner=fitting)
            # a listed mesh whose collision union the compiler refused (config/collision-union-bsp2.json): the same
            # variant again with the union compiled in BSP2, its own unit kind (chim.union_bsp2,
            # CHIM-COLLISION-UNION-FALLBACK-41); taken only when it compiled. Every other result as it was. A model on
            # the surface route at a limit over 256 is not redone (the BSP2 worker checks its brushes at 256)
            from chim.union_bsp2 import redo_indices, variant_unit_bsp2
            redo = [i for i in redo_indices(results, items) if not items[i][1].get('surface_extent')]
            if redo:
                # run_fitting: a union over one image's compiled-node budget comes back as over_budget, not as a
                # stopped stage; that variant keeps its fallback
                again = run_fitting(run_units, 'variant-bsp2',
                                    [(fingerprint('variant-bsp2', items[i][0]), items[i][1]) for i in redo],
                                    variant_unit_bsp2, jobs, cache, _log)
                for i, res in zip(redo, again):
                    if res.get('lumps') and not res.get('collision_fallback') and not res.get('over_budget'):
                        _log('collision union compiled in BSP2: %s' % items[i][1]['model']['source'])
                        results[i] = res
                    else:
                        _log('collision union refused in BSP2 too: %s: %s' % (
                            items[i][1]['model']['source'], res.get('collision_compiler_tail')
                            or res.get('collision_fallback') or res.get('over_budget')))
        variant_fps = {k: fp for k, (fp, _) in zip(order, items)}
        variant_tasks = {k: task for k, (_, task) in zip(order, items)}
    # A model one brush image cannot hold (chim.budget_tiles: Akulakhan's cave shell, 6,281 collision plates and
    # 162,975 standing clipnodes against 65,520; CHIM-ROOM-CLIPNODE-BUDGET-48) is stored as tiles of its own frame,
    # whatever the cut settings: the frame's grain, halved until every tile fits. Every piece and face goes whole to
    # one tile, so what is drawn and what is solid do not change. Models that fit keep their units and keys.
    budget_tiled, over_budget = {}, {}
    over = [i for i, res in enumerate(results) if res.get('over_budget')]
    if over:
        from chim.budget_tiles import TILE_MIN, budget_tile_unit, budget_tile_unit_placed, whole_of
        with timer.section('over-budget model tiles'):
            g0 = (settings or {}).get('grain', 256)
            tile_items = []
            from chim.union_bsp2 import budget_tile_unit_union, tiles_listed
            for i in over:
                task = dict(items[i][1], grain=g0)
                # a model listed for unions tile by tile (config/collision-union-bsp2.json "tiles": the glacier's
                # icebergs) keeps the compiler for its own kind; every other model's task and kind as before
                union = not task.get('placed') and task.get('qbsp') and tiles_listed(task['model']['source'])
                for key in (('terrain_clip',) if union else ('qbsp', 'collision_cache', 'terrain_clip')):
                    task.pop(key, None)
                kind = 'tiles-budget-union' if union else 'tiles-budget-placed' if task.get('placed') else 'tiles-budget'
                tile_items.append((kind, fingerprint(kind, items[i][0], g0, TILE_MIN), task))
            for kind, run in (('tiles-budget', budget_tile_unit), ('tiles-budget-placed', budget_tile_unit_placed),
                              ('tiles-budget-union', budget_tile_unit_union)):
                at = [j for j, item in enumerate(tile_items) if item[0] == kind]
                if at:
                    for j, (grain, tiles) in zip(at, surface_extent.run_twinned(
                            run_units, kind, [tile_items[j][1:] for j in at], run, jobs, cache)):
                        i = over[j]
                        lo, hi, mats = whole_of(tiles)
                        budget_tiled[order[i]] = (grain, tiles)
                        results[i] = dict(results[i], lo=lo, hi=hi, materials=mats, texture_keys=[],
                                          pieces=len(prepared[firsts[order[i]]['model_index']][3]))
    variants, names, fallbacks, routed, checks, reasons = {}, set(), [], [], [], {}
    for k, res in zip(order, results):
        model = models[firsts[k]['model_index']]
        name = variant_name(model, k)
        n = 1
        while name in names:
            n += 1
            name = '%s#%d' % (variant_name(model, k), n)
        names.add(name)
        if res.get('collision_fallback'):
            fallbacks.append(model['source'])
            # every failure names its unit and why (CHIM-COLLISION-UNION-FALLBACK-41): the raw piece chain kept
            # instead of the compiled union can be most of a model's zone bytes
            reasons.setdefault(model['source'], res['collision_fallback'])
            _log('collision union fell back to the piece chain: %s (%s, packet %s): %s' % (
                model['source'], name, str(model.get('sha256', '?'))[:16], res['collision_fallback']))
        if res.get('hull_form') == 'routed':
            routed.append(name)
        if res.get('hull_check'):
            checks.append(dict(res['hull_check'], model=name))
        variants[k] = dict(res, name=name)
    with timer.section('textures'):
        tasks = {}
        for k, res in zip(order, results):
            mi = firsts[k]['model_index']
            model = models[mi]
            for tkey, material in res['materials'].items():
                if tkey in tasks:
                    continue
                flat = tkey[1] == 'flatten'
                kind, glow = ('flatten', 0) if flat else (
                    ('turbulent', 0) if len(tkey) > 5 and tkey[5] == 'turbulent' else ('surface', tkey[4]))
                ti = None if flat else (index_of_sha[tkey[1]] if isinstance(tkey[1], str) else tkey[1])
                flat_rgb = prepared[mi][4].get('_flat_rgb') if flat else None
                source_archive = model.get('_archive', archive)
                # a derived texture of the surface route (its record's texel_filter, surface_extent.extend_records):
                # never see-through (the route plans no see-through material), so no fence check on it
                texel = ti is not None and bool(texture_records[ti].get('texel_filter'))
                # a see-through texture (its alpha channel, chim.fence) becomes a fence texture: its own unit kind,
                # so every other texture keeps its unit key and its bytes (ROOM-DECAL-ALPHA-62)
                # the material's own record, which pairs with the model's own archive: ti is found by hash and can be
                # another archive's record of the same texture (CHIM-FENCE-WRONG-ARCHIVE-64)
                if kind == 'surface' and not glow and ti is not None and source_archive and not texel and \
                        fence.is_fence(str(source_archive), fence.material_record(texture_records, model, material)):
                    kind = 'fence'
                task = {'archive': str(source_archive) if source_archive else None, 'textures': texture_records,
                        'model': model,
                        'material': material, 'size': tkey[3] if flat else tkey[2], 'palette': palette,
                        'flat_rgb': flat_rgb, 'kind': kind, 'glow': glow}
                # a derived texture: its own unit kind (surface_extent.texture_unit_texel), so every other texture keeps
                # its unit key
                if texel:
                    task['texel'] = True
                # by content: the texture's hash, not its position in this stage's texture list
                fp = fingerprint(surface_extent.TEXTURE_KIND if task.get('texel') else
                                 'texture-fence' if kind == 'fence' else 'texture',
                                 [tkey[0], None if ti is not None else tkey[1], *tkey[2:]],
                                 texture_records[ti].get('sha256') if ti is not None else None,
                                 flat_rgb, palette)
                tasks[tkey] = (fp, task)
        keys = [k for k in tasks if tasks[k][1]['kind'] != 'fence' and not tasks[k][1].get('texel')]
        fence_keys = [k for k in tasks if tasks[k][1]['kind'] == 'fence' and not tasks[k][1].get('texel')]
        texel_keys = [k for k in tasks if tasks[k][1].get('texel')]
        built = run_units('texture', [tasks[k] for k in keys], texture_unit, jobs, cache)
        if texel_keys:
            built += run_units(surface_extent.TEXTURE_KIND, [tasks[k] for k in texel_keys],
                               surface_extent.texture_unit_texel, jobs, cache)
            keys += texel_keys
            _log('derived textures of the surface route: %d (surface_extent)' % len(texel_keys))
        if fence_keys:
            built += run_units('texture-fence', [tasks[k] for k in fence_keys], fence.fence_texture_unit, jobs, cache)
            keys += fence_keys
            _log('see-through textures: %d of %d (chim.fence)' % (len(fence_keys), len(keys)))
        # the converter route for two-sided see-through planes (build setting fence_twosided_faces mirror; off by
        # default): a mirrored copy of each see-through face, only those (ROOM-DECAL-ALPHA-62)
        if fence.twosided_mode(settings) == 'mirror' and fence_keys:
            fenced, mirrored, models_touched = set(fence_keys), 0, 0
            for k, v in variants.items():
                local = {i for i, t in enumerate(v.get('texture_keys') or []) if t in fenced}
                if not local:
                    continue
                lumps, n = fence.mirror_faces(v['lumps'], local)
                if n:
                    variants[k] = dict(v, lumps=[bytes(x) for x in lumps])
                    mirrored += n
                    models_touched += 1
            _log('two-sided see-through faces: %d mirrored copies added in %d models (chim.fence)' % (
                mirrored, models_touched))
    def stage_key(k):
        # the key as the stage indexes it (the identity written into the world, as before content keys)
        return ((k[0], index_of_sha[k[1]], *k[2:]) if k[0] == 'model' and isinstance(k[1], str) and k[1] != 'flatten'
                else k)
    textures = {k: {'identity': '|'.join(map(str, stage_key(k))), 'miptex': r['miptex'], 'size': r['size'],
                    'engine': (r['kind'], r['glow']), 'source': texture_source(texture_records, stage_key(k))}
                for k, r in zip(keys, built)}
    for name, mip in ground_textures.items():
        w, h = struct.unpack_from('<II', mip, 16)
        textures[('ground', name)] = {'identity': 'ground|' + name, 'miptex': mip, 'size': (w, h), 'engine': None,
                                      'source': None}
    textures = sky_bank_textures(textures, palette)
    low = frame['low']
    g = (settings or {}).get('grain', 256)
    # ground or placements near or over the terrain ceiling raise the frame's ceiling (every chunk of it) to the
    # highest plus a flight band (chim.terrain.frame_ceiling, CHIM-RED-MOUNTAIN-SOLID-SKY-43); other frames keep theirs
    if placed is None:
        top = frame_placement_top(references, variants, centre)
    else:
        # format 0.8: a shared model's top as placed (turned by its angles)
        tops = []
        for ref in references:
            v = variants.get(vkey(ref))
            if v and 'hi' in v:
                o = [float(x) * 0.25 for x in (np.array(ref['position']) - np.array([*centre, 0]))]
                turn = placed.quake_angles(ref) if shared(ref) else (0.0, yaw_degrees(ref), 0.0)
                tops.append(placed.placed_box(o, turn, v['lo'], v['hi'])[1][2])
        top = max(tops) if tops else None
    if terrain_on:
        ceiling = frame_ceiling(frame_ground_zmax(heights, ground, liquids, WATER_LEVEL), top, ceiling)
    with timer.section('chunk terrain'):
        nx, ny = int(frame['span'][0] // g), int(frame['span'][1] // g)
        per = int(g // step)
        if per * step != g:
            raise ValueError('Chunk grain must be a whole number of terrain tiles')
        # a CHIM room has no ground (chim.interior): no chunk, no terrain unit
        chunks = [(cx, cy) for cx in range(nx) for cy in range(ny)] if terrain_on else []
        items = []
        refs = terrain_refs_on(settings)
        outer_ring = []                 # chunks whose standing hull ring reaches past the frame (height_at)
        tiles_x, tiles_y = nx * per, ny * per
        for cx, cy in chunks:
            # The collision box: the chunk and one ring of tiles around it inside the frame
            # (the standing box reaches less than a tile; seamless hull 1, format 0.4).
            i0, j0 = max(0, cx * per - 1), max(0, cy * per - 1)
            i1, j1 = min(tiles_x, (cx + 1) * per + 1), min(tiles_y, (cy + 1) * per + 1)
            box = (low[0] + cx * g, low[1] + cy * g, low[0] + (cx + 1) * g, low[1] + (cy + 1) * g)
            cbox = (low[0] + i0 * step, low[1] + j0 * step, low[0] + i1 * step, low[1] + j1 * step)
            # A frame with both a corner grid and irregular ground (a town frame with shoreline tiles,
            # CHIM-STITCH-SHORELINE-36) takes the triangles only in the chunks whose collision box
            # holds a refined tile; every other chunk keeps its grid task, so its unit is reused.
            # (a ground without a .refined set is irregular everywhere, as Seyda Neen's)
            refined = getattr(ground, 'refined', None)
            irregular = ground is not None and (heights is None or refined is None or any(
                (i, j) in refined for j in range(j0, j1) for i in range(i0, i1)))
            if not irregular and refs and height_at is not None and (i0, j0, i1, j1) != (
                    cx * per - 1, cy * per - 1, (cx + 1) * per + 1, (cy + 1) * per + 1):
                # a chunk at the frame's edge: its whole ring from the sampler, as inside any other frame
                i0, j0, i1, j1 = cx * per - 1, cy * per - 1, (cx + 1) * per + 1, (cy + 1) * per + 1
                outer_ring.append([cx, cy])
                cbox = (low[0] + i0 * step, low[1] + j0 * step, low[0] + i1 * step, low[1] + j1 * step)
                hs = [[height_at(low[0] + i * step, low[1] + j * step) for i in range(i0, i1 + 1)]
                      for j in range(j0, j1 + 1)]
                ms = [row[cx * per:(cx + 1) * per] for row in materials[cy * per:(cy + 1) * per]]
                task = {'box': box, 'step': step, 'heights': hs, 'materials': ms, 'floor': floor,
                        'ceiling': ceiling, 'water': WATER_LEVEL, 'light': TERRAIN_LIGHT, 'collision_box': cbox}
            elif not irregular:
                hs = [row[i0:i1 + 1] for row in heights[j0:j1 + 1]]
                ms = [row[cx * per:(cx + 1) * per] for row in materials[cy * per:(cy + 1) * per]]
                task = {'box': box, 'step': step, 'heights': hs, 'materials': ms, 'floor': floor,
                        'ceiling': ceiling, 'water': WATER_LEVEL, 'light': TERRAIN_LIGHT, 'collision_box': cbox}
            else:
                # format 0.5: the tiles' own triangles (the chunk and the ring of the collision box)
                tris = [[low[0] + i * step, low[1] + j * step,
                         [[round(v, 6) for p in t for v in p] + [int(m)] for t, m in ground.tile_list(i, j)]]
                        for j in range(j0, j1) for i in range(i0, i1)]
                task = {'box': box, 'step': step, 'heights': None, 'materials': None, 'triangles': tris,
                        'floor': floor, 'ceiling': ceiling, 'water': WATER_LEVEL, 'light': TERRAIN_LIGHT,
                        'collision_box': cbox}
            reach = [l for l in (liquids or ()) if lava_box_reaches(l, cbox)]
            if reach:
                task = dict(task, liquids=reach)
            # ground over the ceiling raises this chunk's ceiling only (CHIM-RED-MOUNTAIN-SOLID-SKY-43); every
            # other chunk keeps its task, so its unit is reused
            task['ceiling'] = chunk_ceiling(task, task['ceiling'])
            if refs:
                # terrain references (format 0.7, docs/chim/WORLD_FORMAT.md "Terrain references"): the chunk's
                # terrain in chunk-local units (its low corner at 0, 0), so the same ground anywhere is the same
                # unit and the same stored record; the frame places it at its offset (the engine translates it
                # when it grafts the chunk, chim_graft.c)
                task = local_terrain_task(task, box[0], box[1])
            # Irregular ground (many small prisms per chunk) gets the standing hull compiled by qbsp
            # (CHIM-SEYDA-MEMORY-33); a regular grid keeps the routed chains (format 0.4), which hold
            # it compactly and walk it exactly. Either is selectable (terrain_hull). The fingerprint
            # holds the compiler's bytes, not its path or the cache folder.
            hull = (settings or {}).get('terrain_hull') or ('compiled' if qbsp and irregular else 'routed')
            # 'hull-check-2': a compiled hull is checked against the exact union of its pieces, lost pieces patched in,
            # else the unit falls back to the routed hull (CHIM-COMPILED-HULL-SHORT-36); older units are not reused
            fp = fingerprint('terrain', task, hull, *((qbsp_hash, 'hull-check-2') if hull == 'compiled' else (None,)))
            if hull != 'routed':
                task = dict(task, hull=hull, qbsp=str(qbsp), collision_cache=str(collision_cache))
            items.append((fp, task))
        terrain = dict(zip(chunks, run_units('terrain', items, terrain_unit, jobs, cache)))
        if refs:
            terrain = {c: dict(t, offset=(low[0] + c[0] * g, low[1] + c[1] * g, 0.0)) for c, t in terrain.items()}
    # Large-model cut (chim.cut): a placement whose model is wider than cut_models_over (default: one
    # chunk) is stored as one model per chunk it covers, so only its pieces in the ring are resident
    # (CHIM-ARENA-MEMORY-33). 512 (two chunks) cuts district-size bodies (Vivec cantons about 1,750 units,
    # the Ministry of Truth about 915) and keeps house-size models whole; 0 keeps every model whole.
    cut_over = float((settings or {}).get('cut_models_over', CUT_MODELS_OVER))
    cut_mode = (settings or {}).get('cut_mode', 'tiles')
    keep_whole = tuple((settings or {}).get('cut_keep_whole', CUT_KEEP_WHOLE))
    cuts, tiled = {}, {}
    # the tiles of a model over the image budget (chim.budget_tiles, above): placed like the large-model cut's tiles
    for k, (grain, tiles) in budget_tiled.items():
        tiled[k] = tiles
        for t in tiles:
            variants[('tile', k, *t['tile'])] = dict(t, name='%s@tile%d,%d' % (variants[k]['name'], *t['tile']),
                                                     collision_fallback=None)
        over_budget[variants[k]['name']] = {'error': variants[k]['over_budget'], 'pieces': variants[k]['pieces'],
                                            'grain': grain, 'tiles': len(tiles)}
        _log('model over the image budget stored as %d tiles at grain %g: %s (%s)' % (
            len(tiles), grain, variants[k]['name'], variants[k]['over_budget']))
    draw_tiles = dict((settings or {}).get('draw_tiles') or {})
    if (cut_over > 0 or draw_tiles) and cut_mode == 'tiles':
        # the model is cut once in its own frame; every placement of it places the shared tiles
        from chim.cut import tile_unit
        with timer.section('large-model cut'):
            items = []
            keys = []
            for k in order:
                # a model named by draw_tiles at its own grain, else the width rule at the frame's grain
                grain = draw_tile_grain(variants[k], draw_tiles) or (g if cut_candidate(variants[k], cut_over, keep_whole)
                                                                     else None)
                if grain is None:
                    continue
                task = dict(variant_tasks[k], grain=grain)
                task.pop('qbsp', None)
                task.pop('collision_cache', None)
                items.append((fingerprint('tiles-placed' if task.get('placed') else 'tiles', variant_fps[k], grain), task))
                keys.append(k)
            # a routed model at a limit over 256 cuts on the twin kinds (surface_extent.run_twinned); the rest as before
            if any('bevel_tolerance' in t for _, t in items):
                from chim.bevels import tile_unit_bevels
                tile_results = surface_extent.run_twinned(run_units, 'tiles-bevels', items, tile_unit_bevels, jobs,
                                                          cache)
            elif placed is not None:
                tile_results = [None] * len(items)
                for kind, run in (('tiles', tile_unit), ('tiles-placed', placed.tile_unit_placed)):
                    at = [i for i, (_, t) in enumerate(items) if bool(t.get('placed')) == (kind == 'tiles-placed')]
                    if at:
                        for i, res in zip(at, surface_extent.run_twinned(run_units, kind, [items[i] for i in at], run,
                                                                         jobs, cache)):
                            tile_results[i] = res
            else:
                tile_results = surface_extent.run_twinned(run_units, 'tiles', items, tile_unit, jobs, cache)
            for k, tiles in zip(keys, tile_results):
                tiled[k] = tiles
                for t in tiles:
                    variants[('tile', k, *t['tile'])] = dict(t, name='%s@tile%d,%d' % (variants[k]['name'], *t['tile']),
                                                             collision_fallback=None)
    if cut_over > 0 and cut_mode != 'tiles':
        from chim.cut import cut_unit
        with timer.section('large-model cut'):
            items = []
            for ref in references:
                k = variant_key(ref)
                if not cut_candidate(variants[k], cut_over, keep_whole):
                    continue
                origin = [float(x) for x in (np.array(ref['position']) - np.array([*centre, 0])) * 0.25]
                task = dict(variant_tasks[k], ref=ref, origin=origin, yaw=yaw_degrees(ref), low=list(low),
                            grain=g, nx=nx, ny=ny, cut_mode=(settings or {}).get('cut_mode', 'partition'))
                task.pop('qbsp', None)
                task.pop('collision_cache', None)
                fp = fingerprint('cut', variant_fps[k], origin, task['yaw'], list(low), g, nx, ny, ref['number'],
                                 task['cut_mode'])
                items.append((fp, task))
            # a routed model at a limit over 256 has no twin here: refused by name (surface_extent.twin)
            for (_, task), pieces in zip(items, surface_extent.run_twinned(run_units, 'cut', items, cut_unit, jobs,
                                                                           cache)):
                cuts[task['ref']['number']] = (task['ref'], pieces)
    placements = []
    for ref in references:
        cell = tuple(ref.get('cell') or (math.floor(ref['position'][0] / 8192), math.floor(ref['position'][1] / 8192)))
        # format 0.8: every record carries Quake angles (a model clipped to the terrain: its yaw only)
        turn = None if placed is None else (placed.quake_angles(ref) if shared(ref) else (0.0, yaw_degrees(ref), 0.0))
        if vkey(ref) in tiled:
            from chim.cut import piece_ref, rotation
            k = vkey(ref)
            o = (np.array(ref['position']) - np.array([*centre, 0])) * 0.25
            R = rotation(yaw_degrees(ref)) if turn is None or not (turn[0] or turn[2]) else placed.model_matrix(turn)
            for index, t in enumerate(tiled[k], 1):
                row = {'ref': piece_ref(ref['number'], index), 'cell': cell,
                       'origin': tuple(float(v) for v in o + R @ np.array(t['centre'])), 'yaw': yaw_degrees(ref),
                       'variant': ('tile', k, *t['tile'])}
                if turn is not None:
                    row.update(yaw=turn[1], angles=turn)
                if ref.get('_story_hidden'):
                    row['story_hidden'] = True
                placements.append(row)
            continue
        if ref['number'] in cuts:
            base = variants[variant_key(ref)]['name']
            from chim.cut import piece_ref
            for index, piece in enumerate(cuts[ref['number']][1], 1):
                key = ('cut', ref['number'], *piece['chunk'])
                variants[key] = dict(piece, name='%s@c%d#%d,%d' % (base, ref['number'], *piece['chunk']),
                                     collision_fallback=None, cut_of=ref['number'])
                row = {'ref': piece_ref(ref['number'], index), 'cell': cell, 'origin': tuple(piece['origin']),
                       'yaw': 0.0, 'variant': key}
                if ref.get('_story_hidden'):
                    row['story_hidden'] = True
                placements.append(row)
            continue
        origin = tuple(float(v) for v in (np.array(ref['position']) - np.array([*centre, 0])) * 0.25)
        row = {'ref': ref['number'], 'cell': cell, 'origin': origin, 'yaw': yaw_degrees(ref),
               'variant': vkey(ref)}
        if turn is not None:
            row.update(yaw=turn[1], angles=turn)
        if ref.get('_story_hidden'):
            row['story_hidden'] = True       # format 0.5 (FLAG_STORY_HIDDEN); absent: the 0.4 record, unchanged
        placements.append(row)
    used = {p['variant'] for p in placements}
    variants = {k: v for k, v in variants.items() if k in used}     # a model only its cut placements used
    return {'frame': frame, 'placements': placements, 'variants': variants, 'textures': textures,
            'terrain': terrain, 'fallbacks': sorted(set(fallbacks)),
            'fallback_reasons': dict(sorted(reasons.items())), 'routed_hulls': sorted(set(routed)),
            'over_budget_tiles': over_budget,
            'outer_ring_chunks': outer_ring, 'hull_checks': checks,
            'visibility': ({'heights': heights, 'step': step, 'low': tuple(low), 'mesh_occluders': mesh_occluders}
                           if ground is None else
                           {'triangles': [(t, m) for j in range(ground.size[1]) for i in range(ground.size[0])
                                          for t, m in ground.tile_list(i, j)],
                            'step': step, 'low': tuple(low), 'size': ground.size,
                            'mesh_occluders': mesh_occluders})}


TERRAIN_REFS = ('off', 'on')


def apply_mesh_method(profile, source, settings):
    """A CHIM area profile with the mesh's method keys (tools/mesh_methods.py): planar merge, or meshoptimizer +
    planar merge, or the converter's own steps. Flattened window meshes keep the converter's steps."""
    from mesh_methods import apply
    if profile.get('flatten'):
        return profile
    return apply(profile, source, settings)
MODEL_HULL_PATCH = ('off', 'on')


def model_exact_bevels(lod, mode=None):
    """The exact flag of a CHIM model variant from its prepared mesh's lod (prepare_mesh_bsp._prepare_model): True when
    the converter asked for exact standing bevels on the whole mesh ('collision_bevels'), and with the plate bevels
    mode 'mesh' (the default, mesh_geometry_env.plate_bevels_mode) also when it asked for them on some pieces only
    ('collision_bevels_pieces': stair plates, steep toes, deep walkable faces, authored ramps). A variant takes one
    flag for the whole model; dropping the positions left those plates with approximate axial bevels, whose standing
    hull grew over the treads beside them: the 24 Daedric shrine entrances' steps slid the player off
    (DOOR-USE-COLLISION-FILLED-53, COLLISION-STAIR-SLOPE-32). 'drop': the method before."""
    if lod.get('collision_bevels'):
        return True
    if mode is None:
        from mesh_geometry_env import plate_bevels_mode
        mode = plate_bevels_mode()
    return mode == 'mesh' and bool(lod.get('collision_bevels_pieces'))


def model_hull_patch_on(settings):
    """Patch the pieces a compiled model hull lost (build setting model_hull_patch, 'on' by default since the
    compiled terrain hull left Balmora's ring room for it; 'off' keeps the hull as compiled, the previous method;
    collision_bsp.patch_holes, CHIM-COMPILED-HULL-SHORT-36)."""
    mode = (settings or {}).get('model_hull_patch', 'on')
    if mode not in MODEL_HULL_PATCH:
        raise ValueError('Unknown model hull patch mode: %s' % mode)
    return mode == 'on'


def uv_scroll_mode(settings):
    """How a shape whose texture scrolls in the original is drawn (build setting 'uv_scroll'; chim.models.UV_SCROLL):
    'off' (default, a still texture as before v0.0.46) or 'turbulent' (a Quake turbulent texture,
    GHOSTFENCE-NO-ANIMATION-46)."""
    from chim.models import UV_SCROLL
    mode = (settings or {}).get('uv_scroll', 'off')
    if mode not in UV_SCROLL:
        raise ValueError('Unknown uv_scroll mode: %s' % mode)
    return mode


def model_weld_mode(settings):
    """How a model variant shares its vertices (build setting 'model_weld'): 'base' (default: as in its base,
    the prepared mesh's own frame, so every scale and tilt has the base's vertices and edges;
    CHIM-STRIDER-SCALED-SEAMS-36) or 'placed' (by the placed position rounded to 1e-5, the method before
    v0.0.36-dev3)."""
    from chim.models import MODEL_WELD
    mode = (settings or {}).get('model_weld', 'base')
    if mode not in MODEL_WELD:
        raise ValueError('Unknown model weld mode: %s' % mode)
    return mode


def terrain_refs_on(settings):
    """Terrain references (format 0.7): the build setting 'terrain_refs' ('off' by default, 'on')."""
    mode = (settings or {}).get('terrain_refs', 'off')
    if mode not in TERRAIN_REFS:
        raise ValueError('Unknown terrain references mode: %s' % mode)
    return mode == 'on'


def frame_ground_zmax(heights, ground, liquids, water):
    """Highest ground of a frame's inputs: its corner heights or its tiles' triangles, and its lava tops."""
    zs = [float(water)]
    if heights is not None:
        zs += [float(max(row)) for row in heights if len(row)]
    elif ground is not None:
        zs += [float(p[2]) for tris in ground.tiles.values() for t, _ in tris for p in t]
    zs += [float(l['top']) for l in liquids or () if 'top' in l]
    return max(zs)


def frame_placement_top(references, variants, centre):
    """Highest top of a frame's placed models (frame-local: position z x 0.25 plus the variant's top), or None."""
    tops = [float(ref['position'][2]) * 0.25 + float(variants[variant_key(ref)]['hi'][2])
            for ref in references if variant_key(ref) in variants and 'hi' in variants[variant_key(ref)]]
    return max(tops) if tops else None


def local_terrain_task(task, ox, oy):
    """A chunk terrain task moved by (-ox, -oy): box, collision box, tile triangles and lava prisms in
    chunk-local units. Heights and materials are tables (no positions); z is not moved."""
    def box(b):
        return (b[0] - ox, b[1] - oy, b[2] - ox, b[3] - oy)
    out = dict(task, box=box(task['box']))
    if task.get('collision_box') is not None:
        out['collision_box'] = box(task['collision_box'])
    if task.get('triangles') is not None:
        out['triangles'] = [[tx - ox, ty - oy, [[r[0] - ox, r[1] - oy, r[2], r[3] - ox, r[4] - oy, r[5],
                                                  r[6] - ox, r[7] - oy, r[8], r[9]] for r in rows]]
                            for tx, ty, rows in task['triangles']]
    if task.get('liquids'):
        out['liquids'] = [dict(l, hull=[[x - ox, y - oy] for x, y in l['hull']]) for l in task['liquids']]
    return out


def lava_box_reaches(liquid, box):
    """Does a lava prism's plan box overlap a chunk's collision box (x0, y0, x1, y1)?"""
    xs = [p[0] for p in liquid['hull']]
    ys = [p[1] for p in liquid['hull']]
    return min(xs) < box[2] and max(xs) > box[0] and min(ys) < box[3] and max(ys) > box[1]


def frame_liquids(pools, centre):
    """Lava pools of a town (world units, import_town.lava_pools) as frame-local prisms."""
    import lava
    from prepare_quake import SCALE
    out = []
    for p in pools:
        hull, top = lava.to_quake(p['hull'], p['top'], [centre[0], centre[1], 0.0], SCALE)
        out.append({'hull': [[round(x, 4), round(y, 4)] for x, y in hull], 'top': round(top, 4)})
    return out


def lava_section(pools):
    """The build's lava record (the trackers' converted status): mode and the pools by source cell."""
    import lava
    cells = {}
    for p in pools:
        x, y = lava.polygon_centroid(p['hull'])
        key = '%d,%d' % (math.floor(x / 8192), math.floor(y / 8192))
        cells[key] = cells.get(key, 0) + 1
    return {'mode': lava.lava_mode(), 'pools': len(pools), 'cells': dict(sorted(cells.items()))}


def source_stage(data, work, jobs, settings):
    """import_town.collect, or its verified earlier result: the run's own work folder when its receipt matches, else
    the area's catalogue from the unit cache (chim.source_units: kept across runs, BUILD-TESTER-32GB-OOM-67), else
    collect, whose files then go into the unit cache."""
    from import_town import collect, source_receipt
    from chim import source_units
    expected = source_receipt(data, settings)
    path = work / 'source-receipt.json'
    if path.is_file():
        previous = json.loads(path.read_text())
        if previous == expected:
            _log('source stage reused (inputs verified)')
            return json.loads((work / 'scenery/scenery-index.json').read_text())
        if any(previous.get(key) != expected[key] for key in ('geometry', 'files')):
            raise ValueError('Existing source stage was made from other inputs; use a new work folder')
        # A converter change invalidates only this source stage. Preserve the
        # earlier evidence without copying it or discarding the shared unit pool.
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        archive = work.with_name(work.name + '.stale-' + digest)
        suffix = 0
        while archive.exists():
            suffix += 1
            archive = work.with_name(work.name + '.stale-' + digest + '-' + str(suffix))
        work.rename(archive)
        _log('source conversion changed; earlier stage preserved in ' + archive.name)
    work.mkdir(parents=True, exist_ok=True)
    cache, inputs = source_units.unit(settings, expected)
    if source_units.restore(cache, inputs, work, expected):
        _log('source stage taken from the unit cache %s (inputs verified)' % source_units.UNIT)
        return json.loads((work / 'scenery/scenery-index.json').read_text())
    before = source_units.files_of(work)
    collect(data, work, jobs, settings)
    (work / 'source-receipt.json').write_text(source_units.receipt_text(expected))
    source_units.store(cache, inputs, work, before, work.name)
    return json.loads((work / 'scenery/scenery-index.json').read_text())


def harvest_numbers(harvest, data_files):
    """Placements the harvest step makes harvestable: the image removes them as baked statics
    (harvest_build.clear_baked), so the CHIM world leaves them out (the same set)."""
    from harvest_build import source_placements
    return {r['number'] for r in source_placements(harvest, data_files)[2]}


EFFECT_LAYERS = Path(__file__).resolve().parents[2] / 'config/chim-effect-layers.json'


def effect_layer_models(path=EFFECT_LAYERS):
    """{model path: entry} of config/chim-effect-layers.json: the original's animated, translucent effect layers that
    CHIM would draw solid and still (BLIGHT-CLOUD-HIDE-62, CHIM-DAGOTH-UR-RUIN-CYLINDER-44)."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    for key, entry in data['models'].items():
        if not entry.get('reason') or not entry.get('bug'):
            raise ValueError('CHIM effect layer without a reason and a bug: ' + key)
    return {effect_model_key(k): v for k, v in data['models'].items()}


def effect_model_key(model):
    """A record's model path as the effect layer list keys it: lower case, forward slashes, no meshes/ prefix."""
    key = str(model or '').replace('\\', '/').casefold()
    return key[len('meshes/'):] if key.startswith('meshes/') else key


def effect_layer_references(references, models=None):
    """(kept references, sorted numbers removed): the placements of the effect layers leave the CHIM world, so only
    the frames that place one change; nothing else is touched."""
    models = effect_layer_models() if models is None else models
    kept, removed = [], []
    for r in references:
        if effect_model_key(r.get('model')) in models:
            removed.append(r['number'])
        else:
            kept.append(r)
    return kept, sorted(removed)


def town_flora_numbers(town, flora, entries=None):
    """{reference number} of every placement the town flora draws in TOWN, in any representation (a mesh, a solid or a
    non-solid sprite): the references town_flora takes from the overlay's source index for the same region entries,
    before it leaves out what the town's scenery places. OUTDOOR-PLANTS-NOT-DRAWN-69: the Seyda Neen frame keeps the
    flora placements its dressing rule leaves out that the town flora does not draw (chim.seyda.restored_plants)."""
    from install_town_flora import town_entries
    from world_scenery import region_references
    entries = town_entries(town) if entries is None else entries
    if entries is None:
        return set()
    index = json.loads((Path(flora) / 'source/scenery-index.json').read_text(encoding='utf-8'))
    return {ref['number'] for entry in entries for ref in region_references(index, entry)}


def town_flora(town, flora, town_numbers, entries=None):
    """Town flora the image installs (install_town_flora: the same region entries,
    region_references and representation), minus what the town's scenery already places.

    Meshes become placements; a sprite (aw_flora, a point entity of the region maps that the
    frame map carries) becomes a collision-only placement when its source is solid, as the
    image's overlay adds a collision-only func_wall for it (prepare_world_flora). entries:
    the region entries (default install_town_flora.town_entries; Seyda Neen passes its own).
    Returns (flora scenery index, [references], {number: 'mesh' | 'collision_only'}) or None
    for a town without town flora."""
    from install_town_flora import town_entries
    from prepare_world_flora import effective_representation
    from world_scenery import region_references
    entries = town_entries(town) if entries is None else entries
    if entries is None:
        return None
    flora = Path(flora)
    index = json.loads((flora / 'source/scenery-index.json').read_text(encoding='utf-8'))
    receipt = json.loads((flora / 'tree-sprites.json').read_text(encoding='utf-8'))
    originals = {r['number']: r for r in receipt['placements']}
    picked = {}
    for entry in entries:
        for ref in region_references(index, entry):
            number = ref['number']
            if number in town_numbers or number in picked:
                continue
            original = originals[number]
            # region_references shifts z into the region's terrain frame; the CHIM frame keeps the original
            row = dict(ref, position=[*ref['position'][:2], ref['position'][2] + entry['origin'][2] / 0.25])
            row.update({k: original[k] for k in ('renderer_policy', 'requires_interaction', 'source_collision')})
            picked[number] = row
    modes = {}
    for n, r in picked.items():
        if effective_representation(r) != 'sprite':
            modes[n] = 'mesh'
        elif r['source_collision']['mode'] != 'nonsolid':
            modes[n] = 'collision_only'
    return index, [picked[n] for n in sorted(picked) if n in modes], modes


def add_town_flora(found, flora, models, textures, prepared, mesh_fps, selected, jobs, cache):
    """Append town_flora's result: its models (per mesh and mode, prepare_world_flora.mesh_profile),
    prepared meshes and placements. Returns the placed reference numbers."""
    from prepare_world_flora import mesh_profile
    findex, frefs, modes = found
    ftextures = len(textures)
    textures += findex['textures']
    farchive = Path(flora) / 'source/scenery.mwpak'
    fmodels, items = {}, []
    for mi, mode in sorted({(r['model_index'], modes[r['number']]) for r in frefs}):
        model = findex['models'][mi]
        profile = mesh_profile(model, [r for r in frefs if r['model_index'] == mi and modes[r['number']] == mode],
                               mode)
        fp = fingerprint('mesh', 'town flora', mesh_fingerprint(model, profile, findex['textures']))
        items.append((fp, (mi, model, profile, farchive, findex['textures'])))
        placed = dict(model, _profile=profile, _archive=str(farchive),
                      materials=[dict(m, texture_index=None if m.get('texture_index') is None
                                      else m['texture_index'] + ftextures) for m in model['materials']])
        if mode != 'mesh':
            placed['source'] = model['source'] + '#' + mode     # its own variants: collision only
        fmodels[(mi, mode)] = len(models)
        models.append(placed)
    keys = sorted(fmodels)
    for key, (fp, _), result in zip(keys, items, run_units('mesh', items, mesh_unit, jobs, cache)):
        prepared[fmodels[key]] = result
    mesh_fps.update(mesh_result_keys(items, prepared, [fmodels[key] for key in keys], 'town flora'))
    for ref in frefs:
        from chim.ownership import capture
        selected.append(dict(capture(ref), model_index=fmodels[(ref['model_index'], modes[ref['number']])]))
    return [r['number'] for r in frefs]


def build_town(town, data_files, out, palette, qbsp=None, jobs=None, settings_override=None, use_cache=True,
               rebuild_meshes=(), mesh_occluders=True, unit_cache=None, harvest=None, flora=None):
    """One town's world: build_areas([town], ...)."""
    return build_areas([town], data_files, out, palette, qbsp, jobs, settings_override, use_cache, rebuild_meshes,
                       mesh_occluders, unit_cache, harvest, flora)


HULL_FALLBACK_STEPS = 8      # meshes the heap fallback may turn back into chains


def build_areas(areas, data_files, out, palette, qbsp=None, jobs=None, settings_override=None, use_cache=True,
                rebuild_meshes=(), mesh_occluders=True, unit_cache=None, harvest=None, flora=None, legacy_run=None,
                texture_effects=(), far_terrain=True, hull_fallback_sdk=None, frame_cells=None):
    """build_world (one CHIM world, a frame per area) with the routed-hull heap fallback
    (COLLISION-TRACE-COST-33), for every caller of the shared builder. With hull_fallback_sdk (the Amiga SDK
    the heap gate probes the target sizes with) and auto hulls (mesh_geometry_env.model_hull_mode): while a
    frame's ring does not fit the CHIM zone and its peak ring holds routed meshes, the routed mesh with the
    fewest standing clipnodes keeps its chain (routed_hull.KEEP_CHAIN_VARIABLE) and the world is built again
    (every other unit comes from the cache). The receipt records it: hull_fallback = {kept_as_chain: [mesh
    stems], kept_as_chain_for_memory: count, reason}. The strict heap gate still runs after it (chim_build)."""
    args = (areas, data_files, out, palette, qbsp, jobs, settings_override, use_cache, rebuild_meshes,
            mesh_occluders, unit_cache, harvest, flora, legacy_run, texture_effects, far_terrain, frame_cells)
    receipt = build_world(*args)
    from mesh_geometry_env import model_hull_mode
    if hull_fallback_sdk is None or model_hull_mode() != 'auto':
        return receipt
    from routed_hull import KEEP_CHAIN_VARIABLE, keep_chain_set
    from chim.heap import require_heap
    from check_world_map_heap import compile_target_sizes
    sizes = compile_target_sizes(hull_fallback_sdk)[0]
    given = keep_chain_set()
    kept = sorted(given)
    heap_cache = (Path(unit_cache) / 'heap') if unit_cache and use_cache else None
    previous = os.environ.get(KEEP_CHAIN_VARIABLE)
    try:
        for _ in range(HULL_FALLBACK_STEPS):
            try:
                require_heap(out, sizes=sizes, jobs=jobs or 1, cache_dir=heap_cache)
                break
            except ValueError:
                pass
            candidate = routed_peak_mesh(out, set(kept))
            if candidate is None:
                break          # nothing left to fall back on: the strict heap gate reports the failure
            kept.append(candidate)
            os.environ[KEEP_CHAIN_VARIABLE] = ','.join(sorted(kept))
            _log('hull fallback: %s keeps its chain; building the world again' % candidate)
            receipt = build_world(*args)
    finally:
        if previous is None:
            os.environ.pop(KEEP_CHAIN_VARIABLE, None)
        else:
            os.environ[KEEP_CHAIN_VARIABLE] = previous
    fallback = [k for k in kept if k not in given]
    if fallback:
        receipt['hull_fallback'] = {'kept_as_chain': fallback, 'kept_as_chain_for_memory': len(fallback),
                                    'reason': 'a ring over the CHIM zone with routed hulls'}
        write_json(Path(out) / 'chim-receipt.json', receipt)
    return receipt


def routed_peak_mesh(out, kept):
    """The routed mesh (stem) with the fewest standing clipnodes in the peak ring of the first frame over the
    zone (OUT/chim-heap.json peak_models; routed: OUT/chim-receipt.json routed_hulls), or None."""
    import json
    import struct
    from chim import format as F
    from chim.validate import Failures, load_world
    from hull_chain_audit import hull_depth
    report = json.loads((Path(out) / 'chim-heap.json').read_text(encoding='utf-8'))
    bad = [f for f in report.get('frames', []) if not f['ok']]
    if not bad:
        return None
    _, _, _, _, models, _ = load_world(out, Failures())
    routed = set(json.loads((Path(out) / 'chim-receipt.json').read_text(encoding='utf-8')).get('routed_hulls', []))
    best = None
    for i in bad[0].get('peak_models', []):
        stem = models[i]['name'].split('@')[0]
        if stem in kept or models[i]['name'] not in routed:
            continue
        lumps = F.read_brush_image(models[i]['image'])
        root = struct.unpack_from('<9f7i', lumps[14])[10]
        reach, _depth = hull_depth(lumps[9], root) if lumps[9] else (0, 0)
        if best is None or (reach, stem) < best:
            best = (reach, stem)
    return best[1] if best else None


def build_world(areas, data_files, out, palette, qbsp=None, jobs=None, settings_override=None, use_cache=True,
                rebuild_meshes=(), mesh_occluders=True, unit_cache=None, harvest=None, flora=None, legacy_run=None,
                texture_effects=(), far_terrain=True, frame_cells=None):
    """One CHIM world holding a frame per area (town id of config/towns.json), stored once across them.

    rebuild_meshes: mesh sources whose units are built again (as after a converter change for them);
    unit_cache: folder of the unit cache (default OUT/work/chim-units), e.g. one kept between builds, or a
    UnitCache (chim.units.PooledUnitCache: the run's folder backed by the shared storage pool);
    harvest: the harvest step's output (its placements are left out, as the image removes them);
    flora: the world flora assets (the town flora the image installs is added, as meshes);
    legacy_run: the legacy builder's run folder, the source of Seyda Neen's frame (chim.seyda);
    texture_effects: effect files (.chimfx, chim.texfx) applied to the textures they target, in order,
    after the sky-bank translation (none by default);
    far_terrain: write each frame's far terrain layer, OUT/far/<cx>_<cy>.far (chim.far; on by default,
    False only for comparisons: the frame map then has no far land).
    frame_cells: the cells with a frame of their own in the world these frames belong to (chim.ownership
    select_compiled_apron: a neighbour's piece wholly outside a region frame is held by its own cell's frame);
    default the region frames of AREAS; a CHIMport run, which builds a cell's frame as a world of its own, gives the
    cells of the world it stands for.
    Writes OUT/chim/, OUT/chim-source.json (a section per frame) and OUT/chim-receipt.json."""
    from build_jobs import resolve_jobs
    from mwad.paths import ensure_external, resolve_data_files
    if os.environ.get('AMIWIND_TEXINFO_SNAP'):
        raise ValueError('The CHIM builder does not support --texinfo-snap (format 0.2)')
    areas = list(dict.fromkeys(areas))
    if not areas:
        raise ValueError('No CHIM area')
    t0 = time.time()
    timer = Timer()
    data = resolve_data_files(data_files)
    out = ensure_external(out, 'CHIM output')
    out.mkdir(parents=True, exist_ok=True)
    jobs = resolve_jobs(jobs)
    if isinstance(unit_cache, UnitCache):
        cache = unit_cache if use_cache else UnitCache(None)   # e.g. chim.units.PooledUnitCache (shared pool)
    else:
        cache = UnitCache((Path(unit_cache) if unit_cache else out / 'work' / 'chim-units') if use_cache else None)
    pal_bytes = Path(palette).read_bytes()
    from chim import source_memo
    source_memo.install()       # the areas prepared here reuse the model reads and master parse (B5)
    harvest_set = harvest_numbers(harvest, data) if harvest else set()
    specs, sections, parity, meshes = [], [], {}, 0
    # Where the frames' inputs are held (chim.frame_store, BUILD-CHIM-MAIN-MEMORY-46): the disk method (default) keeps
    # them in the stage's scratch folder, written by the worker that made each one, and this process loads one frame
    # at a time; the intern method keeps them here with their repeated bytes held once; memory, the method before.
    from chim import frame_store
    frames_mode = frame_store.mode()
    store = frame_store.Store(out) if frames_mode == 'disk' else None
    interner = frame_store.Interner() if frames_mode != 'memory' else None
    # CHIM region frames (one cell each, registered generated areas) are prepared side by side, one area per
    # worker: each area's own steps (its source catalogue, terrain audits, ground samples) are serial, so one
    # area at a time kept most cores idle for the first 35 to 45 minutes of a 270-frame stage
    # (BUILD-CHIM-STAGE-IDLE-START-36). Towns keep the whole job budget, one after another. Same results.
    from town_config import generated_areas
    generated = generated_areas()
    regional = [t for t in areas if t in generated]
    if frame_cells is None:
        frame_cells = sorted({tuple(generated[t]['source_cell']) for t in regional if 'source_cell' in generated[t]})
    frame_cells = [tuple(c) for c in frame_cells]
    prepared = {}
    if len(regional) > 1 and jobs > 1:
        # The towns too, first, each on one worker, beside the region frames (B5, v0.0.42): prepared after them
        # with the whole budget they kept 1-5 of 24 cores busy for 2-3 minutes (dev5). With few region frames
        # (a sandbox) or AMIWIND_CHIM_TOWN_PREP=after (the method before v0.0.42) they still follow, one after
        # another, with every worker. Same frames either way.
        towns = [t for t in areas if t not in generated] if towns_beside(len(regional), jobs) else []
        import build_profile      # timed phases: start/end lines with time and cores (never part of a key)
        with build_profile.phase('CHIM world: areas side by side', '%d region frames, %d towns'
                                 % (len(regional), len(towns))):
            prepared = prepare_areas_parallel(towns + regional, generated, data, out, pal_bytes, qbsp, jobs, cache,
                                              timer, settings_override, rebuild_meshes, mesh_occluders, harvest_set,
                                              flora, legacy_run=legacy_run, frame_cells=frame_cells, store=store,
                                              interner=interner if store is None else None)
    import build_profile
    turn = [t for t in areas if t not in prepared]
    turn_timer = build_profile.phase('CHIM world: areas in turn', '%d areas' % len(turn)).__enter__() if turn else None
    for town in areas:
        if town in prepared:
            spec, section, parity[town], count = prepared.pop(town)
            specs.append(spec)
            sections.append(section)
            meshes += count
            continue
        if town == 'seyda':
            from chim import seyda
            spec, section, parity[town], count = seyda.prepare_area(
                legacy_run, data, out / 'work' / town, pal_bytes, qbsp, jobs, cache, timer, settings_override,
                rebuild_meshes, mesh_occluders, harvest_set, flora)
        else:
            spec, section, parity[town], count = prepare_area(
                town, data, out / 'work' / town, pal_bytes, qbsp, jobs, cache, timer, settings_override,
                rebuild_meshes, mesh_occluders, harvest_set, flora, frame_cells)
        # fail fast (BUILD-CHIM-VALIDATE-LATE-36): this frame's terrain geometry is checked now, not after
        # every other frame is built; the whole-world validation still runs at the end (chim_build --validate)
        with timer.section('early frame checks'):
            from chim.validate import early_frame_failures
            early = early_frame_failures(spec, section, town, jobs)
        if early:
            raise ValueError('CHIM frame checks failed (%d): %s' % (len(early), '; '.join(early[:5])))
        if store is not None:
            spec = frame_store.spill(store.folder, town, spec)
        elif interner is not None:
            interner.spec(spec)
        specs.append(spec)
        sections.append(section)
        meshes += count
    if turn_timer is not None:
        turn_timer.__exit__(None, None, None)
    # timed (no silent phase): between the areas and the visibility rows (BUILD-CHIM-SERIAL-SECTIONS-44)
    between = build_profile.phase('CHIM world: aprons, ownership and effects', '%d frames' % len(specs)).__enter__()
    from chim.apron_policy import reconcile
    apron_dispositions = reconcile(specs, sections, out, set(regional), flora)
    from chim.apron_policy import supplement_seyda
    supplied = supplement_seyda(specs, sections)
    apron_dispositions += supplied
    if supplied:
        from chim.seyda import write_source_metadata, _config
        from town_grid import reference_ownership
        from chim.ownership import original
        section = next(s for s in sections if s['town'] == 'seyda')
        audited = json.loads((Path(legacy_run) / 'work/generated/seyda-neen/placements.json').read_text())
        by_number = {r['number']: r for r in audited}
        selected = []
        for row in section['frame_ownership']['references']:
            ref = by_number[row['original']['number']]
            if original(ref) != row['original']:
                raise ValueError('Seyda apron owner differs from original audit')
            selected.append(ref)
        write_source_metadata(legacy_run, out / 'work/seyda', selected, harvest_set)
        section['reference_ownership'] = reference_ownership(selected, _config())
    # the frames the aprons and the Seyda supplement loaded (and may have changed in place) go back to the store
    frame_store.settle(specs)
    from chim.ownership import source_failures
    ownership_errors = source_failures(sections)
    if ownership_errors:
        raise ValueError('CHIM source ownership: ' + '; '.join(ownership_errors[:10]))
    effects = [load_effect(path) for path in texture_effects]
    applied = []
    for spec in specs:
        if effects or store is None:
            spec['textures'], record = apply_effects(spec['textures'], effects, pal_bytes)
            frame_store.settle([spec])
        else:
            record = []           # apply_effects with no effect: the textures as they are, no record
        applied.append(record)
    between.__exit__(None, None, None)
    receipt = build_frames(out, specs, settings_override, TERRAIN_LIGHT, jobs=jobs, cache=cache, timer=timer,
                           store=store, interner=interner)
    receipt['apron_dispositions'] = apron_dispositions
    receipt['collision_union_fallbacks'] = sorted({m for s in specs for m in s['fallbacks']})
    receipt['collision_union_fallback_reasons'] = dict(sorted(
        {m: r for s in specs for m, r in s.get('fallback_reasons', {}).items()}.items()))
    # models whose standing hull is routed (routed_hull): the heap fallback's candidates (chim_build)
    receipt['routed_hulls'] = sorted({m for s in specs for m in s.get('routed_hulls', [])})
    # compiled model hulls checked against their pieces (CHIM-COMPILED-HULL-SHORT-36): every one the compiler
    # left short or floating, and every one patched (build setting model_hull_patch)
    found = {c['model']: c for s in specs for c in s.get('hull_checks', [])}
    receipt['compiled_model_hulls'] = {
        'checked': len(found), 'patch': model_hull_patch_on(settings_override),
        'inexact': sorted('%s short %s over %s' % (n, c['short'], c['over']) for n, c in found.items()
                          if c['short'] > 0 or c['over'] > 0),
        'patched': sorted('%s +%d nodes' % (n, c.get('patched_nodes', 0)) for n, c in found.items()
                          if c.get('patched_rounds'))}
    # The frames' far terrain (chim.far): resident distant land, a sidecar of each frame map.
    with timer.section('far terrain'), build_profile.phase('CHIM world: far terrain', '%d frames' % len(specs)):
        from chim.far import write_layers
        receipt['far_terrain'] = (write_layers(out, [s['frame'] for s in specs], data, jobs=jobs)
                                    if far_terrain else [])
    # The frames' whole-structure cut groups and the fog check (chim.cuts, CHIM-BRIDGE-POP-PIECES-44): a sidecar
    # of each frame map; a world with a distance cut nearer than its fog end is refused here.
    with timer.section('cut groups'), build_profile.phase('CHIM world: cut groups and fog check',
                                                          '%d frames' % len(specs)):
        from chim.cuts import write_groups
        rows = write_groups(out, jobs=jobs)
        receipt['cut_groups'] = {'frames': len(rows), 'structures': sum(r['structures'] for r in rows),
                                 'members': sum(r['members'] for r in rows),
                                 'fog_check': 'passed (no cut nearer than the fog end)'}
    written = build_profile.phase('CHIM world: source and receipt', '%d frames' % len(specs)).__enter__()
    source = {'builder': BUILDER, 'chim_version': CHIM_VERSION, 'world_format': receipt['world_format'],
              'areas': areas, 'frames': sections}
    from chim.ownership import bind_index
    bind_index(out, source)
    write_json(out / 'chim-source.json', source, split=[('frames',)], jobs=jobs)
    # Lava pools converted, by source cell (the trackers' converted status, tools/cell_lava.py).
    lava_cells = {}
    for s in sections:
        for cell, n in ((s.get('lava') or {}).get('cells') or {}).items():
            lava_cells[cell] = lava_cells.get(cell, 0) + n
    import lava
    receipt['lava'] = {'mode': lava.lava_mode(),
                       'pools': sum(lava_cells.values()), 'cells': dict(sorted(lava_cells.items()))}
    receipt.update(town=areas[0], areas=areas, source_placements=sum(len(s['placements']) for s in sections),
                   meshes=meshes, parity=parity[areas[0]] if len(areas) == 1 else parity,
                   rebuild_meshes=sorted(rebuild_meshes),
                   texture_effects=[{'name': e['name'], 'file': e['file'], 'sha256': e['sha256'],
                                     'textures': sorted({t for rec in applied for r in rec if r['name'] == e['name']
                                                         for t in r['textures']})} for e in effects],
                   )
    # Areas whose own config sets the large-model cut (AREA_CUT_KEYS), recorded only when one does, so other
    # receipts stay byte-identical; the build-wide --cut-models-over wins and is in receipt['settings']
    from town_config import load_settings as _area_settings
    area_cut = {}
    for a in areas:
        try:
            own = _area_settings(a)
        except (KeyError, ValueError, OSError):
            continue
        keys = {k: own[k] for k in AREA_CUT_KEYS if k in own}
        if keys:
            area_cut[a] = dict(keys, applied=area_cut_settings(own, settings_override).get('cut_models_over'))
    if area_cut:
        receipt['area_cut'] = area_cut
    ocean_sources = [s['ocean_runtime'] for s in sections if 'ocean_runtime' in s]
    if ocean_sources:
        receipt['ocean_runtime'] = {
            'cells': [s['cell'] for s in ocean_sources],
            'original_records': sum(len(s['references']) for s in ocean_sources),
            'deferred_records': sum(len(s['references']) for s in ocean_sources),
            'converted_records': 0, 'native_verified': False, 'packaged': False}
    write_json(out / 'chim-receipt.json', receipt, split=RECEIPT_LISTS, jobs=jobs)
    # Worker count, unit cache hits and wall time: a diagnostic beside the receipt, so the receipt is
    # byte-reproducible (BUILD-OUTPUTS-NOT-REPRODUCIBLE-33); chim/stats.py reads it for its build figures. The
    # visibility units' code key: the next build's start-up plan says whether it changed
    # (tools/chim_visibility_forecast.py, BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76).
    from chim.units import tool_fingerprint
    write_json(out / TIMING_FILE, {'jobs': jobs, 'units': cache.stats, 'timing': timer.report(),
                                   'wall_seconds': round(time.time() - t0, 1),
                                   'unit_codes': {'pvs': tool_fingerprint('pvs')}})
    written.__exit__(None, None, None)
    _log('units: ' + ', '.join('%s %d built %d reused' % (k, v.get('built', 0), v.get('reused', 0))
                               for k, v in sorted(cache.stats.items())))
    refused = sum(v.get('write_refused', 0) for v in cache.stats.values())
    if refused:
        _log('cache write refused: %d units built locally, not stored (BUILD-CACHE-OWNER-FAILS-STAGE-34)' % refused)
    _log('wrote %s (%.1f s wall, %.1f s CPU)' % (out / 'chim', time.time() - t0, timer.report()['cpu_seconds']))
    if interner is not None and interner.seen:
        _log('frames (%s method): %s' % (frames_mode, interner.summary()))
    if store is not None:
        store.close()             # the frame store is scratch: gone once the world is written
    return receipt


# The receipt's long lists, encoded on the worker pool when it is written (chim.world.write_json split)
RECEIPT_LISTS = [('files',), ('frames',), ('far_terrain',), ('model_aliases',)]


def detail_budget(name):
    """{lower-case mesh source: visual triangle target} of a named budget in config/chim-detail-budgets.json
    ({} for None). Dense areas (Vivec's statues, the Ministry of Truth) only when the build names one."""
    if not name:
        return {}
    import json
    data = json.loads((Path(__file__).resolve().parents[2] / 'config/chim-detail-budgets.json').read_text(encoding='utf-8'))
    if name not in data['budgets']:
        raise ValueError('Unknown detail budget: %s' % name)
    return {k.replace(chr(92), '/').lower(): int(v) for k, v in data['budgets'][name].items()}


SHORELINE_MODES = ('on', 'off')   # chim_build.py --terrain-shoreline (CHIM-STITCH-SHORELINE-36)


def shoreline_ground(sample, materials, low, high, step, liquids=(), shoreline=True, grid_origin=(0.,0.), detail=(),
                     land_fit=None):
    """The frame's ground as the legacy region maps triangulate it: every tile through
    prepare_world_regions.terrain_triangles (the shared sampler; Seyda Neen's frame uses it too), over
    sample(x, y) -> (height, material) in frame-local units. A tile where land and water flip between
    the 32-unit samples gets them inserted (shoreline refinement); every other tile is its two plain
    triangles 0-1-2, 0-2-3, exactly the corner grid. Each triangle takes its tile's material
    (materials: rows by y, one per tile, as the plain grid). Returns a chim.ground.TriangleGround
    with .refined = {(i, j)} of the refined tiles. detail: further tiles (their low corners) that keep the
    original 32-unit LAND samples, as the lava tiles do (resident_detail_tiles).
    land_fit: the land fit's tolerance (chim.land_fit.TOLERANCE; None: the method before). A tile whose ground
    would stand more than it off the original LAND on walkable dry land (over it, or under it on a slope too steep to
    stand on; chim.land_fit.tile_over) takes original samples (terrain_triangles land_fit). One that still does at
    a point of its border has that edge's samples laid on both tiles of the edge; one that still does after that
    (or inside it) keeps every original sample (full detail), its neighbours the shared edges' samples; until no tile
    does (TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75). .land_fit = {(i, j)} of the tiles the land fit laid otherwise
    than the method before, .land_fit_full = {(i, j)} of those it laid in full, .land_fit_edges = the edges it laid
    with their samples (('h' along x | 'v' along y, x, y) of the edge's lower corner)."""
    from chim.ground import TriangleGround
    from prepare_world_regions import STEP, Terrain, terrain_triangles
    if step != STEP:
        raise ValueError('The shoreline refinement needs %d-unit terrain tiles' % STEP)

    class _Sampler(Terrain):
        def __init__(self):            # no survey packet: the frame's own sampler
            pass

        def sample(self, x, y):
            return sample(x, y)

    terrain = _Sampler()
    if not shoreline:
        terrain.shoreline_detail = lambda x, y: False
    # CHIM-LAVA-TERRAIN-SPIKES-38: use the legacy lava sampler locally,
    # including intermediate samples on adjoining coarse tiles' edges.
    detailed = set(detail)
    for pool in liquids:
        xs, ys = zip(*pool['hull'])
        for y in range(math.floor(min(ys) / step) * step,
                       math.floor(max(ys) / step) * step + step, step):
            for x in range(math.floor(min(xs) / step) * step,
                           math.floor(max(xs) / step) * step + step, step):
                detailed.add((x, y))
    xs = list(range(int(low[0]), int(high[0]), step))
    ys = list(range(int(low[1]), int(high[1]), step))
    fit_full = set()                        # low corners the land fit lays in full
    fit_edges = set()                       # edges the land fit lays with their samples: ('h' | 'v', x, y) of the
                                            # edge's lower corner, 'h' along x, 'v' along y

    def tile_edges(x, y):
        """The edge keys of the tile at (x, y), south, east, north, west (terrain_triangles' order)."""
        return (('h', x, y), ('v', x + step, y), ('h', x, y + step), ('v', x, y))

    def lay(i, j, fit=land_fit, before=False):
        x, y = xs[i], ys[j]
        full = detailed if before else detailed | fit_full
        neighbours = ((x, y-step), (x+step, y), (x, y+step), (x-step, y))
        edges = [edge for edge, neighbour in enumerate(neighbours)
                 if neighbour in full or (not before and tile_edges(x, y)[edge] in fit_edges)]
        full_detail = (x, y) in full
        rows = [[list(p) for p in tri] for tri in terrain_triangles(terrain, x, y, edges, full_detail, grid_origin,
                                                                    None if full_detail or before else fit)]
        return rows, bool(full_detail or edges or terrain.shoreline_detail(x, y) or len(rows) != 2)

    laid = {(i, j): lay(i, j) for j in range(len(ys)) for i in range(len(xs))}
    fitted, fitted_full = set(), set()
    if land_fit is not None:
        from chim.land_fit import Original, tile_over
        height = lambda x, y: sample(x, y)[0]

        def misses(t):
            """The tile's worst point (off, x, y) when it stands more than the tolerance off, else None."""
            if (xs[t[0]], ys[t[1]]) in detailed or (xs[t[0]], ys[t[1]]) in fit_full:
                return None             # full detail: the original samples themselves
            over = tile_over(Original(height, xs[t[0]], ys[t[1]], step, grid_origin), laid[t][0])
            return over if over is not None and over[0] > land_fit else None

        def border_edge(t, px, py):
            """The key of the tile's edge the point lies on, None inside."""
            x, y = xs[t[0]], ys[t[1]]
            for key, on in zip(tile_edges(x, y), (abs(py - y), abs(px - x - step), abs(py - y - step), abs(px - x))):
                if on < 1e-6:
                    return key
            return None

        index = {(x, y): (i, j) for j, y in enumerate(ys) for i, x in enumerate(xs)}
        todo = set(laid)
        while todo:
            # a tile its samples did not bring onto the land at a point of its border takes that edge's samples, on
            # both tiles of the edge; one that still misses there, or misses inside, keeps every original sample, its
            # neighbours the shared edges. Either can move the neighbours' ground, so they are measured again
            worst = {t: m for t in todo for m in (misses(t),) if m is not None}
            if not worst:
                break
            touched, earlier = set(), set(fit_edges)
            for t, (_, px, py) in sorted(worst.items()):
                key = border_edge(t, px, py)
                i, j = t
                if key is not None and key not in earlier:
                    # the edge this round (both of its tiles may name it): laid with its samples on both
                    fit_edges.add(key)
                    kind, ex, ey = key
                    other = (ex, ey - step) if kind == 'h' else (ex - step, ey)
                    touched.update(u for u in (t, index.get(other)) if u is not None)
                else:
                    fitted_full.add(t)
                    fit_full.add((xs[i], ys[j]))
                    touched.update(u for u in ((i, j), (i, j - 1), (i + 1, j), (i, j + 1), (i - 1, j)) if u in laid)
            for t in touched:
                laid[t] = lay(*t)
            todo = touched
        # the tiles the land fit changed: laid otherwise than the method before would lay them
        fitted = fitted_full | {t for t, (rows, refined_tile) in laid.items()
                                if refined_tile and t not in fitted_full and rows != lay(*t, before=True)[0]}
    tris, refined = [], set()
    for j in range(len(ys)):
        for i in range(len(xs)):
            rows, refined_tile = laid[(i, j)]
            if refined_tile:
                refined.add((i, j))
            m = int(materials[j][i])
            tris.extend((tri, m) for tri in rows)
    size = ((int(high[0]) - int(low[0])) // step, (int(high[1]) - int(low[1])) // step)
    ground = TriangleGround(tris, step, low, size)
    ground.refined = refined
    ground.land_fit = fitted
    ground.land_fit_full = fitted_full
    ground.land_fit_edges = fit_edges
    return ground


def land_fit_check(name, height, low, high, step, ground, heights, centre, enforced=True, scale=0.25):
    """The frame ground as it ships against the original LAND surface (height(x, y), frame-local), exactly, on
    walkable dry land (chim.land_fit.failures): a tile standing more than one step (chim.land_fit.TOLERANCE) off it,
    over it or under it on a slope too steep to stand on, refuses the frame (ValueError naming the line, its reason,
    the count and the worst tiles). ground: the frame's TriangleGround, or None for the plain grid of corner HEIGHTS.
    ENFORCED False (the land fit off, the method before): measured and printed, not refused. Returns the failures
    [(off, i, j, x, y)]."""
    from chim.land_fit import failure_text, failures
    misses = failures(height, low, high, step, ground=ground, heights=heights,
                      grid_origin=tuple(v * scale for v in centre))
    if misses and enforced:
        raise ValueError(failure_text(name, misses, scale, centre=centre))
    if misses:
        print('[chim] %s: measured, not enforced (terrain_land_fit off): %s'
              % (name, failure_text(name, misses, scale, centre=centre)), flush=True)
    return misses


RESIDENT_DETAIL_MODES = ('on', 'off')
RESIDENT_DETAIL_REACH = 48      # actor_grounding's search radius (32) + the widest idle sole (~8) + a margin
RESIDENT_GROUND_BAND = 32       # a resident within this height of the original ground stands on the terrain


def resident_detail_on(settings_override):
    mode = (settings_override or {}).get('terrain_resident_detail', 'on')
    if mode not in RESIDENT_DETAIL_MODES:
        raise ValueError('Unknown terrain resident detail mode: %s' % mode)
    return mode == 'on'


SEYDA_COLLISION_MODES = ('chim', 'legacy')


def seyda_collision_mode(settings_override):
    """How the Seyda Neen frame (chim.seyda) converts its models' collision (settings_override 'seyda_collision'):
    'chim' (default from v0.0.54), the CHIM model builder's rules as every other CHIM area (chim_collision_rules);
    'legacy', the Seyda Neen scenery's own profiles, the method before."""
    mode = (settings_override or {}).get('seyda_collision', 'chim')
    if mode not in SEYDA_COLLISION_MODES:
        raise ValueError('Unknown Seyda Neen collision mode: %s' % mode)
    return mode


def chim_collision_rules(profile, source, flight=False):
    """PROFILE with the CHIM model builder's collision rules for the mesh SOURCE, as prepare_area's mesh loop sets
    them (keep the two the same): the stair-plate rules, the visible-tread rule, stair collision method 1 for a mesh
    with a flight (FLIGHT), the measured hull-surface table, the standing-room table and the underside mode. For the
    frames that take their profiles from elsewhere (the Seyda Neen frame's legacy scenery, chim.seyda). The floor-room
    rule (floor_room.py, the meshes of its measured table) is the mesh loop's only: these frames keep the method
    before, and chim.units.run_units refuses a floor_room profile on their plain workers."""
    from mesh_geometry import SURFACE_LOSS, UNDERSIDE_DEPTH, STANDING_ROOM_DEPTH
    from mesh_geometry_env import underside_mode, hull_points_mode, standing_room_applies
    from stair_collision_env import stair_collision_method
    profile = dict(profile, stair_plates=True, visible_treads=True)
    if flight and stair_collision_method() == '1':
        profile['stair_collision'] = 'mesh'
    hull_points = hull_points_mode()
    key = source.replace(chr(92), '/').casefold()
    if hull_points == 'all' or (hull_points in ('table', 'table-whole') and key in hull_surface_table()):
        profile['hull_surface_loss'] = SURFACE_LOSS
        if hull_points == 'table-whole':
            profile['hull_surface_points'] = 'all'
    if standing_room_applies(source):
        profile['standing_room'] = STANDING_ROOM_DEPTH
    underside = underside_mode()
    if underside == 'whole':
        profile['underside_whole'] = UNDERSIDE_DEPTH
    elif underside in ('rule', 'split'):
        profile['underside_plates'] = UNDERSIDE_DEPTH
        if underside == 'split':
            profile['underside_split'] = True
    return profile


DOOR_DETAIL_MODES = ('on', 'off')
DOOR_DETAIL_REACH = 64          # the use reach (56) and the standing box in front of the door
DOOR_GROUND_BAND = 64           # a load door within this height of the original ground stands on the terrain


def door_detail_on(settings_override):
    """Original LAND samples at load doors whose coarse ground misses the original (settings_override
    'terrain_door_detail': on, the default from v0.0.54; off, the method before)."""
    mode = (settings_override or {}).get('terrain_door_detail', 'on')
    if mode not in DOOR_DETAIL_MODES:
        raise ValueError('Unknown terrain door detail mode: %s' % mode)
    return mode == 'on'


def door_detail_tiles(references, settings, height, heights, low, high, step):
    """{(x, y)}: low corners of the frame's terrain tiles that keep the original LAND samples because a load door
    (a DOOR with a destination) stands on the ground there and the coarse tiles (the corner HEIGHTS every STEP units
    from LOW) stand more than a step over the original ground under it (height(x, y), frame-local): the entrance sits in
    a dip narrower than a tile, so the coarse ground buries its threshold (the Dwemer doors of Nchuleft and Bthungthumz:
    the chunk ground 170 to 190 units over a threshold the original ground meets, DOOR-USE-COLLISION-FILLED-53). Every
    tile within DOOR_DETAIL_REACH of the door is listed, inside the ground box: the form of resident_detail_tiles for
    entrances. A door up on a building or a tower (more than DOOR_GROUND_BAND over the original ground) is not."""
    from player_hull import STEP_HEIGHT
    centre, scale = settings['centre'], settings['scale']
    tiles = set()
    for ref in references:
        if ref.get('type') != 'DOOR' or not ref.get('destination'):
            continue
        x, y = [(ref['position'][k] - centre[k]) * scale for k in range(2)]
        z = ref['position'][2] * scale
        i, j = math.floor((x - low[0]) / step), math.floor((y - low[1]) / step)
        if not (0 <= j < len(heights) - 1 and 0 <= i < len(heights[0]) - 1):
            continue
        try:
            ground = height(x, y)
        except KeyError:
            continue
        if abs(z - ground) > DOOR_GROUND_BAND:
            continue
        fx, fy = (x - low[0]) / step - i, (y - low[1]) / step - j
        coarse = (heights[j][i] * (1 - fx) * (1 - fy) + heights[j][i + 1] * fx * (1 - fy)
                  + heights[j + 1][i] * (1 - fx) * fy + heights[j + 1][i + 1] * fx * fy)
        if coarse - ground <= STEP_HEIGHT:
            continue            # the coarse ground holds the door (or lies under it: the player steps down to it)
        for tx in range(math.floor((x - DOOR_DETAIL_REACH - low[0]) / step),
                        math.floor((x + DOOR_DETAIL_REACH - low[0]) / step) + 1):
            for ty in range(math.floor((y - DOOR_DETAIL_REACH - low[1]) / step),
                            math.floor((y + DOOR_DETAIL_REACH - low[1]) / step) + 1):
                tile = (low[0] + tx * step, low[1] + ty * step)
                if low[0] <= tile[0] < high[0] and low[1] <= tile[1] < high[1]:
                    tiles.add(tile)
    return tiles


FIXUP_HEIGHT_TOLERANCE = 0.5    # a listed fix-up vertex height must be the original LAND height there (else refused)
FIXUP_CHECK_GRID = 8.0          # the default spacing of the fix-up box check
FIXUP_CHECK_TOLERANCE = 4.0     # the default: the checked box lies within this of the original surface


def terrain_fixups(settings, low, high):
    """The town config's hand-listed ground fix-ups ('terrain_fixups', docs/TOWN_IMPORT.md), checked, or None:
    {'bug': ID, 'vertices': [(x, y, z)], 'check': {'box': ((x0, y0), (x1, y1)), 'grid': g, 'tolerance': t} or None}.
    Every point lies inside the frame's ground box [LOW, HIGH) (frame-local units); each height is the original
    LAND height at its point (apply_terrain_fixups refuses one that is not)."""
    rows = settings.get('terrain_fixups')
    if rows is None:
        return None

    def number(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

    def inside(p):
        return low[0] <= p[0] < high[0] and low[1] <= p[1] < high[1]

    if not isinstance(rows, dict) or not isinstance(rows.get('bug'), str) or not rows['bug'].strip():
        raise ValueError('terrain_fixups must be an object naming its bug')
    vertices = rows.get('vertices')
    if not isinstance(vertices, list) or not vertices:
        raise ValueError('terrain_fixups.vertices must be a list of [x, y, height]')
    seen, out = set(), []
    for row in vertices:
        if not isinstance(row, list) or len(row) != 3 or not all(number(v) for v in row) or not inside(row):
            raise ValueError('A terrain fix-up vertex must be [x, y, height] inside the frame ground: %s' % (row,))
        if (row[0], row[1]) in seen:
            raise ValueError('Duplicate terrain fix-up vertex: %s' % (row,))
        seen.add((row[0], row[1]))
        out.append(tuple(float(v) for v in row))
    check = rows.get('check')
    if check is not None:
        box = check.get('box') if isinstance(check, dict) else None
        if (not isinstance(box, list) or len(box) != 2
                or any(not isinstance(p, list) or len(p) != 2 or not all(number(v) for v in p) for p in box)
                or not (inside(box[0]) and inside(box[1])) or not (box[0][0] < box[1][0] and box[0][1] < box[1][1])):
            raise ValueError('terrain_fixups.check.box must be [[x0, y0], [x1, y1]] inside the frame ground')
        grid, tol = check.get('grid', FIXUP_CHECK_GRID), check.get('tolerance', FIXUP_CHECK_TOLERANCE)
        if not number(grid) or grid <= 0 or not number(tol) or tol < 0:
            raise ValueError('terrain_fixups.check needs a positive grid and a tolerance of 0 or more')
        check = {'box': ((float(box[0][0]), float(box[0][1])), (float(box[1][0]), float(box[1][1]))),
                 'grid': float(grid), 'tolerance': float(tol)}
    return {'bug': rows['bug'], 'vertices': out, 'check': check}


def insert_ground_vertex(ground, point):
    """GROUND (chim.ground.TriangleGround) with a vertex at POINT (x, y, z): every triangle holding the point in
    plan (inside it, or on an edge: both triangles of the edge) is split around it, every other triangle stays;
    (new ground, number of triangles split). The ground stays closed: a vertex on an edge splits both sides alike."""
    from chim.ground import TriangleGround, _bary
    x, y, z = point
    tris, split = [], 0
    for key in sorted(ground.tiles):
        for tri, m in ground.tiles[key]:
            if min(_bary(tri, x, y)) < -1e-8:
                tris.append((tri, m))
                continue
            split += 1
            for k in range(3):
                a, b = tri[k], tri[(k + 1) % 3]
                if (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]) > 1e-8:
                    tris.append(([a, b, (float(x), float(y), float(z))], m))
    out = TriangleGround(tris, ground.step, ground.low, ground.size)
    out.refined = set(getattr(ground, 'refined', ()))
    return out, split


def original_surface(height, x, y, grid_origin=(0., 0.)):
    """The original LAND surface at (x, y), frame-local, as the game draws its 32-unit quads: the four samples around
    the point (height(x, y): the sample height) with the game's parity diagonals (even global parity 0-2, odd 1-3,
    as terrain_triangles lays a full-detail tile); GRID_ORIGIN translates frame-local points to the global grid."""
    gx, gy = x + grid_origin[0], y + grid_origin[1]
    ix, iy = math.floor(gx / 32), math.floor(gy / 32)
    fx, fy = gx / 32 - ix, gy / 32 - iy
    bx, by = ix * 32 - grid_origin[0], iy * 32 - grid_origin[1]
    a, b, c, d = (height(bx, by), height(bx + 32, by), height(bx + 32, by + 32), height(bx, by + 32))
    if (ix + iy) % 2 == 0:
        return a + (b - a) * fx + (c - b) * fy if fx >= fy else a + (c - d) * fx + (d - a) * fy
    return (a + (b - a) * fx + (d - a) * fy) if fx + fy <= 1 else (c + (d - c) * (1 - fx) + (b - c) * (1 - fy))


def ground_check_failures(ground, height, check, grid_origin=(0., 0.)):
    """The points of CHECK's box (every CHECK grid units from its low corner, both ends in) where GROUND
    (TriangleGround) lies further than CHECK's tolerance from the original surface (original_surface over HEIGHT):
    ['(x, y): ground G, original H'], empty when the box passes."""
    (x0, y0), (x1, y1) = check['box']
    g, tol = check['grid'], check['tolerance']
    failures = []
    for j in range(int(math.floor((y1 - y0) / g + 1e-9)) + 1):
        for i in range(int(math.floor((x1 - x0) / g + 1e-9)) + 1):
            x, y = x0 + i * g, y0 + j * g
            z, h = ground.height(x, y), original_surface(height, x, y, grid_origin)
            if abs(z - h) > tol + 1e-6:
                failures.append('(%g, %g): ground %.2f, original %.2f' % (x, y, z, h))
    return failures


def apply_terrain_fixups(ground, fixups, height, grid_origin=(0., 0.)):
    """GROUND with FIXUPS' vertices (terrain_fixups) inserted at the original height (height(x, y), frame-local; a
    listed height further than FIXUP_HEIGHT_TOLERANCE from it is refused: the list drifted from the data), then the
    box check (ground_check_failures; a failure refuses the frame): (new ground, record for the source section)."""
    added = 0
    for x, y, z in fixups['vertices']:
        original = height(x, y)
        if abs(original - z) > FIXUP_HEIGHT_TOLERANCE:
            raise ValueError('Terrain fix-up vertex (%g, %g) lists height %g but the original LAND there is %.2f (%s)'
                             % (x, y, z, original, fixups['bug']))
        before = sum(len(rows) for rows in ground.tiles.values())
        ground, split = insert_ground_vertex(ground, (x, y, original))
        if not split:
            raise ValueError('Terrain fix-up vertex (%g, %g) lies in no ground triangle (%s)' % (x, y, fixups['bug']))
        added += sum(len(rows) for rows in ground.tiles.values()) - before
    report = 'no box check'
    if fixups['check']:
        failures = ground_check_failures(ground, height, fixups['check'], grid_origin)
        if failures:
            raise ValueError('%s: the frame ground misses the original surface by more than %g at %d points of the '
                             'checked box: %s' % (fixups['bug'], fixups['check']['tolerance'], len(failures),
                                                  '; '.join(failures[:5])))
        (x0, y0), (x1, y1) = fixups['check']['box']
        report = ('box check passed: (%g, %g)-(%g, %g) every %g units within %g of the original surface'
                  % (x0, y0, x1, y1, fixups['check']['grid'], fixups['check']['tolerance']))
    return ground, {'vertices': len(fixups['vertices']), 'triangles_added': added, 'check': report}


def resident_detail_tiles(work, settings, height, low, high, step, references=None):
    """{(x, y)}: low corners of the frame's terrain tiles that keep the original LAND samples because a
    resident of this town stands on the ground there (CHIM-VIVEC-FRAME-WIDE-41).

    The residents are the ones the town stage places (import_town.resident_cast: not excluded, not another
    town's) in ground mode (actor_grounding_layers.outdoor_state). One counts when its authored feet lie within
    RESIDENT_GROUND_BAND of the original ground (height(x, y): the original sample, frame-local) at any
    corner of its 32-unit LAND square, so actors on walkways and roofs keep the plain tiles. Every tile
    within RESIDENT_DETAIL_REACH of it (the support search and its soles) is listed, inside the ground box.
    This is the frame-wide form of Seyda Neen's hand-listed terrain_detail_tiles."""
    from actor_grounding_layers import outdoor_state
    from import_town import frame_references, resident_cast
    if references is None:
        references = frame_references(work, settings)
    cast, _ = resident_cast(references, settings)
    centre, scale = settings['centre'], settings['scale']
    tiles = set()
    for ref in cast:
        if outdoor_state(ref['id']) != 'ground':
            continue
        x, y = [(ref['position'][k] - centre[k]) * scale for k in range(2)]
        z = ref['position'][2] * scale
        if not (low[0] <= x < high[0] and low[1] <= y < high[1]):
            continue
        gx, gy = math.floor(x / 32) * 32, math.floor(y / 32) * 32
        try:
            ground = [height(gx + u, gy + v) for u in (0, 32) for v in (0, 32)]
        except KeyError:
            continue
        if not min(ground) - RESIDENT_GROUND_BAND <= z <= max(ground) + RESIDENT_GROUND_BAND:
            continue
        for tx in range(math.floor((x - RESIDENT_DETAIL_REACH - low[0]) / step),
                        math.floor((x + RESIDENT_DETAIL_REACH - low[0]) / step) + 1):
            for ty in range(math.floor((y - RESIDENT_DETAIL_REACH - low[1]) / step),
                            math.floor((y + RESIDENT_DETAIL_REACH - low[1]) / step) + 1):
                tile = (low[0] + tx * step, low[1] + ty * step)
                if low[0] <= tile[0] < high[0] and low[1] <= tile[1] < high[1]:
                    tiles.add(tile)
    return tiles


def margin_grids(data, work, settings, low, high):
    """Terrain grids {cell: grid} of every source cell under the frame ground box (low, high in
    frame-local units), from a terrain audit of a square wide enough to hold it (work/audit-margin-rN,
    reused when present) and that audit's folder (its materials.json names every ground material).
    Cells without LAND are flat default land (-512 units: the legacy region maps' ocean floor,
    prepare_world_regions.Terrain.sample). Only the terrain is used."""
    from mwad.audit import audit
    sx, sy = settings['source_cell']
    c, s = settings['centre'], settings['scale']
    eps = 1e-6
    cells = [(math.floor((c[0] + x / s) / 8192), math.floor((c[1] + y / s) / 8192))
             for x in (low[0], high[0] - eps) for y in (low[1], high[1] - eps)]
    radius = max(max(abs(cx - sx), abs(cy - sy)) for cx, cy in cells)
    out = work / ('audit-margin-r%d' % radius)
    if not (out / 'terrain-source.json').is_file():
        if out.exists():
            shutil.rmtree(out)
        audit(data, out, (sx, sy), radius, 2, missing_land='flat')
    return {tuple(g['cell']): g for g in json.loads((out / 'terrain-source.json').read_text())}, out


def _area_cache(cache):
    """A worker's copy of the unit cache: the same folder and pool, its own counts (merged back by the caller)."""
    import copy
    clone = copy.copy(cache)
    clone.stats = {}
    if hasattr(clone, 'pool_stats'):
        clone.pool_stats = {k: 0 for k in clone.pool_stats}
        clone._keys = {}
    return clone


TOWN_PREP_ENV = 'AMIWIND_CHIM_TOWN_PREP'
TOWN_PREP_MODES = ('beside', 'after')
# Towns go beside the region frames only when the region frames fill the workers many times over (a town on one
# worker takes several times its wall time with every worker).
TOWNS_BESIDE_FRAMES_PER_JOB = 4


def towns_beside(regional, jobs):
    """True when the towns are prepared beside `regional` region frames on `jobs` workers (B5)."""
    mode = os.environ.get(TOWN_PREP_ENV, 'beside')
    if mode not in TOWN_PREP_MODES:
        raise ValueError('%s=%s: choose %s' % (TOWN_PREP_ENV, mode, ' or '.join(TOWN_PREP_MODES)))
    return mode == 'beside' and jobs > 1 and regional >= TOWNS_BESIDE_FRAMES_PER_JOB * jobs


def _prepare_area_task(task, defer=False):
    """Worker of prepare_areas_parallel: one area (a generated region frame, or a town) prepared with one job,
    its early frame checks and its timing and unit counts. DEFER (CHIM-LONG-UNITS-SIDE-BY-SIDE-67): an area whose
    stair collision units are not stored yet stops after its plain meshes and their gate and returns (None, [(fp,
    unit task)] of those units, its timing, its unit counts, its pool counts) instead (prepare_area DEFER); Seyda Neen
    (chim.seyda) makes its own, as before."""
    (town, settings, data, work, pal_bytes, qbsp, cache, settings_override, rebuild_meshes, mesh_occluders,
     harvest_set, flora, legacy_run, frame_cells) = task[:14]
    # the frame store's folder (chim.frame_store, the disk method): this worker writes the frame input there and
    # hands back only its light fields, so the main process never holds the whole world (BUILD-CHIM-MAIN-MEMORY-46)
    folder = task[14] if len(task) > 14 else None
    from town_config import register_generated
    from chim.validate import early_frame_failures
    from chim import source_memo
    source_memo.install()       # this worker's later areas reuse its model reads and master parse (B5)
    if settings is not None:
        register_generated([settings])
    timer = Timer()
    if town == 'seyda':
        from chim import seyda
        spec, section, parity, count = seyda.prepare_area(legacy_run, data, work, pal_bytes, qbsp, 1, cache, timer,
                                                          settings_override, rebuild_meshes, mesh_occluders,
                                                          harvest_set, flora)
    else:
        held = [] if defer else None
        result = prepare_area(town, data, work, pal_bytes, qbsp, 1, cache, timer, settings_override, rebuild_meshes,
                              mesh_occluders, harvest_set, flora, frame_cells, **({'defer': held} if defer else {}))
        if result is None:
            return None, held, timer.sections, cache.stats, getattr(cache, 'pool_stats', None)
        spec, section, parity, count = result
    with timer.section('early frame checks'):
        early = early_frame_failures(spec, section, town, 1)
    if folder is not None and not early:
        from chim import frame_store
        spec = frame_store.spill(folder, town, spec)
    return (spec, section, parity, count), early, timer.sections, cache.stats, getattr(cache, 'pool_stats', None)


def cell_reference_counts(data):
    """{(x, y): references} of every exterior cell of the game's master (Morrowind.esm in DATA), read in one pass
    over its record headers; {} when it cannot be read. A scheduling hint only (the fallback cost of a region frame
    without history), never an input of what a frame builds."""
    import struct
    from mwad.esm import records, subrecords
    from mwad.masters import master_bytes
    counts = {}
    try:
        raw = master_bytes(data)
        for tag, _flags, body in records(raw):
            if tag != 'CELL':
                continue
            grid, refs = None, 0
            for sub, value in subrecords(body):
                if sub == 'DATA' and grid is None and len(value) >= 12:
                    flags, x, y = struct.unpack_from('<Iii', value)
                    if flags & 1:          # interior
                        break
                    grid = (x, y)
                elif sub == 'FRMR':
                    refs += 1
            if grid is not None:
                counts[grid] = counts.get(grid, 0) + refs
    except (OSError, ValueError, KeyError, TypeError, AttributeError, struct.error):
        return {}          # no master to read (a test, a partial data folder): input order, as before
    return counts


def area_weights(towns, generated, data):
    """{area: weight} for longest-first preparation: a region frame weighs the references in its source cells
    (source_cell +- source_radius) plus one; a town (not a generated area) weighs more than any frame."""
    counts = cell_reference_counts(data) if any(t in generated for t in towns) else {}
    weights = {}
    for town in towns:
        settings = generated.get(town)
        if not settings or 'source_cell' not in settings:
            continue
        (x, y), r = settings['source_cell'], int(settings.get('source_radius', 1))
        weights[town] = 1 + sum(counts.get((x + dx, y + dy), 0) for dx in range(-r, r + 1) for dy in range(-r, r + 1))
    heaviest = max(weights.values(), default=1)
    for town in towns:
        weights.setdefault(town, 10 * heaviest)
    return weights


def prepare_areas_parallel(towns, generated, data, out, pal_bytes, qbsp, jobs, cache, timer, settings_override,
                           rebuild_meshes, mesh_occluders, harvest_set, flora, legacy_run=None, frame_cells=None,
                           store=None, interner=None):
    """{town: prepare_area result} of generated areas (CHIM region frames) and towns, one area per worker
    (BUILD-CHIM-STAGE-IDLE-START-36). The first frame whose early checks fail stops the stage, named; unit
    counts and timings are merged into the caller's cache and timer. Towns (not generated) are listed first,
    so they start first. STORE (chim.frame_store.Store, the disk method): each worker writes its frame input there
    and the result holds its chim.frame_store.LazySpec; INTERNER (the intern method): each frame input that arrives
    has its repeated bytes held once (BUILD-CHIM-MAIN-MEMORY-46).
    The stair collision units (CHIM-LONG-UNITS-SIDE-BY-SIDE-67): an area run on one worker made its own one after
    another, and frames that share a model each made the same one at the same time (the v0.0.71 build from scratch:
    Solstheim's eight glacier frames made the same 54-minute unit eight times, and the stage ended on the last of them).
    Now an area that finds one not stored yet stops after its plain meshes and their gate and hands its units back
    (gated_mesh_units DEFER); every distinct unit goes to the workers once, before any other job, longest first; the area
    goes out again, before the areas not started yet, once all its units are stored, and reads them from the unit cache.
    The same units, keys and world files; only where and when the units run changes. Areas are handed back as they
    finish (build_parallel.growing_map), and their seconds and the units' seconds are recorded for the next build
    (build_costs pools chim-region-frames and chim-mesh-stair-units)."""
    from build_costs import estimator, load, record
    from build_parallel import growing_map
    import progress_line
    tasks = {t: (t, generated.get(t), data, out / 'work' / t, pal_bytes, qbsp, _area_cache(cache), settings_override,
                 rebuild_meshes, mesh_occluders, harvest_set, flora, legacy_run, frame_cells)
             + ((str(store.folder),) if store is not None else ()) for t in towns}
    # Largest first (BUILD-CHIM-REGION-FRAMES-TAIL-43): each frame's seconds from the cost history of earlier
    # builds, else the references placed in its source cells; towns (no generated settings) are the heaviest and
    # start first, as before. Without a cost the heavy frames late in the list started last and ran alone.
    weights = area_weights(towns, generated, data)
    area_cost = estimator('chim-region-frames', towns, weights.get)
    # The stair collision units (CHIM-LONG-UNITS-SIDE-BY-SIDE-67): an area that finds one not stored yet hands its
    # units back (DEFER: units shared through the cache folder; meshes to rebuild keep the method before); each distinct
    # unit goes out once, before everything else, longest first by its model's seconds in earlier builds (else its
    # triangles, scaled by the units that have both); an area waiting for units goes out again, before the areas not
    # started yet, once they are all stored. Order keys: (0, -seconds) a unit, (1, -cost) an area again, (2, -cost) an
    # area's first pass.
    defer = getattr(cache, 'folder', None) is not None and not rebuild_meshes
    unit_history, ratios = load('chim-mesh-stair-units'), []

    def unit_cost(unit):
        model = unit[1]
        name = str(model.get('source', '')).replace(chr(92), '/').casefold()
        triangles = max(1.0, float(model.get('triangles') or 0))
        if name in unit_history:
            ratios.append(unit_history[name] / triangles)
            return unit_history[name]
        return triangles * (sorted(ratios)[len(ratios) // 2] if ratios else 1.0)

    def merge(stats, pool_stats):
        for kind, counts in stats.items():
            mine = cache.stats.setdefault(kind, {})
            for k, v in counts.items():
                mine[k] = mine.get(k, 0) + v
        if pool_stats and hasattr(cache, 'pool_stats'):
            for k, v in pool_stats.items():
                cache.pool_stats[k] = cache.pool_stats.get(k, 0) + v

    queue = [((2, -area_cost(t)), (t, 'area', tasks[t], defer)) for t in towns]
    results, seconds, unit_seconds = {}, {}, {}
    unit_took = {}           # stair unit key -> its seconds on its worker in this phase
    first = {}               # area -> (its first pass's seconds, {unit kind: units it made}) while it waits
    waiting = {}             # area -> the stair unit keys it still waits for
    wanted = {}              # stair unit key -> the areas waiting for it
    made = set()             # stair unit keys made (and stored) in this phase
    uses = {}                # area -> the stair unit keys made in this phase that its second pass reads back
    counted = set()          # of those, the ones an area's second pass already counted as made, not reused
    gapped = False           # a stair unit could not be stored (chim.units KEY_GAPS): areas make their own again
    unstored = set()         # the keys of those units
    with timer.section('region frames (side by side)'):
        for (name, kind, task, extra), (took, value) in growing_map(_areas_phase_task, queue, max(1, jobs)):
            if kind == 'stair':
                stats, pool_stats, sections = value
                merge(stats, pool_stats)
                timer.sections.extend(dict(s, section='%s (%s)' % (s['section'], name)) for s in sections)
                model = task[1][1]
                source = str(model.get('source', '')).replace(chr(92), '/').casefold()
                unit_seconds[source] = max(took, unit_seconds.get(source, 0.0))
                key = str(task[0])
                unit_took[key] = took
                if any(stats.get(k, {}).get('key_gap') for k in ('mesh-stair', 'mesh-stair-floor')):
                    gapped = True
                    unstored.add(key)
                    print('[warning] CHIM region frames: the stair collision unit %s could not be stored (a key gap, '
                          'above): the areas still waiting make their own, as before' % name, flush=True)
                made.add(key)
                for town in wanted.pop(key, ()):
                    waiting[town].discard(key)
                    if not waiting[town]:
                        del waiting[town]
                        queue.append(((1, -area_cost(town)), (town, 'area', tasks[town], False)))
                continue
            town = name
            result, early, sections, stats, pool_stats = value
            timer.sections.extend(dict(s, section='%s (%s)' % (s['section'], town)) for s in sections)
            if result is None:
                # stopped before its stair collision units: they go out once each, the area again after them. Its second
                # pass reads again every unit this one read or made: of this pass only what it made is counted here
                first[town] = (took, {k: v.get('built', 0) for k, v in stats.items()})
                merge({k: {f: n for f, n in v.items() if f not in ('reused', 'reused_previous_key')}
                       for k, v in stats.items()}, pool_stats)
                need = set()
                uses[town] = {str(fp) for fp, _ in early}
                for fp, unit in early:
                    key = str(fp)
                    if gapped or key in made or key in need:
                        continue          # stored since this area looked, two meshes of one unit, or not storable
                    need.add(key)
                    if key not in wanted:
                        wanted[key] = []
                        label = 'mesh-stair %s' % unit[1].get('source', key)
                        queue.append(((0, -unit_cost(unit)), (label, 'stair', (fp, unit), _area_cache(cache))))
                    wanted[key].append(town)
                if need:
                    waiting[town] = need
                else:
                    queue.append(((1, -area_cost(town)), (town, 'area', tasks[town], False)))
                continue
            if early:
                raise ValueError('CHIM frame checks failed (%d): %s' % (len(early), '; '.join(early[:5])))
            if town in first:
                # the second pass read back from the unit cache what the first one made, and the stair units made
                # for it in this phase: counted once, as made (a unit two areas use: made once, reused once); what the
                # first pass read is counted by this one only
                before, built = first.pop(town)
                # its seconds for the next build's order: both passes and the longest stair collision unit it waited
                # for, its path through the phase (before, its units ran inside its own time), so that an area with a
                # long unit goes out early and its unit is known early
                took += before + max((unit_took.get(k, 0.0) for k in uses.get(town, ())), default=0.0)
                mine = uses.pop(town, set()) - counted - unstored
                counted |= mine
                built = dict(built)
                built['mesh-stair'] = built.get('mesh-stair', 0) + len(mine)
                for kind_name, count in built.items():
                    counts = stats.get(kind_name)
                    if counts and count:
                        counts['reused'] = counts.get('reused', 0) - min(counts.get('reused', 0), count)
            merge(stats, pool_stats)
            if interner is not None:
                interner.spec(result[0])
            results[town] = result
            seconds[town] = took
            progress_line.emit('CHIM region frames', town, 'prepared', (len(results), len(towns), 'frames'))
    # this run's times for the next build's order (written here: a pool read beside a list never wrote them,
    # BUILD-POOL-COST-HISTORY-NEVER-WRITTEN-72)
    record('chim-region-frames', list(seconds), [round(s, 3) for s in seconds.values()])
    if unit_seconds:
        record('chim-mesh-stair-units', list(unit_seconds), [round(s, 3) for s in unit_seconds.values()])
    return {town: results[town] for town in towns}


def _areas_phase_task(job):
    """Pool worker of prepare_areas_parallel: (seconds, result) of one job (CHIM-LONG-UNITS-SIDE-BY-SIDE-67).
    (name, 'area', TASK, DEFER): one area prepared (_prepare_area_task; DEFER: it may stop before its stair collision
    units and hand them back). (name, 'stair', (FP, UNIT), CACHE): one stair collision unit that an area handed back
    after its plain meshes passed the collision surface gate, made the way the area would have made it
    (stair_mesh.mesh_unit_stair through mesh_units_with_method2, gated_mesh_units' own runner, so it is keyed, traced
    and stored the same way) and stored in CACHE: (its unit counts, its storage pool counts, its timing sections). The
    gate on the stair meshes runs when the area is prepared again, as before."""
    started = time.monotonic()
    _, kind, task, extra = job
    if kind == 'stair':
        from stair_mesh import mesh_unit_stair
        timer = Timer()
        with timer.section('stair collision unit'):
            mesh_units_with_method2('mesh-stair', [task], mesh_unit_stair, 1, extra)
        value = extra.stats, getattr(extra, 'pool_stats', None), timer.sections
    else:
        value = _prepare_area_task(task, True) if extra else _prepare_area_task(task)
    return time.monotonic() - started, value


def prepare_area(town, data, work, pal_bytes, qbsp, jobs, cache, timer, settings_override, rebuild_meshes,
                 mesh_occluders, harvest_set, flora, frame_cells=None, defer=None):
    """One area's frame input, source section, parity record and mesh count (build_areas). frame_cells: the cells
    with a frame of their own in this world (chim.ownership.select_compiled_apron; None: the method before).
    DEFER (a list; prepare_areas_parallel, CHIM-LONG-UNITS-SIDE-BY-SIDE-67): None instead when a stair collision unit
    is not stored yet, its items appended to DEFER (gated_mesh_units); the area is prepared again once they are."""
    from import_town import ground_assets, terrain_at, terrain_material, TERRAIN_CEILING, TERRAIN_FLOOR
    from prepare_quake import SCALE
    from surface_flatten import load_profiles, mount_references, NeighboringFacadeSupport
    from town_config import generated_areas, load_settings, town_field
    from town_regions import town_model_profile
    from visual_offsets import apply_visual_offsets
    settings = load_settings(town)
    ocean_source = None
    if settings.get('ocean_runtime'):
        from chim.ocean_runtime import admit_cell
        ocean_source = admit_cell(data, settings['source_cell'])
        # Only these new frames require references; existing inline terrain stays inline.
        settings_override = dict(settings_override or {}, terrain_refs='on')
        work.mkdir(parents=True, exist_ok=True)
        write_json(work / 'ocean-source.json', ocean_source)
    with timer.section('source stage'):
        index = source_stage(data, work, jobs, settings)
        if settings.get('region_source_apron'):
            from chim.ocean_runtime import land_cells
            from chim.regions import check_source_land
            audit_path = work / 'audit/audit.json'
            audit_bytes = audit_path.read_bytes()
            admitted = check_source_land(settings, json.loads(audit_bytes), lambda: land_cells(data),
                                         (str(audit_path), hashlib.sha256(audit_bytes).hexdigest()))
            if admitted:
                print('[chim] %s: owned cell %s has a LAND record without heights: flat seabed at the original '
                      'default height (CHIM-REGION-SEABED-NO-HEIGHTS-42)' % (town, settings['source_cell']),
                      flush=True)
    from visual_recipes import scope_reference_recipes
    index = scope_reference_recipes(index, settings)
    centre = settings['centre']
    # Profiles exactly as import_town.prepare and _append_meshes choose them.
    group = index['groups'][town_field(settings, 'visual_group')]['visual_profiles']
    flatten = load_profiles(scene_kind='exterior')
    profiles, items = {}, []
    # the facade windows of config/window-detail.json (SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76): the areas it names
    ladders = {}
    from window_detail import first_rung as window_first_rung, load as load_window_table
    window_table = load_window_table()
    from visual_recipes import load_recipes, apply_recipe, everywhere_recipe
    from model_method2 import apply_method2, is_method2, load_table as load_method2, unit_kind as method2_kind
    recipe_name = settings.get('visual_recipe')
    recipes = load_recipes()
    everywhere = everywhere_recipe(recipes)
    method2_table = load_method2()
    archive = work / 'scenery/scenery.mwpak'
    budget = detail_budget(area_cut_settings(settings, settings_override).get('detail_budget'))
    from mesh_geometry import UNDERSIDE_DEPTH, STANDING_ROOM_DEPTH
    from mesh_geometry_env import underside_mode, standing_room_mode, standing_room_applies, standing_room_meshes
    underside = underside_mode()
    standing_room = standing_room_mode()
    standing_meshes = standing_room_meshes() if standing_room == 'table' else set()
    from floor_room_env import floor_room_mode, floor_room_applies, floor_room_meshes
    from floor_room_env import open_room_applies, open_room_meshes
    from floor_room import unit_kind as floor_kind, OPEN_ROOM_DEPTH
    from player_hull import STEP_HEIGHT
    floor_room = floor_room_mode()
    floor_meshes = floor_room_meshes() if floor_room == 'table' else set()
    open_meshes = open_room_meshes() if floor_room != 'off' else set()
    from mesh_geometry import SURFACE_LOSS
    from mesh_geometry_env import hull_points_mode
    hull_points = hull_points_mode()
    hull_surface_meshes = hull_surface_table() if hull_points in ('table', 'table-whole') else set()
    hull_surface_recipes = hull_surface_recipe_table() if hull_points in ('table', 'table-whole') else {}
    from stair_collision_env import stair_collision_method
    stair_collision = stair_collision_method()
    # stair collision method 1 (the default since v0.0.48-dev2; CHIM-STAIR-COLLISION-MESH-47): the meshes that hold a
    # flight of stairs as drawn (stair_mesh.flight_unit, one cached unit per distinct mesh) are converted by its own
    # worker and unit kind (stair_mesh.mesh_unit_stair, 'mesh-stair'); every other mesh keeps the default worker,
    # profile and key (method 1 is method 0 exactly on a mesh without a flight), so only the flight meshes rebuild
    flight_meshes = set()
    if stair_collision == '1':
        from stair_mesh import flight_unit
        solid = [mi for mi, model in enumerate(index['models'])
                 if (model.get('source_collision') or {}).get('mode') != 'nonsolid']
        with timer.section('stair flights'):
            counts = run_units('stair-flights', [(fingerprint('stair-flights', canonical_model(
                index['models'][mi], index['textures'])), (index['models'][mi], str(archive))) for mi in solid],
                flight_unit, jobs, cache)
        flight_meshes = {mi for mi, n in zip(solid, counts) if n}
    for mi, model in enumerate(index['models']):
        profile = town_model_profile(group[model['source']], model['source'], model['triangles'],
                                     underpass_names=underside == 'names')
        # CHIM models take the stair-plate rules (mesh_geometry.collision_pieces; legacy open-world maps do not,
        # BUILD-FLORA-STAIR-PLATES-BUDGET-36)
        profile['stair_plates'] = True
        # collision over the visible stair treads (and architecture's walkways) checked against the mesh as drawn
        # (mesh_geometry.clear_visible_treads, CHIM-STAIR-STEPS-SOLID-43)
        profile['visible_treads'] = True
        if mi in flight_meshes:
            # stair collision method 1 (the default): a stairway collision mesh per flight that fails the geometric
            # stair check (tools/stair_mesh.py, CHIM-STAIR-COLLISION-MESH-47); method 0, and every mesh without a
            # flight, leaves the profile as it was
            profile['stair_collision'] = 'mesh'
        source_key = model['source'].replace(chr(92), '/').casefold()
        if (hull_points == 'all' or source_key in hull_surface_meshes
                or source_key in hull_surface_recipes.get(model.get('_visual_recipe', recipe_name) or '', ())):
            # (a mesh listed for one visual recipe only: the cells of that recipe, CHIM-HULL-SURFACE-RESURVEY-48)
            # a convex piece keeps all its points when the reduced hull lies under its source surface (a dock walkway
            # sank the player 19 units into its planks, mesh_geometry.collision_parts, CHIM-VIVEC-DOCK-WALKWAY-43);
            # the measured table by default (config/collision-hull-surface.json: only these meshes change)
            profile['hull_surface_loss'] = SURFACE_LOSS
            if hull_points == 'table-whole':
                # the rule as first shipped, for A/B tests: the hull of all a piece's points (CHIM-HULL-SURFACE-HEAP-46)
                profile['hull_surface_points'] = 'all'
        if standing_room_applies(model['source'], standing_room, standing_meshes):
            # a convex piece may not fill the standing room over an authored floor (mesh_geometry.collision_parts
            # standing_room: the guard towers' top rooms over their trapdoors, DOOR-USE-COLLISION-FILLED-53); the
            # measured table config/collision-standing-room.json by default
            profile['standing_room'] = STANDING_ROOM_DEPTH
        if underside == 'whole':
            profile['underside_whole'] = UNDERSIDE_DEPTH
        elif underside in ('rule', 'split'):
            # a convex piece reaching more than a unit below an authored downward surface becomes authored plates
            # (CHIM-VOS-TEMPLE-WALKWAY-41; replaces the name list town_regions.UNDERPASS_NAMES)
            profile['underside_plates'] = UNDERSIDE_DEPTH
            if underside == 'split':
                profile['underside_split'] = True
        if model['source'] in flatten:
            profile['flatten'] = flatten[model['source']]
        target = budget.get(model['source'].replace(chr(92), '/').lower())
        if target and model['triangles'] > target:
            # a named detail budget (config/chim-detail-budgets.json): fewer visual triangles, same collision
            # the open-boundary lock keeps a shell's rim in place (no slivers at the Vivec statues' base;
            # measured: 1,521 polygons for a 1,200 target on ex_v_vivecstatue_02)
            profile = dict(profile, ratio=target / model['triangles'], visual_triangle_target=target,
                           lod_preserve_border=True)
        # the mesh's CHIM mesh method (config/mesh-methods.json; build setting mesh_method)
        profile = apply_mesh_method(profile, model['source'], settings_override)
        model_recipe = model.get('_visual_recipe', recipe_name)
        if model_recipe:
            profile = apply_recipe(profile, model, model_recipe, recipes)
        # the everywhere recipe (maintainer 2026-10-16: the streetlight lantern replaced in every cell) for the meshes the
        # cell's own recipe left as they were; AMIWIND_VISUAL_EVERYWHERE=off keeps the originals
        if everywhere and 'visual_recipe' not in profile:
            profile = apply_recipe(profile, model, everywhere, recipes)
        # method 2 (config/model-method-2.json, MODEL-REPLACEMENT-OBJ-67): a model's hand-made mesh wherever it is
        # placed, keyed by path + NIF SHA-256; AMIWIND_MODEL_METHOD=1 or the row's "method": 1 keeps method 1
        profile = apply_method2(profile, model, method2_table)
        if is_method2(profile) and mi in flight_meshes:
            raise ValueError('%s: a method-2 row and a stair flight on one mesh (config/model-method-2.json)'
                             % model['source'])
        if (floor_room != 'off' and not is_method2(profile)
                and floor_room_applies(model['source'], floor_room, floor_meshes)):
            # a convex piece may not stand more than a step over a walkable floor of its mesh (floor_room: Tel
            # Aruhn's great arch stood up to 55 units over its threshold, BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75);
            # by default the meshes of config/collision-floor-room.json (AMIWIND_COLLISION_FLOOR_ROOM, floor_room_env);
            # their own unit kind and worker (floor_room.unit_kind), so every other mesh unit keeps its key
            profile = dict(profile, floor_room=STEP_HEIGHT)
            if open_room_applies(model['source'], floor_room, open_meshes):
                # and the meshes of config/collision-open-room.json: a convex piece may not fill room the authored collision leaves open to
                # the standing box (open_room: Ghostgate's passage was one convex piece,
                # GHOSTGATE-PASSAGE-SEALED-HULL-75)
                profile['open_room'] = OPEN_ROOM_DEPTH
        # in an area config/window-detail.json names, a Nord window is a low-poly model, not the exterior rule's flat
        # panel: the first rung of its ladder, judged after the batch (window_detail.settle); elsewhere as it was
        profile, ladder = window_first_rung(town, model, profile, settings_override, window_table)
        if ladder:
            if mi in flight_meshes or is_method2(profile) or profile.get('floor_room') is not None:
                raise ValueError('%s: a window detail row on a stair, method-2 or floor-room mesh' % model['source'])
            ladders[mi] = ladder
        model['_profile'] = profile
        profiles[model['source']] = profile
        fp = mesh_fingerprint(model, profile, index['textures'], floor_kind(
            profile, 'mesh-stair' if mi in flight_meshes else method2_kind(profile)))
        if model['source'] in rebuild_meshes:
            fp = fingerprint('mesh', fp, 'rebuild', time.time_ns())
        items.append((fp, (mi, model, profile, archive, index['textures'])))
    # (the gate's seconds now count in the 'meshes' section: it runs between the plain and the stair units)
    with timer.section('meshes'):
        # (the plain pass puts the method-2 meshes on their own unit kind: mesh_units_with_method2)
        prepared, mesh_fps = gated_mesh_units(town, items, flight_meshes, index['models'], archive, hull_points, jobs,
                                              cache, defer=defer)
    if prepared is None:
        return None             # DEFER: its stair collision units first, side by side (prepare_areas_parallel)
    if ladders:
        # each window's unit against the acceptance check: a failing rung gives the next one (the last is the
        # original's triangles), behind the collision surface gate as every mesh; none passing stops the build
        from window_detail import report_line, settle
        windows = []
        for mi, ladder in sorted(ladders.items()):
            model = index['models'][mi]

            def rung_unit(candidate, model=model, mi=mi):
                item = (mesh_fingerprint(model, candidate, index['textures']),
                        (mi, model, candidate, archive, index['textures']))
                result = run_units('mesh', [item], mesh_unit, jobs, cache)[0]
                hull_surface_gate(town, index['models'], {mi: result}, mesh_result_keys([item], {mi: result}, [mi]),
                                  archive, hull_points, jobs, cache)
                return result
            profile, prepared[mi], record = settle(ladder, prepared[mi], rung_unit)
            if profile is not items[mi][1][2]:
                items[mi] = (mesh_fingerprint(model, profile, index['textures']),
                             (mi, model, profile, archive, index['textures']))
                mesh_fps.update(mesh_result_keys([items[mi]], prepared, [mi]))
                model['_profile'] = profiles[model['source']] = profile
            windows.append(record)
            print(report_line(record), flush=True)
        Path(work).mkdir(parents=True, exist_ok=True)
        write_json(Path(work) / 'window-detail.json', {'format': 1, 'windows': windows})
    if stair_collision == '1':
        # stair collision method 1: each mesh's stair check (prepare_mesh_bsp: lod stair_check) for the stage's
        # collected report and gate (chim_build: stair_mesh.require); method 0 writes nothing
        from stair_mesh import REPORT_NAME
        rows = [dict(prepared[mi][4]['stair_check'], mesh=model['source'])
                for mi, model in enumerate(index['models']) if prepared[mi][4].get('stair_check')]
        write_json(work / REPORT_NAME, {'format': 1, 'meshes': rows})
    # The town's placements, as its legacy region maps hold them (town_regions.town_references): a
    # frame centred off the cell grid (Vivec's Arena) audits whole cells around it (CHIM-PAYLOAD-PARITY-33).
    from town_regions import town_references
    inside = set(town_references(index, settings))
    from chim.ownership import capture
    selected = [capture(r) for r in index['references'] if r['number'] in inside]
    support = NeighboringFacadeSupport(data, settings, (r['number'] for r in selected))
    mount_references(index, selected, prepared, centre, SCALE, support=support)
    if support.report['used']:
        write_json(work / 'window-mount-support.json', support.report)
    apply_visual_offsets(index, selected)
    # Payload parity with the image (CHIM-PAYLOAD-PARITY-33): the same selections it applies.
    models = list(index['models'])
    textures = list(index['textures'])
    parity = {'harvest_removed': [], 'town_flora_added': []}
    town_numbers = {r['number'] for r in selected}
    with timer.section('town flora'):
        found = town_flora(town, flora, town_numbers) if flora else None
        if found:
            parity['town_flora_added'] = add_town_flora(found, flora, models, textures, prepared, mesh_fps,
                                                        selected, jobs, cache)
    # Flora may come from an independent source index. Apply the same explicit
    # stage after merging it; do not let it restore hidden construction stages.
    from import_town import fixed_state_references
    before_state = {r['number'] for r in selected}
    selected = fixed_state_references(work, settings, selected)
    parity['fixed_state_removed'] = sorted(before_state - {r['number'] for r in selected})
    if harvest_set:
        removed = harvest_set & {r['number'] for r in selected}
        selected = [r for r in selected if r['number'] not in removed]
        parity['harvest_removed'] = sorted(removed)
    # the original's animated effect layers CHIM would draw solid (config/chim-effect-layers.json, BLIGHT-CLOUD-HIDE-62:
    # the blight cloud at Dagoth Ur); recorded only where one is placed, so every other area's record stays as it was
    selected, effect_removed = effect_layer_references(selected)
    if effect_removed:
        parity['effect_layers_removed'] = effect_removed
        print('[chim] %s: %d effect layer placements left out (config/chim-effect-layers.json): %s'
              % (town, len(effect_removed), ', '.join(map(str, effect_removed))), flush=True)
    with timer.section('ground samples'):
        grids = {tuple(g['cell']): g for g in json.loads((work / 'audit/terrain-source.json').read_text())}
        from import_town import lava_pools
        from town_config import frame_ground_bounds
        pools = lava_pools(work, data, json.loads((work / 'source-catalogue.json').read_text())['references'])
        step = settings['terrain_step']
        # the frame's ground: the bounds plus the terrain-only margin (CHIM-FAR-BAND-GAP-36), whose
        # cells (and their ground materials) come from a wider terrain audit (no placements are taken from it)
        low, high = frame_ground_bounds(settings)
        audit_dir = work / 'audit'
        if [low, high] != [list(v) for v in settings['bounds']]:
            wide, audit_dir = margin_grids(data, work, settings, low, high)
            grids = {**wide, **grids}
        ocean_materials = {}
        if ocean_source is not None:
            from chim.ocean_terrain import resolve_grids, ground_textures as ocean_ground_textures
            original_grids, ocean_materials, ocean_terrain = resolve_grids(data, grids)
            grids = {**grids, **original_grids}
            if ocean_source['masters'] != ocean_terrain['masters']:
                raise ValueError('Original ocean masters changed during preparation')
            ocean_source['terrain_apron'] = ocean_terrain
        ground = wad_lumps(ground_assets(data, audit_dir, pal_bytes, pools))
        if ocean_materials:
            extra_ground, dependencies = ocean_ground_textures(data, ocean_materials, pal_bytes)
            ground.update(extra_ground)
            ocean_source['terrain_apron']['texture_assets'] = dependencies
        if ocean_source is not None:
            write_json(work / 'ocean-source.json', ocean_source)
        ground = {k: v for k, v in ground.items() if k.startswith('g') or k in ('*water', '*lava')}
        xs = range(low[0], high[0] + 1, step)
        ys = range(low[1], high[1] + 1, step)
        heights = [[terrain_at(grids, settings, x, y)[0] for x in xs] for y in ys]
        materials = [[terrain_material(grids, settings, x + step / 2, y + step / 2) for x in xs[:-1]] for y in ys[:-1]]
        # The shoreline refinement of the legacy region maps (prepare_world_regions.terrain_triangles,
        # the same sampler Seyda Neen's frame uses): the tiles where land and water flip get the
        # original 32-unit samples, so the CHIM ground meets the legacy ground (CHIM-STITCH-SHORELINE-36).
        # 'off' keeps the plain tile grid (the method before v0.0.36).
        mode = (settings_override or {}).get('terrain_shoreline', 'on')
        if mode not in SHORELINE_MODES:
            raise ValueError('Unknown terrain shoreline mode: %s' % mode)
        # Original LAND samples under the residents who stand on the ground (CHIM-VIVEC-FRAME-WIDE-41): the
        # coarse 128-unit tiles bury or tilt them; 'off' keeps the plain tiles there (the method before v0.0.41).
        detail = (resident_detail_tiles(work, settings, lambda x, y: terrain_at(grids, settings, x, y)[0],
                                        low, high, step)
                  if resident_detail_on(settings_override) and town not in generated_areas() else set())
        if detail:
            print('[chim] %s: %d terrain tiles keep the original LAND samples under ground residents'
                  % (town, len(detail)), flush=True)
        # Original LAND samples at the load doors the coarse tiles bury (DOOR-USE-COLLISION-FILLED-53); 'off' keeps
        # the plain tiles there (the method before v0.0.54)
        door_tiles = (door_detail_tiles(selected, settings, lambda x, y: terrain_at(grids, settings, x, y)[0],
                                        heights, low, high, step)
                      if door_detail_on(settings_override) else set())
        if door_tiles - detail:
            print('[chim] %s: %d terrain tiles keep the original LAND samples at entrances the coarse ground buries'
                  % (town, len(door_tiles - detail)), flush=True)
            detail = detail | door_tiles
        # The land fit (chim.land_fit, TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75): original LAND samples wherever the
        # coarse ground would stand more than a step off walkable original ground (over it, or under it on a slope too
        # steep to stand on); 'off' keeps the coarse tiles there (the method before v0.0.76)
        from chim.land_fit import TOLERANCE as LAND_FIT_TOLERANCE, land_fit_on
        land_fit = land_fit_on(settings_override)
        tri_ground = (shoreline_ground(lambda x, y: terrain_at(grids, settings, x, y), materials, low, high, step,
                                       frame_liquids(pools, centre), shoreline=mode == 'on',
                                       grid_origin=tuple(v*SCALE for v in centre), detail=detail,
                                       land_fit=LAND_FIT_TOLERANCE if land_fit else None)
                      if mode == 'on' or pools or detail or land_fit else None)
        land_fit_record = None
        if tri_ground is not None and getattr(tri_ground, 'land_fit', None):
            land_fit_record = {'tolerance': LAND_FIT_TOLERANCE, 'tiles': len(tri_ground.land_fit),
                               'full_detail': len(tri_ground.land_fit_full), 'edges': len(tri_ground.land_fit_edges)}
            print('[chim] %s: %d terrain tiles take original LAND samples where the coarse ground stood more than a '
                  'step off walkable ground (%d of them all the samples; %d tile edges with all theirs)'
                  % (town, land_fit_record['tiles'], land_fit_record['full_detail'], land_fit_record['edges']),
                  flush=True)
        if tri_ground is not None and not tri_ground.refined:
            tri_ground = None          # no shoreline tile: the plain grid is the same ground (frame unchanged)
        # Hand-listed ground vertices at the original height (the town config's terrain_fixups,
        # BALMORA-GROUND-DENTS-51): a long coarse triangle of the bank beside Balmora's canal wall sags under the
        # original ground between its samples; each listed vertex splits only the triangles it lies in (two more
        # per vertex), and the listed box is checked against the original surface afterwards (a miss refuses the frame).
        fixups = terrain_fixups(settings, low, high)
        if fixups:
            if tri_ground is None:
                tri_ground = shoreline_ground(lambda x, y: terrain_at(grids, settings, x, y), materials, low, high,
                                              step, frame_liquids(pools, centre), shoreline=mode == 'on',
                                              grid_origin=tuple(v*SCALE for v in centre), detail=detail)
            tri_ground, fixup_record = apply_terrain_fixups(
                tri_ground, fixups, lambda x, y: terrain_at(grids, settings, x, y)[0], tuple(v*SCALE for v in centre))
            print('[chim] %s: %d ground vertices at the original height (%s), %d triangles more; %s'
                  % (town, fixup_record['vertices'], fixups['bug'], fixup_record['triangles_added'],
                     fixup_record['check']), flush=True)
        # THE MEASURE THAT DECIDES (TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75): the ground as it ships (drawn and
        # standing hull alike) against the original LAND surface on walkable dry land; more than one step off it
        # refuses the frame (land_fit_check)
        land_fit_check(town, lambda x, y: terrain_at(grids, settings, x, y)[0], low, high, step, tri_ground, heights,
                       centre, land_fit, SCALE)
        height_at = None
        if terrain_refs_on(settings_override):
            # terrain references: heights one tile past the ground too (the ring of an edge chunk's hull)
            wide = margin_grids(data, work, settings, [low[0] - step, low[1] - step], [high[0] + step, high[1] + step])[0]
            wide = {**wide, **grids}

            def height_at(x, y):
                return terrain_at(wide, settings, x, y)[0]
    frame = {'cell': tuple(settings['source_cell']), 'centre': tuple(float(v) for v in centre),
             'low': (float(low[0]), float(low[1])), 'span': (high[0] - low[0], high[1] - low[1])}
    if ocean_source is not None:
        frame['ocean_runtime'] = True
        frame['ocean_masters'] = ocean_source['masters']
    if [low, high] != [list(v) for v in settings['bounds']]:
        # the box the frame owns (its placements): frames may share terrain-only margins, never this box
        # (chim.world.frame_box; adjacent CHIM region frames, docs/chim/CHIM_REGIONS.md)
        (olx, oly), (ohx, ohy) = settings['bounds']
        frame['owned'] = ((float(olx), float(oly)), (float(ohx), float(ohy)))
    from visual_recipes import prepare_sprite_replacements
    prepared, mesh_fps, sprite_rows, sprite_assets = prepare_sprite_replacements(
        recipe_name, index, archive, pal_bytes, selected, prepared, mesh_fps, centre, work / 'sprites')
    spec = frame_input(frame=frame, centre=centre, models=models, references=selected,
                       prepared=prepared, profiles=profiles, mesh_fps=mesh_fps, texture_records=textures,
                       archive=archive, palette=pal_bytes, heights=heights, materials=materials, step=step,
                       floor=TERRAIN_FLOOR, ceiling=TERRAIN_CEILING, ground_textures=ground, qbsp=qbsp,
                       collision_cache=work / 'collision-cache', jobs=jobs, cache=cache, timer=timer,
                       settings=area_cut_settings(settings, settings_override), mesh_occluders=mesh_occluders,
                       liquids=frame_liquids(pools, centre), ground=tri_ground, height_at=height_at)
    outside_apron = []
    if settings.get('region_source_apron'):
        from chim.ownership import select_compiled_apron
        selected, outside_apron = select_compiled_apron(spec, selected, frame_cells)
    doors = [[(r['position'][0] - centre[0]) * SCALE, (r['position'][1] - centre[1]) * SCALE]
             for r in selected if r.get('type') == 'DOOR' and r.get('destination')]
    section = {'town': town, 'cell': list(frame['cell']),
               'placements': [{'ref': r['number'], 'cell': list(r.get('cell') or [])} for r in selected],
               'doors': doors, 'terrain_step': step, 'terrain_low': [low[0], low[1]],
               'terrain_tiles': (len(xs) - 1) * (len(ys) - 1), 'water_level': WATER_LEVEL,
               'terrain_heights': heights, 'terrain_shoreline': mode,
               **({'terrain_size': list(tri_ground.size), 'terrain_triangles': tri_ground.rows(),
                   'terrain_refined_tiles': len(tri_ground.refined)} if tri_ground is not None else {}),
               # lava pools carved into the chunks as Quake liquid (docs/LAVA.md), by source cell
               'lava': lava_section(pools), 'terrain_liquids': frame_liquids(pools, centre), 'lava_depth': 8.0}
    if fixups:
        section['terrain_fixups'] = dict(fixup_record, bug=fixups['bug'])
    if land_fit_record:
        section['terrain_land_fit'] = land_fit_record
    if ocean_source is not None:
        section['ocean_runtime'] = ocean_source
    if support.report['used']:
        # work/ is not pooled; retain source-only dependencies in chim-source.json.
        section['window_mount_support'] = support.report
    if sprite_rows:
        section['sprite_entities'] = sprite_rows
        section['sprite_assets'] = [dict(a, file=(work / 'sprites' / a['path']).relative_to(work.parent.parent).as_posix())
                                    for a in sprite_assets]
    if spec.get('outer_ring_chunks'):
        # terrain references: the heights one tile past the ground that the edge chunks' hull rings hold, so
        # the validator checks those rings (chim.validate.hull_seams) instead of stopping at the frame edge
        section['terrain_outer'] = {
            'low': [low[0] - step, low[1] - step], 'chunks': spec['outer_ring_chunks'],
            'heights': [[height_at(x, y) for x in range(low[0] - step, high[0] + step + 1, step)]
                        for y in range(low[1] - step, high[1] + step + 1, step)]}
    from chim.ownership import manifest
    if outside_apron:
        section['outside_apron'] = outside_apron
    if spec.get('apron_pieces_dropped'):
        # pieces of neighbours' references held by their own cells' frames (CHIM-FRAME-EDGE-CLAMPS-OUTSIDE-TILES-68)
        section['apron_pieces_dropped'] = spec.pop('apron_pieces_dropped')
    section['frame_ownership'] = manifest(spec, selected)
    return spec, section, parity, len(prepared)
