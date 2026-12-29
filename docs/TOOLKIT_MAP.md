# Toolkit Map: the game's own map, zoomable, with a waypoint editor

_Last updated with AmiWind v0.0.77-dev6 (28 December 2026)._

<!-- contents start -->
## Contents

- [Where the map comes from](#where-the-map-comes-from)
- [Moving around](#moving-around)
- [The Layers box](#the-layers-box)
  - [The kinds of placed objects](#the-kinds-of-placed-objects)
- [The readout and the tips](#the-readout-and-the-tips)
- [Drawing a path](#drawing-a-path)
- [Saving](#saving)
  - [The route checks list: verified or not](#the-route-checks-list-verified-or-not)
  - [The validation overlay](#the-validation-overlay)
- [The Map's inbox](#the-maps-inbox)
  - [Retiring a path](#retiring-a-path)
- [Public routes](#public-routes)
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
every cell, the place names and the placed objects with their titles. For the pieces that are walked on (the decks,
the steps and stairs and the Vivec cantons) it also reads the walking surface from each model: every place on it a
walker can stand on, with head room over it, on the world's 32-unit squares, up to four levels a square (a pier's
planks under its roof), and for steps and stairs the land under them. The walking surface is read from the model's
collision, the shape the game's walker stands on (its collision node, or its drawn faces when it has none), not from
the faces drawn over it; a map made before this (tool version 7 and older) read it from the drawn faces, and one
made by version 2 or older has none, so a point on a deck there is unmeasured. Its summary counts the pieces walked
on with their walking surface and those without one (unmeasured). The lava pools are read from the placed
objects whose script hurts a standing actor, each by its lava faces and the land around it, and the land textures
whose name says lava are marked as lava rock. The switches are read from the activators the player works whose script
moves, turns, enables, disables, locks, unlocks or activates another object (the census of
[World mechanisms](WORLD_MECHANISMS.md)): the Ghostgate's gate switches, levers, cranks and valves, each placed one
kept however small, with what its script acts on. It writes the place index too: every named place in the game's own
spelling, the regions, the places outside and every interior with its kind and its door from outside, which the
save form's place names are looked up in. It uses every core it may (`--jobs N` to say
otherwise); on four cores the whole game took about four minutes cold, and a second run with the same inputs is
reused in under a second.

Point the Toolkit at the folder (or pick the folder on the page itself):

```sh
python3 tools/toolkit_serve.py --game-map MAP
python3 tools/map_serve.py settings --game-map MAP      # or keep it in the Toolkit's settings
```

When another map is put in the served folder's place while the page is open (a newer build's map), the page notices
within half a minute, or at once when a land tile fails to load, and opens the new map in place: the view and the
open paths stay, a line names both maps, and nothing read from the old map (tiles, heights, objects, names) is drawn
beside the new one's. Should the new one fail to open, the line says to reload the page.

At the farthest zoom the page draws the game's own overview, the world map the game shows, at the same coordinates.

## Moving around

Drag to pan; the wheel or `+` and `-` zoom about the pointer; the arrow keys pan. `map.html?at=X,Y&zoom=Z` opens at a
place (Z in screen pixels a game unit), `?layers=issues,grid` switches layers on for that visit, and `?run=RUN` opens
with a run's trail shown.

The panel icon at the right of the toolbar hides or shows Layers and Paths together. The map keeps its centre
and zoom, and the open path stays editable. With the panel hidden the coordinates appear on the map. Press
Enter or Space with the button focused to toggle it. The browser remembers the setting when storage is available.

## The Layers box

One box lists every layer, each with its own switch; the browser remembers your choice (and the page still works when
it cannot). The layers:

- **Height colours** (off): the land coloured by its height, sea level 0, with a legend and a band control (a range,
  "show only this band"); or by its slope, with the game's walk limit (AW_WALKABLE_Z, about 46 degrees) marked.
  Water is drawn apart.
- **Topographic** (off): contour lines every N units, every fifth thicker and labelled, and hill shading.
- **Roads** (off): the ground squares whose texture is a road (the game's own land textures named as roads; pick
  others in the legend).
- **Lava rock ground** (on): the ground squares whose land texture is lava rock (a texture whose name says lava: the
  cooled rock of Molag Amur and the Red Mountain), hatched in light red lines so the height colours, the routes and
  the labels read through. The game never hurts anyone there; only a lava pool does.
- **Lava pools** (on): the lava pools in a clear red, solid, with a light edge from mid zoom. A lava pool is a placed
  object whose script hurts an actor standing in it (the in_lava pools); it is drawn by the plan of its lava
  surface, and only where the land lies below that surface: where the land rises over a pool's tile, the place is
  ground and is left as it is. Hover a pool to see its damage a second, its surface's height, and whether the
  place under the pointer is lava or land over it. A pool is not drawn among the buildings.
- **Trees and plants** (off): trees, bushes, grass, kelp, mushrooms, logs and stumps, off by default so they do not
  hide the roads. Only the plants are here: what a placed object is comes from its record and its model's name (see
  [the kinds](#the-kinds-of-placed-objects) below), not from the folder its model is kept in.
- **Buildings and rocks** (on): every placed building, wall, bridge, dock, rock, ground piece and the rest. Ice
  sheets show in pale blue, ice chunks in a stronger blue, swamp scum in olive and mist in grey. These and other
  ground pieces have a faint tint without tile edges, so you can see the map under them. Hover a piece to read its
  type, record id, reference and heights. Ground pieces never block a route. Buildings, walls, bridges, docks and rocks
  appear above the tint from far zoom, the lower ones first. Stone grey marks houses and Vivec's cantons, sand marks
  bridges, wood marks docks, rock grey marks rocks, purple marks doors and light blue marks switches. Taller objects
  are lighter and gain outlines from mid zoom. A rock is drawn by its part
  above the land (a big rock is mostly buried, and its buried part is ground); a rock that does not show above the
  land is left out. A rock standing in the water (a sea stack, a reef) is drawn by its part at the water line, the
  squares where a swimmer at the surface or a walker in the shallows meets it, however small (a tip just breaking the
  surface is kept); a rock wholly under that depth is left out of this layer. Its hover says it stands in the water and
  at which water height. Where an object's collision in the game is not its drawn shape (its model has a collision shape
  of its own), the collision's outline is dotted around it. A bridge's
  or a dock's planks (`ex_common_plat_end` and the like) count as a bridge. Hover one to see its title on top: its
  game name (a door, with where it leads; a container, an activator), else, for a building or a rock with no name of
  its own, the interior a door on it or within 64 units of it leads into (the one most of its doors lead into, the
  others counted: "Molag Mar, Waistworks (and 4 other interiors)"), else its record id as words with its kind; no
  name is made up. Below the title: its record id, kind and reference number, the heights of its top and bottom,
  where it is walked on under the pointer (its walking surface) and, for steps and stairs, the way they are walked;
  and a line when it is not in the way: "no collision in the game" (walked through) or "ground" (walked over).
  Each is the outline of its model's own geometry seen from above, turned and placed as its record says (a convex
  hull: a courtyard or an arch is filled).
- **Rocks under the water** (on): each rock standing in the water as it reaches down to the land under the water, a
  faint fill with a dashed edge under the solid rocks: the base a swimmer at the surface passes over. It is drawn
  only: never in the way of a route, never picked by the pointer. The map keeps it in its own file (`seabed.json`).
- **Place names** (on): the game's own markers: regions far out, named places from mid zoom, as the game's map draws
  them, never two labels over each other. A click centres on a name. Which places you have discovered in a save is not
  read.
- **Doors** (on): the doors that lead somewhere, named by where they lead, up close.
- **Switches** (on): from mid zoom, a light blue diamond on every placed switch: an activator the player works whose
  script moves, turns, enables, disables, locks, unlocks or activates another object, such as the switch pylons on
  each side of each Ghostgate gate that open and close its portcullis, the Dwarven cranks outside Arkngthand and
  Dagoth Ur, and the six stones of the Skaal on Solstheim. Hover one for its game name, record id,
  reference number, its script and what it does to which object ("moves ex_gg_portcullis_01 (ref 248226)": the
  nearest placed one of that record within a cell, else "none placed near it"), with its place. A switch is never
  counted as in the way of a route: it is worked, not walked into. The map's `places.json` lists them under
  `switches` with the same fields, so the route tools can name one by its reference.
- **Cell grid** (off): the exterior cells' lines, 8192 units apart, with their grid numbers; hover names the cell and
  its region; labels thin out as you zoom out.
- **Runs** (on): a recorded run's trail (below), and the run it is compared with.
- **Issues** (off): the bug register's entries at their places ([below](#the-issues-layer)).
- **Waypoint library** (on): the library's routes, green verified, blue drawn, red failed at the point where they
  failed.
- **Validation** (on): the validation overlay of the route network ([below](#the-validation-overlay)), drawn over the
  saved routes without changing their own colours.
- **Inbox** (on): what you left for the developers (committed paths, comments, proposed places), waiting or finished.
- **Paths** (on): the paths in the editor. A saved route whose newest walk in the game failed shows the part the walk
  covered in a lighter green (its waypoints up to the one it did not reach, then on to the place it stopped), red
  dashes over its own colour for the rest (its colour line is kept as it is), and the waypoint the walk did not reach
  ringed in red. A walk that failed at its first waypoint has no green part; a walk of an earlier version of the file
  is not split.
- **Walk results** (on): each saved route's newest walk in the game at the place it stopped or ended: a red X where a
  failed walk stopped, a green check where a passed one ended, an amber ring where one was walked with help (not a
  pass). Hover one for the waypoint it failed at out of the route's waypoints, why, the place, the run and its date;
  a click opens the route. A walk of an earlier version of the route's file is drawn dimmed. A route not walked yet
  has no mark. A route its checked copy replaced shows its walk only while it is open.

### The kinds of placed objects

What a placed object is comes from its record id and its model's file name together, read by an ordered table of
patterns (`KIND_RULES` in `tools/game_map.py`, also listed in the map's `index.json` as `kind_rules`); the first that
matches decides, and an object none of them names is of the kind other, never a plant. The folder a model is kept in
decides nothing: the game keeps its rocks, Solstheim's ice and snow, cairns, signposts, banners and furniture in the
same folder as its plants.

| kind | what the table names |
| --- | --- |
| door | a door record |
| flora (Trees and plants) | the game's `flora_` records and models (trees, bushes, grass, kelp, ferns, reeds, mushrooms, logs, stumps); and, one by one, the plants without that name: the pearl kollop shells, the trama roots and shrubs, the hollow stump, the cave plants placed outside, the Bloodmoon tree activators, the fallen logs (`furn_log_`) |
| ground | flat on the land or the water, walked over: Solstheim's ice sheets and floating ice, the Bitter Coast's pond scum, rugs, a mist plane, the barnacle patches on the coasts' stones (`ex_barnacles_*`, at most 18 units high) |
| other | banners and flags (an Ashlander camp's `ex_` banner, Vivec's `ex_v_ban_` banners and a tavern's banner on a wall too), the towns' `ex_` road markers, ropes, the benches, tables, stools and chairs set outside (a fort's `ex_` bench and table too); the effects and the markers (steam, smoke, the Ghostfence's particles, waterfalls and their mist, the blight cloud, the sound and editor markers), most of which have nothing drawn in the game, or no collision, and leave the map or the way |
| bridge | a bridge's or a dock's planks (`ex_common_plat_end` and the like), and bridges, a natural stone arch among them |
| dock | docks and piers |
| wall | walls, railings and fences |
| rock | rocks (`terrain_rock_*`, `terrain_ashland_rock_*`, `terrain_rock_ma_*`, the coastal rocks), boulders, cairns, the rock spires of Azura's Coast and Sheogorad (`ex_t_menhir_*`), rubble, icebergs, Molag Amur's terrain pieces and lava vents, Solstheim's ice and snow mounds and drifts, the volcano's summit, the rims of the lava craters |
| building | the other exterior pieces: `ex_` and `bm_ex_` (houses, towers, ruins, tents, the Telvanni roots, a cave mouth) |
| other | everything no row names: signposts, path spears, lamp posts, crates and urns, bones, wind chimes |

The rows are read in that order. A lava pool and a switch are found before the table, by their scripts (above). The
game's hidden markers (a DivineMarker, a TempleMarker) have no model in the game and are left off the map.

Whether an object stops the player is the game's own collision rule for its model, the one the build uses
(`tools/collision_source.py`): the triangles under the model's root collision node when it has one, else its drawn
triangles; nothing for a model marked to have no collision, or with an empty collision node. The map keeps each
object's answer: an object with no collision is never in the way, and one whose collision shape reaches other than
its drawn shape is checked by that shape. A rock is drawn and checked by the part of its collision more than a step
above the land under it.

A rock standing in the water (the land under it lower than the water there, or no land at all) is drawn and checked by
its part at the water line instead. The game swims the player while the middle of his body is in the water, and a
swimmer has no gravity. The map takes a swimmer at the surface to float with half his height (66.5 units) under it.
That is an estimate of the surface from those rules, not a measured depth of the player in the game. In water
shallower than that he stands on the land under it. The map reads the rock's collision triangles on a grid of 16-unit
squares. It keeps a square where a face of the rock passes through it anywhere between a step over that lowest point
and the top of the swimmer's or walker's body (133 units), or where the square lies inside the rock between those
heights. On dry land around it, as for a rock on the land, a square counts from a step over the land up. Because each
face is cut to each square, a rock thinner than a square is never lost between the squares, and a face lying exactly
on a line of the grid holds the squares on both sides of it, at the rock's outer edges too: the grid reaches one
square past a face on its lowest or highest line. Each square uses the water height of its own exterior cell (the sea's
level, 0, where the cell names none), so a rock across two cells of different water is read for each. A gap between
two parts of a rock, or an inlet, stays a gap. The squares are kept in the rock's row in runs, each run with its
cell's water. The rock's outline is their convex outline, and the crossing check tests the squares themselves. The
rest of the rock, down to the seabed, goes to the Rocks under the water layer only. A rock with no square in the way
is counted, not drawn among the solid objects. A rock standing in the water whose triangles are too many to read is
kept as before (its part above the land under it), and counted.

The legend for lines is the same on the page and in a still: blue drawn by hand, yellow recorded movement, green
verified walkable, red failed or blocked, purple a door, travel or map change, orange too steep. The page's legend
also has a line for the lava pools (solid red) and the lava rock ground (red hatch), and a still made with
`--objects` draws the pools' visible part in the same red, with its legend line.

## The readout and the tips

At the bottom of the Layers box, and in the map's corner when the box is folded, a live readout shows the point under
the pointer: X and Y in the game's global units, the cell's grid numbers with its name and region, the ground's
height and slope, and the position in the engine's own cell frame. While you place or drag a point it shows that
point. Hovering a path's point shows its number, X Y Z, its cell and its comments; hovering a marker shows its name,
id and place.

Every number is the game's: X east, Y north, Z up, in whole game units, 8192 to a cell. A point you place is kept in
those whole units, so what you see is what the file holds and what it loads back as.

## Drawing a path

The first five icons choose Look, Draw, Assisted, Comment or Mark. The last two show place names beside markers
or only on hover. Point at an icon or press Tab to read its action below the row. Click or press Enter or Space
to select it. The gold underline shows the active choice in each group. Changing the tool changes only what a click
on the map does: the open paths, their edits and whether they are saved stay as they were.

Pick **Draw**, then click to place a point; a left drag on the map moves it, as in Look. **Freehand pen** (the button,
or `F`) makes a left drag draw a line instead, made into points when let go; Ctrl+drag swaps the two for one stroke.
In every tool a right or middle drag, Space held with a left drag, or W A S D held move the map (WASD also while a
freehand line is being drawn), and the wheel zooms, so you can
move about while a path is open; a line drawn or a point dragged to the map's edge scrolls the map that way. Drag a
point to move it, click on a segment to insert one, Delete or a right-click (without moving) removes one; undo and redo
with Ctrl+Z and Ctrl+Y. A page holds several paths, each named and coloured, with its length.

A click goes on from the selected path's last point, wherever that is. When that point is off the screen and farther
from the click than twice the screen's width (and at least a cell), the page asks first: **Join it** draws the leg
as it is; **New path here** starts a new path at the click and leaves the other as it was; on a path of one point
not saved yet, **Start it here** moves that point to the click, as if it had been the first click; **Cancel** (or
Escape) adds nothing. That is the case of a path kept from before, one a reload brought back (the page says which
path is selected and where its last point is), or a stray click far away: without the question, the next click in
another town joined them with one straight leg. A press whose release never reaches the page (the window left in the
middle of it, or the browser took it over) ends there: no line follows the pointer from where it began.

A path whose first or last point lies far off the rest is said in its panel and when it is saved: its end leg is
four cells (32768 units) or longer and more than ten times the longest leg between the two ends (the other leg, on
three points). For example "stray end? point 1 (20404 67723) is 90579 units from point 2; the legs between: 1330 at
most", a route round Balmora that started on Red Mountain. It is saved all the same, with that `# warning:` line in
its head, and the route checks list it first under "to look at"; right-click the point to take it out.

- **Follow ground** (on by default, a switch per path): a point is placed at X Y and its height is the surface there,
  filled in for you. Where the ground lies under water, the point goes on the water's surface and is a **swim** point:
  its own mark on the map, "swim" in its tip (the water level is that cell's own, from the game data). On a bridge,
  a dock, a platform, a canal's side, a silt strider's port or a Vivec canton's platforms and walkways (in Vivec and
  Molag Mar; once the Buildings and rocks layer has been read), the point goes on the deck, not on the land or the
  water under it: its height is the deck's walking surface there, read from its model (the planks, not its posts or
  rails); where the surface has more than one level (a pier's planks under its roof, a canton's walkway under the one
  above it), the one nearest the point before, or the point's own while you drag it, never simply the highest. Steps
  and stairs take the height of their tread under the point. A piece whose walking surface the map has not read gives
  no height at all: the point is **unmeasured**. Its tip says so ("its walking surface not read on this map"), and it
  takes the land's height, never the piece's top (a post, a rail or a port's mast stands far above the deck: the
  Balmora silt strider port's top is 1095, its platform 1085 and its stair lower). Its line and any mark it already
  has are left as they are, and the save lists it as a warning. A map made before tools/game_map.py version 8 has
  not read them; the map's own line in the page says so, and the route tools refuse such a map (make it again).
  The point says **height
  from the world** in its tip until Validate gives it the height the walk stood at in the build's world. A point on a
  deck is saved with a `# deck:` line after it naming the deck (its kind, reference and record id) and the height of
  its walking surface under the point, for example `# deck: building ref 41510 ex_hlaalu_striderport_01 z 1085`; the
  game skips the line. The point's own line always stays as it was drawn. A point saved before the map knew a deck,
  at the height of the land or the water under it, keeps that height in its line and gets the deck's in its
  `# deck:` line once the Buildings and rocks layer is read: the level nearest the point before it, and for the
  path's first point the deck's main level (where a silt strider's port is stood on, its top). Its tip and the
  points list say "walked at Z ..."; the crossing check, the height profile, the route checks, the start check and
  the setup step of a walk all take that height. The save marks the points the same way when the page had not read
  the layer, and says how many it marked. Switching follow ground off and on again gives the path back as it was.
  Switched off,
  each point keeps a height of its own: a Z field, filled with the ground's height to start with; the file then says
  `FOLLOWGROUND off`, and the path is drawn in its own dashed style. The game walks such a file once its fly legs are
  in; until then the page says so.
- **Title** (optional): what the path is, for example "Seyda Neen to Pelagiad using regular roads". A path saved
  without one is titled from the places at its two ends ("Seyda Neen to Balmora"): the named place it starts or ends
  in, else the nearest one around it, else its region.
- **From** and **To** (optional): the places the path starts and ends at, as the game names them. Left empty, they
  are worked out from its first and last points as above (the field shows which in grey); typed, they are what its
  index line and an untitled path's title use.
- **Place names, as the game spells them**: as you type in the title, From, To, a point's notes or the path's note,
  the places that match what you are typing are listed under the field, each with its kind and where it is (its
  region and cell, or the interior it is reached through). Pick one with a click, or with the arrow keys and Enter, to
  put the game's own spelling in; nothing is ever put in by itself. The list finds a name in any capitals, with
  underscores or hyphens for blanks ("Tel_Vos" or "tel vos" for Tel Vos, "Aldruhn" for Ald-ruhn), from its first
  letters or a word of it ("grave" for Uvirith's Grave), and near spellings of one or two letters ("Molag Maar" for
  Molag Mar, "Erabenimsum" for Erabenimsun Camp, a doubled capital). Under the fields, each name in the title, From
  or To that is not the game's spelling, or names no place, is said with the game's one and a **use it** button: for
  example "title: "Uvirith's grave" is Uvirith's Grave in the game", "to: "Molag Maar" names no place; the nearest:
  Molag Mar". A save is never refused for it: the file keeps what you typed, with a `# place:` line in its head for
  each such name, and the page says how many there are to look at. The places are the map's place index: every
  region, every named place outside, and every interior (taverns, houses, tombs, caves, ruins, shrines, forts and the
  rest), each at its door from outside, or at the door of the place it is reached through; on a map made before the
  index, the place markers and the doors' names stand in. Beside them the check knows each region by its own name
  (West Gash for West Gash Region, Brodir Grove for Solstheim, Brodir Grove Region), the islands Vvardenfell and
  Solstheim, and the named landmarks the player works but never enters: an activator whose name no other one
  carries, such as the Wind Stone and the other standing stones of Solstheim. A name qualified after a comma or in
  brackets ("Wind Stone, Solstheim", "Wind Stone (Solstheim)") is read part by part. A place followed by a note of
  your own in brackets that names no place ("Vemynal (towards)") is that place, the note kept as you wrote it; a
  misspelt place before the note is still said ("Vemynl (towards)"). The title's first word has its capital from the
  start of the sentence, so it is warned only as a near spelling of a whole name, never of a name's beginning
  ("Another" is no place, "Vvardenfall" is Vvardenfell misspelt).
- **The place you picked is kept**: a place picked from the list for From, To, the title or the path's note is that
  very place, kept with the path while the field still holds its name: its name, kind, region, cell, global X Y,
  whether it is an interior and the place it is reached through. Of two places of one name, the one you picked stays;
  edit the text away from the name and the pick goes. A picked place is never said under the fields. It is saved in
  the path's JSON as the optional list `places` and in the `.awpoint` as one comment row for each, after the head:
  `# to place: Vemynal; cell 2 8; at 20480 69632; kind place; region Red Mountain Region` (`# from place:`,
  `# title place:`, `# note place:`); the game and every reader of the format skip comment rows, and a file without
  them reads exactly as before. Opening a saved path reads them back. The route walk list names a route's ends with
  the places picked for them.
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
  bridge is checked on the bridge, not on the riverbed below it. The **Walker** box beside Plan picks the planner's
  walker ([Planned walks: walker v1 and v2](WAYPOINT_PATHS.md#planned-walks-walker-v1-and-v2)): v2, the default,
  keeps room round the player; v1 is the planner as it was before, kept for comparing; "v2 and v1" plans with each,
  one check after the other. The Planned layer draws each walker's way in its own colour (v2 pink dashes, v1 light
  blue dots), and the line under the buttons gives each one's length, its least room round the player and the
  stretches it found no way for, all measured the same way whichever walker planned. Take the plan uses walker v2's
  way when both were planned.
- **Elevation profile**: the height along the path, linked both ways with the map; stretches steeper than the walk
  limit are orange.
- **Crossing check**: while you draw, every leg is checked against the placed objects (the Buildings and rocks
  layer's file). What it finds is something to look at, never a refusal: the objects are read by their outlines, so
  it is a hint, and Validate walks the path in the build's world. A leg that runs into a building, a wall or a rock,
  or that enters steps or stairs from their side, is drawn in amber (the "to look at" colour in the legend, not the
  failed colour) with a cross where it goes in; hovering the cross names the object (record id and reference), and
  the path's panel lists every one under "to look at", for example "leg 3-4 enters the stairs from the side
  ex_hlaalu_steps_04 (ref 32634)". A leg through a wall's gate is listed as "passes the gate ...; gate: opening not
  checked": the gate's outline holds its opening, which the map does not read. A point on a bridge or a dock at the
  height of the ground or the water under it (a path drawn before follow ground took decks) is listed as "goes under
  the deck of", head room or not. Each object is checked by its collision in the game
  ([the kinds](#the-kinds-of-placed-objects)): a rock by its part above the land, a rock standing in the water by its
  squares at the water line (the length of the leg inside them added up, a gap between them a gap; a part of a leg
  swum at the water's surface of its own cell meets those squares whatever the rock's height, and its base on the
  seabed never; each place of a leg is judged by its own height, the height running straight between the leg's
  points, so a leg climbing out of the water counts the part of it still at the surface, the same however it is split
  into shorter legs; a leg counts from 16 units inside the squares on, so one 16-unit square crossed squarely is in
  the way, while a leg that only clips a corner of one is not), an object with a
  collision shape of its own by that shape. It does not count as in the way: a door (walked through), a switch (worked, not
  walked into), a ground piece (walked over), an object with no collision in the game (walked through), something
  whose underside is above head height there (an arch, a sign), something within a step's height of the leg (a
  kerb), and:
  - a deck walked on (a bridge, a dock, a platform, a canal's side, a silt strider's port, the Vivec-style bridge and
    walkway pieces `ex_vivec_b_*` and `ex_vivec_bt_*` as in Vivec and Molag Mar): a leg that goes on and off it by its
    ends, or whose points on it are within 64 units of a level of its walking surface there, or above them all. A
    point lower than its highest level by more, and near none, lies under the deck: between a pier's planks and its
    roof as much as in the water. On a map made before the walking surfaces were read, a point within 176 units of
    the deck's top counts as on it (the height its posts and rails stand above its planks, up to 160 on the Dwemer
    bridges and 132 on the dock platforms `ex_common_plat_*`).
  - steps and stairs walked along the way they climb, entered or left at an end, where their model gives that way.
    Where it does not (a broad flight with a parapet along each side, one that turns, as Ald'ruhn's Redoran steps),
    their walking surface decides: the leg steps on from the land within 64 units of the tread there (the land under
    the stairs is read with them), no tread rises or falls more than 68 units between two places 16 units apart, and
    it steps off onto the land the same way. A leg across them meets their parapet, far over the land or a rise no
    step makes, and is listed as entering the stairs from the side.
  - a Vivec canton's platforms and walkways (`ex_vivec_c_*`, in Vivec and in Molag Mar): a leg keeps to a level within
    68 units of where the walker is, or of the leg's own height there (a path drawn over a bridge that carries the
    walker onto the platform); where the canton's only levels are lower (its base under the water, a platform below
    a bridge's end), nothing of it is under foot. A level higher with none at either height is its wall or a
    platform's side: "runs into". The surface holds the tops of things only, so a leg that swims under a platform is
    listed too.

  A leg into a lava pool is listed too, as "leg 5-6 crosses lava: in_lava_1024 (ref 8123)": a place of it in the
  pool's visible part (where the land lies below the lava) at most a step over the lava's surface, so the walker's
  feet are in it. A leg over a pool's buried part, or on a bridge over it, is not. A leg over the land's lava rock is
  said below the list as information ("on lava rock ground (a land texture; it does not hurt): legs 3-4"), never
  as a thing to look at or a warning.

  Other roofs are not read as walked on, so a path drawn over a house's roof can be flagged when it is right; set
  those points' own heights. A path saved with crossings is saved all the same, with each one as a `# warning:` line
  in its head, and the page says how many there are to look at.

  The page sorts the placed objects into squares of 2048 units once for each map, and each leg tests only the
  objects in the squares its own box covers, so moving a point stays quick however many objects the map holds. The
  answer is the one of testing every object: the same objects in the same order (an object wider than 64 squares,
  or a leg across more than 4096 of them, is tested the old way).

A path is **saved** when its text is what it was last saved as .awpoint, committed, saved as an example or opened
from the saved folder as, and its From and To as typed are the ones the saved folder's index holds for it (the file
leaves them out; the save sends them beside it, and the page compares them with what the save's answer says it
holds). A commit or an example carries no From or To of the path, so after one a path with a From or To that no save
holds stays not saved. A From, To, title, note or point comment changed alone makes a path not saved too, and is kept
by this browser for a reload as a point is. **New path** (in the top bar, beside the draw mode) asks first when the
path you are on has points and is not saved; cancel keeps you on it. Leaving the page with a path that is not saved
asks too.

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
  is ever overwritten: saving the same path with the same From and To again writes nothing, and the page says it is
  already saved, with its id and file ("already saved as r021 (saved/molag_mar_to_suran.awpoint)"); a changed path,
  or one whose From or To alone changed, is a new file beside the old one (`seyda_neen_to_balmor_2.awpoint`, cut to
  fit), and its index line says which one it replaces. A saved path opened again keeps the From and To its index line
  holds (those that are not simply the places at its two ends). The list of saved
  paths shows their full titles, newest first. A path with legs that run into a placed object is saved with a
  `# warning:` line for each in its head (the [crossing check](#drawing-a-path)), and the page counts them as crossings
  to look at, in amber; the failed colour is only for a save that was refused. A title, From or To with a place name
  that is not the game's spelling is saved with a `# place:` line for each (see the place names above). The lines are
  written again at every save, never carried over from a file loaded.
- **Download .awpoint** gives the same file to your browser instead.
- **Copy** puts the file's text on the clipboard; **Load** opens a saved path, an `.awpoint` file or the page's own
  JSON again, with its title, comments and FIND.
- **Commit path** leaves the path as it is, with or without a title, and a note in your own words, for the
  developers to finish; it shows on the map as waiting until it is done.
- **Save as an example** asks for the start and the end and writes the route for the waypoint library. A loop, out
  from a place and back to it (the start and the end the same place), is saved like any other: it is named
  `around-PLACE.awpoint`, titled "Around PLACE" when it has no title of its own, and its head carries one line
  `# warning: the start and the end are the same place`. The page says it in the look-at colour under the fields and
  in the confirmation; it is never refused, since every drawn route is road for the walker.

Each of these, and the button that does all three in turn, sends the path as it was when you pressed OK, with the
choices ticked then. You can go on drawing while it waits for the server: a point added to the same path, another
path drawn or picked, or the dialog opened again does not change what is sent. What the server adds on the way (a
title, the deck under a point, the switch of a gate) goes onto the path on the page only if it has not changed since;
a path changed meanwhile (a point, or its From or To alone) stays marked as not saved, kept by the browser for a
reload, and the page warns before you leave it.

Each dialog that sends something (Commit path, Save as an example, Submit all, Mark spot for an entry and a comment on
a spot or a marker) acts on its own OK button only (a click on it, or Enter in a one-line field): Cancel or Escape
sends nothing, also when the dialog was confirmed earlier for another path or spot.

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
| verified | **VERIFIED** only when the newest walk of the route in the game reached its end with nothing standing in for the player, on the very bytes the file holds now; otherwise **NOT VERIFIED** |
| in game | that walk: passed, failed at point N with the place it ended at, or intervened and why, on which build, which run, when; "passed ..., but the file changed since" when the file is no longer the one walked; or "not walked" |
| map check | the crossing check's count of things to look at, the legs with heights under a deck, and, as information, the legs over lava rock ground; it never verifies a route |
| walkable pieces | the bridges, docks, platforms, canal sides, strider ports and stairs it goes over or along |
| to look at | each crossing: "leg 125 terrain_rock_ma_550 (ref 192346)"; a wall gate with "(gate: opening not checked)"; a lava pool with "(lava: it hurts)" |
| steep legs (points) | leg:degrees over 30 degrees between the points' own heights; `*` over the engine's 46.4 degree walk limit, "(stairs)" a climb on steps |
| ends | the route's FIND line, or "no door (no FIND line)" |
| replaced by | the id of the line that replaces it (its checked version) |

The walks come from `walks.txt` in the same folder, one line a walk, the newest last, separated by a TAB: the id,
`passed`, `failed` or `intervened`, the build, the run, the time (UTC), the file, its bytes and FNV-1a as the walk
printed them, the point a failed walk ended at (or `-`), the place it ended at, and why it failed or what stood in for
the player (or `-`); a walk run with the declared debug help names it there too ("walked with debug help: ...": the
path verified, never the play). Only `python3 tools/route_walks.py walked SAVED RUN ...` writes it, from the runs' console logs,
never by hand; a line of the first form (its first five fields) still reads. A line that does not fit is named in a
`# problem:` line of `checks.txt`. The page's list of saved paths shows each route's VERIFIED or NOT VERIFIED (with
"walk FAILED at waypoint N of M", "walk INTERVENED" or "walked with debug help" when its newest walk did that), and
under the list the chosen route's newest walk with a Show where button, its map check, what there is to look at, its steep legs and its end. The
newest walk of each route reaches the page in `/map-paths/list.json` (`check.walk`: the result, the point, the route's
waypoints, the global X Y Z of the place it stopped or ended, the place, why, the debug help it was run with, the
build, the run, the time, and whether the file changed since), and the Walk results layer draws it. How a drawn route is
checked, walked and verified, step by step: [From a drawn route to a verified one](WAYPOINT_PATHS.md#from-a-drawn-route-to-a-verified-one).

### The validation overlay

The saved routes joined into one network are written by the tool that joins them to `links.json` in the same folder
(format `aw-route-links-1`). Its `overlay` rows are what the **Validation** layer draws, each as the file gives it:
the page and the server never work a status out again. Each row has a status, a kind (`route` for a saved route; a
join is `crossing`, `end`, `gap`, `near`, `overlap`, `parallel`, `shared` or a generated `detour`), an id, its line of
global X Y Z points, and for a join its verdict and its place in the walk queue. The colours:

| Colour | Status | What it is |
|---|---|---|
| green | `drawn` | a human-drawn route |
| blue | `alternate` | a human-drawn alternate route |
| cyan | `generated` | an automatically generated connection |
| yellow | `awaiting a walk` | queued for a walk in the game |
| red | `failed` | a failed traversal |
| white | (the page) | the journey selected: a line clicked (again lets it go), else the saved route open in the editor |

A saved route's row is a wide band under the route, so the route's own colour stays as drawn on top of it; a join is
a line. A join is dashed while it is a candidate by its verdict: short dashes when it is not checked yet (`unknown`),
long dashes when it is checked offline but not walked in the game yet (`offline-checked`); one that failed the
offline check (`failed offline`) is solid. A failed walk keeps its red X in the Walk results layer. Hover a line for
its status, kind, id, verdict, queue place and ends. The legend gives the count of each status. The page reads the
rows from `/map-paths/links.json`; a row it cannot draw (an unknown status, a line that is not 2 to 8192 points of
X Y Z) is left out and named under the legend, never mended. Without the file the layer is empty and the legend says
so.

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
| `examples/` | `FROM-to-TO.awpoint` | Save as an example: a route between two named places, its head naming them, who drew it and when (a loop from a place back to it: `around-PLACE.awpoint`) |
| `paths/` | `path-YYYYMMDD-HHMMSS.awpoint` | Commit path: the path as drawn, the note word for word in `# note:` lines, its head saying `# state: unfinished` |
| `comments/` | `comment-YYYYMMDD-HHMMSS.json` | a comment on a spot or a marker, with its place (`aw-map-comment-1`) |
| `places/` | `ENTRY-YYYYMMDD-HHMMSS.json` | Mark spot for an entry (`aw-map-place-1`, [below](#the-issues-layer)) |
| `saved/retired/`, `paths/retired/`, `examples/retired/` | `NAME.awpoint`, `RETIRED.txt` | the paths taken off the map, as they were ([Retiring a path](#retiring-a-path)) |

An item is finished when `ITEM.done.json` (`aw-map-inbox-done-1`, what became of it) lies beside it; until then the
map shows it as waiting. The tools write these records, never by hand: `python3 tools/route_walks.py checked SAVED ID
--item examples/NAME.awpoint --note TEXT` (or `--copy FILE --title TITLE [--replaces ID]`, which first writes the
checked copy into `saved/` with its index line) writes one beside the checked route's file, beside the route it
replaces and beside each item it was checked from, so a checked route never stays waiting. Each record names the
route's index line (`index`), its checked copy or what replaces it, `verified` and `in_game`, and ends its note with a
`Status:` line. Every `checks.txt` written (a save, a commit, a walk read back) brings every record of the inbox up to
date with it: the walk that verifies a checked copy turns its records, and those of the items it came from, verified;
the record keeps when it was checked (`finished`) and says when its status last changed (`updated`).
`python3 tools/route_walks.py done SAVED` does the same on its own. The events file gets one JSON line a file, `{"t", "at", "source": "toolkit-map", "kind":
"EVENT", "text": "map inbox: WHAT PATH - TITLE OR NOTE"}`; a file that cannot be written never stops a save.

Every write is taken only as JSON from a page of the Toolkit server itself, from a browser that may write (this
machine, or one the Dev Tracker's access lets write), with the token the page gets from the server.

### Retiring a path

A drawn path that should no longer be on the map (a wrong one, or one a checked copy has replaced) is retired, never
deleted. Pick it first: in **Look**, a click on a drawn line (within 8 pixels) picks the path open on the page, a
committed path or an example route the Inbox layer draws (a click on one's marker picks it too), and it
is drawn with a white dashed line over it; or choose a saved path in the list under Load and press **Retire** beside
Load. The bar over the map's lower left names what is picked, with its id, title and file. **Retire** on it asks
first, with the reason (up to 200 characters; it is kept with the file), and only **Retire it** acts; Cancel or
Escape leaves everything as it was. A path open on the page that was never saved has no file, and the bar says so.

Retire moves the file, byte for byte, into `retired/` inside its own folder (`saved/retired/`, `paths/retired/` or
`examples/retired/`), under its own name, or `NAME-2.awpoint` and so on where that name is taken there; a finishing
record beside it (`NAME.done.json`) goes with it. Nothing is written over and nothing is removed.
`retired/RETIRED.txt` gets one line for each retire and each put back: the action, the time (UTC), who, the folder,
the file, its name in `retired/`, its index id and the reason. A saved path's line stays in the folder's `index.txt`,
so its id is never used again and the line that replaces it still names it, and a comment line after it says it is
retired (a later one when it is put back):

```
# retired	r253	balmora_east_loop.awpoint	retired/balmora_east_loop.awpoint	2026-12-28 05:10:02 UTC	the maintainer	a stray first point
```

`python3 tools/waypoint_index.py check FOLDER` looks for a retired route's file in `retired/`. The route checks list
keeps its row, "retired (retired/NAME)" with its reason in the map check column and nothing to look at, its walks still
read from the moved file; the walk batch (`python3 tools/route_walks.py batch`) gives it no session and names it on a
line of its own. A path of the same title saved later is a new route, not one that replaces it. The list of
saved paths and the Walk results leave the retired ones out; the Validation layer draws `links.json` as it is until
the tool that joins the routes writes it again.

**Put back** is the undo: on the bar right after a retire, and for every retired path in **Retired paths** under the
list (each with when and why). It moves the file and its finishing record home under the name it had, adds the put
back lines, and opens it on the page again when the retire had taken its open copy off. It is refused, with nothing
moved, when a file of that name is in the folder again. A copy open on the page that was retired goes with it when it
holds no change since it was saved (the page's Undo brings it back as well); one with changes stays open, and the
message says so.

## Public routes

The paths drawn and saved on this map are in the repository as public routes of the waypoint library,
[tests/macros/waypoints/](../tests/macros/waypoints/README.md), beside the routes it had before: 228 of its 239 routes
on 28 December 2026. It is the folder the game image carries (every file under `awdbg/waypoints/` with its
`index.txt`), the one `dbg goto waypoint` walks by id, file name or title when no session folder holds the route, and
the one the Waypoint library layer draws. The walker reads them as it reads any route of the library; nothing about
how a walk picks its route changes. Each public route is made from a saved path by `tools/public_routes.py`:

- its points and its EXTERIOR, FOLLOWGROUND, USE and FIND lines as saved, byte for byte (a CR before a line end taken
  off). Every comment, note and page row is left out, and so is every word of whoever drew it;
- its two ends as the game names them: the From and To of its index line matched to a place of the game (as written,
  in the game's spelling, an interior cell by its full name, or with a qualifier in brackets left out). Where one names
  no place of the game ("Road (nearby)"), the place at that end of the path is used, as the Map names it: the named
  cell it lies in, else the nearest named cell within 1.5 cells, else its region;
- its title "FROM to TO", a loop's too ("Balmora to Balmora"), with " (alternative N)" when the library has that
  title already, so a title the console takes keeps the route it took;
- its file name the library's `FROM_to_TO.awpoint`: whole words of its two ends, as many as fit 22 characters before
  `.awpoint` (other words of the ends when that name is taken); an alternative N always ends its name with `_N`, and
  takes its plain title's name with it (`balmora_to_balmora_2.awpoint`) when that fits and is free, else another name
  of its ends' words that fits, with `_N`: 21 of the library's 42 alternatives have a stem other than their plain
  route's (`ghostgate_to_dagoth_2.awpoint` beside `ghostgate_to_dagoth_ur.awpoint`, whose name with `_2` would be 24
  characters before `.awpoint`). A name without its `_N`, or longer than 22 characters before `.awpoint`, is refused.
  The 22 is `waypoint_index.STEM_MAX`: the Amiga's classic file system holds a file name of at most 30 characters
  (`waypoint_index.NAME_MAX`), less the 8 of `.awpoint`. Only when the title's places have no name of whole words
  within it (the shortest word of each end, `_to_` and the `_N`) are the words cut, the longest first, each to a start
  of at least 4 letters of a word of its place (Falensarano to Falensarano is `falensara_to_falensara.awpoint`); the
  title keeps the full names;
- its index description generated from its points, in the form the page writes for a path saved without a note:
  "9120 game units (1.1 cells), 14 points, through Seyda Neen, Bitter Coast Region";
- its head: the title, `# from:` and `# to:` with each end's cell and global X Y, `# drawn by: the map page` and the
  line `# public route: made by tools/public_routes.py ...` that marks it.

Every line of the saved index that is not retired becomes a public route, except these, which the plan names each
with why:

- a line a checked copy replaces (a line whose title says "(checked" and whose replaces column names it): only the
  newest checked copy goes in. A line that another kind of revision replaces stays in beside it;
- a file without an index line;
- a path in a room (an INTERIOR line): the room's map name is the text typed on this page, which nothing checks
  against the game's, so no route in a room is made public;
- a path whose points are those of a route the library holds already, compared byte for byte;
- of saved paths whose kept lines are the same (only their notes, comments or title told them apart), every one but
  the newest.

The plan holds the saved paths' own titles, ends and words, so it stays private: `plan` prints it to standard output
only and writes no file. To keep it, put it in a private place of your own, outside the checkout; never redirect it
into a file in the checkout, which the shell makes before the tool runs. `--out` is refused, before anything is read,
whatever the command: no file the tool could write is sure to stay out of the checkout while it writes, since a folder
on the way can be moved into it.

To make them again from a saved folder:

```sh
python3 tools/public_routes.py plan SAVED              # what goes in, what not and why, every place name fixed
python3 tools/public_routes.py write SAVED             # the new ones into the library, its index and the release list
python3 tools/macro_library.py index write             # the library's README
python3 tools/public_routes.py check                   # every public route against these rules
```

`write` adds only what the library does not hold yet (a route of the same title
and lines is there already), so a second run on the same folder adds nothing, and the public routes already there
never change. It stages the whole set first, each new route's file and index line checked by the rules below, and
writes nothing when one fails; then the files (each one whole or not there), their index lines and the release list.
Each file is written first into a temporary file of the writer's own beside it, made by an exclusive create, so a file
there already under any name (another writer's, or one an earlier write left) is never opened, cut short or taken
over. A new route file is never written over a file there: one that came at its name while the write ran is kept as
it is, gets no index line, and stops the write. The writer knows each file it made by its identity and its bytes and
reads it back through its name before and after it gives it its name or moves it into place, and every route file
once more before the first index line: a file another writer put at one of those names while this one wrote, or
wrote into in place, is kept, named in the error, and gets no index line and no place in the release list. Only a
link the file system cannot make (it gives a file one name only) makes the writer create the route file in place; any
other failure of the link stops the write. A limitation, stated as one: the library and the release list are one
writer's while it writes. Nothing locks them; another writer there at the same time is caught only where the writer
looks (each read-back, and the look before it takes a name away), never prevented, and between a look and the step
after it a file can still change unseen. A write cut off on the way (a full disk) takes away its own temporary file,
and only while that name is still its own file holding nothing but a start of what it wrote; a write that fails after
every byte was handed to the file (at its sync) takes it away only while it holds all of it, and a file cut short
after that is kept and named. So it leaves a state `check` refuses and no file of its own, and the next `write` of the same
folder, in any process, completes it to exactly the files of a write never cut off: a route file without its index
line gets its line, and every route of the folder the release list lacks is listed. A file a write killed on the way
left (a file in the library that is no route, its index or its README, or one beside the release list named after it)
is named by `check` and never taken away by a write. `tests/test_waypoint_library.py` holds the library to these rules: a public route whose index description
is not the one generated from its points, whose head or lines carry anything else (an INTERIOR line included), or
whose title or ends are not the game's place names is refused. Every route of the library is held to them but its own
eleven routes from before the public ones (`OWN_ROUTES` in the tool), whether or not its file carries the public route
line; the library's index holds no comment line and no route or id on two lines; and each public route is in the
release file list exactly once. A refusal names the file and the line, never the words planted in it.
`dbg goto waypoint list [WORD ...] [N]` prints them 20 a page, page `N`, and with words only the routes whose title,
ends, file's name or places passed hold them, so every one can be read in the console
([The list](WAYPOINT_PATHS.md#the-list)).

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

**Live walk** (under Load) follows a game in play from the position file the serial debug link's client writes
(`--track`, experimental): it reads the file twice a second, draws the last five seconds of exterior samples with the
heading, and keeps to the session and build it first read until Live walk is chosen again. How the file is written,
and when the walk stops: [EXPERIMENTAL-SERIAL.md](EXPERIMENTAL-SERIAL.md), "Live walk on the Toolkit map".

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
- Tree trunks and big logs in the crossing check: they collide in the game (their models have a collision shape of
  their own), but the Trees and plants layer is not read by it yet.
