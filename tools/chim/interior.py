# SPDX-License-Identifier: GPL-3.0-only
"""CHIM rooms: every converted interior on one shared interior store (docs/chim/INTERIOR_STORE.md).

EXPERIMENTAL (v0.0.48 line). A room is its own record, not a frame of a world: its models (store ids) and its
placements (world format 0.8 placed records, three angles, the light level in the flags' high byte, world format
0.12). Every mesh model (one per mesh and scale, the tilt applied at run time) and every texture is stored once in
the interior store, chimi/, an index of the exterior world's layout with no frames.

A room is made from the room the builder converts today (prepare_area.build_room): its own scenery export (the
placements, profiles and meshes) and its compiled room map (which placements it holds), so a CHIM room places the
same meshes at the same spots with the same profiles and collision rules. Its light is one level per placement, from
the same light function that bakes today's rooms (interior_lighting.point_light), sampled at the placement.

    python3 tools/chim/interior.py --room-work DIR [--room-work DIR ...] --palette PALETTE --out OUT
        [--qbsp QBSP] [--unit-cache DIR] [--jobs N]

writes OUT/chimi/world.cwi, its packs (OUT/chimi/pNN.ccs), the room records (OUT/chimi/rooms/<room>.crm) and
OUT/chim-rooms-receipt.json. Nothing derived from your files is part of this repository.
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from chim import format as F  # noqa: E402
from chim import placed as P  # noqa: E402  (registers world format 0.8)
# The room record format (world format 0.13, the ROOM kind, both registered there) and its readers: kept in
# chim/room_records.py so that the image step's room bakes and checks, which read rooms only through them, do not key
# this module's import-time code and the settings file it names (BUILD-ROOM-ACTOR-REKEY-67)
from chim.room_records import (FLAGS_AT, FORMAT_VERSION, ROOM_BLOCK, ROOM_KIND, TINT_SHIFT,  # noqa: E402,F401
                               installed_room, read_room_record, store_model_images)
from map_files import ROOM_KEY  # noqa: E402

STORE = 'chimi'
# A pack is closed at a room's start once it holds PACK_BYTES (ROOM-FIRST-LOAD-SLOW-67). On the Fast File System a seek
# walks the file's extension blocks, one for every 36 KiB, forward from where the handle stands or from the file's start
# when it goes back: in packs of 64 MiB (66-71 MB as built up to v0.0.72-dev10) a room load's seek walked up to about
# 1,970 blocks, in packs of 8 MiB at most about 230 plus one room's own bytes (the v0.0.72-dev9 store re-cut so: 55
# packs instead of 10). The engine keeps at most ENGINE_PATHS_KEPT pack paths for one store index (chim_local.h
# CHIM_PATH_KEPT: chim_world.c CompactRow keeps every path not of the outdoor frames' form, and refuses the index past
# that count); Store.write refuses more packs. A test keeps the copy equal to the engine's, so this module's key never
# reads the engine header.
PACK_BYTES = 8 << 20
ENGINE_PATHS_KEPT = 64
SCALE = 0.25


def _log(msg):
    print('[chim rooms] ' + msg, flush=True)


def room_settings(room=None):
    """The settings a CHIM room is built with (config/chim-rooms.json): {'cut_models_over': local units, 0 = every
    model whole; 'detail_budget': {lower-case mesh source: visual triangle target} of the named budget, {} for none}.
    A whole-room shell model (the Vivec Arena Pit's bowl) is otherwise one entity drawn whole from anywhere in the
    room (PERF-ARENA-PIT-SLOW-48). Only the rooms the file's "rooms" list names get them (the rooms they were measured
    for: the maintainer, 2026-10-28, "we can't have walls like that except in the vivec arena pit"); every other room
    (ROOM None or not listed) is built as before: every model whole, no budget. A room with types (room_types) is built
    per type with that type's own settings (room_types)."""
    data = _rooms_config()
    if room is None or room not in (data.get('rooms') or ()):
        return {'cut_models_over': 0.0, 'detail_budget': {}, 'merge_faces': frozenset(), 'hollow_bevels': None}
    # the listed rooms' shared settings; the file's top-level hollow_bevels is the universal default, not theirs
    return _resolved({k: v for k, v in data.items() if k != 'hollow_bevels'})


def room_hollow_bevels(settings):
    """The standing bevels of a room's hollow collision plates: its own hollow_bevels (room_settings / a room type),
    else the universal default (mesh_geometry_env.hollow_bevels_default: the builder option, else the config's 2;
    COLLISION-WORLDWIDE-REDUCTION-64)."""
    if settings.get('hollow_bevels') is not None:
        return int(settings['hollow_bevels'])
    from hollow_bevels_env import hollow_bevels_default
    return hollow_bevels_default()


def room_recipe(room):
    """The visual recipe (config/visual-recipes.json) a room's named meshes are simplified with (config/chim-rooms.json
    recipe_rooms {room map: recipe}), or None: every room not listed is built as before."""
    name = (_rooms_config().get('recipe_rooms') or {}).get(room)
    if name is not None:
        from visual_recipes import load_recipes
        if name not in load_recipes()['recipes']:
            raise ValueError('config/chim-rooms.json recipe_rooms: unknown visual recipe ' + name)
    return name


EVERYWHERE_IN_ROOMS = 'everywhere_in_rooms'


def everywhere_in_rooms():
    """True when every room takes the everywhere recipe (config/chim-rooms.json everywhere_in_rooms, default true;
    VISUAL-EVERYWHERE-ROOMS-67): one model's replacement wherever that model is placed, rooms included. False keeps the
    method before v0.0.67: only the rooms recipe_rooms lists, and only their recipe's "ratio" rows. The everywhere
    recipe's own switch (AMIWIND_VISUAL_EVERYWHERE=off, visual_recipes.everywhere_recipe) turns it off in the rooms
    too."""
    value = _rooms_config().get(EVERYWHERE_IN_ROOMS, True)
    if not isinstance(value, bool):
        raise ValueError('config/chim-rooms.json everywhere_in_rooms must be true or false')
    return value


def room_plate_meshes(path=None):
    """{source path in lower case} of config/collision-room-plates.json (aw-collision-room-plates-1): the meshes whose
    collision in a room is the authored plates of their own collision triangles (room_plates). The path is named here,
    not as a module constant: no import-time change for the modules that import this one (BUILD-ROOM-ACTOR-REKEY-67)."""
    path = Path(path) if path else Path(__file__).resolve().parents[2] / 'config/collision-room-plates.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('format') != 'aw-collision-room-plates-1' or not isinstance(data.get('meshes'), dict):
        raise ValueError('%s: format aw-collision-room-plates-1 with a meshes table expected' % path.name)
    meshes = frozenset(k.replace(chr(92), '/').casefold() for k in data['meshes'])
    if not all(m.startswith('meshes/') and m.endswith('.nif') for m in meshes):
        raise ValueError('%s: every row is a mesh source path (meshes/....nif)' % path.name)
    return meshes


def room_plates(source, profile, meshes):
    """PROFILE of the mesh SOURCE placed in a room, with hollow_collision when MESHES (room_plate_meshes) lists it: its
    collision is the authored plates of its own collision triangles (mesh_geometry.shell_collision_parts) with the
    room's hollow bevels (room_hollow_bevels), as the room's own meshes/i/ meshes have it and as Morrowind collides
    (the triangles themselves: OpenMW components/nifbullet/bulletnifloader.cpp). Its drawn mesh is unchanged. The convex
    conversion (mesh_geometry.collision_parts) splits a piece only where a source triangle's centre lies inside its
    hull, so the hull of a shell (a passage, a socket, an arch) fills the space the triangles leave open: the Dwemer
    entrance around the Heart's sphere and around the chamber's revolving drum closed both ways out
    (FIRST-KILL-SPHERES-STILL-BLOCK-72). Any other mesh, a mesh without collision and a mover part keep PROFILE.
    Only the listed meshes' units and the rooms that place them re-key (the mesh unit key is the profile)."""
    if profile.get('collision_none') or source.replace(chr(92), '/').casefold() not in meshes:
        return profile
    return dict(profile, hollow_collision=True)


def room_visual_profiles(models, used, profiles, recipe=None, everywhere=True, document=None, method2=None):
    """The visual recipes (config/visual-recipes.json) and the hand-made meshes (method 2, config/model-method-2.json)
    on a room's mesh profiles, in place on PROFILES {source: profile} for the models USED (indices into MODELS, the
    room's scenery-index models). Returns {source: recipe name} of every mesh a recipe changed ('method-2' for a
    hand-made mesh).

    First the room's own recipe (RECIPE: config/chim-rooms.json recipe_rooms, room_recipe), its "ratio" rows only, as
    before (MESHOPT-HOT-MODELS-57: room-only extras such as the Ald'ruhn Manor District's shells); then, with
    EVERYWHERE, the everywhere recipe (visual_recipes.everywhere_recipe) for every mesh the room's recipe left as it
    was, every row kind as the CHIM frames apply it (chim.build: ratio, primitive, panel, collision tolerance;
    VISUAL-EVERYWHERE-ROOMS-67). Every row is keyed by the mesh's source path and packet SHA-256
    (visual_recipes.apply_recipe), so only that model type changes, wherever it is placed; a mesh no row names keeps
    its profile, so its unit key does not move. Last, method 2 (model_method2.apply_method2: a model's hand-made mesh
    wherever it is placed, keyed by path + NIF SHA-256; METHOD2 the table, read when not given), as in the CHIM
    frames."""
    from model_method2 import apply_method2, load_table
    from visual_recipes import apply_recipe, everywhere_recipe, load_recipes
    document = load_recipes() if document is None else document
    everywhere = everywhere_recipe(document) if everywhere else None
    method2 = load_table() if method2 is None else method2
    applied = {}
    for mi in used:
        model = models[mi]
        profile = profiles[model['source']]
        if recipe:
            entry = document['recipes'][recipe]['models'].get(model['source'].replace(chr(92), '/').lower())
            if entry is not None and 'ratio' in entry:
                profile = apply_recipe(profile, model, recipe, document)
        if everywhere and 'visual_recipe' not in profile:
            profile = apply_recipe(profile, model, everywhere, document)
        profile = apply_method2(profile, model, method2)
        if 'visual_recipe' in profile:
            applied[model['source']] = profile['visual_recipe']['name']
        profiles[model['source']] = profile
    return applied


def _rooms_config():
    return json.loads((Path(__file__).resolve().parents[2] / 'config/chim-rooms.json').read_text(encoding='utf-8'))


def _resolved(data, where='config/chim-rooms.json'):
    from chim.build import detail_budget
    cut = float(data.get('cut_models_over') or 0)
    if cut < 0:
        raise ValueError(where + ': cut_models_over must be 0 (off) or a width in local units')
    # merge_faces: room meshes whose faces go through the lossless planar merge (tools/planar_merge.py, the CHIM mesh
    # method 'merge': coplanar triangles with one texture mapping as one convex face, never more faces, the same picture)
    merge = frozenset(str(m).replace(chr(92), '/').lower() for m in (data.get('merge_faces') or ()))
    # hollow_bevels: the standing bevels of hollow collision plates (AKULAKHAN-CHAMBER-32MB-STALL-53): 0 = the profile's
    # (today), 1 = exact on the walkable plates only, 2 = approximate everywhere (as every non-hollow model)
    # absent: the universal default (mesh_geometry_env.hollow_bevels_default, COLLISION-WORLDWIDE-REDUCTION-64)
    bevels = data.get('hollow_bevels')
    if bevels is not None and bevels not in (0, 1, 2):
        raise ValueError(where + ': hollow_bevels must be 0, 1 or 2')
    return {'cut_models_over': cut, 'detail_budget': detail_budget(data.get('detail_budget')), 'merge_faces': merge,
            'hollow_bevels': bevels}


TYPE_SUFFIX = 't'      # rooms/<room>t<N>.crm: the record of type N of a room with types (engine chim_world.c RoomType)


def room_types():
    """{room: {'default': N, 'types': {N: settings}}} of the rooms built in several types (config/chim-rooms.json
    room_types; the maintainer, 2026-10-28: the Vivec Arena Pit's methods behind one saved setting,
    aw_vivec_arena_pit_type). The default type's record is rooms/<room>.crm, each other's rooms/<room>t<N>.crm, all on
    the one store; the engine loads the one the setting names (only its models). Types 0-9."""
    out = {}
    for room, spec in (_rooms_config().get('room_types') or {}).items():
        types = {int(n): _resolved(s, 'config/chim-rooms.json room_types %s type %s' % (room, n))
                 for n, s in spec['types'].items()}
        default = int(spec['default'])
        if default not in types or not all(0 <= n <= 9 for n in types):
            raise ValueError('config/chim-rooms.json room_types %s: types 0-9 and a default among them' % room)
        out[room] = {'default': default, 'types': types}
    return out


def light_level(value):
    """A light value (interior_lighting.point_light: 0..255 before clamping) as a stored level: 1 to 255 (0 means
    'no level' in the record, so a dark placement keeps level 1, the darkest)."""
    return max(1, min(255, int(round(value))))


def with_light(record, level, tint=0):
    """A placed record with its light level in the flags' high byte and its tint (0-7) in bits 2-4 (bits 0 and 1
    kept)."""
    if not 0 <= level <= 255:
        raise ValueError('Light level %r outside 0..255' % level)
    if not 0 <= tint <= 7:
        raise ValueError('Light tint %r outside 0..7' % tint)
    flags = struct.unpack_from('>H', record, FLAGS_AT)[0]
    if flags & 0xFF00:
        raise ValueError('Placed record flags already use the high byte')
    if flags & (7 << TINT_SHIFT):
        raise ValueError('Placed record flags already use bits 2-4')
    out = bytearray(record)
    struct.pack_into('>H', out, FLAGS_AT, flags | (level << 8) | (tint << TINT_SHIFT))
    return bytes(out)


def collision_reach(lumps):
    """HEART-CHAMBER-FLOOR-FALL-THROUGH-75: ((x, y, z), (x, y, z)) in the model frame, the box of the collision pieces a
    model image carries in its piece table (lump 4, chim.placed.piece_table: what the engine traces first,
    chim_chunks.c ChimChunks_ClipPlace); None for an image without a table or without pieces (a nonsolid part)."""
    if not lumps or len(lumps) < 5 or not lumps[4]:
        return None
    try:
        rows = P.read_piece_table(bytes(lumps[4]))
    except (ValueError, struct.error):
        return None
    if not rows:
        return None
    return (tuple(min(r[3][0][k] for r in rows) for k in range(3)),
            tuple(max(r[3][1][k] for r in rows) for k in range(3)))


def record_reach(lo, hi, lumps):
    """The model-frame box a placement's record stores (turned and placed by chim.placed.placed_box): the drawn box
    LO..HI, widened to hold the model's collision (LUMPS: its image's lumps, collision_reach) where the collision
    leaves it (ROOM-COLLISION-OUTSIDE-RECORD-BOX-76; first for the mover parts, HEART-CHAMBER-FLOOR-FALL-THROUGH-75).

    The engine moves a box only against the placements whose RECORD box the move meets (chim_room.c ChimRoom_Clip, the
    collision broadphase, and SightClip; a mover part's box is only widened about its origin in x and y, chim_room.c
    RoomLoad, ChimChunks_HingeRadius); the record box was the drawn box alone, so collision past it was never traced.
    The cut of an animated object (tools/object_movers.py cut_room, ENDGAME-CHAMBER-COLLAPSE-63, since v0.0.72-dev6)
    leaves an authored collision whole on the still part, whose own faces are a small part of the object: Akulakhan's
    still part draws 117 triangles at the base (record box z -1177 to -833 in the room) and holds the whole
    RootCollisionNode (z -1174 to 885), the ground in front of the Heart included; the player fell through the drawn
    ground beside the Heart. The same holds for any model whose authored collision reaches past its drawn faces: of
    the 141,991 placements of the v0.0.75 release build's 1,326 room records, 3,767 in 510 records carried collision
    more than 2 units past their stored box, up to 164 units (a Sotha Sil floor plate drawn as a small block,
    act_sotha_collide00) and 37 to 52 units (the Sotha Sil machine doors, the cave and ice walls); tools/chim/room_reach.py
    measures a store.

    A model without collision, or whose collision lies inside its drawn box, keeps LO, HI as given (the same objects,
    so its record is byte for byte as before); otherwise the union of both boxes."""
    reach = collision_reach(lumps)
    if reach is None or all(float(a) <= b and c <= float(d) for a, b, c, d in zip(lo, reach[0], reach[1], hi)):
        return lo, hi
    return ([min(float(a), b) for a, b in zip(lo, reach[0])], [max(float(a), b) for a, b in zip(hi, reach[1])])


def room_record(bounds, model_ids, records):
    """chimi/rooms/<room>.crm: header (kind ROOM, count = placements), room block, model list, placed records."""
    block = ROOM_BLOCK.pack(*bounds[0], *bounds[1], len(model_ids), 0)
    models = struct.pack('>%dI' % len(model_ids), *model_ids)
    body = block + models + b''.join(records)
    total = F.HEADER.size + len(body)
    # the directory field points at the model list, the data field at the placements (engine chim/chim_room.c)
    models_at = F.HEADER.size + ROOM_BLOCK.size
    return F.header(ROOM_KIND, len(records), models_at, models_at + len(models), total, FORMAT_VERSION) + body


def installed_room_refs(map_path):
    """Reference numbers a CHIM room map places: its entities' aw_ref (residents, activated objects, sounds) and its
    room record's placements (the placed meshes the room map no longer carries as entities); empty for another map.
    The image checks that count placements by map read both (IMAGE-ROOM-MAPS-LATE-PASSES-48)."""
    from chim.cut import source_ref
    room = installed_room(map_path)
    return set() if room is None else {source_ref(p['ref']) for p in room['placements']}


def room_placements(room_map):
    """aw_ref numbers of the placed meshes a room map holds (func_wall with an inline model)."""
    from chim.frame_map import entities
    out = set()
    for e in entities(Path(room_map).read_bytes()):
        if e.get('classname') == 'func_wall' and e.get('model', '').startswith('*') and e.get('aw_ref', '').isdigit():
            out.add(int(e['aw_ref']))
    return out


PLACEMENTS_FILE = 'placements.json'      # a batch room's kept placements (tools/chim_room_batches.py)
SHELL_KEY = '_chim_room_shell'          # worldspawn key of a shell room map: it holds no placed mesh


def kept_placements(work):
    """aw_ref numbers of the placements a room keeps: a batch room's placements.json (its room map is a shell with no
    placed mesh: tools/chim_room_batches.py), else the placed meshes of its compiled room map."""
    work = Path(work)
    if (work / PLACEMENTS_FILE).is_file():
        return set(json.loads((work / PLACEMENTS_FILE).read_text(encoding='utf-8')))
    return room_placements(work / 'room.bsp')


def room_harvest_numbers(harvest, data_files):
    """Reference numbers of the interior placements the harvest step makes harvestable (harvest_build.prepare: every
    representable interior small mushroom; none with --interiors off). A CHIM room leaves them out of its record and
    the image places each as its harvest entity from the room's catalogue (harvest_build.install chim_room_rows), as
    the CHIM world does outdoors (chim.build.harvest_numbers; CHIM-ROOM-HARVEST-DOUBLE-48)."""
    from harvest_build import interior, source_placements
    return {r['number'] for r in source_placements(harvest, data_files)[2] if interior(r)}


def room_selection(room, references, wanted, harvest=None):
    """(every kept placement, the placements the record holds, the harvest plants left out or None) of one room: the
    scenery export's references the room keeps (`wanted`, kept_placements), less those in `harvest` (reference
    numbers, room_harvest_numbers; None: none left out, the earlier form). A kept placement missing from the export,
    or a room left with nothing to place, is a ValueError naming the room."""
    every = [r for r in references if r['number'] in wanted]
    missing = set(wanted) - {r['number'] for r in every}
    if missing:
        raise ValueError('%s: %d placements of the room map are not in its scenery export (%s)'
                         % (room, len(missing), ', '.join(map(str, sorted(missing)[:5]))))
    if harvest is None:
        return every, every, None
    left_out = sorted(set(wanted) & set(harvest))
    selected = [r for r in every if r['number'] not in set(left_out)]
    if not selected:
        raise ValueError('%s: every placement of the room is a harvestable plant; the room has nothing to place' % room)
    return every, selected, left_out


TRACK_SUFFIX = '.awt'          # rooms/<room>.awt: the room's animated objects (tools/object_movers.py room_track_file)
MOVERS_DIR = 'object-movers'   # OUT/work/object-movers/<room>t<N>.mwpak (<room>.mwpak without types): a room's
                               # scenery export with its mover parts appended (object_movers.cut_room), one per type
                               # (the types are cut side by side), never in the room stage's work folder (another
                               # stage's output)


def room_input(work, pal_bytes, qbsp, jobs, cache, timer, collision_cache, harvest=None, settings=None, poses=None,
               dressing=None, movers=None, movers_archive=None):
    """One room's models, textures and placements (chim.build.frame_input with no ground), its light levels and
    bounds, from the room's own scenery export and compiled map (prepare_area.build_room's work folder).

    harvest: reference numbers the harvest step makes harvestable (room_harvest_numbers); the room's own are left out
    of its placements (returned as 'harvest_left_out', the image places them as harvest entities) and still count
    for its bounds, so the room's box is the same either way. None: every kept placement is placed (the earlier
    form: a harvestable plant stays a placed mesh, drawn and solid, not pickable).

    poses: the scripts' animation groups on objects (build: {'objects': chim.anim_poses.scripted_groups' objects,
    'data_files', 'work'}): the room's placements a script plays a group on get the group's end pose
    (chim.anim_poses.room_poses: 'poses' rows and the 'pose_spec' of the end-pose models; MWSCRIPT-PLAYGROUP-ACTORS-
    ONLY-68). None: none (the room as before).

    dressing: the room's part of the fine dressing export (chim.room_dressing.room_parts; WORLD-OBJECT-PARITY-SWEEP-72):
    its models join the room's after its own (chim.room_dressing.merge), its references are placed with the room's own
    and listed in 'fine_dressing' (the stage stores them after measuring, chim.room_dressing.fit). None: none (the
    room as before).

    movers: object_movers.room_plan of the animated objects (config/object-movers.json; ENDGAME-CHAMBER-COLLAPSE-63):
    each placement of one is cut into its mover parts, unreduced (object_movers.cut_room), the room gets 'track' (its
    track file, rooms/<room>.awt) and 'movers' (the cut's report). None: none (the room as before). movers_archive:
    the file the parts' geometry is written to (the room's export copied, the parts appended; in this stage's own work
    folder, one per record), required with movers."""
    import numpy as np
    from chim.build import frame_input, mesh_fingerprint, mesh_unit
    from interior_lighting import light_tint, point_colour, point_light
    from prepare_mesh_bsp import rock_profile
    from surface_flatten import load_profiles, mount_references
    from visual_offsets import apply_visual_offsets
    work = Path(work)
    index = json.loads((work / 'source/scenery-index.json').read_text())
    archive = work / 'source/scenery.mwpak'
    wanted, dressed = kept_placements(work), []
    if dressing:
        from chim.room_dressing import merge
        index, dressed = merge(index, dressing)
        wanted = set(wanted) | set(dressed)
    every, selected, left_out = room_selection(work.name, index['references'], wanted, harvest)
    # the animated objects of config/object-movers.json (the Heart Chamber's collapse, ENDGAME-CHAMBER-COLLAPSE-63):
    # each placement cut into one placement per mover part (MOVERS: object_movers.room_plan; None: no object cut)
    track_rows, track_report = [], {}
    if movers:
        from object_movers import cut_room
        if not movers_archive:
            raise ValueError('%s: the object movers need a file of their own for the parts' % work.name)
        Path(movers_archive).parent.mkdir(parents=True, exist_ok=True)
        selected, track_rows, track_report = cut_room(index['models'], selected, archive, Path(movers_archive), movers)
    # profiles exactly as prepare_mesh_bsp._append_meshes chooses them for a room
    profiles = {name: profile for group in index.get('groups', {}).values()
                for name, profile in group.get('visual_profiles', {}).items()}
    flatten = load_profiles(scene_kind='interior')
    used = sorted({r['model_index'] for r in selected})
    # SETTINGS: one type of a room with types (room_types); else the room's own settings (only listed rooms get any)
    rooms = settings or room_settings(work.name)
    plate_meshes = room_plate_meshes()
    for mi in used:
        model = index['models'][mi]
        if model.get('_mover_part'):
            # a mover part (object_movers.cut_room): its nodes' own faces, exactly; no detail budget, recipe,
            # flattening or face merging (a geometry rule is an acceptance condition: a room type that cannot hold
            # the exact parts is a budget conflict, reported by the heap check, never met by reducing a part)
            profiles[model['source']] = {}
            continue
        profiles.setdefault(model['source'], rock_profile(model['source'], model['triangles']))
        # the meshes of config/collision-room-plates.json collide in a room with their authored triangles as plates
        # (room_plates; FIRST-KILL-SPHERES-STILL-BLOCK-72: the Dwemer entrance's convex pieces closed the Heart's way out)
        profiles[model['source']] = room_plates(model['source'], profiles[model['source']], plate_meshes)
        if model['source'] in flatten:
            profiles[model['source']] = {**profiles[model['source']], 'flatten': flatten[model['source']]}
        if model['source'].replace(chr(92), '/').lower() in rooms.get('merge_faces', ()):
            profiles[model['source']] = dict(profiles[model['source']], faces='merge')
        target = rooms['detail_budget'].get(model['source'].replace(chr(92), '/').lower())
        if target and model['triangles'] > target:
            # a named detail budget for room meshes (config/chim-rooms.json): fewer visual triangles, the same
            # collision, the open rim locked, as chim.build applies an area's budget
            profiles[model['source']] = dict(profiles[model['source']], ratio=target / model['triangles'],
                                             visual_triangle_target=target, lod_preserve_border=True)
    # the visual recipes (room_visual_profiles): the room's own recipe (config/chim-rooms.json recipe_rooms, its ratio
    # rows: MESHOPT-HOT-MODELS-57), then the everywhere recipe in every room as in the CHIM frames, each row keyed by
    # the mesh's source + packet SHA-256 (VISUAL-EVERYWHERE-ROOMS-67): only the meshes a row names change, so only
    # their units and the rooms that place them re-key. The object movers' parts take none (object_movers.cut_room:
    # each part its nodes' own faces, unreduced)
    recipe_used = [mi for mi in used if not index['models'][mi].get('_mover_part')]
    recipes_applied = room_visual_profiles(index['models'], recipe_used, profiles, room_recipe(work.name),
                                           everywhere_in_rooms())
    # The surface route (tools/surface_extent.py, ENGINE-SURFACE-EXTENT-67; EXPERIMENTAL, off by default: a build
    # takes it with --surface-route own, AMIWIND_SURFACE_ROUTE=own): a model listed in config/surface-extent-models.json
    # (by path and the NIF's SHA-256) converts with its row's switches (the build's surface extent limit, the texel
    # density, the repeat bake) on a unit kind of its own ('mesh-extent'), so a cut no longer turns its large or much
    # repeated faces into many pieces; its route is in its profile, so in its key. With the route off (the default)
    # apply_route hands every profile back unchanged, so every model's profile, kind and key stay as they were; a
    # method-2 mesh or an object mover's part is never routed
    import room_roof
    import surface_extent
    route_table = surface_extent.load_table()
    for mi in recipe_used:
        model = index['models'][mi]
        profiles[model['source']] = surface_extent.apply_route(profiles[model['source']], model, route_table)
    models = list(index['models'])
    items = []
    for mi in used:
        model = models[mi]
        profile = profiles[model['source']]
        model['_profile'] = profile
        # a method-2 mesh (config/model-method-2.json) is a unit of its own kind, a mesh on the surface route too
        # (surface_extent.unit_kind: with the route off, model_method2.unit_kind's answer), a mesh with the room roof
        # rule too (room_roof.unit_kind: config/collision-room-roof.json's meshes, judged against every floor of their
        # mesh, ROOM-ROOF-RULE-MISSES-FOREIGN-DECK-76); every other mesh as before
        # a fine dressing model reads its own export's archive (chim.room_dressing.merge: '_archive')
        items.append((mesh_fingerprint(model, profile, index['textures'],
                                       room_roof.unit_kind(profile, surface_extent.unit_kind(profile))),
                      (mi, model, profile, model.get('_archive', archive), index['textures'])))
    with timer.section('meshes'):
        prepared = dict(zip(used, room_roof.run_mesh_units(items, mesh_unit, jobs, cache)))
    # the repeat catcher (UV-REPEAT-CATCHER-67): with the route taken, the room's models with a triangle that repeats
    # its texture more than 16 times, from their source meshes (already read for the conversion); the stage lists them
    # (build), never fails. With the route off (the default) it does not run, so a default room's record is as before
    surface_catch = surface_extent.catch_prepared(models, prepared, route_table) if surface_extent.route() == 'own' \
        else None
    from chim.build import mesh_result_keys
    mesh_fps = mesh_result_keys(items, prepared, used)
    centre = [0.0, 0.0]
    mount_references(index, selected, prepared, centre, SCALE)
    apply_visual_offsets(index, selected)
    # the left-out harvest plants count too: the room's box (its closed edge) is the same with or without them
    boxes = np.array([b for r in every for b in r['bounds']], dtype=float) * SCALE
    lo, hi = boxes.min(axis=0), boxes.max(axis=0)
    grain = 256.0
    low = [float(np.floor(lo[i] / grain) * grain) for i in range(2)]
    span = [float(np.ceil((hi[i] - low[i]) / grain) * grain) or grain for i in range(2)]
    frame = {'cell': (0, 0), 'centre': tuple(centre), 'low': tuple(low), 'span': tuple(span)}
    spec = frame_input(frame=frame, centre=centre, models=models, references=selected, prepared=prepared,
                       profiles=profiles, mesh_fps=mesh_fps, texture_records=index['textures'], archive=archive,
                       palette=pal_bytes, heights=None, materials=None, step=grain, floor=0.0, ceiling=0.0,
                       ground_textures={}, qbsp=qbsp, collision_cache=collision_cache, jobs=jobs,
                       cache=cache, timer=timer,
                       settings={'placement_format': '0.8', 'grain': grain, 'cut_models_over': rooms['cut_models_over'],
                                 'hollow_bevels': room_hollow_bevels(rooms)},
                       mesh_occluders=False,
                       terrain_on=False)
    lighting = index.get('lighting') or {}
    by_number = {r['number']: r for r in selected}
    levels, tints = {}, {}
    from chim.cut import source_ref
    for p in spec['placements']:
        # a tile of a model over the image budget has its own number; its light is its source placement's
        ref = by_number[source_ref(p['ref'])]
        centre_point = np.mean(np.array(ref['bounds'], dtype=float), axis=0) * SCALE
        levels[p['ref']] = light_level(point_light(centre_point, lighting)) if lighting else 0
        # 0.13: the colour that light leans toward (INTERIOR-SUNLIGHT-COLOUR-51)
        tints[p['ref']] = light_tint(point_colour(centre_point, lighting)) if lighting else 0
    out = {'room': work.name, 'spec': spec, 'levels': levels, 'tints': tints,
           'bounds': (tuple(float(v) for v in lo), tuple(float(v) for v in hi)),
           'cell': index.get('cell'), 'fallbacks': spec['fallbacks']}
    if surface_catch is not None:
        out['surface_catch'] = surface_catch
    if dressed:
        # the fine dressing this room places (chim.room_dressing: the stage stores it after measuring the room)
        out['fine_dressing'] = sorted(set(dressed) & {r['number'] for r in selected})
    if recipes_applied:
        # the receipt row's visual_recipes: {recipe: [mesh sources]} of the meshes a recipe changed in this room
        named = {}
        for source, name in sorted(recipes_applied.items()):
            named.setdefault(name, []).append(source.replace(chr(92), '/').lower())
        out['visual_recipes'] = named
    if left_out is not None:
        # the record's coordinates are quarter-scale original ones less the frame centre: the harvest catalogue's
        # map origin (harvest_build: map position = quarter-scale original position - origin)
        out['harvest_left_out'] = left_out
        out['harvest_origin'] = [float(centre[0]), float(centre[1]), 0.0]
    if poses:
        # MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68: the end poses of the placements a script plays a group on, made with the
        # room's own frame settings; a pose never fails the room (its row says why it was not made)
        from chim.anim_poses import room_poses
        with timer.section('end poses'):
            # the mover parts play their group in the engine (aw_trackplay.c): no end pose of their own
            rows, pose_spec = room_poses(
                work=work, index=index, archive=archive, selected=[r for r in selected if 'mover_of' not in r],
                models=models, profiles=profiles,
                spec=spec, objects=poses['objects'], data_files=poses['data_files'], pose_dir=poses['work'],
                frame_args={'frame': frame, 'centre': centre, 'palette': pal_bytes, 'step': grain, 'qbsp': qbsp,
                            'collision_cache': collision_cache, 'jobs': jobs, 'cache': cache, 'timer': timer,
                            'settings': {'placement_format': '0.8', 'grain': grain,
                                         'cut_models_over': rooms['cut_models_over'],
                                         'hollow_bevels': room_hollow_bevels(rooms)}})
        if rows:
            out['poses'] = rows
            if pose_spec is not None:
                out['pose_spec'] = pose_spec
    if track_rows:
        # the room's track file: each part's object and mover, each object's tracks (in room units, times the
        # placement's own scale) and sound keys (object_movers.room_track_file; engine aw_trackplay.c)
        from object_movers import mesh_key, room_track_file, scaled_record
        records = {}
        for r in selected:
            if 'mover_of' in r:
                source = models[r['model_index']]['source'].split('#')[0]
                records[r['mover_of']] = scaled_record(movers[mesh_key(source)]['record'], float(r.get('scale') or 1.0))
        out['track'] = room_track_file(records, track_rows)
        out['movers'] = track_report
    return out


EDGE_MARGIN = 64.0         # the closed edge stands this far outside the room's placements (today's void box: 32 + 8)
WALL = 64.0                # its thickness
ORIGIN_TOLERANCE = 0.01    # a room map's placement and the room record's: the same origin (chim.frame_map origin_check)


LIQUID_TOLERANCE = 0.01   # a liquid brush of room.map and the conversion's record: the same height
WATER_TEXTURE = '*water'
MAP_FACE = re.compile(r'^\s*\(([^)]*)\)\s*\(([^)]*)\)\s*\(([^)]*)\)\s*(\S+)')


def map_brushes(text):
    """The world brushes of a room map's source (room.map, prepare_quake.brush): [(textures, points)] with the set of
    face textures and every face point as (x, y, z)."""
    out, depth, faces = [], 0, None
    for line in text.splitlines():
        s = line.strip()
        if s == '{':
            depth += 1
            if depth == 2:
                faces = []
        elif s == '}':
            if depth == 2:
                out.append(({t for t, _ in faces}, [p for _, ps in faces for p in ps]))
                faces = None
            depth -= 1
            if depth == 0 and out:
                break                       # the worldspawn alone: its brushes are the world
        elif depth == 2 and faces is not None:
            m = MAP_FACE.match(s)
            if m:
                faces.append((m.group(4), [tuple(float(v) for v in m.group(k).split()) for k in (1, 2, 3)]))
    return out


def room_liquids(work):
    """(liquids, why) of a converted room: liquids None when it has none, else {'water': the water level or None,
    'lava': [{'hull': counter-clockwise [[x, y], ...], 'top': z}]} in the room map's units, taken from the brushes
    its room map compiles (room.map: the "*water" brush, one "*lava" prism per pool, tools/lava.pool_brushes) and
    checked against its conversion record (water_height x SCALE, the pools' tops). why: the reason a room with
    liquids cannot be a CHIM room yet (None when it can).

    A room whose water the room batch left out (tools/chim_room_batches.py water_plane: its level lies under every
    placement, so no plane, named in the record's water_note) gets {'water': None, 'lava': [], 'water_floor': True}:
    its room map's world then carries a water plane at the box floor (room_map), which the engine puts at the room's
    own level and moves with the scripts (engine/aga/src/aw_water.c, MWSCRIPT-WATER-LEVEL-STATIC-67). Such a room with
    lava pools keeps no plane (the lava would be carved under it, and the engine moves only a plain water plane)."""
    import lava
    work = Path(work)
    conversion = json.loads((work / 'conversion.json').read_text())
    height = conversion.get('water_height')
    pools = (conversion.get('lava') or {}).get('pools') or []
    dropped = height is None and 'under every placement' in str(conversion.get('water_note') or '')
    if height is None and not pools:
        return ({'water': None, 'lava': [], 'water_floor': True} if dropped else None), None
    brushes = map_brushes((work / 'room.map').read_text(encoding='cp1252'))
    water = None
    if height is not None:
        level = float(height) * SCALE
        tops = [max(p[2] for p in pts) for textures, pts in brushes if textures == {WATER_TEXTURE}]
        if len(tops) != 1 or abs(tops[0] - level) > LIQUID_TOLERANCE:
            return None, 'water: the room map has %d water brushes, none at the water height %.3f' % (len(tops), level)
        water = level
    prisms = []
    for textures, pts in brushes:
        if textures == {lava.TEXTURE}:
            top = max(p[2] for p in pts)
            hull = lava.convex_hull_2d([(p[0], p[1]) for p in pts if abs(p[2] - top) <= LIQUID_TOLERANCE])
            prisms.append({'hull': hull, 'top': round(top, 3)})
    beds = sum(1 for textures, _ in brushes if textures == {lava.BED_TEXTURE})
    # the record keeps a pool's top to 2 decimals (tools/lava.map_parts), the brush to 3: compared unrounded, so a top
    # such as -66.555 (record -66.55, brush -66.555) is the same height (CHIM-ROOM-LAVA-TOP-ROUNDING-48)
    want = sorted(float(p['top']) for p in pools)
    have = sorted(p['top'] for p in prisms)
    if len(have) != len(want) or beds != len(want) or any(abs(a - b) > LIQUID_TOLERANCE for a, b in zip(have, want)):
        return None, ('lava: the room map has %d lava and %d bed brushes for %d pools (tops %s, records %s)'
                      % (len(have), beds, len(want), have[:4], want[:4]))
    if any(len(p['hull']) < 3 for p in prisms):
        return None, 'lava: a pool brush without a plan polygon'
    # a pool whose bed reaches under the water level is carved into the water too (liquid_world: the lava wins inside
    # its prism, CHIM-ROOM-LAVA-UNDER-WATER-48); before, such a room kept its room map
    return {'water': water, 'lava': prisms}, None


def unsupported(work):
    """Why a room cannot be a CHIM room yet (None when it can). Water and lava come over as the CHIM room map's
    liquids (room_liquids, liquid_world); a room whose liquid brushes do not match its record, or with lava under its
    water, keeps its room map."""
    return room_liquids(work)[1]


def miptex_named(room_bsp_data, names):
    """{name: miptex bytes} of the named textures in a compiled map's texture lump (the room map's own "*water" and
    "*lava", made from the room's wad)."""
    lump = F.read_brush_image(room_bsp_data)[2]
    out = {}
    if len(lump) < 4:
        return out
    n = struct.unpack_from('<i', lump)[0]
    for o in struct.unpack_from('<%di' % n, lump, 4):
        if o < 0:
            continue
        name = lump[o:o + 16].split(b'\0')[0].decode('ascii', 'replace')
        w, h = struct.unpack_from('<II', lump, o + 16)
        if name in names and name not in out:
            out[name] = bytes(lump[o:o + 40 + w * h * 85 // 64])
    return out


def liquid_world(lo, hi, liquids, miptex):
    """The 15 lumps of a CHIM room map's world with the room's liquids, written directly as the exterior chunks write
    theirs (chim.terrain: water plane and lava cells, docs/chim/WORLD_FORMAT.md "Terrain of a chunk"), no qbsp:

    - water: the plane z = level across the room box: below it a CONTENTS_WATER leaf (swimming), above it the open
      air; the "*water" face on the plane seen from above and below (TEX_SPECIAL, no lightmap), as qbsp emits a
      liquid face and as the original game's interior water is one flat plane over the whole cell;
    - lava: each pool's prism (tools/lava.pool_brushes: LIQUID_DEPTH deep) carved out of the open air by the plan BSP
      the exterior chunks use (chim.terrain.lava_plan): a CONTENTS_LAVA leaf under the "*lava" warp face, seen from
      above and below. Its bed is a collision model of the room map (room_map, lava_beds).

    The standing hull is empty (the room edge and the beds are clip models). miptex: {texture name: miptex bytes}.
    Returns (lumps, report)."""
    import numpy as np
    from chim.frame_map import EMPTY
    from chim.models import SOLID_LEAF, BrushLumps
    from chim.terrain import (CONTENTS_EMPTY, CONTENTS_LAVA, CONTENTS_WATER, TEX_SPECIAL, lava_plan, lava_prisms,
                              polygon_area_xy, quake_texture_axes, short_box)
    import lava
    w = BrushLumps()
    up = np.array([0., 0., 1.])
    region = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
    water = liquids.get('water')
    nodes, leaves, faces = [], [SOLID_LEAF], []
    counts = {'water_faces': 0, 'lava_faces': 0, 'lava_leaves': 0, 'water_leaves': 0}

    def emit(poly2d, z, texture):
        flat = np.array([(x, y, z) for x, y in poly2d], dtype=float)
        if polygon_area_xy(flat) < 0:
            flat = flat[::-1].copy()
        pi = w.plane(up, z)
        first, num = w.faces([(flat, up, quake_texture_axes(up), np.zeros(2), texture),
                              (flat[::-1].copy(), -up, quake_texture_axes(-up), np.zeros(2), texture)],
                             lambda m: m, flags_of=lambda s: TEX_SPECIAL, light_of=lambda s: None,
                             plane_of=lambda s: (pi, 0 if s[1][2] > 0 else 1))
        ids = list(range(first, first + num))
        faces.extend(ids)
        return ids

    def add_node(normal, dist, bounds, ids=()):
        w.plane(normal, dist)
        nodes.append([normal, dist, None, None, bounds, ids[0] if ids else 0, len(ids)])
        return len(nodes) - 1

    def add_leaf(contents, bounds):
        leaves.append((contents, bounds))
        return -len(leaves)                     # -1 - index

    def carve(plan, bounds, fill=CONTENTS_EMPTY):
        """The plan's cells inside BOUNDS (one side of the water plane, or the whole box): FILL (the open air above
        the water, the water under it) around the lava prisms; inside a prism the lava wins (a pool whose bed reaches
        under the water level: its part under the plane is lava in the water, CHIM-ROOM-LAVA-UNDER-WATER-48). A
        pool's surface face is emitted on the side that holds it."""
        if plan[0] == 'air':
            return add_leaf(fill, bounds)
        if plan[0] == 'split':
            me = add_node(plan[1], plan[2], bounds)
            nodes[me][2] = carve(plan[3], bounds, fill)
            nodes[me][3] = carve(plan[4], bounds, fill)
            return me
        _, cell, top, bottom = plan[:4]
        z0, z1 = bounds[2], bounds[5]
        if top <= z0 or bottom >= z1:
            return add_leaf(fill, bounds)            # the prism lies wholly on the other side of the water plane
        ids = emit(cell, top, lava.TEXTURE) if z0 < top <= z1 else []
        counts['lava_faces'] += len(ids)
        me = add_node(up, top, bounds, ids)
        nodes[me][2] = add_leaf(fill, bounds)
        low = add_node(-up, -bottom, bounds)
        nodes[me][3] = low
        nodes[low][2] = add_leaf(fill, bounds)
        xs, ys = [x for x, _ in cell], [y for _, y in cell]
        nodes[low][3] = add_leaf(CONTENTS_LAVA, (min(xs), min(ys), max(bottom, z0), max(xs), max(ys), min(top, z1)))
        counts['lava_leaves'] += 1
        return me

    plan = lava_plan(region, lava_prisms(liquids.get('lava'), lava.LIQUID_DEPTH))
    box = (*lo, *hi)
    if water is not None:
        if not lo[2] < water < hi[2]:
            raise ValueError('The water level %.3f is outside the room box' % water)
        ids = emit(region, water, WATER_TEXTURE)
        counts['water_faces'] = len(ids)
        root = add_node(up, water, box, ids)
        nodes[root][2] = carve(plan, (lo[0], lo[1], water, hi[0], hi[1], hi[2]))
        # under the plane: the water, and the lava of every pool that reaches below it (carved the same way)
        nodes[root][3] = carve(plan, (lo[0], lo[1], lo[2], hi[0], hi[1], water), CONTENTS_WATER)
        counts['water_leaves'] = sum(1 for c, _ in leaves[1:] if c == CONTENTS_WATER)
    else:
        root = carve(plan, box)
        if root < 0:
            raise ValueError('No liquid lies in the room box')
    missing = sorted({t for t in w.textures} - set(miptex))
    if missing:
        raise ValueError('The room map has no %s texture' % ', '.join(missing))
    lumps = w.lumps
    for normal, dist, front, back, bounds, firstface, numfaces in nodes:
        lumps[5] += struct.pack('<ihh6h2H', w.plane(normal, dist), front, back, *short_box(bounds), firstface, numfaces)
    # every open leaf lists every liquid face (a handful): no visibility, every leaf is drawn
    lumps[10] = bytearray(SOLID_LEAF)
    for contents, bounds in leaves[1:]:
        lumps[10] += struct.pack('<2i6h2H4B', contents, -1, *short_box(bounds), 0, len(faces), 0, 0, 0, 0)
    lumps[11] = bytearray(struct.pack('<%dH' % len(faces), *faces))
    lumps[9] = bytearray(struct.pack('<iHH', 0, EMPTY & 65535, EMPTY & 65535))     # standing hull: empty
    names = list(w.textures)
    offsets, data = [], b''
    head = 4 + 4 * len(names)
    for name in names:
        offsets.append(head + len(data))
        data += miptex[name] + bytes(-len(miptex[name]) % 4)
    lumps[2] = bytearray(struct.pack('<i%di' % len(names), len(names), *offsets) + data)
    lumps[14] = bytearray(struct.pack('<9f7i', *lo, *hi, 0.0, 0.0, 0.0, root, 0, 0, 0, len(leaves) - 1,
                                      0, len(lumps[7]) // 20))
    return [bytes(x) for x in lumps], dict(counts, nodes=len(nodes), leaves=len(leaves) - 1, faces=len(faces),
                                           textures=names)


def water_floor_miptex(palette):
    """The "*water" texture of a room whose water plane the room batch left out (room_liquids' water_floor), whose
    compiled map holds none: the one the room batches give every room's water (tools/chim_room_batches.py build_shell,
    prepare_area.build_room's: a flat 64 x 64 colour on the game PALETTE, the palette.lmp path). Made here, beside the
    room map, so the room batch units keep their keys (build_shell is not touched)."""
    from PIL import Image
    from prepare_quake import miptex
    tile = Image.new('P', (16, 16), 255)
    tile.putpalette(Path(palette).read_bytes())
    liquid = Image.new('RGB', (64, 64), (65, 87, 91)).quantize(palette=tile, dither=Image.Dither.NONE)
    return miptex(WATER_TEXTURE, liquid)


def lava_beds(liquids):
    """The solid bed under each lava pool (tools/lava.pool_brushes: BED_THICKNESS under the liquid), as convex
    collision pieces (points, lo, hi) for chim.frame_map.add_clip_pieces."""
    import numpy as np
    import lava
    out = []
    for p in liquids.get('lava') or ():
        bottom = float(p['top']) - lava.LIQUID_DEPTH
        pts = np.array([(x, y, bottom) for x, y in p['hull']] + [(x, y, bottom - lava.BED_THICKNESS)
                                                                 for x, y in p['hull']], dtype=float)
        out.append((pts, tuple(pts.min(axis=0)), tuple(pts.max(axis=0))))
    return out


def liquid_extent(liquids):
    """(lo, hi) the room box must hold for the liquids: the water level and every pool with its bed."""
    import lava
    lo, hi = [float('inf')] * 3, [float('-inf')] * 3
    if liquids.get('water') is not None:
        lo[2] = hi[2] = float(liquids['water'])
    for p in liquids.get('lava') or ():
        for x, y in p['hull']:
            lo[0], lo[1], hi[0], hi[1] = min(lo[0], x), min(lo[1], y), max(hi[0], x), max(hi[1], y)
        lo[2] = min(lo[2], float(p['top']) - lava.LIQUID_DEPTH - lava.BED_THICKNESS)
        hi[2] = max(hi[2], float(p['top']))
    return lo, hi


def room_map(room_bsp, name, record, bounds, liquids=None, store=None, types=None, palette=None, effects=None):
    """maps/<room>.chim: the room map's entities with its placed meshes taken out (they are the room record's
    placements, checked at the same origins), the room's effect rows (EFFECTS: chim.room_effects.room_rows, each an
    aw_efx entity after the room's own, EFFECT-ACTIVATORS-DRAWN-72), the activated objects as collision-only edicts,
    and a shell world:
    empty space closed by clip walls on six sides. A room with liquids (room_liquids) gets them in that world
    (liquid_world: the water plane and the lava cells, with the room map's own "*water" and "*lava" textures) and
    each lava bed as one more clip model; the box grows to hold them. A room whose water the batch left out
    (water_floor) gets its water plane at the box floor plus one unit, with the batches' "*water" texture made from
    PALETTE (the game palette, palette.lmp) when the map has none: the engine puts the plane at the room's own level
    at every attach and moves it with the scripts (engine/aga/src/aw_water.c); under every placement it draws nothing.
    store: the interior store folder the record's model ids name (a batch room's shell map gets its static flames
    from it). Returns (bytes, report); raises ValueError on anything that cannot be carried."""
    from chim.frame_map import (FRAME_KEY, activated_refs, add_clip_models, add_clip_pieces, empty_world, entities,
                                entity_text, keep_activated, model_bounds)
    data = Path(room_bsp).read_bytes()
    from chim.cut import source_ref
    placed = {p['ref']: p['origin'] for p in read_room_record(record)['placements']}
    # tiles of a model over the image budget (chim.cut.budget_tile_unit): their source placement in the room map
    # stands for all of them (their origins are the tiles' centres, not the placement's)
    tiles_of = {}
    for r in placed:
        if source_ref(r) != r:
            tiles_of.setdefault(source_ref(r), []).append(r)
    # the mover parts of an animated object (tools/object_movers.py cut_room, ENDGAME-CHAMBER-COLLAPSE-63): the
    # object's placement in the room map stands for all of its parts and their tiles
    track = Path(store) / 'rooms' / (name + TRACK_SUFFIX) if store else None
    if track is not None and track.is_file():
        from object_movers import read_room_track_file
        for number, ref, _mover, _flags in read_room_track_file(track.read_bytes())['rows']:
            tiles_of.setdefault(ref, []).extend(r for r in placed if source_ref(r) == number)
    act = activated_refs()
    rows, found, refused, carried = [], [], [], set()
    every = entities(data)
    shell = bool(every and every[0].get('classname') == 'worldspawn' and every[0].get(SHELL_KEY) == '1')
    if shell:
        # a batch room's shell map (tools/chim_room_batches.py): no placed mesh in it; its placements are the room
        # record's by construction (the same scenery export and kept list), so there is no origin to compare
        carried = set(placed)
        refused += ['activated object %d has no CHIM room form in a batch room' % r for r in sorted(set(placed) & set(act))]
        every[0] = {k: v for k, v in every[0].items() if k != SHELL_KEY}
    for e in every:
        model, ref = e.get('model', ''), e.get('aw_ref', '')
        if e.get('classname') == 'func_wall' and model.startswith('*') and ref.isdigit():
            r = int(ref)
            if r not in placed and r in tiles_of and r not in act:
                carried.update(tiles_of[r])
                continue
            if r not in placed:
                refused.append('placed mesh %s is not in the room record' % ref)
                continue
            origin = [float(v) for v in e.get('origin', '0 0 0').split()]
            if max(abs(a - b) for a, b in zip(origin, placed[r])) > ORIGIN_TOLERANCE:
                refused.append('placed mesh %s: origin %s in the room map, %s in the record'
                               % (ref, origin, [round(v, 4) for v in placed[r]]))
            if r in act:
                row = {k: v for k, v in e.items() if k != 'model'}
                row['_box'] = tuple(tuple(round(v, 4) for v in b) for b in model_bounds(data, int(model[1:])))
                found.append(row)
            carried.add(r)
            continue
        if model.startswith('*'):
            refused.append('brush entity %s %s has no CHIM room form' % (e.get('classname'), model))
            continue
        rows.append(dict(e))
    missing = sorted(set(placed) - carried)
    if missing:
        refused.append('%d record placements are not in the room map (first: %s)' % (len(missing), missing[:5]))
    if not rows or rows[0].get('classname') != 'worldspawn':
        refused.append('the room map has no worldspawn first')
    if refused:
        raise ValueError('CHIM room %s: %s' % (name, '; '.join(refused[:6])))
    flame_report = None
    if shell and store is not None:
        # A batch room's shell map has no aw_flame (the room converter wrote them beside its placed meshes): the
        # room record's placements give them, from the store models' emitters (chim.flames,
        # CHIM-EXTERIOR-FLAMES-MISSING-48). A room converted whole keeps its own map's flames unchanged.
        from chim.flames import frame_rows, store_models
        # each flame names its placement (aw_ref): a taken candle's flame goes with it (TAKEN-LIGHT-FLAME-STAYS-60)
        flames, flame_report = frame_rows([{'owned': read_room_record(record)['placements']}], store_models(store),
                                          refs=True)
        rows += flames
    if effects:
        # the room's effect activators' emitters (chim.room_effects): the engine reads them with the map (aw_efx_world.c)
        from chim.room_effects import entity_rows
        rows += entity_rows(effects)
    world = rows[0]
    if shell and 'aw_hull' not in world:
        # The room world below (empty space, clip walls, liquids) is built here for both kinds of room; a room
        # converted whole inherits the declaration from its compiled map, a batch shell map never had one, so the
        # actor ground check refused every batch room resident (CHIM-ROOM-SHELL-NO-HULL-48)
        from player_hull import PROFILE
        world['aw_hull'] = PROFILE
    world.pop('wad', None)
    world.pop(FRAME_KEY, None)
    world['_chim_world'] = STORE
    world[ROOM_KEY] = name
    if types:
        # a room with types (room_types): the engine loads rooms/<room>t<N>.crm for aw_vivec_arena_pit_type N
        world['_chim_room_types'] = ' '.join(str(n) for n in types[0])
        world['_chim_room_type_default'] = str(types[1])
    lo = [v - EDGE_MARGIN for v in bounds[0]]
    hi = [v + EDGE_MARGIN for v in bounds[1]]
    liquid_report = None
    if liquids:
        ext_lo, ext_hi = liquid_extent(liquids)
        lo = [min(a, b - EDGE_MARGIN) for a, b in zip(lo, ext_lo)]
        hi = [max(a, b + EDGE_MARGIN) for a, b in zip(hi, ext_hi)]
        textures = miptex_named(data, (WATER_TEXTURE, '*lava'))
        if liquids.get('water_floor') and liquids.get('water') is None:
            # MWSCRIPT-WATER-LEVEL-STATIC-67: the plane the batch left out, at the room box's floor (the level the
            # scripts read is the cell's own, from the script file's water rows, not this plane's)
            liquids = dict(liquids, water=lo[2] + 1.0)
            if WATER_TEXTURE not in textures and palette is not None:
                textures[WATER_TEXTURE] = water_floor_miptex(palette)
        lumps, liquid_report = liquid_world(lo, hi, liquids, textures)
    else:
        lumps = empty_world(lo, hi)
    t = WALL
    boxes = [((lo[0] - t, lo[1] - t, lo[2] - t), (lo[0], hi[1] + t, hi[2] + t)),
             ((hi[0], lo[1] - t, lo[2] - t), (hi[0] + t, hi[1] + t, hi[2] + t)),
             ((lo[0], lo[1] - t, lo[2] - t), (hi[0], lo[1], hi[2] + t)),
             ((lo[0], hi[1], lo[2] - t), (hi[0], hi[1] + t, hi[2] + t)),
             ((lo[0], lo[1], lo[2] - t), (hi[0], hi[1], lo[2])),
             ((lo[0], lo[1], hi[2]), (hi[0], hi[1], hi[2] + t))]
    lumps, numbers = add_clip_models(lumps, boxes)
    rows += [{'classname': 'func_wall', 'model': '*%d' % n, 'aw_clip': name + ' room edge'} for n in numbers]
    if liquids and liquids.get('lava'):
        lumps, beds = add_clip_pieces(lumps, lava_beds(liquids))
        rows += [{'classname': 'func_wall', 'model': '*%d' % n, 'aw_clip': name + ' lava bed'} for n in beds]
        liquid_report['beds'] = len(beds)
    lumps, kept = keep_activated(lumps, rows, found)
    lumps[0] = entity_text(rows)
    out = F.brush_image(lumps)[0]
    report = {'entities': len(rows), 'placements_checked': len(carried), 'activated': kept,
              'edge': {'margin': EDGE_MARGIN, 'thickness': WALL, 'walls': len(numbers)}}
    if liquid_report is not None:
        report['liquids'] = dict(liquid_report, water=liquids.get('water'), lava_pools=len(liquids.get('lava') or ()),
                                 **({'water_floor': True} if liquids.get('water_floor') else {}))
    if flame_report is not None:
        report['flames'] = flame_report
    if effects:
        report['effects'] = len(effects)
    return out, report


def without_short_faces(image, render):
    """(image, render, dropped) of a store model without its faces of fewer than three edges
    (CRASH-BMODEL-NO-EDGES-CAVERN-72). chim.models.BrushLumps.faces writes a face's edge count as the length of its
    polygon with no lower bound; a face with no edges stops the engine's clipped submodel path ("no edges in bmodel"),
    one with one or two edges has no area. Such a face leaves the faces lump; the dmodel's and the nodes' face ranges,
    the mark surfaces and the leaves' mark ranges are renumbered (its surfedges and lightmap stay, unused). An image
    without such faces, and anything that is not a BSP29 brush image, is returned as it is, byte for byte."""
    if len(image) < F.BSP_HEADER or struct.unpack_from('<i', image)[0] != F.BSPVERSION:
        return image, render, 0
    at, size = struct.unpack_from('<ii', image, 4 + 8 * 7)
    keep = [f[3] >= 3 for f in struct.iter_unpack('<HhihH4Bi', image[at:at + size])]
    if all(keep):
        return image, render, 0
    lumps = [bytearray(x) for x in F.read_brush_image(image)]
    before = [0]                                 # kept faces before each face number
    for k in keep:
        before.append(before[-1] + k)

    def span(first, count):                      # a face range renumbered: (first, count)
        lo, hi = (before[max(0, min(n, len(keep)))] for n in (first, first + count))
        return lo, hi - lo
    lumps[7] = bytearray(b''.join(bytes(lumps[7][20 * i:20 * i + 20]) for i, k in enumerate(keep) if k))
    for o in range(0, len(lumps[5]), 24):        # nodes: firstface, numfaces (unsigned shorts at 20, 22)
        struct.pack_into('<HH', lumps[5], o + 20, *span(*struct.unpack_from('<HH', lumps[5], o + 20)))
    for o in range(0, len(lumps[14]), 64):       # dmodels: firstface, numfaces (ints at 56, 60)
        struct.pack_into('<ii', lumps[14], o + 56, *span(*struct.unpack_from('<ii', lumps[14], o + 56)))
    marks = [m for (m,) in struct.iter_unpack('<H', lumps[11])]
    kept_marks = [m >= len(keep) or keep[m] for m in marks]
    marks_before = [0]
    for k in kept_marks:
        marks_before.append(marks_before[-1] + k)
    lumps[11] = bytearray(b''.join(struct.pack('<H', before[m] if m < len(keep) else m)
                                   for m, k in zip(marks, kept_marks) if k))
    for o in range(0, len(lumps[10]), 28):       # leaves: firstmarksurface, nummarksurfaces (unsigned shorts at 20, 22)
        first, count = struct.unpack_from('<HH', lumps[10], o + 20)
        lo, hi = (marks_before[max(0, min(n, len(marks)))] for n in (first, first + count))
        struct.pack_into('<HH', lumps[10], o + 20, lo, hi - lo)
    image, render = F.brush_image(lumps)
    return image, render, len(keep) - sum(keep)


class Store:
    """The interior store being written: models and textures once by content, homed in the pack of the room that
    first uses them (rooms in build order, so a room's models lie together). A model never keeps a face of fewer
    than three edges (without_short_faces); those dropped are counted in short_faces and the store's receipt."""

    def __init__(self):
        self.texture_content, self.texture_records, self.texture_names = {}, [], {}
        self.model_content, self.model_records, self.model_names = {}, [], {}
        self.packs, self.current, self.current_bytes = [], [], 0
        self.home = {}                       # ('MODL'|'TEXR', id) -> pack index
        self.short_faces = []                # (model name, faces of fewer than three edges dropped)

    def _homed(self, kind, rid, data):
        self.current.append((kind, rid, data))
        self.current_bytes += len(data)
        self.home[(kind, rid)] = len(self.packs)

    def close_pack(self):
        if self.current:
            self.packs.append(self.current)
            self.current, self.current_bytes = [], 0

    def texture_id(self, src):
        from chim.fence import engine_name as engine_texture_name     # '{' for see-through textures, else as before
        mip = src['miptex']
        engine = mip[:16].split(b'\0')[0].decode('ascii') if src['engine'] is None else \
            engine_texture_name(src['engine'][0], src['engine'][1], len(self.texture_records))
        digest = hashlib.sha256(F.texture_content(engine, mip)).hexdigest()
        if digest not in self.texture_content:
            identity, n = src['identity'], 1
            while identity in self.texture_names and self.texture_names[identity] != digest:
                n += 1
                identity = '%s#%d' % (src['identity'], n)
            self.texture_names[identity] = digest
            tid = len(self.texture_records)
            self.texture_content[digest] = tid
            named = engine.encode('ascii').ljust(16, b'\0') + mip[16:]
            self.texture_records.append((identity, named, *src['size']))
            self._homed(b'TEXR', tid, named)
        return self.texture_content[digest]

    def model_id(self, variant, textures):
        from chim.world import resolved_image
        image, render = resolved_image(variant['lumps'], variant['texture_keys'],
                                       lambda k: self.texture_id(textures[k]))
        digest = hashlib.sha256(image).hexdigest()
        if digest not in self.model_content:
            name, n = variant['name'], 1
            while name in self.model_names and self.model_names[name] != digest:
                n += 1
                name = '%s#%d' % (variant['name'], n)
            self.model_names[name] = digest
            mid = len(self.model_records)
            self.model_content[digest] = mid
            image, render, dropped = without_short_faces(image, render)
            if dropped:
                self.short_faces.append((name, dropped))
                _log('model %s: %d face(s) of fewer than three edges left out' % (name, dropped))
            self.model_records.append((name, image, render))
            self._homed(b'MODL', mid, image)
        return self.model_content[digest]

    def add_room(self, room):
        """Store a room's models and textures; returns its record bytes and receipt row. A room with end poses
        ('poses', MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68) leaves its record's parts in self.pose_parts for the stage's last
        step (chim.anim_poses.store_poses), which adds the end-pose models after every room's own."""
        from chim.world import stored_box
        spec = room['spec']
        ids, records, placed_models, by_ref = [], [], {}, {}
        for pid, p in enumerate(spec['placements']):
            v = spec['variants'][p['variant']]
            if p['variant'] not in placed_models:
                placed_models[p['variant']] = self.model_id(v, spec['textures'])
            mid = placed_models[p['variant']]
            if mid not in ids:
                ids.append(mid)
            angles = p.get('angles') or (0.0, p['yaw'], 0.0)
            # the drawn box as every record stores it (chim.world.stored_box: shorts, one unit outward), holding the
            # model's collision where it reaches past (record_reach: every placement, ROOM-COLLISION-OUTSIDE-RECORD-
            # BOX-76; the mover parts first, HEART-CHAMBER-FLOOR-FALL-THROUGH-75)
            box = stored_box(*P.placed_box(p['origin'], angles, *record_reach(v['lo'], v['hi'], v.get('lumps'))))
            rec = P.placement(pid, p['ref'], mid, p['origin'], angles, 0, 0, 0, box, 1, p.get('story_hidden', False))
            records.append(with_light(rec, room['levels'].get(p['ref'], 0), room.get('tints', {}).get(p['ref'], 0)))
            if room.get('poses'):
                from chim.cut import source_ref
                by_ref[source_ref(p['ref'])] = None if source_ref(p['ref']) in by_ref else \
                    (mid, tuple(p['origin']), tuple(angles), box)
        if room.get('poses'):
            if not hasattr(self, 'pose_parts'):
                self.pose_parts = {}
            self.pose_parts[room['room']] = (room['bounds'], ids, records,
                                             {r: v for r, v in by_ref.items() if v is not None})
        if self.current_bytes >= PACK_BYTES:
            self.close_pack()
        data = room_record(room['bounds'], ids, records)
        return data, {'room': room['room'], 'cell': room['cell'], 'placements': len(records), 'models': len(ids),
                      'record_bytes': len(data), 'collision_union_fallbacks': room['fallbacks'],
                      'over_budget_tiles': spec.get('over_budget_tiles', {}),
                      'light_levels': [min(room['levels'].values() or [0]), max(room['levels'].values() or [0])],
                      'light_tints': {str(t): n for t, n in sorted(Counter(room.get('tints', {}).values()).items())}}

    def write(self, out):
        """Write OUT/chimi/: the index and the packs (refused, before anything is written, past the pack paths the
        engine keeps for an index)."""
        self.close_pack()
        if len(self.packs) > ENGINE_PATHS_KEPT:
            raise ValueError('Interior store: %d packs, past the %d pack paths the engine keeps for a store index '
                             '(CHIM_PATH_KEPT in chim_local.h): a larger PACK_BYTES or a larger engine limit'
                             % (len(self.packs), ENGINE_PATHS_KEPT))
        root = Path(out) / STORE
        root.mkdir(parents=True, exist_ok=True)
        files, at = [], {}
        for pi, records in enumerate(self.packs):
            blob = F.sector_file(records, FORMAT_VERSION)
            if len(blob) > F.FFS_MAX_PACK:
                raise ValueError('Interior store pack exceeds the 1 GiB file limit')
            name = 'p%02d.ccs' % pi
            (root / name).write_bytes(blob)
            for r in F.read_sector(blob):
                at[(r['kind'], r['id'])] = (pi, r['offset'])
            files.append({'kind': b'SECT', 'sector': pi, 'cell': (0, 0), 'bytes': len(blob), 'crc': F.crc32(blob),
                          'entries': len(records), 'path': name})
        from chim.world import DEFAULT_SETTINGS
        settings = dict(DEFAULT_SETTINGS, terrain_light=0, placements=0, models=len(self.model_records),
                        textures=len(self.texture_records), frames=0)
        models_dir = [(name, *at[(b'MODL', mid)], len(image), render)
                      for mid, (name, image, render) in enumerate(self.model_records)]
        textures_dir = [(name, *at[(b'TEXR', tid)], len(mip), w, h)
                        for tid, (name, mip, w, h) in enumerate(self.texture_records)]
        index = F.index_file(settings, files, models_dir, textures_dir, FORMAT_VERSION)
        (root / 'world.cwi').write_bytes(index)
        receipt = {'store': STORE, 'world_format': '%d.%d' % FORMAT_VERSION, 'models': len(self.model_records),
                   'textures': len(self.texture_records), 'packs': len(self.packs),
                   'model_bytes': sum(len(i) for _, i, _ in self.model_records),
                   'texture_bytes': sum(len(m) for _, m, _, _ in self.texture_records),
                   'index_bytes': len(index), 'pack_bytes': sum(f['bytes'] for f in files)}
        short = getattr(self, 'short_faces', None)
        if short:
            # the counted note of the faces left out (without_short_faces); absent when there are none, so a store
            # without them writes the receipt it wrote before
            receipt['short_faces_left_out'] = {'faces': sum(n for _, n in short), 'models': len(short),
                                               'first_models': [name for name, _ in short[:20]]}
        return receipt


def empty_room_input(work):
    """The room input of an empty room (tools/chim_room_batches.py build_empty, its conversion record's form 'empty
    room', ROOMS-SET-ASIDE-NOT-BUILT-67): no models and no placements, its box from its conversion record; None for
    every other room (room_input makes those). (The form is written here, not as a module constant: no import-time
    change for the other rooms' units.)"""
    work = Path(work)
    try:
        conversion = json.loads((work / 'conversion.json').read_text())
    except (OSError, ValueError):
        return None
    if conversion.get('form') != 'empty room':
        return None
    lo, hi = conversion['bounds']
    spec = {'placements': [], 'variants': [], 'textures': {}, 'fallbacks': [], 'over_budget_tiles': {}}
    return {'room': work.name, 'spec': spec, 'levels': {}, 'tints': {},
            'bounds': (tuple(float(v) for v in lo), tuple(float(v) for v in hi)), 'cell': conversion.get('cell'),
            'fallbacks': [], 'units': {}, 'timing': {}}


MOVERS_PLAN = 'object-movers.pickle'   # OUT/work/: the stage's object_movers.room_plan, written once (build)
_MOVERS_READ = {}


def _movers_plan(path):
    """The stage's object_movers.room_plan from its file (build wrote it), read once per worker process."""
    if path not in _MOVERS_READ:
        import pickle
        _MOVERS_READ[path] = pickle.loads(Path(path).read_bytes())
    return _MOVERS_READ[path]


def _room_task(task):
    """One room's input on a pool worker (its own unit cache handle on the shared cache folder and its own timer)."""
    from chim.units import Timer, UnitCache
    work, palette, qbsp, unit_cache, collision_cache = task[:5]
    harvest = task[5] if len(task) > 5 else None
    # a room with types (room_types): (type, its settings, is the default type)
    kind = task[6] if len(task) > 6 else None
    # the scripts' animation groups on objects (build: MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68), None without the game data
    poses = task[7] if len(task) > 7 else None
    # the room's part of the fine dressing export (chim.room_dressing), None: none
    dressing = task[8] if len(task) > 8 else None
    # the animated objects' plan (object_movers.room_plan, ENDGAME-CHAMBER-COLLAPSE-63): the stage's file of it, read
    # once per worker; None: no object cut
    movers = _movers_plan(task[9]) if len(task) > 9 and task[9] else None
    # the parts' geometry: beside the plan, one file per record (the types of a room run side by side)
    movers_archive = (Path(task[9]).parent / MOVERS_DIR / ('%s%s.mwpak' % (
        Path(work).name, '' if kind is None else '%s%d' % (TYPE_SUFFIX, kind[0])))) if movers else None
    cache, timer = UnitCache(Path(unit_cache)), Timer()
    try:
        room = empty_room_input(work)
        if room is None:
            room = room_input(work, Path(palette).read_bytes(), qbsp, 1, cache, timer, Path(collision_cache), harvest,
                              settings=kind[1] if kind else None, poses=poses, dressing=dressing, movers=movers,
                              movers_archive=movers_archive)
        if kind is not None:
            room['type'], room['type_default'] = kind[0], kind[2]
    except Exception as error:  # noqa: BLE001 (one room's failure costs that room only, named: CHIM-ROOM-FAIL-STAGE-48)
        import traceback
        where = traceback.extract_tb(error.__traceback__)[-1]
        out = {'room': Path(work).name, 'failed': '%s: %s (%s:%d %s)' % (
            type(error).__name__, error, Path(where.filename).name, where.lineno, where.name)}
        if kind is not None:
            out['type'], out['type_default'] = kind[0], kind[2]
        return out
    room['units'], room['timing'] = cache.stats, timer.report()
    return room


def room_cost(task):
    """A room's work, for largest first: the size of its room map (meshes, placements and light grow it alike); a batch
    room's shell map holds no mesh, so its scenery export's size (the meshes its models are made from)."""
    work = Path(task[0])
    if (work / PLACEMENTS_FILE).is_file():
        pack = work / 'source/scenery.mwpak'
        return pack.stat().st_size if pack.is_file() else 0     # an empty room (empty_room_input): no export
    return (work / 'room.bsp').stat().st_size
    return (work / 'room.bsp').stat().st_size


def build(room_works, palette, out, qbsp=None, jobs=1, unit_cache=None, harvest=None, data_files=None,
          object_poses='on', sdk=None):
    """Every room side by side, one room per worker, largest first (as the CHIM areas: one room's own steps are
    serial and a room has few meshes, so rooms one after another left most cores idle); the store is then written
    here alone, rooms in their input order, so a room's models lie together.

    harvest, data_files: the harvest step's output and the game data (builder default): each room leaves its
    harvestable plants out of its record (room_harvest_numbers; receipt row harvest_left_out) and the image places
    them as harvest entities (CHIM-ROOM-HARVEST-DOUBLE-48). Without them (--no-harvest), every plant stays a placed
    mesh of its room, as before.

    object_poses 'on' (the default) with data_files: the placements a script plays an animation group on get the
    group's end pose (chim.anim_poses: the end-pose models stored after every room's own, the rooms' model lists and
    OUT/chimi/poses.txt; MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68). 'off': none, the store as before (A/B). sdk: the Amiga
    SDK (target sizes): a room the 32 MB minimum cannot hold with its end-pose models stays as before
    (chim.anim_poses.fit_poses); None: not measured here."""
    from build_parallel import ordered_map
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    unit_cache = Path(unit_cache) if unit_cache else out / 'work' / 'chim-units'
    numbers, harvest_receipt = None, None
    pose_info, pose_census = None, None
    if object_poses not in ('on', 'off'):
        raise ValueError('CHIM rooms: --object-poses on|off, not %r' % object_poses)
    if data_files and object_poses == 'on':
        import time
        from chim.anim_poses import scripted_groups
        from mwad.masters import master_bytes
        started = time.time()
        census = scripted_groups(master_bytes(data_files))
        pose_info = {'objects': census['objects'], 'data_files': str(data_files), 'work': str(out / 'work' / 'poses')}
        pose_census = {k: census[k] for k in ('calls', 'actor_calls', 'unknown_targets')}
        pose_census['objects'] = len(census['objects'])
        _log('end poses: %d PlayGroup/LoopGroup calls in the scripts, %d on actors or the player, %d objects (%.1f s)'
             % (census['calls'], census['actor_calls'], len(census['objects']), time.time() - started))
    if harvest:
        if not data_files:
            raise ValueError('CHIM rooms: --harvest needs --data-files (the master the harvest source was made from)')
        numbers = frozenset(room_harvest_numbers(harvest, data_files))
        from harvest_build import SOURCE_RECEIPT
        harvest_receipt = {'source_sha256': hashlib.sha256((Path(harvest) / SOURCE_RECEIPT).read_bytes()).hexdigest(),
                           'interior_placements': len(numbers),
                           'rule': 'harvestable interior plants are left out of the room records; the image places '
                                   'each as its harvest entity (CHIM-ROOM-HARVEST-DOUBLE-48)'}
        _log('harvest: %d harvestable interior plants are left out of the room records' % len(numbers))
    # every large room fades into fog at the draw distance and draws nothing past it (config/large-rooms.txt): a
    # converted room at least LARGE_ROOM_SIDE across that the table does not list stops here, before any room work
    # (INTERIOR-FAR-BLANK-MANOR-56: unlisted, Akulakhan's Chamber overflowed the edge list and showed blank areas)
    from large_rooms import LARGE_ROOM_SIDE, missing_large_rooms
    missing = missing_large_rooms(room_works)
    if missing:
        raise ValueError('CHIM rooms: %d large room(s) not in config/large-rooms.txt (at least %d local units across; '
                         'tools/large_rooms.py AREA_WORK --write): %s' % (
                             len(missing), LARGE_ROOM_SIDE,
                             ', '.join('%s (%s, %d)' % row for row in missing[:12])))
    # the rooms' fine dressing (chim.room_dressing, WORLD-OBJECT-PARITY-SWEEP-72): the method (--room-fine-dressing, else
    # its own settings, room_dressing_env) and, for carried and budget, one export of every room's dressing
    # references; each room's part joins its input. deferred: nothing read, the rooms and the store as before
    from room_dressing_env import room_fine_dressing
    dressing_method = room_fine_dressing()
    dressing_parts, dressing_skipped = {}, {}
    # the rooms' effect activators (chim.room_effects, EFFECT-ACTIVATORS-DRAWN-72), read in the same pass: the drawn
    # sheets ride with the dressing's method, every emitter becomes an effect row of its room map (config/room-effects.json)
    from chim import room_effects
    effect_settings = room_effects.settings()
    sheets = dressing_method != 'deferred' and effect_settings['sheets'] == 'dressing'
    effects_found = {} if effect_settings['rows'] == 'on' else None
    effect_rows, effects_report, sheet_numbers = {}, None, set()
    if (dressing_method != 'deferred' or effects_found is not None) and data_files:
        import shutil
        import time
        from chim import room_dressing
        started = time.time()
        by_room, dressing_skipped = room_dressing.room_references(
            data_files, room_works, dressing=dressing_method != 'deferred', sheets=sheets, effects=effects_found)
        sheet_numbers = {r['number'] for rows_ in by_room.values() for r in rows_ if room_effects.is_sheet(r)}
        if effects_found:
            effect_rows, effects_report = room_effects.room_rows(data_files, effects_found)
            _log('effects: %d rows in %d rooms (%s), %d effect sheets carried by the dressing method; not drawn: %d' % (
                effects_report['rows'], effects_report['rooms'], ', '.join(
                    '%s %d' % kv for kv in effects_report['rows_by_kind'].items()), len(sheet_numbers),
                len(effects_report['not_drawn'])))
        if by_room:
            folder = out / 'work' / room_dressing.EXPORT
            if folder.exists():
                shutil.rmtree(folder)        # this stage's own export of an earlier try
            dressing_index = room_dressing.export(data_files, folder, by_room, jobs)
            dressing_parts = room_dressing.room_parts(dressing_index, folder / 'source/scenery.mwpak')
        _log('fine dressing (%s): %d references in %d rooms exported, %d models (%.1f s)%s' % (
            dressing_method, sum(len(v) for v in by_room.values()), len(by_room),
            len(dressing_index['models']) if by_room else 0, time.time() - started,
            '; not carried: ' + '; '.join('%s: %s' % kv for kv in sorted(dressing_skipped.items())[:8])
            if dressing_skipped else ''))
    # the animated objects (config/object-movers.json, ENDGAME-CHAMBER-COLLAPSE-63): read once from the game data into
    # OUT/work/object-movers.pickle; a room that places one gets its mover parts and its track file. Without the game
    # data (a test, --data-files absent) every listed object stays one placed model, as before
    movers_file, movers_receipt = None, None
    if data_files:
        from object_movers import listed, room_plan
        objects = listed()
        if objects:
            import pickle
            import time
            started = time.time()
            plan = room_plan(data_files, objects)
            movers_file = out / 'work' / MOVERS_PLAN
            movers_file.parent.mkdir(parents=True, exist_ok=True)
            movers_file.write_bytes(pickle.dumps(plan))
            movers_receipt = {m: {'group': p['group'], 'movers': len(p['movers']), 'riders': len(p['riders']),
                                  'record_bytes': len(p['record']), 'window': p['window']} for m, p in plan.items()}
            _log('object movers: %s (%.1f s)' % (', '.join('%s %d movers, %d record bytes' % (
                m, len(p['movers']), len(p['record'])) for m, p in plan.items()), time.time() - started))
    store = Store()
    types_of = room_types()
    rows, kept_bsp, tasks, liquids = [], [], [], {}
    (out / STORE / 'rooms').mkdir(parents=True, exist_ok=True)
    for work in room_works:
        work = Path(work)
        found, why = room_liquids(work)
        if found:
            liquids[work.name] = found
        if why:
            # the room keeps its room map (today's form), named in the receipt
            kept_bsp.append({'room': work.name, 'reason': why})
            _log('%s: kept as a room map: %s' % (work.name, why))
            continue
        base = (str(work), str(palette), qbsp and str(qbsp), str(unit_cache), str(out / 'work' / 'collision-cache'),
                numbers)
        # the room's fine dressing part (task[8], after the type and the end poses), only for a room that has one
        dress = dressing_parts.get(work.name)
        if work.name in types_of:
            spec = types_of[work.name]
            made = [base + ((n, settings, n == spec['default']),) + ((pose_info,) if pose_info or dress else ()) +
                    ((dress,) if dress else ()) for n, settings in sorted(spec['types'].items())]
        else:
            made = [base + ((None, pose_info) if pose_info or dress else ()) + ((dress,) if dress else ())]
        for task in made:
            # the animated objects' plan file (task[9], after the dressing part)
            tasks.append(task + (None,) * (9 - len(task)) + (str(movers_file),) if movers_file else task)
    units, timing, failed, typed = {}, {}, [], []
    dress_records = {}    # record name: the dressing part chim.room_dressing.fit stores after measuring
    pending = []          # (record name, room input) of the rooms with end poses (chim.anim_poses.store_poses)
    catches = {}          # the repeat catcher's numbers per model (with the surface route taken)
    for room in ordered_map(_room_task, tasks, max(1, int(jobs or 1)), cost=room_cost):
        # the repeat catcher's numbers (never part of a room record): gathered per model, with the rooms it stands in
        for source, stats in (room.pop('surface_catch', None) or {}).items():
            catches.setdefault(source, dict(stats, rooms=[]))['rooms'].append(room['room'])
        if room.get('type') is not None and not room['type_default'] and room.get('failed'):
            failed.append({'room': '%s%s%d' % (room['room'], TYPE_SUFFIX, room['type']), 'reason': room['failed']})
            _log('%s type %d: FAILED, not made: %s' % (room['room'], room['type'], room['failed']))
            continue
        if room.get('type') is not None and not room['type_default'] and not room.get('failed'):
            # another type of a room with types: its record beside the default's, on the same store; no room map of
            # its own (the default type's room map names the types, the engine picks the record)
            name = '%s%s%d' % (room['room'], TYPE_SUFFIX, room['type'])
            room.pop('units', None)
            room.pop('timing', None)
            if room.get('fine_dressing'):
                # stored without its fine dressing; chim.room_dressing.fit adds what the record carries
                from chim.room_dressing import split
                room, dress_records[name] = split(room)
            track = room.pop('track', None)
            data, row = store.add_room(dict(room, room=name))
            (out / STORE / 'rooms' / (name + '.crm')).write_bytes(data)
            if track:
                # the type's animated objects (aw_trackplay.c reads rooms/<record>.awt with the record)
                (out / STORE / 'rooms' / (name + TRACK_SUFFIX)).write_bytes(track)
                row['movers'], row['track_bytes'] = room.get('movers'), len(track)
            typed.append(dict(row, type_of=room['room'], type=room['type'], record_sha256=hashlib.sha256(data).hexdigest()))
            if room.get('poses'):
                pending.append((name, room))
            _log('%s: type %d record %s: %d placements, %d models' % (room['room'], room['type'], name,
                                                                     row['placements'], row['models']))
            continue
        if room.get('failed'):
            # the room is not made; the image leaves it out (a batch room's shell map too) and its doors stay inert
            failed.append({'room': room['room'], 'reason': room['failed']})
            _log('%s: FAILED, not made: %s' % (room['room'], room['failed']))
            continue
        for kind, counts in room.pop('units').items():
            for k, v in counts.items():
                units.setdefault(kind, {}).setdefault(k, 0)
                units[kind][k] += v if isinstance(v, (int, float)) else 0
        timing[room['room']] = room.pop('timing')
        if room.get('fine_dressing'):
            # stored without its fine dressing; chim.room_dressing.fit adds what the record carries
            from chim.room_dressing import split
            room, dress_records[room['room']] = split(room)
        track = room.pop('track', None)
        data, row = store.add_room(room)
        (out / STORE / 'rooms' / (room['room'] + '.crm')).write_bytes(data)
        if track:
            # the room's animated objects: their parts and tracks (engine aw_trackplay.c), read with the room
            (out / STORE / 'rooms' / (room['room'] + TRACK_SUFFIX)).write_bytes(track)
            row['movers'], row['track_bytes'] = room.get('movers'), len(track)
        row['bounds'] = [list(room['bounds'][0]), list(room['bounds'][1])]
        row['record_sha256'] = hashlib.sha256(data).hexdigest()
        if room.get('type') is not None:
            # the default type of a room with types: its room map names every type (engine RoomType)
            row['types'] = sorted(types_of[room['room']]['types'])
            row['type_default'] = room['type']
        if room['room'] in liquids:
            # the image step's room map writes them into its world (room_map)
            row['liquids'] = liquids[room['room']]
        if 'harvest_left_out' in room:
            # the image places these as harvest entities (harvest_build.chim_room_rows)
            row['harvest_left_out'] = room['harvest_left_out']
            row['harvest_origin'] = room['harvest_origin']
        if room.get('visual_recipes'):
            # the meshes a visual recipe changed in this room (room_visual_profiles, VISUAL-EVERYWHERE-ROOMS-67)
            row['visual_recipes'] = room['visual_recipes']
        if room['room'] in effect_rows:
            # the room's effect rows (chim.room_effects): the image step's room map writes them as aw_efx entities
            row['effects'] = effect_rows[room['room']]
        if room.get('poses'):
            pending.append((room['room'], room))
        rows.append(row)
        _log('%s: %d placements, %d models%s' % (row['room'], row['placements'], row['models'],
                                                 ', %d harvestable plants left out' % len(row['harvest_left_out'])
                                                 if row.get('harvest_left_out') else ''))
    pose_receipt = None
    if pose_info is not None:
        # MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68: the end-pose models after every room's own (no other id moves), the rooms'
        # model lists and the pose table, before the store is written
        from chim.anim_poses import store_poses
        pose_rows = {r['room']: r for r in rows + typed}
        pose_receipt = store_poses(store, out, pending, pose_rows, getattr(store, 'pose_parts', {}))
        pose_receipt['census'] = pose_census
        _log('end poses: %d rows in %d rooms, %d models added (%d bytes), %d not made%s' % (
            pose_receipt['rows'], len(pose_receipt['rooms']), pose_receipt['models_added'],
            pose_receipt['model_bytes_added'], len(pose_receipt['failed']),
            ''.join('; %s %s %s: %s' % (f['room'], f.get('id'), f['group'], f.get('reason'))
                    for f in pose_receipt['failed'][:8])))
    receipt = {'format': 'aw-chim-rooms-1', 'store': store.write(out), 'rooms': rows, 'kept_room_maps': kept_bsp,
               'failed_rooms': failed, 'units': units, 'timing': timing, 'jobs': int(jobs or 1)}
    if movers_receipt is not None:
        # the animated objects cut into their mover parts (the rooms' rows: 'movers', 'track_bytes')
        receipt['object_movers'] = movers_receipt
    if pose_receipt is not None:
        # the rooms the 32 MB minimum cannot hold with their end-pose models stay as before; the models no room keeps
        # leave the store, which is written again (chim.anim_poses.fit_poses)
        from chim.anim_poses import fit_poses
        packs_before = len(store.packs)
        fit = fit_poses(store, out, sdk, jobs, pose_rows, pose_receipt, pose_receipt.pop('first_model'),
                        pose_receipt.pop('first_pack'))
        pose_receipt['fit'] = fit
        if fit['left_out']:
            receipt['store'] = store.write(out)
            for k in range(len(store.packs), packs_before):
                (out / STORE / ('p%02d.ccs' % k)).unlink()     # a pack of end-pose models nobody keeps
        _log('end poses: 32 MB fit %s; left as before: %s' % (
            fit['status'], '; '.join('%s: %s' % kv for kv in fit['left_out'].items()) or 'none'))
        receipt['poses'] = pose_receipt
    # the rooms' fine dressing (chim.room_dressing.fit), last: every room measured in the store as written so far (its
    # own models and its end poses: its class as without the dressing), each record's share stored after everything
    # else and the store written again; the report OUT/fine-dressing.json in every method
    from chim import room_dressing
    if dressing_method == 'deferred':
        fine = room_dressing.deferred_report(room_works)
    else:
        fine = room_dressing.fit(store, out, dressing_method, dress_records, {r['room']: r for r in rows + typed},
                                 sdk=sdk, jobs=jobs, written=True)
        fine['not_carried'] = dressing_skipped
        if fine['carried']:
            receipt['store'] = store.write(out)
    room_dressing.sheet_summary(fine, sheet_numbers)
    room_dressing.write_report(out, fine)
    receipt['fine_dressing'] = dict({k: fine.get(k) for k in ('method', 'candidates', 'carried', 'left_out',
                                                              'models_added', 'status')}, report=room_dressing.REPORT)
    sheet_counts = {k: v for k, v in fine['effect_sheets'].items() if k != 'numbers'}
    receipt['effects'] = dict(effect_settings, sheets_carried=sheet_counts,
                              **({'rows_report': dict(effects_report, rows_in_rooms_made=sum(
                                  len(r.get('effects') or ()) for r in rows))} if effects_report else {}))
    if typed:
        receipt['room_types'] = typed
    # the repeat catcher's list (OUT/surface-catcher.json and .md, UV-REPEAT-CATCHER-67): a build that takes the
    # surface route lists the models whose triangles repeat their texture past the threshold, routed or not; it never
    # fails the build. With the route off (the default) neither the list nor the receipt row is written
    import surface_extent
    if surface_extent.route() == 'own':
        receipt['surface_catcher'] = surface_extent.write_catcher(out, catches)
    if harvest_receipt is not None:
        harvest_receipt['left_out'] = sum(len(r.get('harvest_left_out', ())) for r in rows)
        receipt['harvest'] = harvest_receipt
    if failed:
        _log('%d rooms FAILED and are not made (receipt failed_rooms): %s' % (
            len(failed), '; '.join('%s: %s' % (f['room'], f['reason']) for f in failed)))
    (out / 'chim-rooms-receipt.json').write_text(json.dumps(receipt, indent=1, sort_keys=True, default=str) + '\n',
                                                 encoding='utf-8', newline='\n')
    return receipt


def is_shell_map(data):
    """True for a batch room's shell map (tools/chim_room_batches.py shell_map: its worldspawn says SHELL_KEY)."""
    from chim.frame_map import entities
    try:
        first = entities(data)[:1]
    except (ValueError, struct.error, UnicodeDecodeError):
        return False
    return bool(first) and first[0].get('classname') == 'worldspawn' and first[0].get(SHELL_KEY) == '1'


def _room_map_task(task):
    """One room's CHIM room map on a pool worker: (room, bytes, report); the caller alone writes the files."""
    bsp, name, record_path, bounds, liquids = task[:5]
    types = task[5] if len(task) > 5 else None
    palette = task[6] if len(task) > 6 else None      # the game palette (a room whose batch left its water out)
    effects = task[7] if len(task) > 7 else None      # the room's effect rows (chim.room_effects)
    # the store is the folder above rooms/<room>.crm
    data, report = room_map(bsp, name, Path(record_path).read_bytes(), bounds, liquids,
                            store=Path(record_path).parent.parent, types=types, palette=palette, effects=effects)
    return name, data, report


def install(rooms_out, id1, jobs=1):
    """The image step: the interior store into id1/chimi/ and, for every room record whose room map the image holds
    (id1/maps/<room>.bsp, final: residents and banks in), its room map id1/maps/<room>.chim made from that map; the
    .bsp is removed (the engine loads the .chim). The room maps are made side by side (one room per worker, largest
    first); the files are written here alone. Returns the install record."""
    from build_parallel import ordered_map
    from map_files import frame_map_path
    from mwad.paths import copy_tree
    rooms_out, id1 = Path(rooms_out), Path(id1)
    receipt = json.loads((rooms_out / 'chim-rooms-receipt.json').read_text())
    target = id1 / STORE
    if target.exists():
        raise ValueError('An interior store is already installed: %s' % target)
    copy_tree(rooms_out / STORE, target)        # writable copies (the stage output may be read-only in the pool)
    installed, absent, tasks = [], [], []
    palette = id1 / 'gfx/palette.lmp'
    palette = str(palette) if palette.is_file() else None
    for row in receipt['rooms']:
        bsp = id1 / 'maps' / (row['room'] + '.bsp')
        if not bsp.is_file():
            absent.append(row['room'])
            continue
        tasks.append((str(bsp), row['room'], str(target / 'rooms' / (row['room'] + '.crm')), row['bounds'],
                      row.get('liquids'), (row['types'], row['type_default']) if 'types' in row else None, palette,
                      row.get('effects')))
    for name, data, report in ordered_map(_room_map_task, tasks, max(1, int(jobs or 1)),
                                          cost=lambda t: Path(t[0]).stat().st_size):
        bsp = id1 / 'maps' / (name + '.bsp')
        frame_map_path(id1, name, 'chim').write_bytes(data)
        installed.append(dict(report, room=name, room_map_bytes=len(data), bsp_bytes=bsp.stat().st_size,
                              sha256=hashlib.sha256(data).hexdigest()))
        bsp.unlink()
    # records of rooms the image does not hold are not shipped
    for room in absent:
        (target / 'rooms' / (room + '.crm')).unlink()
        if (target / 'rooms' / (room + TRACK_SUFFIX)).is_file():
            (target / 'rooms' / (room + TRACK_SUFFIX)).unlink()       # its animated objects go with it
    # and the other types' records of such a room
    for row in receipt.get('room_types', []):
        if row['type_of'] in absent:
            (target / 'rooms' / (row['room'] + '.crm')).unlink()
            if (target / 'rooms' / (row['room'] + TRACK_SUFFIX)).is_file():
                (target / 'rooms' / (row['room'] + TRACK_SUFFIX)).unlink()
    # a batch room's shell map (no world of its own: tools/chim_room_batches.py) whose CHIM room was not made (failed,
    # or kept as a room map) is no room: it leaves the image, so its doors stay inert ("Interior unavailable")
    removed = []
    for row in list(receipt.get('failed_rooms', [])) + list(receipt.get('kept_room_maps', [])):
        bsp = id1 / 'maps' / (row['room'] + '.bsp')
        if bsp.is_file() and is_shell_map(bsp.read_bytes()):
            bsp.unlink()
            removed.append({'room': row['room'], 'reason': row['reason']})
    store_bytes = sum(p.stat().st_size for p in target.rglob('*') if p.is_file())
    return {'store': STORE, 'rooms': installed, 'not_in_image': absent, 'kept_room_maps': receipt['kept_room_maps'],
            'failed_rooms': receipt.get('failed_rooms', []), 'shell_maps_removed': removed,
            'store_bytes': store_bytes, 'room_map_bytes': sum(r['room_map_bytes'] for r in installed),
            'replaced_bsp_bytes': sum(r['bsp_bytes'] for r in installed)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--room-work', action='append', default=[], help="a converted room's work folder")
    ap.add_argument('--rooms-from', action='append', default=[],
                    help="a room stage's area-work folder: every room in it (a folder with room.bsp); absent: none")
    ap.add_argument('--palette', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--qbsp')
    ap.add_argument('--unit-cache')
    ap.add_argument('--jobs', type=int, default=1)
    ap.add_argument('--harvest', help="the harvest step's output (tools/harvest_build.py prepare): the rooms leave its "
                                      "plants out, the image places them as harvest entities; absent: plants stay "
                                      "placed meshes")
    ap.add_argument('--data-files', help='the game data: the harvest source was made from it (with --harvest), and the '
                                         'scripts and models of the end poses are read from it')
    ap.add_argument('--object-poses', choices=('on', 'off'), default='on',
                    help="the end pose of a script's animation group on a placed object (MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68, "
                         "with --data-files); off: none, the store as before (A/B)")
    ap.add_argument('--sdk', help='the Amiga SDK (target structure sizes): the early room heap check '
                                  '(chim.heap.require_room_store_heap, ROOM-AKULAKHAN-HEAP-52) runs on the store, '
                                  'OUT/%s; absent: recorded as not run' % EARLY_HEAP_REPORT)
    # the surface route's settings (tools/surface_extent.py): tools/build.py passes only those not at their default,
    # so a default build's command for this stage is unchanged
    import surface_extent
    surface_extent.add_options(ap)
    args = ap.parse_args(argv)
    surface_extent.apply_args(args)
    works = list(args.room_work)
    for folder in args.rooms_from:
        if Path(folder).is_dir():
            works += sorted(str(d) for d in Path(folder).iterdir() if (d / 'room.bsp').is_file())
    receipt = build(works, args.palette, args.out, args.qbsp, args.jobs, args.unit_cache, args.harvest,
                    args.data_files, args.object_poses, args.sdk)
    print(json.dumps(receipt['store'], indent=1))
    heap = early_room_heap(args.out, args.sdk, args.jobs)
    # the rooms' fine dressing against the same check: each record's class after; under the budget a record whose
    # class moved stops the stage here (chim.room_dressing.verify, WORLD-OBJECT-PARITY-SWEEP-72)
    from chim.room_dressing import verify
    verify(args.out, heap)


EARLY_HEAP_REPORT = 'chim-room-heap-early.json'


def early_room_heap(out, sdk, jobs=1):
    """The early room heap check on the store this stage wrote (ROOM-AKULAKHAN-HEAP-52: the image's room heap gate
    stopped a build 39 minutes in): every room against what the 32 MB minimum can give it at most (its room map at its
    smallest), so a room the image's gate will refuse stops the build here, seconds after the store is written."""
    import time
    from chim.heap import require_room_store_heap
    started = time.time()
    report = require_room_store_heap(out, sdk, report_path=Path(out) / EARLY_HEAP_REPORT, jobs=jobs)
    rooms = report.get('rooms', {})
    _log('room heap (early): %s, %d rooms, %d past one bank at 32 MB, least headroom %s, %.1f s (%s)' % (
        report['status'], len(rooms), sum(1 for r in rooms.values() if isinstance(r.get('walk_32mb'), dict)),
        min((r['headroom_32mb_bytes'] for r in rooms.values()), default='-'), time.time() - started, EARLY_HEAP_REPORT))
    return report


if __name__ == '__main__':
    main()
