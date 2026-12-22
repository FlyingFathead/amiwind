# Palettes per area: interiors and exterior areas (design study)

_Last updated with AmiWind v0.0.76-dev1 (22 December 2026)._

<!-- contents start -->
## Contents

- [The palette today](#the-palette-today)
- [Where a switch can hide](#where-a-switch-can-hide)
- [What the one palette costs each place](#what-the-one-palette-costs-each-place)
- [What more palettes cost](#what-more-palettes-cost)
  - [Memory at 32 MB Fast](#memory-at-32-mb-fast)
  - [Textures](#textures)
  - [Build time](#build-time)
- [Options](#options)
- [Proposal](#proposal)
- [Built: the switch and the first two sets](#built-the-switch-and-the-first-two-sets)
- [The ramps and the Pillow version](#the-ramps-and-the-pillow-version)
- [Not checked](#not-checked)
- [How the numbers were made](#how-the-numbers-were-made)

<!-- contents end -->

Status: steps 1 to 3 of the proposal are built (see [Built: the switch and the first two sets](#built-the-switch-and-the-first-two-sets)):
the engine switches palette sets at a map load, Solstheim's land and sea have a set of their own carrying the ice
ramp, and Akulakhan's Chamber has light tables of its own with the dark red ramp. Both sets use the shared palette
for now, so nothing looks different yet. The study, its measurements and the later steps follow unchanged.

The game draws every texture with one 256-colour palette. Some places have a colour scheme of their own that the one
palette serves badly: the propylon chambers' glow, the deep reds of Akulakhan's Chamber, the white-blue ice and snow of
Solstheim. Two fixes of the last weeks took slots of the one palette for such places (the ice ramp,
[SOL-GLACIER-ICE-BROWN-SHEER-68](bugs/SOL-GLACIER-ICE-BROWN-SHEER-68.md); the dark red ramp,
[HEART-CHAMBER-COLOURS-TURN-BROWN-72](bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md)), and every slot one place takes is
lost to the rest of the game. The maintainer asked for palettes per interior and per exterior area, switched where the
player does not see it: interiors behind a load door's loading screen, and Solstheim, which the sea separates from
Vvardenfell, as the first exterior area. This page reads the palette path, measures what the one palette costs each
place today, measures what more palettes would cost, and proposes a first step.

## The palette today

**How it is made** (tools/prepare_quake.py `scene_palette`, `colormap_bytes`): entries 0 to 223 are a 224-colour
quantization of the intro scene's textures; 224 to 253 are 30 copies of the fog grey (102,119,136); 254 is the cream of
the interface text; 255 is black. Two ramps are written over sampled entries when the sampled colours are the measured
ones: 16 cool whites and blue-greys for Solstheim's ice and snow (config/scene-palette-ramp.json) and 16 dark-to-mid reds
for Akulakhan's Chamber (config/scene-palette-red-ramp.json); a build whose palette would lack them stops in its first
minutes ([the ramps and the Pillow version](#the-ramps-and-the-pillow-version)). From the palette the builder writes gfx/palette.lmp (768
bytes), gfx/colormap.lmp (64 light rows x 256, 16,384 bytes; row r is the nearest entry to each colour x max(0.15,
1 - r/63)) and gfx/fog.lmp (16 x 256 toward the fog grey, 4,096 bytes).

**What depends on it in the builder.** Every texture is stored as 8-bit indices into it: the CHIM stores hold Quake
miptex records (four mip levels of indices). The CHIMport record carries the palette's SHA-256, and the texture units
and whole-cell keys include the palette, so a palette change re-keys every stage that quantizes onto it
([BUILD-BALMORA-KEY-PALETTE-OVERBROAD-68](bugs/BUILD-BALMORA-KEY-PALETTE-OVERBROAD-68.md) is the record of a key that
took the palette where it was not used).

**What depends on it in the engine.** `host_basepal` and `host_colormap` are loaded once at start
(engine/aga/src/host.c). Tables built from `host_basepal`: the sky colour grid and its dark twin (16 x 16 x 16 entries
each, 4,096 bytes, one nearest-entry search over 256 entries per cell, built once at start, r_sky.c), the warm table
(16 KB), the placement tint colormaps (16 KB each, built per map for the tints the map uses), the interior fog ramp
(4 KB), the sky fog, gradient, glow and halo tables, and the remaps view.c keeps. The interface picks its ink colours
once at start by nearest-colour search (aw_ui.c `AW_UIColor`; the two ramps' entries are skipped,
[MENU-PALETTE-RED-CAST-68](bugs/MENU-PALETTE-RED-CAST-68.md)), so its inks can sit anywhere in 0 to 254. The sky bank
(seven entries the sky's colours use) is part of the same palette.

**How the shown palette is chosen.** `V_UpdatePalette` (view.c) rebuilds the shown palette each frame from a base:
the menu's, a movie's, the loading art's own palette, or `host_basepal`; a change of the base pointer forces a refresh.
A loading screen shows its picture with that picture's own palette (aw_ui.c), so the world's palette is not on screen
while a map loads. The frozen loading style that region crossings use keeps the last world frame on screen instead,
in the palette it was drawn with.

## Where a switch can hide

Every door, travel service, propylon and region crossing is a map load (aw_scene.c `load_scene`), and each map names
its CHIM store in its worldspawn (`_chim_world`; chim_world.c selects it at map begin, `Chim_StoreSelect`). Changing
the store already drops every kept model and texture, because ids belong to one store.

- **Interiors.** All 1,321 rooms share one store (chimi), and each texture is stored once for all of them. A room map
  names its room record (`_chim_room`). Entering a room shows a loading screen, so a palette change there is not seen.
- **Solstheim.** Solstheim has its own stores: chimsol for the island and chimsea for its 440 far-sea cells. Going
  between Vvardenfell and Solstheim is already a change of store and of level: by the boat from Khuul (a travel load)
  or across the sea (a region crossing with the frozen style). Behind the travel load a palette change is not seen;
  on the sea crossing the swap must land on the same frame as the first frame of the new region (see "Not checked").
- **Mournhold** has its own store (chimmh) and is reached by teleport, a loading screen.
- **Propylon chambers and Akulakhan's Chamber** are rooms in chimi, reached through loads.

So the natural unit of a palette is a CHIM store for the exterior areas and a room (or a group of rooms) for the
interiors. No switch needs to happen in the middle of a drawn frame.

## What the one palette costs each place

The error of each place's textures against their source colours, measured for 2,462 places (1,120 rooms and 1,342
exterior units) as the engine draws them: quantized once, then shaded through the colormap (see "How the numbers were
made"). Units are RGB distance; "cast" is how far the place's mean drawn colour sits from its mean source colour, which
is what a red turning brown looks like. "Own" is a palette fitted to that place alone, the best a palette can do there.

| Places (by cell name) | Count | Full light today | Full light, own | Row 32 today | Row 32, own | Cast at row 32, today / own |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All places | 2,462 | 6.80 | 4.00 | 4.93 | 4.00 | 1.82 / 1.04 |
| Egg mines | 40 | 27.27 | 11.20 | 13.76 | 8.25 | 7.70 / 1.63 |
| Propylon chambers | 10 | 10.87 | 4.38 | 7.00 | 5.33 | 3.82 / 2.10 |
| Solstheim exterior | 136 | 8.77 | 4.69 | 5.97 | 4.59 | 2.27 / 1.20 |
| Dwemer ruins | 39 | 6.86 | 3.79 | 5.04 | 3.74 | 1.80 / 1.11 |
| Mournhold exterior | 11 | 6.36 | 4.15 | 5.06 | 4.08 | 2.20 / 0.86 |
| Akulakhan's Chamber | 1 | 6.35 | 3.38 | 5.08 | 3.26 | 1.96 / 1.02 |
| Vvardenfell exterior | 1,195 | 5.64 | 3.75 | 4.43 | 3.75 | 1.61 / 0.91 |
| Daedric shrines | 58 | 4.89 | 2.72 | 4.11 | 2.94 | 2.26 / 0.73 |

136 places reach 10 or more at full light: all 40 egg mines, the 10 propylon chambers, 61 places on Solstheim, and 25
others, mostly Telvanni rooms (Sadrith Mora's Telvanni Council House 26.1, 5.9 with its own palette), the grottos and a
few caves. One palette for a whole area keeps most of the per-place gain: Solstheim 8.77 to 5.17 at full light (row 32:
5.97 to 4.58, cast 2.27 to 1.13), Mournhold 6.36 to 4.37, the ten propylon chambers together 10.87 to 4.41, and
Vvardenfell 5.64 to 4.52.

**As the rooms are lit.** The two pilot rooms draw most placements through a coloured placement light (the tint tables,
r_sky.c `R_BuildLightTable`): Akulakhan's Chamber 94 % red, the propylon chambers a mix of plain, blue-white and purple.
Through those tints (nearest entries exact, the red floor not applied):

| Room | Full light today | One palette fitted as lit | Light tables only | Row 16 today / fitted / tables only | Cast at full light today / fitted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Akulakhan's Chamber | 15.45 | 11.47 | 12.10 | 9.55 / 5.21 / 6.26 | 8.84 / 5.01 |
| Propylon chambers (one palette for all ten) | 12.7 to 18.6 | 6.4 to 11.1 | 11.6 to 14.8 | 9.4-13.4 / 5.7-7.8 / 8.5-10.9 | 3.3-12.8 / 0.9-2.6 |

"Light tables only" keeps today's textures and changes only the shown palette and the tables (option C below).

## What more palettes cost

### Memory at 32 MB Fast

Per palette, the tables that differ (sizes from the code and the files):

| Table | Bytes | Today | With a palette per area |
| --- | ---: | --- | --- |
| palette.lmp | 768 | loaded at start | read at the switch |
| colormap.lmp | 16,384 | loaded at start | read at the switch |
| fog.lmp | 4,096 | loaded at start | read at the switch |
| sky colour grid | 4,096 | built at start | rebuilt at the switch (4,096 searches over 256 entries) |
| sky dark grid | 4,096 | built at start | rebuilt at the switch (the same) |
| warm, tint and interior fog tables | 16,384 each | built per map or at start | rebuilt from the new palette as today |

Swapped in place, only one set is resident at a time: **no added resident memory**. Read at the switch, 21,248 bytes
(palette, colormap and fog) add about 11 ms of loading at 2 MB/s; the two grids add 2 x 1,048,576 colour distances
(not timed on the target). Keeping the next area's tables resident ahead of a crossing would cost 29,440 bytes per
palette (0.09 % of 32 MB), which needs a reason (the colormap alone is over 16 KB).

### Textures

Textures are a small part of each store (the rest is geometry); counted from the stores of the v0.0.72-dev6 build:

| Store | Textures | Texture bytes | Store bytes | Same pixels as in the main store |
| --- | ---: | ---: | ---: | ---: |
| chim (Vvardenfell) | 1,179 | 2,372,760 | 1,139,035,988 | - |
| chimsol (Solstheim) | 357 | 524,280 | 185,422,160 | 152 |
| chimsea (Solstheim's far sea) | 12 | 24,960 | 12,565,168 | 5 (all 12 also in chimsol) |
| chimmh (Mournhold) | 213 | 310,440 | 20,140,188 | 107 |
| chimi (all rooms) | 1,441 | 5,603,720 | 504,521,568 | 47 |

- **Exterior areas.** Solstheim's and Mournhold's textures are already their own copies in their own stores, so a
  palette of their own costs no extra texture bytes: their textures are quantized onto it instead of the shared one.
- **Rooms.** Of chimi's 1,441 textures, 256 (954,080 bytes) are used by one room only; 1,246 of the 1,321 rooms have
  no texture of their own. Akulakhan's Chamber uses 68 textures (286,960 bytes), 18 of them (74,160 bytes) only there;
  the ten propylon chambers use 60 textures together (198,240 bytes), 12 (16,800 bytes) only in propylon chambers, and
  their other textures are shared with about 40 rooms each. A room palette with re-quantized textures therefore needs a
  copy of every shared texture it uses: 212,800 bytes for the chamber, 181,440 for the propylon group. A palette for
  every room would grow the room textures from 5.6 MB to 270 MB. A room loads only its own copies, so the memory a room
  needs does not change.

### Build time

Today a palette change re-keys every stage that quantizes onto it; 67 files under tools/ read gfx/palette.lmp (the
scene, the CHIM world and rooms, the expansions, the actor library and methods, the player view, items, effects, the
interface pictures, the sky). The one measured case is the v0.0.72-dev6 build that brought the dark red ramp: its
reuse check found 18 of 55 stages reusable and rebuilt 37; it ran 2 h 43 min 51 s and did not finish (it failed in the
player view stage). In that build the Solstheim stage took 1 h 10 min 08 s, Solstheim's sea 17 min 12 s, Mournhold
19 min 40 s and the area stage 18 min 04 s, where their medians over the last five builds that rebuilt them (most
reusing their units) are 5 min 18 s, 4 min 34 s, 1 min 39 s and 1 min 46 s (the performance database, newest run the
morning of 6 December 2026).

Which stages a palette change reaches today, read from the fingerprints of the v0.0.72-dev6 build: 39 of its 55
stages name the palette or one of the two ramp files among their inputs, and the reuse check, run on a copy of the
checkout with one ice ramp colour changed by one unit, lists those 39 and their dependents as rebuilt (the Solstheim
stages, but also the scene, the actors, the rooms, the towns, Vvardenfell's world and the interface).

With a palette per area, each area's stages would take that area's palette in their key and nothing else's. A change
of Solstheim's palette would then re-key `bloodmoon-solstheim` and `bloodmoon-solstheim-sea`, the progress count that
reads them, and the image; not Vvardenfell, Mournhold, the rooms or the actors. The database's estimate for a build
rebuilding those two stages, the engine and the image is about 37 minutes, but it is built from runs that reused most
units; when every unit is quantized again, the Solstheim stage alone took 1 h 10 min and its sea 17 min in the build
above. A change of the shared palette still re-keys everything that uses it.

## Options

All three keep entries 224 to 255 (the fog grey, the interface cream, black) the same in every palette, and all three
switch at a map load. They differ in what is quantized onto the area's palette.

**A. A whole palette per area, textures quantized onto it.** The area's textures are quantized onto its palette and
its colormap, fog and tint tables are built from it. Everything quantized onto the shared palette and drawn in the
area anyway (actors, items, the player's hands, effects) goes through a second colormap that maps a shared entry at
each light row to the nearest area entry (16 KB). Cost: no extra texture bytes for an area with its own store
(Solstheim, Mournhold); for rooms, a copy of every shared texture they use. At the switch it reads 37,632 bytes (the
palette, both colormaps and the fog table), about 19 ms at 2 MB/s. This is the one that lifts places whose textures
lose their colours when quantized: the propylon chambers, the egg mines, Solstheim.

**B. A shared base with a bank per area.** For example 192 shared entries and 32 per area (the slots the two ramps
use today). Textures used in more than one area stay on the shared entries; an area's own textures may use its bank.
No copies, nothing remapped. Measured, a 32-entry bank fitted to one place lowers the mean error at full light from 6.80
to 5.62 over all places, but it moves the row 32 error by more than 1 unit in only 43 places (a whole palette: 541), and
by more than 4 in none (a whole palette: 35). Taking the 32 slots away from the shared textures raises the mean error
from 6.80 to 7.56 (276 places lose more than half a unit at row 32). The bank is too small to carry a place's look.

**C. Light tables only.** The textures keep today's indices. Per area, only the shown palette and the light, tint and
fog tables change: a table maps today's entry at a light row to the nearest entry of the area's palette. No texture
bytes, no texture stage re-keyed; 21,248 bytes at the switch. The gain is limited to what the light rows and tints
add: never at full light without tint (over all places 6.80 becomes 7.08), some at the darker rows (row 48: 4.16 to
3.72), and most where a coloured light does the work: Akulakhan's Chamber as lit, 9.55 to 6.26 at row 16 (a whole
palette: 5.21). The propylon chambers, whose textures already lose their colours when quantized, gain little: tables
only leave them at 11.6 to 14.8 at full light (today 12.7 to 18.6; a whole palette fitted as lit: 6.4 to 11.1). In the engine every table builder would take the
texel's colour from the shared palette and search the shown one: two palettes where there is one today.

The engine side is the same for all three:

1. At map begin, after the store is selected (or the room record read), load the area's palette set when it differs
   from the current one, into the buffers in use (`host_basepal`, the colormap that every entity's colormap pointer
   already names, the fog table), so no pointer changes.
2. Rebuild what is built from the palette: the sky grids (2 x 1,048,576 colour distances), the warm, tint and interior
   fog tables (already rebuilt per map), the night tables and the remaps view.c keeps; pick the interface inks again
   (aw_ui.c already refreshes its ramp mask when `host_basepal` changes).
3. The default set is today's palette, so nothing changes on screen until an area has a set of its own; a test that a
   switch to the default set changes no byte of a drawn frame.
4. A setting that turns the switching off, so every area can be compared with the shared palette.

On the build side: each area's stages take that area's set in their keys and nothing else's; one config file lists
the exterior areas (by store) and the rooms (by cell name) with their sets; the room converter quantizes a room with
a set of its own onto it and gives each shared texture one copy per set.

**Selecting a room's set.** The per-room record the red light floor work adds (world/interior-fog.awf in a second
form, AWF2, with a 24-byte row per room: the 20 bytes of the first form, a flags byte at offset 20 with bit 0 the red
floor, and three reserved bytes at offsets 21 to 23) is the place: the first reserved byte, offset 21, becomes the
palette set index (8 bits, 0 = the shared set, 1 to 255 = a set in the image), so there is one per-room table and not
two, and the row keeps its size. The reader refuses a reserved byte that is set today, so the step that brings the
first room set also teaches the reader that byte. A room with a set but no fog gets a row with density 0. An exterior area names its set in its frame maps'
worldspawn (a `_chim_palette` key beside `_chim_world`, read in the same place at map begin).

## Proposal

The two cases that started this come first: Solstheim's ice ramp, which took slots of the one palette and pushed
Akulakhan's Chamber's reds out, and the chamber itself.

1. **The switch, with nothing changing on screen.** The engine side above, with today's palette as the only set. It is
   the brick every later step stands on, and it can be judged without a look change: a frame drawn after a switch to
   the default set is byte for byte the frame drawn before.
2. **Solstheim, per store, carrying the ice ramp.** Solstheim's stores (chimsol and chimsea) get their own set; at
   first that set is today's palette with the ice ramp, so Solstheim looks as it does today. On the shared palette
   Solstheim would lose: with the ramp's slots refitted for Vvardenfell, Solstheim's mean error at full light would go
   from 8.77 to 9.12 and its cast at row 32 from 2.27 to 3.12. A palette fitted to Solstheim later takes it to 5.17 at
   full light (row 32: 5.97 to 4.58, cast 2.27 to 1.13) and re-keys only Solstheim's two stages.
3. **Akulakhan's Chamber, light tables only, with its red ramp.** The chamber's set is a shown palette fitted to the
   chamber as it is lit, with its light and tint tables (option C); its textures stay on the shared palette. Measured
   with its textures on the shared palette after the ramp slots are refitted: full light 15.45 to 12.15, row 16 9.55
   to 6.25, cast at row 32 2.58 to 0.67. Without its own tables the chamber would get worse once the red slots leave
   the shared palette (18.47 and 11.93), so this step lands with the next one or before it.
4. **The 32 slots back to the shared palette.** Steps 2 and 3 together free all 32 slots the two ramps hold. Refitted
   to everything that stays on the shared palette (Vvardenfell, Mournhold and every other room): Vvardenfell 5.64 to
   5.47 at full light, row 32 unchanged at 4.43; Mournhold 6.36 to 6.23; the rooms 7.34 to 6.41, most of it in the egg
   mines (about 30 to 20) and Sadrith Mora's Telvanni Council House (26.1 to 14.4). This refit was weighted at full
   light: at row 32 the rooms move from 5.12 to 5.16 and 77 rooms get more than a quarter unit worse, so the refit to
   ship should weigh the light rows as well (not measured). For Vvardenfell the gain is small; what it gets back is
   that no other area's colours take from it.
5. **Then the measured wins, one set each or one per group:**
   - the 40 egg mines: 27.27 to 11.20 at full light with a palette of their own, cast at row 32 7.70 to 1.63 (fitted
     per mine; one set for all of them not yet fitted);
   - the ten propylon chambers with one set fitted as lit (option A, 48 shared textures copied, 181,440 bytes): full
     light 12.7-18.6 to 6.4-11.1, cast 3.3-12.8 to 0.9-2.6;
   - the Telvanni rooms and the grottos: Sadrith Mora's Telvanni Council House 26.1 to 5.9, ten grottos from 10.4-14.4
     to 4.2-5.2 (each with a palette of its own).

Each step is one area or one group with its numbers before and after, and the confirmed looks checked on its first
image.

## Built: the switch and the first two sets

Steps 1 to 3 of the proposal, in v0.0.72-dev7. The two sets use the shared palette for now, so the game looks as
before; a palette fitted to each area and the 32 slots given back to the shared palette (steps 4 and 5) come later.

**In the engine** (engine/aga/src/aw_palset.c):

- At the start of every frame's sky setup the engine compares the set the place asks for with the one showing: a
  room's set from its row of `world/interior-fog.awf` (byte 21), an exterior map's from its worldspawn key
  `_chim_palette` (read at map begin), 0 (the shared set) for anything else. The first frame of a new map therefore
  switches: behind a loading picture (doors, travel, propylons) or inside the held frame of a region crossing.
- A switch reads the set into the buffers in use: the shown palette (768 bytes), the light table every surface is
  lit through (16,384) and the fog table (4,096). No pointer changes and only one set is resident: no added memory.
  The shared set is read again from `gfx/palette.lmp`, `colormap.lmp` and `fog.lmp`.
- What is built from them follows (r_sky.c `R_PaletteChanged`): the two sky grids when the palette changed, the warm
  and tint light tables, the interior fog ramp and the sky fog tables; the surface cache is flushed, and the shown
  palette is pushed again (view.c), also when the held frame of a crossing is released.
- A set of light tables only (kind 2) keeps the textures on the shared palette: the light tables take a texel's colour
  from the shared palette and look up the set's. When such a set shows a palette that differs from the shared one,
  the engine holds the shared palette (768 bytes) while it shows; neither set does today.
- Flag 1 of a set: the red placement tint keeps its floor (`aw_red_tint_floor`) in the set's area, as a room listed in
  `config/red-tint-floor-rooms.json` does.
- A set that cannot be read leaves the shared set showing, says so on the console and is not tried again on that map.
- `aw_palette_sets` (default 1, saved): 0 shows the shared set everywhere, so every area can be compared with it.
  `dbg palette set` (`aw_palette_set_status`) prints the set showing, the one the place asks for, the last switch's
  time in milliseconds and the bytes it read: 21,264 for a set, 21,248 for the shared set, 22,032 for a set of light
  tables only (it also reads the shared palette to compare).

**In the builder:**

- `config/palette-sets.json` lists the sets: an exterior area by its CHIM stores, a room by its cell name, the kind,
  the palette (`shared` is the only one built so far), the ramps the set must carry and the red tint floor.
- The world UI step writes a room's set index at byte 21 of its row (tools/prepare_world_ui.py `interior_fog`); a room
  with a set but no fog gets a row with density 0.
- The image step (tools/palette_sets.py, after the stores of frames are installed) writes `"_chim_palette" "N"` right
  after `_chim_world` in every frame map of a set's stores (20 bytes more in each map's entity text, the rest of the
  map unchanged; the stores' records follow the written files) and writes `gfx/palsetNNN.aps` for every set an area of
  the image asks for. A set's palette must hold every entry of its ramps, or the image step stops. Its receipt is
  `palette-sets.json` beside the image.
- A build tries the same rules in its first minute, without game data (the early check `palette-sets`): the config,
  every set's ramp files, and every store a set names being one the image installs. The ramp entries against the
  image's own palette and the frame maps' marks wait for the image step.
- The set file (21,264 bytes): `APS1`, the set's index, its kind (1 whole, 2 light tables only), its flags (bit 0 the
  red tint floor) and 9 zero bytes, then the palette, the light table and the fog table. With the shared palette its
  three tables are the image's own, byte for byte.

**The two sets:**

| Set | Area | Kind | Carries | Flags |
| --- | --- | --- | --- | --- |
| 1 | Solstheim's land and sea (stores chimsol and chimsea) | whole | the ice ramp (`config/scene-palette-ramp.json`) | 0 |
| 2 | Akulakhan's Chamber | light tables only | the dark red ramp (`config/scene-palette-red-ramp.json`) | 1, the red tint floor |

The chamber's red tint floor is now its set's property, and the red treatment stays in that chamber only:
`config/red-tint-floor-rooms.json` is empty, and its room flag stays for a room without a set of its own. Every other
room lit red draws the plain red table, as before.

**Tests.** tests/aga_palset_test.c draws the engine's own frame (the sky, the fog pass, the light, warm and tint
tables and a screen of pixels) and checks that a switch to a set equal to the shared one, a switch with
`aw_palette_sets 0` and a switch back from a set that differs each give the frame byte for byte; the chamber's set,
broken set files and the older AWF1 table are covered too. tests/test_palette_sets.py covers the config, the file
the engine reads, the worldspawn key, the room rows and the release list.

## The ramps and the Pillow version

Since v0.0.76 (BUILD-PALETTE-RAMP-PILLOW-VERSION-75). The sampled entries 0 to 223 are Pillow's median cut quantization
of the scene's texture colours, and the colours themselves pass through Pillow too (the texture decoder, the LANCZOS
resampling of the scenery textures and the BOX resampling of the ground textures). The two ramps' entries were chosen on
one sampled palette, the measured one, whose SHA-256 both ramp files record, and the scene step writes them only on it;
the reference Pillow (12.3.0, the version in tools/build-reference.json) with the reference game data gives it. Another
Pillow version can resize the textures differently and so give another sampled palette, and the scene step then leaves
both ramps out. Up to v0.0.75 the build went on and the image step refused the palette at the end of the build, because
the palette sets need the ramps at their entries.

**What the builder does since v0.0.76:**

- The builder's dependency list (tools/build_dependencies.py) pins Pillow 12.3.0, so a new builder environment,
  `./build.sh --install-dependencies` (also over another installed version) and the builder Docker image install it.
- Before any stage (the early check `scene-palette-ramps`, phase inputs, under a second): six Pillow operations the
  palette passes through (tools/scene_palette_ramps.py) are run on made-up inputs and compared with the reference
  Pillow's results. A difference stops the build with the version to install, unless the whole palette is given with
  `--palette` (then nothing is sampled).
- A scene stage taken from an earlier run is checked before the first stage (phase stored), and the scene stage this
  build makes is checked right after it (phase after:scene, about three minutes into a build from nothing): its
  palette must hold every ramp entry, or the build stops there.
- The build report says which Pillow was in use against the reference and what the start's check found.

With the reference Pillow the palette, the light table and the fog table are the same as before, byte for byte
(tests/test_scene_palette_ramps.py pins them on made-up colours). No colour sampled from the game is kept in the source
tree. A build with another Pillow version cannot make the game yet; a palette step that gives the same palette whatever
the Pillow version is the next step.

## Not checked

- **The region crossing's frozen frame.** Whether the first frame of the new region arrives as one clean cut after
  the frozen picture, so that a palette swap there shows no frame in the wrong palette, needs a session in the
  emulator (a flight across the sea edge between Vvardenfell's and Solstheim's worlds, every frame recorded). The
  travel loads (the boat, doors, propylons) show a loading picture with its own palette and need no such check. With
  both sets equal to the shared palette a frame in the wrong set would not show either.
- **The switch's time on the target.** `dbg palette set` prints it; it was not measured on the target machine.
- **Pictures.** No image with the sets was built. The numbers are errors against the source colours, not a
  judgement of the look; the confirmed looks are checked on the first image of each step.
- **Tables built once from the palette.** The interface's ink picks, the companion's red, the guard torches' hearth
  table, the atmosphere and storm tables and the night sky's table are made once and not again at a switch. With
  both sets on the shared palette they are unchanged; a set with a palette of its own needs each of them checked.
- **The frame heap.** Each frame map of Solstheim's stores carries 20 more bytes of entity text, inside the margin
  its Hunk estimate keeps; the frame heap check was not run again on them.
- **The interface pictures and the HUD** are drawn by palette index without a colormap; which entries they use was not
  counted. They stay right as long as those entries are the same in every set (224 to 255 are), or they are drawn
  through a remap.
- **Actors, items and effects in a set of kind A** go through the second colormap; its error was not measured.
- **The fits** are one method (weighted k-means started from today's entries) and give no lower bound. Only the pilot
  rooms were fitted to their colours as lit; the egg mines were fitted one by one, not as a group.
- **The lit measure** applies each room's share of tinted placements to all its texels (which texture each tinted
  placement carries was not followed) and uses the exact nearest entry where the engine uses its 16 x 16 x 16 grid.
- **The sky, the night tables and day-night** with an area palette.

## How the numbers were made

All on the v0.0.72-dev6 build (its palette, stores and conversion sources), read only.

- **Texture counts** come from each store's index (tools/chim/format.py `read_index`): records, their miptex bytes and
  a hash of their pixels; a room's textures are the texture references (lump 2) of the brush models its room record
  names (tools/chim/room_records.py).
- **The per-place errors** reuse the place study of
  [HEART-CHAMBER-COLOURS-TURN-BROWN-72](bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md): a place is a room (its
  conversion's source) or an exterior unit (its scenery pack), and its materials are texture x diffuse colour as the
  converter makes them, weighted by the references that place them. New here: each place's colours (a weighted sample
  of up to 24,576 colours, the same sample for every palette; its full-light error against today's palette is within
  0.03 of the exact figure on average and 0.56 at most) are drawn through the engine's lighting path: the texel is quantized once at full
  light, a light row r takes that entry's colormap row (the nearest entry to its colour x max(0.15, 1 - r/63)), and the
  error is the RGB distance to the source colour x the same scale. Rows 0 (full light), 32 (the row outdoor models
  draw near) and 48 (dark). The colour shift is the distance between a place's mean source colour and its mean drawn
  colour at row 32: a cast, such as red turning brown, shows there.
- **The fitted palettes** move the 224 drawn entries by weighted k-means (12 rounds, started from today's entries) and
  keep entries 224 to 255; the bank variant moves only the 32 slots the two ramps use today, and so does the refit of
  the shared palette in the proposal (fitted to every place that stays on it, weighted by texels).
- **As lit**: a tint table row is the nearest entry to the entry's colour x b x (1 + w (t - 1)), with b the row's
  scale, w = (b - 0.4) / 0.6 clipped to 0..1 and t the tint's colour over its luminance (r_sky.c), the red floor not
  applied; the error is against the source colour through the same tint and scale, each tint weighted by the room's
  share of placements with it (the room stage's receipt). The pilot palettes "fitted as lit" are fitted to the room's
  colours at full light plus the same colours through each of its tints at rows 0 and 16.
- **The build times** come from the performance database and the build results of the v0.0.72-dev6 builds.
- **The table sizes** come from the code (prepare_quake.py, host.c, r_sky.c, view.c, aw_ui.c) and the image's files.
