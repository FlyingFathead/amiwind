# Waypoint paths

_Last updated with AmiWind v0.0.77-dev2 (26 December 2026)._

<!-- contents start -->
## Contents

- [The commands](#the-commands)
- [The format, line by line](#the-format-line-by-line)
- [Following the ground](#following-the-ground)
- [Switches on the way (USE)](#switches-on-the-way-use)
- [The FIND at the end](#the-find-at-the-end)
- [What the walk prints](#what-the-walk-prints)
- [Names and the index](#names-and-the-index)
- [Where the routes are](#where-the-routes-are)
- [Trying a route in a playtest](#trying-a-route-in-a-playtest)
- [Refusals](#refusals)
- [Later: fly and dive legs](#later-fly-and-dive-legs)

<!-- contents end -->

A waypoint path is a way to walk, written down point by point: a road, a path round an obstacle, the way through a
town or a room. The game walks one with the player's own movement, never a teleport, and a run can write down where
the player actually went. This page covers the file format line by line, the console commands, what a walk prints,
how routes are named and indexed, where the routes ship, and what is planned next.

## The commands

| Command | What it does |
|---|---|
| `dbg goto waypoint ROUTE [walk/run] [path]` | Checks the whole file, then walks its points in turn from where the player stands. ROUTE is an index id (`r001`), a file's name (`seyda_neen_to_pelagiad`, `.awpoint` may be left out) or a title in quotes (`"Seyda Neen to Pelagiad using regular roads (from the macro's road points)"`) |
| `... from N`, `... to M` | Starts at the file's point N, ends at its point M |
| `... reverse` | From the last point (or M) back to the first (or N). A file with `USE` lines is refused reversed: its switches are used from the side it was drawn from ([Switches on the way](#switches-on-the-way-use)) |
| `... resume` | From the point where the last failed walk of the same file ended, the same way round. When every point was reached and only the FIND failed, the FIND alone is walked again. With nothing to resume, it starts from the first point |
| `... followground on` | Follow the ground (the default, so the word changes nothing today). The word wins over the file's `FOLLOWGROUND` line. `followground off` is refused: not yet, fly legs come later |
| `dbg goto waypoint list` | Lists the route index: every route's id, file, title, ends and the route it replaces |
| `dbg goto status` | The route's title, the point it walks to and the points left, followground on and where that came from (the default, the file's line or the command's word), "swim" for a point under the water, the FIND, the switch being used (`use: ref N before point P of T: walking to it and using it`, or `used, waiting for what it set going to stand still`), and the notes of the last point reached |
| `dbg goto stop` | Stops the walk |
| `dbg writemap on [NAME]`, `dbg writemap off`, `dbg writemap status` | The trail of a run: where the player went and what happened on the way, kept in `logs/writemap/NAME.csv` ([The trail of a run](FS-UAE-DEVELOPMENT.md#the-trail-of-a-run)) |

The route is looked for in `awdbg/waypoints/` of the remote folder first (a test session's own files, only while the
remote console is on), then in the game folder (the routes the image ships).

## The format, line by line

A waypoint file is plain ASCII text, one line each, at most 128 bytes a line (its line end apart), lines ending with
LF (a CR before it is passed over). Here is a file with every line kind, as it is kept in the repository:

<!-- example: tests/macros/waypoints/examples/full.awpoint -->
```text
AWPOINT 1
TITLE Seyda Neen dock road to Fargoth
# from: Seyda Neen, on the road from the dock
# to: Fargoth, wherever he stands in Seyda Neen
# drawn by: an example of the format (docs/WAYPOINT_PATHS.md), not a walked route
EXTERIOR
FOLLOWGROUND on
# the first two points are the road points of the main quest's first rung
-10768 -67728 243
-10640 -67792 216
NOTE the road bends to the south-east here
# a comment may sit anywhere after the first line
-8912 -69104 540
FIND npc fargoth
# nothing but comments after the FIND
```

- `AWPOINT 1`: the first line, always. It marks the file as a waypoint file in format 1; nothing comes before it, not
  even a comment.
- `TITLE TEXT`: optional, at most one, anywhere before the first point; 1 to 80 printable ASCII characters. The walk
  names the route by it when it starts, in `dbg goto status` and in its done line (the file's name stands in for a
  title it lacks).
- `EXTERIOR` or `INTERIOR "MAP"`: the place, before the first point. Outdoors the points are in the original game's
  global units (the debug HUD's global X Y Z). In a room they are the room's own units (the HUD's local X Y Z), and
  MAP is the room's map as the HUD names it, in quotes, at most 39 bytes. The walk starts only where the file's place
  is: outdoors for `EXTERIOR`, in that room for `INTERIOR`.
- `FOLLOWGROUND on`: optional, at most one, after the place and before the first point. The walk follows the ground
  with or without it ([Following the ground](#following-the-ground)); `FOLLOWGROUND off` is refused for now.
- `X Y Z`: a point, three signed whole numbers of up to 7 digits, apart by blanks or tabs. One point at least, 4096 at
  most. Z is the ground's height where the point was drawn: a hint for the reader, never a height the walk must reach.
- `NOTE TEXT`: a note on the point before it, 1 to 120 printable ASCII characters, at most 4 a point. The walk prints
  it when it reaches that point, `goto: note at point N of M: TEXT`, and does nothing on its words: a note that asks
  for swimming or a spell is read by whoever follows the route.
- `USE ref N`, `USE activator ID`, `USE activator "ID"`, `USE activator ref N`: a switch used on the way to the point
  after it, at most 4 before one point; it may stand before the first point, never after the last one, and a NOTE may
  not follow it ([Switches on the way](#switches-on-the-way-use)).
- `FIND npc ID`, `FIND npc "ID WITH BLANKS"`, `FIND npc ref N`, `FIND door ID`, `FIND door "ID"`, `FIND door ref N`:
  optional, at most one, after the last point; only comments may follow it. ID is a record id of 1 to 63 printable
  characters (in quotes when it holds a blank), N a reference of 1 to 10 digits, above 0
  ([The FIND at the end](#the-find-at-the-end)).
- `# TEXT`: a comment, anywhere after the first line, kept nowhere and never printed. It may sit right before or after
  the point it describes (`# door to Balmora, Caius's street`). A comment may hold bytes above 127, but a file that a
  test session carries is best kept to ASCII. A blank line passes too.

The keywords are written in capitals as shown; `npc`, `door`, `activator`, `ref` and `on` in lower case. A file that breaks any
of these rules is refused whole before a step is walked, naming the line ([Refusals](#refusals)).

A room's file:

<!-- example: tests/macros/waypoints/examples/interior.awpoint -->
```text
AWPOINT 1
TITLE Caius Cosades' front door to Caius
# from: Balmora, Caius Cosades' House, inside the front door
# to: Caius Cosades
# drawn by: an example of the format (docs/WAYPOINT_PATHS.md), not a walked route
INTERIOR "Balmora, Caius Cosades' House"
# in a room the points are the room's own units (the debug HUD's local X Y Z)
120 -40 10
60 30 10
FIND npc "caius cosades"
```

The map name and the numbers of this example show the form only; a real file takes them from the debug HUD.

## Following the ground

Every walk of a waypoint file follows the ground today: the points are drawn on a map, and the walk keeps to the
surface the player moves on.

- **On land**, each point is judged at the player's own height. It counts as reached when the player is within a
  route point's reach of its X Y on the level and on the floor he stands on, whatever the file's Z says. The Z drawn
  from the map is never a target, so a point on a slope or a ledge needs no exact height. This holds for waypoint
  walks only: `dbg goto point` and `dbg goto route` judge their points' heights as before.
- **On water**, where the ground lies under the water the player swims at the surface to X Y. The surface is read,
  never assumed. Outdoors it is the sea's, height 0 in the original's global units (OpenMW's rule for exteriors).
  In a room whose cell has water, it is the room's own level from its cell record, as the room's scripts may have moved
  it. Such a point is walked to at the surface, its label and `dbg goto status` say `swim`, and arriving swimming is a
  pass. The swim holds the depth it starts at, so from the shore that is the surface.

A crossing, land, water and land again:

<!-- example: tests/macros/waypoints/examples/land_water_land.awpoint -->
```text
AWPOINT 1
TITLE Across a strait: land, water, land
# from: a shore
# to: the shore across
# drawn by: an example of the format (docs/WAYPOINT_PATHS.md), not a walked route
EXTERIOR
# on the shore, above the sea (outdoors the sea's surface is at height 0)
1000 2000 40
# the middle point lies under the water: it is walked to swimming, at the surface
1600 2000 -180
NOTE requires swimming or Water Walking to get across here
# out of the water on the far shore
2200 2000 30
```

The second point's Z is below the sea's surface, so the walk goes there at height 0 and names it
`point 1600 2000 0 (waypoint 2 of 3, swim)`.

## Switches on the way (USE)

Some ways are shut until a switch is used: the two portcullises of Ghostgate, a Dwemer door turned by a crank. A
`USE` line names such a switch, right before the point it is used on the way to: when the walk has reached the point
before it (or starts there), it walks to the switch, faces it and presses the use key, the player's own way, then
waits for what the switch set going to stand still, and only then walks on to the point. Never a console activation
and never a teleport.

<!-- example: tests/macros/waypoints/examples/switch.awpoint -->
```text
AWPOINT 1
TITLE Through Ghostgate, its switches used
# from: Ghostgate, south of the gate
# to: Ghostgate, north of the gate
# drawn by: an example of the format (docs/WAYPOINT_PATHS.md), the main quest's own switches
EXTERIOR
FOLLOWGROUND on
20769 38483 1183
# the south switch raises the south portcullis; the switch between the gates the north one
USE ref 296005
USE ref 437731
20792 42003 1684
```

- `USE ref N` is a placed switch by its reference, the number the debug HUD shows for a selected thing and
  `dbg interact ref` takes. `USE activator ID` (or `"ID"` in quotes, or `ref N`) says the same of an activator by its
  record id, the copy in the scene in play.
- Each `USE` before a point is used in turn, in the file's order, at most 4 of them. One before the first point is
  used before the walk sets out. One after the last point is refused, also before a `FIND`: a switch for the way to
  the person or door at the end stands before the last point.
- It is a `dbg interact` of that switch with the walk's own way (run or walk, path when the walk takes it): it ends
  only when the switch moved what it moves (the use's own "lever moved"). Only an activator is used; another kind is
  refused and nothing is used.
- Then the walk stands until no scripted mover of the game has moved for 1 second, or 10 seconds at most, and goes on.
  It counts every scripted mover in play, so one elsewhere that keeps moving makes the wait its whole 10 seconds.
- A switch that cannot be reached or used ends the walk with its one done line, naming the point it stood before:
  `from N` or `resume` walks on from there, its `USE` lines used again first.
- A route with `USE` lines is walked the way it was drawn: `reverse` is refused, because a switch is used from the
  side the route comes from.

The route checks list (`python3 tools/route_checks.py`) reads the switches that open each gate outdoors from the
game's own records (`config/route-switches.json`, written by `python3 tools/route_switches.py make`), and lists a leg
that passes such a gate with no `USE` of its switch before the leg's end point, with the switch on the side it comes
from: `leg 1 ex_gg_portcullis_01 (ref 248226) (its switch not used: USE ref 296005 before point 2)`. A route that ends
by a door behind such a gate is checked the same way from its last point.

## The FIND at the end

A file may end with one `FIND` line: once the last point is reached, the walk goes on to that person or door. It is a
`dbg goto` of the reference or record id (the copy in the scene in play, as `dbg goto` picks one), with the walk's own
way (run or walk, path when the walk took it) and `usable`: it ends facing the target within use reach, where the use
key's focus is on it. Never a teleport and never a forced target. `FIND npc` takes a person and `FIND door` a door;
another kind under the same id is refused. A walk that ends before the last point (`to M`) does not walk the FIND.

The FIND says what it found on a line of its own, before the walk's one done line:

```text
goto: find: npc fargoth after point 3 of 3 of route "Seyda Neen dock road to Fargoth" (full.awpoint): "fargoth" run path usable
goto: find: found: npc fargoth, person fargoth (reference N): in use reach, the use key's focus on it; at PLACE
goto: find: found: npc fargoth, person fargoth (reference N): at it, facing it (the use key's focus was not on it); at PLACE
goto: find: REFUSED: door ref N: reference N (ID) is a person, not a door; nothing walked; at PLACE
goto: find: FAILED: npc fargoth: not found: DETAIL; at PLACE
goto: find: FAILED: npc fargoth: OUTCOME DETAIL; at PLACE
```

FAILED names what was looked at (not found: the detail of `dbg goto`'s search) or how the walk to it ended. After a
failed FIND, `resume` walks the FIND alone again.

## What the walk prints

The start line names the route, the very file walked (its bytes and their FNV-1a) and how it is followed:

```text
goto: route "TITLE": M points from waypoints/NAME.awpoint: points A to B of its T (the open world), by run, path, each walked from where the last one ended, 16 read at a time; followground on (the default); then find npc fargoth; file BYTES bytes, fnv1a HASH
```

When ROUTE was an index id or a title, a line before it says which route that is:
`goto: waypoint: "r001" is route r001 of the game folder's index: NAME.awpoint`.

Each point reached prints `goto: waypoint: point N of T reached: point X Y Z (waypoint N of T) ...; at PLACE; KIND;
route ...; on to point N+1` (on the last point before a FIND: `on to its FIND: npc fargoth`), then that point's notes.
The walk ends with one done line, `goto: done: reached: ...` or `goto: done: failed: REASON ...`. Both carry the place
where the player stands and the route's words: `waypoint route "TITLE" (NAME.awpoint), points A to B`, then
` (reverse)`, `, find npc fargoth` when the file has a FIND, and on a failure either `from N or resume walks on from
there` or `its points all reached: resume walks the FIND again`. A test waits for that one line.

A file with `USE` lines says so after the start line, and each switch has lines of its own
([Switches on the way](#switches-on-the-way-use)):

```text
goto: use: 2 USE lines in the file: each switch walked to and used with the use key before the point after it, then what it set going waited for (1 s without a move, 10 s at most)
goto: use: ref 296005 before point 2 of 2 of route "Through Ghostgate, its switches used" (switch.awpoint): ref 296005 run path
goto: use: done: ref 296005: lever moved LABEL DETAIL; at PLACE; before point 2 of 2 of ROUTE: waiting for what it set going to stand still (1 s without a move, 10 s at most)
goto: use: still: ref 296005: no scripted mover moved for 1.0 s, 3.2 s after the use (1 away from their start); at PLACE; on to the next USE before point 2 of 2
goto: use: still moving: ref 296005: a scripted mover still moved 10.0 s after the use (1 away from their start); at PLACE; on to point 2 of 2 all the same
goto: use: REFUSED: ref 296005: reference 296005 (ID) is a KIND, not an activator; nothing used; at PLACE
goto: use: FAILED: ref 296005: OUTCOME LABEL DETAIL; at PLACE
goto: done: failed: WHY: use ref 296005 before point 2 of 2: LABEL DETAIL; at PLACE; KIND; route ..., from 2 or resume walks on from there
```

## Names and the index

The game disk's file names hold at most 30 characters, so a waypoint file's name is at most 30 characters with its
`.awpoint` (22 for the name itself), in lower case `a`-`z`, `0`-`9` and `_`. A route saved without a typed name is named
after its title, in lower case, words joined by `_`, apostrophes dropped, cut to fit: title "Seyda Neen to Balmora",
file `seyda_neen_to_balmora.awpoint`. A name already taken gets `_2`, `_3` and on. A typed name always wins; the
library's own routes are named after the places at their ends, `FROM_to_TO`, each place cut to fit.

The route index, `index.txt` beside the files, lists them. It is plain ASCII with LF line ends, its first line
`# awpoint index v1`; other lines starting with `#` are comments, empty lines are passed over. One line per route, at
most 512 bytes, its seven fields apart by tabs:

| Field | What it holds |
|---|---|
| id | `r001`, `r002` and on (`r` and 3 to 6 digits); an id is never used again |
| file | the `.awpoint` file's name, at most 30 characters |
| title | the route's title, at most 80 characters |
| from, to | the places at its ends, at most 64 characters each, or empty |
| replaces | the id of the route this one revises, or empty |
| description | a line about the route, at most 256 characters, or empty |

Only the tools write the index: the Toolkit map page when it saves a path, and
`python3 tools/waypoint_presets.py add NAME [--replaces ID] [--description TEXT]` for a route of the library. They put
plain ASCII in each field and never change or take out a line. A changed route saved again is a new file with a new id
whose `replaces` names the old one. `dbg goto waypoint ROUTE` takes the id exactly, then a file's name exactly, then a
title, case not counted: by title it takes the newest line that no other line replaces, or the newest of that title
when every one is replaced. `dbg goto waypoint list` prints every line of the session's index and of the game's.

## Where the routes are

The library of routes is [tests/macros/waypoints/](../tests/macros/waypoints/README.md): every file there and its
status, read from the runs that walked it. A route is verified only when a recorded run walked that file's very bytes
to `goto: done: reached` (a FIND found counts as part of it); failed at point N when its walk ended failed there; drawn
when no run walked those bytes. `python3 tools/waypoint_presets.py find FROM TO` prints the verified routes between two
places (`--any` adds the others, marked not verified).

Every route of the library ships in the game image, under `awdbg/waypoints/`, with the index beside them, so any copy of
the game walks them. The image step reads each file as the game reads it, and a file that does not read, a name over
30 characters or a file without its index line stops the build rather than reaching the game. A macro walks one with
`call quests/main/seg_waypoint NAME`, and a test session carries the waypoint files its macros name.

## Trying a route in a playtest

`python3 tools/waypoint_presets.py try FILE [--start START] [--saves DIR] [--place X Y Z] [--how walk|run] [--no-path]
[--out SESSION]`
writes a test-harness session that walks one route once: a file of the library or a path to one (a route just drawn).
The session carries the file, switches the trail on, walks the route by run over the path grid, waits up to 30 minutes
for its done line and switches the trail off:

```text
awpoint waypoints/NAME N
(the file's N lines)
until loaded 180
cmd dbg writemap on NAME
cmd dbg goto waypoint NAME run path
waitfor line goto: done timeout 1800
cmd dbg writemap off
```

START is a library entry's start form (`map ID`, `save NAME from ENTRY` or `save file NAME from ENTRY` with the saves
folder of a run of ENTRY, `in-play`); the walk starts where the player stands, so the start must put him at the
route's first point. When no save stands there, `--place X Y Z` (the debug HUD's global, Z the floor under the
feet) adds `dbg tp X Y Z` after the start: a setup step, said in the session's head, never part of the walk, which
never teleports. `python3 tools/waypoint_presets.py walks RUN` then reads the walk from the run's console log.

## Refusals

A refused file walks nothing. The done line names the file, the line and the rule,
`goto: done: failed: refused: waypoint NAME.awpoint: line N: RULE; nothing walked`. KIND stands for `npc` or `door`.

<!-- example: tests/macros/waypoints/examples/refused_followground_off.awpoint -->
<!-- refused: line 3: FOLLOWGROUND off: not yet: fly legs come later -->
```text
AWPOINT 1
EXTERIOR
FOLLOWGROUND off
1000 2000 40
```

The rules, as the walk names them:

- `empty (no AWPOINT 1 line)`
- `not a waypoint file (its first line is not AWPOINT 1)`
- `longer than a waypoint line (128 bytes)`
- `a control character`
- `a TITLE after a point (the title comes before the first point)`
- `a second TITLE (a file has one at most)`
- `a TITLE without its text`
- `a TITLE longer than 80 characters`
- `a TITLE of printable ASCII only (the console font's characters)`
- `the place first: EXTERIOR or INTERIOR "MAP"`
- `INTERIOR "MAP": the room's map in quotes, at most 39 bytes`
- `no place line (EXTERIOR or INTERIOR "MAP")`
- `a FOLLOWGROUND after a point (it comes before the first point)`
- `a second FOLLOWGROUND (a file has one at most)`
- `FOLLOWGROUND off: not yet: fly legs come later`
- `FOLLOWGROUND on: the one value it takes (off: not yet: fly legs come later)`
- `a point is X Y Z, three signed whole numbers of up to 7 digits`
- `more points than a waypoint file holds (4096)`
- `no point`
- `a NOTE before the first point (a note belongs to the point before it)`
- `a NOTE without its text`
- `a NOTE longer than 120 characters`
- `a NOTE of printable ASCII only (the console font's characters)`
- `more than 4 NOTE lines for one point`
- `a FIND before the first point (it comes after the last point)`
- `a second FIND (a file has one at most)`
- `a line after the FIND (it comes after the last point; comments only after it)`
- `FIND npc TARGET or FIND door TARGET: the kind first`
- `FIND KIND without its target (a record id, an id in quotes, or ref N)`
- `FIND KIND ref N, a reference of 1 to 10 digits, above 0`
- `FIND KIND "ID": a record id of 1 to 63 characters in quotes, nothing after it`
- `FIND KIND ID: a record id of 1 to 63 printable characters, in quotes when it holds a blank`
- `FIND KIND ID: nothing after its target`
- `USE ref N or USE activator TARGET: what is used first`
- `USE activator without its target (a record id, an id in quotes, or ref N)`
- `USE ref N, a reference of 1 to 10 digits, above 0`
- `USE activator "ID": a record id of 1 to 63 characters in quotes, nothing after it`
- `USE activator ID: a record id of 1 to 63 printable characters, in quotes when it holds a blank`
- `USE activator ID: nothing after its target`
- `more than 4 USE lines before one point`
- `a USE after the last point (it is used on the way to the point after it)`
- `a NOTE after a USE (a note belongs to the point before it: put it before the USE)`

The command refuses a route it cannot find (no index id, file or title of that name), an index whose first line is not
`# awpoint index v1`, a file whose place is not where the player is, points outside the file (`from`, `to`),
`followground off`, and `reverse` on a file with `USE` lines; each with one done line and nothing walked.

## Later: fly and dive legs

Following the ground covers land and the water's surface. Some ways need more: a leg the player levitates along, or
one he dives under the water for. Those are planned as legs whose Z is a target (`FOLLOWGROUND off` for a stretch of a
file), and until they exist `FOLLOWGROUND off` and `followground off` are refused rather than walked as something else.
