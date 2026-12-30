# World map and progression journal

_Last updated with AmiWind v0.0.76 (22 December 2026)._

<!-- contents start -->
## Contents

- [Open map reports - 4 October 2026](#open-map-reports---4-october-2026)
- [Map version 2, the default (since v0.0.68)](#map-version-2-the-default-since-v0068)
- [M: Vvardenfell overview](#m-vvardenfell-overview)
  - [Place markers (since v0.0.66)](#place-markers-since-v0066)
  - [Explored land (since v0.0.66)](#explored-land-since-v0066)
  - [Your markers (since v0.0.66)](#your-markers-since-v0066)
  - [The hot marker and the compass (since v0.0.66)](#the-hot-marker-and-the-compass-since-v0066)
  - [Land colours (switch, since v0.0.66)](#land-colours-switch-since-v0066)
  - [Local map (since v0.0.66)](#local-map-since-v0066)
- [Map file formats: v1 and v2 (lava pools)](#map-file-formats-v1-and-v2-lava-pools)
- [Region name and debug teleport](#region-name-and-debug-teleport)
- [J: earned journal entries in two facing pages](#j-earned-journal-entries-in-two-facing-pages)
  - [Quests (since v0.0.59)](#quests-since-v0059)
- [Persistence and validation](#persistence-and-validation)
- [v0.0.27-rc4 selector regression and rc5 source correction](#v0027-rc4-selector-regression-and-rc5-source-correction)
- [v0.0.29 focus cancellation candidate](#v0029-focus-cancellation-candidate)
- [v0.0.29 lava and weather map study](#v0029-lava-and-weather-map-study)
- [v0.0.29 click marker and debug-HUD destination selection](#v0029-click-marker-and-debug-hud-destination-selection)

<!-- contents end -->

## Open map reports - 4 October 2026

The maintainer reports three post-release v0.0.28 map issues: both F10 command aliases
`dbg tp map` / `dbg map tp` failed (a later `dbg tp map` retry worked), the
IN-GAME MAP PROTOTYPE screen has many
white/yellow spots, and mouse clicks do not switch DEBUG / IN-GAME views.
The screenshot confirms the affected map screen but not the dots' meaning.
Source inspection has since found an incorrect visible-HUD gate and an omitted
AWM1 palette remap. The v0.0.29 candidates preserve checked teleport arrivals,
explicit map/story availability and map area metadata. Twenty-three focused
interpreted checks pass on Windows and Linux, with two actual C world-UI/console
fixtures passing on Linux. Fresh target map/click/teleport acceptance remains
pending; the published image has not changed. See
[MAP-TELEPORT-28](BUGS.md)
and [MAP-SPOTS-28](BUGS.md),
plus [MAP-VIEW-SWITCH-28](BUGS.md).

The post-RC3 development checkpoint adds two on-demand screens. They use the
normal single-player menu pause, leave music servicing active, capture mouse
movement and return to play without changing the player's location.

## Map version 2, the default (since v0.0.68)

M opens map version 2: the original game's map in the same golden frame as the attributes, inventory and magic views.
The map before it stays in the game as map version 1, the debug map (below).

- **The frame.** The window's box and its title bar, the map in a box of its own (a 304 by 142 pixel picture) and a
  footer box, the same frame and borders as the other menus. There is no DEBUG or IN-GAME button, and no lava colour
  or legend (the original's map marks no lava). Everything else of the in-game view is there: the explored land, the
  place squares named on mouse-over, your markers and the hot marker, the original arrow, and the World and Local
  views.
- **The title** names the place you are in, the way the original's map window does (OpenMW: the world's cell name):
  - a room shows its own name (Seyda Neen, Census and Excise Office);
  - outdoors, a named cell shows its own name (Balmora, Mournhold, Great Bazaar), and any other cell its region's name
    exactly as the game data has it (Bitter Coast Region; Bloodmoon's regions are named "Solstheim, Hirstaang Forest"
    and so on in the data itself);
  - a cell with neither shows Wilderness (the game's own default cell name).

  The name is drawn in the game's own font, like the inventory's title. A shared layout helper measures it against the
  plaque (288 pixels of text in the 308-pixel title bar). Only a name too wide for that is drawn in the console glyphs,
  and a name too wide even for those ends in "...".
- **The footer**, two lines:
  - the close keys (the key bound to the map, M by default, and Esc; the bound key also closes it), a hint or the
    markers' last message, and three tabs in the inventory's tab style: World, Local (also Tab) and K markers;
  - the view's keys, as in version 1: + / - or the mouse wheel zoom (six steps), a drag, the arrows or WASD pan, Home
    fits the island and P centres the player. A room's plan has no zoom or pan, so this line is left out there.
- **Version 1 on the console:**
  - `dbg dbgmap on` (or `true` / `1`) shows the debug map: its DEBUG / IN-GAME / WORLD / LOCAL buttons, the lava
    colour and legend, and the debug view's right-click teleport, as before v0.0.68;
  - `dbg dbgmap off` (`false` / `0`) goes back to version 2, and `dbg dbgmap` alone switches between them;
  - `dbg maptype 1` and `dbg maptype 2` do the same.

  It is one saved setting, `aw_map_version` (2 by default), read when the map opens. `dbg tp map` always shows the
  version 1 teleport screen.

**Which names fit.** Measured with `tools/map_title_fit.py` on the three masters (Morrowind, Tribunal, Bloodmoon) and
the title font of the v0.0.68-dev7 image:

| | Names | In the game's font | Widest |
| --- | --- | --- | --- |
| Regions | 16 | 16 | 159 pixels: Solstheim, Felsaad Coast Region |
| Named outdoor cells | 95 | 95 | 191 pixels: Solstheim, Gyldenhul Barrow Entrance |
| Rooms | 1,328 | 1,328 | 251 pixels: Balmora, Nalcarya of White Haven: Fine Alchemist |

Every name fits the game's font, with 37 pixels to spare, so no name falls back to the console glyphs with the shipped
font. The fallback is still there for a font that draws wider. The image's own tables (`world/region-names.awn` with
Mournhold's five districts, and the 1,323 built rooms of `cell-numbers.json`) give the same result.

**Budget.**

| | Cost |
| --- | --- |
| RAM | one setting and a 64-byte title |
| Disk | none: the name comes from the cached region row and the loaded map's keys |
| CPU on open | one name worked out and measured |
| CPU per frame | the frame's boxes and the footer's glyphs; the picture is 4,880 pixels smaller than version 1's |

## M: Vvardenfell overview

M, or the bindable command `aw_worldmap`, opens the whole base-master island. Since v0.0.68 this section describes
the map as both versions draw it. Version 1 (`dbg dbgmap on`) keeps the DEBUG / IN-GAME / WORLD / LOCAL buttons and the
lava legend.
Drag or use arrows/WASD to pan; wheel or +/- to zoom. P centres the player, G
shows the original exterior-cell grid, and Home fits the island. M or Escape
closes it. A white cross is the player; labelled points mark current converted
areas. The position is derived from the current area's actual conversion origin
and scale. Inside an interior the screen explicitly has no exterior position
fix; it does not pretend interior coordinates are world coordinates.

In rc1 the cross reads the simulated player's current source XYZ on each draw,
using the same transform as the HUD. Zoom/pan survive closing and reopening the
map; P centres the current position. The header includes live source XYZ, since
ordinary walking may move less than one pixel at whole-island scale. The separate
mouse pointer is not the white player cross. The map pauses ordinary play.

**TODO, explicitly deferred:** original-game unexplored-map masking / discovery
occlusion. rc1 keeps the entire island overview visible.

The terrain is a reduced, palette-matched overview. The 489 by 512 pixel packet
is **250,520 bytes**, including bounds, ocean colour and area transforms. It is
allocated/read only when opened and freed on close.

**The map's box (since the build after v0.0.68-dev12).** The map spans the box of every exterior cell record of the
selected game files, the box OpenMW's world map draws (`apps/openmw/mwrender/globalmap.cpp`, lines 291-308): with
Bloodmoon, cells x -29 to 23 and y -19 to 28, so Solstheim, the sea between the islands and the sea around both are on
it, a 512 by 464 pixel picture (about 237,600 bytes while the map is open). Before, the box was that of the land with
heights (cells x -28 to 23, y -16 to 28), which left out the westernmost sea column and three rows south of Vvardenfell.
The terrain overview is drawn over its own land box and placed in the larger box; the rest is the map's water. The
in-game map (version 2) shows Solstheim as you explore it, by the same explored-land rule and the same saved state as
Vvardenfell (below); the debug map (`dbg maptype 1`) shows all of it. Solstheim's place markers come from the same
table, with Bloodmoon's places added, grouped by the name before the first comma as OpenMW groups them
(`apps/openmw/mwgui/mapwindow.cpp`, lines 1103-1139). Map pixels stay in memory while open. The region-name lookup reads a small
record on first use or a changed exterior cell and caches that result. Ocean beyond the image has the same colour as the map's
water; panning has a bounded ocean margin. The separate
[terrain pass](WORLD_TERRAIN.md) supplies playable regions and their origins.

### Place markers (since v0.0.66)

The map shows the original game's place markers: a small square for every named exterior cell,
the way the original and OpenMW mark Vivec, the forts, camps, shrines and ruins. Cells that share
a name before the first comma ("Vivec, Arena", "Vivec, Foreign Quarter") are one marker, placed at
the average of their cells. Hovering the pointer over a square names the place in a box beside it.

- The in-game view shows the places the player knows: a place shows once its spot on the map is
  explored (below), and a script's `ShowMap` reveals the places whose names start with its text,
  in any case, as in the original and OpenMW: `ShowMap "Vivec"` reveals every Vivec cell (the
  list `ShowMap` already kept, saved with the game and cleared by New Game). Until v0.0.67 a name
  that held the text anywhere counted, so `ShowMap Vos` also revealed Tel Vos.
- Dialogue reveals places the player has not visited, as in the original game: in the opening,
  Sellus Gravius's answer about Balmora runs `ShowMap` for Balmora, Pelagiad and Moonmoth Legion
  Fort, so their squares show from then on. The dialogue results of `Morrowind.esm` call `ShowMap`
  515 times. A revealed settlement (Balmora, Seyda Neen) shows like any other place; until v0.0.67
  a settlement showed only once its spot was explored, so Balmora stayed hidden after that answer.
- The debug view shows every place.
- No new image data: the names and cells come from `world/region-names.awn`, which the image
  already carries for the region line. The map reads it when it opens (66 bytes per named place
  for the moment of reading, then a 6 KB table of at most 128 markers while the map is open) and
  frees it on close. In play the only work is one region lookup when the player enters a new exterior
  cell.

Names appear only on mouse-over; in play the settlements are squares like the other places.

### Explored land (since v0.0.66)

In play the map hides the land the player has not explored. It opens around the player as
they walk, the way OpenMW's map fog clears: everything within 0.17 of a cell's width of the
player. A place square shows once its spot is explored, or once a script's `ShowMap` names it.
The debug view shows the whole island. The player's own markers and the hot marker are drawn
above the fog; hovering one shows its name.

The World view in play opens on the player. The first time it shows the player in a game (after
New Game or a load), it is centred on the player at the closest zoom that still holds all the
explored land around them, at most the Local view's zoom. After that it keeps the zoom the player
chose and centres on the player each time the map opens, as OpenMW's world map does. Until v0.0.67
it opened at the whole-island zoom, about 3 pixels a cell: a new game's explored land was a few
pixels wide and lay under the player's arrow, so the World tab looked empty until the Local view
had changed the zoom.

- Resolution: each exterior cell is split into 8 by 8 squares (1024 units, about the width of a
  house). OpenMW splits a cell into 32 by 32 and the original game's saves into 16 by 16; 8 by 8
  keeps a whole explored island at about 17 KB.
- Memory: only cells the player has walked in hold a row, 12 bytes each, taken 64 rows (768
  bytes) at a time. A whole explored island (about 1,400 land cells) is about 17 KB; a fresh
  game a few hundred bytes. While the map is open, one bit per square over the map's bounds
  (about 3 KB) is built and freed on close. The map screen reads these rows, and every reveal
  changes them, so they stay in memory; the save is the copy on disk.
- In play: a reveal after every 128 units of walking, a few dozen bit tests.
- Saved with the game (block `AWFG`: 5 bytes for a fully explored cell, 13 for the others), read
  back when the game is loaded, and cleared by New Game. A save from before v0.0.66 starts with
  the map unexplored. It now has a section of its own in the save, as long as it needs (before,
  it shared the actor block, and a well explored map with a full block refused the whole save);
  the land is never cut. A well explored game, 1,752 cells and 300 rooms, takes 20,268 bytes.
  Saves made by the earlier v0.0.66 builds, with it in the actor block, still load.

### Your markers (since v0.0.66)

The player can set up to 256 named markers on the map by default (the setting `aw_map_markers_max`, 1 to
4,096, default 256, saved; lowering it keeps the markers already set and only stops new ones; since v0.0.66-dev3
the top is a guard, not the default, and a save with more markers than the allowance still loads them all).
The original game has no player markers; OpenMW keeps any number of notes per cell. Here:

- Right click on the map sets a marker at once, a cyan diamond named after the region there, or
  the nearest place when there is no region. In the debug view with the teleport pick, the
  middle button sets it (the right button picks the teleport target there).
- Left click on a marker opens its box: the name (up to 32 characters, typed in the console
  font), OK, Cancel and Delete; Enter is OK and Escape is Cancel. Left drag pans as before, so a
  pan never drops a marker. Hovering a marker shows its name.
- K, or the MARKERS button, opens the Markers menu: the list with each marker's name and region,
  sorted by name or by region (Tab, or a click on the header), a Find line that filters as you
  type, used and allowed counts. Enter or Centre shows the marker on the map; Rename opens its
  box; Follow makes it the hot marker; Delete (the button, the Delete key, Backspace on an empty
  Find line, or the row's Del) removes it; Remove all asks Yes or No first.
- The console: `marker find TEXT` lists the matches with their region, `marker show NAME` (or
  its number) opens the map on it, `marker add NAME` sets one at the player, `marker del NAME`
  removes one, `marker clear` opens the Yes/No box on the map, and `marker` alone lists them all.
  The same commands are `dbg map marker ...`.
- The old single marker of earlier versions becomes marker 1 the first time a game with it is
  loaded or the map opens.
- Saved with the game in its own block (`AWMK`): 8 bytes, then 9 bytes and the name for each
  marker, about 10 KB with all 256 set. The list is taken as markers are set, so an unused
  allowance costs nothing. New Game clears them. A save with markers is refused by builds from
  before this block, as every new save block is.

### The hot marker and the compass (since v0.0.66)

One more marker has no name and is never in the list: the hot marker, an orange diamond with a
filled centre. H on the map sets it at the pointer and H on it clears it; Follow in the Markers
menu puts it on a named marker; `marker hot` sets it at the player, `marker hot NAME` on a named
marker and `marker hot off` clears it. `dbg tp mark` goes to the hot marker, else to marker 1.

The compass is a thin strip at the top of the view (120 by 7 pixels), off by default
(`aw_compass 1`, saved): N where north is, an orange mark in the direction of the hot marker (at
the strip's end when it is behind), and "here", "near" (within 2 cells) or "far" beside it.
Indoors it shows north only. It costs one square root and one arc tangent a frame while on.

### Land colours (switch, since v0.0.66)

The builder can colour the world map the way OpenMW does: each cell's coarse heights (the 9 by 9
WNAM values of its land record) pick a colour from OpenMW's map colour table, water below sea
level, the shore band, then land darkening towards the peaks. The table's values come from OpenMW
(GPLv3) and live only in the builder. It is a switch: `AMIWIND_MAP_COLOURS=openmw` (or
`--map-colours openmw`); the default stays the terrain overview until a picture comparison of the
two is saved.

### Local map (since v0.0.66)

The in-game map has a World and a Local view, as OpenMW's map window has: the two buttons in the
header, or Tab.

- Outdoors, Local is the world map at the zoom where about the 3 by 3 cells around the player
  fill the window, centred on the player, with the doors of the loaded area as small marks on
  explored land. Hovering a door names where it leads. The map opens on the view last chosen
  outdoors.
- Inside, the map always opens on the room's own map: a picture of the room from above (since
  v0.0.76), made when the map opens the way the original's local map is made (a camera straight
  down over the room's box). Every face that looks up is filled with its own texture, shaded by its
  slope under the same fixed light from above (a level floor at about nine tenths of its colour),
  the highest surface on top: floors, rugs, tables, shelves and the tops of walls show; ceilings,
  walls seen edge on, sky and the holes of see-through textures do not. Water is drawn see-through,
  what lies under it a quarter darker, as the original's map shows the walkways under a canal's
  water. The room's brush parts and a CHIM room's placed models are drawn where they stand, turned
  as in the game; before v0.0.76 a CHIM room's placed models were not on the map at all, so most
  rooms showed nothing. People, creatures and loose items are not drawn, as in the original. The
  player's arrow and the room's doors are on it, each door named on mouse-over after where it
  leads. World shows the island map as before. The picture has no pan, zoom or marker.
- A room's map is turned by the room's north marker (since v0.0.76), as the original's and OpenMW's
  are: the picture, the fog, the player's arrow, the doors and the detect marks turn together, so
  the arrow points where the player faces on the turned map. A room without a north marker is shown
  north up, as before. The builder reads each room's marker from the game's data (its turn about the
  vertical) and writes the angle into the room's map; 1,296 rooms of the base game and both
  expansions have one (the Census and Excise Office 135 degrees, the prison ship 45, the Hlaalu
  Underworks 180.5). The console says the turn when the map opens ("Local map: census turned 135.0
  degrees by its north marker."). The picture is fitted to the turned room, so a turned room may be
  drawn smaller than north up (a square room turned by 45 degrees by about 30 per cent); OpenMW's
  map also leaves a margin around it.
  The compass strip (`aw_compass`) still shows the game's north indoors.
- `aw_map_picture 0` (`dbg map picture 0`) draws the outline plan instead (walls bright, floors
  dim, ceilings left out); the plan also shows when the picture cannot be made (no memory for it,
  or no textured face that looks up).
- The plan shows the room, not how its file was compiled (since v0.0.76): an edge that two faces
  of one plane share is a cut the map compiler made (a big floor is cut into pieces of 224 units,
  a model's square into triangles) and is not drawn, so a floor is one outline instead of a grid of
  squares. A room built of brush parts (the Census and Excise Office and the prison ship keep
  their walls and furniture as separate brush models) has each part drawn where it stands, turned
  as it is drawn in the game; before, every part was drawn around the room's origin.
- Each room has its own fog: a 16 by 16 grid over the room's box, opened within 348 map units of the
  player (1,393 game units: OpenMW's reach, 0.17 of a cell; up to v0.0.75 it was 384, about a tenth
  farther) the same way the land opens, kept by the room's name, saved with the game inside the
  `AWFG` block (an `AWFI` part after the land: 2 bytes plus the name for a fully explored room,
  34 more otherwise) and cleared by New Game. A save without that part reads as before; a save
  from an earlier version keeps every square it had opened (the squares are saved, not the reach).
- The fog's edge is soft (since v0.0.76), as OpenMW filters its fog picture: each pixel of the
  plan lies between the centres of four squares, and their explored or not is mixed by how near it
  lies to each, in four steps from the plan's colour to the fog's (on the picture each step is a
  quarter darker, through the game's colour map, and the last the fog's colour). The explored area therefore has
  rounded corners and fades out over about one square, instead of the squares' hard steps; outside
  the room's box the fog closes in over half a square. The same 32 bytes a room are used, so the
  save and the memory per room are unchanged. The mixing is made once when the map opens and again
  only when a square opens; each frame is then one table lookup a pixel.
- Up to 2,048 rooms are kept (every room of the base game and both expansions, about 1,750); it
  was 256, and a room visited after the 256th never cleared, its doors hidden. A room is found by
  a small index of its name (the last one asked for at once), so the plan's 256 squares cost one
  lookup a frame.

Budget (counted, not yet measured on the emulator or the Pi):

| | Cost |
| --- | --- |
| RAM while the map is open inside | the picture: the picture and its fogged copy, one byte a pixel each, and the fog steps' table of 1,280 bytes: 87,616 bytes (304 by 142, map version 2) or 97,376 bytes (312 by 154, version 1), freed on close. The plan: one byte a pixel holding what is drawn and its fog step, 43,168 or 48,048 bytes, freed on close. And 92 bytes kept always (the fog steps' colour table and the squares they were made from; since v0.0.76 the room's turn and its turned box, 40 bytes) |
| RAM while it is made | the picture: the picture and a 2-byte height a pixel, 129,504 bytes (version 2) or 144,144 (version 1), the heights freed before the fogged copy is taken. The plan: 4 bytes per edge of the room's file to find the cuts (the Census and Excise Office: 24,547 edges, 98,188 bytes), freed before the map shows; without it every edge is drawn |
| RAM in play | 52 bytes per room visited (48 for the room, 4 for its name index; blocks of 64 rooms), at most 2,048 rooms (106,496 bytes if every room is visited; 300 rooms: 17,408); unchanged by the soft edge and the picture |
| Disk | none: the picture and the plan come from the loaded map, no new file; a turned room's map carries its angle, one key of about 20 bytes |
| Save | 6 bytes plus 3 to 49 bytes per room; unchanged by the soft edge and the picture |
| CPU on open | one pass over the room's faces and its parts; only the faces that look up and reach a pixel's centre are textured (the console line "Local map: ... ms" gives the time, with the faces drawn, parts and pixels written). Counted on three rooms: the Census and Excise Office 36,193 faces looked at, 15,555 look up, 1,572 drawn, 16,732 pixels written; the prison ship 24,909 / 10,040 / 3,276 / 12,620; the Hlaalu Underworks 34,296 (twice: it has water) / 12,055 / 2,489 / 18,263. Estimated from those counts and the compiled code (not measured on a 68040): about 13 to 16 million cycles a room, 0.25 to 0.32 seconds at 50 MHz; the outline plan before it, on the same estimate, 0.5 to 2 seconds in the first two rooms (two maths library calls per corner of every face). On the host (a native build of the same code) the picture took 0.50 to 0.67 ms against the plan's 1.10 to 1.15 ms |
| CPU in play | 256 square tests after every 32 units walked inside |
| CPU while open | the fog steps made again only when a square opened (four square tests and a few integer sums a pixel; in a turned room each pixel is also turned back into the room's squares, two additions and a few shifts more, and a pixel outside the room's box is fog at once); each frame one table lookup a pixel (a copy of a row for the picture), the doors. On the host the fog steps took 0.08 to 0.11 ms in the three turned rooms against 0.13 ms north up |
| CPU on open, turned room | each corner of a face turned once (four multiplications); the console line counts the faces reaching a pixel's centre in the turned picture (the Census and Excise Office turned: 2,315 faces, 11,360 pixels written) |

| Setting | Default | Meaning |
| --- | --- | --- |
| `aw_map_picture` (`dbg map picture`) | 1 | the room's picture from above (saved); 0 draws the outline plan |

Pictures made by the builder (a top-down picture per exterior cell and per room) would cost disk
and build time and are not built: a room's picture at the map's size is about 43 KB before
compression, about 57 MB for the 1,321 rooms, against none for the picture made when the map
opens.

Not yet: the Detect and Mark spell dots.

## Map file formats: v1 and v2 (lava pools)

The builder writes `id1/world/map.awm` from your own game data at build time (nothing of it is in this
repository). Builder option `--world-map v1|v2` (config key `world_map`; recorded in the build receipt's
build settings and in `id1/world/conversion.json`) chooses the format; the default is **v2**.

- **v1 (`AWM1`):** the terrain overview above: header (size, source bounds, settlement count, ocean colour),
  60-byte settlement rows, then the palette pixels. `--world-map v1` writes it byte for byte as before.
- **v2 (`AWM2`):** the same bytes under the `AWM2` tag, followed by one `LAVA` section: the tag, the pool
  count, the outline point count and the lava colour (a palette index), then one 24-byte row per pool (its
  exterior cell, point count and bounds) and the outline points in original Morrowind world units, the same
  coordinates as the map's bounds. All little-endian.

The pools are the molten lava pools of the exterior cells found by the lava census rules
([Lava](LAVA.md#on-the-world-map)). The layer draws the **visible** lava (WORLDMAP-LAVA-MISMATCH-36): a pool is a
flat tile laid into the land, and where the land rises above its surface the lava is buried and the player sees
ground. The builder reads the land heights of the master (LAND records, bilinear between the 128-unit vertices)
and covers each pool with axis-aligned rectangles, one row per rectangle, on a 64-unit grid (finer for small pools
and ovals; 128 or 256 only when the rows would exceed the 8,192-row guard, five times the land cells of the base game and both expansions). A grid square is lava when at least
half of its sample points lie on land below the pool surface and its corners lie in the pool's footprint; a pool
the land buries completely has no row. The rows are rounded to whole units. Measured on the Game of the Year
masters: 349 pools in 27 cells (Molag Amur, Sheogorad, one at Red Mountain), 27 of them buried completely, 1,713
rectangles, 95,900 bytes of LAVA section (the earlier whole-outline layer, 1,412 points, was 19,688 bytes and
painted 54 % of the pool footprints over ground). The lava colour is the palette entry nearest a lava
orange that no terrain pixel and no ocean fill uses and that the sky palette step neither remaps nor remaps
onto, so on the map that colour means lava and nothing else (lava-named rock and ground textures are not
lava and are not painted). The earlier whole-footprint method stays in `lava_layer(pools)` without land.

The build checks the layer before it writes the file: every row belongs to a census pool in its cell and lies
inside that pool's footprint (within one unit), and `tools/lava_map.py` `audit` samples every pool at 16 units
against the land: a pool that paints more than 12 % of its footprint on buried land, leaves more than 20 % of it
visible and unpainted, or paints a point where the land is more than 96 units above the surface stops the step
with the cell named. On the real masters the layer paints 0.8 % of the footprints on buried land and leaves 0.7 %
unpainted, with the land at most 83 units above the surface under any painted sample. The receipt records pools,
covered, buried, rectangles and the audit areas. `python3 tools/lava_map.py --data-files DIR` prints the audit per
cell and a TOTALS row.

In the game both views (Debug and In-Game) of map version 1 (`dbg dbgmap on`) draw the pools by default, with a
"LAVA" legend in the map's lower left corner; map version 2, the default since v0.0.68, marks no lava, as the
original's map. A pool's outline is filled where a screen pixel's centre lies inside it; a pool smaller
than a pixel marks the one pixel that holds its centre. The settings:

| Setting | Default | Meaning |
| --- | --- | --- |
| `aw_map_lava` (`dbg map lava`) | 1 | 0 hides the lava layer |
| `aw_map_format` (`dbg map format`) | 2 | 1 draws a v2 map as the v1 map (terrain and settlements only) |

A v1 file still loads and draws as before. The pools are read with the map when it opens and freed when it
closes; nothing is drawn or held while the map is closed. Cost while open: each pool is rejected by its
bounds before its outline is used; on the host the map draw took about 4 microseconds more per frame at the
whole-island view (349 pools, about 350 lava pixels) and no measurable extra when zoomed in. Not yet measured
on 68040 hardware.

## Region name and debug teleport

The debug view of map version 1 shows **REGION: <name>** at the bottom right beneath the map
viewport (map version 2 names the place in its title instead). It uses the player's original source coordinates, not the mouse,
view direction or panned map centre. The same name appears beside the optional
compass/heading HUD. Original exterior CELL coordinates select CELL.RGNN; that
identifier resolves through REGN.NAME to the original REGN.FNAM display name.
Negative coordinates use floor division by the game's 8192-unit cell size.
No region boundaries or names are invented. Missing data or interiors without
an exterior coordinate fix display `unavailable`.

`dbg tp map` (or `dbg map tp`) opens **DEBUG TELEPORT** with **CLICK ON TARGET TO TELEPORT**.
Click inside the map to select a destination and display a red crosshair. The
**TELEPORT** button appears at the bottom right; clicking it confirms travel.
Enter also confirms an existing selection; Escape cancels. Selection survives
zoom/pan without changing its world coordinates. Right-drag or arrows pan this
mode. The ordinary M map retains left-drag panning. Its v0.0.29 debug-HUD
mode also supports the explicitly confirmed right-click workflow below.

The target is resolved to existing detailed-town or world-terrain coverage.
Landing uses the actual standing collision hull, with a checked normal spawn
and an explanatory message if the selected column is blocked. Highest supported
surfaces can include roofs. Missing destinations fail without starting travel.
This is a single-player debug aid, not unlocked in-world fast travel, discovery
progression or a promise that every map pixel is a reachable destination.

## J: earned journal entries in two facing pages

J, or `aw_journal`, opens the journal as the original game does (JOURNAL-ORIGINAL-VIEW-59, since v0.0.59): two
facing pages of every earned entry, oldest to newest, each day under its date heading, opened at the newest
spread. The heading has the original's form, for example **16 Last Seed (Day 1)**: the day of the month, the
month's name and the days passed counted from 1. The month names and the word "Day" are the game data's own
settings (`sMonthMorningstar` to `sMonthEveningstar`, `sDay`); day 0 of the game clock is 16 Last Seed. Entries
of one day follow under one heading, a blank line apart; a heading never ends a page without its first line.

The colours are the original's (since v0.0.75, JOURNAL-LOOK-NOT-ORIGINAL-75): the day headings, a topic's name and a
quest's name in the original's header red (153,0,0), the text in black. The game palette holds no red that close
(its nearest is a brown, 134,57,29) and no blue near the links' colours, so while the journal is open three entries
of the interface's reserved palette bank are shown in the red and the two link blues (`dbg ui palette` says so), and
the reading font's letter edges are blended toward those colours.

Since v0.0.75 (READING-PAPER-BACKGROUNDS-75) the journal is drawn on the original's open book (`tx_menubook`, made
by the builder into `reading/spread.awi`), and its index on the original's bookmark over the right page
(`tx_menubook_bookmark`, `reading/index.awi`). While the journal is open, 26 palette entries (225 to 253, without the
three window inks) show the book's paper colours, read from `reading/paper-bank.txt`; every other entry stays the game
palette's, and the game palette itself is never written, so the screen is the game's again from the first frame after
the journal closes, whether by J, Escape, the console, a load or a region crossing. `dbg ui palette` names the paper's
entries and the bytes it holds (docs/PAPER_FONT_OPTIONS.md, "The reading screens' paper"). An image without the paper
files, or a machine without the memory for them, draws the plain pages instead: both one paper colour, 232,217,180
(before v0.0.75 the left page was 223,207,166, whose nearest game palette colour is a grey).

The text block on each page is placed so its margins inside the book's page art match. The art's paper runs from x 13
to 153 on the left page and from 165 to 307 on the right (of 320). Since v0.0.75-dev13 the dated pages follow the
maintainer's layout of the journal: the text starts at x 22 on the left page and 171 on the right and wraps at 128
pixels, so a line ends by x 149 on the left and 299 on the right; each page's first heading has its baseline at row 21,
the text under it starts 19 rows lower, lines are 14 rows apart (a heading's wrapped lines too) and a paragraph adds 9
more; a page that starts with text starts at row 26, and no line goes below row 166 (11 lines a page, as before). The
page number is centred under the left page at x 85 (baseline row 180) in the journal's brown, 92,53,30. Before
v0.0.75-dev13: x 18 and 171 with 132-pixel lines, every line (a heading, a text line, the blank line between
paragraphs) 14 rows apart with the first one's top at row 12, 11 lines a page (and before v0.0.75: x 14 and 170).
OpenMW's journal starts its text at about x 17 and 167 on the same scale.

The entries carry links, as in the original (since v0.0.75, JOURNAL-HYPERLINKS-QUEST-ENTRIES-67): the name of every
topic the journal holds is a link wherever it appears in an entry's text, in the dated pages and in a quest's entries,
found as OpenMW's journal finds them. A name counts where it starts the text or follows a space, a line break, a tab,
an apostrophe, a quotation mark or an opening bracket, in any case, and needs no word end after it ("Balmora's"
holds Balmora); of names that overlap, the longest wins ("Fighters Guild" over "Fighters"); an entry's own marked link
(`@Name#`) shows its name, a link when that topic is in the journal. A link is drawn in the journal's link blue
(37,49,112), under the pointer in the lighter link blue (58,77,175) and while the button is held in the pressed blue
(112,126,207: exact while the book's paper is shown, through one of its 26 entries; otherwise the palette's
nearest); it keeps its colour when it runs over a line or a page. Letting the button go
over it opens that topic's page (Q returns to the dated journal); letting it go elsewhere opens nothing. Topic pages
keep the links they had and use the same colours.

The button row has the original's buttons: **Prev**, **Topics**, **Quests**, **Close** and **Next**. Since v0.0.75
they are the original's word pictures (`tx_menubook_*`, made by the builder into `reading/btn_*.awi`), in the
original's three states: at rest, lighter under the pointer, and pressed while the left button is held on them; each
is centred in its click area, which is unchanged. A button acts when the left button is let go over it, as in the
original and as the journal's links do; let go elsewhere, it does nothing (before v0.0.75 it acted as it was pressed). The index's **Topics**, **Quests** and **Cancel**, and the quests
view's **Show all**/**Show active** and its **Back** (the original's **Cancel** picture, which does the same there), and
a quest entry's or topic page's **< Previous**, **Next >** and **Quests** (the **Prev**, **Next** and **Quests** pictures), are
pictures in the same way; each index picture is centred in its click area. A word without a picture (the quests
view's **All entries**, which the original does not have, or any word whose picture an image lacks or cannot be read)
is drawn in letters as before. Left/right,
Up/Down (since v0.0.75, as OpenMW's journal), Page Up/Down, Space and the wheel turn a spread; Home/End go to the
first/last spread. **Topics** (or T) opens the
original's letter index (since v0.0.70), laid out as the original's since v0.0.75 (JOURNAL-LOOK-NOT-ORIGINAL-75): it
covers the right page only, while the left page keeps the dated journal's page that was open, with its page number
under it and its links working. The 26 letters stand alone (without the brackets OpenMW draws around them) in two
columns, **A** to **M** and **N** to **Z**, where OpenMW's journal places its two index columns on the bookmark
(2 pixels further right since v0.0.75, so the bookmark's paper has 7 pixels on each side). The letters are 12 pixels
apart, the closest the reading font's tall capitals allow without one letter running into the next while all 13 rows
stay on the bookmark above row 160; in the default reading font a few neighbours (B and C, Q and R, R and S, T and U,
Y and Z) have no empty row between them. A letter's click area is 24 pixels wide, centred on it.

How the index is laid out is a saved setting, `dbg ui journalbuttons 1/2/3/4/5` (`aw_journal_buttons`; since v0.0.75,
5 by default since v0.0.75-dev13, 3 before). Settings 1 to 4 keep the two columns above and only move **Topics**,
**Quests** and **Cancel**; setting 5 is the maintainer's layout of the whole index, described below. With 1 to 4 the
buttons never cover a letter: each click area keeps at least one pixel of paper from every letter's. Those on the
bookmark are centred on the middle between the two columns (x 235.5, between the letters' ink at x 208 and 263); each
picture is centred in a click area 36 pixels wide.

| Setting | Topics and Quests | Cancel |
|---|---|---|
| 1 | Level at the bottom of the right page, on the page's paper beside the bookmark's slanted lower edges: **Topics** at the left (picture from x 173), **Quests** at the right (picture to x 300), 8 pixels from the page's edges, their pictures from row 171 to 184, 3 rows above the line of keys | On the bookmark's tip between **M** and **Z** (row 149) |
| 2 | **Topics**, **Quests** and **Cancel** stacked in that order on the bookmark between the columns, from the **J**/**W** row to the **M**/**Z** row (rows 114 to 153) | Under **Quests** |
| 3 | Stacked at the top of the bookmark between the columns, in the **A** to **C** rows (rows 9 to 35), **Topics** above | On the bookmark's tip, as in 1 |
| 4 | As in 3, with a line of the journal's ink (one row, at row 23) between **Topics** and **Quests**: as wide as the narrower of the two words' pictures (32 pixels, the **Quests** picture) and centred on the same middle line; it is not clickable | As in 1 |
| 5 (default) | Tabs across the top of the bookmark, written in the reading font at 14 pixels: **Topics** centred on x 204 and **Quests** on x 266, baseline row 24, each with a click area 56 by 23 from row 9; **Topics**, the tab in use, in red (145,31,21) and underlined 6 rows under its baseline, **Quests** in brown (92,53,30), the one under the pointer in a lighter red (170,32,18) | Centred on x 235 at 13 pixels, baseline row 159, click area 62 by 20 from (204,145); **Back** in its place while a letter is open |

Setting 5 (READING-PAPER-BACKGROUNDS-75, JOURNAL-INDEX-LETTERS-OVERLAP-75) replaces the two tall columns, in which the
letters touched each other and the buttons, with an index that looks printed on the paper: no boxes and no lines round
anything. Under the tabs a thin rule with a small diamond in its middle runs across the bookmark at row 36, and another
at row 138. Between them the 26 capitals stand in four centred rows, **A** to **G**, **H** to **M**, **N** to **T** and
**U** to **Z** (7, 6, 7 and 6 letters), 18 pixels apart, the rows' centres at rows 51, 75, 99 and 123 and the shorter
rows set half a letter in. The capitals are the reading font at 15 pixels, each centred on its place with its baseline
5 rows under the row's centre. A letter with topics is in the dark ink (49,27,14), one without them faded (164,139,98)
and not clickable, the one under the pointer in the lighter red; each letter's click area is its whole 18 by 24 cell,
so the cells meet and none overlaps another or a button. A letter's page shows the letter in red at 15 pixels (baseline
row 57) and its topics under it, centred, 17 rows apart from row 73, four at a time (the wheel and Page Up/Down move
them); a topic's click area is 118 by 15. **Quests** opens the quests in the same place. Setting 5 also takes the keys
of the maintainer's index: the arrows move a highlight (the lighter red, as under the pointer) to the nearest letter
with topics, tab, row or **Cancel**/**Back** that way, and past the four rows in view they move the rows; Enter or
Space acts on the highlighted one as a click does; a typed letter with topics opens its page; Escape backs out one
step (a topic's page to its letter's page, a quest's entry to the quests, a letter's page to the letters, the letters
or the quests to the dated journal; in the dated journal it closes the book). Moving the pointer takes the highlight
back. T, Tab and Q keep
the meanings described below, so they do not open their letters, and J closes the journal from anywhere. The
larger letters are small files the builder makes from the same reading font (docs/PAPER_FONT_OPTIONS.md, "Larger
letters"); an image without them, or with the old reading font chosen, draws the same layout in the 12-pixel font.

With 3 and 4 a letter's list starts under **Quests** (its title at row 40, then 7 names); with 1, 10 names from row 26;
with 2, 7 names from row 26, above the buttons (11 names from row 26 before). The journal moves between these buttons
only through their keys (T or Tab, Q), not by a focus that steps from one to the next. The letter the keys are on
is drawn in the header red, the one under the pointer in the lighter link blue, the others in black, as the
original's topic colours. A letter (click, or the arrows and Enter) lists, in the same place, the topics whose name
starts with it, in either case, and a topic opens its page: what was heard about it, with links to other topics. A
topic's page turns like a quest's entry (left/right, up/down, Page Up/Down, Space, the wheel; Home/End its first/last
spread)
and Q or Backspace returns to the dated journal. Tab steps back from a topic's page to its letter's list and from
the list to the letter index; **Cancel** (or Tab, or **Topics**) on a letter's list returns to the letters, and
**Cancel** (or Tab/T) on the letters returns to the dated journal at the spread it was left at. **Quests** (or Q)
opens the quests. Every letter is shown; one without topics lists none, as in the original. J/Escape closes. The mouse
stays in the panel. F10 closes the panel and opens the console.

The footer shows **Page 3/9** for the full journal. Following a link switches to a separate count such as
**Topic 1/2** for that subject alone. Press **Q** or **Backspace** to return to the same journal spread and
its full page count. **Tab** opens the topic list. A quest entry shows its number among the entries.

Before v0.0.75 a topic used the quest entry footer and showed "-1" for its number
(JOURNAL-TOPIC-PAGE-HINT-MINUS-ONE-75); Home and End on it loaded a quest's entry over it. Startup restores J and M when an older saved configuration leaves them unassigned, while retaining
custom bindings.

**Quests** (or Q, or Tab) opens the view by subject: the quest index below. It plays the role of the later
expansion's Quests button and is an extra beside the original layout. Select with arrows, wheel, Page Up/Down, the
draggable scrollbar or mouse, then Enter/click to read that quest's entries one at a time (headings centred on the
left leaf, long titles wrapped, the date in the same form as above). Clicking the quest heading follows that
quest; **All entries** reads every entry this way. Tab returns to the index, Q or Backspace to the dated journal.

The dated journal is built when the book opens: each entry's text is read once, laid out with the book's font into
lines and pages, and freed when the book closes. It has no page or entry limit of its own. The dated history it
reads is the one described below; kept quest stages without a date (a quest past the history's 32 quests, or a
save's stages without their dates) come first, without a heading. The journal, like books, scrolls and notes, is
drawn in font option 2 (the reading font at 16 coverage levels, its edges blended into the page); font option 1, the
older lettering, is the console's only, for one session (`dbg ui readingfont 1`); both use the same letter widths, so the lines,
pages and the topic links' click boxes are the same ([PAPER_FONT_OPTIONS.md](PAPER_FONT_OPTIONS.md#font-option-2-the-default)).

The supplied master contains 632 journal DIAL records, of which 629 have text:
**2,489 journal INFO entries**. They are typed binary DIAL/INFO records, not XML.
This master does not carry QSTN quest titles. Display labels are derived from
source identifiers, with explicit wording in `config/journal_titles.json` where
needed; identifiers remain authoritative for lookup and saves. These labels
must not be mistaken for authored quest-title metadata.

The source catalogue is private and stays on disk. Opening the journal loads
labels only into the bounded reader; a binary search fetches the selected entry's
text. The reader uses **28,188 bytes** while open and frees it on close. It never
reads all source quest text into the runtime heap. `%PCName`, `%PCRace` and
`%PCClass` expand for the current character within checked text bounds.

A script's or a conversation's `Journal` records a new earned stage with its date and time. Repeated grants
cannot duplicate it; `SetJournalIndex` changes a stage without writing history. Since v0.0.59 the dated history is
kept on the world change list with no quest or entry limit (JOURNAL-ORIGINAL-VIEW-59, AW-STATE-32-SLOTS-48): one
16-byte entry per earned stage (the quest's name hash, the stage, the day and the time of day), in the order earned,
saved only when it has an entry (save feature 128, `AWH1`, 16 bytes an entry). An older save's history (at most
256 entries of 32 quests) is taken over when it loads. The 32-slot copy is still written for older readers; it is not
a limit on play: when it is full, new entries still land in the dated history and are saved and loaded with it (kept
by a test since v0.0.66).
`dbg mwscript call journal QUEST N` records a stage as a script's `Journal` does; `dbg mwscript call setjournalindex
QUEST N` sets it without an entry; `dbg mwscript call getjournalindex QUEST` prints the index kept now. Since
v0.0.64 the console also takes the original's lines as typed: `Journal QUEST N`, `SetJournalIndex QUEST N` and
`GetJournalIndex QUEST` run the same three calls.

### Quests (since v0.0.59)

Every quest's stage is kept on the world change list by its quest id (the change list's quest table, saved with
the game), with no 32-quest limit. When the book opens it reads the stages the scripts hold at that moment and
lists every started quest from them (JOURNAL-BOOK-32-QUESTS-59):

- The quest index lists quest **names**, each name once even when several quest ids share it, sorted by name. A
  quest without a name is not listed; its entries still read under **All entries**. This is the rule OpenMW 0.51
  follows (`journalviewmodel.cpp`, `journalwindow.cpp`).
- By default the index shows the active quests. **Show all** (or the A key) adds the finished ones, drawn in the
  page ink instead of the link colour; **Show active** returns. A quest is finished when the journal entry of its
  kept stage finishes it (the entry's quest status in the game data; `world/journal.awj` carries it since the
  `AWJ2` form, which adds four bytes of status flags to each row; an `AWJ1` file still reads, with no quest
  finished).
- The entries: the dated entries first, in the order they were earned, then for every started quest whose kept stage
  has no dated entry (a quest past the dated history's 32 quests, or stages from a save without their dates) the
  entry of that stage, without a date, in quest order. Filtering by a name reads that name's entries.

The quest list lives only while the book is open: the catalogue rows of the started quests, one row per entry and
one per name (with 100 quests started, about 21 KB beside the reader), freed when the book closes. Opening the
book reads `world/quests.awq` once and, per started quest, one index lookup for its finished flag. `dbg mwscript call
journal QUEST N` sets a quest's stage for a test. The reader links quests; topics have their own pages (T from
the journal or the quest index).

#### The quest debugger: `dbg quest` (since v0.0.69)

To follow a quest step by step (DBG-QUEST-STAGES-69), `dbg quest` shows every stage of a quest from the game data and
where each stage is set, and sets any stage:

| Form | What it does |
| --- | --- |
| `dbg quest` | A list box like `dbg tp`'s: every quest of the journal catalogue by its shown name, the started ones first with their stage (an F after the stage: finished), then the rest; the buttons All / Active / Finished / To start; type to find a quest by its name or id. The line under the list names the quest's id and its stage. Enter opens its stages in the same box: the stage now marked `>`, the stages earned with a date marked `+`, F for an entry that finishes the quest, R for one that restarts it; the line under the list names who sets the selected stage. Enter on a stage sets it as Journal does; Space turns the switch "quiet" on, and Enter then sets it as SetJournalIndex does. The first row goes back to the start (quiet only). |
| `dbg quest ID` or `dbg quest WORDS` | Every stage of that quest on the console: its index, the entry's text on one line, the marks above, and under each stage the dialogue answers (who says it, on which topic) and the scripts that set it, with Journal or SetJournalIndex. Words find a quest by its shown name or its id (all of the words, in any order); when several quests hold them, their names are listed. |
| `dbg quest ID N` | Stage N as a script's Journal sets it: the dated entry and the notice; Journal never lowers a stage. |
| `dbg quest ID N quiet` | Stage N as SetJournalIndex sets it: the index alone, also lower, no entry. |
| `dbg quest ID menu` | That quest's stage box directly. |
| `dbg quest list` | The started quests with their stage, by name, the finished ones marked F; `dbg quest list all` also counts the quests not started. |

A stage is set through the same path a script's Journal and SetJournalIndex take, so the journal, the book and a
save see it as if the game had set it. The quests the engine keeps a stage for are those the game's compiled scripts
and dialogue results name; a quest nothing in the game names is shown, but its stage cannot be set.

Where each stage is set comes from a table the image step makes, `world/quest-sources.awq`: every Journal and
SetJournalIndex call of every dialogue answer's result and every script of the selected game files, read with the
script compiler's own tokens, kept when it names a journal quest and gives the stage as a number (the three game
files: 3,474 rows for 743 quests, about 115 KB on disk). Nothing of it is resident: a command reads the quest's own
rows (a binary search) when it asks, and the boxes hold their rows only while they are open (the quest box about
40 KB for the three game files' quests, the stage box about 8 KB). The first use is Fargoth's Hiding Place
(`MS_Lookout`: 10, 20, 30 and 100 from Hrisskar Flat-Foot's answers on the topic "Fargoth's hiding place", 40 from the
tree stump's script).

## Persistence and validation

AWS2 appends explicit journal history to the existing save fields. Each entry
stores a quest slot, stage, elapsed day and milliseconds within the day. The
history adds 4,100 bytes to a full in-memory state. At most 4,100 bytes are added
to a save; actual saves store only earned entries. The 32 KiB save packet ceiling
is retained and tested with maximum actor and history counts. Old AWS1 decoding
retains indices but creates no invented entry dates or history. The independent
content-fingerprint check still governs whether an old save can be loaded.

Host tests cover negative-cell transforms, geometry conservation, full-object
overlap, malformed asset bounds, disk-member-relative offsets, missing files,
page/index navigation, panel exit, cached map pixels and journal text, history ordering,
duplicates, capacity transactions, corruption and legacy decoding. Native checks
open the island map, pan/zoom/grid/player-centre, read the opening journal entry,
follow the quest index, return to play and quickload the earned entry.

This is a working UI and persistence foundation. It does not implement all
quests, dialogue trees, inventory/equipment, local maps or island-wide travel.
The existing final-placement gate remains independent and unchanged.

## v0.0.27-rc4 selector regression and rc5 source correction

Maintainer playtesting of the rc4 prototype showed the In-Game Map Prototype title,
a Debug button, a pale active selector button with an unreadable light label,
and no Seyda Neen/Balmora settlement markers. The retained map payload includes
two town landmarks; rc4 rendering hid the landmark loop outside Debug mode. The
rc5 source now draws settlement landmarks in both modes and gives the selected
button a dark text interior and contrasting border.

The rc5 correction compiled in engine-002 and is included in stable v0.0.27;
the private HDF readbacks passed. The repaired Linux native world-UI fixture
also passed in the full 558-test Docker suite. Target confirmation remains pending. The
earlier rc4 HDF was not changed by the failed helper retries. This In-Game view
remains a terrain overview prototype, not the complete original-game world/local
map. Verify both button labels and selected states, retained markers in both
modes, player marker and heading, map scales and interaction. See the tracked
selector regression (MAP-REG-01 in the [bug tracker](BUGS.md)).

Stable v0.0.27 also includes the archived aw_region_loading_delay setting from rc5:
two seconds by default, zero for immediate loading-screen presentation. It
applies to automatic crossings only; startup and explicit travel are immediate.
The delay begins at a safe checkpoint after blocking reads and is not a
performance fix. See the [cell-changing policy](CELL_CHANGING.md).

## v0.0.29 focus cancellation candidate

Losing window focus during map or journal dragging can lose the button-up event.
The candidate now cancels the held drag on focus loss and gain while preserving
the panel, cursor, map view and any selected teleport destination. Normal map
left-drag and teleport right/middle-drag retain their behavior.

The Linux source fixture reproduces four baseline lost-release failures and
passes all eleven candidate checks, including ordinary release, close/reopen,
selection preservation and discarded pending gameplay motion. Native focus and
capture transitions remain unverified. This is distinct from map-tab pointer
delivery and does not establish a fix for that report. See
[MAP-FOCUS-DRAG-29](BUGS.md).

## v0.0.29 lava and weather map study

Survey source-authored lava references and transformed coverage before adding
a debug-world-map lava overlay. Do not confuse the unwanted palette dots with
POIs or lava. Expose missing/unresolved survey coverage. Ash/blight regions and
transition boundaries also require original CELL/REGN/script evidence, not a
guessed distance from Red Mountain. These are planned studies; see
[v0.0.29 work list](history/plans/PLAN-v0.0.29.md#weather-storms-and-lava-study).

v0.0.36: the lava part is done as the v2 map's lava layer
([Map file formats](#map-file-formats-v1-and-v2-lava-pools)): it is built from the source-authored pool
placements, never from palette colours, and the build checks its coverage. Weather regions remain a study.


## v0.0.29 click marker and debug-HUD destination selection

Opening M chooses Debug when the debug HUD is enabled and debug maps are
available; otherwise it chooses In-Game. The tabs remain selectable. The
independent `aw_map_debug_available` setting remains authoritative, and explicit
`dbg tp map` / `dbg map tp` commands continue to work with the HUD hidden.

In the ordinary M map, left click places or moves one cyan diamond marker.
Dragging beyond three virtual pixels pans instead of placing a marker; focus
loss cancels a pending click. The marker uses original world coordinates,
survives map reopening and normal save/load, and never moves the player.
Press C or click CLEAR to remove it. It occupies three bounded existing global
state entries; insufficient capacity refuses the whole update with a message.
(Since v0.0.66 this single marker is replaced by the named markers of
[Your markers](#your-markers-since-v0066): the right button sets them and the old
marker becomes marker 1.)

With the debug HUD enabled and the Debug tab selected, right click selects a
red destination crosshair. A TELEPORT button appears over the bottom-right map
area. Click that button or press Enter to confirm; selecting alone does not
travel. Switching tabs or closing the map cancels the pending destination.
This uses the same destination/placement checks as the explicit command.
The cyan user marker and red teleport selection are independent.

Focused source tests cover coordinate bounds, marker save/load, capacity refusal,
click versus drag, focus cancellation, mode selection and confirmation. Native
acceptance on the matching development build remains pending. With the default
`aw_modal_freeze 1`, these menu screens freeze world simulation and skip the
underlying 3D draw while UI input and soundtrack servicing continue.
