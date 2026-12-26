# CHIM regions: exterior cells on CHIM inside the legacy open world

_Last updated with AmiWind v0.0.76-dev3 (23 December 2026)._

<!-- contents start -->
## Contents

- [How a cell joins](#how-a-cell-joins)
- [The frame and its margin](#the-frame-and-its-margin)
- [The ground on the land](#the-ground-on-the-land)
- [Selecting cells](#selecting-cells)
- [The recordless open sea](#the-recordless-open-sea)
- [Preflight (seconds, before any stage)](#preflight-seconds-before-any-stage)
- [The ownership table](#the-ownership-table)
- [Not yet](#not-yet)

<!-- contents end -->

Status: the default of a full CHIM build since v0.0.47 (`--chim-regions`, BUILD-CHIM-CELLS-PRIVATE-LIST-47): with no
`--chim-regions`, `tools/build.py --builder chim` takes the cell list in the source tree, `config/chim-cells.json`
(every exterior cell of Vvardenfell, 1,409 cells: the release cells since v0.0.43), checked against
`docs/chim/cell-progress-reference.json` (the default of `--chim-regions-status`). `--chim-regions none` builds
with no CHIM region cells (the earlier default, kept selectable). Until v0.0.47-dev2 this was an experimental
option, off by default, and the releases named a cell list kept outside the source tree.

Update, 19 October 2026: this page describes how a cell joins a build, as designed in v0.0.36. Since v0.0.43 every
exterior cell of Vvardenfell is a CHIM frame (one cell per region frame, 1,348 of them, besides the three town
frames; [release notes](../releases/notes/RELEASE-v0.0.43.md)), so "the legacy open world stays the default" below describes
v0.0.36, not the releases.

CHIMport ([CHIMPORT.md](CHIMPORT.md)) converts the island cell by cell and grades every cell
([cell tracker](CELL_TRACKER.md)). `--chim-regions` puts finished cells on CHIM in a normal build, inside
the legacy open world: the player walks from legacy land onto CHIM cells and back. Nothing else changes:
the towns, the interiors and every other open-world map stay as they are, and the legacy open world stays
the default.

## How a cell joins

The legacy open world is one map per cell (`vfNNNN`, the open-world directory `world/regions.awr`); denser
cells are split into 2 x 2 or 4 x 4 maps (316 and 12 of 1,404 cells), whose cores tile exactly that cell. A CHIM
region frame is **one cell**, and its frame map **takes the place of that cell's open-world map under the same
name**: `maps/vfNNNN.bsp` gives way to
`maps/vfNNNN.chim`, an empty world whose worldspawn names its CHIM frame (`_chim_frame`), and the engine
draws, collides and streams the cell from the CHIM world as it does for a CHIM town ([ENGINE.md](ENGINE.md)).
The map name stays `vfNNNN`; only the file extension says it is a frame map (`vf1637.chim` beside
`vf1638.bsp`). The engine and every tool find a map through one resolver: `maps/<name>.chim` when the image
has a CHIM world and that file exists, else `maps/<name>.bsp`
([WORLD_FORMAT.md](WORLD_FORMAT.md#frame-maps-are-chim-files)). With `--chim-frame-ext bsp` the frame map
replaces `maps/vfNNNN.bsp` under its own file name, as before.

Because the map keeps its name and its directory row:

- the engine's hand-over between open-world maps (`aw_world.c` `AW_WorldDestination`) is unchanged: the
  player enters the cell at its edge and leaves 64 units past it, exactly as between two legacy maps; from
  one CHIM cell to the next is one map load, as before;
- saves, the world map, teleports, fog, the location HUD and every open-world tool keep working by name;
- walking the island loads no more maps than the legacy open world does.

The directory row keeps its core (the cell) and its cover; only its origin height becomes 0 (a CHIM
frame's heights are the game's x 0.25; a legacy map's are shifted to fit its own range).

A divided cell is one frame too (CHIM-REGION-DIVIDED-CELLS-36): none of its legacy maps is made, the world
terrain stage widens the row of its first map (lowest index) to the whole cell, and the other maps' rows become
aliases of it with the same origin, core and cover. The engine takes the first row whose core holds a point, so
the whole cell resolves to the first map's name, where the frame map is installed; no alias is ever a
destination. The earlier method (`--chim-region-rows legacy`, which copies one legacy map) takes one-map cells
only. Design: [BUILD_MANIFEST.md](../BUILD_MANIFEST.md) step 2b.

What the frame map carries over from the legacy map (`chim.frame_map.build_region`): its worldspawn (sky and
fog keys), its player start and its point entities inside the cell (flora sprites, sounds, as the legacy
chain made them), moved to the frame's origin. Every static of the legacy map must be a CHIM placement of
the frame (counted, refused otherwise), and an object the engine activates keeps its edict. Harvestable
plants: the CHIM world leaves them out, and the image step's harvest plan writes a catalogue for each region
frame map under the cell's map name, in the frame's coordinates (`tools/harvest_build.py plan_rows`); the
engine loads it with the frame map. That catalogue stays; any other catalogue of the replaced map leaves the
image (recorded). A coverage check stops the build when a plant the CHIM world left out is in no catalogue,
or a region cell's plant is not in its own frame map's catalogue (HARVEST-CHIM-REGION-LOSS-41).

## The frame and its margin

Each frame owns its cell (2048 map units) and carries a terrain-only margin of 896 units on every side
(no placements of its own there), so that from every hand-over point there is ground up to the fog plane
where the far terrain layer starts ([STITCH_AUDIT.md](STITCH_AUDIT.md), CHIM-FAR-BAND-GAP-36: at least
draw distance + 32). 896 units is also the legacy map's own coverage, and it makes the frame 15 x 15
chunks of 256 units, which the world's sector size (3) divides. Neighbouring frames may share margin
terrain (each stores its own copy); they never share their owned box (`chim.world.frame_order` compares
owned boxes). The margin multiplies a cell's terrain storage by about 3.5
([CHIM-REGION-MARGIN-STORAGE-36](../bugs/CHIM-REGION-MARGIN-STORAGE-36.md)).

Two build settings take that back (both the default since v0.0.36; `--chim-terrain-hull auto` and
`--chim-terrain-refs off` select the earlier per-chunk terrain):

- `--chim-terrain-hull compiled` (default): the chunks' standing hull compiled by qbsp from the same pieces instead of
  routed chains: about half the bytes. Each compiled hull is checked against the exact union of its pieces;
  pieces the compiler lost are patched in (model hulls too, `--chim-model-hull-patch`, on by default), and a
  chunk whose hull still fails keeps the routed hull
  ([CHIM-COMPILED-HULL-SHORT-36](../bugs/CHIM-COMPILED-HULL-SHORT-36.md)).
- `--chim-terrain-refs on` (default): terrain references (world format 0.7, [WORLD_FORMAT.md](WORLD_FORMAT.md)
  "Terrain references"): every chunk's terrain stored once per content and placed at an offset, so
  neighbouring frames share their margins and repeated sea floor is stored once.

Together, measured on two scratch worlds of 7 and 6 cells, the CHIM frames take 0.91 and 0.93 times the
bytes of the open-world maps they replace (copies with the routed hull: 4.3 and 3.6 times).

## The ground on the land

A frame's ground is laid on tiles of 128 units (`terrain_step`): every fourth LAND sample, two triangles per tile, the
drawn faces and the standing hull alike (`tools/chim/terrain.py`). The original's land has a sample every 32 units. On
a steep band beside a road or a bench that coarse plane stood up to 50 units (200 original units) over the original's
walkable ground below the band, and as far under it above the band, on a slope too steep to stand on: a box on the
original's ground (the player, every actor, a path grid) met a wall or slid off
([TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75](../bugs/TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75.md); the Ghostgate road
to Citadel Vemynal and the path inside Dagoth Ur's crater among them).

Since v0.0.76 the ground follows the land there (`tools/chim/land_fit.py`, the land fit, on by default; the build
setting `terrain_land_fit` `off` keeps the method before):

- **The rule.** Wherever the original is walkable dry land (an original triangle no steeper than the walk takes,
  about 46 degrees, with its corners above the water), the ground stands no more than one step (8.5 units, 34 original
  units: the height a box steps up) over the original surface, and no more than one step under it where only ground
  too steep to stand on holds the point. The original surface is the LAND samples with the original's own diagonals.
  Cliffs and water are not judged.
- **How a tile meets it.** A tile that would miss takes original samples: an edge takes the samples on walkable land
  that stand more than a step under it (or over a piece of it too steep along the edge to stand on), decided from the
  edge alone, so both tiles of the edge take the same samples and the ground stays closed; then samples inside the
  tile, the one furthest off the ground at the worst point first, laid in the Delaunay order with the original's
  diagonal on every whole quad. A tile still off the land at a point of its border lays that edge with all its samples,
  on both tiles; one still off the land after that keeps every sample (full detail), its neighbours the shared edges.
- **The check that decides.** After the ground is laid (and the hand-listed fixups applied), the whole frame's ground
  is measured against the original surface exactly (every vertex of the overlay of the two triangulations). A tile
  more than one step off walkable land refuses the frame: the build stops with the frame, the number of tiles and the
  five worst (`chim.build.land_fit_check`). With the land fit off, the same measure is printed and not enforced.
- **The coverage check on the new edges.** The frame checks cover 49 points of every tile with exactly one ground
  face. The land fit lays edges between any two original samples of a tile, and the ones that step one sample across
  and three along pass through some of those points (tile-local 79.9, 47.7 lies on the edge from 64, 0 to 96, 96).
  Such a point is checked on both sides of the edge, each side covered exactly once, so two faces meeting there pass
  and a face missing, an opening or an overlap on either side still fails (BUILD-SOLSTHEIM-LAND-FIT-GROUND-HOLE-76:
  the first full build with the land fit stopped at a Solstheim frame whose ground was whole). A point within four
  float32 steps of an edge (about 0.0005 units in a region frame) counts as on it: the compiler splits faces at
  vertices on these edges, and their stored coordinates sit up to a few hundred-thousandths of a unit off the line.
  An opening or an overlap of twice that still fails, and the frame check log names every point decided this way
  (frame, chunk, tile, tile-local place, distance from the edge).
- **What it costs.** Measured on the v0.0.76-dev1 world's own terrain inputs (every land region frame, laid without
  the door, resident and lava detail tiles): 244,707 frame tiles (70,590 tiles of the island, in 939 exterior cells)
  stood more than a step off walkable land before, none after. The ground's triangles grow from 2,651,073 to
  3,579,054 (+35 %): 267,132 tiles take samples, 8,717 of them every sample, and 158,539 of the 299,025 chunks change.
  Balmora's frame had 1,355 such tiles (8,688 triangles, 13,685 after), Vivec's 1,016 (28,883, 33,541 after). In the
  heap gate's ring the frames measured grow by up to 274 KB at their peak; the tightest frame (x+10/y+00) goes from
  7,276,000 to about 7,326,500 bytes of the 7,340,032 the 32 MB bank allows, and x+18/y+04 moves over the 16 MB budget
  (6,109,792 to about 6,267,600). The heap gate decides at build time, as for any other change. Measured in the
  v0.0.76 final build: x+10/y+00 peaks at 7,328,752 bytes (11,280 of the bank left), x+18/y+04 at 6,232,320 (it now
  needs 32 MB of Fast RAM; six frames do, against five in v0.0.75).
- **On disk.** The world's sector stores grow by 175,453,500 bytes (0.16 GiB) against v0.0.75, nearly all of it
  the ground: 17,708 more terrain records (98,682 to 116,390; 293.3 to 468.0 MB), 4,045 of them more in the plain BSP
  form and 13,629 more in the generated one. Chunks and textures keep their counts, the models grow by 0.48 MB in
  nine frames, and no record is stored twice. 99.8 % of the growth is in the 1,010 frames whose ground takes original
  samples (about 656 bytes per fitted tile); the other 0.31 MB is in three frames beside fitted ones (ground records
  the fitted frames' chunks use, or records moved between sectors).
- **Not yet.** Seyda Neen's frame lays its own ground (`tools/chim/seyda.py`) and is neither fitted nor checked:
  measured on the v0.0.76-dev1 world, 957 of its 6,552 tiles stand more than a step off walkable land.

## Selecting cells

    tools/build.py ... --builder chim [--chim-regions SET ...] [--chim-regions-status FILE]

`SET` is one of (none given: `@config/chim-cells.json`):

- `none`: no CHIM region cells (the earlier default);
- `seabed`: the empty sea cells (a LAND record, nothing placed);
- `coast`: the finished land cells of ring 1 (the cells that touch the sea);
- `sea-ring`: both;
- `coast2`: the whole coastline of v0.0.36 (project decision 11 October 2026): every cell of rings 1 and 2 from
  the sea. A cell that cannot go on CHIM (not finished in CHIMport, open sea, inside a town's frame) is left
  out and listed with its reason under `dropped` in the ownership table; nothing in it is refused;
- a region name (`"Bitter Coast"` finds "Bitter Coast Region"): its finished cells;
- `@FILE`: a CSV with `x` and `y` columns (the tracker's Export CSV as it is), a JSON cell list
  (`aw-chim-cells-1`, schema `config/schemas/aw-chim-cells-1.json`: `cells`, `regions`, `reason`,
  `notes`, `recordless`), or the Toolkit World Map state export (`selected_cells[].cell`).

With no `--chim-regions`, the default is `config/chim-cells.json` and `config/chim-sea-grid.json` (the recordless
open sea inside the base game's box, below).

## The recordless open sea

The world map ends at the box of every exterior cell record of the selected game files: OpenMW draws its world map
over exactly that box (`apps/openmw/mwrender/globalmap.cpp`, lines 291-308). With Morrowind.esm, Tribunal.esm and
Bloodmoon.esm that box is cells x -29 to 23, y -19 to 28 (2,544 cells); with the base game alone it is x -18 to 23,
y -19 to 27. Inside the box the original game has open sea wherever no cell is defined: a cell that no game file has
a record for is made the first time it is needed, as an empty exterior cell with water
(`apps/openmw/mwworld/worldmodel.cpp`, lines 55-62, the `HasWater` flag), the water at the sea level
(`apps/openmw/mwworld/cell.cpp`, lines 98-102) over the flat default height of -2048 units
(`components/esm3/loadland.hpp`, line 77; `components/esmterrain/storage.cpp`, lines 571-577). So the player can swim,
walk on water or jump between Vvardenfell and Solstheim, and around both, as far as the map reaches.

AmiWind builds every cell of that box. A cell with a record is built as before. The cells without any record (982 of
them) are the open-sea frame of the shared ocean chunk ([WORLD_FORMAT.md](WORLD_FORMAT.md), "Shared ocean chunk"),
listed in two cell files marked `"recordless": true` and written from the game data by `tools/chim/sea_grid.py write`:

- `config/chim-sea-grid.json`: the 542 recordless cells inside the base game's own box, part of the base world, so a
  build without Bloodmoon has its own whole map;
- `config/solstheim-sea-grid.json`: the 440 recordless cells of the area Bloodmoon adds to the box, a world of their
  own in the Bloodmoon module (the stage `bloodmoon-solstheim-sea`, the store `chimsea`). They are not in Solstheim's
  world, so Solstheim's store index does not grow: its densest forest frame has little room left at 32 MB.

The rule for these cells, in the preflight: a cell of a recordless list is open sea even when the tracker file has no
finished status for it (every such cell is the same shared ocean chunk, measured once); the preflight checks with the
game files, in seconds, that no file has a CELL or LAND record for any of them, and refuses the build otherwise. Their
frames come after every other cell of their world, so the frames, the frame map names (`vfNNNN`, `slNNNN`) and the
placement order of the cells built before stay as they were; the base world's routing rows for them follow its
earlier ones. The progress tracker counts them as sea in the game once a build that holds them is ingested.

The edge of the world (the sea current of [WORLD_BOUNDS.md](../WORLD_BOUNDS.md)) is then only at the edge of the box.
Where two worlds meet (Vvardenfell's and Solstheim's, Solstheim's and its open sea's, the open sea's and Vvardenfell's),
the engine hands the player over by the open-world directory, which holds every world's rows; that crossing is a
change of level, as the engine streams one store at a time.

The image step checks every frame of every store, every room and every crossing between two worlds against 32 MB of
Fast RAM in its first seconds (`tools/chim/traversal_heap.py`, the report `image/traversal-memory.json`): each frame
with its own store's index, each room by the rooms stage's early report, each edge between two stores and each door
between a room and a frame by the larger of its two ends (the area left behind is freed on a change of level). A
frame, room, edge or door over 32 MB stops the image step there, named.

Every exterior door into a room is checked, whether the room batch stage made the room in this run or took it from
its unit cache (CHIM-DOOR-TRAVERSAL-CHECK-ZERO-DOORS-CACHED-ROOMS-76: until v0.0.77 only the rooms made in the run
were taken, so every build whose rooms all came from the cache checked none of its 957 doors and passed). A door is
left out only for a reason the build records, counted by that reason in the report: its room is another room stage's
(the record's `held`), refused, an exterior-like cell, or in a batch the build did not select; or its cell is in no
store's regions (a map outside the CHIM stores, which its own gate measures). A door into a room no record names, a
door whose cell a store's regions hold without a frame, a converted room the early report does not measure, and a
door list with none checked each stop the image step. Run on the v0.0.76 final's own stages: 801 of the 957 doors
checked, none over, the least room 805,104 bytes (the door of Stahlman's Gorge, Solstheim, cell -27,26); 156 left
out (120 into the rooms of the Seyda Neen, Balmora and Vivec stages, 36 in cells outside the CHIM stores).

`FILE` is a CHIM progress tracker file (`cell-progress.json`) or the public reference
`docs/chim/cell-progress-reference.json`. The selection is resolved before any stage; the chim stage gets
the resolved cells on its command line (`--chim-regions-cells "x,y:k ..."`), so its fingerprint covers
exactly the cells and not the tracker file. `tools/chim/regions.py SET... --status FILE` runs the same
preflight on its own.

## Preflight (seconds, before any stage)

A build is refused, with every cell and its reason, when a selected cell:

- is not finished in CHIMport (taken: cell / terrain complete with or without lighting, owner states,
  audits passed, empty sea);
- is open sea without LAND and not listed by name (open sea is taken only from an explicit cell list; the recordless
  open sea of the map's box is listed, above: [WORLD_FORMAT.md](WORLD_FORMAT.md), [WORLD_BOUNDS.md](../WORLD_BOUNDS.md));
- lies in a town's frame (named on purpose; cells of `seabed`, `coast` and region names that do are left
  out and listed instead: towns keep their own frame);
- or leaves a pocket: up to 8 unselected cells enclosed by selected cells (4-connected, so a pocket open
  only at a corner is enclosed). A larger enclosed area, such as the island inside a sea ring, is legacy
  territory.

The CHIM world's gates then run on every frame (validation, stair walk, CHIM heap and zone walk), and the
image runs the frame-map heap gate on every replaced map.

## The ownership table

The chim stage writes `chim-world/chim-regions.json` (`aw-chim-ownership-1`): every cell with its frame
id (`rcm7_p2` for cell -7,2) and kind (seabed or land), every frame (cell, origin, owned core, ground with
the margin), the cells left out with their reasons and the selection. The image step reads it to replace
the maps; `chim-removed-legacy.json` records every replaced file with its hash, and the optimizer receipt
lists the replaced maps under `chim_rebind.replaced_by_region_frames`.

## Not yet

- Open sea outside the map's box stays outside the playable world (the original game's sea goes on; AmiWind's ends at
  the edge of the map). Inside the box every cell is built, with or without a record (above).
- Harvest catalogues of replaced maps, night-lamp entries of their cells, and the entity tracker's view of
  the replaced maps (it is taken before the replacement).
- Prefetch across the hand-over. (The border audit measures region frames: `tools/chim/stitch.py audit
  --regions all`.)
- Frames larger than one cell (fewer margins): they need a frame that owns several directory rows;
  with terrain references the margins between neighbouring frames are already stored once.
