# Toolkit Map: the game's own map, zoomable, with a waypoint editor

_Last updated with AmiWind v0.0.77-dev1 (26 December 2026)._

<!-- contents start -->
## Contents

- [Where the map comes from](#where-the-map-comes-from)
- [Moving around](#moving-around)
- [The Layers box](#the-layers-box)
- [The readout and the tips](#the-readout-and-the-tips)
- [Drawing a path](#drawing-a-path)
- [Saving](#saving)
- [The Map's inbox](#the-maps-inbox)
- [The Issues layer](#the-issues-layer)
- [Runs and stills](#runs-and-stills)
- [Adding a layer](#adding-a-layer)
- [Not yet](#not-yet)

<!-- contents end -->

The [AmiWind Toolkit](AMIWIND_TOOLKIT.md)'s **Map** page shows Vvardenfell and Solstheim made from your own copy of
the game: the land's textures and colours, the water, the heights, the place names, the doors and the buildings,
from the whole island down to a single texture square. Under the pointer it shows where you are in the game's own
coordinates, and its editor draws paths that the game walks with `dbg goto waypoint NAME`. Its tab sits between
3D Inspector and Build Monitor.

## Where the map comes from

The map is made at build time from the game files you own, and is never shipped: the repository holds only the tools,
and no tile, height or name of the game is in it. A game build makes it as its own stage, `game-map`, one of the
first to start (it reads only the game data), into the build's output folder `game-map/`. That stage never fails a
build: a builder without the game files gets "no game data, no map", and a failure is written to
`game-map/game-map-status.json` while the game build goes on. The map is kept in the workspace cache, keyed by the
content of its inputs (the masters, the archives, the loose textures and the tool itself), so the next build with the
same inputs puts the same map in place in about a second; a changed master or texture makes a new one.

Without a build, make it yourself:

```sh
python3 tools/game_map.py make --data-files "Data Files" --out MAP
```

It reads every game master in `Data Files` in load order (or `--masters A.esm,B.esm`), the textures from the
archives and from loose files, and writes `MAP/index.json` with the tiles beside it (`maps/ID/`): a pyramid of 256-pixel
tiles, 1024 pixels a cell at the deepest level (`--cell-px` 256, 512, 1024 or 2048), the heights, the water level of
every cell, the place names and the placed objects. It uses every core it may (`--jobs N` to say otherwise); on four
cores the whole game took about four minutes cold, and a second run with the same inputs is reused in under a second.

Point the Toolkit at the folder (or pick the folder on the page itself):

```sh
python3 tools/toolkit_serve.py --game-map MAP
python3 tools/map_serve.py settings --game-map MAP      # or keep it in the Toolkit's settings
```

At the farthest zoom the page draws the game's own overview, the world map the game shows, at the same coordinates.

## Moving around

Drag to pan; the wheel or `+` and `-` zoom about the pointer; the arrow keys pan. `map.html?at=X,Y&zoom=Z` opens at a
place (Z in screen pixels a game unit), `?layers=issues,grid` switches layers on for that visit, and `?run=RUN` opens
with a run's trail shown.

## The Layers box

One box lists every layer, each with its own switch; the browser remembers your choice (and the page still works when
it cannot). The layers:

- **Height colours** (off): the land coloured by its height, sea level 0, with a legend and a band control (a range,
  "show only this band"); or by its slope, with the game's walk limit (AW_WALKABLE_Z, about 46 degrees) marked.
  Water is drawn apart.
- **Topographic** (off): contour lines every N units, every fifth thicker and labelled, and hill shading.
- **Roads** (off): the ground squares whose texture is a road (the game's own land textures named as roads; pick
  others in the legend).
- **Trees and plants** (off): trees, bushes and grass, off by default so they do not hide the roads.
- **Buildings and rocks** (on): every placed building, wall, bridge, dock and big rock, drawn solid from the far zoom
  on, the lower first, each kind in its own colour (stone grey for houses and Vivec's cantons, sand for bridges, wood
  for docks, purple for doors) and a little lighter the higher it stands; from mid zoom each has its edge. A bridge's
  or a dock's planks (`ex_common_plat_end` and the like) count as a bridge. Hover one to see its record id, its
  kind, its reference number, the heights of its top and bottom and, for steps and stairs, the way they are walked.
  Each is the outline of its model's own geometry seen from above, turned and placed as its record says (a convex
  hull: a courtyard or an arch is filled).
- **Place names** (on): the game's own markers: regions far out, named places from mid zoom, as the game's map draws
  them, never two labels over each other. A click centres on a name. Which places you have discovered in a save is not
  read.
- **Doors** (on): the doors that lead somewhere, named by where they lead, up close.
- **Cell grid** (off): the exterior cells' lines, 8192 units apart, with their grid numbers; hover names the cell and
  its region; labels thin out as you zoom out.
- **Runs** (on): a recorded run's trail (below), and the run it is compared with.
- **Issues** (off): the bug register's entries at their places ([below](#the-issues-layer)).
- **Waypoint library** (on): the library's routes, green verified, blue drawn, red failed at the point where they
  failed.
- **Inbox** (on): what you left for the developers (committed paths, comments, proposed places), waiting or finished.
- **Paths** (on): the paths in the editor.

The legend for lines is the same on the page and in a still: blue drawn by hand, yellow recorded movement, green
verified walkable, red failed or blocked, purple a door, travel or map change, orange too steep.

## The readout and the tips

At the bottom of the Layers box, and in the map's corner when the box is folded, a live readout shows the point under
the pointer: X and Y in the game's global units, the cell's grid numbers with its name and region, the ground's
height and slope, and the position in the engine's own cell frame. While you place or drag a point it shows that
point. Hovering a path's point shows its number, X Y Z, its cell and its comments; hovering a marker shows its name,
id and place.

Every number is the game's: X east, Y north, Z up, in whole game units, 8192 to a cell. A point you place is kept in
those whole units, so what you see is what the file holds and what it loads back as.

## Drawing a path

Pick **Draw**, then click to place a point; a left drag on the map moves it, as in Look. **Freehand pen** (the button,
or `F`) makes a left drag draw a line instead, made into points when let go; Ctrl+drag swaps the two for one stroke.
In every tool a right or middle drag, Space held with a left drag, or W A S D held move the map (WASD also while a
freehand line is being drawn), and the wheel zooms, so you can
move about while a path is open; a line drawn or a point dragged to the map's edge scrolls the map that way. Drag a
point to move it, click on a segment to insert one, Delete or a right-click (without moving) removes one; undo and redo
with Ctrl+Z and Ctrl+Y. A page holds several paths, each named and coloured, with its length.

- **Follow ground** (on by default, a switch per path): a point is placed at X Y and its height is the surface there,
  filled in for you. Where the ground lies under water, the point goes on the water's surface and is a **swim** point:
  its own mark on the map, "swim" in its tip (the water level is that cell's own, from the game data). On a bridge,
  a dock, a platform, a canal's side or a silt strider's port (once the Buildings and rocks layer has been read), the
  point goes on the deck, not on the land or the water under it: its height is the piece's top as the map reads it,
  which can be a little above the deck (posts, rails or a parapet), so the point says **height from the world** in its
  tip until Validate gives it the height the walk stood at in the build's world. Switched off,
  each point keeps a height of its own: a Z field, filled with the ground's height to start with; the file then says
  `FOLLOWGROUND off`, and the path is drawn in its own dashed style. The game walks such a file once its fly legs are
  in; until then the page says so.
- **Title** (optional): what the path is, for example "Seyda Neen to Pelagiad using regular roads". A path saved
  without one is titled from the places at its two ends ("Seyda Neen to Balmora"): the named place it starts or ends
  in, else the nearest one around it, else its region.
- **Notes on points**: up to four lines of up to 120 characters on any point, for example "requires swimming or
  Water Walking to get across here", kept in the file as NOTE lines that the game prints in its console when the
  walk reaches that point.
- **A comment on a point**: free text of up to 1000 characters for whoever reads the path, for example "the reeds
  hide a ledge here, keep left". It is shown when you hover the point and in its panel, saved in the path's JSON as
  the point's `comment`, and written in the `.awpoint` as `# comment:` lines right after the point (a long one goes
  on in `# comment+` lines). The game skips comment lines, so it costs nothing in play. The path's own comment is
  the note of the whole path, in `# note:` lines at the top.
- **Then find**: on the last point, a person or a door to find once there (a record id, or a door picked on the map),
  drawn as an arrow; saved as the file's FIND line.
- **Assisted** and **Validate** (with a build's world): the route check tells where a drawn line can and cannot be
  walked in the built world, and offers a walkable route; it never changes your line silently, and a line across a
  bridge is checked on the bridge, not on the riverbed below it.
- **Elevation profile**: the height along the path, linked both ways with the map; stretches steeper than the walk
  limit are orange.
- **Crossing check**: while you draw, every leg is checked against the placed objects (the Buildings and rocks
  layer's file). A leg that runs into a building, a wall or a rock, or that enters steps or stairs from their side,
  is drawn in the failed colour with an X where it goes in; hovering the X names the object (record id and
  reference), and the path's panel lists every one, for example "leg 3-4 enters the stairs from the side
  ex_hlaalu_steps_04 (ref 32634)". A leg through a wall's gate is listed as "passes the gate ...; gate: opening not
  checked": the gate's outline holds its opening, which the map does not read. A point on a bridge or a dock at the
  height of the ground or the water under it (a path drawn before follow ground took decks) is listed as "goes under
  the deck of", head room or not. It does not count as in the way: a door (walked through), something whose underside
  is above head height there (an arch, a sign), something within a step's height of the leg (a kerb), steps walked
  along the way they climb, entered or left at an end, and a deck walked on (a bridge, a dock, a platform, a canal's
  side, a silt strider's port: a leg that goes on and off it by its ends, or whose points on it are within 128 units
  of its top). The walking surface of a roof or a canton's top is not read yet, so a path drawn up there can be
  flagged when it is right; set those points' own heights. A path saved with crossings is saved all the same, with
  each one as a `# warning:` line in its head, and the page says so.

A path is **saved** when its text is what it was last saved as .awpoint, committed, saved as an example or opened
from the saved folder as. **New path** (in the top bar, beside the draw mode) asks first when the path you are on
has points and is not saved; cancel keeps you on it. Leaving the page with a path that is not saved asks too.

Paths you have drawn and not saved are also kept by this browser: a reload, a closed tab or a crash brings them back
with a line saying so. A path leaves that store once it is saved; one brought back from it is still not saved, so
New path still asks until it is. The store is this browser's alone (another browser or a private window has its own,
or none, and the page then says to save before a reload).

A walk the game recorded (an "aw-route 1" file) can be imported: it is drawn in yellow, simplified to
fewer points, and kept apart from the paths you draw until you export it.

The file format, line by line, is the waypoint file's (`AWPOINT 1`, its title, its points, FOLLOWGROUND and FIND); it
is described with `dbg goto waypoint` in docs/WAYPOINT_PATHS.md.

## Saving

- **Save as .awpoint** writes the path into the Map's local folder, its `saved/` folder (the page names the folder).
  The file is named from the path's title, lower case a to z, 0 to 9 and _, at most 30 characters with its
  `.awpoint` so the Amiga's file system takes it: "Seyda Neen to Balmora" is `seyda_neen_to_balmora.awpoint`. Nothing
  is ever overwritten: saving the same path again writes nothing; a changed path is a new file beside the old one
  (`seyda_neen_to_balmor_2.awpoint`, cut to fit), and its index line says which one it replaces. The list of saved
  paths shows their full titles, newest first. A path with legs that run into a placed object is saved with a
  `# warning:` line for each in its head (the [crossing check](#drawing-a-path)); they are written again at every save,
  never carried over from a file loaded.
- **Download .awpoint** gives the same file to your browser instead.
- **Copy** puts the file's text on the clipboard; **Load** opens a saved path, an `.awpoint` file or the page's own
  JSON again, with its title, comments and FIND.
- **Commit path** leaves the path as it is, with or without a title, and a note in your own words, for the
  developers to finish; it shows on the map as waiting until it is done.
- **Save as an example** asks for the start and the end and writes the route for the waypoint library.

Each folder of waypoint files has its index, `index.txt`, plain text the Amiga reads as is:

```
# awpoint index v1
r001	seyda_neen_to_balmora.awpoint	Seyda Neen to Balmora	Seyda Neen	Balmora		9120 game units (1.1 cells), 14 points, through ...
r002	seyda_neen_to_balmor_2.awpoint	Seyda Neen to Balmora	Seyda Neen	Balmora	r001	...
```

One route a line, its fields separated by a TAB: the id (r001, r002 ... in that folder, never used twice), the file,
the title, the two ends (or empty), the id it replaces (or empty) and the description (the path's note, else its
length and the places it passes). Lines that start with `#` are comments. `python3 tools/waypoint_index.py check
FOLDER` lists anything that does not fit (a file without a line, a line without its file, an id twice, a name over
30 characters).

### The route checks list: verified or not

Beside the index, `checks.txt` lists every saved route with what is known about it. It is written by
`tools/route_checks.py` after every save and commit (and by `python3 tools/route_checks.py FOLDER --map MAPDIR`),
never by hand, one TAB-separated line a route:

| Column | What it says |
|---|---|
| id, file | the route's index line |
| verified | **VERIFIED** only when the newest walk of the route in the game reached its end; otherwise **NOT VERIFIED** |
| in game | that walk: passed or failed, on which build, which run, when; or "not walked" |
| map check | the crossing check's count of things to look at, and the legs with heights under a deck; it never verifies a route |
| walkable pieces | the bridges, docks, platforms, canal sides, strider ports and stairs it goes over or along |
| to look at | each crossing: "leg 125 terrain_rock_ma_550 (ref 192346)"; a wall gate with "(gate: opening not checked)" |
| steep legs (points) | leg:degrees over 30 degrees between the points' own heights; `*` over the engine's 46.4 degree walk limit, "(stairs)" a climb on steps |
| ends | the route's FIND line, or "no door (no FIND line)" |
| replaced by | the id of the line that replaces it (its checked version) |

The walks come from `walks.txt` in the same folder, written by the playtest that walks the routes, one line a walk,
the newest last: the id, `passed` or `failed`, the build, the run, the time (UTC), separated by a TAB. A line that
does not fit is named in a `# problem:` line of `checks.txt`. The page's list of saved paths shows each route's
VERIFIED or NOT VERIFIED, and under the list the chosen route's map check, what there is to look at, its steep legs
and its end.

## The Map's inbox

Everything the page writes goes into one folder, the **inbox**, never into a checkout of the repository (a folder
inside one is refused). Set it, and an events file that gets one line for every file the page writes, with:

```sh
python3 tools/map_serve.py settings --inbox DIR --notify FILE
```

(`--game-map`, `--library` and `--runs` the same way; "none" forgets a setting; a running Toolkit reads them within
seconds; `python3 tools/toolkit_serve.py --map-inbox DIR --map-notify FILE` sets them for one run.) Its folders:

| Folder | Files | What |
|---|---|---|
| `saved/` | `NAME.awpoint`, `index.txt` | Save as .awpoint (above) |
| `examples/` | `FROM-to-TO.awpoint` | Save as an example: a route between two named places, its head naming them, who drew it and when |
| `paths/` | `path-YYYYMMDD-HHMMSS.awpoint` | Commit path: the path as drawn, the note word for word in `# note:` lines, its head saying `# state: unfinished` |
| `comments/` | `comment-YYYYMMDD-HHMMSS.json` | a comment on a spot or a marker, with its place (`aw-map-comment-1`) |
| `places/` | `ENTRY-YYYYMMDD-HHMMSS.json` | Mark spot for an entry (`aw-map-place-1`, [below](#the-issues-layer)) |

An item is finished when `ITEM.done.json` (`aw-map-inbox-done-1`, what became of it) lies beside it; until then the
map shows it as waiting. The events file gets one JSON line a file, `{"t", "at", "source": "toolkit-map", "kind":
"EVENT", "text": "map inbox: WHAT PATH - TITLE OR NOTE"}`; a file that cannot be written never stops a save.

Every write is taken only as JSON from a page of the Toolkit server itself, from a browser that may write (this
machine, or one the Dev Tracker's access lets write), with the token the page gets from the server.

## The Issues layer

Switched on, the bug register's entries are drawn at their places, read from the register itself and made again when
it changes: exterior entries as markers by their status, interior ones counted on their door, sightings as dots. A
click opens the entry in the Dev Tracker; the Dev Tracker's Location row has **Show on Map**. Entries with no recorded
place are listed and counted in the legend, never guessed onto the map. **Mark spot for an entry** proposes a place
for one of them (`places/`); a developer applies it with the register's own command:

```sh
python3 tools/map_issues.py apply PROPOSAL.json --dry-run    # says the command: bug_register.py set ID --coordinates {...}
python3 tools/map_issues.py apply PROPOSAL.json              # its coordinates' source is "map"
```

**Copy place** puts the place rows of the point under the pointer on the clipboard, in the register's form.

## Runs and stills

A run folder holding a `trail.json` (`aw-run-trail-1`) is drawn over the path it walked, compared with the last
passing run of the same route (the runs folder: `map_serve.py settings --runs DIR`; one run: `map.html?run=RUN`). A picture of a path, a recorded walk or a trail
on the map, for a report:

```sh
python3 tools/game_map.py still --map MAP --awpoint FILE --trail TRAIL --out still.png
python3 tools/game_map.py still --map MAP --awpoint FILE --objects --around X Y RADIUS --out still.png
python3 tools/game_map.py crossings --map MAP FILE.awpoint ...      # the crossing check; exit 1 when any
```

`--objects` draws the placed objects as the page does, the stairs with the way they are walked, and the legs that
run into one in the failed colour with their object named; `--around X Y RADIUS` frames a place instead of the path.

## Adding a layer

A layer is one module, `amiwind-toolkit/map-layer-NAME.js`, named in the list `amiwind-toolkit/map-layers.js`; the
page loads the modules in that order and makes one switch for each. A module registers itself:

```js
AwMapCore.registerLayer({id: 'name', label: 'The switch', on: false, order: 50,
  title: 'what it shows', draw(view) { /* view.ctx, view.sx(x), view.sy(y), view.box(), view.hit({...}) */ },
  load(view) { /* optional: fetch its data the first time it is switched on */ }});
```

`id` is 1 to 32 of a to z, 0 to 9 and -; `order` places it in the drawing order (the page's own layers use 10 to 90).
A layer draws only while its switch is on, a layer that fails is named while the others still draw, and its data is
a file of its own. Give it a test that it draws nothing while off (tests/test_toolkit_map.js does so for every module
in the list). The cell grid (`map-layer-grid.js`) is the example.

## Not yet

- **Try in a playtest**: a button on a path that starts it in an automated playtest and brings its trail back onto
  the map.
- Layers for silt striders, boats, guild guides and the other travel, and for AmiWind's own places (the debug
  console's place list), with paths that start and end at them as nodes.
- Points with a height of their own for flying and diving.
