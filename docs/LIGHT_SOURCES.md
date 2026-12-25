# Light sources: Morrowind lights mapped onto Quake's light machinery

_Last updated with AmiWind v0.0.76-dev3 (24 December 2026)._

<!-- contents start -->
## Contents

- [The census](#the-census)
- [Per cell, not per world](#per-cell-not-per-world)
- [Styles](#styles)
- [Cost on the Amiga](#cost-on-the-amiga)
- [Plan](#plan)
- [From the masters into the image](#from-the-masters-into-the-image)
- [Lights that can be taken and held (v0.0.61)](#lights-that-can-be-taken-and-held-v0061)

<!-- contents end -->

Status: the census and the mapping were done on 7 October 2026 and the converters were wired in v0.0.31, when the
original street lamps, lanterns, wall torches and fires began to light Balmora and Seyda Neen at night. How the lights
of the masters reach the image today, and the census that checks every one of them against a build, is in
[From the masters into the image](#from-the-masters-into-the-image) (v0.0.76). The section at the end covers the lights
that can be taken and held (v0.0.61).

AmiWind runs on AmiQuake, so light sources are handled the way Quake handles
them, not with a new engine feature:

- A light source is a map entity (`light`, and in id's game code
  `light_torch_small_walltorch`, `light_flame_large_yellow`, `light_globe`,
  `light_fluoro`). The light compiler bakes it into the lightmaps (AmiWind
  ships ericw-tools `light`: colour, falloff, styles, surface lights).
- Animated or switchable light uses lightstyles. `R_AnimateLight`
  (`engine/aga/src/r_light.c`) turns a style string into a brightness per
  frame; a surface is rebuilt in the surface cache only when one of its
  styles changes value (`d_surf.c`). Quake allows four styles per face.
- Moving light (the player's torch, guards' torches) uses dynamic lights
  (`cl_dlights`, 32 slots).

Every original light placement therefore becomes a light entity with a style.
Flames on fires, torches, candles and lanterns already come from each light
mesh's own particle emitters (`aw_flame`, drawn with the engine's particle
fire).

## The census

`tools/light_sources.py census Morrowind.esm` reads your own data file and
writes the numbers below (no game data in the report).

574 light types, 18,811 placements. Class comes from the original model and
ID first; the original Fire flag is also set on candles and lanterns, so it
only decides lights that name nothing else.

| Class | Placements | Interior | Exterior | Quake treatment |
| --- | ---: | ---: | ---: | --- |
| Lamp, lantern, streetlight | 6,942 | 6,397 | 545 | `light`; outdoors on the night-lamp style |
| Candle, chandelier | 3,805 | 3,799 | 6 | `light`, style from its flags |
| Fill light (no mesh) | 3,337 | 1,401 | 1,936 | `light`, style from its flags |
| Torch (wall, tiki) | 1,829 | 1,760 | 69 | `light` + flame |
| Fire (brazier, pit fire, flame light) | 1,263 | 1,189 | 74 | `light` + flame |
| Other (dwemer lamps, censers) | 657 | 657 | 0 | `light`, style from its flags |
| Glowing plant | 644 | 312 | 332 | `light` |
| Negative (darkens) | 334 | 322 | 12 | negative `light` |

Colour: 14,224 warm, 3,896 cool, 691 neutral placements.

## Per cell, not per world

What a map pays for is the lights of the cells it holds:

| Cells | Count | Median | 90 % | 99 % | Most |
| --- | ---: | ---: | ---: | ---: | ---: |
| Interior cells with lights | 1,077 | 12 | 28 | 54 | 95 |
| Exterior cells with lights | 697 | 3 | 8 | 19 | 35 |

A typical interior has about a dozen lights, the scale of an original Quake
map; a typical exterior cell has three. Balmora's busiest cell has 26 street
lamps, two of them animated.

## Styles

Original animation flags map to id's standard lightstyles; outdoor lamps use a
switchable style (Quake's switchable range starts at 32) that the clock turns
on at dusk and off at dawn.

| Original flag | Quake style | Placements |
| --- | --- | ---: |
| none | 0 normal | 2,028 |
| Flicker | 1 flicker | 240 |
| Flicker slow | 6 soft flicker | 12,557 |
| Pulse | 5 gentle pulse | 1 |
| Pulse slow | 11 slow pulse | 3,440 |
| (outdoor lamp) | 32 night lamps | 545 |

## Cost on the Amiga

- Steady baked light costs nothing per frame, whatever the count.
- An animated style rebuilds only the surfaces that use it, and only when its
  value changes. Lights are grouped by style, not one style per light, so a
  room animates a handful of values and a face never needs more than four.
- To measure before enabling animation widely: the surface-cache cost of the
  soft flicker style on the 68040 in the busiest interior (95 lights, all
  animated), against steady light, in one benchmark sweep.
- Lightmap memory per map against the heap budget.

## Plan

1. One shared mapping (`tools/light_sources.py`: class, style, colour class,
   entity text) used by the interior and the exterior converters.
2. Converters write the light entities into each map source, so the light
   compiler bakes the brush faces, and pass the same list to the mesh bake.
3. Engine: the night-lamp style driven by the clock; night darkening moved into
   light space so lamps, glows and torches keep their colour
   ([BALMORA-LAMPS-DIM-31](bugs/BALMORA-LAMPS-DIM-31.md)).
4. Rebuild the world cell by cell and check every cell against the census:
   each light placed, baked and styled, or listed with a reason.

Related: [LIGHT-FALLOFF-31](bugs/LIGHT-FALLOFF-31.md),
[LIGHT-NEGATIVE-31](bugs/LIGHT-NEGATIVE-31.md),
[EMISSIVE-UNSHIPPED-31](bugs/EMISSIVE-UNSHIPPED-31.md),
[NIGHT-RUST-31](bugs/NIGHT-RUST-31.md),
[LANTERNS_AND_TORCH_LIGHTING.md](history/superseded/LANTERNS_AND_TORCH_LIGHTING.md).

## From the masters into the image

Since the rooms and the world moved to CHIM, a placed light reaches the image by one of two routes, and neither is a
Quake light entity:

- **Indoors: the room light bake.** The room stage writes every placed light of the cell (its radius, colour and flags,
  the cell's ambient and sunlight, and a lava pool's glow lights) into the room's scenery index
  (`tools/interior_lighting.py` `cell_lighting`, `tools/prepare_area.py` `build_room`, `tools/chim_room_batches.py`).
  The CHIM interiors stage then bakes one light level and one tint per placed object from them
  (`tools/chim/interior.py`), stored in the placed record's existing flags, so a light costs no bytes at run time. The
  bake skips a light that is off by default. It holds no animation: a light that flickers or pulses gives one fixed
  level. A darkener is added as light ([LIGHT-NEGATIVE-31](bugs/LIGHT-NEGATIVE-31.md)).
- **Outdoors: the night lamp table.** `tools/light_sources.py` writes every light of the exterior cells into
  `world/lamps.awl`: 20 bytes a row with its position, radius, kind and colour class. The engine lights the nearest ones
  at night as dynamic lights (`engine/aga/src/aw_lamps.c`: 2 at once by default, at most 4), each with the torch radius
  whatever its own, and flickering by its kind: torches, fires and candles flicker, the rest burn steady. The table
  holds no darkener, and it reads the exterior cells of the masters only, so the Mournhold districts, which the build
  presents as exterior cells, are not in it
  ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- **Carried lights** are separate: the lights people carry are their own dynamic lights (2 a frame by default, at most
  5), beside the player's torch, out of the same 32 slots ([TORCH.md](TORCH.md)).

`tools/light_census.py` checks every placed light of the three masters against a finished build: the room's bake input
or the lamp table, the radius, the colour and the flags, with what the engine then makes of it, the homes at night and
the memory a light costs. It writes `lights.json` and `LIGHTS.md`, appends one line per run to a run ledger, and with
`--tracker` writes `docs/light-sources.json`, the newest run's counts, from which `tools/complete_game.py` draws a Light
sources row of the road to a complete game ([ROADMAP.md](ROADMAP.md)) when that file is present. Its first run, on
v0.0.76-dev2: 21,758 placed lights,
21,497 carried, 152 off in the original, 97 missing (80 in the Mournhold districts and 17 in one cave whose room was
given no lights by an older rule, now removed), 12 darkeners outdoors left out, and no light with another radius,
colour or flags than the original.

    python3 tools/light_census.py --data-files DIR --run RUN --out lights.json --md LIGHTS.md \
        [--tracker docs/light-sources.json]

## Lights that can be taken and held (v0.0.61)

- **Taking a lit candle or lamp takes its flame and its light with it,** outdoors and indoors, and it stays gone after a
  save and a load. The builder writes each exterior cell's effect links (which flame and night lamp belong to which
  placement) into the cell's own area record at image assembly; in the dev1 data that is 25 cells, 524 rows, a median of
  112 bytes and at most 1,660 bytes. A build check covers the whole world and a test plants a miss on each path. In
  the five town frame maps (Vivec 49, Seyda Neen 4, and two more town maps with 4 each) the flame links of 61 flame
  rows of 53 carriable lights were looked up under the wrong map name, so a taken lantern left its flame floating; all
  288 flame rows are found now, and the build check also refuses a flame link that names no frame map of the image
  ([TAKEN-LIGHT-OUTDOOR-EFFECTS-UNLINKED-61](bugs/TAKEN-LIGHT-OUTDOOR-EFFECTS-UNLINKED-61.md)).
- **Held lights are drawn and lit as themselves.** A candle, a candlestick (three candles) and a lantern held in the
  hand show their own model and flames, in first person and on the third-person hand, and light by their own record:
  the candle reaches half as far as the torch, the candlesticks and lanterns as far as the torch, as in the original.
  The torch is unchanged ([INVENTORY.md](INVENTORY.md), "World models";
  [HELD-LIGHT-ALWAYS-TORCH-61](bugs/HELD-LIGHT-ALWAYS-TORCH-61.md)).
- **An equipped light is held with nothing readied (v0.0.72).** As in the original, an equipped light is held and lit
  in the left hand whatever the hands do, unless a drawn two-handed weapon or readied magic puts it away: with nothing
  readied the left arm holds it in first and third person; before, it was held only with the hands raised
  ([HELD-LIGHT-NOT-IN-HAND-65](bugs/HELD-LIGHT-NOT-IN-HAND-65.md); [FIRST_PERSON_HANDS.md](FIRST_PERSON_HANDS.md)).
- **Limits in v0.0.61-dev3.** A light that is dropped or put down again gets no flame and gives no light where it lies
  ([DROPPED-LIGHT-NO-EFFECTS-61](bugs/DROPPED-LIGHT-NO-EFFECTS-61.md)). The baked light of a room stays when a light in
  it is taken (`TAKEN-LIGHT-BAKED-LIGHT-61`). Seyda Neen's carriable lanterns are
  missing from the open world ([SEYDA-LANTERNS-MISSING-31](bugs/SEYDA-LANTERNS-MISSING-31.md)). A lantern hangs below the
  hand, so in first person only its handle shows; the light's colour is one shade off the original; the light is not
  in the inventory picture.
- **A held light burns down (v0.0.73).** The light the player holds burns for its record's time while it is lit and
  the game runs (not while paused, waiting or resting) and goes out at zero: one copy is taken from the inventory and
  the left hand is empty, as in the original. The time left is kept through a save and a load. People's carried lights
  do not burn, as in the original ([TORCH.md](TORCH.md) "TORCH-FUEL-29"; [INVENTORY.md](INVENTORY.md)). The Ebonheart lantern after a save and load, and the candle in
  Arrille's Tradehouse, are not yet seen taken on the dev3 image.
