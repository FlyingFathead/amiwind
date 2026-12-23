#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The world object parity census (WORLD-OBJECT-PARITY-SWEEP-72): every placed reference of every game master a build
reads, of every kind, against what the finished build carries; for each one it leaves out, the reason class.

The rule (decided for the project, 19 November 2026, RELEASE-GATE-COMPLETENESS-LOST-67): what is in the game is built.
tools/release_completeness.py holds the spaces to it (every cell); this census holds the things placed in them. It
extends the narrower counts of the same run rather than repeating them: tools/entity_tracker.py (the image's maps,
the base master only), tools/room_item_census.py world (the takeable items), tools/container_census.py (the containers),
tools/flora_draw_census.py (the outdoor plants). Their run readers are used as they are (room_item_census.run_sources:
the use table, the placed item list, the room maps and their CHIM room records, the frame maps' entities, the CHIM world
pieces of every store the image step names), and their per-reference findings are read from the run as the "usable"
answers.

The source side: every live placed reference (CELL FRMR/NAME) of the masters the build reads (Morrowind.esm,
Tribunal.esm, Bloodmoon.esm: container_census.present_masters, merged by src/mwad/masters.py, the districts the build
presents as exterior cells moved into their blocks: prepare_focus.cells_presented), each with its record kind, model,
cell, position and stable reference id (tools/ref_identity.py).

The run side, the routes that carry a reference into the game, each read from the run's own files:

  CHIM piece        a placement of a CHIM world store (the island, Mournhold, Solstheim, its sea: chunk 'owned' rows)
  room placement    a CHIM room record's placement (<store>/rooms/<room>.crm)
  room parts        an object a CHIM room cuts into moving parts (tools/object_movers.py cut_room, config/object-movers.json:
                    Akulakhan and the rope bridge of Akulakhan's Chamber): one placement of the room's record per part,
                    numbered from object_movers.MOVER_BASE, and the room's track file (<store>/rooms/<room>.awt) naming
                    each part's object reference; the object is carried when its room's record places at least one of
                    its parts (CENSUS-MOVER-PARTS-MISSED-72)
  room bake        a compiled room map (.bsp, the opening's two rooms) bakes every reference the interior converter
                    keeps (mwad.interior.omission_reason gives none) into its geometry
  room liquid       a lava pool activator of a room whose CHIM room has lava faces (image/chim-interiors.json liquids):
                    the converter draws the pool as the room's liquid
  terrain liquid    an outdoor lava pool the CHIM world builder carves into its frame's ground chunks as lava liquid
                    (tools/chim/build.py: the frame's 'lava' section and terrain_liquids, docs/LAVA.md), by reference:
                    the pools of each area's source stage (<store>/work/<area>/lava-pools.json, import_town.lava_split),
                    for every area the store's receipt names, checked by source cell against the store receipt's
                    'lava' cells (the sum of the frames' lava sections; CENSUS-LAVA-ROUTE-MISSED-72)
  map entity        an entity of a map in the image that carries the reference (aw_ref): a brush of its own, an actor,
                    a flame, a plant sprite, a levelled point
  placed list       a row of the placed item list (progs/items/placed.awp)
  actor table       a row of the CHIM actor table (maps/chim-actors.cca) whose base the engine can spawn
  door table        a row of the image's door table (image/world-doors.json)
  harvest catalogue a plant of a harvest catalogue (id1/harvest-<map>.txt)
  room light bake   a light source of a room's light bake: the lights of its scenery index's "lighting" (tools/
                    interior_lighting.cell_lighting: every placed light of the cell, the input of a CHIM room's
                    placement light levels and of a compiled room's lightmaps), matched by cell and position
  lamp table        a row of the image's light source table (id1/world/lamps.awl, tools/light_sources.lamp_table: the
                    engine's lights outdoors; the hybrid lighting type widens it to every class that adds light),
                    matched by cell and position
  smoke table       an outdoor placement whose model's smoke or steam emitter has a row of the image's smoke and steam
                    table at the emitter's own place (id1/world/smoke.aws, tools/particle_emitters.smoke_table, the
                    engine's mesh smoke path aw_atmos.c): the emitter read from the model with the builder's own reader
                    (particle_emitters.emitter_points), placed by the reference's position, rotation and scale as the
                    table places it, a row within SMOKE_MATCH units (CENSUS-EFFECT-ROW-DRAWS-NOTHING-72; before it, an
                    effect activator's row at its origin, CENSUS-EFFECT-TABLES-MISSED-72). An emitter's row is not its
                    model: a placement whose only routes draw emitters (smoke table, effect row, effect table) and whose
                    model has a drawn shape (a sheet, any kind but an effect activator) stays missing, its rows named
  glow table        a row of the image's glow table (id1/world/glow.awg, tools/ghostfence_effects.py: the Ghostfence
                    pylons' and the blight cloud's plumes), by reference; the engine draws them only while aw_glow is on,
                    so with the image's default-game.cfg setting it 0 such a reference is in the build but not usable
                    ("drawn only with aw_glow on")
  effect row        an aw_efx entity of a room map naming the reference (EFFECT-ACTIVATORS-DRAWN-72 step 3,
                    tools/chim/room_effects.py: a room's effect activator drawn by its kind's design, engine
                    aw_efx_world.c); a sheet's model (room_effects.DRAWN: a waterfall sheet, a lava vent, a steam pipe)
                    is what the original draws first, so its emitter's row alone does not put it in the build: it stays
                    missing with its sheet's reason (the fine dressing's method and the room's class)
  effect table      a row of the image's placements outdoors (id1/world/efxplace.dat, tools/effect_kinds.py
                    place_rows: the waterfalls' mist, the Mournhold pavilion's spray), by reference; both effect routes
                    are drawn only while aw_efx is on ("drawn only with aw_efx on" when the image's default-game.cfg
                    sets it 0)

An effect route carries a reference only when what the engine draws of its rows holds texels over the life a row emits
(CENSUS-EFFECT-ROW-DRAWS-NOTHING-72): an effect row or placement by the first design of its kind in world/efx.dat (a
plume and puffs every frame of the design, a bubble its first frame), the smoke table by world/smoke.spr's frames 0 to 3,
the glow table by each row's frames of world/glow.spr. A route whose rows draw no texel at all carries nothing (an effect
activator left so is missing with "its effect rows draw nothing" and why); one that draws part of the life is a usable
gap ("draws only part of its life"). A reference in the build whose model has particle emitters (every kind but the
flames, drawn by their own rows) that no route draws has the gap "its particle effects drawn by no route", with the
kinds: a route that draws the object's effect by one design (an effect row or placement, a glow row) stands for all of
them; the smoke table only for the smoke and steam it rows.

The record's "world_effects" counts each kind of animated effect the original places (WORLD-EFFECTS-PARITY-TABLE-72,
world_effects: bubbles, steam, smoke, mist, spray, sparks, ash, flames, lava, blight, other particles, the glow, the
moving textures): the placements whose model carries it, by side, and of them the ones a route draws with the image's
default settings, by route; the flames' drawn count and the textures' motion are stated as not counted.
tools/world_effects.py takes it into docs/world-effects.json, the checklist of docs/WORLD_EFFECTS.md.

The two light routes are the per-light table (LIGHT-SOURCES-NO-MODEL-NOT-CARRIED-72): every placed light of the masters
with the bake that lights with it, read from the bakes' own inputs in the run (no stage writes anything new for it), in
the record's "lights" table; a light source with no model is in the build when a bake uses it, and "nothing to draw" when
the original gives no light of it either (off by default).

Each reference is then one of:

  in build              at least one route carries it;
  nothing to draw       the original draws nothing of it either: an editor marker (src/mwad/markers.py: the hidden
                        marker ids, a marker model), or a record with no model of a kind that is drawn by its model;
  missing               no route carries it, with the first reason class that applies, in this order:
                        its master is not read by the build; its room is not in the build (or not in the room number
                        table); nothing of its exterior cell is in the build; its row in the actor table names a base the
                        engine cannot spawn; an actor or item of a room the room's actors or the placed item list do not
                        carry; a light with no model (a light source only); a lava pool or an effect activator (one
                        outdoors that its area's source stage keeps in its emitter table, <store>/work/<area>/
                        emitters.json, as an effect emitter: particles only, no drawn shape, a table nothing draws
                        yet, is named so); the
                        interior converter's rule (mwad.interior.omission_reason; for the rooms' fine dressing, the CHIM
                        rooms stage's method and the room's Fast RAM class, read from its report
                        chim-interiors/fine-dressing.json: tools/chim/room_dressing.py); its model is carried nowhere in
                        the build; else "carried by no table" by side and kind (the cause not named yet: a builder bug to
                        find).

And for a reference in the build, the "usable" answers the narrower censuses of the run give (an item not takeable, a
container not opening: their per-reference gaps), and a load door with no row in the door table.

The effect activators (waterfalls, mist, steam, smoke, bubbles, particles, sparkles, vents; the lava pools are the
liquid routes') get a table of their own in the record ("effects"): by side, what becomes of each (drawn by its model as
a CHIM piece or a room placement, an effect emitter kept in its area's emitter table, left out by the interior
converter's rule, ...) with the models of each verdict.

Water, per room: an interior cell whose original has water (CELL DATA flag 0x2) against the water faces of its room
(image/chim-interiors.json liquids).

The mechanics (WORLD-PARITY-TRAPS-SCRIPTS-72), the record's "mechanics" table: what a placed reference asks of the game
besides being drawn, per facet, against the image's tables that carry it to the engine, read as the engine reads them:

  trap      a door's or container's trap spell (TNAM): a trap row of the door table (id1/hinged-doors.txt, kept as
            engine/aga/src/aw_hinged_door.c load() keeps it, bounds included) naming the spell, the spell in the actor
            table's spells (id1/mwscript.awm ASPT: castable); the engine springs it when the object is opened
  lock      a lock level above 0 (FLTV): a container's area record row (id1/areas.awa), a door's door or lock row
  key       a door's or container's key (KNAM): the area record's key slot, the door table's lock row
  owner     an owner or owning faction (ANAM, CNAM): a container's or item's area owned row, a bed's row of the rest
            table (id1/levelup/rest.txt), a locked or trapped door's owner row; anything else's owner matters to nothing
            in the original (no crime but taking, opening, picking and sleeping)
  rank      a faction rank above the first (INDX): carried by the bed rows only
  global    an owner's global variable that frees the reference (BNAM): carried by the bed rows only
  script    its record's script (SCRI): compiled into the script table and attached by a BIND row (or carried by hand in
            the engine; an inert script is no gap)

A missing reference gets "not in the build" on each facet but its script (counted with the missing; a script runs
without its model); one the original draws nothing of (an invisible sound activator) is judged as one in the build.

Writes the full record (every kind and land, every reason class with its count, kinds, cells and examples, and every
missing reference with its cell, id and position) as JSON and a short Markdown page. A report: it never fails a build
(tools/build.py world_parity_step runs it after a passed full image); tools/build_digest.py puts its numbers in the build
summary. The output names record ids and cells of the game data: private, never committed.

    python3 tools/world_parity.py --data-files DIR --run RUN [--out FILE] [--md FILE] [--jobs N]
                                  [--container-census FILE]
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):          # src first: the mwad package, not tools/mwad.py
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

SCHEMA = 'amiwind-world-parity-1'
FILE_NAME = 'world-parity.json'
MD_NAME = 'world-parity.md'
ITEM_TAGS = ('ALCH', 'APPA', 'ARMO', 'BOOK', 'CLOT', 'INGR', 'LOCK', 'MISC', 'PROB', 'REPA', 'WEAP')
PLACEABLE = ('STAT', 'ACTI', 'DOOR', 'CONT', 'LIGH', 'NPC_', 'CREA', 'LEVC', 'LEVI') + ITEM_TAGS
KINDS = ('static', 'flora', 'activator', 'door', 'container', 'harvest plant', 'light', 'item', 'npc', 'creature',
         'levelled creature', 'levelled item')
ACTOR_KINDS = ('npc', 'creature', 'levelled creature')
# the kinds the original draws by their record's model (an NPC is drawn from body parts, a levelled list by what it
# rolls, a light lights without one)
MODEL_KINDS = ('static', 'flora', 'activator', 'door', 'container', 'harvest plant', 'item')
ROUTES = ('CHIM piece', 'room placement', 'room parts', 'room bake', 'room liquid', 'terrain liquid', 'map entity',
          'placed list', 'actor table', 'door table', 'harvest catalogue', 'room light bake', 'lamp table',
          'smoke table', 'glow table', 'effect row', 'effect table')
ROOM_LIGHT, LAMP_TABLE, TERRAIN_LIQUID = 'room light bake', 'lamp table', 'terrain liquid'
ROOM_PARTS = 'room parts'
TRACK_SUFFIX = '.awt'                           # a room's track file beside its record (tools/object_movers.py)
# the engine's effect tables (aw_atmos.c): smoke and steam rows by place, the glow's rows by reference; the effect kinds'
# (aw_efx_world.c): the rooms' aw_efx rows and the placements outdoors, by reference
SMOKE_TABLE, GLOW_TABLE, EFFECT_ROW, EFFECT_TABLE = 'smoke table', 'glow table', 'effect row', 'effect table'
EFFECT_ROUTES = frozenset((SMOKE_TABLE, GLOW_TABLE, EFFECT_ROW, EFFECT_TABLE))
EFFECT_CLASS = 'aw_efx'                         # tools/chim/room_effects.py CLASSNAME
SMOKE_PATH, GLOW_PATH, GAME_CFG = 'world/smoke.aws', 'world/glow.awg', 'default-game.cfg'
EFX_PLACES = 'world/efxplace.dat'               # tools/effect_kinds.py EFX_PLACES
SMOKE_ROW = struct.Struct('<hh3fHHBB3BB')       # tools/particle_emitters.py SMOKE_ROW
GLOW_ROW = struct.Struct('<hh3fHHBBBBI')        # tools/ghostfence_effects.py GLOW_ROW (the reference last)
PLACE_ROW = struct.Struct('<hh3fBbbBHI')        # tools/effect_kinds.py PLACE_ROW (the reference last)
SMOKE_MATCH = 2.0                               # original units: the measured steam rows sit 0.1 from their placement
GLOW_OFF = "drawn only with aw_glow on (the image's default-game.cfg sets it off)"
EFX_OFF = "drawn only with aw_efx on (the image's default-game.cfg sets it off)"
# CENSUS-EFFECT-ROW-DRAWS-NOTHING-72: what each effect route draws over the life it emits, read from the image's frames
# as the engine reads them. An effect row (a room's aw_efx entity, a row of the outdoor placement table) is drawn with
# the first design of its kind and variant in world/efx.dat (engine aw_efx_rules.c AW_EfxDesignOf, since v0.0.72's
# variants; before them AW_EfxDesignOfKind, the same for a row of variant 0; a row with none is skipped, efx_frame; a table the loader refuses, AW_EfxParse, draws no row), from that design's frames
# in world/efx.spr: a plume and puffs show every frame of the design over a cycle or a life, a bubble its first frame
# all its life (AW_EfxEmit). The smoke table's rows are drawn with world/smoke.spr, its frames 0 to 3 over a puff's
# life (aw_atmos.c smoke_draw: AW_EfxPuffFrame(t, SMOKE_FRAMES)), none without the sprite or when the engine refuses it
# (since v0.0.72 it reads it as the effect kinds' frames, aw_efx_rules.c AW_EfxFrames, and draws no puff from a sprite
# past their bounds or of fewer than SMOKE_FRAMES frames: smoke_frames_load); the glow table's with world/glow.spr,
# each row's own frames (glow_update), a row with no width or no frames skipped (glow_read_cell). A frame past a
# Quake sprite's count is drawn as its frame 0 (r_sprite.c R_DrawSprite). A texel is any palette index but the hole.
EFX_TABLE, EFX_SPRITE = 'world/efx.dat', 'world/efx.spr'        # tools/effect_kinds.py EFX_TABLE, EFX_SPRITE
SMOKE_SPRITE, GLOW_SPRITE = 'world/smoke.spr', 'world/glow.spr'  # aw_atmos.c SMOKE_SPRITE, GLOW_SPRITE
SMOKE_FRAMES = 4                                                 # aw_atmos.c SMOKE_FRAMES
SPRITE_HOLE = 255                                                # aw_efx.h AW_EFX_HOLE
# aw_efx.h AW_EFX_IDSP_HEAD, AW_EFX_IDSP_FRAME, AW_EFX_FRAMES_MAX, AW_EFX_SIDE_MAX, AW_EFX_BYTES_MAX (AW_EfxFrames)
IDSP_HEAD, IDSP_FRAME, EFX_FRAMES_MAX, EFX_SIDE_MAX, EFX_BYTES_MAX = 36, 20, 128, 128, 65536
LOOK_PLUME, LOOK_RISING = 1, 3                                   # aw_efx.h AW_EFX_PLUME, AW_EFX_RISING
EFX_KINDS = {1: 'mist', 2: 'water spray', 3: 'steam', 4: 'smoke', 5: 'bubbles', 6: 'sparkle'}  # AW_EfxKindName
# PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72: a row is drawn with the first design of its kind AND variant (aw_efx_rules.c
# AW_EfxDesignOf; a room row's fifth number, an outdoor row's byte 19, a design's byte 29; 0 the kind's own design).
# The census keys a design as kind | variant << VARIANT_BITS (room_item_census.effect_row_design): the kind alone for
# the kind's own design, so every key before the variants is unchanged.
VARIANT_BITS = 8
DRAWS_ALL, DRAWS_PART, DRAWS_NONE = 'all', 'part', 'none'
DRAWS_PART_TEXT = 'its %s draws only part of its life: %s'
# the particle emitters of a placed model (tools/particle_emitters.py emitter_points, the builder's own reader) against
# the effect routes: every kind but the flames, whose own rows (aw_flame) this census does not judge
EMITTER_KINDS = ('smoke', 'fire ash', 'spark', 'steam', 'spray', 'lava', 'blight', 'mist', 'bubble', 'other')
SMOKE_KINDS = ('smoke', 'steam')                 # particle_emitters.smoke_table: the kinds the smoke table rows
EMITTER_ROUTES = frozenset((SMOKE_TABLE, EFFECT_ROW, EFFECT_TABLE))   # they draw a model's emitters, not its model
WHOLE_EFFECT_ROUTES = frozenset((EFFECT_ROW, EFFECT_TABLE, GLOW_TABLE))   # one design for the object's whole effect
EMITTERS_UNDRAWN = 'its particle effects drawn by no route: '
# THE WORLD EFFECTS BY KIND (WORLD-EFFECTS-PARITY-TABLE-72): one row per kind of animated effect the original places,
# (key, name, the particle_emitters kinds it counts). A placement counts in every row whose particles its model carries
# (an effect activator whose model is not read, by its effect rows' kinds, EFX_ROW_OF); the glow table's objects (the
# Ghostfence's pylons, the blight cloud) only in the glow's row; a model whose file names a texture controller in the
# textures' row as well. The flames are read (the 'fire' emitters, FLAME_KINDS) but their own rows (aw_flame) are not,
# so their drawn count is not counted (UNCOUNTED), and so is the motion of the textures.
WORLD_EFFECTS = (
    ('bubbles', 'Bubbles', ('bubble',)),
    ('steam', 'Steam', ('steam',)),
    ('smoke', 'Smoke and chimney smoke', ('smoke',)),
    ('mist', 'Mist, fog and dust', ('mist',)),
    ('spray', 'Waterfall and fountain spray', ('spray',)),
    ('sparks', 'Sparks and embers', ('spark',)),
    ('ash', 'Ash of fires and torches', ('fire ash',)),
    ('flames', 'Flames of fires, torches and candles', ('fire',)),
    ('lava', 'Lava puffs', ('lava',)),
    ('blight', 'Blight clouds around creatures', ('blight',)),
    ('other', 'Other particles', ('other',)),
    ('glow', 'Ghostfence glow and the blight cloud', ()),
    ('textures', 'Animated textures', ()),
)
FLAME_KINDS = ('fire',)
EFX_ROW_OF = {1: 'mist', 2: 'spray', 3: 'steam', 4: 'smoke', 5: 'bubbles', 6: 'sparks'}   # EFX_KINDS by row
TEXTURE_MARKS = (b'NiUVController', b'NiFlipController')     # a texture that scrolls or flips in the original
UNCOUNTED = {'flames': 'the count does not read the flame rows (aw_flame) yet',
             'textures': 'the count does not read which moving textures the build animates yet'}
# the routes that draw an effect moving: the smoke table's puffs rise, grow and thin out over a life (aw_atmos.c
# smoke_draw), an effect row's design moves over its life or cycles its frames (aw_efx_world.c: a plume cycles its
# frames, puffs and rising sprites climb), the glow cycles each row's frames (aw_atmos.c glow_update)
MOVING_ROUTES = frozenset((SMOKE_TABLE, EFFECT_ROW, EFFECT_TABLE, GLOW_TABLE))
# an area's source stage tables in a CHIM world store (tools/import_town.py collect): the pools it turned into lava
# liquid (lava_split) and its kept invisible marker placements (write_emitters, tools/editor_markers.py)
AREA_POOLS, AREA_EMITTERS, STORE_RECEIPT = 'lava-pools.json', 'emitters.json', 'chim-receipt.json'
EFFECT_EMITTER = 'effect emitter'          # src/mwad/markers.py MARKER_KINDS: particles only, no drawn shape
# the scenery indexes of the rooms a run bakes (their "lighting" is the bake's input): the CHIM room stages' work
# folders (chim-room-batches, chim-rooms-<town>: scene/area-work/<room>/source), the opening's and the towns' room
# stages (intro-scene/area-work/<room>/source) and the compiled rooms' own sources (<stage>/<name>-source)
ROOM_INDEXES = ('*/scene/area-work/*/source/scenery-index.json', '*/area-work/*/source/scenery-index.json',
                '*/*-source/scenery-index.json')
LAMPS = 'world/lamps.awl'
# the activators the original draws as a liquid (the lava pools) and as an effect (no solid shape): the interior
# converter's rule (mwad.interior.EFFECT_ACTIVATOR) and the effect models outdoors, named in the reason classes
LAVA_POOL = re.compile(r'(^|[_\\/])in_lava')
# (the sparkles: the first form's death sparkles, i\active_dag_port10.nif, a particle effect of the Facility Cavern)
EFFECT = re.compile(r'lava_vent|bubbles|waterfall|mist|steam|smoke|particle|spray|sparkle|_fx|effect')
STATES = ('in build', 'nothing to draw', 'missing')
SIDES = ('exterior', 'interior')
EXAMPLES = 5
MARKER_MODEL = re.compile(r'(^|/)(marker_|editormarker)')
CELL_HAS_WATER = 0x2
CELL_LIKE_EXTERIOR = 0x80


def kind_of(tag, model):
    """The census kind of a record: its record type, a static split into flora (trees, plants, giant mushrooms:
    tools/entity_tracker.py category) and plain statics, a container into harvest plants and containers."""
    if tag in ITEM_TAGS:
        return 'item'
    simple = {'ACTI': 'activator', 'DOOR': 'door', 'LIGH': 'light', 'NPC_': 'npc', 'CREA': 'creature',
              'LEVC': 'levelled creature', 'LEVI': 'levelled item'}
    if tag in simple:
        return simple[tag]
    from entity_tracker import category
    cat = category(tag, model)
    if tag == 'CONT':
        return 'harvest plant' if cat == 'harvest_plant' else 'container'
    return 'flora' if cat in ('tree', 'plant', 'giant_mushroom') else 'static'


def records_index(raw, scripts=None):
    """{folded id: (record type, model)} of every live placeable record of RAW (a master's bytes, merged or not).
    SCRIPTS (a dict, filled when given): {folded id: its script (SCRI), folded} of the records that name one."""
    from mwad.esm import first, records, string, subrecords
    out = {}
    for tag, flags, payload in records(raw):
        if tag not in PLACEABLE or flags & 0x20:
            continue
        fields = list(subrecords(payload))
        if any(k == 'DELE' for k, _ in fields) or not first(fields, 'NAME'):
            continue
        model = first(fields, 'MODL')
        ident = string(first(fields, 'NAME'), 'NAME', errors='replace').casefold()
        out[ident] = (tag, string(model, 'MODL', errors='replace') if model else '')
        script = first(fields, 'SCRI')
        if scripts is not None and script and string(script, 'SCRI', errors='replace'):
            scripts[ident] = string(script, 'SCRI', errors='replace').casefold()
    return out


def ref_mechanics(ref, tag, script=''):
    """What the placed reference REF (a CELL reference's subrecords; TAG its record type, SCRIPT its record's script,
    folded) asks of the game besides being drawn: {'trap': spell, 'lock': level (above 0), 'key', 'owner', 'faction',
    'rank' (the faction rank it asks, INDX), 'global' (the global variable that frees an owned reference, BNAM),
    'script'}, the ids folded, only the ones it has; {} none. A lock, key and trap only on a door or a container (the original's own rule)."""
    def text(key):
        value = ref.get(key)
        return value.split(b'\0', 1)[0].decode('cp1252', 'replace').strip().casefold() if value else ''
    out = {}
    if tag in ('CONT', 'DOOR'):
        fltv = ref.get('FLTV', b'')
        if len(fltv) >= 4 and struct.unpack_from('<i', fltv)[0] > 0:
            out['lock'] = struct.unpack_from('<i', fltv)[0]
        for key, name in (('KNAM', 'key'), ('TNAM', 'trap')):
            if text(key):
                out[name] = text(key)
    for key, name in (('ANAM', 'owner'), ('CNAM', 'faction'), ('BNAM', 'global')):
        if text(key):
            out[name] = text(key)
    if 'faction' in out and len(ref.get('INDX', b'')) >= 4:
        out['rank'] = struct.unpack_from('<i', ref['INDX'])[0]
    if script:
        out['script'] = script
    return out


def water_cells(raw):
    """{folded name: original name} of the interior cells whose original has water (DATA flag 0x2), a cell that
    behaves like an exterior left out (its water is the sea)."""
    from mwad.esm import first, records, string, subrecords
    out = {}
    for tag, flags, payload in records(raw):
        if tag != 'CELL' or flags & 0x20:
            continue
        fields = []
        for key, value in subrecords(payload):
            if key == 'FRMR':
                break
            fields.append((key, value))
        data = first(fields, 'DATA')
        if len(data) != 12:
            continue
        cflags = struct.unpack_from('<I', data)[0]
        if cflags & 1 and cflags & CELL_HAS_WATER and not cflags & CELL_LIKE_EXTERIOR:
            name = string(first(fields, 'NAME'), 'NAME', errors='replace')
            out[name.casefold()] = name
    return out


def world_refs(data_files, masters=None, places=None):
    """(masters, references, water cells, unresolved) of the masters the build reads (default: every game master in
    DATA_FILES). PLACES: the districts the build presents as exterior cells (prepare_focus.presented_places). Each
    reference: reference (stable id), master, cell, grid, interior, presented, key (the use table's: a room number or an
    exterior key; None when the cell has neither), id, tag, kind, model, position, rotation and scale (placement_frame),
    load_door, and 'mech' (ref_mechanics:
    its trap, lock, key, owner, rank, global, script) when it has any."""
    from cell_numbers import load_table, room_numbers
    from container_census import present_masters
    from light_sources import light_records
    from mwad.masters import master_bytes
    from mwad.paths import resolve_data_files
    import prepare_focus as pf
    from ref_identity import RefIdentityError, split, stable_ref
    data = resolve_data_files(Path(data_files))
    masters = tuple(masters) if masters else present_masters(data)
    raw = master_bytes(data, masters)
    numbers = room_numbers(load_table(data)[0])
    scripts = {}
    index = records_index(raw, scripts)
    lights = light_records(raw)
    # the builder's own rule of what is molten (tools/lava.py: the record's script hurts an actor standing on it): the
    # lava pools and Sotha Sil's hot oil, drawn as liquid
    import lava
    molten = set(lava.molten_objects(raw))
    presented = {name.casefold() for name in (places or {})}
    kinds = {}
    out, unresolved = [], 0
    for cell, interior, grid, _region, refs in pf.cells_presented(raw, places):
        for ref in refs:
            if 'DELE' in ref or 'NAME' not in ref:
                continue
            ident = ref['NAME'].split(b'\0')[0].decode('cp1252', 'replace').casefold()
            record = index.get(ident)
            if record is None:
                unresolved += 1
                continue
            try:
                reference = stable_ref(pf.MASTER, ref['number'])
            except RefIdentityError:
                unresolved += 1
                continue
            tag, model = record
            if record not in kinds:
                kinds[record] = kind_of(tag, model)
            if interior:
                key = numbers.get(cell.casefold()) if cell else None
            else:
                key = pf.exterior_key(*grid) if all(abs(g) < pf.GRID_BIAS for g in grid) else None
            data_ok = len(ref.get('DATA', b'')) == 24
            row = {'reference': reference, 'master': split(reference)[0], 'cell': cell or '',
                   'grid': None if interior else [int(grid[0]), int(grid[1])], 'interior': bool(interior),
                   'presented': (cell or '').casefold() in presented, 'key': key, 'id': ident, 'tag': tag,
                   'kind': kinds[record], 'model': model,
                   'position': [round(v, 1) for v in struct.unpack_from('<3f', ref['DATA'])] if data_ok else None,
                   'load_door': tag == 'DOOR' and 'DODT' in ref}
            frame = placement_frame(ref)
            row['rotation'], row['scale'] = frame['rotation_radians'], frame['scale']
            if tag == 'LIGH' and ident in lights:
                # the light's class (light_sources.classify: off by default, a darkener, a lamp ...) and radius
                row['light'] = {'class': lights[ident]['class'], 'radius': lights[ident]['radius']}
            mech = ref_mechanics(ref, tag, scripts.get(ident, ''))
            if mech:
                row['mech'] = mech
            if ident in molten:
                row['molten'] = True
            out.append(row)
    return masters, out, water_cells(raw), unresolved


# ---------------------------------------------------------------------------------------------------- the run

def read_actor_table(path):
    """({stable id: spawnable}, rows) of a CHIM actor table (maps/chim-actors.cca, tools/chim/actors.py): a row is
    spawnable when its base has a model text (an NPC or creature) or a levelled list (a levelled creature)."""
    from chim.actors import KEY_MASK, KINDS as ACTOR_TABLE_KINDS, read_table
    from room_item_census import stable_of_merged
    _head, cells, rows, bases, _text = read_table(Path(path).read_bytes())
    out = {}
    for _cell, first, n in cells:
        for row in rows[first:first + n]:
            base = bases[row['base']] if row['base'] < len(bases) else {}
            spawnable = bool(base.get('text')) or (base.get('kind') == ACTOR_TABLE_KINDS['LEVC'] and 'list' in base)
            ref = stable_of_merged(row['key'] & KEY_MASK)
            out[ref] = out.get(ref, False) or spawnable
    return out, len(rows)


def door_rows(path):
    """{stable id} of the references with a row in the image's door table (image/world-doors.json rows)."""
    from room_item_census import stable_of_merged
    doc = json.loads(Path(path).read_text(encoding='utf-8'))
    out = set()
    for row in doc.get('rows') or ():
        try:
            out.add(stable_of_merged(int(row['reference'])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def harvest_rows(id1):
    """{stable id} of the plants of every harvest catalogue of the image (id1/harvest-<map>.txt)."""
    from entity_tracker import harvest_refs
    from room_item_census import stable_of_merged
    out = set()
    for path in sorted(Path(id1).glob('harvest-*.txt')):
        try:
            out |= {stable_of_merged(n) for n in harvest_refs(path.read_bytes())}
        except (ValueError, IndexError, UnicodeDecodeError):
            continue
    return out


def usable_gaps(run, containers=None):
    """{stable id: [gap]} of the per-reference findings of the narrower censuses of RUN: the world item census (an item
    not drawn, aimed at or taken: world-item-census-full.json failures) and the container census (a container not drawn,
    aimed at or opened: container-census-full.json, or the file CONTAINERS: the same run counted again by a newer
    container census). Each gap is prefixed by its census."""
    run = Path(run)
    out = {}
    try:
        items = json.loads((run / 'world-item-census-full.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        items = {}
    for row in items.get('failures') or ():
        for gap in row.get('gaps') or ():
            out.setdefault(row['reference'], []).append('item census: ' + gap_text(gap))
    try:
        containers = json.loads(Path(containers or run / 'container-census-full.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        containers = {}
    for row in containers.get('containers') or ():
        for gap in (row.get('build') or {}).get('gaps') or ():
            out.setdefault(row['reference'], []).append('container census: ' + gap_text(gap))
    return out


def gap_text(text):
    """A census gap's text with its numbers taken out (one reason class per rule)."""
    text = re.sub(r'\(level \d+\)', '(level N)', text)
    text = re.sub(r'action \d+', 'action N', text)
    return re.sub(r'(Morrowind|Tribunal|Bloodmoon)\.esm', 'M.esm', text)


def interior_liquids(run, rooms):
    """{room number: (water faces, lava faces)} of the CHIM rooms of RUN (image/chim-interiors.json liquids), by their
    room map."""
    try:
        doc = json.loads((Path(run) / 'image' / 'chim-interiors.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    by_map = {}
    for r in doc.get('rooms') or ():
        liquids = r.get('liquids') or {}
        by_map[r.get('room')] = (int(liquids.get('water_faces') or 0), int(liquids.get('lava_faces') or 0))
    return {number: by_map[Path(room['map']).stem] for number, room in rooms.items()
            if Path(room['map']).stem in by_map}


def effect_tables(id1):
    """The engine's effect tables in an image's ID1 (CENSUS-EFFECT-TABLES-MISSED-72): {'smoke': {(cell x, cell y):
    [emitter position]} of world/smoke.aws, 'glow': {stable id} of world/glow.awg (its rows name the placement in the
    merged master's form), 'glow_on': aw_glow of the image's default-game.cfg is not 0, 'places': {stable id} of
    world/efxplace.dat (EFFECT-ACTIVATORS-DRAWN-72 step 3, the same form), 'efx_on': aw_efx not 0 (the engine's default
    on), 'smoke_rows', 'glow_rows', 'place_rows', 'place_kinds': {stable id: [the design of each of its placement rows:
    the effect kind | its variant << VARIANT_BITS]}, 'glow_frames': {stable id: [(width, first frame, frames) of each of its glow rows]}}. A table the image does
    not have is empty."""
    from room_item_census import stable_of_merged
    id1 = Path(id1)
    smoke, glow, places, place_kinds, glow_frames = {}, set(), set(), {}, {}
    raw = (id1 / SMOKE_PATH).read_bytes() if (id1 / SMOKE_PATH).is_file() else b''
    count = struct.unpack_from('<I', raw, 4)[0] if raw[:4] == b'AWS1' else 0
    for i in range(count):
        row = SMOKE_ROW.unpack_from(raw, 8 + i * SMOKE_ROW.size)
        smoke.setdefault((row[0], row[1]), []).append(row[2:5])
    raw = (id1 / GLOW_PATH).read_bytes() if (id1 / GLOW_PATH).is_file() else b''
    if raw[:4] == b'AWG1':
        for i in range(struct.unpack_from('<I', raw, 4)[0]):
            row = GLOW_ROW.unpack_from(raw, 8 + i * GLOW_ROW.size)
            glow_frames.setdefault(stable_of_merged(row[-1]), []).append((row[5], row[8], row[9]))
        glow = set(glow_frames)
    raw = (id1 / EFX_PLACES).read_bytes() if (id1 / EFX_PLACES).is_file() else b''
    if raw[:4] == b'AWXP':
        for i in range(struct.unpack_from('<I', raw, 4)[0]):
            row = PLACE_ROW.unpack_from(raw, 8 + i * PLACE_ROW.size)
            # the design of the row: its kind and its byte 19's variant (aw_efx_world.c efx_place_cell)
            place_kinds.setdefault(stable_of_merged(row[-1]), []).append(row[5] | row[8] << VARIANT_BITS)
        places = set(place_kinds)
    on = {'aw_glow': True, 'aw_efx': True}
    cfg = id1 / GAME_CFG
    if cfg.is_file():
        for line in cfg.read_text(encoding='latin-1').splitlines():
            words = line.split()
            if len(words) >= 2 and words[0] in on:
                on[words[0]] = words[1].strip('"') not in ('0', '0.0')
    return {'smoke': smoke, 'glow': glow, 'glow_on': on['aw_glow'], 'places': places, 'efx_on': on['aw_efx'],
            'smoke_rows': count, 'glow_rows': len(glow), 'place_rows': len(places), 'place_kinds': place_kinds,
            'glow_frames': glow_frames}


def smoke_row_at(p, smoke):
    """True when the smoke table SMOKE ({(cell x, cell y): [position]}) has an emitter at the outdoor placement P's own
    place (within SMOKE_MATCH units, in the exterior cell of its position)."""
    import math
    x, y, z = (float(v) for v in p['position'])
    rows = (smoke or {}).get((math.floor(x / 8192.0), math.floor(y / 8192.0)), ())
    return any(math.dist((x, y, z), row) <= SMOKE_MATCH for row in rows)


# ---------------------------------------------------------------- what the effect routes draw (CENSUS-EFFECT-ROW-DRAWS-NOTHING-72)

def sprite_texels(raw):
    """[texels of each frame] of a Quake sprite RAW (IDSP version 1, single frames: tools/effect_kinds.py
    sprite_frames), a texel any palette index but SPRITE_HOLE; None when RAW is no such sprite."""
    from effect_kinds import sprite_frames
    try:
        return [len(px) - px.count(SPRITE_HOLE) for _w, _h, px in sprite_frames(raw)]
    except (ValueError, struct.error):
        return None


def shown_verdict(texels, shown, what):
    """(verdict, why) of the frames SHOWN over a life (frame numbers; one past the sprite's count is drawn as its frame
    0) of WHAT, a sprite whose frames hold TEXELS texels each: DRAWS_ALL when each holds a texel, DRAWS_NONE when none
    does, else DRAWS_PART; WHY names the frames with no texel."""
    shown = sorted(set(shown))
    empty = [f for f in shown if not texels or not texels[f if 0 <= f < len(texels) else 0]]
    if not empty:
        return DRAWS_ALL, None
    why = "%s's frame%s %s hold%s no texel" % (what, 's' if len(empty) > 1 else '', ', '.join(map(str, empty)),
                                                  '' if len(empty) > 1 else 's')
    return (DRAWS_NONE if len(empty) == len(shown) else DRAWS_PART), why


def design_name(key):
    """The name of a design KEY (kind | variant << VARIANT_BITS): the kind's (AW_EfxKindName), and its variant when it
    is not 0."""
    kind, variant = key & ((1 << VARIANT_BITS) - 1), key >> VARIANT_BITS
    return EFX_KINDS.get(kind, 'kind %d' % kind) + (' variant %d' % variant if variant else '')


def efx_designs(id1):
    """({design key: (verdict, why)}, why no row is drawn or None): the effect rows' designs of the image ID1 as the
    engine takes them (aw_efx_rules.c AW_EfxParse: a table past a bound, or one design past its bounds, is refused
    whole; AW_EfxDesignOf: the first design of a kind and variant draws its rows), keyed kind | variant <<
    VARIANT_BITS (the kind alone for its own design), and what each shows over a life."""
    from effect_kinds import check_table, read_efx_table
    table, sprite = Path(id1) / EFX_TABLE, Path(id1) / EFX_SPRITE
    if not table.is_file() or not sprite.is_file():
        return {}, 'the image has no effect table (%s, %s)' % (EFX_TABLE, EFX_SPRITE)
    try:
        designs, frames = read_efx_table(table.read_bytes(), sprite.read_bytes())
    except (ValueError, struct.error) as exc:
        return {}, 'the engine refuses the effect table (%s)' % exc
    problems = check_table(designs, frames)
    for d in designs:
        if not (d['kind'] in EFX_KINDS and LOOK_PLUME <= d['look'] <= LOOK_RISING and d['frames'] >= 1 and
                d['frame0'] + d['frames'] <= len(frames) and d['count'] >= 1 and d['width'] > 0):
            problems.append('a design past its bounds (kind %d)' % d['kind'])
        elif d['look'] != LOOK_PLUME and not d['life_ms']:
            problems.append('a design without a life (kind %d)' % d['kind'])
    if problems:
        return {}, 'the engine refuses the effect table (%s)' % '; '.join(problems)
    texels = [len(px) - px.count(SPRITE_HOLE) for _w, _h, px in frames]
    out = {}
    for d in designs:
        key = d['kind'] | d['variant'] << VARIANT_BITS
        if key in out:
            continue
        shown = [d['frame0']] if d['look'] == LOOK_RISING else range(d['frame0'], d['frame0'] + d['frames'])
        out[key] = shown_verdict(texels, shown, 'the %s design' % design_name(key))
    return out, None


def efx_frame_texels(raw):
    """([texels of each frame], None) of a Quake sprite RAW as the engine's aw_efx_rules.c AW_EfxFrames takes it (IDSP
    version 1, 1 to EFX_FRAMES_MAX single frames, each side 1 to EFX_SIDE_MAX, at most EFX_BYTES_MAX bytes, none past
    the last frame), or (None, why it refuses it)."""
    def u32(at):
        return struct.unpack_from('<I', raw, at)[0]
    if len(raw) < IDSP_HEAD or raw[:4] != b'IDSP' or u32(4) != 1:
        return None, 'not the effect frames'
    frames = u32(24)
    if not 1 <= frames <= EFX_FRAMES_MAX or len(raw) > EFX_BYTES_MAX:
        return None, 'effect frames past their bounds'
    at, out = IDSP_HEAD, []
    for _ in range(frames):
        if len(raw) - at < IDSP_FRAME:
            return None, 'an effect frame past its bounds'
        kind, w, h = u32(at), u32(at + 12), u32(at + 16)
        at += IDSP_FRAME
        if kind != 0 or not 1 <= w <= EFX_SIDE_MAX or not 1 <= h <= EFX_SIDE_MAX or w * h > len(raw) - at:
            return None, 'an effect frame past its bounds'
        px = raw[at:at + w * h]
        out.append(len(px) - px.count(SPRITE_HOLE))
        at += w * h
    if at != len(raw):
        return None, 'the effect frames have trailing bytes'
    return out, None


def smoke_draws(raw):
    """(verdict, why) of the smoke table's sprite RAW (None: the image has none) as the engine draws it since v0.0.72
    (aw_atmos.c smoke_frames_load: the frames by AW_EfxFrames, at least SMOKE_FRAMES of them, else no puff at all), its
    frames 0 to SMOKE_FRAMES - 1 over a puff's life."""
    if raw is None:
        return DRAWS_NONE, 'the image has no smoke sprite (%s)' % SMOKE_SPRITE
    texels, why = efx_frame_texels(raw)
    if texels is None:
        return DRAWS_NONE, 'the engine refuses the smoke sprite (%s)' % why
    if len(texels) < SMOKE_FRAMES:
        return DRAWS_NONE, 'the smoke sprite has %d frame%s, fewer than the %d a puff needs (the engine draws no puff)' % (
            len(texels), '' if len(texels) == 1 else 's', SMOKE_FRAMES)
    return shown_verdict(texels, range(SMOKE_FRAMES), 'the smoke sprite')


def effect_draws(id1):
    """What the engine draws of the image ID1's effect routes over the life a row emits: {'efx': efx_designs, 'smoke':
    smoke_draws of the smoke table's sprite, 'glow': [texels of each frame] of the glow's sprite, or None}."""
    id1 = Path(id1)
    path = id1 / SMOKE_SPRITE
    smoke = smoke_draws(path.read_bytes() if path.is_file() else None)
    path = id1 / GLOW_SPRITE
    return {'efx': efx_designs(id1), 'smoke': smoke,
            'glow': sprite_texels(path.read_bytes()) if path.is_file() else None}


def kind_draws(kind, efx):
    """(verdict, why) of an effect row of the design KIND (a design key: the kind alone for its own design), EFX:
    efx_designs."""
    kinds, why = efx
    if why:
        return DRAWS_NONE, why
    if kind not in kinds:
        return DRAWS_NONE, 'no design of its kind (%s) in the effect table' % design_name(kind)
    return kinds[kind]


def glow_draws(row, texels):
    """(verdict, why) of a glow table row ROW (width, first frame, frames) drawn with the glow sprite's TEXELS."""
    width, frame0, frames = row
    if texels is None:
        return DRAWS_NONE, 'the image has no glow sprite (%s)' % GLOW_SPRITE
    if not width or not frames:
        return DRAWS_NONE, 'its glow row has no width or no frames (the engine skips it)'
    return shown_verdict(texels, range(frame0, frame0 + frames), 'the glow sprite')


def combined(draws):
    """(verdict, why) of a reference's rows DRAWS [(verdict, why)]: DRAWS_NONE when no row draws, DRAWS_ALL when every
    row draws its whole life, else DRAWS_PART; WHY the first reason given."""
    verdicts = {v for v, _ in draws}
    why = next((w for v, w in draws if v != DRAWS_ALL), None)
    if not verdicts or verdicts == {DRAWS_NONE}:
        return DRAWS_NONE, why or 'no row'
    return (DRAWS_ALL, None) if verdicts == {DRAWS_ALL} else (DRAWS_PART, why)


# ---------------------------------------------------------------- the placed models' emitters

def emitter_text(routes):
    """The words of a missing reference's emitter rows that are drawn without its model (ROUTES)."""
    return 'its emitter drawn as an effect row' if list(routes) == [EFFECT_ROW] else \
        'its emitter drawn by the ' + ' and the '.join(sorted(routes))


def placement_frame(ref):
    """{'rotation_radians', 'scale'} of a CELL reference REF (its DATA's rotation, its XSCL), as
    prepare_scenery.reference_rotation and particle_emitters.smoke_table place a model's emitters."""
    data = ref.get('DATA', b'')
    rotation = [round(v, 6) for v in struct.unpack_from('<3f', data, 12)] if len(data) == 24 else [0.0, 0.0, 0.0]
    scale = struct.unpack('<f', ref['XSCL'][:4])[0] if len(ref.get('XSCL', b'')) >= 4 else 1.0
    return {'rotation_radians': rotation, 'scale': round(float(scale), 6)}


def _model_effects_one(task):
    """(model, [(kind, point, particle texture)], its texture moves) of one task (model, its normalised mesh path, its
    source), read as particle_emitters.smoke_table reads a placed model: the emitters of EMITTER_KINDS and FLAME_KINDS,
    and whether its file names a texture controller (TEXTURE_MARKS)."""
    model, mesh, source = task
    import particle_emitters as pe
    raw = pe._read(source)
    moves = any(mark in raw for mark in TEXTURE_MARKS)
    if pe._PARTICLE_MARK not in raw:
        return model, [], moves
    from prepare_scenery import nif_reader
    return model, [(kind, tuple(point), row.get('texture', '')) for kind, point, row in pe.emitter_points(
        raw, nif_reader(), EMITTER_KINDS + FLAME_KINDS, mesh)], moves


def model_effects(data_files, models, jobs=None, clear=None):
    """({model: [(emitter kind, (x, y, z) in the model's frame)]}, {model whose texture moves}) of the placed MODELS
    (the records' model paths): the models that carry a particle emitter of EMITTER_KINDS or FLAME_KINDS, read from the
    user's game data with the builder's own reader (tools/particle_emitters.py emitter_points: the emitter node's place
    under the scenery root rule; only a model whose bytes name a particle controller is parsed), and the models whose
    file names a texture controller, on the worker pool. An emitter whose particle texture has no visible texel is left
    out, as the smoke table leaves it out and the game draws nothing of it (particle_emitters.texture_colour's CLEAR;
    CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72); CLEAR, a dict when given, gets {model: emitters left out}."""
    from build_jobs import resolve_jobs
    from build_parallel import ordered_map
    from mwad.audit import normpath
    from mwad.paths import resolve_data_files
    import particle_emitters as pe
    _, files = pe._sources(resolve_data_files(Path(data_files)))
    tasks = [(m, normpath('meshes/' + m), files[normpath('meshes/' + m)]) for m in sorted({m for m in models if m})
             if normpath('meshes/' + m) in files]
    emitters, moving, invisible = {}, set(), {}
    for model, points, moves in ordered_map(_model_effects_one, tasks, resolve_jobs(jobs)):
        kept = []
        for kind, point, texture in points:
            if texture not in invisible:
                invisible[texture] = bool(texture) and pe.texture_colour(files, texture, clear=None) is None
            if invisible[texture]:
                if clear is not None:
                    clear[model] = clear.get(model, 0) + 1
                continue
            kept.append((kind, point))
        if kept:
            emitters[model] = kept
        if moves:
            moving.add(model)
    return emitters, moving


def model_emitters(data_files, models, jobs=None):
    """{model: [(emitter kind, point)]} of model_effects."""
    return model_effects(data_files, models, jobs)[0]


def emitter_place(p, local):
    """The original-unit place of the model-frame point LOCAL of the placement P (its position, rotation and scale), as
    particle_emitters.smoke_table places an emitter's row."""
    import numpy as np
    from prepare_scenery import reference_rotation
    rotation = reference_rotation({'rotation_radians': p.get('rotation') or [0.0, 0.0, 0.0]})
    return tuple(float(v) for v in rotation @ np.array(local, dtype=float) * float(p.get('scale') or 1.0) +
                 np.array([float(v) for v in p['position']]))


def smoke_kinds_at(p, run):
    """The emitter kinds of the outdoor placement P that the smoke table rows at their own place: its model's smoke and
    steam emitters (RUN['model_emitters']) placed by P as particle_emitters.smoke_table places them, each with a row
    within SMOKE_MATCH units in P's exterior cell or the cell of the emitter's place. Without the models' emitters (a
    run read without the game data), only an effect activator that no other route carries, by a row at its own origin
    (smoke_row_at): a row there cannot be told to be its own, so a model drawn by another route (a waterfall beside a
    steam emitter) is not credited with it."""
    import math
    emitters, smoke = run.get('model_emitters'), run.get('smoke') or {}
    if not p.get('position'):
        return set()
    if emitters is None:
        return {'smoke'} if not p.get('routes') and effect_activator(p) and smoke_row_at(p, smoke) else set()
    found = set()
    for kind, local in emitters.get(p.get('model') or '', ()):
        if kind not in SMOKE_KINDS or kind in found:
            continue
        at = emitter_place(p, local)
        cells = {(math.floor(at[0] / 8192.0), math.floor(at[1] / 8192.0))}
        if p.get('grid'):
            cells.add(tuple(p['grid']))
        if any(math.dist(at, row) <= SMOKE_MATCH for cell in cells for row in smoke.get(cell, ())):
            found.add(kind)
    return found


def undrawn_emitters(p, run):
    """The kinds of the particle emitters of P's model that no route of the build draws (sorted): none when its routes
    hold an effect row, an effect placement or a glow row (one design stands for the object's whole effect), else every
    kind the smoke table does not row at its place; [] without the models' emitters."""
    emitters = run.get('model_emitters')
    if emitters is None or set(p['routes']) & WHOLE_EFFECT_ROUTES:
        return []
    kinds = {k for k, _ in emitters.get(p.get('model') or '', ()) if k in EMITTER_KINDS}    # the flames: their own rows
    return sorted(kinds - set(p.get('smoke_kinds') or ()))


def _effect_row():
    return {'placed': 0, 'rooms': 0, 'outdoors': 0, 'drawn': 0, 'drawn_rooms': 0, 'drawn_outdoors': 0, 'off': 0,
            'routes': Counter(), 'not_drawn': Counter()}


def world_effects(refs, run):
    """The world effects by kind (WORLD-EFFECTS-PARITY-TABLE-72), from the references judge() has judged and RUN
    (run_routes with the models' effects, model_effects): {key: {'placed', 'rooms', 'outdoors' (placements whose model
    carries the kind), 'drawn', 'drawn_rooms', 'drawn_outdoors' (of them, the ones a route draws by default; None for a
    kind this count does not read, UNCOUNTED), 'off' (carried by a route the image's configuration switches off),
    'routes': {route: placements it draws}, 'not_drawn': [[model, placements]] (the most placed, at most 3)}} in
    WORLD_EFFECTS order. None for a run read without the game data (no models' effects).

    A kind of a placement is drawn when a route the image has on carries its effect: an effect row, an effect placement
    or a glow row draws the object's whole effect (one design for it, as judge() counts it); the smoke table the smoke
    and steam it rows at their emitters' place (smoke_kinds_at). A placement left out whose emitters' rows are drawn
    (judge(): 'emitter_routes') counts by those rows. The textures' row counts a placement drawn when it is in the
    build."""
    emitters, moving = run.get('model_emitters'), run.get('model_textures')
    if emitters is None or moving is None:
        return None
    facts = run.get('facts') or {}
    glow_on, efx_on = facts.get('glow_on', True), facts.get('efx_on', True)
    glow_refs = set(run.get('glow_refs') or ())
    glow_models = {p.get('model') for p in refs if p['reference'] in glow_refs and p.get('model')}
    efx_kinds = run.get('efx_kinds') or {}
    row_of = {kind: key for key, _name, kinds in WORLD_EFFECTS for kind in kinds}
    out = {key: _effect_row() for key, _name, _kinds in WORLD_EFFECTS}

    def count(key, p, side, by):
        row = out[key]
        row['placed'] += 1
        row[side] += 1
        if by is None:
            row['not_drawn'][p.get('model') or p['id']] += 1
            return
        row['drawn'] += 1
        row['drawn_' + side] += 1
        for route in by:
            row['routes'][route] += 1

    for p in refs:
        model = p.get('model') or ''
        side = 'rooms' if side_of(p) == 'interior' else 'outdoors'
        routes = set(p['routes']) | set(p.get('emitter_routes') or ())
        on = {r for r in routes if not (r == GLOW_TABLE and not glow_on) and
              not (r in (EFFECT_ROW, EFFECT_TABLE) and not efx_on)}
        if model and model in moving:
            drawn_by = sorted(set(p['routes']) - EFFECT_ROUTES)     # the routes that draw its model (and its texture)
            count('textures', p, side, drawn_by if p['state'] == 'in build' and drawn_by else None)
        if p['reference'] in glow_refs or (model and model in glow_models):
            count('glow', p, side, [GLOW_TABLE] if GLOW_TABLE in on else None)
            out['glow']['off'] += GLOW_TABLE in routes and GLOW_TABLE not in on
            continue
        keys = {row_of[k] for k, _ in emitters.get(model, ()) if k in row_of} or \
            {EFX_ROW_OF[k] for k in efx_kinds.get(p['reference'], ()) if k in EFX_ROW_OF}
        whole = sorted(on & WHOLE_EFFECT_ROUTES)
        smoked = {row_of[k] for k in p.get('smoke_kinds') or () if k in row_of} if SMOKE_TABLE in on else set()
        for key in sorted(keys):
            if key in UNCOUNTED:
                count(key, p, side, None)
            else:
                count(key, p, side, whole or ([SMOKE_TABLE] if key in smoked else None))
                out[key]['off'] += bool(routes & WHOLE_EFFECT_ROUTES and not whole and key not in smoked)
    for key, row in out.items():
        if key in UNCOUNTED and key != 'textures':      # the textures' drawn count is read, their motion is not
            row['drawn'] = row['drawn_rooms'] = row['drawn_outdoors'] = None
            row['not_drawn'] = Counter()
        row['routes'] = dict(sorted(row['routes'].items()))
        row['not_drawn'] = [[m, n] for m, n in row['not_drawn'].most_common(3)]
    return out


def position_key(position):
    """A placement position (Morrowind units, the float32 the master stores) as the light routes match it."""
    return tuple(round(float(v), 1) for v in position[:3])


def room_index_lights(paths):
    """[(folded cell, [stable references], [position keys], lights)] of the room scenery indexes PATHS: the lights of
    each index's "lighting" (the room light bake's input), each named by the index's own light reference at the same
    position (a room stage may move its whole cell, as the Vivec rooms are: the lights and the references move
    together); a light no reference of the index stands at is kept by its position. One pool task (the indexes are
    large: about 330 MB for the 1,261 rooms of a whole world)."""
    from room_item_census import stable_of_merged
    out = []
    for path in paths:
        try:
            doc = json.loads(Path(path).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        lights = (doc.get('lighting') or {}).get('lights')
        if not isinstance(lights, list) or not doc.get('cell'):
            continue
        at = {}
        for r in doc.get('references') or ():
            if r.get('type') == 'LIGH' and len(r.get('position') or ()) >= 3 and 'number' in r:
                at.setdefault(position_key(r['position']), []).append(stable_of_merged(r['number']))
        refs, keys, samples = [], [], []
        for light in lights:
            if len(light.get('position') or ()) < 3:
                continue
            key = position_key(light['position'])
            if key in at:
                refs += at[key]
                if len(samples) < 3:
                    samples.append((at[key][0], key))
            else:
                keys.append(key)
        # the lights no reference of the index names (a light with no model is not in a scenery export) are matched by
        # position, moved back by the index's own offset (samples: named lights with their index positions)
        out.append((str(doc['cell']).casefold(), refs, keys, samples, len(lights)))
    return out


def lamp_rows(path):
    """{(cell x, cell y): {position key}} of the image's light source table (id1/world/lamps.awl,
    light_sources.lamp_table: 'AWL1', u32 count, rows of LAMP_ROW)."""
    from light_sources import LAMP_ROW
    raw = Path(path).read_bytes()
    if raw[:4] != b'AWL1':
        raise ValueError('%s: not a light source table' % path)
    count = struct.unpack_from('<I', raw, 4)[0]
    out = {}
    for k in range(count):
        cx, cy, x, y, z, _radius, _cls, _colour = LAMP_ROW.unpack_from(raw, 8 + k * LAMP_ROW.size)
        out.setdefault((cx, cy), set()).add(position_key((x, y, z)))
    return out


def light_bakes(run, jobs=None):
    """The light routes of RUN (the per-light table's run side): {'room_refs': {stable reference} of the lights every
    room light bake uses, 'rooms': {folded cell: [(position keys, samples)]} of the lights a bake uses that no
    reference of its index names, per index (judge() moves them back by the index's offset: room_positions),
    'room_lights': {folded cell: lights in its bakes} (a room read: its cell is a key), 'lamps': {(cell x, cell y):
    {position key}} of the lamp table or None when the image has none, 'room_indexes': how many room indexes were
    read}."""
    from build_jobs import resolve_jobs
    from build_parallel import ordered_map
    run = Path(run)
    paths = sorted({str(p) for pattern in ROOM_INDEXES for p in run.glob(pattern)})
    jobs = max(1, min(resolve_jobs(jobs), len(paths) or 1))
    size = max(1, -(-len(paths) // (4 * jobs)))
    groups = [paths[k:k + size] for k in range(0, len(paths), size)]
    room_refs, rooms, room_lights = set(), {}, Counter()
    # largest first by the bytes of a group's indexes (the parse is the work)
    sizes = {p: Path(p).stat().st_size for p in paths}
    for found in (ordered_map(room_index_lights, groups, jobs, cost=lambda g: sum(sizes[p] for p in g))
                  if groups else ()):
        for cell, refs, keys, samples, count in found:
            room_refs.update(refs)
            rooms.setdefault(cell, []).append((keys, samples))
            room_lights[cell] += count
    lamps_path = run / 'image' / 'boot' / 'id1' / LAMPS
    return {'room_refs': room_refs, 'rooms': rooms, 'room_lights': dict(room_lights),
            'lamps': lamp_rows(lamps_path) if lamps_path.is_file() else None, 'room_indexes': len(paths)}


def room_positions(lights, refs):
    """{folded cell: {position key}} of the lights the room bakes use that no index reference names, moved back to the
    masters' positions by each index's own offset (a named light of the same index: its index position less its placed
    position; none named: as they stand). REFS: the census references (their placed positions)."""
    placed = {p['reference']: p['position'] for p in refs if p['kind'] == 'light' and p.get('position')}
    out = {}
    for cell, entries in (lights.get('rooms') or {}).items():
        keys = out.setdefault(cell, set())
        for found, samples in entries:
            offset = (0.0, 0.0, 0.0)
            for ref, at in samples:
                if ref in placed:
                    offset = tuple(a - b for a, b in zip(at, placed[ref]))
                    break
            keys.update(position_key([k[i] - offset[i] for i in range(3)]) for k in found)
    return out


def light_route(p, lights):
    """The bake that lights with the placed light P (a light record placement), or None: its room's light bake
    (interior; by reference, else by cell and position within 0.2 units, after room_positions), the lamp table
    (exterior; by grid cell and position)."""
    if not lights or not p.get('position'):
        return None
    key = position_key(p['position'])
    if side_of(p) == 'interior':
        if p['reference'] in lights.get('room_refs', ()):
            return ROOM_LIGHT
        near = (lights.get('room_keys') or {}).get(p['cell'].casefold(), ())
        return ROOM_LIGHT if key in near or any(all(abs(a - b) <= 0.2 for a, b in zip(k, key)) for k in near) \
            else None
    if p['grid'] and lights.get('lamps') is not None and key in lights['lamps'].get(tuple(p['grid']), ()):
        return LAMP_TABLE
    return None


def chim_worlds(run, args):
    """The CHIM world store folders the image step of RUN names (ARGS: room_item_census.image_step_args), in the order
    room_item_census.run_sources reads their pieces: the island, the layer worlds, Solstheim."""
    worlds = [v for v in args.get('--chim-world') or [str(Path(run) / 'chim-world')] if (Path(v) / 'chim').is_dir()]
    worlds += [v.split('=', 1)[1] for v in args.get('--chim-layer-world') or () if '=' in v]
    worlds += list(args.get('--chim-sol-world') or ())
    return [w for w in worlds if Path(w).is_dir()]


def pool_cell(pool):
    """The source cell 'x,y' of a lava pool (world units) as the frame's lava section counts it (chim.build
    lava_section: the cell of its hull's centroid)."""
    import math
    import lava
    x, y = lava.polygon_centroid(pool['hull'])
    return '%d,%d' % (math.floor(x / 8192), math.floor(y / 8192))


def area_tables(worlds):
    """The source stage tables of the areas of every CHIM world store of WORLDS (each store's receipt 'areas', their
    <store>/work/<area>/ folders): {'pools': {stable id: [store/area of each frame that carves it]}, 'emitters':
    {stable id: marker kind}, 'liquid': the terrain liquid check: the pools by source cell summed over the areas against
    the store receipts' 'lava' cells (the frames' lava sections), and the areas whose pool table is not in the run}."""
    from room_item_census import stable_of_merged
    pools, emitters = {}, {}
    by_cell, receipt_cells = Counter(), Counter()
    modes, without, areas = set(), [], 0
    for world in worlds:
        world = Path(world)
        try:
            receipt = json.loads((world / STORE_RECEIPT).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        lava = receipt.get('lava') or {}
        if lava.get('mode'):
            modes.add(lava['mode'])
        for cell, n in (lava.get('cells') or {}).items():
            receipt_cells['%s %s' % (world.name, cell)] += int(n)
        for area in receipt.get('areas') or ():
            areas += 1
            folder = world / 'work' / str(area)
            try:
                doc = json.loads((folder / AREA_POOLS).read_text(encoding='utf-8'))
            except (OSError, ValueError):
                without.append('%s/%s' % (world.name, area))
                doc = {}
            for pool in doc.get('pools') or ():
                if pool.get('reference') is None:
                    continue
                pools.setdefault(stable_of_merged(pool['reference']), []).append('%s/%s' % (world.name, area))
                by_cell['%s %s' % (world.name, pool_cell(pool))] += 1
            try:
                rows = json.loads((folder / AREA_EMITTERS).read_text(encoding='utf-8')).get('emitters') or ()
            except (OSError, ValueError):
                rows = ()
            for row in rows:
                if isinstance(row.get('reference'), int):
                    emitters.setdefault(stable_of_merged(row['reference']), row.get('kind'))
    differ = sorted('%s: %d in the receipt, %d in the area tables' % (c, receipt_cells[c], by_cell[c])
                    for c in set(receipt_cells) | set(by_cell) if receipt_cells[c] != by_cell[c])
    liquid = {'modes': sorted(modes), 'areas': areas, 'areas_without_pool_table': len(without),
              'areas_without_pool_table_examples': without[:EXAMPLES], 'pools': len(pools),
              'frame_pools': sum(by_cell.values()), 'receipt_pools': sum(receipt_cells.values()),
              'cells': len({c.split(' ', 1)[1] for c in by_cell}), 'cells_differ': differ[:20],
              'checked': not differ}
    return {'pools': pools, 'emitters': emitters, 'liquid': liquid}


def room_stores(run, args):
    """{store name: folder holding rooms/} of RUN's CHIM room stores, in the order room_item_census.run_sources reads
    the room records from (the image step's --chim-interiors folders in ARGS, the run's chim-interiors, the image's
    own), the first folder of a name kept."""
    import room_item_census as ric
    run = Path(run)
    stores = {}
    folders = [Path(f) for f in (args or {}).get('--chim-interiors') or ()] + [run / 'chim-interiors']
    for folder in folders:
        for store in (sorted(folder.iterdir()) if folder.is_dir() else ()):
            if (store / 'rooms').is_dir():
                stores.setdefault(store.name, store)
    id1 = run / ric.IMAGE_ID1
    for store in (sorted(id1.iterdir()) if id1.is_dir() else ()):
        if (store / 'rooms').is_dir():
            stores.setdefault(store.name, store)
    return stores


def room_parts(run, sources):
    """{stable id: {(store, room record, part number)}} of every object a CHIM room cuts into moving parts
    (tools/object_movers.py cut_room: one placement per part, numbered from MOVER_BASE, the room's track file
    <store>/rooms/<room>.awt naming each part's object reference), for the parts the room's record places
    (SOURCES: room_item_census.run_sources; CENSUS-MOVER-PARTS-MISSED-72)."""
    import room_item_census as ric
    from object_movers import read_room_track_file
    stores = room_stores(run, sources.get('args') or {})
    out = {}
    for number, room in sources['rooms'].items():
        placed = sources['room_placements'].get(number)
        if not room.get('record') or not placed:
            continue
        store, name = room['record']
        path = stores[store] / 'rooms' / (name + TRACK_SUFFIX) if store in stores else None
        if path is None or not path.is_file():
            continue
        for part, reference, _mover, _flags in read_room_track_file(path.read_bytes())['rows']:
            if ric.stable_of_merged(part) in placed:
                out.setdefault(ric.stable_of_merged(reference), set()).add((store, name, part))
    return out


def run_routes(run, jobs=None, log=None, containers=None):
    """Everything judge() reads of a finished build RUN: {'routes': {stable id: {route}}, 'unspawnable': {stable id},
    'masters_built', 'rooms': {room number: 'chim' | 'bsp'}, 'doors', 'usable' (CONTAINERS: usable_gaps), 'water',
    'emitters': {stable id: marker kind} (the areas' emitter tables), 'facts'}."""
    import room_item_census as ric
    run = Path(run)
    id1 = run / ric.IMAGE_ID1
    sources = ric.run_sources(run, jobs=jobs, log=log)
    routes = {}

    def add(refs, route):
        for ref in refs:
            routes.setdefault(ref, set()).add(route)
    add(sources['pieces'], 'CHIM piece')
    for refs in sources['room_placements'].values():
        add(refs, 'room placement')
    parts = room_parts(run, sources)
    add(parts, ROOM_PARTS)
    for room in sources['rooms'].values():
        # a room's effect rows (aw_efx entities, EFFECT-ACTIVATORS-DRAWN-72) are an effect route of their own; every
        # other entity carrying the reference is a map entity
        ents = room['entities']
        add([r for r, classes in ents.items() if EFFECT_CLASS in classes], EFFECT_ROW)
        add([r for r, classes in ents.items() if any(c != EFFECT_CLASS for c in classes)], 'map entity')
    add(sources['outdoors'], 'map entity')
    for rows in sources['placed'].values():
        add(rows, 'placed list')
    actors, actor_rows = ({}, 0)
    if (id1 / 'maps' / 'chim-actors.cca').is_file():
        actors, actor_rows = read_actor_table(id1 / 'maps' / 'chim-actors.cca')
    add([r for r, ok in actors.items() if ok], 'actor table')
    doors = door_rows(run / 'image' / 'world-doors.json') if (run / 'image' / 'world-doors.json').is_file() else set()
    add(doors, 'door table')
    add(harvest_rows(id1), 'harvest catalogue')
    tables = area_tables(chim_worlds(run, sources.get('args') or ric.image_step_args(run)))
    add(tables['pools'], TERRAIN_LIQUID)
    effects = effect_tables(id1)
    add(effects['glow'], GLOW_TABLE)
    add(effects['places'], EFFECT_TABLE)
    usable = usable_gaps(run, containers)
    # CENSUS-EFFECT-ROW-DRAWS-NOTHING-72: an effect route carries a reference only when what the engine draws of its
    # rows holds texels over the life a row emits: no texel = no route (said why), part of the life = a usable gap
    draws = effect_draws(id1)
    row_kinds = {}
    for room in sources['rooms'].values():
        for reference, kinds in (room.get('efx') or {}).items():
            row_kinds.setdefault(reference, []).extend(kinds)
    rows_by_route = (
        (EFFECT_ROW, {r: [kind_draws(k, draws['efx']) for k in row_kinds.get(r) or [0]]
                      for r, route in routes.items() if EFFECT_ROW in route}),
        (EFFECT_TABLE, {r: [kind_draws(k, draws['efx']) for k in kinds] for r, kinds in effects['place_kinds'].items()}),
        (GLOW_TABLE, {r: [glow_draws(row, draws['glow']) for row in rows] for r, rows in effects['glow_frames'].items()}))
    dead, dead_counts = {}, Counter()
    for route, by_ref in rows_by_route:
        for reference, verdicts in by_ref.items():
            verdict, why = combined(verdicts)
            if verdict == DRAWS_PART:
                usable.setdefault(reference, []).append(DRAWS_PART_TEXT % (route, why))
            elif verdict == DRAWS_NONE:
                dead.setdefault(reference, []).append('%s: %s' % (route, why))
                dead_counts[route] += 1
                if reference in routes:
                    routes[reference].discard(route)
                    if not routes[reference]:
                        del routes[reference]
    if not effects['glow_on']:
        for reference in [r for r, route in routes.items() if GLOW_TABLE in route]:
            usable.setdefault(reference, []).append(GLOW_OFF)
    if not effects['efx_on']:
        for reference in [r for r, route in routes.items() if route & {EFFECT_ROW, EFFECT_TABLE}]:
            usable.setdefault(reference, []).append(EFX_OFF)
    lights = light_bakes(run, jobs)
    dressing = fine_dressing(run)
    facts = {'table': sources['table'], 'stores': sources['stores'], 'rooms': len(sources['rooms']),
             'rooms_with_records': len(sources['room_placements']), 'pieces': len(sources['pieces']),
             'room_part_objects': len(parts), 'room_parts': sum(len(v) for v in parts.values()),
             'actor_rows': actor_rows, 'door_rows': len(doors), 'room_light_indexes': lights['room_indexes'],
             'room_light_cells': len(lights['rooms']), 'room_lights': sum(lights['room_lights'].values()),
             'room_lights_by_reference': len(lights['room_refs']),
             'lamp_rows': None if lights['lamps'] is None else sum(len(v) for v in lights['lamps'].values()),
             'terrain_liquid': tables['liquid'],
             'emitter_rows': dict(Counter(tables['emitters'].values()).most_common()),
             'smoke_rows': effects['smoke_rows'], 'glow_rows': effects['glow_rows'], 'glow_on': effects['glow_on'],
             'effect_place_rows': effects['place_rows'], 'efx_on': effects['efx_on'],
             'effect_row_references': sum(1 for route in routes.values() if EFFECT_ROW in route),
             # what each effect route draws over a row's life (all, part, none) and the references whose rows draw nothing
             'effect_draws': {'efx': {design_name(k): v for k, (v, _why) in sorted(draws['efx'][0].items())},
                              'efx_why': draws['efx'][1], 'smoke': draws['smoke'][0], 'smoke_why': draws['smoke'][1],
                              'glow_frames': None if draws['glow'] is None else len(draws['glow'])},
             'effect_rows_dead': dict(sorted(dead_counts.items()))}
    return {'routes': routes, 'unspawnable': {r for r, ok in actors.items() if not ok},
            'masters_built': set(sources['masters_built']),
            'rooms': {n: r['kind'] for n, r in sources['rooms'].items()}, 'doors': doors,
            'usable': usable, 'liquids': interior_liquids(run, sources['rooms']), 'lights': lights,
            'dressing': dressing, 'emitters': tables['emitters'], 'smoke': effects['smoke'],
            'smoke_draws': draws['smoke'], 'dead_effects': dead, 'facts': facts,
            # the kinds of each reference's effect rows and placements (their designs' kinds), the glow table's
            # references (world_effects)
            'efx_kinds': {r: [k & ((1 << VARIANT_BITS) - 1) for k in row_kinds.get(r, []) +
                              effects['place_kinds'].get(r, [])]
                          for r in set(row_kinds) | set(effects['place_kinds'])},
            'glow_refs': set(effects['glow'])}


DRESSING_REPORT = 'chim-interiors/fine-dressing.json'      # tools/chim/room_dressing.py REPORT, in the CHIM rooms stage
TYPE_RECORD = re.compile(r't\d$')                           # chim.interior TYPE_SUFFIX: another type's record of a room


def fine_dressing(run):
    """The CHIM rooms stage's fine dressing report of RUN (tools/chim/room_dressing.py, WORLD-OBJECT-PARITY-SWEEP-72), or
    None for a run without one: {'method', 'refs': {stable id: (room record, its Fast RAM class, carried)}, 'summary':
    the method's counts by the class each room had without its dressing (another type's record of a room counted
    once, by its room's default record)}."""
    from room_item_census import stable_of_merged
    try:
        doc = json.loads((Path(run) / DRESSING_REPORT).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    records = doc.get('records') or {}
    refs, classes = {}, {}
    for name, row in sorted(records.items()):
        if TYPE_RECORD.search(name) and name[:-2] in records:
            continue
        cls = row.get('class') or 'not measured'
        carried = set(row.get('carried') or ())
        for number in row.get('candidates') or ():
            try:
                refs[stable_of_merged(int(number))] = (name, cls, number in carried)
            except (TypeError, ValueError):
                continue
        c = classes.setdefault(cls, {'rooms': 0, 'candidates': 0, 'carried': 0, 'left out': 0, 'class moved': 0})
        c['rooms'] += 1
        c['candidates'] += len(row.get('candidates') or ())
        c['carried'] += len(carried)
        c['left out'] += len(row.get('left_out') or ())
        c['class moved'] += int(bool(row.get('class_after')) and row.get('class_after') != row.get('class'))
    summary = {'method': doc.get('method'), 'status': doc.get('status'), 'candidates': doc.get('candidates'),
               'carried': doc.get('carried'), 'left_out': doc.get('left_out'), 'by_class': classes,
               'moved': list(doc.get('moved') or ())}
    return {'method': doc.get('method'), 'refs': refs, 'summary': summary}


def dressing_reason(p, run):
    """The reason class of a fine dressing reference no route carries, by the CHIM rooms stage's method (fine_dressing),
    or None when the stage's report does not name it (an older run, a room the stage does not make)."""
    dressing = run.get('dressing')
    entry = (dressing or {}).get('refs', {}).get(p['reference'])
    if entry is None:
        return None
    _record, cls, carried = entry
    if dressing['method'] == 'deferred':
        return 'interior fine dressing: left out (method deferred)'
    if carried:
        return 'interior fine dressing: carried by the CHIM rooms stage, but in no room record of the image'
    return 'interior fine dressing: left out by its room\'s budget (a %s room)' % cls


# ---------------------------------------------------------------------------------------------------- the judgement

def cell_name(p):
    if p['interior'] or not p['grid']:
        return p['cell']
    return '%s (%d,%d)' % (p['cell'], *p['grid']) if p['cell'] else '%d,%d' % tuple(p['grid'])


def side_of(p):
    return 'interior' if p['interior'] and not p['presented'] else 'exterior'


def draws_nothing(p):
    """Why the original draws nothing of the reference P, or None: an editor marker, or no model where the kind is
    drawn by its model."""
    from mwad.markers import is_hidden_marker
    model = (p.get('model') or '').replace('\\', '/').casefold()
    if is_hidden_marker(p['id']) or MARKER_MODEL.search(model):
        return 'editor marker'
    if not model and p['kind'] in MODEL_KINDS:
        return 'no model in the original'
    if not model and p['kind'] == 'light' and (p.get('light') or {}).get('class') == 'off':
        return 'a light with no model that is off in the original (it gives no light)'
    return None


def interior_rule(p):
    """The interior converter's rule for the reference P (mwad.interior.omission_reason), or None."""
    from mwad.interior import omission_reason
    try:
        return omission_reason({'number': p['reference'], 'id': p['id'], 'type': p['tag'], 'model': p['model']})
    except (KeyError, TypeError):
        return None


def judge(refs, run):
    """Every reference of REFS gets 'state', 'routes' and, missing, 'reason'; in build, 'usable' (its gaps). RUN:
    run_routes. Returns the counts of the run's tables that were read."""
    from ref_identity import file_index
    routes, rooms = run['routes'], run['rooms']
    if run.get('lights'):
        run['lights']['room_keys'] = room_positions(run['lights'], refs)
    carried_cells, carried_models = set(), set()
    for p in refs:
        if p['reference'] in routes:
            carried_cells.add((p['interior'] and not p['presented'], cell_name(p) if p['interior'] else
                               tuple(p['grid'] or ())))
            carried_models.add((p.get('model') or '').casefold())
    for p in refs:
        p['routes'] = sorted(routes.get(p['reference'], ()))
        p.pop('reason', None)
        p.pop('usable', None)
        p.pop('emitter_row', None)
        p.pop('emitter_routes', None)
        p.pop('smoke_kinds', None)
        smoke_gap = None
        if side_of(p) == 'exterior':
            # CENSUS-EFFECT-ROW-DRAWS-NOTHING-72: the smoke table rows a model's smoke and steam emitters at their own
            # place (particle_emitters.smoke_table); it carries them when its sprite draws over a puff's life
            kinds = smoke_kinds_at(p, run)
            verdict, why = run.get('smoke_draws') or (DRAWS_NONE, 'the smoke sprite was not read')
            if kinds and verdict != DRAWS_NONE:
                p['smoke_kinds'] = sorted(kinds)
                p['routes'] = sorted(set(p['routes']) | {SMOKE_TABLE})
                if verdict == DRAWS_PART:
                    smoke_gap = DRAWS_PART_TEXT % (SMOKE_TABLE, why)
        if p['routes'] and set(p['routes']) <= EMITTER_ROUTES and (sheet_model(p) or not effect_activator(p)):
            # EFFECT-ACTIVATORS-DRAWN-72: an emitter's rows alone (a lava vent's smoke, a pipe's steam, a chimney's
            # smoke): the original draws the model, which no route carries; it stays missing with the model's reason
            p['emitter_row'] = emitter_text(p['routes'])
            p['emitter_routes'] = p['routes']                 # its particles stay drawn (world_effects)
            p['routes'] = []
        if p['kind'] == 'light':
            # the per-light table: the bake that lights with it, for every light; a light source with no model has no
            # other route
            p['bake'] = light_route(p, run.get('lights'))
            if not p['routes'] and p['bake'] and not (p.get('model') or '').strip():
                p['routes'] = [p['bake']]
        if not p['routes'] and p['interior'] and not p['presented'] and rooms.get(p['key']) == 'bsp' \
                and p['kind'] not in ACTOR_KINDS + ('item', 'levelled item') and interior_rule(p) is None:
            p['routes'] = ['room bake']
        if not p['routes'] and side_of(p) == 'interior' and lava_pool(p) \
                and (run.get('liquids') or {}).get(p['key'], (0, 0))[1]:
            p['routes'] = ['room liquid']
        if p['routes']:
            p['state'] = 'in build'
            gaps = list(run['usable'].get(p['reference'], ()))
            if p['load_door'] and p['reference'] not in run['doors']:
                gaps.append('a load door with no row in the door table: it takes the player nowhere')
            if smoke_gap and SMOKE_TABLE in p['routes']:
                gaps.append(smoke_gap)
            undrawn = undrawn_emitters(p, run)
            if undrawn:
                gaps.append(EMITTERS_UNDRAWN + ', '.join(undrawn))
            if gaps:
                p['usable'] = gaps
            continue
        nothing = draws_nothing(p)
        if nothing:
            p['state'], p['reason'] = 'nothing to draw', nothing
            continue
        p['state'] = 'missing'
        p['reason'] = missing_reason(p, run, carried_cells, carried_models, file_index)
        if p.get('emitter_row') and not effect_activator(p):
            p['reason'] += '; ' + p['emitter_row']
    return run['facts']


def missing_reason(p, run, carried_cells, carried_models, file_index):
    """The reason class of a reference no route carries (the order of the module text)."""
    kind, side = p['kind'], side_of(p)
    if file_index(p['master']) not in run['masters_built']:
        return 'its master is not read by this build'
    if side == 'interior':
        if p['key'] is None:
            return 'its room is not in the room number table'
        if p['key'] not in run['rooms']:
            return 'its room is not in the build'
    elif p['key'] is None:
        return 'its exterior cell lies outside the key grid'
    elif (False, tuple(p['grid'] or ())) not in carried_cells:
        return 'nothing of its exterior cell is in the build'
    if p['reference'] in run['unspawnable']:
        return '%s: its actor table row names a base the engine cannot spawn (no model)' % kind
    model = (p.get('model') or '').casefold()
    if side == 'interior' and kind in ACTOR_KINDS:
        return '%s: the interior converter defers it to the room\'s actors, and its room has no actor row of it' % kind
    if side == 'interior' and kind in ('item', 'levelled item'):
        return '%s: the interior converter defers it to the placed item list, which has no row of it' % kind
    if kind == 'light' and not model:
        return '%s light with no model (a light source only): %s' % (side, light_gap(p, run))
    if kind == 'activator' and lava_pool(p):
        return ('interior lava pool: its room has no lava faces' if side == 'interior' else
                'exterior lava pool: no frame carves it into its ground as lava liquid (no area\'s pool table names '
                'it), and no table carries it as a model')
    if effect_activator(p):
        # a room's effect sheet rides with the fine dressing (tools/chim/room_dressing.py, EFFECT-ACTIVATORS-DRAWN-72):
        # its reason is the dressing's (the method, the room's class), its emitter's row named when it has one
        sheet = dressing_reason(p, run) if side == 'interior' and sheet_model(p) else None
        if sheet:
            return '%s effect activator (waterfall, mist, steam, smoke, bubbles, particles): its drawn sheet, %s%s' % (
                side, sheet.split(': ', 1)[-1], '; ' + p['emitter_row'] if p.get('emitter_row') else '')
        dead = (run.get('dead_effects') or {}).get(p['reference'])
        if dead:
            # CENSUS-EFFECT-ROW-DRAWS-NOTHING-72: an effect route has rows of it, and what they draw holds no texel
            return '%s effect activator (waterfall, mist, steam, smoke, bubbles, particles): its effect rows draw ' \
                   'nothing (%s)' % (side, '; '.join(dead))
        return '%s effect activator (waterfall, mist, steam, smoke, bubbles, particles): %s' % (
            side, 'the interior converter leaves it out' if side == 'interior' and interior_rule(p) else
            "an effect emitter (particles only, no drawn shape), kept in its area's emitter table, which nothing "
            "draws yet" if (run.get('emitters') or {}).get(p['reference']) == EFFECT_EMITTER else
            'its model is carried nowhere in the build' if model not in carried_models else 'carried by no table')
    if side == 'interior':
        rule = interior_rule(p)
        if rule:
            # the fine dressing the CHIM rooms stage carries back by its method (tools/chim/room_dressing.py)
            return dressing_reason(p, run) or 'interior converter rule: ' + rule
    if model and model not in carried_models:
        return '%s %s: its model is carried nowhere in the build (not converted)' % (side, kind)
    return '%s %s: carried by no table of the build' % (side, kind)


def light_gap(p, run):
    """Why no light bake of RUN lights with the light source P (no model, no route): the per-light table's gaps."""
    lights = run.get('lights')
    if not lights:
        return 'no table of the build carries it'
    if side_of(p) == 'interior':
        cell = p['cell'].casefold()
        if cell not in lights['rooms']:
            return 'no light bake input of its room is in this run'
        if not lights.get('room_lights', {}).get(cell):
            return "its room's light bake has no light at all"
        return "its room's light bake does not use it"
    if (p.get('light') or {}).get('class') == 'negative':
        return "the lamp table carries no darkener (the engine's lights outdoors only add light)"
    if lights.get('lamps') is None:
        return 'the image has no lamp table'
    return 'the lamp table does not carry it'


def lava_pool(p):
    """True for a lava pool activator (the liquid the original draws as lava): a molten object by the builder's own
    rule (world_refs 'molten': its script hurts an actor standing on it, Sotha Sil's hot oil too), or one named so."""
    return p['kind'] == 'activator' and bool(p.get('molten') or LAVA_POOL.search(p['id']) or
                                             LAVA_POOL.search((p.get('model') or '').casefold()))


def effect_activator(p):
    """True for an effect activator (a waterfall, mist, steam, smoke, bubbles, particles, sparkles, a vent: EFFECT by
    its id or model), a lava pool left to the liquid routes."""
    return p['kind'] == 'activator' and not lava_pool(p) and \
        bool(EFFECT.search(p['id'] + ' ' + (p.get('model') or '').casefold()))


def sheet_model(p):
    """True for an effect activator whose model has a drawn shape (tools/chim/room_effects.py DRAWN: a waterfall sheet,
    a lava vent, a steam pipe): its sheet is what the original draws first."""
    from chim.room_effects import DRAWN
    return p['kind'] == 'activator' and bool(DRAWN.search((p.get('model') or '').replace('\\', '/').casefold()))


def effect_verdict(p):
    """What becomes of the effect activator P in the build (the record's effects table): its routes, the reason it
    draws nothing in the original, or its missing reason without the side and the class words."""
    if p['state'] == 'in build' and set(p['routes']) <= EFFECT_ROUTES:
        # the engine's effect tables draw a plume or puffs of the emitter, not its model (CENSUS-EFFECT-TABLES-MISSED-72)
        return 'drawn by an effect table: ' + ', '.join(p['routes']) + (
            ' (%s)' % '; '.join(p['usable']) if p.get('usable') else '')
    if p['state'] == 'in build':
        return 'drawn by its model: ' + ', '.join(p['routes'])
    if p['state'] == 'nothing to draw':
        return 'nothing to draw: ' + p['reason']
    return p['reason'].split(': ', 1)[-1]


# ---------------------------------------------------------------------------------------------------- the mechanics

# WORLD-PARITY-TRAPS-SCRIPTS-72: what a placed reference asks of the game besides being drawn, per facet, against the
# image's tables that carry it to the engine
MECH_FACETS = ('trap', 'lock', 'key', 'owner', 'rank', 'global', 'script')
HINGED, REST, MWSCRIPT, AREAS = 'hinged-doors.txt', 'levelup/rest.txt', 'mwscript.awm', 'areas.awa'
# the engine's bounds of its door table (engine/aga/src/aw_hinged_door.c HD_*: load() leaves a row past one out)
HD = {'D': 2048, 'K': 512, 'M': 128, 'T': 768, 'O': 256, 'bases': 256, 'sounds': 64, 'key_pool': 6144,
      'trap_spells': 128, 'trap_pool': 3072, 'owner_pool': 2560, 'globals': 32}
# a verdict that is no gap begins with one of these
CARRIED, NO_MATTER, NOT_BUILT, INERT = 'carried', 'matters to nothing', 'not in the build', 'inert'
LEFT_OUT = "not carried: the engine's loader leaves its %s row out (out of order, out of range or past a bound of the " \
           "door table)"
BED_SCRIPT = 'bed'        # an activator whose script's id begins so is a bed (tools/prepare_levelup.py rest_text)


def mech_gap(verdict):
    """True when VERDICT (a mechanics verdict) is a gap: not carried, and it matters."""
    return not verdict.startswith((CARRIED, NO_MATTER, NOT_BUILT, INERT))


def hinged_table(text):
    """The image's door table (id1/hinged-doors.txt, tools/prepare_door_audio.py) as the engine's loader keeps it
    (engine/aga/src/aw_hinged_door.c load(): a row out of order, out of range or past a bound of HD is left out; a bad W
    or B row, or a row of no known kind, empties the whole table): {'D': {stable id: lock}, 'K': {stable id: (lock,
    key)}, 'T': {stable id: spell}, 'O': {stable id: (faction, owner)}, 'R': {stable id: (rank, global)} (an O row's
    rank asked of a member and its freeing global: OWNED-FACTION-RANK-GLOBAL-IGNORED-67), 'left_out': {row kind:
    {stable id}}, 'rows': {row kind: rows read}, 'read': False when the table is not AWHD1 or the loader empties it}.
    Ids folded."""
    from room_item_census import stable_of_merged
    out = {'D': {}, 'K': {}, 'T': {}, 'O': {}, 'R': {}, 'left_out': {}, 'rows': Counter(), 'read': False}
    lines = text.splitlines()
    if not lines or lines[0] != 'AWHD1':
        return out
    sounds = bases = movers = 0
    pools = Counter()
    spells, owners = [], set()
    last = {}

    def left(kind, ref):
        out['left_out'].setdefault(kind, set()).add(stable_of_merged(ref))

    def ordered(kind, ref):
        return kind not in last or ref > last[kind]
    for line in lines[1:]:
        kind, rest = line[:1], line[2:]
        if line[1:2] != ' ' or kind not in 'WBDLKUMTOR':
            return dict(out, D={}, K={}, T={}, O={}, R={}, read=False)
        out['rows'][kind] += 1
        if kind == 'W':
            parts = rest.split()
            try:
                ok = len(parts) == 3 and 0 <= float(parts[1]) <= 1 and 0 <= float(parts[2]) <= 30
            except ValueError:
                ok = False
            if not ok or sounds >= HD['sounds']:
                return dict(out, D={}, K={}, T={}, O={}, read=False)
            sounds += 1
        elif kind == 'B':
            m = re.match(r'(-?\d+) (-?\d+)', rest)
            if not m or bases >= HD['bases'] or not all(-1 <= int(v) < sounds for v in m.groups()):
                return dict(out, D={}, K={}, T={}, O={}, read=False)
            bases += 1
        elif kind == 'D':
            m = re.fullmatch(r'(\d+) (-?\d+) (-?\d+) (-?\d+)\s*', rest)
            if not m:
                continue
            ref, base, lock, flags = (int(v) for v in m.groups())
            if len(out['D']) >= HD['D'] or not 0 <= base < bases or not 0 <= lock <= 255 or not 0 <= flags <= 15 \
                    or not ordered('D', ref):
                left('D', ref)
                continue
            last['D'] = ref
            out['D'][stable_of_merged(ref)] = lock
        elif kind == 'K':
            m = re.match(r'(\d+) (-?\d+) (-?\d+)(.*)$', rest)
            if not m:
                continue
            ref, lock, flags = (int(v) for v in m.groups()[:3])
            key = m.group(4).lstrip(' ')
            if len(out['K']) >= HD['K'] or not 0 <= lock <= 255 or not 0 <= flags <= 15 or not ordered('K', ref) \
                    or len(key) > 63 or (key and pools['key'] + len(key) + 1 > HD['key_pool']):
                left('K', ref)
                continue
            pools['key'] += len(key) + 1 if key else 0
            last['K'] = ref
            out['K'][stable_of_merged(ref)] = (lock, key.casefold())
        elif kind == 'M':
            m = re.fullmatch(r'(\d+)\s*', rest)
            if m and movers < HD['M'] and ordered('M', int(m.group(1))):
                last['M'] = int(m.group(1))
                movers += 1
        elif kind == 'T':
            m = re.match(r'(\d+)(.*)$', rest)
            if not m:
                continue
            ref, spell = int(m.group(1)), m.group(2).lstrip(' ')
            new = spell.casefold() not in spells
            if len(out['T']) >= HD['T'] or not ordered('T', ref) or not 0 < len(spell) <= 63 or (new and (
                    len(spells) >= HD['trap_spells'] or pools['trap'] + len(spell) + 1 > HD['trap_pool'])):
                left('T', ref)
                continue
            if new:
                spells.append(spell.casefold())
                pools['trap'] += len(spell) + 1
            last['T'] = ref
            out['T'][stable_of_merged(ref)] = spell.casefold()
        elif kind == 'O':
            m = re.match(r'(\d+) (-?\d+)(.*)$', rest)
            if not m:
                continue
            ref, faction, owner = int(m.group(1)), int(m.group(2)), m.group(3).lstrip(' ')
            new = owner.casefold() not in owners
            if len(out['O']) >= HD['O'] or faction not in (0, 1) or not ordered('O', ref) \
                    or not 0 < len(owner) <= 32 or (new and pools['owner'] + len(owner) + 1 > HD['owner_pool']):
                left('O', ref)
                continue
            if new:
                owners.add(owner.casefold())
                pools['owner'] += len(owner) + 1
            last['O'] = ref
            out['O'][stable_of_merged(ref)] = (faction, owner.casefold())
        elif kind == 'R':
            parts = rest.split()
            if len(parts) != 3 or not parts[0].isdigit() or not re.fullmatch(r'-?\d+', parts[1]):
                continue
            ref, rank, glob = int(parts[0]), int(parts[1]), parts[2]
            if not 0 <= rank <= 255 or stable_of_merged(ref) not in out['O'] or len(glob) > 39:
                left('R', ref)
                continue
            if glob != '-':
                new = glob.casefold() not in owners
                if len(glob) > 31 or any(not 33 <= ord(c) < 127 for c in glob) or pools['globals'] >= HD['globals'] \
                        or not ordered('R', ref) or (new and pools['owner'] + len(glob) + 1 > HD['owner_pool']):
                    left('R', ref)
                    continue
                if new:
                    owners.add(glob.casefold())
                    pools['owner'] += len(glob) + 1
                pools['globals'] += 1
                last['R'] = ref
            out['R'][stable_of_merged(ref)] = (rank, '' if glob == '-' else glob.casefold())
    out['read'] = True
    return out


def rest_beds(text):
    """{stable id: (rank, faction, global, owner)} of the owned beds of the image's rest table (id1/levelup/rest.txt "bed
    REF RANK|FACTION|GLOBAL|OWNER", tools/prepare_levelup.py rest_text), as engine/aga/src/aw_wait.c reads them; '-' an
    empty field, given as ''."""
    from room_item_census import stable_of_merged
    out = {}
    for line in text.splitlines():
        m = re.match(r'bed (\d+) (-?\d+)\|(.*)$', line)
        if not m:
            continue
        fields = m.group(3).split('|', 2)
        if len(fields) != 3:
            continue
        faction, glob, owner = ('' if v.strip() == '-' else v.strip().casefold() for v in fields)
        out[stable_of_merged(int(m.group(1)))] = (int(m.group(2)), faction, glob, owner)
    return out


def script_table(raw):
    """The image's script table (id1/mwscript.awm, tools/mwscript/awms.py): {'flags': {folded script: its SCRP flags},
    'bound': {stable id: folded script} of the placed references' BIND rows (a held item's left out: it is not placed),
    'spells': {folded spell id} of the actor table's spell rows (ASPT: the spells the engine can cast, a trap's too)}."""
    from mwscript import awms
    from room_item_census import stable_of_merged
    f = awms.read(raw)
    names = awms.strings(f)
    scripts = awms.scripts(f)
    flags = {names[s['name']].casefold(): s['flags'] for s in scripts if s['name'] < len(names)}
    bound = {}
    for k in range(f.get('BIND_rows') or 0):
        reference, script, bind_flags = struct.unpack_from('>IHH', f['BIND'], 24 * k)
        if reference & (1 << 30) or bind_flags & 8 or script >= len(scripts):
            continue
        bound[stable_of_merged(reference)] = names[scripts[script]['name']].casefold()
    spells = set()
    for k in range(f.get('ASPT_rows') or 0):
        name = struct.unpack_from('>H', f['ASPT'], 4 * k)[0]
        if name < len(names):
            spells.add(names[name].casefold())
    return {'flags': flags, 'bound': bound, 'spells': spells}


def run_mechanics(run):
    """The run side of the mechanics: the tables of RUN's image that carry a placed reference's trap, lock, key, owner
    and script to the engine, each None when the image has none: 'doors' (hinged_table), 'areas' ({'containers':
    {stable id: (flags, lock, key slot)}, 'owned': {stable id: (owner, faction)}, 'rules': {stable id: (rank,
    global)}}: id1/areas.awa), 'beds' (rest_beds), 'scripts' (script_table)."""
    import container_census as cc
    import room_item_census as ric
    from room_item_census import stable_of_merged
    id1 = Path(run) / ric.IMAGE_ID1
    out = {'doors': None, 'areas': None, 'beds': None, 'scripts': None}
    if (id1 / HINGED).is_file():
        out['doors'] = hinged_table((id1 / HINGED).read_text(encoding='cp1252', errors='replace'))
    if (id1 / AREAS).is_file():
        raw = (id1 / AREAS).read_bytes()
        _rows, conts = cc.read_area_containers(raw)
        _rows, owners, _hides = ric.read_areas(raw)
        owned = {}
        for area in owners.values():
            for reference, (owner, faction) in area.items():
                owned[stable_of_merged(reference)] = (owner.casefold(), faction)
        rules = {stable_of_merged(r): (rank, glob.casefold()) for r, (rank, glob) in ric.read_area_rules(raw).items()}
        out['areas'] = {'containers': {stable_of_merged(r): (flags, lock, key)
                                       for r, (_kept, flags, lock, key) in conts.items()}, 'owned': owned,
                        'rules': rules}
    if (id1 / REST).is_file():
        out['beds'] = rest_beds((id1 / REST).read_text(encoding='cp1252', errors='replace'))
    if (id1 / MWSCRIPT).is_file():
        out['scripts'] = script_table((id1 / MWSCRIPT).read_bytes())
    return out


def mech_facts(tables):
    """The counts of the mechanics tables (run_mechanics) that were read, for the record's run facts."""
    doors, areas, beds, scripts = (tables.get(k) for k in ('doors', 'areas', 'beds', 'scripts'))
    return {'door_table': None if doors is None else {
                'read': doors['read'], 'rows': dict(doors['rows']),
                'kept': {k: len(doors[k]) for k in 'DKTO'},
                'left_out': {k: len(v) for k, v in sorted(doors['left_out'].items())}},
            'area_containers': None if areas is None else len(areas['containers']),
            'area_owned': None if areas is None else len(areas['owned']),
            'owned_beds': None if beds is None else len(beds),
            'scripts': None if scripts is None else len(scripts['flags']),
            'bound_references': None if scripts is None else len(scripts['bound']),
            'castable_spells': None if scripts is None else len(scripts['spells'])}


def mechanics(refs, tables):
    """Every reference of REFS with a trap, a lock, a key, an owner, a faction rank, an owner's global or a script (its
    'mech') gets 'mechanics': {facet: verdict} against TABLES (run_mechanics). Run after judge(): a missing reference
    gets NOT_BUILT for each facet but its script (a script runs without its model); a reference the original draws
    nothing of (an invisible sound activator) is judged as one in the build."""
    for p in refs:
        if p.get('mech'):
            p['mechanics'] = dict(mechanic_verdicts(p, tables))


def mechanic_verdicts(p, tables):
    """(facet, verdict) of each mechanic the reference P asks (the module text and mech_gap name the verdicts)."""
    m, tag = p['mech'], p['tag']
    facets = [f for f in MECH_FACETS if (f in m and f != 'rank') or (f == 'owner' and 'faction' in m)
              or (f == 'rank' and m.get('rank', 0) > 0)]
    if p.get('state') == 'missing':
        # counted with the missing; its script is judged all the same (a script runs without its model)
        for facet in facets:
            if facet != 'script':
                yield facet, NOT_BUILT
        if 'script' in facets:
            yield 'script', mechanic_verdict('script', p, m, tables, False, False, False, '', 0)
        return
    item = tag in ITEM_TAGS or tag == 'LIGH'
    bed = tag == 'ACTI' and m.get('script', '').startswith(BED_SCRIPT)
    guarded = tag == 'DOOR' and ('lock' in m or 'key' in m or 'trap' in m)
    owner, faction = (m['owner'], 0) if 'owner' in m else (m.get('faction', ''), 1)
    for facet in facets:
        if facet == 'global' and not owner:
            yield facet, '%s: a global variable with no owner' % NO_MATTER
            continue
        yield facet, mechanic_verdict(facet, p, m, tables, item, bed, guarded, owner, faction)


def mechanic_verdict(facet, p, m, tables, item, bed, guarded, owner, faction):
    """The verdict of one FACET of the reference P (mechanic_verdicts)."""
    from mwscript.codegen import SCRIPT_BROKEN, SCRIPT_HANDWRITTEN, SCRIPT_INERT, SCRIPT_NOTYET
    tag, ref = p['tag'], p['reference']
    doors, areas, beds, scripts = (tables.get(k) for k in ('doors', 'areas', 'beds', 'scripts'))
    if facet == 'trap':
        if not doors or not doors['read']:
            return 'not carried: the image has no door table the engine reads (its trap rows)'
        if ref in doors['left_out'].get('T', ()):
            return LEFT_OUT % 'trap'
        spell = doors['T'].get(ref)
        if spell is None:
            return 'not carried: no trap row in the door table'
        if spell != m['trap']:
            return 'not carried: its trap row names another spell'
        if scripts is not None and spell not in scripts['spells']:
            return "its trap spell is not in the actor table's spells: the engine cannot cast it"
        return 'carried: its trap row and its spell, sprung when it is opened'
    if facet == 'lock':
        if tag == 'CONT':
            row = (areas or {}).get('containers', {}).get(ref)
            if row is None:
                return 'not carried: its area record has no container row'
            return "carried: its area record's lock" if row[1] == min(100, m['lock']) else \
                'not carried: its area record holds another lock level'
        table = 'K' if p.get('load_door') else 'D'
        if not doors or not doors['read']:
            return 'not carried: the image has no door table the engine reads'
        if ref in doors['left_out'].get(table, ()):
            return LEFT_OUT % ('lock' if table == 'K' else 'door')
        row = doors[table].get(ref)
        level = row[0] if table == 'K' and row else row
        if level is None:
            return 'not carried: no %s row in the door table' % ('lock' if table == 'K' else 'door')
        return 'carried: the door table' if level == min(255, m['lock']) else \
            'not carried: the door table holds another lock level'
    if facet == 'key':
        if tag == 'CONT':
            row = (areas or {}).get('containers', {}).get(ref)
            return "carried: its area record's key" if row and row[2] else 'not carried: its area record names no key'
        if not doors or not doors['read']:
            return 'not carried: the image has no door table the engine reads'
        if ref in doors['left_out'].get('K', ()):
            return LEFT_OUT % 'lock'
        row = doors['K'].get(ref)
        if row is None:
            return 'not carried: no lock row in the door table'
        return 'carried: its lock row' if row[1] == m['key'] else 'not carried: its lock row names another key'
    if facet in ('owner', 'rank', 'global'):
        if tag == 'CONT' or item:
            row = (areas or {}).get('owned', {}).get(ref)
            if row is None or row != (owner, faction):
                return ('not carried: its area record has no owned row' if row is None else
                        'not carried: its area owned row names another owner')
            if facet == 'owner':
                return 'carried: its area owned row'
            # OWNED-FACTION-RANK-GLOBAL-IGNORED-67: the owned row's rank and global (tools/prepare_area_tables.py)
            rank, glob = (areas or {}).get('rules', {}).get(ref, (0, ''))
            if facet == 'rank':
                return "carried: its area owned row's rank" if rank == min(255, m['rank']) else \
                    'not carried: its area owned row holds another rank'
            return "carried: its area owned row's global" if glob == m['global'] else \
                'not carried: its area owned row names another global variable'
        if bed:
            row = (beds or {}).get(ref)
            if row is None:
                return 'not carried: no bed row in the rest table'
            rank, bed_faction, glob, bed_owner = row
            if facet == 'owner':
                return 'carried: its bed row' if (bed_owner or bed_faction) == owner else \
                    'not carried: its bed row names another owner'
            if facet == 'rank':
                return 'carried: its bed row' if rank == m['rank'] else 'not carried: its bed row holds another rank'
            return 'carried: its bed row' if glob == m['global'] else \
                'not carried: its bed row names another global variable'
        if tag == 'DOOR':
            # DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75: every owned door's owner counts, locked, trapped or neither (a
            # script's Lock or the Lock effect locks it in play; picking it then is the trespass)
            if not doors or not doors['read']:
                return 'not carried: the image has no door table the engine reads'
            row = doors['O'].get(ref)
            if row is None:
                return LEFT_OUT % 'owner' if ref in doors['left_out'].get('O', ()) else \
                    'not carried: no owner row in the door table'
            if row != (faction, owner):
                return 'not carried: its owner row names another owner'
            if facet == 'owner':
                return 'carried: its owner row'
            # OWNED-FACTION-RANK-GLOBAL-IGNORED-67: its R row (the rank asked of a member, the freeing global)
            rule = doors.get('R', {}).get(ref)
            if rule is None:
                return LEFT_OUT % 'rank' if ref in doors['left_out'].get('R', ()) else \
                    'not carried: no rank row in the door table'
            if facet == 'rank':
                return 'carried: its rank row' if rule[0] == min(255, m['rank']) else \
                    'not carried: its rank row holds another rank'
            return 'carried: its rank row' if rule[1] == m['global'] else \
                'not carried: its rank row names another global variable'
        return '%s: a %s (the original makes a crime only of taking an item, opening a container, picking a lock ' \
               'and sleeping in a bed)' % (NO_MATTER, 'non-bed activator' if tag == 'ACTI' else p['kind'])
    # the script
    if scripts is None:
        return 'not carried: the image has no script table'
    flags = scripts['flags'].get(m['script'])
    if flags is None:
        return 'not carried: its script is not compiled into the image'
    if flags & SCRIPT_BROKEN:
        return 'not carried: its script does not compile (an error in the original data)'
    if flags & SCRIPT_HANDWRITTEN:
        return 'carried: by hand in the engine'
    if flags & SCRIPT_INERT:
        return '%s: nothing its script does is seen outside its own values' % INERT
    bound = scripts['bound'].get(ref)
    if bound is None:
        return 'not carried: no BIND row attaches its script'
    if bound != m['script']:
        return 'not carried: its BIND row attaches another script'
    if flags & SCRIPT_NOTYET:
        return 'attached, with calls the engine does not carry yet'
    return 'carried: attached (its BIND row), every call carried'


def mech_tally(refs):
    """The record's mechanics table: {facet: {'placed', 'carried', 'not a gap', 'gaps', 'verdicts': {verdict: {'count',
    'gap', 'kinds', 'lands', 'cells', 'examples'}}}}, the verdicts ranked by count; None when no reference has one."""
    table = {}
    for p in refs:
        for facet, verdict in (p.get('mechanics') or {}).items():
            row = table.setdefault(facet, {'placed': 0, 'carried': 0, 'not a gap': 0, 'gaps': 0, 'verdicts': {}})
            row['placed'] += 1
            gap = mech_gap(verdict)
            row['gaps' if gap else 'carried' if verdict.startswith(CARRIED) else 'not a gap'] += 1
            _count(row['verdicts'], verdict, p)
    if not table:
        return None
    out = {}
    for facet in MECH_FACETS:
        if facet in table:
            row = table[facet]
            ranked = _ranked(row['verdicts'])
            for verdict, v in ranked.items():
                v['gap'] = mech_gap(verdict)
            out[facet] = dict(row, verdicts=ranked)
    return out


# ---------------------------------------------------------------------------------------------------- the tally

LIGHT_COLUMNS = ['reference', 'master', 'side', 'cell', 'id', 'class', 'mesh', 'bake', 'state']


def _row():
    return {'placed': 0, 'in build': 0, 'nothing to draw': 0, 'missing': 0, 'not usable': 0}


def tally(masters, refs, facts=None, run=None, water=None, unresolved=0, seconds=None, dressing=None):
    """The record: totals by kind (and by land and side), the routes by kind, the reason classes (missing) and the
    usable gaps ranked by count with their kinds, lands, cells and examples, every missing reference, the water rooms,
    and DRESSING (fine_dressing's summary: the rooms' fine dressing by the method and the rooms' Fast RAM class)."""
    totals = {'all': {k: _row() for k in KINDS}}
    by_land = {}
    routes = {k: Counter() for k in KINDS}
    reasons, usable, nothing = {}, {}, Counter()
    missing, light_rows, light_counts = [], [], {}
    effects, effect_models, lava_cells = {}, {}, {}
    for p in refs:
        kind, side = p['kind'], side_of(p)
        if lava_pool(p) and side == 'exterior':
            # the outdoor lava pools by cell: placed, carried as terrain liquid
            row = lava_cells.setdefault(cell_name(p), [0, 0])
            row[0] += 1
            row[1] += TERRAIN_LIQUID in p['routes']
        if effect_activator(p):
            verdict = effect_verdict(p)
            effects.setdefault(side, Counter())[verdict] += 1
            effect_models.setdefault(side, {}).setdefault(verdict, Counter())[
                (p.get('model') or '').replace('\\', '/').casefold()] += 1
        if kind == 'light':
            mesh = bool((p.get('model') or '').strip())
            cls = (p.get('light') or {}).get('class', '')
            light_rows.append([p['reference'], p['master'], side, cell_name(p), p['id'], cls, int(mesh),
                               p.get('bake') or '', p['state']])
            verdict = p.get('bake') or ('off in the original' if cls == 'off' else
                                        'darkener, not lit' if cls == 'negative' else 'not lit')
            group = light_counts.setdefault('%s %s' % (side, 'with a model' if mesh else 'with no model'), Counter())
            group[verdict] += 1
        land = by_land.setdefault(p['master'], {}).setdefault(side, {})
        for bucket in (totals['all'][kind], land.setdefault(kind, _row())):
            bucket['placed'] += 1
            bucket[p['state']] += 1
            bucket['not usable'] += bool(p.get('usable'))
        for route in p['routes']:
            routes[kind][route] += 1
        if p['state'] == 'nothing to draw':
            nothing['%s: %s' % (kind, p['reason'])] += 1
        if p['state'] == 'missing':
            _count(reasons, p['reason'], p)
            missing.append(dict({k: p[k] for k in ('reference', 'master', 'kind', 'tag', 'id', 'model', 'position',
                                                   'reason')}, cell=cell_name(p), side=side))
        for gap in p.get('usable') or ():
            _count(usable, gap, p)
    out = {'schema': SCHEMA, 'masters': list(masters), 'unresolved_references': unresolved,
           'totals': totals, 'by_land': by_land,
           'routes': {k: dict(v.most_common()) for k, v in routes.items() if v},
           'nothing_to_draw': dict(nothing.most_common()),
           'reasons': _ranked(reasons), 'usable': _ranked(usable), 'missing': missing,
           # the per-light table: every placed light and the bake that lights with it ('' none)
           'lights': {'columns': LIGHT_COLUMNS, 'rows': light_rows,
                      'counts': {g: dict(c.most_common()) for g, c in sorted(light_counts.items())}},
           # the outdoor lava pools by cell: [placed, carried as terrain liquid]
           'lava_outdoors': dict(sorted(lava_cells.items(), key=lambda kv: (-kv[1][0], kv[0]))),
           # the effect activators by side: what becomes of each, and the models of each verdict
           'effects': {side: {verdict: {'count': n, 'models': dict(effect_models[side][verdict].most_common(8))}
                              for verdict, n in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))}
                       for side, c in sorted(effects.items())}}
    mech = mech_tally(refs)
    if mech is not None:
        # WORLD-PARITY-TRAPS-SCRIPTS-72: the traps, locks, keys, owners, ranks, globals and scripts of the references
        out['mechanics'] = mech
    if water is not None:
        out['water'] = water
    if dressing is not None:
        out['fine_dressing'] = dressing
    if run is not None:
        out['run'] = dict(facts or {}, name=Path(run).name)
    if seconds is not None:
        out['seconds'] = round(seconds, 1)
    return out


def _count(table, reason, p):
    r = table.setdefault(reason, {'count': 0, 'kinds': Counter(), 'lands': Counter(), 'cells': set(), 'examples': []})
    r['count'] += 1
    r['kinds'][p['kind']] += 1
    r['lands'][p['master']] += 1
    r['cells'].add(cell_name(p))
    if len(r['examples']) < EXAMPLES:
        r['examples'].append('%s: %s `%s` (reference %d) at %s' % (cell_name(p), p['kind'], p['id'], p['reference'],
                                                                   p['position']))


def _ranked(table):
    return {reason: {'count': v['count'], 'kinds': dict(v['kinds'].most_common()), 'lands': dict(v['lands']),
                     'cells': len(v['cells']), 'examples': v['examples']}
            for reason, v in sorted(table.items(), key=lambda kv: (-kv[1]['count'], kv[0]))}


def water_check(water_cells_, numbers_room, room_water):
    """{'rooms': rooms whose original has water, 'with_water': of them with water faces, 'without': [cell names]}:
    WATER_CELLS (water_cells), NUMBERS_ROOM {folded cell name: room number}, ROOM_WATER (interior_water)."""
    rooms, without = 0, []
    for folded, name in sorted(water_cells_.items()):
        number = numbers_room.get(folded)
        if number is None or number not in room_water:
            continue
        rooms += 1
        if not room_water[number]:
            without.append(name)
    return {'rooms': rooms, 'with_water': rooms - len(without), 'without': without}


def lines(t):
    """The terminal lines: a line per kind, then the reason classes."""
    out = ['%-18s placed %7d: in build %7d, nothing to draw %5d, missing %6d, in build but not usable %5d' % (
        kind, v['placed'], v['in build'], v['nothing to draw'], v['missing'], v['not usable'])
        for kind, v in t['totals']['all'].items() if v['placed']]
    for reason, v in t['reasons'].items():
        out.append('  missing %6d (%d cells): %s' % (v['count'], v['cells'], reason))
    for reason, v in list(t['usable'].items())[:12]:
        out.append('  not usable %6d: %s' % (v['count'], reason))
    if t.get('water'):
        out.append('  water: %d rooms with water in the original, %d with water faces in the build' % (
            t['water']['rooms'], t['water']['with_water']))
    for group, counts in ((t.get('lights') or {}).get('counts') or {}).items():
        out.append('  lights, %s: %s' % (group, ', '.join('%s %d' % kv for kv in counts.items())))
    liquid = (t.get('run') or {}).get('terrain_liquid')
    if liquid:
        out.append('  terrain liquid: %d outdoor lava pools carved into the frames (%d frame pools; the store receipts '
                   '%d; by cell %s)' % (liquid['pools'], liquid['frame_pools'], liquid['receipt_pools'],
                                        'equal' if liquid['checked'] else 'DIFFERENT: ' + '; '.join(
                                            liquid['cells_differ'][:3])))
    for side, verdicts in (t.get('effects') or {}).items():
        out.append('  effect activators, %s: %s' % (side, ', '.join('%s %d' % (v, row['count'])
                                                                    for v, row in verdicts.items())))
    draws = effect_draws_text(t)
    if draws:
        out.append('  effect routes over a life: ' + draws)
    out += ['  world effects, ' + line for line in world_effects_text(t)]
    for facet, row in (t.get('mechanics') or {}).items():
        out.append('  %s: %d placed, %d carried, %d not a gap, %d gaps%s' % (
            facet, row['placed'], row['carried'], row['not a gap'], row['gaps'], ''.join(
                '; %d %s' % (v['count'], verdict) for verdict, v in row['verdicts'].items() if v['gap'])))
    d = t.get('fine_dressing')
    if d:
        out.append('  rooms\' fine dressing, method %s: %s of %s carried' % (d['method'], d['carried'], d['candidates']))
        for cls, c in sorted(d['by_class'].items()):
            out.append('    %s rooms %d: carried %d of %d, left out %d, class moved %d' % (
                cls, c['rooms'], c['carried'], c['candidates'], c['left out'], c['class moved']))
    return out


def world_effects_text(t):
    """A line per kind of the record T's world effects (world_effects), [] without them."""
    rows = t.get('world_effects') or {}
    out = []
    for key, name, _kinds in WORLD_EFFECTS:
        row = rows.get(key)
        if row is None:
            continue
        drawn = 'not counted (%s)' % UNCOUNTED[key] if row['drawn'] is None else '{:,}'.format(row['drawn'])
        out.append('%s: placed %s (rooms %s, outdoors %s), drawn %s%s%s' % (
            name, '{:,}'.format(row['placed']), '{:,}'.format(row['rooms']), '{:,}'.format(row['outdoors']), drawn,
            ''.join('; %s %s' % (r, '{:,}'.format(n)) for r, n in row['routes'].items()),
            '; off by default %s' % '{:,}'.format(row['off']) if row['off'] else ''))
    return out


def effect_draws_text(t):
    """One line of the record T's effect draws (run_routes facts 'effect_draws', 'effect_rows_dead'), or None."""
    run = t.get('run') or {}
    draws = run.get('effect_draws')
    if not draws:
        return None
    dead = run.get('effect_rows_dead') or {}
    return 'effect designs %s; smoke sprite %s; glow sprite %s; references whose rows draw nothing: %s' % (
        ', '.join('%s %s' % kv for kv in draws['efx'].items()) or 'none (%s)' % draws.get('efx_why'),
        draws['smoke'], 'none' if draws.get('glow_frames') is None else '%d frames' % draws['glow_frames'],
        ', '.join('%s %d' % kv for kv in dead.items()) or 'none')


def markdown(t):
    """The short page: the kinds table, the reason classes ranked, the usable gaps, the water rooms."""
    run = (t.get('run') or {}).get('name', '')
    md = ['# World object parity', '',
          'Build `%s`, counted with tools/world_parity.py (masters: %s; %s s).' % (run, ', '.join(t['masters']),
                                                                                    t.get('seconds', '?')), '',
          'placed = the live references the masters place; in build = a route of the build carries it (a CHIM piece, '
          'a room placement, its moving parts or bake, a room\'s or the ground\'s lava liquid, a map entity, the '
          'placed item list, the '
          'actor table, the door table, a harvest catalogue, a light bake); nothing to draw = the original draws '
          'nothing of it either (an editor marker, no model); '
          'missing = no route carries it; not usable = in the build, but a census of the run finds it cannot be used '
          'as in the original.', '',
          '| kind | placed | in build | nothing to draw | missing | not usable |', '|---|---|---|---|---|---|']
    for kind, v in t['totals']['all'].items():
        if v['placed']:
            md.append('| %s | %d | %d | %d | %d | %d |' % (kind, v['placed'], v['in build'], v['nothing to draw'],
                                                          v['missing'], v['not usable']))
    total = {c: sum(v[c] for v in t['totals']['all'].values()) for c in _row()}
    md.append('| all | %d | %d | %d | %d | %d |' % (total['placed'], total['in build'], total['nothing to draw'],
                                                   total['missing'], total['not usable']))
    md += ['', '## Missing, by reason class', '']
    for reason, v in t['reasons'].items():
        md += ['### %d: %s' % (v['count'], reason), '',
               '%d cells; %s; %s.' % (v['cells'], ', '.join('%s %d' % kv for kv in v['kinds'].items()),
                                       ', '.join('%s %d' % kv for kv in sorted(v['lands'].items()))), '']
        md += ['- ' + e for e in v['examples'][:3]] + ['']
    md += ['## In the build, not usable', '']
    md += ['- %d: %s' % (v['count'], reason) for reason, v in t['usable'].items()] or ['- none']
    if t.get('water'):
        w = t['water']
        md += ['', '## Water in rooms', '', '%d rooms have water in the original; %d of them have water faces in the '
               'build.' % (w['rooms'], w['with_water'])]
        md += ['- ' + name for name in w['without'][:20]]
    counts = (t.get('lights') or {}).get('counts') or {}
    if counts:
        md += ['', '## Light sources and the light bakes', '',
               'Every placed light and the bake that lights with it (the record\'s "lights" table): a room\'s light '
               'bake (its scenery index\'s lights), the lamp table outdoors; off = off by default in the original.', '',
               '| lights | bake or verdict | count |', '|---|---|---|']
        for group, row in counts.items():
            md += ['| %s | %s | %d |' % (group, verdict, n) for verdict, n in row.items()]
    liquid = (t.get('run') or {}).get('terrain_liquid')
    if liquid:
        md += ['', '## Lava outdoors', '',
               '%d outdoor lava pools are carved into the frames\' ground as lava liquid (route "terrain liquid", by '
               'reference from the areas\' pool tables; %d pools over the frames that carve them, %d in the store '
               'receipts\' lava sections; by source cell %s).' % (
                   liquid['pools'], liquid['frame_pools'], liquid['receipt_pools'],
                   'equal' if liquid['checked'] else 'not equal: ' + '; '.join(liquid['cells_differ'][:5]))]
    cells = t.get('lava_outdoors') or {}
    if cells:
        md += ['', 'The masters\' outdoor lava pools by cell: %d placed, %d carried as terrain liquid.' % (
            sum(v[0] for v in cells.values()), sum(v[1] for v in cells.values())), '',
            '| cell | placed | carried |', '|---|---|---|']
        md += ['| %s | %d | %d |' % (cell, placed, carried) for cell, (placed, carried) in cells.items()]
    effects = t.get('effects') or {}
    if effects:
        md += ['', '## Effect activators', '',
               'Waterfalls, mist, steam, smoke, bubbles, particles and vents (the lava pools are under the liquid '
               'routes): what becomes of each in the build, by side, with its most placed models.', '',
               '| side | what becomes of it | count | models |', '|---|---|---|---|']
        for side, verdicts in effects.items():
            md += ['| %s | %s | %d | %s |' % (side, verdict, row['count'], ', '.join(
                '%s %d' % kv for kv in list(row['models'].items())[:4])) for verdict, row in verdicts.items()]
    draws = effect_draws_text(t)
    if draws:
        md += ['', 'What the engine draws of each effect route over the life a row emits (all, part or none of it, read '
               'from the image\'s frames): %s.' % draws]
    kinds = world_effects_text(t)
    if kinds:
        md += ['', '## The world effects by kind', '', 'Each kind of animated effect the original places: the placements '
               'whose model carries it, and of them the ones a route of the build draws by default '
               '(tools/world_effects.py takes these counts into docs/world-effects.json).', '']
        md += ['- ' + line for line in kinds]
    mech = t.get('mechanics') or {}
    if mech:
        md += ['', '## Traps, locks, keys, owners and scripts', '',
               'What a placed reference asks of the game besides being drawn, against the image\'s tables that carry '
               'it to the engine: its trap (the door table\'s trap rows, the spell castable), its lock and key (a '
               'container\'s area record, a door\'s rows in the door table), its owner, the faction rank it asks and '
               'its owner\'s global variable (the area owned rows, the door table\'s owner rows, the rest table\'s '
               'beds) and its script (compiled into the script table and attached by a BIND row). Not a gap: it '
               'matters to nothing in the original, its script is inert, or the reference is not in the build (counted '
               'with the missing).', '',
               '| facet | placed | carried | not a gap | gaps |', '|---|---|---|---|---|']
        md += ['| %s | %d | %d | %d | %d |' % (facet, row['placed'], row['carried'], row['not a gap'], row['gaps'])
               for facet, row in mech.items()]
        for facet, row in mech.items():
            md += ['', '### %s' % facet, '']
            md += ['- %d%s: %s (%s)' % (v['count'], ', a gap' if v['gap'] else '', verdict,
                                        ', '.join('%s %d' % kv for kv in v['kinds'].items()))
                   for verdict, v in row['verdicts'].items()]
    d = t.get('fine_dressing')
    if d:
        md += ['', '## The rooms\' fine dressing', '',
               'The small decorations the interior converter leaves out of every room (bones, skulls, ropes, hooks, '
               'hanging baskets), carried back by the CHIM rooms stage by its method (`%s`; deferred = none, carried = '
               'all, budget = each room within its own headroom at its Fast RAM class): %s of %s carried. By the class '
               'each room had without them:' % (d['method'], d['carried'], d['candidates']), '',
               '| class | rooms | placements | carried | left out | class moved |', '|---|---|---|---|---|---|']
        md += ['| %s | %d | %d | %d | %d | %d |' % (cls, c['rooms'], c['candidates'], c['carried'], c['left out'],
                                                   c['class moved']) for cls, c in sorted(d['by_class'].items())]
    return '\n'.join(md) + '\n'


# ---------------------------------------------------------------------------------------------------- the step

def census(data_files, run, jobs=None, log=print, containers=None):
    """The whole census of RUN: (record, references). CONTAINERS: usable_gaps (a newer container count of RUN)."""
    import prepare_focus as pf
    import room_item_census as ric
    started = time.monotonic()
    log('=== PHASE 1/3: reading the masters ===')
    args = ric.image_step_args(run)
    places = pf.presented_places((args.get('--presented-receipt') or [None])[0],
                                 (args.get('--presented-cells') or [''])[0])
    masters, refs, water_cells_, unresolved = world_refs(data_files, places=places)
    log('  %d placed references of %s (%.1f s)' % (len(refs), ', '.join(masters), time.monotonic() - started))
    log('=== PHASE 2/3: reading the run (the CHIM worlds on the worker pool) ===')
    run_data = run_routes(run, jobs=jobs, log=lambda m: log('  ' + m), containers=containers)
    at = time.monotonic()
    clear = {}
    run_data['model_emitters'], run_data['model_textures'] = model_effects(
        data_files, {p.get('model') or '' for p in refs}, jobs, clear=clear)
    run_data['facts']['models_with_emitters'] = len(run_data['model_emitters'])
    run_data['facts']['models_with_moving_textures'] = len(run_data['model_textures'])
    # the emitters left out for a particle texture without a visible texel, by model (CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72)
    run_data['facts']['emitters_clear_texture'] = dict(sorted(clear.items()))
    log('  %d placed models carry a particle emitter, %d a texture controller (%.1f s)' % (
        len(run_data['model_emitters']), len(run_data['model_textures']), time.monotonic() - at))
    tables = run_mechanics(run)
    run_data['facts']['mechanics'] = mech_facts(tables)
    log('  run read (%.1f s): %s' % (time.monotonic() - started, json.dumps(run_data['facts'], sort_keys=True)))
    log('=== PHASE 3/3: judging every reference ===')
    facts = judge(refs, run_data)
    mechanics(refs, tables)
    from cell_numbers import load_table, room_numbers
    from mwad.paths import resolve_data_files
    numbers = room_numbers(load_table(resolve_data_files(Path(data_files)))[0])
    water = water_check(water_cells_, numbers, {n: w for n, (w, _lava) in run_data['liquids'].items()})
    record = tally(masters, refs, facts, run, water, unresolved, time.monotonic() - started,
                   dressing=(run_data.get('dressing') or {}).get('summary'))
    effects = world_effects(refs, run_data)
    if effects is not None:
        # WORLD-EFFECTS-PARITY-TABLE-72: the world effects by kind (tools/world_effects.py take)
        record['world_effects'] = effects
    return record, refs


def write(record, out, md=None):
    Path(out).write_text(json.dumps(record, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    if md:
        Path(md).write_text(markdown(record), encoding='utf-8', newline='\n')


def summary(record):
    """The numbers the build summary shows (tools/build_digest.py): per kind placed, in build, missing; the reason
    classes ranked (count and text)."""
    return {'kinds': {k: {c: v[c] for c in ('placed', 'in build', 'missing', 'not usable')}
                      for k, v in record['totals']['all'].items() if v['placed']},
            'reasons': [[v['count'], r] for r, v in record['reasons'].items()],
            'seconds': record.get('seconds')}


def build_step(run, data_files, jobs=None, log=print, refs_out=None):
    """The builder's world parity report after a passed full image (tools/build.py world_parity_step):
    RUN/world-parity.json and RUN/world-parity.md, a line per kind and reason class. A report: never raises, never
    fails the build; returns the record or None (said why). REFS_OUT (a list): the judged references are added to it,
    for the flora and fauna census that follows (tools/flora_fauna_census.py build_step: no second read of the run)."""
    try:
        run = Path(run)
        if not (run / 'image' / 'boot' / 'id1' / 'maps').is_dir():
            log('World parity: skipped (no maps in this run)')
            return None
        record, refs = census(data_files, run, jobs=jobs, log=lambda m: log('World parity: ' + m.strip()))
        if refs_out is not None:
            refs_out.extend(refs)
        write(record, run / FILE_NAME, run / MD_NAME)
        for line in lines(record):
            log('World parity: ' + line.strip())
        log('World parity: %d missing references in %d reason classes (took %.1f s) -> %s' % (
            sum(v['count'] for v in record['reasons'].values()), len(record['reasons']), record['seconds'],
            run / FILE_NAME))
        return record
    except Exception as exc:  # noqa: BLE001 - a report after a passed image
        log('World parity: not made: %s: %s' % (type(exc).__name__, exc))
        return None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--data-files', required=True, type=Path)
    p.add_argument('--run', required=True, type=Path, help='a finished build run folder')
    p.add_argument('--jobs', type=int, default=None, help='workers for reading the CHIM worlds')
    p.add_argument('--out', type=Path, help='the record (JSON; default RUN/%s)' % FILE_NAME)
    p.add_argument('--md', type=Path, help='the page (Markdown; default beside --out)')
    p.add_argument('--show', default='', help='comma list of stable references: print each one\'s judgement')
    p.add_argument('--container-census', type=Path, default=None,
                   help='a newer container count of the run (container-census-full.json) in place of its own')
    a = p.parse_args(argv)
    record, refs = census(a.data_files, a.run, jobs=a.jobs, log=lambda m: print(m, flush=True),
                          containers=a.container_census)
    out = a.out or a.run / FILE_NAME
    write(record, out, a.md or out.with_name(MD_NAME))
    for wanted in [int(v) for v in a.show.split(',') if v.strip()]:
        for ref in [r for r in refs if r['reference'] == wanted] or [{'reference': wanted, 'state': 'not placed'}]:
            print('show %s' % json.dumps(ref, sort_keys=True), flush=True)
    print('\n'.join(lines(record)))
    print('took %.1f s -> %s' % (record['seconds'], out), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
