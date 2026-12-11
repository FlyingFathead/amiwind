# Lava

_Last updated with AmiWind v0.0.73-dev3 (11 December 2026)._

<!-- contents start -->
## Contents

- [What Morrowind calls lava](#what-morrowind-calls-lava)
- [What existed before](#what-existed-before)
- [The census](#the-census)
- [The map layer and the tracker audit](#the-map-layer-and-the-tracker-audit)
- [Conversion: one implementation for every builder](#conversion-one-implementation-for-every-builder)
- [The hot oil's own drift](#the-hot-oils-own-drift)
- [Engine settings](#engine-settings)
- [Visibility and memory](#visibility-and-memory)
- [On the world map](#on-the-world-map)

<!-- contents end -->

How AmiWind finds Morrowind's lava in your own game data and turns it into Quake liquid: the census, the map layer,
the converter, and the engine side (damage, view tint, glow, embers). Tracked as
[LAVA-NOT-IMPLEMENTED-33](bugs/LAVA-NOT-IMPLEMENTED-33.md).

## What Morrowind calls lava

Morrowind has no lava "water type". Its molten lava is ordinary art plus a script:

- **Lava pools** are six activator meshes (`in_lava_1024`, `in_lava_1024_01`, `in_lava_512`, `in_lava_256`,
  `in_lava_256a`, `in_lava_oval`). Each is a flat stack of two or three planes: a self-lit molten layer
  (`tx_lava_molten`, emissive), a second molten layer with alpha, and a crust layer on top (`tx_lava_crust`, with
  holes), all scrolling slowly. Each carries an `AvoidNode`, so actors path around it.
- **The lava contract** is the activator's script: while the player is in the cell it loops the "lava layer"
  sound at the pool and hurts any actor standing on the pool by 20 health points a second. Nothing else makes lava
  hurt. Tribunal's hot oil uses the same contract (20 a second, its own sound) on other meshes.
- **Lava-named rock is not lava.** Molag Amur's rocks and ground (`tx_ma_lava*` textures on `terrain_rock_ma_*`
  meshes and in the land texture table) and the lava caverns' walls (`tx_cavern_lavawall00`) are grey or brown
  basalt, not self-lit and without a script. They stay ordinary rock.

The census therefore decides "molten" from the game's own records (an object whose script hurts a standing actor),
never from texture colour or names alone.

## What existed before

- **The engine kept Quake's lava all along.** A texture whose name starts with `*` is a liquid: the BSP loader marks
  its faces turbulent (`SURF_DRAWTURB`, `model.c`), they are drawn by the warp span drawer (`Turbulent8`,
  `d_scan.c`) straight from the texture, without the surface cache and without lightmaps, so they are fully bright.
  The BSP compiler gives a brush whose texture starts with `*lava` the contents `CONTENTS_LAVA` (`bspfile.h`), and
  the view takes the lava colour shift when the eye is inside it (`cshift_lava` in `view.c`, `V_SetContentsColor`).
  This is the "existing preset": id's own convention of a `*lava1` texture on a liquid brush gives the warp, full
  brightness, lava contents and the lava colour shift with no new code.
- **What the fork did not keep:** the lava damage of id's game code (`WaterMove` in `client.qc`) is not in
  AmiWind's game code, and the C version (`PF_WaterMove`) is compiled only under `QUAKE2`. The lava splash effect
  (`R_LavaSplash`, `r_part.c`) exists but is too heavy to run continuously (it spawns over a thousand particles).
- **Plans that never became work:** the v0.0.29 plan's "weather, storms and lava study"
  ([PLAN-v0.0.29.md](history/plans/PLAN-v0.0.29.md#weather-storms-and-lava-study)), the lighting source study
  ([LANTERNS_AND_TORCH_LIGHTING.md](history/superseded/LANTERNS_AND_TORCH_LIGHTING.md#source-study-light-attachments-and-lava-are-separate-contracts)),
  the world map study ([WORLD_MAP_AND_JOURNAL.md](WORLD_MAP_AND_JOURNAL.md#v0029-lava-and-weather-map-study)) and
  the roadmap's "fires and lava" entry ([ROADMAP.md](ROADMAP.md#near-future-fires-and-lava-across-the-world)).
  Self-lit materials (v0.0.30, `dbg emissive`) made lava textures glow but left them solid models. No bug or tracker
  row recorded the gap.

## The census

`tools/lava_census.py` reads your own masters and archives (nothing derived from them is part of this repository):

```sh
python3 tools/lava_census.py --data-files "<Morrowind>/Data Files" --out lava-census.json \
    --cells-out lava-cells.json [--jobs N]
```

It scans every placed mesh whose file mentions lava with the converter's own NIF reader, measures the lava faces
(area, the upward-facing part, the plan footprint), reads the script of every placement and the land texture
grid of every exterior cell. Output `aw-lava-census-1`: per mesh, per texture and per cell (exterior `x,y` or the
interior's name) every placement with object, mesh, position, rotation, scale, kind (`molten` or `rock`), damage
per second, sound and footprint, plus the land squares painted with a lava-rock ground texture. `--cells-out`
writes the small per-cell stat (`aw-lava-cells-1`) the trackers read.

Measured on the GOG Game of the Year masters (9 October 2026):

| What | Count |
| --- | --- |
| Molten lava pools (placements of the six pool activators) | 687 |
| outdoors | 349 in 27 cells: Molag Amur (310 in 24 cells), Sheogorad (38 in 2 cells), Red Mountain (1) |
| indoors | 338 in 59 cells, e.g. Akulakhan's Chamber 23, the Dagoth Ur facility 14, Ularradallaku 23, Rissun 14 |
| Molten surface (plan footprint) | about 515 million square Morrowind units, half outdoors (259 million) and half indoors (256 million) |
| Lava-named rock, cave and vent placements (not molten) | 9,979 on 101 meshes |
| Exterior cells with lava-rock ground textures (not molten) | 207 |

Red Mountain's lava is almost all indoors (the Dagoth Ur facility, Akulakhan's Chamber); the open lava fields are
in Molag Amur.

## The map layer and the tracker audit

The CHIM Progress Tracker counts the molten pools of every cell in its census of your files (`lava` per exterior
and interior cell) and audits each cell with `tools/cell_lava.py`: converted, partial, mapped but not converted,
static (built with `--lava static`) or not measured, from the build's lava record (the CHIM receipt's `lava`: mode
and pools by source cell). The Toolkit World Map shows it as the "Lava (mapped / converted)" colouring with a Lava
preset; details in [PROGRESS_TRACKER.md](chim/PROGRESS_TRACKER.md#the-lava-audit-and-the-lava-layer). The census
tool's `--cells-out` file carries the same counts with the footprint area for other tools.

## Conversion: one implementation for every builder

Each part reuses a Quake mechanism:

| Part | Quake mechanism | Morrowind source |
| --- | --- | --- |
| Liquid surface | a convex liquid brush with a `*lava` texture over the pool's footprint, compiled into the world (contents `CONTENTS_LAVA`, warp faces) | the pool's molten faces, placement position, rotation and scale |
| Warp texture | the `*` texture convention (64 x 64, drawn by `Turbulent8`, no surface cache) | made by the builder from your own `tx_lava_molten` with `tx_lava_crust` laid over it by its alpha; never committed |
| Full brightness | warp faces have no lightmap; the texture is drawn as is | the molten material's emissive colour |
| Standing in lava | a shallow liquid brush (8 Quake units) over a solid bed, so the player stands with the feet in lava (`waterlevel` 1) and cannot swim | Morrowind actors walk on the pool and burn |
| Damage | engine game logic on `watertype` / `waterlevel` (as id's `WaterMove`), the combat code's player damage | 20 health a second, the pool script's value |
| View tint | the contents colour shift (`cshift_lava`), blood red, rising with time in lava | the original's red damage flash |
| Glow on the walls around | rooms and region maps: baked light entities over the pool (light compiler, a lava colour); CHIM frames (no lightmaps): one row per 512-unit square of pools in the night lamp table (`lamps.awl` class 8), lit at night like the lamps, the nearest few at a time (285 rows for the 349 outdoor pools; at most 101 glow rows in any 3 x 3 cells, within the engine's 256-lamp cache together with the lamps) | the molten layer's emissive colour |
| Embers | the static-flame emitter's ember stream (`r_part.c` particles), a few per pool | none in the original (an AmiWind addition, labelled so) |
| Sound | `aw_loop` ambient loops (`ambientsound`, as the prison ship's hull), at most 4 per map spread over the pools (largest first, then farthest); the file converted once from the user's own sound to 11,025 Hz 8-bit mono (`env/lava_layer.wav`, 54 KB) | the "lava layer" loop of the pool script and its sound record's volume |
| Actors | an actor's step into lava fails (`AW_ActorStep`, the feet point `SV_CheckWater` tests), so the navigation ladder takes another way; an actor already in lava may step out | the `AvoidNode` on every pool |

The previous behaviour stays selectable: builder option `--lava static` (config key `lava`, exported to the
converters as `AMIWIND_LAVA`): interior rooms leave the pool activator out, as they always did ("unsupported
activator"), and exterior frames place the pool mesh as a solid model. The default is `--lava quake`.

Where it is implemented, once for every builder:

- `tools/lava.py`: the contract, the footprint, the brushes, the entity, the glow and the warp texture;
- interior rooms (`tools/prepare_area.py`, every room of the legacy and the CHIM builder): the liquid and bed
  brushes join the room's map before the BSP compiler, the glow lights join the room's light bake;
- exterior frames (`tools/import_town.py`): the pools leave the scenery (`lava-pools.json` in the source stage) and
  become brushes and `aw_lava` entities of the region map that holds their centre;
- CHIM chunks (`tools/chim/terrain.py`): the same prisms are carved into each chunk's world BSP (a `CONTENTS_LAVA`
  leaf with the two-sided warp face on its top plane), and the bed joins the chunk's standing hull; a chunk without
  lava is built byte for byte as before, so its cached unit is reused;
- the batch rooms (`tools/chim_room_batches.py`, `lava.room_pools_of`): a molten pool none of whose layers is named
  lava takes its surface from its flowing layers (the textures that scroll). Sotha Sil's hot oil (Tribunal) is such a
  pool: the lava pools' stack with oil textures and a script that hurts a standing actor (20 a second, a bubbling
  loop). Its activator leaves the room's statics, so the oil is drawn as its liquid only, with the oil's own textures
  as the warp texture. Every lava-named pool gives exactly what it gave before (LAVA-POOL-NOT-LAVA-NAMED-66).

## The hot oil's own drift

Sotha Sil's hot oil pools (`act_hot_oil_512`: 19 in the Dome of Udok, one in the Central Gearworks) are a stack of
flat layers, each sliding its texture over a 48-second loop: the glowing oil (`Tx_hot_oil`, self-lit) drifts
diagonally two texture widths a loop under it a second oil layer that it covers, and on top the dark crust plates
(`Tx_oil_crust`, blended by their alpha and lit by the room) drift one texture height a loop. Until v0.0.72 the room
batch baked the stack into its one warp texture, so the pools showed one still picture with Quake's ripple
(OIL-POOL-SURFACE-STATIC-72).

From v0.0.72 the image step writes `id1/world/oil.awo` (`tools/oil_surface.py`), after the rooms are installed:

- the layers the original shows from above, read from the pool mesh: the highest opaque one (the glowing oil) and the
  blended ones over it (the crust); the layer under the opaque one is covered and left out;
- each as a 64 x 64 palette texture turned onto the room face's texture axes (the original's texture repeats every
  256 units, which is 64 texels of the room face), lit as the original lights it in its room: the oil at its own
  colour (emissive), the crust at the cell's ambient light and its sunlight from the interior sun direction (the Dome
  of Udok and the Central Gearworks share one light: ambient 100, 20, 80 and sunlight 30, 20, 20), its alpha as a
  4 x 4 ordered dither in its own texels;
- each layer's offset in whole texels over the loop (128 steps: the oil moves a texel each step on both axes, the
  crust a texel every second step on one);
- the checksums of the oil rooms' warp textures as the room maps hold them.

A build tries the first three in its first minute on the game data (the early check `hot-oil-layers`), so a pool
mesh the engine cannot compose stops it before any stage instead of in the image step.

With `aw_oil 1` (the default, written into `default-game.cfg`) the engine (`aw_oil.c`) draws a warp texture whose
checksum is in the table straight from one block composed of those layers, recomposed when a layer moves by a texel
(a few times a second: the bottom layer copied row by row, the crust laid over it where it shows), without Quake's
ripple; `aw_oil 0` draws the baked texture with the ripple, as before. Resident: the table (8,728 bytes) and one
64 x 64 block. The room batches and their keys are unchanged; only the engine and the image step change.

The game palette has no maroon of the original oil's hue: the nearest entries are browns of the same brightness.

## Engine settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `aw_lava` | 1 | lava damage and the in-lava tint (0: off) |
| `aw_lava_dps` | 20 | health lost per second while standing in lava (Morrowind's pool script) |
| `aw_lava_tint` | `128 4 4` | colour of the in-lava view tint: a deep blood red |
| `aw_lava_tint_min` | 110 | tint strength (0-255) on stepping in |
| `aw_lava_tint_max` | 230 | tint strength after `aw_lava_tint_ramp` seconds in lava |
| `aw_lava_tint_ramp` | 3 | seconds from the first to the full tint ("red, then more red") |
| `aw_oil` | 1 | Sotha Sil's hot oil drawn from its drifting layers (`dbg oil`; 0: the baked texture with the ripple; not saved) |

Since v0.0.62 the game's own lava script runs: its HurtStandingActor hurts the player standing on a lava object that
has an entity, with the script's own number. While it does, the lava volume's damage holds back, so the player is
hurt once. The volume's damage covers only the lava where the script cannot see the player standing on its object:
every pool of the game, since its activator becomes the liquid and leaves the scenery (above), Sotha Sil's hot oil
too. From v0.0.70 a script's HurtStandingActor on a placement a room draws as scenery hurts whoever stands on it, by
the placement's own collision (the player, people and creatures, as in the original); no lava pool is such a
placement, so the pools still hurt the player alone, by the volume.

In god mode (`dbg god`) neither hurts: until v0.0.62 the lava volume's damage skipped the god mode check and a
player could die in a lava pool with god mode on. From v0.0.63 every world damage goes through one check that god
mode holds back (GODMODE-LAVA-DEATH-62, [PLAYER_MOVEMENT.md "Breath and drowning"](PLAYER_MOVEMENT.md#breath-and-drowning)).

From v0.0.73 the hurt is heard as in the original: while the player loses health to the lava volume or to a script's
HurtStandingActor, the game's "Health Damage" sound plays, and again each time it has ended (never two at once). In
god mode, where nothing is taken, it is silent. A script that hurts people or creatures standing on its object, and
a script's HurtCollidingActor, do not play it yet (LAVA-HURT-SOUND-SILENT-73).

The blood red is darker and more saturated than the damage flash (190, 20, 20) and far from the planned blight
weather tint (a dusty brown red at low strength, [ROADMAP.md](ROADMAP.md#weather-ash-storms-and-blight-winds)), so
the three read as different things.

## Visibility and memory

Measured offline (9 October 2026) on the real pools of four lava cells, carved into CHIM chunks of 256 Quake units
over flat ground (the census positions; `chim.terrain.chunk_terrain`, the builder's own code):

| Cell | Pools | Chunks with lava | Extra nodes | Extra warp faces | Extra chunk bytes |
| --- | --- | --- | --- | --- | --- |
| 9,-1 Molag Amur | 24 | 39 of 64 | 604 | 434 | 85,436 |
| 8,0 Molag Amur | 31 | 26 of 64 | 585 | 436 | 83,258 |
| 10,2 Molag Amur | 22 | 29 of 64 | 504 | 370 | 71,032 |
| 6,21 Sheogorad | 29 | 10 of 64 | 251 | 142 | 36,810 |

About 2 KB more per chunk that holds lava (the beds add about 14 standing-hull clipnodes a chunk). Pools that touch
or overlap are merged region by region on their side lines, as the BSP compiler merges brushes; a first version
that carved every pool inside the others' outside grew one cell by 17,820 nodes and overflowed the node format,
which a regression test now guards against.

Liquid brushes do not block visibility (the compiler's liquid rule), so a lava pool never hides what is behind it,
and its faces live in the world model like Quake's own water: they are drawn only when their leaf is visible. A
warp face costs no surface cache and no lightmap; its texture is one 64 x 64 miptex per map (5,440 bytes). The
per-pixel cost of the warp drawer on the 68040 is measured in the lava sandbox before the conversion becomes a
default.

## On the world map

From v0.0.36 the in-game world map (M) shows the molten lava pools of the exterior cells, in both map views,
by default. The builder writes them into the v2 map file (`--world-map v2`, the default; `--world-map v1`
keeps the earlier map) from the same pool reader the CHIM glow uses (`tools/lava.py` `exterior_pools`): each
pool's visible lava: the part of its footprint where the land lies below the pool surface (a pool the land buries
is not drawn; `tools/lava_map.py`). The build audits every pool against the land and stops on a mismatch (349 pools
in 27 cells, 27 buried, on the Game of the Year masters). Pools
indoors are not on the exterior map. The engine settings are `aw_map_lava` (default 1; 0 hides the layer) and
`aw_map_format` (default 2; 1 draws the map as v1). Format and costs:
[World map](WORLD_MAP_AND_JOURNAL.md#map-file-formats-v1-and-v2-lava-pools).
