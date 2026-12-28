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
                        map's markers of the named exterior cells, the local map's door markers; and the switches
                        (see THE SWITCHES), for the page's Switches layer and the route tools to name one;
  place-index.json      every named place in the game's own spelling, for the save form's lookups (place_index):
                        the regions, the named exterior places, and every interior (tools/poi_checklist.py build: its
                        kind, its region) at its first door from outside, or at that of the interior it is reached
                        through;
  objects.json          the placed objects that shape a way, as outlines on the ground: buildings, walls, bridges,
                        docks, doors, rocks, ground pieces and the rest, each of the kind its record id and model name
                        give it (see THE KINDS; each the convex outline of its model's points, as placed: the
                        reference's position, rotation and scale; tools/prepare_scenery.py model_geometry; a rock's,
                        that of its part above the land, and a rock standing in the water's, that of its part at
                        the water line, with its squares: see THE COLLISION), each row
                        with its reference number, its bottom's and top's height and, for steps and stairs, the axis
                        they are walked along (OBJECT_ROW); its title, the game name of its record (a door, a
                        container, an activator) or else the interior a door on it leads into (object_titles); and a
                        deck's walking surface, read from its model's faces (walk_samples, walk_grid); whether and
                        where it stops the player in the game (see THE COLLISION); the page's
                        crossing check reads them (tools/map_paths.py crossings); a lava pool is a row of the kind
                        lava (see THE LAVA), a switch one of the kind switch (see THE SWITCHES);
  flora.json            the trees and plants (see THE KINDS) the same way, its own layer: off by default on the page so
                        it does not hide the ground;
  seabed.json           the rocks standing in the water as they reach down to the land under it (rows of the kind
                        seabed: each the outline of its collision points more than a step above the land under them,
                        the outline a rock on the land has), for the page to draw faintly under the solid rocks; never
                        read by the crossing check: a swimmer at the surface does not reach it (see THE COLLISION);
  pins.json             known places from the master's references (the Seyda Neen census office's doors, Balmora's
                        silt strider, Pelagiad's tavern door, Fort Moonmoth's door) at their exact positions.
THE ROADS: each land texture whose record name or file name says road or cobble is a road (index "textures": road);
the page highlights those squares and lets you pick more from the same list.
THE LAVA: a placed object whose record's script hurts an actor standing on it (tools/lava.py molten_objects: the
in_lava_* pools of the Red Mountain and the Ashlands) is a lava pool, a row of the kind lava in objects.json: its
outline is the plan of its model's upward lava faces as placed (tools/lava.py footprint), its top the lava's surface,
and its last field {dps, visible}: the damage a second and the visible part of the pool, the rectangles where the
land lies below the surface (tools/lava_map.py visible_rects; a pool's buried part is ground, WORLDMAP-LAVA-MISMATCH-36).
A land texture whose record name or file name says lava (tools/lava.py is_lava_texture) is lava rock ground (index
"textures": lava): the cooled rock of Molag Amur and the Red Mountain, which the game never hurts on (only the pools'
script does). The page draws both in red, each its own layer, and the crossing check names a leg into a pool.
THE SWITCHES: a placed activator that the player works (its script reads OnActivate) and whose script moves, turns,
enables, disables, locks, unlocks or activates another object (tools/world_mechanisms.py switches: the Ghostgate's
gate switches, levers, cranks, valves, the Skaal stones) is a switch, kept however small its outline and never
taken for flora (a Skaal stone's model is under meshes/f/): a row of the kind switch in
objects.json whose last field is {script, acts [{verb, id, ref}]}, what its script does to which object (ref the
nearest placed reference of that record within SWITCH_REACH units, else null), and a row of places.json "switches"
with its game name, record id, reference and place. The page draws them in their own layer with a tip like a door's;
the crossing check never counts one as in the way (it is worked, not walked into).
THE KINDS: what a placed object is comes from its record id and its model's file name together, by KIND_RULES in
their order (kind_rule), never from the model's folder alone: the game keeps its rocks (terrain_rock_*), Solstheim's
ice and snow, cairns, signposts, banners and furniture under meshes/f/ beside its plants. A tree or plant (the flora_
records and models, and the plants KIND_RULES names one by one) goes to flora.json; a rock, a ground piece (flat on
the land or the water, walked over), a bridge, a dock, a wall, a building and the rest to objects.json; an object no
rule names is of the kind other, never a plant.
THE COLLISION: whether an object stops the player is the game's own rule for its model (tools/collision_source.py
model_collision: the triangles under a root RootCollisionNode, else the drawn ones; none for a model the player walks
through, an NC string or an empty RootCollisionNode). A row whose model has no collision says so (its collision field
0) and is never in the way; a row whose collision triangles reach other than its drawn ones carries their outline,
which the crossing check uses. A rock's outline and top are those of its collision points more than a step above the
land under them (exposed_outline: a rock is mostly buried, and its buried part is ground); a rock with none above it
is left out, counted rock_buried. A ROCK STANDING IN THE WATER (the land under one of its points lower than the water
there, or no land: each exterior cell's own water height, CELL WHGT, else SEA_LEVEL) is read from its collision
TRIANGLES, not its points (sea_band): on a grid of SEA_STEP squares over it, a square is in the way where the rock
holds a place between the lowest a walker there reaches plus a step and the top of his box: a swimmer is taken to
float with the middle of his box at the water line (map_paths.SWIM_DEPTH: half his height under it, an estimate from
the engine's swim rule, which says when he swims, not how deep he floats), a walker in shallower water stands on the
land under it, and on dry land a square is in the way from a step over the land up, as for a rock on the land. A place
is held where a triangle passes between those heights anywhere in the square (faces_in_band: each face cut to the
square, so a rock thinner than a square is never lost) or inside the solid the triangles close (read along a vertical
line through the square's middle: each face entered from above counts by its facing). The water is each square's own
cell's (a rock across two cells of different water is read for each). The row's outline is the convex outline of
those squares (for the drawing and the first test), its last field the squares themselves (OBJECT_ROW band), which the
crossing check tests, each run with the water level it was read for, kept however small (a tip at the surface is in
the way); a rock none of whose squares is in the way is left out, counted rock_under_water. Every rock standing in the
water that shows above the land under it also has a row in seabed.json: its outline down to that land
(exposed_outline), drawn faintly, never checked.
A rock standing in the water whose triangles were not read (more than COLLISION_TRIANGLES) keeps the outline of its
points over the land, counted rock_sea_unclipped. A rock of a map made without the land (no LAND) is read as before.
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
CROSSINGS checks paths against the placed objects (map_paths.crossings) and prints every leg that runs into one or
crosses a lava pool, and, as information, the legs over lava rock ground (map_paths.lava_ground_legs).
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

from mwad.markers import is_hidden_marker  # noqa: E402  (OpenMW's isHiddenMarker: a DivineMarker has no model)

FORMAT = 'aw-game-map-1'
TOOL_VERSION = 9           # 2: the objects' rows carry the reference, the bottom and a stair's axis; 3: their title
#                            (the record's own name, or the interior a door on a building leads into) and a deck's
#                            walking surface read from its model; 4: the lava pools as rows of their own kind, with
#                            their visible part, and the lava rock textures; 5: the place index (place-index.json);
#                            6: the switches (rows of the kind switch, places.json "switches"); 7: the kinds from the
#                            record id and model name (KIND_RULES: the rocks under meshes/f/ are rocks, no longer
#                            flora), the kind ground, each row's collision (collision_shape), a rock's part above
#                            the land, the hidden markers (a DivineMarker) left out; 8: a deck's walking surface
#                            read from its collision triangles (collision_shape walk), the planks the player stands on
#                            in the game; 9: a rock standing in the water read from its collision triangles at the
#                            water line, its squares in its row (sea_band, OBJECT_ROW band), its part down to the land
#                            under the water in seabed.json; a collision outline carried when its shape differs
#                            from the drawn one, not its box alone (collision_field)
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
KINDS = ('building', 'wall', 'bridge', 'dock', 'rock', 'door', 'other', 'lava', 'switch', 'ground')
PLATFORM = re.compile(r'(?:^|[_/ ])plat(?:form)?(?:[_.\d ]|$)')   # a walk-on platform: a bridge's or a dock's deck
MIN_AREA = 64 * 64          # an object's outline smaller than this (square units) is left out (a crate, a lamp); a
#                             rock's, its part above the land (exposed_outline)
COLLISION_SLACK = 16        # a collision outline whose box differs from the drawn one's by more than this (units) on a
#                             side is carried in its row (collision_field)
COLLISION_POINTS = 4096     # at most this many of a rock model's collision points are kept (collision_points)
COLLISION_TRIANGLES = 65536  # at most this many of a rock model's collision triangles are kept (collision_triangles):
#                             a rock standing in the water is read from them (sea_band)
SEA_STEP = 16               # the squares (units a side) a rock standing in the water is read on (sea_band): a quarter
#                             of the width of the player's box (map_paths: 58.6 units)
SEA_SQUARES = 1 << 18       # at most this many squares a rock (a larger one is read on squares twice as wide)
SEA_JITTER = (0.0137, 0.0291)   # each square's line is read this share of a square off its middle, so it never runs
#                             exactly along a triangle's edge (two triangles would count the face there twice)
SWITCH_REACH = CELL         # what a switch acts on: its record's nearest placed reference at most this far (units)
# a deck's walking surface (walk_samples, walk_grid): its model's faces that can be stood on (within 60 degrees of
# level) with a walker's head room over them, sampled every WALK_STEP of the model's units, then put on a world grid
# of WALK_GRID squares, each holding the levels found in it (a level is the heights within a step of each other), the
# most sampled first, at most WALK_LEVELS of them
WALK_STEP = 8.0
WALK_UP = 0.5
WALK_GRID = 32
WALK_LEVELS = 4
# a building's title from its door (object_titles): an interior door at most DOOR_AT units off the outline names the
# building, the rock or the piece it is on; walls, bridges and docks are never named by a door
DOOR_AT = 64.0
NAMED_BY_DOOR = ('building', 'rock', 'other')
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
CODE = ('tools/game_map.py', 'tools/map_paths.py', 'tools/lava.py', 'tools/lava_map.py', 'tools/poi_checklist.py',
        'tools/world_mechanisms.py', 'tools/player_hull.py', 'tools/collision_source.py',
        'tools/collision_source_env.py',
        'tools/npc_geometry.py', 'tools/resample.py',
        'tools/prepare_scenery.py', 'tools/prepare_world_ui.py', 'src/mwad/esm.py', 'src/mwad/audit.py',
        'src/mwad/masters.py', 'src/mwad/archives.py', 'src/mwad/scene.py', 'src/mwad/paths.py',
        'src/mwad/markers.py', 'engine/aga/src/quakedef.h')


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


def walk_samples(v, faces, step=WALK_STEP):
    """A model's walking surface: [[x, y, z], ...] (float32, the model's own units), one row for each face that can be
    stood on (its normal within 60 degrees of straight up, WALK_UP) at each sample point of a STEP grid, where the next
    face above that point is more than a walker's height over it (map_paths.WALKER_HEIGHT) or there is none: the planks
    of a bridge, the top of its rails and posts (thin, they are outnumbered on the world grid: walk_grid), a ramp along
    its slope; a plank under a rail or a floor under a roof that is too low has no head room and is left out. V the
    points (N x 3), FACES (i0, i1, i2, ...) with the up side counter-clockwise; None when nothing can be stood on."""
    import map_paths
    f = np.array([fc[:3] for fc in faces], dtype=np.int64)
    if not len(f):
        return None
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    n = np.cross(b - a, c - a)
    size = np.linalg.norm(n, axis=1)
    keep = size > 1e-9
    a, b, c, up = a[keep], b[keep], c[keep], n[keep, 2] / size[keep] > WALK_UP
    x0, y0 = math.floor(float(v[:, 0].min()) / step) * step, math.floor(float(v[:, 1].min()) / step) * step
    nx = int(math.ceil((float(v[:, 0].max()) - x0) / step)) + 1
    where, height, upward = [], [], []
    for k in range(len(a)):
        p, q, r = a[k], b[k], c[k]
        d = (q[1] - r[1]) * (p[0] - r[0]) + (r[0] - q[0]) * (p[1] - r[1])
        if abs(d) < 1e-9:
            continue                                   # an upright face: no height of its own at a point
        i0 = math.ceil((min(p[0], q[0], r[0]) - x0) / step - 0.5)
        i1 = math.floor((max(p[0], q[0], r[0]) - x0) / step - 0.5)
        j0 = math.ceil((min(p[1], q[1], r[1]) - y0) / step - 0.5)
        j1 = math.floor((max(p[1], q[1], r[1]) - y0) / step - 0.5)
        if i1 < i0 or j1 < j0:
            continue
        ii, jj = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
        ii, jj = ii.ravel(), jj.ravel()
        px, py = x0 + (ii + 0.5) * step, y0 + (jj + 0.5) * step
        l1 = ((q[1] - r[1]) * (px - r[0]) + (r[0] - q[0]) * (py - r[1])) / d
        l2 = ((r[1] - p[1]) * (px - r[0]) + (p[0] - r[0]) * (py - r[1])) / d
        ok = (l1 >= -1e-6) & (l2 >= -1e-6) & (1 - l1 - l2 >= -1e-6)
        if ok.any():
            where.append(jj[ok] * nx + ii[ok])
            height.append(l1[ok] * p[2] + l2[ok] * q[2] + (1 - l1[ok] - l2[ok]) * r[2])
            upward.append(np.full(int(ok.sum()), bool(up[k])))
    if not where:
        return None
    where, height, upward = np.concatenate(where), np.concatenate(height), np.concatenate(upward)
    order = np.lexsort((height, where))
    where, height, upward = where[order], height[order], upward[order]
    out = []
    cuts = np.flatnonzero(np.diff(where)) + 1
    for w, z, u in zip(np.split(where, cuts), np.split(height, cuts), np.split(upward, cuts)):
        for k in np.flatnonzero(u):
            above = z[k + 1:]
            above = above[above > z[k] + 2]            # a face touching it from above (a rail standing on a plank)
            if not len(above) or above[0] > z[k] + map_paths.WALKER_HEIGHT:
                out.append((x0 + (w[0] % nx + 0.5) * step, y0 + (w[0] // nx + 0.5) * step, z[k]))
    return np.array(out, dtype=np.float32) if out else None


def model_outline(task):
    """Worker: (model, outline [[x, y], ...] in the model's own units, zmin, zmax, why, axis, walk, collision) of one
    model file, the convex outline of its drawn points (prepare_scenery.model_geometry, the scenery's root rule); AXIS
    the axis a stair is walked along (stair_axis) when the model's name says steps or stairs, else None; WALK its
    walking surface (walk_samples of its collision triangles, collision_shape; of the drawn ones when its collision is
    not read) when the task's fourth item asks for it (a deck's model), else None; COLLISION the
    game's collision rule for it (collision_shape), with its points when the task's fifth item asks for them (a rock's
    model)."""
    data_files, masters, model = task[:3]
    try:
        from mwad.scene import unpack_geometry
        from prepare_scenery import model_geometry, nif_reader
        assets = _assets(data_files, masters)
        if 'nif' not in _WORKER:
            _WORKER['nif'] = nif_reader()
        name = model.replace('\\', '/')
        raw = assets.read(name if name.lower().startswith('meshes/') else 'meshes/' + name)
        packet = model_geometry(raw, _WORKER['nif'])[0]
        verts, faces = unpack_geometry(packet)[:2]
        v = np.array(verts, dtype=np.float64)[:, :3]
        outline = hull(np.round(v[:, :2]).astype(np.int64).tolist())
        axis = stair_axis(v) if STAIR.search(name.rsplit('/', 1)[-1]) else None
        wanted = len(task) > 3 and bool(task[3])
        try:
            collision = collision_shape(raw, _WORKER['nif'], v, len(task) > 4 and bool(task[4]),
                                        faces=faces if wanted else None, drawn_faces=faces)
            walk = collision.pop('walk', None)
        except Exception as error:  # noqa: BLE001 (its outline still drawn and checked as before; counted)
            collision = {'source': 'unread', 'reason': '%s: %s' % (type(error).__name__, str(error)[:120]),
                         'outline': None, 'zmin': None, 'zmax': None, 'points': None}
            walk = walk_samples(v, faces) if wanted else None      # its collision not read: its drawn faces
        return model, outline, float(v[:, 2].min()), float(v[:, 2].max()), None, axis, walk, collision
    except Exception as error:  # noqa: BLE001 (listed per model)
        return model, None, 0.0, 0.0, '%s: %s' % (type(error).__name__, str(error)[:120]), None, None, None


def collision_shape(raw, N, drawn, points=False, faces=None, drawn_faces=None):
    """The game's collision rule for the model RAW whose drawn points are DRAWN (N x 3, its own units): the triangles
    under a root RootCollisionNode, else the drawn ones; none for an NC string or an empty RootCollisionNode
    (tools/collision_source.py model_collision, OpenMW's rule): {'source': 'rcn' | 'visual' | 'none', 'reason',
    'outline' (the collision triangles' convex outline when they are not the drawn ones, else None), 'zmin', 'zmax'
    (theirs; None for none), 'points' (with POINTS: their points, collision_points; else None), 'triangles' (with
    POINTS: the collision triangles themselves, collision_triangles, of the drawn faces DRAWN_FACES for 'visual'; else
    None)}. Collision triangles
    that make no outline count as none. With FACES (the drawn faces, a deck's model), also 'walk': the walking
    surface the player stands on in the game, walk_samples of the collision triangles (the drawn ones for 'visual'),
    None for none: a deck's height is its collision's top, never a drawn plank the collision does not hold."""
    import collision_source
    from mwad.scene import unpack_geometry
    source, result, reason = collision_source.model_collision(raw, N)
    out = {'source': source, 'reason': reason, 'outline': None, 'zmin': None, 'zmax': None, 'points': None,
           'triangles': None}
    if faces is not None:
        out['walk'] = None
    if source == 'none':
        return out
    got = None if result is None else unpack_geometry(result[0])
    v = drawn if got is None else np.array(got[0], dtype=np.float64)[:, :3]
    if result is not None:
        out['outline'] = hull(np.round(v[:, :2]).astype(np.int64).tolist())
        if len(out['outline']) < 3:
            return dict(out, source='none', outline=None, reason=reason + '; its collision triangles make no outline')
    out['zmin'], out['zmax'] = float(v[:, 2].min()), float(v[:, 2].max())
    if points:
        out['points'] = collision_points(v)
        out['triangles'] = collision_triangles(v, drawn_faces if got is None else got[1])
    if faces is not None:
        out['walk'] = walk_samples(v, faces if got is None else got[1])
    return out


def collision_triangles(v, faces):
    """A model's collision triangles in its own units, {'v': N x 3 float32, 'f': M x 3 int32} (FACES' first three
    indices into V), or None without faces or with more than COLLISION_TRIANGLES of them (sea_band reads them)."""
    if faces is None:
        return None
    f = np.array([fc[:3] for fc in faces], dtype=np.int64).reshape(-1, 3)
    if not len(f) or len(f) > COLLISION_TRIANGLES or f.min() < 0 or f.max() >= len(v):
        return None
    return {'v': np.asarray(v, dtype=np.float32)[:, :3], 'f': f.astype(np.int32)}


def collision_points(v):
    """The distinct points of V (N x 3) rounded to the unit, [[x, y, z], ...], at most COLLISION_POINTS of them (every
    k-th of a larger model's, in their order)."""
    p = np.unique(np.round(np.asarray(v, dtype=np.float64)[:, :3]), axis=0)
    if len(p) > COLLISION_POINTS:
        p = p[::int(math.ceil(len(p) / COLLISION_POINTS))]
    return p.astype(np.int64).tolist()


def lava_surface(task):
    """Worker: (model, points, why) of a lava pool's model file: the points of its upward lava faces in the model's
    own units (tools/lava.py pool_points: the faces whose texture says lava), [[x, y, z], ...], or None and why."""
    data_files, masters, model = task[:3]
    try:
        import lava
        from mwad.scene import unpack_geometry
        from prepare_scenery import model_geometry, nif_reader
        assets = _assets(data_files, masters)
        if 'nif' not in _WORKER:
            _WORKER['nif'] = nif_reader()
        name = model.replace('\\', '/')
        packet, materials = model_geometry(assets.read(name if name.lower().startswith('meshes/') else
                                                       'meshes/' + name), _WORKER['nif'])[:2]
        verts, faces = unpack_geometry(packet)[:2]
        points = lava.pool_points(verts, faces, materials)
        if not len(points):
            return model, None, 'no upward lava face'
        return model, np.round(np.asarray(points, dtype=np.float64), 2).tolist(), None
    except Exception as error:  # noqa: BLE001 (listed per model)
        return model, None, '%s: %s' % (type(error).__name__, str(error)[:120])


class LavaLand:
    """The land as tools/lava_map.py reads it ({(cell x, cell y): 65 x 65 heights [y][x]}, .get only) from a height
    function LAND(x, y) (LandHeights, or None: no land known, nothing buried): the cell's heights at its 128-unit
    points, between which both read the same bilinear height."""

    def __init__(self, land):
        self.land, self.cells = land, {}

    def get(self, key, default=None):
        if self.land is None:
            return default
        if key not in self.cells:
            cx, cy = key
            grid = [[self.land(cx * CELL + i * VERTEX, cy * CELL + j * VERTEX) for i in range(VERTS)]
                    for j in range(VERTS)]
            self.cells[key] = None if any(v is None for row in grid for v in row) else grid
        got = self.cells[key]
        return default if got is None else got


def lava_pool(ref, points, land):
    """(outline [[x, y], ...], surface z, visible [[x0, y0, x1, y1], ...]) of a lava pool placed by REF: the plan of
    its upward lava faces POINTS (lava_surface) as placed (tools/lava.py footprint), the lava's surface height, and
    the part of it the land does not bury (tools/lava_map.py visible_rects against LAND, a LavaLand)."""
    import lava
    import lava_map
    from prepare_scenery import reference_rotation
    outline, top = lava.footprint(points, reference_rotation(ref), ref.get('scale', 1.0), ref['position'])
    outline = [[math.floor(x + 0.5), math.floor(y + 0.5)] for x, y in outline]
    return outline, top, lava_map.visible_rects({'hull': outline, 'top': top}, land)


# --- the kinds (THE KINDS): a placed object's kind from its record id and its model's file name together ------------
# Each rule: (kind, pattern, what it names). A rule matches when its pattern is found in the record id or in the
# model's file name (without its folder and extension: meshes/f/ holds rocks, ice, signposts and furniture beside the
# plants, so the folder decides nothing); the first rule that matches gives the kind (a door record is a door before
# any of them); an object no rule names is 'other', never a plant. docs/TOOLKIT_MAP.md "The kinds" lists them.
KIND_RULES = (
    ('flora', r'(^|\s)flora_', 'trees, bushes, grass, kelp, ferns, reeds, mushrooms, logs and stumps: the game\'s '
                               'flora_ records and models (tools/world_flora.py flora_kind reads the same models)'),
    ('flora', r'^(kollop_|tramaroot_|contain_trama_shrub|contain_bm_hollowstump$|in_cave_plant|act_bm_tree_|furn_log_)',
     'the plants without the flora_ name, one by one: the pearl kollop shells, the trama roots and shrubs, the hollow '
     'stump, the cave plants placed outside, the Bloodmoon tree activators, the fallen logs (furn_log_)'),
    ('ground', r'icelayer|icechunk|_scum_|(^|_)rugs?(_|$)|^furn_mist|barnacle',
     'flat on the land or the water and walked over: Solstheim\'s ice sheets and floating ice, the Bitter Coast\'s '
     'pond scum, rugs, a mist plane, the barnacle patches on the coasts\' stones (ex_barnacles, at most 18 units '
     'high)'),
    ('other', r'banner|_ban_|(^|_)flag(_|\d|$)|roadmarker|(^|_)rope(_|$)|(^|_)(bench|table|stool|chair)(_|\d|$)',
     'banners and flags (the Ashlander camps\' ex_ banners, Vivec\'s ex_v_ban_ banners and a tavern\'s banner on a '
     'wall among them), the towns\' ex_ road markers, ropes, the benches, tables, stools and chairs set outside (a '
     'fort\'s ex_ bench and table among them): no building, no wall'),
    ('other', r'(^|_)steam(_|$)|smoke|particles|_mist|waterfall|blight|^sound_|editormarker|'
              r'^(divine|temple|prison|north)marker$',
     'the effects and the markers: steam (not a Dwemer steam stack), smoke, the Ghostfence\'s particles, waterfalls and '
     'their mist (Vivec\'s ex_vivec_waterfall), the blight cloud, the sound and editor markers (not the road markers, '
     'stones in the game); most have nothing drawn in the game, or no collision, and leave the map or the way'),
    ('bridge', r'(^|[_ ])plat(form)?([_\d ]|$)', 'the planks a bridge or a dock is made of (ex_common_plat_end, _cent)'),
    ('bridge', r'bridge', 'bridges, a natural stone arch among them'),
    ('dock', r'dock|pier', 'docks and piers'),
    ('wall', r'wall|railing|fence', 'walls, railings and fences'),
    ('rock', r'rock|boulder|cairn|menhir|rubble|iceberg|^terrain_ma_\d|^terrain_bm_(ice|snow)_\d|^(terrain_)?volcano$|'
             r'lava_?pot|lava_vent|snow_(pile|drift)|sno_mound',
     'rocks (terrain_rock_* under meshes/f/, terrain_ashland_rock, terrain_rock_ma, the coastal rocks), boulders, '
     'cairns, the rock spires of Azura\'s Coast and Sheogorad (ex_t_menhir), rubble, icebergs, Molag Amur\'s terrain '
     'pieces and lava vents, Solstheim\'s ice and snow mounds and drifts, the volcano\'s summit, the rims of the lava '
     'craters'),
    ('building', r'^(bm_)?ex_', 'the exterior pieces: houses, towers, ruins, tents, the Telvanni roots, a Bloodmoon cave '
                                'mouth'),
)
_KIND_RULES = tuple((kind, re.compile(pattern, re.I), what) for kind, pattern, what in KIND_RULES)


def model_name(model):
    """A model path's file name without its folder and extension, lower case: f\\Terrain_rock_WG_02.NIF ->
    terrain_rock_wg_02."""
    return model.replace('\\', '/').rsplit('/', 1)[-1].rsplit('.', 1)[0].lower()


def kind_rule(ident, obj):
    """(kind, rule) of the placed object of record IDENT ({type, model, ...}): 'door' for a door record, else the first
    of KIND_RULES whose pattern is in the record id or the model's name (rule its index), else ('other', None)."""
    if obj.get('type') == 'DOOR':
        return 'door', None
    names = (ident.lower(), model_name(obj.get('model') or ''))
    for n, (kind, pattern, _) in enumerate(_KIND_RULES):
        if any(pattern.search(s) for s in names):
            return kind, n
    return 'other', None


def kind_of(ident, obj):
    """The kind of a placed object of record IDENT (kind_rule)."""
    return kind_rule(ident, obj)[0]


def is_flora(obj, ident=''):
    """A tree or plant (kind_rule 'flora'), read from the record id IDENT and the model's name."""
    return kind_of(ident, obj) == 'flora'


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


def land_at(land, xs, ys):
    """The land's heights under the points XS, YS (arrays) from LAND (LandHeights or any land(x, y) -> height or None),
    NaN where it has none."""
    if hasattr(land, 'many'):
        return land.many(xs, ys)
    return np.array([np.nan if (h := land(float(x), float(y))) is None else h for x, y in zip(xs, ys)],
                    dtype=np.float64)


def exposed_outline(ref, points, land):
    """(outline [[x, y], ...], top z) of the part of a rock that stands above the land: its collision POINTS (its
    model's units, collision_points) placed by REF, those more than a step (map_paths.STEP_UNITS) above the land under
    them (LAND; where it has none, or without LAND, every point counts); None when fewer than three are (a rock under
    the land, or one that barely shows: its buried part is ground, walked over)."""
    import map_paths
    from prepare_scenery import reference_rotation
    p = np.asarray(points, dtype=np.float64) @ reference_rotation(ref).T * ref.get('scale', 1.0) + \
        np.array(ref['position'])
    if land is not None and len(p):
        ground = land_at(land, p[:, 0], p[:, 1])
        p = p[np.isnan(ground) | (p[:, 2] > ground + map_paths.STEP_UNITS)]
    if len(p) < 3:
        return None
    poly = hull(np.round(p[:, :2]).astype(np.int64).tolist())
    return (poly, float(p[:, 2].max())) if len(poly) >= 3 else None


class CellWater:
    """The water's level at a global point by the map's own rule (names.json, the page, route_checks MapGround): the
    exterior cell's own water height there (its CELL WHGT, world 'cells' 'water'), else SEA_LEVEL (a cell with no
    record, or none of its own: the sea, with or without LAND)."""

    def __init__(self, world):
        self.levels = {k: float(c.get('water', SEA_LEVEL)) for k, c in world['cells'].items()}

    def __call__(self, x, y):
        return self.levels.get((math.floor(x / CELL), math.floor(y / CELL)), SEA_LEVEL)

    def many(self, xs, ys):
        """The levels at the points XS, YS (arrays)."""
        xs, ys = np.asarray(xs, dtype=np.float64), np.asarray(ys, dtype=np.float64)
        out = np.full(xs.shape, SEA_LEVEL)
        cx, cy = np.floor(xs / CELL).astype(np.int64), np.floor(ys / CELL).astype(np.int64)
        for key in set(zip(cx.tolist(), cy.tolist())):
            level = self.levels.get(key, SEA_LEVEL)
            if level != SEA_LEVEL:
                out[(cx == key[0]) & (cy == key[1])] = level
        return out


def water_at(water, xs, ys):
    """The water's levels under the points XS, YS (arrays) from WATER (CellWater, a water(x, y) -> level function or a
    number), SEA_LEVEL where it gives none."""
    xs = np.asarray(xs, dtype=np.float64)
    if water is None:
        return np.full(xs.shape, SEA_LEVEL)
    if isinstance(water, (int, float)):
        return np.full(xs.shape, float(water))
    if hasattr(water, 'many'):
        return water.many(xs, ys)
    return np.array([SEA_LEVEL if (w := water(float(x), float(y))) is None else w for x, y in zip(xs, ys)],
                    dtype=np.float64)


def placed_points(ref, v):
    """The points V (N x 3, a model's own units) as REF places them: turned, scaled and moved."""
    from prepare_scenery import reference_rotation
    return np.asarray(v, dtype=np.float64)[:, :3] @ reference_rotation(ref).T * ref.get('scale', 1.0) + \
        np.array(ref['position'])


def stands_in_water(ref, points, land, water):
    """A rock placed by REF stands in the water: the land under one of its POINTS (its model's units) lies under the
    water's level there (WATER, water_at), or there is no land under it (LAND, land_at); never without LAND."""
    if land is None or points is None or not len(points):
        return False
    p = placed_points(ref, points)
    ground, level = land_at(land, p[:, 0], p[:, 1]), water_at(water, p[:, 0], p[:, 1])
    with np.errstate(invalid='ignore'):
        return bool(np.any(np.isnan(ground) | (ground < level)))


SEA_PAIRS = 1 << 20         # at most this many (triangle, square) pairs read at once by sea_band (its memory)
SEA_CLIP_PAIRS = 1 << 16    # at most this many (triangle, square) pairs clipped at once by faces_in_band (its memory)
SEA_EDGE = 1e-6             # a share of a square: a face this near a square's side or corner counts as touching it


def faces_in_band(t, x0, y0, step, nx, ny, low, high):
    """The squares of a grid (X0 Y0 its south-west corner, NX x NY squares of STEP units) where a face of the triangles T
    (T x 3 x 3, global units) passes between the square's LOW and HIGH (arrays of NX * NY): a boolean array of NX * NY.
    Each face, upright ones included, is cut to each square it covers on the ground (its corners, its edges where they
    cross the square's sides, and the square's corners inside it, a face's height there from its plane): the heights
    it reaches inside the square are those of the cut, so a face is never missed between two lines read through the
    squares (sea_band), however thin the rock, and never counted in a square it does not reach. A face that only touches
    a square's side or corner counts there (SEA_EDGE): the rule errs toward the way being blocked."""
    out = np.zeros(nx * ny, dtype=bool)
    if not len(t):
        return out
    zmin, zmax = t[:, :, 2].min(1), t[:, :, 2].max(1)
    finite = np.isfinite(high)
    near = (zmax >= float(low.min())) & (zmin <= (float(high[finite].max()) if finite.all() else np.inf))
    t, zmin, zmax = t[near], zmin[near], zmax[near]
    if not len(t):
        return out
    eps = SEA_EDGE * step
    i0 = np.clip(np.floor((t[:, :, 0].min(1) - eps - x0) / step).astype(np.int64), 0, nx - 1)
    i1 = np.clip(np.floor((t[:, :, 0].max(1) + eps - x0) / step).astype(np.int64), 0, nx - 1)
    j0 = np.clip(np.floor((t[:, :, 1].min(1) - eps - y0) / step).astype(np.int64), 0, ny - 1)
    j1 = np.clip(np.floor((t[:, :, 1].max(1) + eps - y0) / step).astype(np.int64), 0, ny - 1)
    w = i1 - i0 + 1
    count = w * (j1 - j0 + 1)
    total = np.cumsum(count)
    start = 0
    while start < len(count):
        stop = max(start + 1, int(np.searchsorted(total, (total[start - 1] if start else 0) + SEA_CLIP_PAIRS, 'right')))
        n = count[start:stop]
        k = np.repeat(np.arange(start, stop), n)
        off = np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
        si, sj = i0[k] + off % w[k], j0[k] + off // w[k]
        sq = sj * nx + si
        lo, hi = low[sq], high[sq]
        pick = (zmax[k] >= lo) & (zmin[k] <= hi) & ~out[sq]
        k, sq, si, sj, lo, hi = k[pick], sq[pick], si[pick], sj[pick], lo[pick], hi[pick]
        if len(k):
            P = t[k]                                                  # pairs x 3 corners x xyz
            sx0, sy0 = x0 + si * step - eps, y0 + sj * step - eps
            sx1, sy1 = sx0 + step + 2 * eps, sy0 + step + 2 * eps
            zs, oks = [], []                                           # the cut's corners: heights, and whether real
            for v in range(3):                                         # its corners inside the square
                px, py = P[:, v, 0], P[:, v, 1]
                zs.append(P[:, v, 2])
                oks.append((px >= sx0) & (px <= sx1) & (py >= sy0) & (py <= sy1))
            for v in range(3):                                         # its edges where they cross the square's sides
                A, B = P[:, v], P[:, (v + 1) % 3]
                dx, dy = B[:, 0] - A[:, 0], B[:, 1] - A[:, 1]
                for side, along, other, d_along, o_lo, o_hi in ((sx0, 0, 1, dx, sy0, sy1), (sx1, 0, 1, dx, sy0, sy1),
                                                                (sy0, 1, 0, dy, sx0, sx1), (sy1, 1, 0, dy, sx0, sx1)):
                    moves = d_along != 0
                    u = (side - A[:, along]) / np.where(moves, d_along, 1.0)
                    o = A[:, other] + u * (B[:, other] - A[:, other])
                    zs.append(A[:, 2] + u * (B[:, 2] - A[:, 2]))
                    oks.append(moves & (u >= 0) & (u <= 1) & (o >= o_lo) & (o <= o_hi))
            a, b, c = P[:, 0], P[:, 1], P[:, 2]                         # the square's corners inside a face that is not
            D = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])   # upright
            flat = np.abs(D) > 1e-9
            Ds = np.where(flat, D, 1.0)
            for qx, qy in ((sx0, sy0), (sx1, sy0), (sx1, sy1), (sx0, sy1)):
                l1 = ((b[:, 1] - c[:, 1]) * (qx - c[:, 0]) + (c[:, 0] - b[:, 0]) * (qy - c[:, 1])) / Ds
                l2 = ((c[:, 1] - a[:, 1]) * (qx - c[:, 0]) + (a[:, 0] - c[:, 0]) * (qy - c[:, 1])) / Ds
                l3 = 1.0 - l1 - l2
                zs.append(np.clip(l1 * a[:, 2] + l2 * b[:, 2] + l3 * c[:, 2], zmin[k], zmax[k]))
                oks.append(flat & (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9))
            zs, oks = np.stack(zs), np.stack(oks)
            got_lo, got_hi = np.where(oks, zs, np.inf).min(0), np.where(oks, zs, -np.inf).max(0)
            hit = (got_hi >= got_lo) & (got_hi >= lo) & (got_lo <= hi)
            out[sq[hit]] = True
        start = stop
    return out


def sea_band(ref, triangles, land, water, step=SEA_STEP):
    """Where a rock placed by REF stands in the way at the water line, from its collision TRIANGLES (collision_triangles,
    its model's units), on a world grid of STEP squares over it (twice as wide while it would have more than
    SEA_SQUARES): {'band': the row's band field [x0, y0, step, nx, ny, j, i, n, water, ...] (OBJECT_ROW; x0 y0 the
    grid's south-west corner, a multiple of the step; each run a row J of squares, its first square I and N squares
    east, all under one water level WATER, the level of the exterior cell they are in: a run ends where the cell does),
    'poly': the convex outline of those squares, 'top': the rock's highest point, 'squares': how many}, or None when no
    square is in the way.
    A square is in the way where the rock holds a place in it from its LOW to its HIGH: on dry land (the land there,
    LAND, not under the water, WATER, water_at) from a step over the land up (map_paths.STEP_UNITS, no top: a rock on
    the land's rule); in the water, from a step over the lowest a walker there reaches, the land where it is shallower
    than a swimmer reaches under the surface, else the water's level less map_paths.SWIM_DEPTH (no land: the same), up
    to that plus his height (map_paths.WALKER_HEIGHT): a swimmer at the surface passes over what lies deeper and under
    what overhangs higher. A place is held where a face passes between LOW and HIGH anywhere in the square
    (faces_in_band: a face cut to the square, so a rock thinner than a square is never lost between two lines), and
    inside the solid the faces close, read on the vertical line through the square (SEA_JITTER off its middle): going
    down the line, each face entered counts one by its facing (up +1, down -1) and the line is inside where the count
    is not 0, so a rock that is open under the land is solid down from its top, and a gap between two parts, an inlet
    or a hole stays open where no face reaches and the line finds no inside."""
    import map_paths
    t = placed_points(ref, triangles['v'])[np.asarray(triangles['f'], dtype=np.int64)]
    if not len(t):
        return None
    x_lo, x_hi = float(t[:, :, 0].min()), float(t[:, :, 0].max())
    y_lo, y_hi = float(t[:, :, 1].min()), float(t[:, :, 1].max())
    while True:
        # the grid reaches a square past a face that touches its side (SEA_EDGE), on every side alike: a face on the
        # line at the rock's lowest x or y holds the square beyond it too, as one on its highest does and one inside
        # the grid does (faces_in_band)
        edge = SEA_EDGE * step
        x0, y0 = math.floor((x_lo - edge) / step) * step, math.floor((y_lo - edge) / step) * step
        nx, ny = int((x_hi + edge - x0) // step) + 1, int((y_hi + edge - y0) // step) + 1
        if nx * ny <= SEA_SQUARES:
            break
        step *= 2
    jx, jy = SEA_JITTER
    ii, jj = np.meshgrid(np.arange(nx), np.arange(ny))
    lx, ly = x0 + (ii.ravel() + 0.5 + jx) * step, y0 + (jj.ravel() + 0.5 + jy) * step
    ground, level = land_at(land, lx, ly), water_at(water, lx, ly)
    with np.errstate(invalid='ignore'):
        dry = ~np.isnan(ground) & (ground >= level)
        floor = np.where(dry, ground, np.where(np.isnan(ground), level - map_paths.SWIM_DEPTH,
                                               np.maximum(ground, level - map_paths.SWIM_DEPTH)))
    low = floor + map_paths.STEP_UNITS
    high = np.where(dry, np.inf, floor + map_paths.WALKER_HEIGHT)
    occupied = faces_in_band(t, x0, y0, step, nx, ny, low, high)
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])   # its facing: up > 0
    keep = np.abs(d) > 1e-9                         # an upright face bounds no inside on a vertical line
    a, b, c, d = a[keep], b[keep], c[keep], d[keep]
    xs, ys = np.stack([a[:, 0], b[:, 0], c[:, 0]]), np.stack([a[:, 1], b[:, 1], c[:, 1]])
    i0 = np.maximum(np.ceil((xs.min(0) - x0) / step - 0.5 - jx).astype(np.int64), 0)
    i1 = np.minimum(np.floor((xs.max(0) - x0) / step - 0.5 - jx).astype(np.int64), nx - 1)
    j0 = np.maximum(np.ceil((ys.min(0) - y0) / step - 0.5 - jy).astype(np.int64), 0)
    j1 = np.minimum(np.floor((ys.max(0) - y0) / step - 0.5 - jy).astype(np.int64), ny - 1)
    w = np.maximum(i1 - i0 + 1, 0)
    count = w * np.maximum(j1 - j0 + 1, 0)
    total = np.cumsum(count)
    got_s, got_z, got_f = [], [], []
    start = 0
    while start < len(count):
        stop = max(start + 1, int(np.searchsorted(total, (total[start - 1] if start else 0) + SEA_PAIRS, 'right')))
        n = count[start:stop]
        if n.sum():
            k = np.repeat(np.arange(start, stop), n)
            off = np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
            si, sj = i0[k] + off % w[k], j0[k] + off // w[k]
            px, py = x0 + (si + 0.5 + jx) * step, y0 + (sj + 0.5 + jy) * step
            A, B, C, D = a[k], b[k], c[k], d[k]
            l1 = ((B[:, 1] - C[:, 1]) * (px - C[:, 0]) + (C[:, 0] - B[:, 0]) * (py - C[:, 1])) / D
            l2 = ((C[:, 1] - A[:, 1]) * (px - C[:, 0]) + (A[:, 0] - C[:, 0]) * (py - C[:, 1])) / D
            l3 = 1.0 - l1 - l2
            on = (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
            got_s.append((sj * nx + si)[on])
            got_z.append((l1 * A[:, 2] + l2 * B[:, 2] + l3 * C[:, 2])[on])
            got_f.append(np.sign(D)[on])
        start = stop
    if got_s:                                       # no line met a face (a rock thinner than a square): its faces alone
        s, z, f = np.concatenate(got_s), np.concatenate(got_z), np.concatenate(got_f)
    else:
        s, z, f = np.zeros(0, dtype=np.int64), np.zeros(0), np.zeros(0)
    if len(s):
        order = np.lexsort((-z, s))                 # each square's faces, the highest first
        s, z, f = s[order], z[order], f[order]
        first = np.ones(len(s), dtype=bool)
        first[1:] = s[1:] != s[:-1]
        last = np.ones(len(s), dtype=bool)
        last[:-1] = s[1:] != s[:-1]
        count_after = np.cumsum(f)
        inside = count_after - (count_after - f)[first][np.cumsum(first) - 1]   # the count just under each face
        under = np.full(len(s), -np.inf)
        under[:-1] = z[1:]
        under[last] = -np.inf                       # the next face down the line, none under the lowest
        lo, hi = low[s], high[s]
        held = ((z >= lo) & (z <= hi)) | ((inside != 0) & (z >= lo) & (under <= hi))
        occupied[s[held]] = True
    if not occupied.any():
        return None
    top = float(t[:, :, 2].max())                   # the rock's own top: a thin tip between two lines kept
    level = np.round(level, 2).reshape(ny, nx)
    runs, corners = [], []
    for j, row in enumerate(occupied.reshape(ny, nx)):
        if not row.any():
            continue
        lv = level[j]
        cut = np.ones(nx, dtype=bool)               # a run starts at a held square after a free one or another water
        cut[1:] = ~row[:-1] | (lv[1:] != lv[:-1])
        starts = np.flatnonzero(row & cut).tolist()
        for e0 in starts:
            e1 = e0 + 1
            while e1 < nx and row[e1] and not cut[e1]:
                e1 += 1
            runs += [j, e0, e1 - e0, float(lv[e0])]
            corners += [[x0 + e0 * step, y0 + j * step], [x0 + e1 * step, y0 + j * step],
                        [x0 + e1 * step, y0 + (j + 1) * step], [x0 + e0 * step, y0 + (j + 1) * step]]
    return {'band': [int(x0), int(y0), int(step), nx, ny] + runs, 'poly': hull(corners), 'top': top,
            'squares': int(occupied.sum())}


def collision_field(ref, collision, flat_box, drawn=None):
    """The row's collision field (OBJECT_ROW) of an object placed by REF whose model's collision rule is COLLISION
    (collision_shape, or None: not read, as for a map's older outlines) and whose drawn outline's box is FLAT_BOX: 0
    when its model has no collision (never in the way); its collision outline as placed, [x0, y0, x1, y1, ...], when
    that box differs from the drawn one's by more than COLLISION_SLACK on a side, or, with DRAWN (the drawn outline as
    placed, [[x, y], ...]), when a corner of either outline lies more than COLLISION_SLACK outside the other (a
    diamond inside a square of the same box); else None (the drawn outline is its collision; its collision 'unread':
    None, its outline checked as drawn)."""
    if not collision or collision['source'] == 'unread':
        return None
    if collision['source'] == 'none':
        return 0
    if not collision.get('outline'):
        return None
    poly = placed(ref, collision['outline'], collision['zmin'], collision['zmax'])[0]
    box = [min(p[0] for p in poly), min(p[1] for p in poly), max(p[0] for p in poly), max(p[1] for p in poly)]
    if all(abs(a - b) <= COLLISION_SLACK for a, b in zip(box, flat_box)) and (
            drawn is None or len(drawn) < 3 or len(poly) < 3 or not _apart(poly, drawn)):
        return None
    return [v for p in poly for v in p]


def _apart(a, b):
    """Two convex outlines A and B differ: a corner of either lies more than COLLISION_SLACK outside the other."""
    import map_paths
    return any(map_paths.point_poly_distance(p, b) > COLLISION_SLACK for p in a) or \
        any(map_paths.point_poly_distance(p, a) > COLLISION_SLACK for p in b)


def walk_grid(ref, samples):
    """A deck's walking surface as placed by REF, on the world grid: [x0, y0, WALK_GRID, nx, ny, square, ...] with
    x0 y0 the grid's south-west corner (global units, a multiple of WALK_GRID) and nx x ny squares, west to east and
    then south to north; a square is null (nothing to stand on there), a height, or a list of heights, the most
    sampled level first (walk_samples' points turned, scaled and moved as the reference places them, the heights of
    each square joined into levels within a step of each other, map_paths.STEP_UNITS). None without SAMPLES."""
    if samples is None or not len(samples):
        return None
    import map_paths
    from prepare_scenery import reference_rotation
    w = samples.astype(np.float64) @ reference_rotation(ref).T * ref.get('scale', 1.0) + np.array(ref['position'])
    gx, gy = np.floor(w[:, 0] / WALK_GRID).astype(np.int64), np.floor(w[:, 1] / WALK_GRID).astype(np.int64)
    i0, j0 = int(gx.min()), int(gy.min())
    nx, ny = int(gx.max()) - i0 + 1, int(gy.max()) - j0 + 1
    square = (gy - j0) * nx + (gx - i0)
    order = np.lexsort((w[:, 2], square))
    square, z = square[order], w[order, 2]
    cells = [None] * (nx * ny)
    cuts = np.flatnonzero(np.diff(square)) + 1
    for s, h in zip(np.split(square, cuts), np.split(z, cuts)):
        levels = [part for part in np.split(h, np.flatnonzero(np.diff(h) > map_paths.STEP_UNITS) + 1)]
        levels.sort(key=lambda part: (-len(part), float(part[0])))
        kept = [int(round(float(np.median(part)))) for part in levels[:WALK_LEVELS]]
        cells[int(s[0])] = kept[0] if len(kept) == 1 else kept
    return [i0 * WALK_GRID, j0 * WALK_GRID, WALK_GRID, nx, ny] + cells


def destination_name(world, ref):
    """Where a door (REF, with its DODT) leads, named as the game names a cell (OpenMW Door::getDestination,
    World::getCellName): its DNAM (an interior's name), else the destination exterior cell's name, else its region's
    name, else the game's sDefaultCellname."""
    if ref.get('door_to'):
        return ref['door_to']
    wild = world.get('settings', {}).get('sDefaultCellname') or 'Wilderness'
    x, y = ref['door_dest'][0], ref['door_dest'][1]
    c = world['cells'].get((math.floor(x / CELL), math.floor(y / CELL)))
    if c is None:
        return wild
    return c['name'] or world.get('regions', {}).get(c['region']) or wild


def record_title(world, ref, obj):
    """The title a placed object's record gives it: {'name': its game name (FNAM), 'from': 'record'} and, for a door
    that leads somewhere, 'to' the place (destination_name), as the game's own tip shows a door (its name, "to", the
    place: OpenMW Door::getToolTipInfo); None for a record without a name that leads nowhere (a static: object_titles
    may name it by its door)."""
    title = {'name': obj['name'], 'from': 'record'} if obj.get('name', '').strip() else {}
    if obj['type'] == 'DOOR' and 'door_dest' in ref:
        title['to'] = destination_name(world, ref)
    return title or None


def object_titles(world, rows):
    """Each row of ROWS (object_layers) of a kind in NAMED_BY_DOOR whose record has no name of its own (a static) is
    titled by the interior a door on it leads into: the interior doors (a DNAM) placed inside its outline, or else at
    most DOOR_AT units off it; the interior most of those doors lead into names it (on a tie, the one whose door is
    inside the outline and nearest its middle), and the other interiors they lead into are counted ({'name', 'from':
    'door', 'more': N}). Nothing else is named: no name is made up."""
    import map_paths
    doors = {}
    for (cx, cy), c in world['cells'].items():
        for ref in c['refs']:
            obj = world['objects'].get(ref['id'].casefold())
            if obj and obj['type'] == 'DOOR' and ref.get('door_to') and 'door_dest' in ref:
                x, y = ref['position'][0], ref['position'][1]
                doors.setdefault((math.floor(x / 1024), math.floor(y / 1024)), []).append((x, y, ref['door_to']))
    named = 0
    for row in rows:
        if row[0] not in NAMED_BY_DOOR or (len(row) > 9 and row[9] and row[9].get('name')):
            continue
        flat = row[5]
        poly = [[flat[i], flat[i + 1]] for i in range(0, len(flat) - 1, 2)]
        xs, ys = flat[0::2], flat[1::2]
        mid = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        found = []
        for gx in range(math.floor((min(xs) - DOOR_AT) / 1024), math.floor((max(xs) + DOOR_AT) / 1024) + 1):
            for gy in range(math.floor((min(ys) - DOOR_AT) / 1024), math.floor((max(ys) + DOOR_AT) / 1024) + 1):
                for x, y, name in doors.get((gx, gy), ()):
                    off = map_paths.point_poly_distance((x, y), poly)
                    if off <= DOOR_AT:
                        found.append((off > 0, math.hypot(x - mid[0], y - mid[1]), name))
        if not found:
            continue
        doors_to, names = {}, []
        for got in sorted(found):
            doors_to.setdefault(got[2], []).append(got)
        # the interior most of its doors lead into (a Vivec canton's waistworks), then the door inside its outline
        # and nearest its middle
        names = sorted(doors_to, key=lambda name: (-len(doors_to[name]), doors_to[name][0]))
        title = {'name': names[0], 'from': 'door'}
        if len(names) > 1:
            title['more'] = len(names) - 1
        while len(row) < 10:
            row.append(None)
        row[9] = dict(row[9] or {}, **title)
        named += 1
    return named


OBJECT_ROW = ('kind, id, cell x, cell y, top z, outline x0 y0 x1 y1 ... (global units), reference number, bottom z, '
              'stair axis [x, y] or null (the way a stair is walked: tools/map_paths.py crossings), title {name, from '
              '"record" (its game name) or "door" (the interior a door on it leads into), more (other interiors), to '
              '(where a door leads)} or null, walking surface [x0, y0, step, nx, ny, square, ...] or null (a deck\'s, '
              'a stair\'s or a Vivec canton\'s, read from its model: game_map.py walk_grid), the land under each square '
              'or null (steps and stairs: land_grid), lava {dps, visible [[x0, y0, x1, y1], ...]} or null (a lava '
              'pool, the kind lava: its damage a second and the part of it the land does not bury), for a switch (the '
              'kind switch) {script, acts [{verb, id, ref}]} (what its script does to which object: switch_acts), '
              'collision: 0 (its model has no collision in the game: never in the way), its collision outline x0 y0 '
              'x1 y1 ... (where that is not its drawn one) or null (its outline is its collision: collision_field), '
              'band [x0, y0, step, nx, ny, j, i, n, water, ...] or null (a rock standing in the water: the squares '
              'where it is in the way at the water line, each run a row j, its first square i, n squares, and the '
              'water level of the cell it lies in: sea_band); a row ends early when its last fields are null')


def switch_targets(world):
    """{folded record id: [(x, y, z, reference number), ...]} of the placed exterior references of every record a
    switch acts on (world 'switches', tools/world_mechanisms.py switches)."""
    wanted = {t for m in (world.get('switches') or {}).values() for _, t in m['acts']}
    out = {}
    for c in world['cells'].values():
        for ref in c['refs']:
            ident = ref.get('id', '').casefold()
            if ident in wanted and 'position' in ref:
                out.setdefault(ident, []).append((*ref['position'], ref.get('number', 0)))
    return out


def switch_acts(mechanism, ref, targets):
    """What the placed switch REF (a reference of MECHANISM, world_mechanisms.switches) acts on: [{'verb', 'id', 'ref'}]
    in its script's order, 'ref' the nearest placed exterior reference of that record at most SWITCH_REACH units from
    the switch (TARGETS, switch_targets), else None (placed in an interior, made by a script, or far off)."""
    here = ref['position']
    out = []
    for verb, ident in mechanism['acts']:
        near = min(((math.dist(here, p[:3]), p[3]) for p in targets.get(ident, ())), default=None)
        out.append({'verb': verb, 'id': ident, 'ref': near[1] if near and near[0] <= SWITCH_REACH else None})
    return out


def land_grid(walk, land):
    """The land's height (LAND(x, y), LandHeights; None where none) at the middle of each square of a walking surface
    WALK (walk_grid), rounded, in the same order: where a walker steps onto stairs from (map_paths.stair_walked)."""
    x0, y0, step, nx, ny = walk[:5]
    out = []
    for j in range(ny):
        for i in range(nx):
            h = land(x0 + (i + 0.5) * step, y0 + (j + 0.5) * step)
            out.append(None if h is None else int(round(h)))
    return out if any(v is not None for v in out) else None


def object_layers(world, outlines, land=None, pools=None, seabed=None):
    """(objects, flora, counts): every exterior reference whose record has a model with an outline, as
    [kind, id, cx, cy, top z, [x0, y0, x1, y1, ...], reference, bottom z, axis, title, walk, ground, lava] rows
    (OBJECT_ROW, without the last fields that are null); the flora in its own list. TITLE is the record's
    (record_title), else the interior a door on it leads into (object_titles); WALK the walking surface (walk_grid) of
    a deck, a stair or a building walked on outside (map_paths.walked_on: a Vivec canton) when its model's samples are
    there; GROUND, for steps and stairs, the land under each of its squares (land_grid, with LAND the map's
    LandHeights; map_paths.land_under). A reference of a molten object (world 'molten', tools/lava.py
    molten_objects) whose model's lava faces are in POOLS ({model: points}, lava_surface) is a lava pool: a row of the
    kind lava, its outline and top the lava's (lava_pool), LAVA {dps, visible}. A reference of a switch (world
    'switches', tools/world_mechanisms.py switches: an activator the player works whose script acts on another
    object) is a row of the kind switch however small, its last field {script, acts} (switch_acts). The kind is
    kind_rule's (KIND_RULES: the record id and the model's name), a tree or plant goes to the flora; a rock whose
    model's collision points are known is drawn as its part above LAND (exposed_outline; none above it: left out,
    counted rock_buried); one standing in the water (stands_in_water: the land under it lower than the cell's water,
    CellWater, or none) whose collision triangles are known, as its part at the water line (sea_band: its squares the
    row's last field BAND; none in the way: left out, counted rock_under_water; kept however small), and its part above
    the land under the water appended to SEABED (a list, when given: rows of the kind seabed, as OBJECT_ROW's first
    eight fields); every other row carries its collision field (collision_field: 0 for a model with no
    collision). OUTLINES: {model: (outline, zmin, zmax[, axis[, walk samples[, collision]]])}, collision as
    collision_shape gives it."""
    import map_paths
    objects, flora, counts = [], [], {'small': 0, 'no_outline': 0}
    water = CellWater(world)
    molten, lava_land = world.get('molten') or {}, LavaLand(land)
    switches = world.get('switches') or {}
    targets = switch_targets(world) if switches else {}
    for (cx, cy), cell in sorted(world['cells'].items()):
        for ref in cell['refs']:
            obj = world['objects'].get(ref['id'].casefold())
            if obj is None or not obj['model']:
                continue
            if is_hidden_marker(ref['id']):     # no model in the game (a DivineMarker): never drawn, never in the way
                counts['hidden_marker'] = counts.get('hidden_marker', 0) + 1
                continue
            got = outlines.get(obj['model'])
            if not got or not got[0]:
                counts['no_outline'] += 1
                continue
            poly, top, bottom, axis = placed(ref, *got[:4])
            flat = [v for p in poly for v in p]
            title = record_title(world, ref, obj)
            collision = got[5] if len(got) > 5 else None
            mechanism = switches.get(ref['id'].casefold()) if obj['type'] == 'ACTI' else None
            kind = kind_of(ref['id'], obj)
            if mechanism is not None:       # before the flora: a switch is a switch whatever its name
                objects.append(['switch', ref['id'], cx, cy, round(top), flat, ref.get('number', 0), round(bottom),
                                None, title, None, None,
                                {'script': mechanism['script'], 'acts': switch_acts(mechanism, ref, targets)}])
                counts['switch'] = counts.get('switch', 0) + 1
                # one the map drew before: as an object of another kind in the way, or among the flora
                counts['switch_big'] = counts.get('switch_big', 0) + (area(poly) >= MIN_AREA and kind != 'flora')
                counts['switch_flora'] = counts.get('switch_flora', 0) + (kind == 'flora')
                continue
            if kind == 'flora':
                flora.append(_trimmed(['flora', ref['id'], cx, cy, round(top), flat, ref.get('number', 0),
                                       round(bottom), None, title]))
                continue
            band = None
            if kind == 'rock' and collision and collision.get('points'):
                # a rock: its part above the land (exposed_outline), its drawn outline kept for none; one standing in
                # the water: its part at the water line (sea_band), its part above the land under the water drawn in
                # the seabed layer only
                shown = exposed_outline(ref, collision['points'], land)
                if stands_in_water(ref, collision['points'], land, water):
                    if shown is not None and seabed is not None:
                        seabed.append(['seabed', ref['id'], cx, cy, round(shown[1]),
                                       [v for p in shown[0] for v in p], ref.get('number', 0), round(bottom)])
                    if collision.get('triangles') is None:     # not read: its part above the land, as before
                        counts['rock_sea_unclipped'] = counts.get('rock_sea_unclipped', 0) + 1
                    else:
                        cut = sea_band(ref, collision['triangles'], land, water)
                        if cut is None:
                            counts['rock_under_water'] = counts.get('rock_under_water', 0) + 1
                            continue
                        counts['rock_sea'] = counts.get('rock_sea', 0) + 1
                        shown, band = (cut['poly'], cut['top']), cut['band']
                if shown is None:
                    counts['rock_buried'] = counts.get('rock_buried', 0) + 1
                    continue
                poly, top = shown
                flat = [v for p in poly for v in p]
            contract = molten.get(ref['id'].casefold())
            if contract is not None:
                points = (pools or {}).get(obj['model'])
                if points is None:          # its lava faces not read: an object like any other, counted
                    counts['lava_unread'] = counts.get('lava_unread', 0) + 1
                else:
                    outline, surface, visible = lava_pool(ref, points, lava_land)
                    objects.append(['lava', ref['id'], cx, cy, round(surface),
                                    [v for p in outline for v in p], ref.get('number', 0), round(bottom), None, title,
                                    None, None, {'dps': contract['dps'], 'visible': visible}])
                    counts['lava'] = counts.get('lava', 0) + 1
                    counts['lava_buried'] = counts.get('lava_buried', 0) + (not visible)
                    continue
            if kind != 'door' and band is None and area(poly) < MIN_AREA:
                # (a rock standing in the water is kept however little of it is in the way: a tip at the surface)
                counts['rock_small' if kind == 'rock' else 'small'] = \
                    counts.get('rock_small' if kind == 'rock' else 'small', 0) + 1
                continue
            walk = walk_grid(ref, got[4]) if len(got) > 4 and map_paths.walked_on(kind, ref['id']) else None
            stair = walk is not None and land is not None and map_paths.land_under(kind, ref['id'])
            hit = None if kind == 'rock' and collision and collision.get('points') else \
                collision_field(ref, collision, [min(p[0] for p in poly), min(p[1] for p in poly),
                                                 max(p[0] for p in poly), max(p[1] for p in poly)], poly)
            objects.append(_trimmed([kind, ref['id'], cx, cy, round(top), flat, ref.get('number', 0), round(bottom),
                                     axis, title, walk, land_grid(walk, land) if stair else None, None, hit, band]))
            counts[kind] = counts.get(kind, 0) + 1
            counts['walked_on'] = counts.get('walked_on', 0) + (walk is not None)
            # walked on, in the way, and no walking surface read: a point on it is unmeasured (map_paths.unmeasured_at)
            counts['walk_unread'] = counts.get('walk_unread', 0) + (
                walk is None and hit != 0 and map_paths.walked_on(kind, ref['id']))
            counts['no_collision'] = counts.get('no_collision', 0) + (hit == 0)
            counts['collision_outline'] = counts.get('collision_outline', 0) + isinstance(hit, list)
            counts['collision_unread'] = counts.get('collision_unread', 0) + bool(
                collision and collision['source'] == 'unread')
    counts['named_by_door'] = object_titles(world, objects)
    counts['named'] = sum(1 for r in objects if len(r) > 9 and r[9] and r[9].get('name'))
    counts['flora'] = len(flora)
    if seabed is not None:
        counts['seabed'] = len(seabed)
    return objects, flora, counts


def _trimmed(row):
    """ROW without its trailing null fields past the ninth (an older reader takes the first nine as they were)."""
    while len(row) > 9 and row[-1] is None:
        row.pop()
    return row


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
               else the destination exterior cell's name, else its region's name, else the game's sDefaultCellname;
      switches not a marker of the game's: every placed switch (world 'switches', tools/world_mechanisms.py switches),
               named by its record (FNAM), with its record id, reference, script and what it acts on (switch_acts),
               for the page's Switches layer and the route tools."""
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

    doors = []
    for (cx, cy), c in sorted(cells.items()):
        for ref in c['refs']:
            obj = world['objects'].get(ref['id'].casefold())
            if not obj or obj['type'] != 'DOOR' or 'door_dest' not in ref:
                continue
            name = destination_name(world, ref)
            x, y, z = ref['position']
            doors.append({'name': name, 'x': round(x, 1), 'y': round(y, 1), 'z': round(z, 1), 'cell': [cx, cy],
                          'id': ref['id'], 'reference': ref['number'], 'interior': bool(ref.get('door_to'))})
    switches, found = world.get('switches') or {}, []
    targets = switch_targets(world) if switches else {}
    for (cx, cy), c in sorted(cells.items()):
        for ref in c['refs']:
            mechanism = switches.get(ref['id'].casefold())
            obj = world['objects'].get(ref['id'].casefold())
            if mechanism is None or not obj or obj['type'] != 'ACTI' or 'position' not in ref:
                continue
            x, y, z = ref['position']
            found.append({'name': mechanism['name'] or obj.get('name', ''), 'x': round(x, 1), 'y': round(y, 1),
                          'z': round(z, 1), 'cell': [cx, cy], 'id': ref['id'], 'reference': ref['number'],
                          'script': mechanism['script'], 'acts': switch_acts(mechanism, ref, targets)})
    return {'format': 'aw-game-map-places-1', 'default_cell_name': wild, 'regions': region_rows,
            'places': place_rows, 'doors': doors, 'switches': found,
            'rules': {'regions': 'REGN FNAM at the middle of the exterior cells whose CELL RGNN names it',
                      'places': 'named exterior cells (CELL NAME), one marker per name before the first comma at the '
                                'average of their cell middles (OpenMW MapWindow::addVisitedLocation)',
                      'doors': 'placed doors with a destination (DODT), named DNAM, else the destination exterior '
                               'cell\'s name, else its region, else sDefaultCellname (OpenMW Door::getDestination)',
                      'switches': 'placed activators the player works whose script moves, turns, enables, disables, '
                                  'locks, unlocks or activates another object (tools/world_mechanisms.py switches), '
                                  'named by their record (FNAM); acts: each call\'s verb, the record it names and its '
                                  'nearest placed reference within %d units, else null' % SWITCH_REACH}}


PLACE_ROW = ('name, kind (region, place, or an interior\'s kind by tools/poi_checklist.py: house, tomb, cave ...), '
             'region, cell x, cell y, x, y, z (a region\'s or a place\'s middle, z the land there; an interior\'s first '
             'door from outside, or that of the interior it is reached through; null where none is known), interior '
             '(true or false), through (the interior it is reached through, or null)')


def place_index(poi, places, land=None):
    """The rows of the place index (PLACE_ROW), sorted by name: every region and named place of the place markers
    (PLACES, place_markers) and every place of the checklist POI (tools/poi_checklist.py build: the named exterior
    cells and the interiors), each name and kind once; LAND(x, y) the land's height (LandHeights) or None."""
    rows, seen = [], {}

    def height(x, y):
        z = land(x, y) if land is not None else None
        return None if z is None else round(float(z), 1)

    def add(name, kind, region, x, y, z, interior, through):
        if not name:
            return
        had = seen.get((name.lower(), kind))
        if had is not None:
            had[2] = had[2] or region or ''              # a marker's place takes the checklist's region
            return
        cell = [math.floor(x / CELL), math.floor(y / CELL)] if x is not None else [None, None]
        rows.append([name, kind, region or '', cell[0], cell[1], None if x is None else round(x, 1),
                     None if y is None else round(y, 1), z, bool(interior), through])
        seen[(name.lower(), kind)] = rows[-1]
    for r in places.get('regions', []):
        add(r['name'], 'region', r['name'], r['x'], r['y'], height(r['x'], r['y']), False, None)
    for p in places.get('places', []):
        add(p['name'], 'place', '', p['x'], p['y'], height(p['x'], p['y']), False, None)
    by_name = {}
    for p in poi:
        by_name[p['name']] = p
    for p in poi:
        if p['kind'] == 'exterior place':
            grids = p.get('grids') or []
            if not grids:
                continue
            x = sum((g[0] + 0.5) * CELL for g in grids) / len(grids)
            y = sum((g[1] + 0.5) * CELL for g in grids) / len(grids)
            add(p['name'], 'place', p.get('region'), x, y, height(x, y), False, None)
            continue
        door = (p.get('entrances') or [None])[0]
        through = p.get('reached_through')
        if door is None and through:
            door = ((by_name.get(through) or {}).get('entrances') or [None])[0]
        if door is None:
            add(p['name'], p['kind'], p.get('region'), None, None, None, True, through)
        else:
            x, y, z = door['position']
            add(p['name'], p['kind'], p.get('region'), float(x), float(y), round(float(z), 1), True, through)
    rows.sort(key=lambda r: (r[0].lower(), r[0], r[1]))
    return rows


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

    def many(self, xs, ys):
        """The heights at the points XS, YS (arrays) as __call__ reads them, NaN where the map has no land."""
        xs, ys = np.asarray(xs, dtype=np.float64), np.asarray(ys, dtype=np.float64)
        out = np.full(xs.shape, np.nan)
        cx, cy = np.floor(xs / CELL).astype(np.int64), np.floor(ys / CELL).astype(np.int64)
        for key in set(zip(cx.tolist(), cy.tolist())):
            h = self.grid(*key)
            if h is None:
                continue
            m = (cx == key[0]) & (cy == key[1])
            u, v = (xs[m] - key[0] * CELL) / VERTEX, (ys[m] - key[1] * CELL) / VERTEX
            i, j = np.minimum(u.astype(np.int64), VERTS - 2), np.minimum(v.astype(np.int64), VERTS - 2)
            fu, fv = u - i, v - j
            out[m] = (h[j, i] * (1 - fu) * (1 - fv) + h[j, i + 1] * fu * (1 - fv) + h[j + 1, i] * (1 - fu) * fv +
                      h[j + 1, i + 1] * fu * fv)
        return out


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
    import lava
    world['molten'] = lava.molten_objects(raw)        # the objects whose script hurts an actor standing on them
    import world_mechanisms
    world['switches'] = world_mechanisms.switches(raw)  # the activators the player works to move, open or turn things
    import poi_checklist
    poi = poi_checklist.build(raw, set())               # every named place and interior, for the place index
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
    import map_paths
    decks = {obj['model'] for c in world['cells'].values() for r in c['refs']        # decks, stairs, cantons
             for obj in [world['objects'].get(r['id'].casefold())]
             if obj and obj['model'] and kind_of(r['id'], obj) != 'flora' and
             map_paths.walked_on(kind_of(r['id'], obj), r['id'])}
    rocky = {obj['model'] for c in world['cells'].values() for r in c['refs']       # the rocks: their collision points
             for obj in [world['objects'].get(r['id'].casefold())]
             if obj and obj['model'] and kind_of(r['id'], obj) == 'rock'}
    pooled = sorted({obj['model'] for c in world['cells'].values() for r in c['refs']     # the lava pools' models
                     if r['id'].casefold() in world['molten']
                     for obj in [world['objects'].get(r['id'].casefold())] if obj and obj['model']}
                    ) if not a.no_objects else []
    results, outlines, why, pools = {}, {}, {}, {}
    colours, missing, tile_bytes, done = {}, set(), 0, 0
    with ProcessPoolExecutor(max_workers=jobs, mp_context=get_context('spawn'), initializer=worker_start,
                             initargs=(os.getpid(),)) as pool:
        cell_futures = [pool.submit(render_cell, t) for t in tasks]
        # the decks' models first: their walking surface is the longest work of a model
        model_futures = [pool.submit(model_outline, (str(data), list(masters), m, m in decks, m in rocky))
                         for m in sorted(models, key=lambda m: m not in decks)]
        lava_futures = [pool.submit(lava_surface, (str(data), list(masters), m)) for m in pooled]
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
            model, outline, zmin, zmax, error, axis, walk, collision = f.result()
            if outline:
                outlines[model] = (outline, zmin, zmax, axis, walk, collision)
            else:
                why[model] = error
        for f in lava_futures:
            model, points, error = f.result()
            if points:
                pools[model] = points
            else:
                why[model] = 'lava pool: ' + str(error)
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
    named = place_index(poi, places, LandHeights(folder))
    write_json(folder / 'place-index.json', {'format': 'aw-game-map-place-index-1', 'row': PLACE_ROW,
                                             'places': named}, compact=True)
    (folder / 'squares.u16').write_bytes(b''.join(results[k]['squares'].astype('<u2').tobytes() for k in keys))
    write_json(folder / 'names.json', {
        'format': 'aw-game-map-names-1', 'regions': world['regions'],
        'cells': [{'cell': list(k), 'name': c['name'], 'region': c['region'], 'water': c['water']}
                  for k, c in sorted(world['cells'].items())]})
    seabed = []
    objects, flora, object_counts = object_layers(world, outlines, LandHeights(folder), pools, seabed)
    row = OBJECT_ROW
    write_json(folder / 'objects.json', {'format': 'aw-game-map-objects-1', 'kinds': list(KINDS), 'row': row,
                                         'objects': objects}, compact=True)
    write_json(folder / 'flora.json', {'format': 'aw-game-map-objects-1', 'kinds': ['flora'], 'row': row,
                                       'objects': flora}, compact=True)
    write_json(folder / 'seabed.json', {'format': 'aw-game-map-objects-1', 'kinds': ['seabed'], 'row': row,
                                        'objects': seabed}, compact=True)
    textures = []
    for number in sorted(set(world['textures']) | {0}):
        ident, name = ('(default)', DEFAULT_TEXTURE) if number == 0 else world['textures'][number]
        textures.append({'n': number, 'id': ident, 'texture': name, 'road': bool(ROAD.search(ident + ' ' + name)),
                         'lava': lava.is_lava_texture(ident) or lava.is_lava_texture(name),
                         'rgb': colours.get(number), 'used': number in colours, 'missing': number in missing})
    lava_ground = {t['n'] for t in textures if t['lava']}
    every_square = np.concatenate([results[k]['squares'].reshape(-1) for k in keys]) if keys else np.zeros(0)
    object_counts['lava_ground_squares'] = int(np.isin(every_square, list(lava_ground)).sum())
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
        'lava_rule': 'a lava pool is a placed object whose script hurts an actor standing on it (objects of the kind '
                     'lava, drawn where the land does not bury them); a land texture whose record name or file name '
                     'holds lava is lava rock ground, which does not hurt',
        'kind_rules': [{'kind': k, 'pattern': p, 'names': w} for k, p, w in KIND_RULES],
        'collision_rule': 'the game\'s own collision of each model (the triangles under a root RootCollisionNode, '
                          'else the drawn ones; none for an NC string or an empty RootCollisionNode); a rock is drawn '
                          'and checked as its part more than a step above the land; a rock standing in the water as '
                          'its part at the water line, from a swimmer\'s depth under the surface to the top of his '
                          'box (its squares in its row, read from its collision triangles), its part down to the land '
                          'under the water drawn in the seabed layer only',
        'water': 'each exterior cell\'s own water height (its CELL WHGT, in names.json), else sea_level',
        'sea_level': SEA_LEVEL,
        'layers': {'tiles': 'tiles/{z}/{x}_{y}.' + ext, 'heights': 'heights/{x}_{y}.f32', 'heights9': 'heights9.f32',
                   'heights17': 'heights17.f32', 'places': 'places.json', 'place_index': 'place-index.json',
                   'squares': 'squares.u16', 'names': 'names.json', 'objects': 'objects.json', 'flora': 'flora.json',
                   'seabed': 'seabed.json', 'pins': 'pins.json'},
        'engine': engine_numbers(),
        'frames': None,
        'counts': {'tiles': counts, 'objects': object_counts, 'places': len(named),
                   'switches': len(places['switches']), 'models': len(models),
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
    say('the map %s: %d tiles in %d levels, %.1f MB of tiles, %d objects (%d with a title, %d of them from a door; '
        '%d decks with their walking surface, %d walked on without one (UNMEASURED); %d lava pools; %d switches; %d '
        'rocks, %d more under the land, %d too small above it, %d of them standing in the water cut at the water '
        'line, %d more under it, %d in the water not cut (triangles not read), %d in the seabed layer; %d ground '
        'pieces; %d with no collision, %d with a collision outline of their own), %d flora, %d named places, %d '
        'switches placed, %d models without an outline, %d missing textures; %.1f s' % (
            map_id, sum(counts.values()), len(levels), tile_bytes / 1e6, len(objects), object_counts['named'],
            object_counts['named_by_door'], object_counts.get('walked_on', 0), object_counts.get('walk_unread', 0),
            object_counts.get('lava', 0),
            object_counts.get('switch', 0), object_counts.get('rock', 0), object_counts.get('rock_buried', 0),
            object_counts.get('rock_small', 0), object_counts.get('rock_sea', 0),
            object_counts.get('rock_under_water', 0), object_counts.get('rock_sea_unclipped', 0),
            object_counts.get('seabed', 0), object_counts.get('ground', 0), object_counts.get('no_collision', 0),
            object_counts.get('collision_outline', 0), len(flora), len(named), len(places['switches']), len(why),
            len(missing), time.time() - t0))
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
                'other': ((170, 164, 152), (52, 48, 42)), 'lava': ((255, 59, 31), (255, 214, 160)),
                'switch': ((100, 210, 255), (6, 48, 63)), 'ground': ((196, 214, 222), (70, 86, 94))}
LAVA_LEGEND = 'lava pool (hurts; its part not under the land)'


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
    bad, ground = 0, map_paths.lava_ground_of(index, root)
    for f in a.awpoint:
        p = map_paths.parse_awpoint(Path(f).read_text(encoding='utf-8'))
        hits = map_paths.crossings(p['points'], objects)
        bad += len(hits)
        print('%s: %d legs, %s' % (f, len(p['points']) - 1, '%d crossing(s)' % len(hits) if hits else 'clear'))
        for h in hits:
            print('  %s, going in at %d %d, %d units inside (%s)' % (map_paths.crossing_text(h), h['at'][0], h['at'][1],
                                                                     h['inside'], h['kind']))
        rock = map_paths.lava_ground_legs(p['points'], ground)
        if rock:
            print('  (information) ' + map_paths.lava_ground_text(rock))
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
    pools = 0
    for o in sorted(objects, key=lambda o: o['top']):        # the lower first, as the page draws them
        if o['box'][2] < box[0] or o['box'][0] > box[2] or o['box'][3] < box[1] or o['box'][1] > box[3]:
            continue
        if o['kind'] == 'lava':                              # its visible part, solid, as the page's Lava pools
            fill, edge = OBJECT_STYLE['lava']
            for x0, y0, x1, y1 in (o['lava'] or {}).get('visible') or []:
                draw.rectangle([at((x0, y1)), at((x1, y0))], fill=fill)
            draw.polygon([at(p) for p in o['poly']], outline=edge)
            pools += 1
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
    for label, colour in LEGEND + ((LAVA_LEGEND, OBJECT_STYLE['lava'][0]),) if pools else LEGEND:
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
