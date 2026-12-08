#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The original's effect activators, one effect per kind (EFFECT-ACTIVATORS-DRAWN-72, v0.0.72).

Morrowind places waterfall mist, water spray, steam, smoke and rising bubbles as activators whose models hold a
particle system (NiParticleSystemController) and no solid shape of their own. AmiWind draws each KIND with one effect,
designed once and reused at every placement: the builder runs the kind's model through its own particle system (birth
rate, life, speed, cone, wind, grow and fade, colour keys, texture, blend; the snapshot of tools/ghostfence_effects.py,
rules from OpenMW components/nifosg/particle.cpp, read, not copied) and keeps what it shows as the effect's design, a
row of numbers in id1/world/efx.dat and a few frames in id1/world/efx.spr; the engine's aw_efx (rules and drawing with
no engine state, as aw_stormfx) draws it, in the game and in DemoWind alike (effects 10 to 14, docs/DEMOWIND.md).

The three looks (engine aw_efx.h AW_EFX_PLUME .. AW_EFX_RISING):
  PLUME   the mist and the water spray: many short-lived particles thrown out and pulled back down, baked into one plume
          seen from the side (GLOW_FRAMES frames, cycled), drawn as one sprite facing the view (as the Ghostfence glow);
  PUFFS   steam and smoke: PUFFS puffs rising the emitter's rise in its particle life, growing and thinning (the frames
          of the puff, the smoke's own method, tools/particle_emitters.py smoke_sprite: the smoke's frames are the very
          frames of world/smoke.spr);
  RISING  bubbles: the system's live bubbles, each rising its life and growing as the original's (grow over 6.67 s,
          longer than the 4.33 s life: a bubble never reaches its full size), one small sprite each. A design that MOVES
          (OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72, efx.dat version 2: motion) moves each particle as the original's: born
          in the system's start box, thrown at its speed give or take its spread within its cone, pulled by its winds,
          shrinking over its fade.

The sparkle (kind 6, FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72) is a plume chosen by its model (MODEL_KINDS), whose
systems pulse: births only in an emit window of a looping controller, each particle pulled toward a point. A steady
snapshot cannot show that, so its frames are moments of one cycle (bake_cycle: CYCLES frames at their rate, the
particles' paths integrated with the point gravities).

The variants (PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72, v0.0.72): the particles of models the rooms keep as models of their
own (the mist statics of tombs and caves, the censers, the steam of the cave pools and the Dwemer machinery) are designs
of their own, each a variant of its kind (VARIANTS), chosen by the variant the rows carry; variant 0 is the kind's own.

    python3 tools/effect_kinds.py measure --data-files DIR [--json OUT]
    python3 tools/effect_kinds.py table --data-files DIR --palette LMP --out FILE [--json OUT]

measure: every effect activator the masters place (the room converter's rule, mwad.interior.EFFECT_ACTIVATOR, and the
outdoor spray and smoke), by model: its kind, its placements outdoors and indoors, its particle systems' numbers and its
drawn triangles (read only; the output names game files and stays private). table: the designs (world/efx.dat) and
their frames (world/efx.spr, written beside OUT).

In the game (step 3, engine aw_efx_world.c, on by default): the placements outdoors are world/efxplace.dat (place_rows:
the plume kinds' effects of particles only, the waterfalls' mist and the Mournhold pavilion's spray, and the rising
particles of OUTDOOR_VARIANTS, the ash mires' bubbles, the Solstheim ritual parts' and the lava sparks' (their
additive dots drawn as glints, LIT_MODELS), a row at each emitter; the
volcanoes' steam and the chimneys' smoke keep world/smoke.aws), the rooms' are rows of their room maps
(tools/chim/room_effects.py), and the image's default-game.cfg states the settings (EFX_CONFIG).

Kept in a module of its own: only the image step reads it (tools/build_aga.py write_effects), so a change here re-keys
the engine and image stages alone (as tools/ghostfence_effects.py).
"""
import argparse
from collections import Counter, defaultdict
import io
import json
import math
from pathlib import Path
import random
import re
import struct
import sys

_HERE = Path(__file__).resolve().parent
for _p in (_HERE, _HERE.parent / 'src'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from editor_markers import EditorMarkers, read_masters  # noqa: E402
from mwad.esm import GAME_MASTERS  # noqa: E402
from mwad.interior import EFFECT_ACTIVATOR  # noqa: E402

# measure's net: the room converter's effect rule and the effect words it has no need of (the outdoor water spray and
# chimney smoke are activators too)
MEASURED = re.compile(EFFECT_ACTIVATOR.pattern[:-1] + '|spray|smoke)')

# The kinds (engine aw_efx.h AW_EFX_MIST .. AW_EFX_BUBBLES). The kind of a model is the activator's own word first, then
# its particle texture's (particle_emitters.kind_of): a waterfall's mist is mist.
KINDS = {'mist': 1, 'spray': 2, 'steam': 3, 'smoke': 4, 'bubbles': 5, 'sparkle': 6}
ID_KINDS = (('bubble', 'bubbles'), ('mist', 'mist'), ('spray', 'spray'), ('steam', 'steam'), ('smoke', 'smoke'))
LOOKS = {'plume': 1, 'puffs': 2, 'rising': 3}
# The kinds chosen by MODEL before the id's word (FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72): an activator whose id names
# no effect, so the room converter keeps it as scenery (its 12-triangle box), and whose particles nothing else draws.
# i/active_dag_port10.nif is 'dagoth ur death sparkles' in Dagoth Ur, Facility Cavern (one placement): two
# NiRotatingParticles systems 64 units apart, each pulled toward the other's emitter by a point gravity (force 450),
# 75 births a second for the first 1.667 s of a 3.333 s cycle, life 3.333 s, additive tx_alpha_heart00 and tx_flare
# (read from the masters 5 December 2026). Every model of MODEL_VARIANTS below is chosen so too (v0.0.72).
# tools/chim/room_effects.py MODEL_KINDS is the same map.
MODEL_KINDS = {'i/active_dag_port10.nif': 'sparkle'}
# PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72 (v0.0.72): the particles of models the rooms keep as models of their own (statics,
# lights, and activators whose id names no effect, which the room converter keeps as scenery), which nothing else
# draws. Each such look is a VARIANT of its kind: a design of its own (VARIANTS), chosen by the variant its room rows
# carry (tools/chim/room_effects.py MODEL_VARIANTS, the same map; engine aw_efx_rules.c AW_EfxDesignOf), drawn under its
# kind's budget. Variant 0 is the kind's own design (DESIGNS): a row without a variant, the outdoor table and DemoWind
# draw that one, as before. (kind, variant, model, look), the systems read from the masters 7 December 2026; the kind
# of a plume decides its rows (room_effects.PLUMES: one at the placement), so the censers, whose emitters the census
# counts as spray (their SuperSpray emitters), are spray plumes.
VARIANTS = (
    ('mist', 1, 'f/furn_mist256.nif', 'plume'),       # 144 in rooms: tx_alpha_mist00, 25 alive in a 256 x 256 x 92 box
    ('mist', 2, 'f/furn_mist512.nif', 'plume'),       # 105 in rooms: the same mist, 50 alive in a 512 x 512 x 92 box
    ('spray', 1, 'l/light_dae_censer.nif', 'plume'),  # 64 lights in rooms: four tx_greenglow streams from the rim
    ('spray', 2, 'l/light_om_censure.nif', 'plume'),  # 12 lights in rooms: four tx_fireglow streams, fading out
    ('steam', 1, 'f/furn_moldcave_pool00.nif', 'puffs'),   # the four cave pools: size 45, rise 75, life 0.62 s
    ('steam', 2, 'f/furn_dwrv_fitting40.nif', 'puffs'),    # size 20, rise 150, life 0.33 s
    ('steam', 3, 'i/in_dwrv_corr2_07.nif', 'puffs'),       # the corridor pipes and the transmission: 40, 120, 1.33 s
    ('steam', 4, 'f/furn_dwrv_dynamo00.nif', 'puffs'),     # 40, 60, 1.33 s
    ('steam', 5, 'f/furn_dwrv_beltdrive00.nif', 'puffs'),  # its first emitter's: 30, 37.5, 0.83 s
    # OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): OUTDOOR_VARIANTS, rising designs that move (motion), read from the
    # masters 8 December 2026
    ('bubbles', 1, 'x/terrain_ashmire_01.nif', 'rising'),  # the ash mires, 78 outdoors: thrown up 75 +- 9, pulled down
    ('bubbles', 2, 'f/act_bm_water_parts.nif', 'rising'),  # the Solstheim ritual parts, one each outdoors: thrown up
    ('bubbles', 3, 'f/act_bm_wind_parts.nif', 'rising'),   # 120 +- 60 from a 260 x 120 box, shrinking over their
    ('bubbles', 4, 'f/act_bm_tree_parts.nif', 'rising'),   # 6.67 s life; each its own texture
    ('bubbles', 5, 'f/act_bm_earth_parts.nif', 'rising'),
    ('bubbles', 6, 'f/act_bm_beast_parts.nif', 'rising'),
    # the Sotha Sil lights' sparks, rooms (the census counts their emitters as spray): thrown all round 30 degrees off
    # straight down at 60 +- 18 and pulled down by two winds of 90 (the _hi lights by one), additive vfx_firelight,
    # shrinking over their last 1 s of 2.33 s; rising designs that move, their rows at the emitters (room_effects MOVING)
    ('spray', 3, 'l/light_sotha_sparks.nif', 'rising'),     # 49 lights
    ('spray', 4, 'l/light_sotha_sparks_hi.nif', 'rising'),  # 12 lights
    # the lava sparks (statics; the census counts their emitters as sparks): thrown all round 72 degrees off straight
    # down at 33.5 (03; 18 degrees under the horizontal) and 88 degrees off straight up at 42.5 (01), pulled up by a
    # wind, 75 born a second, their additive tx_lavaspark drawn as glints (LIT_MODELS); outdoors at their emitters
    # (OUTDOOR_VARIANTS) and, 03, in a room (MODEL_VARIANTS, room_effects MOVING)
    ('sparkle', 1, 'x/ex_lavaspark03.nif', 'rising'),       # 5 outdoors, 1 in a room: size 2, life 0.53 s
    ('sparkle', 2, 'x/ex_lavaspark01.nif', 'rising'),       # 1 outdoors: size 3.5, life 0.6 s
    # LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72 (v0.0.72): the lava river steam's three spark systems (steam_lavariver.nif,
    # an activator: 9 outdoors, 11 in rooms; its steam drawn by the smoke table and its rooms' steam rows), each the
    # design of its own system (EMITTER_VARIANTS): the first two have the lava sparks' numbers but NO wind pulls them, the
    # third is thrown 84 degrees off straight down at 39.2; additive tx_lavaspark, glints (LIT_MODELS)
    ('sparkle', 3, 'steam_lavariver.nif', 'rising'),        # its system 0: 72 degrees off down at 33.5, size 2, 0.53 s
    ('sparkle', 4, 'steam_lavariver.nif', 'rising'),        # its system 1: 88 degrees off up at 42.5, size 3.5, 0.6 s
    ('sparkle', 5, 'steam_lavariver.nif', 'rising'),        # its system 2: 84 degrees off down at 39.2, size 2, 0.53 s
)
# the models drawn with each variant, {model: (kind, variant)}: a model whose system has the same numbers as its
# variant's own model shares it (the cave pools; the corridor pipes and the transmission)
MODEL_VARIANTS = {
    'f/furn_mist256.nif': ('mist', 1), 'f/furn_mist512.nif': ('mist', 2),
    'l/light_dae_censer.nif': ('spray', 1), 'l/light_om_censure.nif': ('spray', 2),
    'f/furn_moldcave_pool00.nif': ('steam', 1), 'f/furn_pycave_pool00.nif': ('steam', 1),
    'f/furn_lavacave_pool00.nif': ('steam', 1), 'f/furn_mudcave_pool00.nif': ('steam', 1),
    'f/furn_dwrv_fitting40.nif': ('steam', 2), 'i/in_dwrv_corr2_07.nif': ('steam', 3),
    'i/in_dwrv_corr2_05.nif': ('steam', 3), 'i/in_dwrv_corr2_06.nif': ('steam', 3),
    'f/furn_dwrv_tranny00.nif': ('steam', 3), 'f/furn_dwrv_dynamo00.nif': ('steam', 4),
    'f/furn_dwrv_beltdrive00.nif': ('steam', 5),
    'l/light_sotha_sparks.nif': ('spray', 3), 'l/light_sotha_sparks_hi.nif': ('spray', 4),
    'x/ex_lavaspark03.nif': ('sparkle', 1)}
MODEL_KINDS.update({model: kind for model, (kind, _variant) in MODEL_VARIANTS.items()})
# OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): the models placed outdoors whose particles no outdoor path drew and whose
# ids name no effect, {model: (kind, variant)}: the ash mires (x/terrain_ashmire_01.nif, placed as terrain_ashmire_02;
# their mud surface stays their drawn model), the five Solstheim ritual parts and the lava sparks (statics). Each
# placement is a row of world/efxplace.dat at its emitter's place (place_rows), drawn with its variant's design, which
# MOVES as the original's particles (design: motion). Apart from MODEL_VARIANTS (the rooms' maps,
# tools/chim/room_effects.py), but for a model a room places too (x/ex_lavaspark03.nif, in one room), which is in both
# with the same kind and variant.
OUTDOOR_VARIANTS = {
    'x/terrain_ashmire_01.nif': ('bubbles', 1), 'f/act_bm_water_parts.nif': ('bubbles', 2),
    'f/act_bm_wind_parts.nif': ('bubbles', 3), 'f/act_bm_tree_parts.nif': ('bubbles', 4),
    'f/act_bm_earth_parts.nif': ('bubbles', 5), 'f/act_bm_beast_parts.nif': ('bubbles', 6),
    'x/ex_lavaspark03.nif': ('sparkle', 1), 'x/ex_lavaspark01.nif': ('sparkle', 2)}
# LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72 (v0.0.72): the models some of whose particle systems another path draws (the lava
# river steam's steam: the smoke table outdoors, its kind's rows in rooms) and the rest nothing, {model: {system index
# (ghostfence_effects.particle_systems' order, the file's): (kind, variant)}}. Each such system is a variant made from
# that system (design's SYSTEM, VARIANT_SYSTEMS), and every placement gets one row of it at that system's emitter,
# outdoors (place_rows) and in rooms (tools/chim/room_effects.py EMITTER_VARIANTS, the same map), beside its other rows.
EMITTER_VARIANTS = {'steam_lavariver.nif': {0: ('sparkle', 3), 1: ('sparkle', 4), 2: ('sparkle', 5)}}
# the system each such variant is made from, {(kind, variant): system index}; every other design is made from its
# model's first system
VARIANT_SYSTEMS = {pair: index for picks in EMITTER_VARIANTS.values() for index, pair in picks.items()}
# The kinds baked over their systems' own cycle (bake_cycle), not as a steady state: frames over one cycle, their rate
# and the frames' longer side in texels (10 frames at 3 a second: the sparkle's 3.333 s cycle exactly; 40 texels, a
# 25 x 40 frame for its 139 x 221 unit stream: 10 KB of the table's resident 64 KB for its one placement, where the
# plumes' 64 made 38 x 61 frames and 23 KB, measured on the game data 5 December 2026).
CYCLES = {'sparkle': (10, 3, 40)}
CYCLE_STEP = 1 / 60              # the cycle's integration step (seconds)

# The design of each kind: the model it is made from (the kind's most placed model of that look; the water spray's
# only one), and its look. One design per kind; every placement of the kind is drawn with it.
DESIGNS = (
    ('mist', 'x/ex_waterfall_mist_01.nif', 'plume'),      # 176 placed, and _s_01 (247) has the same system
    ('spray', 'x/ex_mh_pav_water_spray.nif', 'plume'),    # the Mournhold pavilion's 6
    ('steam', 'x/ex_volcano_steam.nif', 'puffs'),         # 217 placed
    ('smoke', 'chimney_smoke02.nif', 'puffs'),            # the smoke table's chimneys (tx_smokealpha00a: smoke.spr)
    ('bubbles', 'f/active_bubbles00.nif', 'rising'),      # 94 placed, all in rooms
    ('sparkle', 'i/active_dag_port10.nif', 'plume'),      # 1 placed: Dagoth Ur, Facility Cavern (MODEL_KINDS)
)
PUFFS = 3                        # the smoke's puffs a emitter (engine aw_atmos.c SMOKE_PUFFS)
PLUME_FPS = 5                    # the plume's frames a second (the glow's, aw_atmos.c GLOW_FPS)
RISING_SIDE = 8                  # texels across a bubble
RISING_CUT = 40                  # a bubble texel shows where its alpha passes this (of 255)
LIT_SIDE = 32                    # texels across a glint frame (LIT_MODELS: glint_frame)
# OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): the models whose particle texture is additive dots on a clear square
# (tx_lavaspark: about 15 orange dots, 4,061 of 4,096 texels under alpha 16, blended source alpha onto the scene),
# drawn as glints (glint_frame): each dot that adds light past RISING_CUT stays a texel of a LIT_SIDE frame, and the
# engine's nearest texel lights a pixel only where a dot falls on it, as the original's do unfiltered; a spark under a
# pixel samples the frame's middle, a hole, so it shows nothing far off, as the original's do once its texture is
# averaged (to 0.3 % of its colour). The kinds' own designs and every other variant keep the alpha cut. The lava river
# steam's spark systems draw the same texture (LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72).
LIT_MODELS = frozenset({'x/ex_lavaspark03.nif', 'x/ex_lavaspark01.nif', 'steam_lavariver.nif'})

# Two files, as the glow's world/glow.awg and glow.spr (engine aw_efx.h): the designs hold no pixels, so the image's sky
# palette overlay passes them by as a known opaque format (.dat); the frames are one Quake sprite, whose pixels the
# overlay keeps off the sky bank as it does every sprite's (tools/sky_palette_overlay.py: no new format, so no re-key).
# id1/world/efx.dat: AWX_HEAD ('AWX1', version, designs, frames, 0, the sprite's bytes), then designs x AWX_DESIGN:
# <10B> kind, look, first frame, frames, frames a second, count (a plume 1, the puffs or the live bubbles of one
# emitter), r, g, b (the colour its particles show: tools/particle_emitters.py emitter_colour, the particle texture's
# mean times the colour keys' over the life, each alpha weighted; the steam's and the smoke's puffs are drawn
# see-through in it), flags (bit 0 additive); <2H> width and height
# (original units: a plume's extent; a puff's or a bubble's particle size, then 0); <3h> the plume's centre from its
# model's origin in the model frame (original units; the game turns it by the placement and scales it); <3H> rise
# (original units over a life: speed x life), life (ms), grow (ms, 0 none); <3b> direction x 127 in the model frame;
# <B> variant (0 the kind's own design; VARIANTS: written 0 up to v0.0.72-dev7, the byte the engine did not read);
# <H> birth rate x 10 a second; then (version 2, OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72, v0.0.72; a version 1 row ends here,
# AWX_DESIGN_V1) the rising look's motion, all 0 for a design that does not move (the rule of before): <2B> its start
# box's sides along the model's x and y (original units / AWX_BOX_STEP), <h> its pull along the vertical (original units
# a second squared, + up), <3B> its cone (its throw's spread across the direction: the tangent of its angle, at most
# 1), its speed's give or take (a share) and its fade (the share of its life it shrinks over), each x 255, <B> its
# throw's flags (AWX_RING: thrown all round the direction at the cone's angle, not within it; the Sotha Sil sparks';
# AWX_WIDE: the cone byte is the throw's angle off the direction, 0 to 90 degrees in 255 steps (angle_byte), and the
# rise the whole speed x life, for a throw past the tangent's 45 degrees; the lava sparks').
# The designs: DESIGNS in their order, then VARIANTS; a variant whose frames are byte for
# byte an earlier design's shares them (the steam variants share the steam's: one texture, one sprite), the kinds' own
# designs are laid out as before (lay_out), so every design and frame before the variants is the same bytes as a table
# without them.
# id1/world/efx.spr: IDSP version 1 facing the view, every design's frames in order as single frames, each its own size
# (the layout of tools/particle_emitters.py smoke_sprite), palette index 255 a hole.
EFX_TABLE = 'world/efx.dat'
EFX_SPRITE = 'world/efx.spr'
RECEIPT = 'effect-kinds.json'
AWX_MAGIC = b'AWX1'
AWX_VERSION = 2
AWX_HEAD = struct.Struct('<4sHHHHI')
AWX_DESIGN = struct.Struct('<10B2H3h3H3bBH2Bh4B')
AWX_DESIGN_V1 = struct.Struct('<10B2H3h3H3bBH')      # a version 1 row: version 2's first 32 bytes
AWX_BOX_STEP = 4.0               # original units a step of the start box's bytes (engine aw_efx.h AW_EFX_BOX_STEP)
AWX_RING = 1                     # byte 39's bit: the throw all round its direction (engine aw_efx.h AW_EFX_RING)
AWX_WIDE = 2                     # byte 39's bit: byte 36 the throw's angle, the rise its whole speed (aw_efx.h AW_EFX_WIDE)
FULL_TURN = math.pi - 0.01       # a horizontal spread of a half turn either way: the throw goes all round
WIDE_FROM = math.pi / 4          # a ring thrown further off its direction than this is WIDE (the cone byte's tangent 1)
AWX_DESIGNS_MAX = 32
AWX_FRAMES_MAX = 128
AWX_SIDE_MAX = 128
AWX_BYTES_MAX = 65536            # the two files' resident budget (the plan of 4 December 2026: under 40 KB for these five)
IDSP_HEAD = struct.Struct('<4siifiiifi')
IDSP_FRAME = struct.Struct('<5i')

# The placements outdoors (EFFECT-ACTIVATORS-DRAWN-72 step 3; engine aw_efx_world.c EFX_PLACE_*): the plume kinds' effect
# activators that no outdoor path drew (the waterfalls' mist, the Mournhold pavilion's spray: particles only, no drawn
# shape), and since v0.0.72 the rising particles of OUTDOOR_VARIANTS (OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72: the ash
# mires, the Solstheim ritual parts), a row at each one's emitter; the volcanoes' steam and the chimneys' smoke keep
# world/smoke.aws (tools/particle_emitters.py smoke_table), the rooms' effects are rows of their room maps
# (tools/chim/room_effects.py). id1/world/efxplace.dat: "AWXP" <I> rows,
# rows sorted by cell (x, then y), PLACE_ROW each: <hh> exterior cell of the placement, <3f> its position (original
# units; a district the build presents as exterior cells at its moved place, tools/presented_exterior.py moved_position),
# <B> kind (KINDS), <bb> its turn about the vertical (cos, sin x 127: where its model's +X points), <B> its design's
# variant (VARIANTS; 0 the kind's own design, the plume kinds' rows; OUTDOOR_VARIANTS' rows their own; the engine
# reads it since v0.0.72), <H> its scale x 1000, <I> its reference (the world change list's key, tools/world_barriers.py reference_key: a script's Disable hides
# it; the census credits it). A .dat, so the image's palette overlay passes it by (no pixels, no new format).
EFX_PLACES = 'world/efxplace.dat'
PLACE_MAGIC = b'AWXP'
PLACE_ROW = struct.Struct('<hh3fBbbBHI')
PLACE_ROWS_MAX = 4096
PLACE_KINDS = ('mist', 'spray')
CELL = 8192.0
# the settings (engine aw_efx_world.c; not saved, stated by the image's default-game.cfg): on, each kind its own budget
# (the rule of step 3; 0 the frame's budget to the nearest first), the range in local units, the frame's pixel budget,
# and the thrown particles' rows (the lava sparks, the Sotha Sil lights' sparks) chosen and budgeted apart from the
# nearest rows (LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72; 0 among them, the rule of before)
EFX_CONFIG = ('aw_efx 1', 'aw_efx_rule 1', 'aw_efx_range 2048', 'aw_efx_pixels 6000', 'aw_efx_apart 1')


def kind_of(object_id, systems, model=None):
    """The effect kind of an activator by its MODEL (MODEL_KINDS), else its id, else by the first of its particle
    systems' textures that names a kind (a bubble texture is the bubbles kind); None for none.
    tools/chim/room_effects.py kind_of is the same rule."""
    by_model = MODEL_KINDS.get((model or '').replace('\\', '/').casefold())
    if by_model:
        return by_model
    low = (object_id or '').casefold()
    for word, kind in ID_KINDS:
        if word in low:
            return kind
    from particle_emitters import kind_of as emitter_kind
    for system in systems:
        kind = emitter_kind('', system.get('texture', ''), '')
        kind = {'bubble': 'bubbles'}.get(kind, kind)
        if kind in KINDS:
            return kind
    return None


def drawn_triangles(raw, N):
    """(triangles, [shape names]) of the NIF's shapes drawn: reached from a root through nodes none of which is hidden
    (flags bit 1) or a collision root, and no editor marker (OpenMW nifloader: a node named EditorMarker, or a shape
    under one, is not drawn in the game)."""
    data = N.Data()
    data.read(io.BytesIO(raw))
    triangles, names = 0, []

    def walk(node):
        nonlocal triangles
        if node is None or int(getattr(node, 'flags', 0)) & 1 or type(node).__name__ == 'RootCollisionNode':
            return
        name = getattr(node, 'name', b'')
        name = name.decode('cp1252', 'replace') if isinstance(name, bytes) else str(name or '')
        if 'editormarker' in name.casefold():
            return
        if type(node).__name__ in ('NiTriShape', 'NiTriStrips'):
            shape = getattr(node, 'data', None)
            if shape is not None:
                triangles += int(getattr(shape, 'num_triangles', 0) or 0)
                names.append(name)
            return
        for child in getattr(node, 'children', None) or []:
            walk(child)
    for root in data.roots:
        walk(root)
    return triangles, names


def _round(value, places=2):
    if isinstance(value, float):
        return round(value, places)
    if isinstance(value, (list, tuple)):
        return [_round(v, places) for v in value]
    return value


def system_numbers(system):
    """The plain numbers of one particle system (ghostfence_effects.particle_systems) for the report."""
    emitter, particles = system['emitter'], system['particles']
    return {'texture': system['texture'], 'additive': system['additive'], 'rate': _round(system['rate'], 3),
            'lifetime': _round(system['lifetime']), 'lifetime_random': _round(system['lifetime_random']),
            'speed': _round(system['speed']), 'speed_random': _round(system['speed_random']),
            'size': _round(system['size']), 'vertical': _round(list(system['vertical'])),
            'horizontal': _round(list(system['horizontal'])), 'box': _round(list(system['box'])),
            'emitter_at': _round([float(v) for v in emitter[3, :3]], 1),
            'particles_at': _round([float(v) for v in particles[3, :3]], 1),
            'winds': [[_round(f), _round(list(d))] for f, d in system['winds']], 'point_forces': system['point_forces'],
            'grow': _round(system['grow']), 'fade': _round(system['fade']),
            'colours': [[_round(t), _round(list(c))] for t, c in (system['colours'] or [])],
            'live': live_count(system)}


def live_count(system):
    """The particles alive at once: birth rate x mean life (ghostfence_effects.snapshot's count)."""
    return max(1, int(round(system['rate'] * (system['lifetime'] + system['lifetime_random'] / 2))))


def measure(data_files):
    """{models: [...], by_kind: {...}}: every placed effect activator's model, its kind, placements and systems."""
    from ghostfence_effects import particle_systems
    from prepare_scenery import nif_reader
    N = nif_reader()
    markers = EditorMarkers(data_files, masters=GAME_MASTERS)
    _, objects, _, _, cells = read_masters(data_files, with_cells=True)
    placed = defaultdict(Counter)
    ids = defaultdict(set)
    for _master, cell in cells:
        side = 'interior' if cell['flags'] & 1 else 'exterior'
        for ref in cell['refs']:
            if ref.get('deleted'):
                continue
            object_id = ref.get('id', '').casefold()
            obj = objects.get(object_id)
            if not obj or obj['type'] != 'ACTI':
                continue
            model = obj['model'].replace('\\', '/').casefold()
            if not MEASURED.search(object_id) and model not in MODEL_KINDS and model not in OUTDOOR_VARIANTS:
                continue
            placed[model][side] += 1
            ids[model].add(object_id)
    models, by_kind = [], defaultdict(Counter)
    for model in sorted(placed, key=lambda m: (-sum(placed[m].values()), m)):
        raw = markers.raw(model)
        entry = {'model': model, 'ids': sorted(ids[model]), 'exterior': placed[model]['exterior'],
                 'interior': placed[model]['interior'], 'found': raw is not None}
        outdoor = OUTDOOR_VARIANTS.get(model, (None,))[0]
        if raw is not None:
            systems = particle_systems(raw, N)
            entry['triangles'], entry['shapes'] = drawn_triangles(raw, N)
            entry['nif_bytes'] = len(raw)
            entry['systems'] = [system_numbers(s) for s in systems]
            entry['kind'] = outdoor or (kind_of(entry['ids'][0], systems, model) if entry['ids'] else None)
        else:
            entry['kind'] = outdoor or (kind_of(entry['ids'][0], [], model) if entry['ids'] else None)
        models.append(entry)
        key = entry['kind'] or ('drawn model' if entry.get('triangles') else 'other')
        by_kind[key]['models'] += 1
        by_kind[key]['exterior'] += entry['exterior']
        by_kind[key]['interior'] += entry['interior']
    return {'models': models, 'by_kind': {k: dict(v) for k, v in sorted(by_kind.items())}}


# ---------------------------------------------------------------- the designs

def bake_plume(systems, textures, palette, seed):
    """The plume of a model's particle systems together as frames: {'frames': [(width, height, pixels)], 'centre':
    model-frame point, 'width', 'height' (original units), 'visible': texels shown a frame}. As
    ghostfence_effects.bake, with every system of the model in one picture, each particle in its own system's texture,
    seen along the narrowest horizontal axis, its coverage dithered (the 8-bit view has no blending). An additive
    system is covered like the others (the mist and the spray are not additive)."""
    from ghostfence_effects import GLOW_FRAMES, GLOW_SNAPSHOTS, snapshot
    snaps = [[[(p, r, c, k) for k, sy in enumerate(systems)
               for p, r, c in snapshot(sy, random.Random(seed * 1000 + k * 100 + f * 10 + s))]
              for s in range(GLOW_SNAPSHOTS)] for f in range(GLOW_FRAMES)]
    return plume_picture(snaps, textures, palette)


def plume_picture(snaps, textures, palette, side=None):
    """bake_plume's picture of SNAPS ([frame][snapshot][(position, radius, rgba, system)], GLOW_SNAPSHOTS snapshots a
    frame, each a share of the frame's cover) as bake_plume returns it, SIDE texels along its longer side
    (GLOW_SPRITE_SIZE when None)."""
    import numpy as np
    from PIL import Image
    from ghostfence_effects import BAYER4, GLOW_SNAPSHOTS, GLOW_SPRITE_SIZE, _nearest
    GLOW_SPRITE_SIZE = side or GLOW_SPRITE_SIZE     # noqa: N806 (the glow's name, this picture's side)
    allp = np.array([p for frame in snaps for snap in frame for p, _, _, _ in snap])
    radius = max(r for frame in snaps for snap in frame for _, r, _, _ in snap)
    flat = allp[:, :2] - allp[:, :2].mean(axis=0)
    _, _, vt = np.linalg.svd(flat, full_matrices=False)
    u_axis = np.array([vt[0][0], vt[0][1], 0.0])
    w_axis = np.array([-u_axis[1], u_axis[0], 0.0])
    us, zs = allp @ u_axis, allp[:, 2]
    u0, u1, z0, z1 = us.min() - radius, us.max() + radius, zs.min() - radius, zs.max() + radius
    width, height = float(u1 - u0), float(z1 - z0)
    if width >= height:
        tw, th = GLOW_SPRITE_SIZE, max(8, int(round(GLOW_SPRITE_SIZE * height / width)))
    else:
        tw, th = max(8, int(round(GLOW_SPRITE_SIZE * width / height))), GLOW_SPRITE_SIZE
    sw, sh = tw * 2, th * 2
    scale_u, scale_z = sw / width, sh / height
    images = []
    for tex in textures:
        tex = tex if tex is not None else np.ones((8, 8, 4))
        images.append(Image.fromarray((np.clip(tex, 0, 1) * 255).astype(np.uint8), 'RGBA'))
    cache = {}
    frames, visible = [], []
    threshold = np.array([[(BAYER4[y % 4][x % 4] + 0.5) / 16 for x in range(tw)] for y in range(th)])
    for frame in snaps:
        rgb = np.zeros((sh, sw, 3))
        cover_log = np.zeros((sh, sw))
        weight = np.zeros((sh, sw))
        for snap in frame:
            for p, r, c, k in snap:
                n = max(1, int(round(2 * r * scale_u)))
                if (k, n) not in cache:
                    cache[(k, n)] = np.asarray(images[k].resize((n, n), Image.Resampling.BILINEAR), dtype=float) / 255.0
                t = cache[(k, n)]
                cx, cy = (p @ u_axis - u0) * scale_u, (z1 - p[2]) * scale_z
                x0, y0 = int(round(cx - n / 2)), int(round(cy - n / 2))
                xa, ya, xb, yb = max(0, x0), max(0, y0), min(sw, x0 + n), min(sh, y0 + n)
                if xa >= xb or ya >= yb:
                    continue
                patch = t[ya - y0:yb - y0, xa - x0:xb - x0]
                a = patch[:, :, 3] * c[3] / GLOW_SNAPSHOTS
                cover_log[ya:yb, xa:xb] += np.log(np.clip(1 - a, 1e-6, 1))
                rgb[ya:yb, xa:xb] += patch[:, :, :3] * np.array(c[:3]) * a[:, :, None]
                weight[ya:yb, xa:xb] += a
        weight = weight.reshape(th, 2, tw, 2).mean(axis=(1, 3))
        cover = 1 - np.exp(cover_log.reshape(th, 2, tw, 2).mean(axis=(1, 3)))
        colour = rgb.reshape(th, 2, tw, 2, 3).mean(axis=(1, 3)) / np.maximum(1e-9, weight[:, :, None]) * 255
        show = cover > threshold
        index = _nearest(palette, np.clip(colour.reshape(-1, 3), 0, 255)).reshape(th, tw)
        frames.append(np.where(show, index, 255).astype(np.uint8))
        visible.append(int(show.sum()))
    shown = np.argwhere(np.any(np.stack(frames) != 255, axis=0))
    (ya, xa), (yb, xb) = (shown.min(axis=0), shown.max(axis=0) + 1) if len(shown) else ((0, 0), (th, tw))
    du, dz = width / tw, height / th
    depth = float((allp @ w_axis).mean())
    centre = u_axis * (u0 + du * (xa + xb) / 2) + w_axis * depth + np.array([0.0, 0.0, z1 - dz * (ya + yb) / 2])
    cut = [(int(xb - xa), int(yb - ya), f[ya:yb, xa:xb].tobytes()) for f in frames]
    return {'frames': cut, 'centre': [float(v) for v in centre], 'width': float(du * (xb - xa)),
            'height': float(dz * (yb - ya)), 'visible': visible, 'particles': len(snaps[0][0])}


def cycle_numbers(raw, N):
    """[{...}] of every particle system of a NIF in tools/ghostfence_effects.py particle_systems' order (a controller
    with its emitter and its particles node reached from a root): what the steady-state snapshot leaves out, read from
    the controller and its modifiers: 'cycle' (the controller's start and stop time: its time loops over them, OpenMW
    nifosg controller.cpp, flags 0x8 active, cycle type 0 loop), 'emit' (its emit start and stop time: births only in that
    window of each cycle) and 'points' [(force, (x, y, z) in the particles node's frame)] of its point gravities
    (NiGravity type 1: OpenMW particle.cpp GravityAffector, the velocity changes by the unit vector toward the point x
    force x 1.6 x dt, whatever the distance)."""
    data = N.Data()
    data.read(io.BytesIO(raw))
    reached = set()

    def walk(node):
        if node is None or id(node) in reached or not isinstance(node, N.NiAVObject):
            return
        reached.add(id(node))
        for child in getattr(node, 'children', None) or []:
            walk(child)
    for root in data.roots:
        walk(root)
    out = []
    for block in data.blocks:
        if type(block).__name__ != 'NiParticleSystemController':
            continue
        if block.emitter is None or block.target is None or id(block.emitter) not in reached or \
                id(block.target) not in reached:
            continue
        points, modifier = [], block.particle_extra
        while modifier is not None:
            if type(modifier).__name__ == 'NiGravity' and int(modifier.type) != 0:
                points.append((float(modifier.force), _vec3(modifier.position)))
            modifier = modifier.next_modifier
        out.append({'cycle': (float(block.start_time), float(block.stop_time)),
                    'emit': (float(block.emit_start_time), float(block.emit_stop_time)), 'points': points})
    return out


def _vec3(v):
    return (float(v.x), float(v.y), float(v.z))


def cycle_paths(system, extra, rng, step=CYCLE_STEP):
    """One cycle of SYSTEM's particles (ghostfence_effects.particle_systems) with EXTRA (cycle_numbers): [(birth time,
    life, positions [steps x 3] every STEP seconds from the birth, model frame)], each particle born at the system's
    birth rate within the emit window of the cycle, thrown as the snapshot throws it (direction within the cones,
    speed, the start box), moved by the winds and pulled toward each point gravity (the point in the particles node's
    frame, model frame through its matrix), integrated every STEP (OpenMW moves a particle by its velocity each frame)."""
    import numpy as np
    from ghostfence_effects import GRAVITY_GAIN
    emitter, particles = system['emitter'], system['particles']
    start, stop = extra['emit']
    period = extra['cycle'][1] - extra['cycle'][0]
    births = int(math.floor(max(0.0, min(stop, extra['cycle'][1]) - start) * system['rate'] + 1e-6))
    wind = np.zeros(3)
    for force, direction in system['winds']:
        d = np.array(direction) @ particles[:3, :3]
        n = float(np.linalg.norm(d))
        if n > 0:
            wind += d / n * force * GRAVITY_GAIN
    points = [(force * GRAVITY_GAIN, np.append(np.array(p), 1.0) @ particles) for force, p in extra['points']]
    vdir, vang = system['vertical']
    hdir, hang = system['horizontal']
    low, high = system['speed'] - system['speed_random'] / 2, system['speed'] + system['speed_random'] / 2
    out = []
    for i in range(births):
        birth = start + i / system['rate']
        life = max(1e-3, system['lifetime'] + system['lifetime_random'] * rng.random())
        h = hdir + hang * (2 * rng.random() - 1)
        v = vdir + vang * (2 * rng.random() - 1)
        direction = np.array((math.sin(v) * math.cos(h), math.sin(v) * math.sin(h), math.cos(v))) @ emitter[:3, :3]
        velocity = direction * (low + (high - low) * rng.random())
        position = emitter[3, :3] + np.array([(rng.random() - 0.5) * d for d in system['box']]) @ emitter[:3, :3]
        path = []
        for _ in range(int(math.ceil(min(life, 3 * period) / step)) + 1):
            path.append(position.copy())
            pull = wind.copy()
            for force, at in points:
                d = at[:3] - position
                n = float(np.linalg.norm(d))
                if n > 1e-6:
                    pull += d / n * force
            velocity = velocity + pull * step
            position = position + velocity * step
        out.append((birth, life, np.array(path)))
    return out


def bake_cycle(systems, extras, textures, palette, seed, frames, period, side=None):
    """The plume of a model whose systems pulse (an emit window within a looping controller, point gravities: the
    sparkle) as FRAMES moments of one cycle of PERIOD seconds, each moment's picture the share of GLOW_SNAPSHOTS
    instants across its own span (as bake_plume's frames): every particle alive at the instant, from this cycle or the
    two before (a life can outlast its cycle), at its age's place, size (grow and fade) and colour; bake_plume's
    picture otherwise (plume_picture)."""
    from ghostfence_effects import GLOW_SNAPSHOTS, colour_at
    paths = [cycle_paths(sy, ex, random.Random(seed * 1000 + k * 100)) for k, (sy, ex) in enumerate(zip(systems, extras))]
    snaps = []
    for f in range(frames):
        frame = []
        for s in range(GLOW_SNAPSHOTS):
            t = (f + (s + 0.5) / GLOW_SNAPSHOTS) * period / frames
            snap = []
            for k, (sy, born) in enumerate(zip(systems, paths)):
                for birth, life, path in born:
                    for back in range(3):
                        age = t - birth + back * period
                        if not 0 <= age < life:
                            continue
                        size = sy['size']
                        if sy['grow'] > 0 and age < sy['grow']:
                            size *= age / sy['grow']
                        if sy['fade'] > 0 and life - age < sy['fade']:
                            size *= (life - age) / sy['fade']
                        if size > 0:
                            snap.append((path[min(len(path) - 1, int(age / CYCLE_STEP))], size,
                                         colour_at(sy['colours'], age / life), k))
            frame.append(snap)
        snaps.append(frame)
    out = plume_picture(snaps, textures, palette, side)
    out['period'] = period
    return out


def sprite_frames(raw):
    """[(width, height, pixels)] of a Quake sprite (IDSP version 1, single frames: the layout of
    tools/particle_emitters.py smoke_sprite)."""
    magic, version, _kind, _radius, _w, _h, count, _beam, _sync = IDSP_HEAD.unpack_from(raw, 0)
    if magic != b'IDSP' or version != 1:
        raise ValueError('Not a sprite')
    at, out = IDSP_HEAD.size, []
    for _ in range(count):
        _type, _ox, _oy, w, h = IDSP_FRAME.unpack_from(raw, at)
        at += IDSP_FRAME.size
        out.append((w, h, bytes(raw[at:at + w * h])))
        at += w * h
    return out


def glint_frame(image, palette, side=LIT_SIDE):
    """A SIDE square frame of an additive texture IMAGE (RGBA) of scattered dots (LIT_MODELS): of each block of texels
    the one that adds the most over black (its brightest channel times its alpha), shown in its own colour where that
    passes RISING_CUT, else a hole; so every dot bright enough stays a texel, where a box of the block would average it
    away (tx_lavaspark: 4,061 of its 4,096 texels under alpha 16, its brightest boxed texel 6 of 255)."""
    from PIL import Image
    w, h = image.size
    px = image.load()
    colours, shown = [], []
    for y in range(side):
        for x in range(side):
            best, lit = (0, 0, 0), -1.0
            for v in range(y * h // side, max(y * h // side + 1, (y + 1) * h // side)):
                for u in range(x * w // side, max(x * w // side + 1, (x + 1) * w // side)):
                    r, g, b, a = px[u, v]
                    if max(r, g, b) * a / 255.0 > lit:
                        best, lit = (r, g, b), max(r, g, b) * a / 255.0
            colours.append(best)
            shown.append(lit > RISING_CUT)
    flat = Image.new('RGB', (side, side))
    flat.putdata(colours)
    pal = Image.new('P', (1, 1))
    pal.putpalette(palette)
    indices = flat.quantize(palette=pal, dither=Image.Dither.NONE).tobytes()
    return side, side, bytes(i if s and i != 255 else 255 for i, s in zip(indices, shown))


def rising_frame(data_files, palette, texture, lit=False):
    """One RISING_SIDE square frame of a bubble from its particle texture (alpha past RISING_CUT shows), or None. LIT:
    an additive texture of scattered dots, its frame glint_frame's (LIT_SIDE across, cut on each texel's light)."""
    from PIL import Image
    from particle_emitters import _read, _sources
    _, files = _sources(data_files)
    for ext in ('.dds', '.tga', '.bmp'):
        source = files.get('textures/' + texture + ext)
        if source is None:
            continue
        try:
            image = Image.open(io.BytesIO(_read(source))).convert('RGBA')
        except Exception:
            continue
        if lit:
            return glint_frame(image, palette)
        image = image.resize((RISING_SIDE, RISING_SIDE), Image.Resampling.BOX)
        pal = Image.new('P', (1, 1))
        pal.putpalette(palette)
        indices = image.convert('RGB').quantize(palette=pal, dither=Image.Dither.NONE).tobytes()
        alpha = image.tobytes()[3::4]
        return (RISING_SIDE, RISING_SIDE, bytes(i if a > RISING_CUT and i != 255 else 255 for i, a in zip(indices, alpha)))
    return None


def emitter_direction(system):
    """The system's mean throw (vertical and horizontal direction) in the model frame, a unit vector."""
    import numpy as np
    v, h = system['vertical'][0], system['horizontal'][0]
    d = np.array((math.sin(v) * math.cos(h), math.sin(v) * math.sin(h), math.cos(v))) @ system['emitter'][:3, :3]
    n = float(np.linalg.norm(d))
    return tuple(float(x) / n for x in d) if n > 0 else (0.0, 0.0, 1.0)


def throw(system):
    """How SYSTEM throws its particles, for a rising design that moves: (direction, along, cone, ring). The original
    (OpenMW's emitter) turns the emitter's axis by the vertical angle (give or take its spread) toward the horizontal
    angle (give or take its spread). A horizontal spread of a half turn either way (FULL_TURN) throws all round the axis:
    the direction is the axis (the way the vertical angle leans: up it for less than a quarter turn, down it past one),
    ALONG the share of the speed along it (the cosine of the angle off it), the CONE the tangent of that angle and RING
    true when the vertical spread is smaller than the angle (a ring, not a filled cone; the Sotha Sil sparks: 0.52 +-
    0.02 rad). Otherwise the mean throw (emitter_direction), all its speed along it, the cone the tangent of the
    vertical spread, no ring. The cone at most 1 (45 degrees, the byte's); a ring past that is WIDE (motion), its angle
    kept instead (the lava sparks: 72 and 88 degrees)."""
    import numpy as np
    v, dv = float(system['vertical'][0]), abs(float(system['vertical'][1]))
    if abs(float(system['horizontal'][1])) >= FULL_TURN:
        lean = v if v <= math.pi / 2 else math.pi - v
        up = 1.0 if v <= math.pi / 2 else -1.0
        axis = np.array((0.0, 0.0, up)) @ np.asarray(system['emitter'], dtype=float)[:3, :3]
        n = float(np.linalg.norm(axis))
        direction = tuple(float(x) / n for x in axis) if n > 0 else (0.0, 0.0, 1.0)
        ring = lean > dv
        angle = lean if ring else lean + dv
        return direction, math.cos(lean) if ring else 1.0, min(1.0, math.tan(min(angle, math.pi / 4))), ring
    return emitter_direction(system), 1.0, min(1.0, math.tan(min(dv, math.pi / 4))), False


def motion(system):
    """OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): how the particles of SYSTEM (ghostfence_effects.particle_systems)
    move, as cycle_paths moves them, for a rising design that moves (efx.dat version 2's bytes 32 to 39, engine
    aw_efx_rules.c): {'box': [x, y] its start box's sides along the model's x and y (original units: the emitter's box
    through its matrix), 'pull': its winds along the vertical (original units a second squared, + up: each wind's
    direction through the particles node's matrix, times its force and GRAVITY_GAIN), 'cone': its throw's spread across
    its direction (throw: the tangent of its angle, at most 1), 'spread': its speed's give or take (speed_random / 2 /
    speed: cycle_paths throws at speed +- speed_random / 2), 'fade': the share of its life it shrinks over (at most 1),
    'ring': thrown all round its direction at the cone's angle (throw)}; and for a ring thrown more than 45 degrees off
    its direction, past the cone byte's tangent (the lava sparks), 'wide': True and 'angle': that angle (radians; the
    row then holds the angle, WIDE)."""
    import numpy as np
    from ghostfence_effects import GRAVITY_GAIN
    axes = np.abs(np.asarray(system['emitter'], dtype=float)[:3, :3])
    box = np.asarray(system['box'], dtype=float) @ axes
    pull = 0.0
    for force, direction in system['winds']:
        d = np.asarray(direction, dtype=float) @ np.asarray(system['particles'], dtype=float)[:3, :3]
        n = float(np.linalg.norm(d))
        if n > 0:
            pull += float(d[2]) / n * float(force) * GRAVITY_GAIN
    speed, life = float(system['speed']), float(system['lifetime'])
    _direction, _along, cone, ring = throw(system)
    out = {'box': [round(float(box[0]), 3), round(float(box[1]), 3)], 'pull': round(pull, 3), 'cone': round(cone, 4),
           'spread': round(min(1.0, float(system['speed_random']) / 2 / speed), 4) if speed > 0 else 0.0,
           'fade': round(min(1.0, float(system['fade']) / life), 4) if life > 0 else 0.0, 'ring': ring}
    v = float(system['vertical'][0])
    lean = min(v, math.pi - v)
    if ring and lean > WIDE_FROM:
        out.update(wide=True, angle=round(lean, 4))
    return out


def angle_byte(angle):
    """Byte 36 of a WIDE design: its throw's ANGLE off its direction (radians, 0 to a quarter turn) in 255 steps (engine
    aw_efx.h AW_EFX_WIDE_STEP)."""
    return max(0, min(255, int(round(float(angle) / (math.pi / 2) * 255))))


def design(kind, model, look, raw, N, files, data_files, palette, moves=False, system=0):
    """(design dict, frames) of one kind from its model, None when the model has no particle system (or none of index
    SYSTEM). MOVES: a rising design that moves as the original's particles (the rising VARIANTS: its 'motion', its
    direction and rise by its throw). SYSTEM: the particle system a rising design is made from (VARIANT_SYSTEMS: the
    lava river steam's spark systems), its model's first one for every other design."""
    from ghostfence_effects import _texture_rgba, particle_systems
    from particle_emitters import emitter_colour, smoke_sprite, texture_colour
    systems = particle_systems(raw, N) if raw else []
    if not 0 <= system < len(systems):
        return None
    first = systems[system]
    # SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: the colour its puffs are drawn in (the engine's see-through tint), the texture's
    # mean times its colour keys', as the smoke table's rows
    rgb = emitter_colour(texture_colour(files, first['texture']), first.get('colours'))
    d = {'kind': kind, 'model': model, 'look': look, 'texture': first['texture'], 'rgb': list(rgb),
         'additive': bool(first['additive']), 'rate': first['rate'], 'life': first['lifetime'],
         'rise': first['speed'] * first['lifetime'], 'grow': first['grow'], 'direction': emitter_direction(first),
         'centre': [0.0, 0.0, 0.0], 'systems': len(systems), 'fps': 0}
    if look == 'plume' and kind in CYCLES:
        count, fps, side = CYCLES[kind]
        extras = cycle_numbers(raw, N)
        if len(extras) != len(systems):
            return None
        cycle = extras[0]['cycle']
        b = bake_cycle(systems, extras, [_texture_rgba(files, s['texture']) for s in systems], palette, KINDS[kind],
                       count, cycle[1] - cycle[0], side)
        frames = b['frames']
        d.update(width=b['width'], height=b['height'], centre=b['centre'], count=1, fps=fps,
                 visible_texels=b['visible'], particles=b['particles'], period=b['period'],
                 point_gravities=sum(len(e['points']) for e in extras), emit=list(extras[0]['emit']))
    elif look == 'plume':
        b = bake_plume(systems, [_texture_rgba(files, s['texture']) for s in systems], palette, KINDS[kind])
        frames = b['frames']
        d.update(width=b['width'], height=b['height'], centre=b['centre'], count=1, fps=PLUME_FPS,
                 visible_texels=b['visible'], particles=b['particles'])
    elif look == 'puffs':
        sprite = smoke_sprite(data_files, palette, texture=first['texture'])
        if sprite is None:
            return None
        frames = sprite_frames(sprite)
        d.update(width=first['size'], height=0.0, count=PUFFS)
    else:
        # an additive texture of dots (LIT_MODELS, the lava sparks): its glints, cut on each texel's light
        frame = rising_frame(data_files, palette, first['texture'], lit=model in LIT_MODELS and first['additive'])
        if frame is None:
            return None
        frames = [frame]
        d.update(width=first['size'], height=0.0, count=live_count(first))
        if moves:
            # thrown all round its axis (throw): the direction is the axis, the rise its speed along it; a wide throw's
            # rise its whole speed, the engine splitting it by the angle
            direction, along, _cone, _ring = throw(first)
            m = motion(first)
            d.update(motion=m, direction=direction,
                     rise=first['speed'] * (1.0 if m.get('wide') else along) * first['lifetime'])
    return d, frames


def _share(value):
    return max(0, min(255, int(round(float(value) * 255))))


def motion_bytes(m):
    """The version 2 tail of a design row (bytes 32 to 39) of its motion M (motion; None or {}: all 0, the design does
    not move)."""
    m = m or {}
    box = m.get('box') or (0.0, 0.0)
    return (max(0, min(255, int(round(float(box[0]) / AWX_BOX_STEP)))),
            max(0, min(255, int(round(float(box[1]) / AWX_BOX_STEP)))),
            max(-32768, min(32767, int(round(float(m.get('pull', 0.0)))))),
            angle_byte(m['angle']) if m.get('wide') else _share(m.get('cone', 0.0)), _share(m.get('spread', 0.0)),
            _share(m.get('fade', 0.0)), (AWX_RING if m.get('ring') else 0) | (AWX_WIDE if m.get('wide') else 0))


def efx_bytes(designs, frames):
    """(world/efx.dat, world/efx.spr) of DESIGNS (each with 'frame0' and 'frame_count'; a design that moves its
    'motion') and FRAMES [(width, height, pixels)]."""
    rows = []
    for d in designs:
        r, g, b = (max(0, min(255, int(v))) for v in d['rgb'])
        rows.append(AWX_DESIGN.pack(
            KINDS[d['kind']], LOOKS[d['look']], d['frame0'], d['frame_count'], d['fps'], min(255, d['count']), r, g, b,
            1 if d['additive'] else 0, min(65535, int(round(d['width']))), min(65535, int(round(d['height']))),
            *(max(-32768, min(32767, int(round(c)))) for c in d['centre']),
            min(65535, int(round(d['rise']))), min(65535, int(round(d['life'] * 1000))),
            min(65535, int(round(d['grow'] * 1000))), *(max(-127, min(127, int(round(c * 127)))) for c in d['direction']),
            int(d.get('variant', 0)), min(65535, int(round(d['rate'] * 10))), *motion_bytes(d.get('motion'))))
    from ghostfence_effects import sprite_bytes      # the glow's sprite writer: single frames, each its own size
    sprite = sprite_bytes(frames)
    table = AWX_HEAD.pack(AWX_MAGIC, AWX_VERSION, len(designs), len(frames), 0, len(sprite)) + b''.join(rows)
    return table, sprite


def check_table(designs, frames):
    """The table's limits (the engine's, aw_efx.h): the problems, [] when none."""
    problems = []
    if not 0 < len(designs) <= AWX_DESIGNS_MAX:
        problems.append('%d designs, the engine takes 1 to %d' % (len(designs), AWX_DESIGNS_MAX))
    if not 0 < len(frames) <= AWX_FRAMES_MAX:
        problems.append('%d frames, the engine takes 1 to %d' % (len(frames), AWX_FRAMES_MAX))
    for w, h, px in frames:
        if not (0 < w <= AWX_SIDE_MAX and 0 < h <= AWX_SIDE_MAX) or len(px) != w * h:
            problems.append('a frame of %d x %d (%d bytes)' % (w, h, len(px)))
    size =(AWX_HEAD.size + len(designs) * AWX_DESIGN.size + IDSP_HEAD.size + len(frames) * IDSP_FRAME.size +
            sum(len(f[2]) for f in frames))
    if size > AWX_BYTES_MAX:
        problems.append('%d bytes, past the budget of %d' % (size, AWX_BYTES_MAX))
    return problems


def design_problems(designs):
    """The builder's own rule on the designs it writes (the engine takes any, check_table): one design a kind and
    variant (AW_EfxDesignOf draws a row with the first, so a second would never be drawn), the variant a byte. The
    problems, [] when none."""
    problems, seen = [], set()
    for d in designs:
        key = (d['kind'], d.get('variant', 0))
        if not 0 <= key[1] <= 255:
            problems.append('a %s design of variant %d (a byte)' % key)
        elif key in seen:
            problems.append('two %s designs of variant %d (the engine draws the first)' % key)
        seen.add(key)
    return problems


def all_designs():
    """[(kind, variant, model, look)]: the kinds' own designs (DESIGNS, variant 0), then the VARIANTS, in the table's
    order."""
    return [(kind, 0, model, look) for kind, model, look in DESIGNS] + list(VARIANTS)


def lay_out(made):
    """(designs, frames) of MADE [(design dict, its frames)] in their order: each design's 'frame0' and 'frame_count'.
    A kind's own design (variant 0) gets its frames written after the earlier ones, as every table before the variants
    (two kinds whose frames are alike keep a copy each: those bytes stay as they were); a VARIANT whose frames are byte
    for byte an earlier design's shares those (no frame twice for it)."""
    designs, frames, shared = [], [], {}
    for d, fr in made:
        key = tuple(fr)
        if d.get('variant', 0) and key in shared:
            d['frame0'] = shared[key]
        else:
            d['frame0'] = len(frames)
            shared.setdefault(key, len(frames))
            frames += fr
        d['frame_count'] = len(fr)
        designs.append(d)
    return designs, frames


def efx_table(data_files, palette):
    """(world/efx.dat bytes, world/efx.spr bytes, report): the design of every kind (DESIGNS) and every variant
    (VARIANTS) from the user's own game data."""
    from particle_emitters import _sources
    from prepare_scenery import nif_reader
    N = nif_reader()
    markers = EditorMarkers(data_files, masters=GAME_MASTERS)
    _, files = _sources(data_files)
    made, report = [], {'designs': [], 'missing': []}
    for kind, variant, model, look in all_designs():
        raw = markers.raw(model)
        # every rising variant moves (the outdoor ones, the Sotha Sil sparks); a kind's own design never does
        got = design(kind, model, look, raw, N, files, data_files, palette, moves=look == 'rising' and variant > 0,
                     system=VARIANT_SYSTEMS.get((kind, variant), 0)) if raw else None
        if got is None:
            report['missing'].append({'kind': kind, 'variant': variant, 'model': model,
                                      'why': 'no model' if not raw else 'no particle system or texture'})
            continue
        got[0]['variant'] = variant
        made.append(got)
    designs, frames = lay_out(made)
    for d, fr in made:
        row = {k: _round(v, 3) for k, v in d.items()}
        row['frame_sizes'] = [[w, h] for w, h, _ in fr]
        report['designs'].append(row)
    problems = design_problems(designs) + check_table(designs, frames)
    if problems:
        raise ValueError('effect table: ' + '; '.join(problems))
    table, sprite = efx_bytes(designs, frames)
    report['bytes'] = len(table) + len(sprite)
    report['table_bytes'], report['sprite_bytes'] = len(table), len(sprite)
    report['frames'] = len(frames)
    return table, sprite, report


def read_efx_table(table, sprite):
    """(designs, frames) of world/efx.dat and world/efx.spr as dicts and (width, height, pixels) (tests,
    measurements, the census): version 2, or version 1 (the engine reads both; its rows' motion 0)."""
    magic, version, ndesigns, nframes, _zero, sprite_bytes = AWX_HEAD.unpack_from(table, 0)
    if magic != AWX_MAGIC or version not in (1, AWX_VERSION):
        raise ValueError('Not an effect table')
    row = AWX_DESIGN if version == AWX_VERSION else AWX_DESIGN_V1
    if len(table) != AWX_HEAD.size + ndesigns * row.size or sprite_bytes != len(sprite):
        raise ValueError('Effect table has the wrong shape')
    names = ('kind', 'look', 'frame0', 'frames', 'fps', 'count', 'r', 'g', 'b', 'flags', 'width', 'height', 'cx', 'cy',
             'cz', 'rise', 'life_ms', 'grow_ms', 'dx', 'dy', 'dz', 'variant', 'rate10', 'box_x', 'box_y', 'pull', 'cone',
             'spread', 'fade', 'throw')
    designs = []
    for i in range(ndesigns):
        values = row.unpack_from(table, AWX_HEAD.size + i * row.size)
        designs.append(dict(zip(names, values + (0,) * (len(names) - len(values)))))
    frames = sprite_frames(sprite)
    if len(frames) != nframes:
        raise ValueError('Effect frames are not the table\'s')
    return designs, frames


# ---------------------------------------------------------------- the placements outdoors

def place_rows(data_files, places=None):
    """(rows, report): every placement outdoors of an effect activator of a PLACE_KINDS kind whose model is particles
    only (a particle system, no drawn shape): an exterior cell's, or one of a district the build presents as exterior
    cells (PLACES: tools/presented_exterior.py build_places; at its moved place, as tools/world_barriers.py
    collision_boxes moves a box). One row a placement, at its origin: the engine adds the design's plume centre, turned
    and scaled by the placement (aw_efx_world.c). And (OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72, v0.0.72) every placement of
    a model of OUTDOOR_VARIANTS, whatever its id, its record type (the lava sparks are statics) and its drawn shape (the
    mires' mud stays their drawn model): one row
    at its first particle system's emitter (the model's emitter place turned and scaled by the placement), of its
    kind and variant; the engine starts that design's particles there, its start box turned the same way. And
    (LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72) every placement of a model of EMITTER_VARIANTS (the lava river steam, an
    activator whose steam the smoke table draws): one row at each listed system's emitter, of that system's kind and
    variant, all with the placement's reference (the engine seeds each row apart). The report: rows by kind and by
    model, the presented ones, the skipped ones."""
    import numpy as np
    from ghostfence_effects import particle_systems
    from prepare_scenery import nif_reader
    from presented_exterior import moved_position
    from world_barriers import master_lists, placement_axes, reference_key
    places = places or {}
    N = nif_reader()
    markers = EditorMarkers(data_files, masters=GAME_MASTERS)
    _, objects, _, _, cells = read_masters(data_files, with_cells=True)
    lists = master_lists(data_files)
    models, rows, seen = {}, [], set()
    by_kind, by_model, skipped, presented = Counter(), Counter(), [], 0
    for master, cell in cells:
        place = None
        if cell['flags'] & 1:
            place = places.get((cell.get('name') or '').casefold())
            if place is None:
                continue
        for ref in cell['refs']:
            if ref.get('deleted'):
                continue
            object_id = ref.get('id', '').casefold()
            obj = objects.get(object_id)
            if not obj or not obj.get('model'):
                continue
            model = obj['model'].replace('\\', '/').casefold()
            outdoor = OUTDOOR_VARIANTS.get(model)
            emitted = EMITTER_VARIANTS.get(model)
            if outdoor is None and emitted is None and (obj['type'] != 'ACTI' or not MEASURED.search(object_id)):
                continue
            if model not in models:
                raw = markers.raw(model)
                models[model] = (particle_systems(raw, N), drawn_triangles(raw, N)[0]) if raw else ([], 0)
            systems, drawn = models[model]
            # (the particle system whose emitter the row stands at, None the placement's origin; kind; variant)
            if emitted is not None:
                picks = [(index, kind, variant) for index, (kind, variant) in sorted(emitted.items())
                         if index < len(systems)]
                if len(picks) < len(emitted):
                    skipped.append({'id': ref.get('id'), 'master': master, 'number': ref['number'],
                                    'why': 'its model has %d particle systems, not the %d listed' % (
                                        len(systems), len(emitted))})
                if not picks:
                    continue
            elif outdoor is not None:
                if not systems:
                    skipped.append({'id': ref.get('id'), 'master': master, 'number': ref['number'],
                                    'why': 'its model has no particle system'})
                    continue
                picks = [(0, outdoor[0], outdoor[1])]
            else:
                kind = kind_of(object_id, systems)
                if kind not in PLACE_KINDS or not systems or drawn:
                    continue
                picks = [(None, kind, 0)]
            key = reference_key(master, ref['number'], lists)
            if key is None or key in seen:
                skipped.append({'id': ref.get('id'), 'master': master, 'number': ref['number'],
                                'why': 'no reference key' if key is None else 'its reference twice'})
                continue
            seen.add(key)
            axes = placement_axes(ref['rotation_radians'])
            scale = float(ref.get('scale', 1) or 1)
            c, s = float(axes[0][0]), float(axes[1][0])
            n = math.hypot(c, s)
            c, s = (c / n, s / n) if n > 1e-6 else (1.0, 0.0)
            for index, kind, variant in picks:
                x, y, z = (float(v) for v in ref['position'])
                if index is not None:
                    at = np.asarray(axes, dtype=float) @ (np.asarray(systems[index]['emitter'], dtype=float)[3, :3] *
                                                          scale)
                    x, y, z = x + float(at[0]), y + float(at[1]), z + float(at[2])
                if place is not None:
                    (cx, cy), (x, y, z) = moved_position(place['offset'], x, y, z)
                    presented += 1
                else:
                    cx, cy = int(math.floor(x / CELL)), int(math.floor(y / CELL))
                rows.append((cx, cy, x, y, z, KINDS[kind], max(-127, min(127, int(round(c * 127)))),
                             max(-127, min(127, int(round(s * 127)))), variant,
                             max(1, min(65535, int(round(scale * 1000)))), key))
                by_kind[kind] += 1
                by_model[model] += 1
    if len(rows) > PLACE_ROWS_MAX:
        raise ValueError('effect placement table exceeds the engine\'s bounds: %d rows' % len(rows))
    rows.sort(key=lambda r: (r[0], r[1], r[2], r[3], r[4], r[10]))
    return rows, {'rows': len(rows), 'by_kind': dict(sorted(by_kind.items())), 'by_model': dict(sorted(by_model.items())),
                  'presented': presented, 'cells': len({(r[0], r[1]) for r in rows}), 'skipped': skipped}


def place_table(rows):
    """world/efxplace.dat of ROWS (place_rows)."""
    return PLACE_MAGIC + struct.pack('<I', len(rows)) + b''.join(PLACE_ROW.pack(*r) for r in rows)


def read_place_table(raw):
    """The rows of world/efxplace.dat as dicts (tests, the census)."""
    if raw[:4] != PLACE_MAGIC:
        raise ValueError('Not an effect placement table')
    count = struct.unpack_from('<I', raw, 4)[0]
    if len(raw) != 8 + count * PLACE_ROW.size:
        raise ValueError('Effect placement table has the wrong shape')
    names = ('cx', 'cy', 'x', 'y', 'z', 'kind', 'cos', 'sin', 'variant', 'scale', 'reference')
    return [dict(zip(names, PLACE_ROW.unpack_from(raw, 8 + i * PLACE_ROW.size))) for i in range(count)]


def presented_places(args):
    """The districts this build presents as exterior cells (tools/prepare_focus.py presented_places, from the image
    step's --presented-receipt and --presented-cells); {} without them."""
    receipt = getattr(args, 'presented_receipt', None)
    if not receipt:
        return {}
    from prepare_focus import presented_places as places_of
    return places_of(receipt, getattr(args, 'presented_cells', '') or '')


def write(args, id1, out):
    """The image step's part (tools/build_aga.py write_effects): id1/world/efx.dat, id1/world/efx.spr, the placements
    outdoors id1/world/efxplace.dat (step 3), the settings' lines at the end of id1/default-game.cfg (EFX_CONFIG) and
    the receipt out/effect-kinds.json. Without the game data no table is written (the engine then says so: DemoWind's
    effects 10 to 14, dbg atmos status)."""
    id1, out = Path(id1), Path(out)
    data = getattr(args, 'data_files', None)
    receipt = {'format': 'AmiWind effect kinds 1'}
    if data:
        palette = (id1 / 'gfx/palette.lmp').read_bytes()
        table, sprite, report = efx_table(data, palette)
        (id1 / 'world').mkdir(parents=True, exist_ok=True)
        (id1 / EFX_TABLE).write_bytes(table)
        (id1 / EFX_SPRITE).write_bytes(sprite)
        receipt['table'] = report
        rows, receipt['places'] = place_rows(data, presented_places(args))
        (id1 / EFX_PLACES).write_bytes(place_table(rows))
    path = id1 / 'default-game.cfg'
    if path.is_file():
        raw = path.read_bytes()
        path.write_bytes(raw + (b'' if raw.endswith(b'\n') else b'\n') + ''.join(line + '\n' for line in EFX_CONFIG)
                         .encode('ascii'))
        receipt['config'] = list(EFX_CONFIG)
    (out / RECEIPT).write_text(json.dumps(receipt, indent=1, default=str) + '\n', encoding='utf-8', newline='\n')
    t, p = receipt.get('table') or {}, receipt.get('places') or {}
    print('Effect kinds: %d designs (%s), %d frames, %d bytes%s; %d placements outdoors (%s; %d presented)' % (
        len(t.get('designs', [])), ', '.join(d['kind'] for d in t.get('designs', [])), t.get('frames', 0),
        t.get('bytes', 0), '; missing ' + ', '.join(m['kind'] for m in t['missing']) if t.get('missing') else '',
        p.get('rows', 0), ', '.join('%s %d' % kv for kv in (p.get('by_kind') or {}).items()) or 'none',
        p.get('presented', 0)), flush=True)
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    m = sub.add_parser('measure', help='every placed effect activator model: kind, placements, systems (read only)')
    m.add_argument('--data-files', type=Path, required=True)
    m.add_argument('--json', type=Path)
    t = sub.add_parser('table', help='the designs of the kinds (world/efx.dat; the frames beside OUT as .spr)')
    t.add_argument('--data-files', type=Path, required=True)
    t.add_argument('--palette', type=Path, required=True)
    t.add_argument('--out', type=Path, required=True)
    t.add_argument('--json', type=Path)
    a = ap.parse_args(argv)
    if a.command == 'table':
        print('=== PHASE 1/1: the designs of the effect kinds ===', flush=True)
        table, sprite, report = efx_table(a.data_files, a.palette.read_bytes())
        a.out.write_bytes(table)
        a.out.with_suffix('.spr').write_bytes(sprite)
        text = json.dumps(report, indent=1, default=str)
        if a.json:
            a.json.write_text(text + '\n', encoding='utf-8', newline='\n')
        print(text)
        return 0
    print('=== PHASE 1/1: the effect activators of the masters, by model ===', flush=True)
    result = measure(a.data_files)
    text = json.dumps(result, indent=1, default=str)
    if a.json:
        a.json.write_text(text + '\n', encoding='utf-8', newline='\n')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
