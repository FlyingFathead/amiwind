# Waypoint paths

_Last updated with AmiWind v0.0.79-dev1 (1 January 2027)._

<!-- contents start -->
## Contents

- [The commands](#the-commands)
- [The format, line by line](#the-format-line-by-line)
- [Following the ground](#following-the-ground)
- [Switches on the way (USE)](#switches-on-the-way-use)
- [The FIND at the end](#the-find-at-the-end)
- [What the walk prints](#what-the-walk-prints)
  - [Attacked on the way (v0.0.77)](#attacked-on-the-way-v0077)
- [Names and the index](#names-and-the-index)
  - [The list](#the-list)
- [Where the routes are](#where-the-routes-are)
- [The validated stretches](#the-validated-stretches)
  - [What a walk does with it](#what-a-walk-does-with-it)
  - [The roads](#the-roads)
- [Trying a route in a playtest](#trying-a-route-in-a-playtest)
- [From a drawn route to a verified one](#from-a-drawn-route-to-a-verified-one)
- [The road network](#the-road-network)
- [Planned walks: walker v1 and v2](#planned-walks-walker-v1-and-v2)
- [Linking the routes](#linking-the-routes)
- [Refusals](#refusals)
- [Later: fly and dive legs](#later-fly-and-dive-legs)

<!-- contents end -->

A waypoint path is a way to walk, written down point by point: a road, a path round an obstacle, the way through a
town or a room. The game walks one with the player's own movement, never a teleport, and a run can write down where
the player actually went. This page covers the file format line by line, the console commands, what a walk prints,
how routes are named and indexed, where the routes ship, how a drawn route becomes a verified one, how the saved routes
join into one road network, how a walk is planned on a build's collision with walker v1 or v2, how the routes are
linked from what was walked, and what is planned next.

## The commands

| Command | What it does |
|---|---|
| `dbg goto waypoint ROUTE [walk/run] [path]` | Checks the whole file, then walks its points in turn from where the player stands. ROUTE is an index id (`r001`), a file's name (`seyda_neen_to_pelagiad`, `.awpoint` may be left out) or a title in quotes (`"Seyda Neen to Pelagiad using regular roads (from the macro's road points)"`) |
| `... from N`, `... to M` | Starts at the file's point N, ends at its point M |
| `... reverse` | From the last point (or M) back to the first (or N). A file with `USE` lines is refused reversed: its switches are used from the side it was drawn from ([Switches on the way](#switches-on-the-way-use)) |
| `... resume` | From the point where the last failed walk of the same file ended, the same way round. When every point was reached and only the FIND failed, the FIND alone is walked again. With nothing to resume, it starts from the first point |
| `... followground on` | Follow the ground (the default, so the word changes nothing today). The word wins over the file's `FOLLOWGROUND` line. `followground off` is refused: not yet, fly legs come later |
| `dbg goto waypoint list [WORD ...] [N]` | Lists the route index 20 routes a page: each route's id, file, title, ends and the route it replaces, then which routes of how many the page holds and the command for the next page. `N` is the page (the first when it is left out); the words before it keep only the routes that hold them ([The list](#the-list)) |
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
  test session carries is best kept to ASCII. A blank line passes too. The Toolkit map writes some comments of its own
  for the tools that read the file: after a point on a bridge, a dock, a platform, a walkway or a silt strider's port,
  `# deck: KIND ref N RECORD z Z` names the deck the point is walked on and Z, the height of the deck's walking
  surface there, for example `# deck: building ref 41510 ex_hlaalu_striderport_01 z 1085`. The point's own line
  stays as drawn (a point drawn before the map knew the deck has the land's height under it); the route checks, the
  start check and the walk's setup step take the deck's Z from this line. A mark without its `z Z`, written before
  the mark carried it, leaves the point's own Z the one walked. A copy walked across its bridges carries
  `# bridge: KIND ref N RECORD; drawn points A-B ...` before the bridge's straight leg, and the walked copy a
  `# drawn z Z` line after each point it walks at its measured deck's height, the Z it was drawn at
  ([From a drawn route to a verified one](#from-a-drawn-route-to-a-verified-one)); the walk records read them.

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
- **Swimming legs.** The walk's own way round things (its local route) swims too. To a point on the water, or while
  the player is in the water, it plans through the water as well as over the land: the player swims level, one unit
  under the surface (the depth the game needs to count him as swimming), or at the bed's height where the bed rises
  above that, up a bank and out onto a beach by a step. A place counts as swum only where the game itself would count
  him swimming: the point at his feet and the middle of his body both in water or slime. The planner's position is
  the middle of the player's box, which is as tall above it as below, so one unit under the surface both are wet in
  water deeper than the player; a layer of water over a dry gap, with his feet in the gap, is not swum. The same holds
  between two planned points: where the planner checks the ground halfway along a swimmer's step and finds a liquid,
  that liquid carries the step only where he would swim there. From a dock or a ledge over the water he steps off its
  edge and drops in: one way only, since a dock with no ladder is not climbed back onto, and a landing in water costs
  no health. A swum step is planned at one and a half times its length (the game moves a swimmer at 0.7 of the walking
  speed), so the land is still taken first where it is not the longer way. Lava is never swum. A leg on land plans as
  before. Up to v0.0.77-dev5 a point on the open water was planned over the land only, and a walk from a dock to the
  sea stopped at the dock's edge with no way found.
- **The leg's corridor.** The planner's search for a way round something on a leg is constrained to a band either
  side of the line drawn from the point before to the next one: 64 units (256 of the original's) each side. The band
  bounds the points the plan is made of (the middle of the player's box at each), not where the walk carries the
  player between them. The width comes from the planner's lattices and the player's size: it is four times the
  widest lattice's spacing, so beside anything up to 97 units (390 of the original's) across that stands on the line,
  a row of lattice points still lies inside the band with the player's box clear of it: a tree, a rock, a cart, the
  corner of a hut. A plan that starts outside the band walks back into it. When no way exists inside it, the walk
  ends blocked and its line names first what is in the way at the point nearest the target: the object by its model
  name, reference and place, or the kind of ground (a slope too steep, a step too high, a drop, water), then where
  that step ended and the band. In the game's exteriors a placed model collides as part of the map, so the step's
  own check never says which one stopped it; the first placed model a ray along the failed step meets is named, and
  always as a candidate: it may lie behind what actually stopped him. The walk never goes on a wide way round instead. The walk's first point has no band (there is no line drawn to
  it), and neither do a path grid's legs or the recovery's way to a validated stretch. Up to v0.0.77-dev5 a way round
  went as far as the planner's lattices reached, up to about 500 units off the leg, and one such walk up Red Mountain
  left its leg by 520 units and died there.

The blocked line then reads (with `in the way (a candidate):` for a candidate):

```text
goto: done: failed: blocked: point X Y Z (waypoint N of M) in the way: MODEL (reference R, model M) at local X Y Z, the step closed at local X Y Z (global X Y Z); the local route searched only within 64 of the leg's drawn line (from local X Y to X Y), N steps closed at that edge; no way to TARGET within the local route's lattices (the widest ...): ...
```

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

### Attacked on the way (v0.0.77)

A walk (`dbg goto` to a record, a reference, a point, a route or a waypoint file, and the walk of `dbg interact`) that
is attacked holds: when an actor fights the player within the actors processing range (7168 of the original's units,
a creature of the water only while the player is in it), the walk's keys let go and the player fights back as `dbg
fightallhostiles once` fights, with his own keys, view and swings. With `dbg autorest on`
([Resting after a fight](RESTING.md#resting-after-a-fight)) the walk then holds for the rest until healed (360 s at
most for it to come and pass: past the rest's own 300 s wait for enemies near to go, its hours and the level-up box
after it, held for as a message box). Then the walk goes on from where the player stands, its clocks moved on by the
time it held, and the step executor's clocks held while it holds, so no stall, step timeout or batch timeout runs out
because of the fight: a waitfor with 2 s left still has its 2 s after the hold.

The walk never travels on with the player hurt after a rest that could not heal him. When the rest is refused (only
Wait offered, the water, the air), given up (enemies near for 300 s, three rests, or a rest whose hours restored no
health) or has not come and passed in 360 s, and his health is below its maximum, the walk ends `failed: interrupted`
where it stands, with dbg autorest's reason and his numbers, and no point or leg after it is walked. A point reached
with a leg after it ends the same way. Every way a walk sets out is asked before anything of it is sent: the walk, the
run key, the way over the map borders, the flight and its Levitate, the teleport of the assisted lane or of `auto`; a
way refused ends the run with one failed done line (`goto: the teleport does not set out: ...`), and no teleport
command or key reaches the game. His own Levitate for a target out of reach is asked the same way before it is cast or
drunk (`interact: his own Levitate does not set out: ...`): nothing of his is used. A recovery still to come (dbg
autorest's settle after the fight, its rest asked or under way) is waited for before any way is sent: the run holds
(`goto: the teleport waits: dbg autorest's recovery after the fight is still pending ...`), then chooses its way again
from where he stands and asks again, so it either ends with the one failed done line or sends its way once. A flight
already in the air goes on; its rest is asked on the ground. A use where the player stands goes on (a target in reach:
facing it, the strafe and the ring round it, the jump): a bed, a shrine or a healer in reach is used, and its done line
names what it did (`interact: done: rest window opened: ...` for a bed). A door is not: its use takes him into another
scene or opens his way on, so it is asked first (`interact: the door's use does not set out: ...`) and refused hurt
after a rest that cannot heal him.
What a script does on the use of anything else cannot be known before the use; every way he takes after it is asked
again. A walk started again stops at its first frame while that holds. A rest that has not come and passed in 360 s,
or that healed him and he was hurt again before the walk went on, is given up for that fight: no walk holds for it
again, and every walk started again
ends at once (`a walk gave up on dbg autorest's recovery`) until he is healed (a potion, a spell, a bed, `dbg rest
healed`; `dbg autorest: the recovery a walk gave up on is let go`), a new fight starts, or `dbg autorest off`. Then
`dbg goto resume` walks a waypoint file on from the point it owed. An actor still fighting the player after its fight
back (out of reach, or set aside by the fight) is not fought again on that walk; the points of one route share that.
The walk keeps eight of them; a ninth still at him ends the walk `failed: interrupted`, named with its reference and
how far away it is, so no fighter is fought over and over. The one exception to the rule above: while every fighter at
him is one the walk keeps, the walk goes on hurt between the fights, away from what it cannot reach, since no rest is
allowed with an enemy near. Any other fight on while the walk holds for the rest (one it cannot fight back then: a
window over the game) is held for as the rest is, 360 s at most, and then ends the walk if he is still hurt. A walk
typed while an actor fights the player keeps no fighter yet, so its way waits (`goto: the teleport waits: ACTOR
(reference R) fights the player ...`): the fight back comes first, and then the way is chosen again and asked again,
as after any fight (a fight on that it cannot fight back then is held for as the rest is). So a walk goes on hurt
only away from the fighters it keeps; otherwise healed, or with no rest owed. Before v0.0.77 the walk
walked on while the player was hit. Each step is one line:

```text
goto: attacked while walking the route: Cliff Racer (reference R) fights the player 900 units away (the original's units): the walk holds, the player fights back (dbg fightallhostiles once); at PLACE
goto: the fight back is over after 12.4 s: 1 enemy met, 1 killed, 0 failed; at PLACE
goto: the walk holds for dbg autorest's rest until healed (the rest window's Until Healed; 360 s at most; it goes on with the player's health at its maximum or no rest owed, or hurt only away from the fighters it keeps); at PLACE
goto: walk resumed after 14.1 s held (the fight and the rest): walking the route goes on from where he stands; at PLACE
```

Or, when the rest cannot heal him:

```text
goto: done: failed: interrupted: TARGET the player is hurt and dbg autorest's recovery after the fight cannot heal him (no rest: only Wait offered (...); now health 60/100, magicka 80/80, fatigue 200/200): the walk does not travel on hurt; heal him (a potion, a spell, a bed, dbg rest healed) or turn dbg autorest off, then walk on (resume); at PLACE; ...
```

The done line counts them (`, 1 fight fought back (1 killed, 0 failed), 1 rest until healed held for (dbg
autorest)`), and `dbg goto status` says whether the walk holds now. A player killed in the fight ends the walk
`failed: interrupted`. dbg stucktest's automatic watch leaves the frames of the fight alone.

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
| id | `r001`, `r002` and on (`r` and 3 to 6 digits); an id is never used again. `r900001` and up only in a generated folder (one with a `queue.txt` beside its index, the links `tools/route_links.py` writes to walk), which holds no other: a walk of a generated link is never credited to a route of the map |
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
when every one is replaced. `dbg goto waypoint list` prints the session's index and the game's, a page at a time
([The list](#the-list)).

### The list

`dbg goto waypoint list [WORD ...] [N]` prints the index 20 routes at a time, so every route of the library can be read
in the console. The console keeps 16,384 characters: 431 rows at 38 columns (a screen 320 pixels wide) and 210 at 78.
The library's 239 routes printed at once take 1,053 rows at 38 columns, and only the last hundred or so would stay. A
page of 20 of them takes at most 98 rows at 38 columns, and the line of one route is never longer than 302 characters
(the id, file, title, ends and the route it replaces, each cut at the length the index allows it; a title cut at 80
ends in `...`), so a page of any index fits.

| Typed | Prints |
|---|---|
| `dbg goto waypoint list` | The first page, then the line that says which routes of how many it holds and the command for the next page |
| `dbg goto waypoint list 3` | The third page |
| `dbg goto waypoint list balmora` | Only the routes that hold `balmora` (case not counted) in their title, their ends, their file's name or the places they pass, counted and paged among themselves |
| `dbg goto waypoint list seyda neen 2` | The second page of the routes that hold `seyda neen`: the words, one space between them |
| `dbg goto waypoint list "alternative 2"` | A number last is the page; in quotes it is part of the words |

```text
goto: waypoint list: r001 seyda_neen_to_pelagiad.awpoint "Seyda Neen to Pelagiad using regular roads (from the macro's road points)", from Seyda Neen to Pelagiad
goto: waypoint list: routes 1 to 20 of 239, page 1 of 12 (20 a page); the next: dbg goto waypoint list 2; only the routes that hold a word: dbg goto waypoint list WORD [N]
```

The places a route passes are the ones its description names after `through`, as the public routes are described from
their points (`43022 game units (5.3 cells), 43 points, through Balmora, West Gash Region, Caldera`), so a region's name
finds the routes that cross it; the rest of a description is not searched. The session's index and the game's are
counted as one list, the session's first; each index keeps its own first line and its count. The last line names the
next page's command, or says `the last page`, `page N is past the last` with the last page's command, or, when the
words keep no route, `no route holds "WORD"` and how many the index holds. A page of 0, a number of more than 5 digits
and words longer than 80 characters are refused, and nothing is listed. The list only reads the index, a line at a
time, and keeps nothing.

## Where the routes are

The library of routes is [tests/macros/waypoints/](../tests/macros/waypoints/README.md): every file there and its
status, read from the runs that walked it. A route is verified only when a recorded run walked that file's very bytes
to `goto: done: reached` (a FIND found counts as part of it); failed at point N when its walk ended failed there; drawn
when no run walked those bytes. `python3 tools/waypoint_presets.py find FROM TO` prints the verified routes between two
places (`--any` adds the others, marked not verified). Most of its routes are public routes, the paths drawn and saved
on the Toolkit map with their points as saved, their titles and ends in the game's place names and their descriptions
generated from their points: [Public routes](TOOLKIT_MAP.md#public-routes) says what they hold and how they are made
again from a saved folder (`tools/public_routes.py`).

Every route of the library ships in the game image, under `awdbg/waypoints/`, with the index beside them, so any copy of
the game walks them. The image step reads each file as the game reads it, and a file that does not read, a name over
30 characters or a file without its index line stops the build rather than reaching the game. A macro walks one with
`call quests/main/seg_waypoint NAME "run path"` (a stretch of it with `"run path to N"` or `"run path from N"`), and a
test session carries the waypoint files its macros name. It resumes only a walk that began (its failed done line says
`resume walks`); a walk refused before its first step stops the run, because `resume` with nothing kept is the whole
file.

## The validated stretches

The build writes `id1/route-stretches.lut` beside the path grids: for every exterior cell, the stretches of road that
a validated walk used there. A stretch is one leg of a route (from one of its points to the next) as one validated walk
walked it, kept as the places where the player stood, at least 64 units apart. A walk reads the table only after it
stalls, and only the cells round the player. A missing, older, newer or damaged table is no table, and the walk goes
on as it does without one. The engine's reader and its checks are in `engine/aga/src/aw_routenet.h`.

The file is big-endian (the Amiga's byte order). Every number is unsigned unless it says i16. Every distance is in the
original's units, and an exterior cell is 8192 of them a side, as in the path grids.

| Part | Bytes | What it holds |
|---|---|---|
| Header | 32 | `AWVS`; u16 version (1); u16 spacing (64: the least distance on the level between two samples of a stretch); u32 cells, routes, stretches, pieces, samples; u32 FNV-1a (32 bit) of the cell rows and the route rows as stored |
| Cell rows | 16 each | i16 cell x, i16 cell y; u32 the cell's first piece, in bytes from the file's start; u32 the bytes of the cell's pieces with their samples; u32 FNV-1a of those bytes. Sorted by cell x, then cell y, each cell once |
| Route rows | 52 each | the route file's stem (as in `tests/macros/waypoints/STEM.awpoint`), 40 bytes NUL-padded, 1 to 39 used (a waypoint name's length); u32 the FNV-1a hash of its points and u32 the bytes it hashed (see below); u16 its points (at least 2); u16 0 |
| Pieces | 16 each, then the samples | one stretch's samples inside one cell: u16 its route row; u16 the point the walk left (1 is the file's first point); u16 the point it reached next (one more, or one less when the walk ran the route reversed); u16 the stretch's number, the same on its pieces in other cells; u16 the index of the piece's first sample along the stretch (0 is the walk's first place on the trail after it left its point); u16 the piece's samples (at least 1); u16 the stretch's samples in all its pieces; u8 flags (1: run reversed, 2: the walk swam here); u8 0 |
| Samples | 6 each | i16 x and i16 y from the cell's corner (0 to 8191), i16 z: the walk's trail, in the order he walked it |

The size is 32 + 16 x cells + 52 x routes + 16 x pieces + 6 x samples bytes. The cells' pieces follow each other in
the order of the cell rows, from the end of the route rows to the end of the file. A stretch's pieces together hold its
samples 0 to the last, each once. Its last sample is where the walk's own check counted the point reached, and it may
be nearer than 64 to the one before it.

A route row names its route by its points, not by its file: the hash is the FNV-1a of the route's points written one
per line as "x y z" and a line end, the three whole numbers in decimal with one blank between them, in the file's
order, and nothing else of the file. A walk belongs to the route when the file it loads gives the same hash and the
same length. A corrected title or note keeps the route's validated walks, and a moved, added or dropped point does not.

A sample's z is the player's origin as the trail records it, about 76 units above the ground he stood on, and not the
height of a floor. It is compared with the player's origin. Sample 0 of a stretch is the place where the walk's own
check counted its from point reached, the same place as the last sample of the leg before. On a walk's first leg it
is the walk's first place on the trail, past the place where the session put the player, because the placing was
setup and not part of the walk.

The reader refuses the whole table when the magic, the version, a count, the size, the rows' hash or their order is
wrong. It refuses a cell when its bytes do not hash to its row, or when one of its pieces names a route or a stretch
the table does not hold, a point the route does not have, a step other than one point, flags it does not know, or
samples outside the stretch or the cell. A refused cell is left out. The reason is printed once.

### What a walk does with it

A waypoint walk reads the table only when it would otherwise end blocked: its local route found no way on the widest
lattice, its stalls were spent, or the walk to the point stopped with no step left. That holds for a walk over the
path grid outdoors, not a teleport-assisted one, and not while a FIND or a USE runs. Then the walk:

1. Consults the table: the cells round the player, his own first, at most 12 KB of them. An entry is a sample of a
   stretch on his floor within 256 units of him; when none leads on, 512, 1024, 2048 and then 8192. It leads on when a
   later sample of the same stretch, its exit, lies within 128 units of the point owed or nearer to it than he is. The
   cheapest wins, counting the way to the entry, along the stretch and from its exit to the point. The line names the
   stretch and its route (this walk's own route when its points hash to the route's row), and why each nearer entry
   was not used.
2. Walks to the entry by its own local route, with the same probe budgets.
3. Joins it: within a route point's reach on the level, on its floor, standing (in the water only where the stretch
   was swum), and the first step on along it open.
4. Follows the stretch's samples to its exit with the player's own forward key, aside for people as every walk is.
5. Hands the point back: its own local route to the point and its own check. The recovery never counts a point,
   never moves the player and never skips a point.

A try that does not get him on marks its stretch as tried and consults again, at most three tries for a point. A try
fails when there is no way to the entry, the join fails, he leaves the stretch's line, he makes no way along it for a
second and a half, or the walk stalls again after the hand-back. After the last try, or when no stretch leads on, the
walk ends blocked with its own words, followed by `recovery:` and each try with the reason it failed. A fight
(someone fighting the player, or the player knocked down) holds the recovery with the keys let go for up to 60 seconds
of play. If the fight still counts after that and every fighter is at least 1024 units away, the recovery goes on and
keeps 512 units from where they stood. Otherwise the walk ends. On a map border the stretch is put into the next map's
units; when the point owed is not in that map, the walk's own handoff takes over. Its lines start with
`goto: recovery:` and end with the player's place.

The recovery's memory is one block of about 18 KB: the cells read, the ranking and the stretch followed. It is
allocated at the first Consult, freed when the point is handed back or the walk ends, and stays under 20 KB with the
file's 1 KB buffer. Nothing is read or kept before a walk stalls. A missing, older, newer or damaged table is reported
once a session, and every walk then ends as it does without one.

### The roads

Beside it the build writes `id1/route-roads.lut`: which stretch leads to which, and how long each is, so that a walk can
be planned over several routes. The build makes it from the stretches table alone (`tools/route_road_lut.py`), and its
header carries that table's hash: the engine refuses a pair that does not belong together.

A **chain** is a run of one route's legs whose walked samples follow each other. A **place** is a spot on it where a plan
can begin or end: every point a validated walk counted, and one at least every 1024 units. A **junction** is a place
where a plan can turn: a chain's end, a join, or an end of a way that goes one way only. A chain may be taken both ways,
except where the walk fell further than it could climb back (more than a step, and steeper than 46.4 degrees). Only the
way the walk went has been seen; that a road goes back as well is concluded from its slopes, so a plan that takes the roads
counts how much of its own way goes against the walks, and its line says so. Of a way over the roads that was found and not
taken this is not counted, and its line says nothing of it. A **join**
leads from a point of one route to the nearest spot of another by the rules of [the road network](#the-road-network):
within 256 units, over a rise of at most a step or a slope of at most 30 degrees. A slope is no join where one of the two
roads lies over the other: where they come within 128 units of each other, up to 512 units along both from the join, more
than a step apart in height and more steeply than can be walked. So a bridge never joins the road under it, however low
it is, also not by a long slanted line. Where two routes run side by side, only the first join, the last and one every
2048 units are kept. A join says that two roads come near each other, not that the ground between them is open.

The file is big-endian. Every number is unsigned unless it says i16.

| Part | Bytes | What it holds |
|---|---|---|
| Header | 40 | `AWVR`; u16 version (1); u16 what a join counts more than its length (256); u32 places, junctions, join rows, chains, and stretches of the stretches table; u32 that table's own hash; u32 FNV-1a of the junction rows and the join rows as stored; u32 FNV-1a of the place rows |
| Junction row | 8 | u16 its place row; u16 the units to the chain's next junction (0 at a chain's end); u16 its first join row, which run to the next junction's first; u16 marks of the way to the next junction (1: it goes that way only, 2: only back) |
| Join row | 4 | u16 the junction it leads to; u16 what it costs: its length and the header's 256 more. Every join is there from both its junctions, sorted by them |
| Place row | 12 | i16 x and i16 y, the original's units over 16; i16 z, as in the samples; u16 the units walked to the next place (0 at a chain's end); u16 stretch; u16 the sample it stands at (bits 0 to 10) and marks (0x0800: the chain runs against the stretch as it was walked, 0x1000: the way to the next place goes one way only, 0x2000: the walk swam here, 0x4000: the chain's end) |

The size is 40 + 8 x junctions + 4 x join rows + 12 x places bytes. A plan holds the junctions and the joins in one block
of 18 bytes a junction, 4 a join row, a buffer of 4092 bytes, through which it reads the places once, a piece a frame,
and 4344 bytes of its own: the places near both spots, the other way's points, the answer. A table whose block would take
more than 128 KB is refused, by the build first.

**The plan** (`engine/aga/src/aw_roadplan.h`) goes from one spot to another over the roads. While the places are read
past, it keeps the nearest place of each road round both spots, within 8192 units; then it searches the junctions, 64 a
frame, for the cheapest way between them. Both that way and the one the walk would take without the roads are priced by
the same rule:

- A unit over ground a walk has passed counts 1.
- A unit over ground no walk has passed counts 2.5: the way to the first place, the way from the last one, and every part
  of the other way that is not beside a road (within 128 units, on its floor, in a direction it may be taken). A bridge
  over the other way is not its floor, however few points that way is known by.
- A join counts its length and 256 more.

The roads are taken only when they are the cheaper. So a long way round is taken where the straight way is unknown
ground, and not where walks have passed the shorter way too. A way that goes one way only is never taken against it. What
a walk finds shut, a piece of road, a join, the way to a road or the way from it to the target, is left out of its next
plan in the direction it was walked; the other direction stays open.

**Who asks for a plan** (`engine/aga/src/aw_interact.c`): `dbg goto` and `dbg interact` with the word `path`, once a run,
at the first plan, when the target is in the open world and more than 2048 units away. A run that has its points given (a
waypoint file, `dbg goto route`) does not ask, nor one that may teleport. The other way in the comparison is the path
grid's route from here to the target. The player stands with the keys let go while the plan is searched, a few frames to a
few dozen, and the run's clocks do not count them. The block is asked for in one piece and given back before the walk goes
on. Both tables are opened and checked once, in the frame the run asks in, and stay open for the plans and ground checks
that follow each other; what a plan or a check reads of them is checked again as it is read.

A fight, a window, the player's death and any load throw a plan or a ground check away at once: its block, the search's and
both files are given back, and the log counts what is still held (`goto: roads: a fight: the ground check is thrown away, 0
blocks and 0 files of it still held: ...`). A load counts too when it ends in the same scene while the player lay knocked
down or a message box was up. After a fight or such a load it is made anew from where the player stands then, at most 6 plans
a run; a window, his death and another scene are the walk's own to answer, as without the roads.

Whatever says no leaves the run as it was without the roads, and the log says which it was: a table that is missing,
older, newer or damaged (once a session), no free block of that size, no plan within 600 frames, no road that leads there,
or a way that is not the cheaper.

**The ground check.** Of a way over the roads only what a walk went in that direction is known to be open. All the rest is
looked at on the collision loaded now, before anyone walks there, in the direction it will be gone: the way to the road, a
road against its walk, the few units where one walk of a road ended and another goes on, a join, and the way from the road
to the target. It goes from sample to sample as the walks stood there, not from the place rows' rounded spots. The player's
own box is taken along the line in steps of 32 units by the rules of the local route (its step, its slopes, its ledges), and
at each place it must stand on that place's floor, so the street under a bridge does not lead onto it. Where the straight
line is shut, the local route's search looks for a way round that is no longer than what the plan paid for the piece.
That search ends up to 24 units beside the place it was asked for, which can be the wrong side of a wall, so its end is not
taken for the place: what is left is judged like the rest of the line and counts for the length. Where that is shut, the same
search goes on to another end. The whole way round is looked at for ledges.

- **Open:** the next piece is looked at.
- **Shut:** that piece is refused in that direction alone, and the way is planned again without it, at most 6 plans a run.
  After the last one the run goes on as without the roads.
- **Neither:** the check ends where it cannot tell. The ground is not loaded yet, under a step or where a ledge is looked for;
  the end is further than one search reaches; or the search used all its probes before it had been everywhere it could go,
  which is the rule for a target that is walled in on open ground. The log says which it was and how far the way is open.
  What lies past it is not taken for open, and it is not refused.

The check begins no step after its 16th probe in a frame. A step begun before that is judged whole, so a frame takes 41 at
most; 27 was the most on 772 ways through Balmora. The player stands with the keys let go meanwhile, and all the checks of
one run together take at most 1800 frames: the last of them ends the check it falls in, and no plan is begun after it. When a
check ends the log says how many bytes it held and exec's largest free block before it, at the least and now (`goto: roads:
the check held ...`); all it held is given back before the walk goes on.

**The routes by name.** With `dbg goto roads names on` a plan that takes the roads also says which of the drawn routes it
put together, before its ground is checked:

```text
goto: roads: the routes of that way, in order: 8 to the first road; balmora_to_suran_walk 1 to 27, as walked, 32821 long;
a join, 187 long; seyda_neen_to_caius_co 114 to 64, against its walk, 36506 long; a join, 57 long;
seyda_neen_to_pelagi_2 58 to 62, as walked, 3818 long; 8 from there to the target (the points of each route's file; the
original's units)
```

Each part is one route in one direction: the points of its file it runs between, and whether its walk went that way or the
other. The points name whole legs; the way may begin or end between two of them. A line that holds no more ends in `it goes
on`, and the next one takes it up. The names are read a piece a frame while the player stands (25 frames at most on 190
ways over the roads of this version), in the ground check's own block, and count for none of its frames. It is off by
default and never saved; `dbg goto roads` says how it is set.

**The tables.** `dbg goto roads` also opens both tables while no run is on and holds them against each other: `goto: roads: the
tables belong together: ...`, with what they hold, or why there is none to plan over (one is missing, older, newer, damaged, or the
roads were made from another stretches table). A run that finds none asks no more until the game is started again; asked by hand,
the new answer counts for the runs after it.

**A checked way is not a walked one.** The walk does not take the way over the roads by itself yet: a run goes on as without
them, unless it is stuck (below). So the check's lines speak of the ground alone, `goto: roads: checked on the ground, not walked: all of it, ...`, and only
the run's done line says whether the player arrived.

**From nearer by.** The ground is loaded only round the player, and one search reaches about 480 of this map's units, so a
long way cannot be checked whole from its start. The engine can go on with the check where the walk comes to the end of what
was found open (`RD_FOLLOW` in `aw_interact.c`). That is switched off until the walk goes over the roads, and costs nothing
meanwhile. Switched on, it goes on with the piece it ended in, a search from where the player stands over the widest lattice:

- A road, from the last place before the ground was not loaded.
- A join, or the way from the road to the target, from where it begins.
- A way to a road or to the target that is further than a search reaches, in parts: as far as the straight line is open on
  the ground loaded, or as far as a search over the widest lattice comes nearer to it. Every step of a part is judged like
  all others. All the parts together may be no longer than the plan paid for that way. Only the last part to the target may
  be longer, when it begins so near that no roads would be asked for from there.

It goes on only where the player stands at that place, on its floor, in the same scene, with the keys his. A check that ends
where he stands already is the last one, and the 1800 frames count all the checks of the run. Too long a way made of parts
is not known to be shut, so it is not refused.

On the ground of a built release, with the player set down at the end of each part, 772 ways through Balmora were checked
like this with the ground loaded 400 units round him: 579 were open to the target, 60 took all the frames, 56 ended at
ground that was not loaded from there either, 53 were cheaper without the roads, 12 were refused on every plan, and at 12
the start was not free. The player stood 254 frames a run in the median and about 1000 at one place at the most.

**A stuck walk.** With `dbg goto roads stuck on` a walk with the word `path` that would end outdoors `blocked`, or
`not reached` because of a ledge on the straight way to its point or because its point is on another floor, goes to the
nearest road first, and on over the roads (THE STUCK WALK in `aw_interact.c`). It is off by default and never saved. A run
that has its points given (a waypoint file has its own way back onto its route), one that may teleport, one whose target is
in a room and one that ends for any other reason end as before.

1. The plan begins at the nearest place from which the roads lead on, not at the one that makes the whole way cheapest, and
   it weighs no other way: that is the one he is stuck on. The roads lead on when they can be left 128 units nearer to the
   target, or more, than where he stands. That is measured on the level: from right over or right under the target no road
   leads on. Places within 2048 units come first.
2. Its ground is checked as above: first the way to the road, over all three lattices of a local route and however long the
   way round is. A road that cannot be reached is left out, and the next nearest place is tried, those beside it last. So one
   search of a local route (about 480 of this map's units) is as far as a road may be. The stalls remembered from before he
   was stuck shut the steps from where he stands for every search, so they are put aside until he is no longer stuck. A
   stall on the way to a road counts.
3. The player walks what is open with his own keys: to the road, along the walks' own samples, over the joins, over map
   borders too. Where the ground was not loaded the check goes on from there, and the walk after it. A road that is not gone
   as its walk went can be open by a way round only. There he looks 24 of this map's units ahead, and where that is shut he
   takes a local route to the road's next place, and goes on along the road from there.
4. What stops him on a road is left out from that leg on, in that direction, and the way is planned again from where he
   stands. A fight is waited for as on a validated stretch.
5. At the end of the last road the way to the target is planned as for every walk. Stuck again, that end is left out.

```text
goto: roads: stuck (time 1 of 6 a run): no way to the target from -15277 -12839: to the nearest road that passed in play and
leads to the target; at -3819 -3210
goto: roads: stuck: from the nearest road that leads there: 7931 long over them, 1758 of it where no walk passed, 6173 along
roads against their walks, 0 joins, 55 to the first and 1703 from the last (the original's units, 17 frames)
goto: roads: stuck: to the road balmora_centre_to_caiu, 62 from him, at local -3819 -3194 127 (the way there checked on the
ground, not walked yet), then 1223 along it against its walk (checked on the ground, not walked that way yet) (the original's
units)
goto: roads: stuck no more: the last road's end, 6173 gone over them so far (the original's units): the way to the target
planned from here; at -5047 -3444
```

It is bounded for the whole run: 6 times stuck, 12 plans (6 of them at most with no leg walked between), 3600 frames of
checks, 16 pieces left out and 12 ways round along the roads. Nothing he walks gives any of it back. After that, or where no
road can be reached, the run ends once, as it would have ended without the roads: `blocked` or `not reached`, with its own
words first, then `roads: none that he can reach leads there` and what was used up. Where he does not stand free himself no
way can be checked, and it ends at once. The done line names the times he was stuck and how far he went over the roads, and
calls such a run waypoint-assisted. While he walks, no plan, no check and no open file is kept.

When the map is loaded anew while a fight or the rest after it holds him, he no longer stands where he walked. The way he was
on is dropped before he takes a step of it, nothing more of it is counted, and once he is let go the way is planned again from
where he stands. Over a map border the same way goes on in the next map.

Measured on the host, on the ground of a built release, the ground loaded 350 units round him: 57 walks from places taken at
random, 150 to 1800 units beside a road, where he stands free, each with a target 3500 to 15,000 units off. None of them was
stuck in the game: each was told at its start that it is stuck. So the numbers say how often the nearest road is found and
followed to its end, not how often a stuck walk is helped. 47 came to the end of the last road. Of the other 10, 8 found no
way to any of the six places they tried, for 1 no road leads to the target, and 1 was stopped on every road it came to. The
47 stood 694 frames in the median while they planned and checked, 1518 at the most; one that reached no road stood 3467.
That is the engine's own plan, check, search and follow, with a stand-in for the player's movement that slides along what it
meets; the way from the last road to the target was not walked in it.

What a check on the built ground leaves out: people, creatures, doors and fights, and the changing length of the game's
frames; where every frame is given the same length, a step that failed once fails the same way for ever, so such a check
calls walks blocked that the game walks. Eight starts near Molag Mar it had called blocked were all walked to their target
in the game with the switch off. No walk that was blocked in the game has been shown to be helped by the roads yet.

**The line at the run's end.** A run that planned over the roads says, before its done line, what was planned beside what was
walked: `goto: roads: at the run's end: 2 plans, 1 piece refused, 1 of them join; the last plan: over the roads, 4772 long
over them, 792 of it where no walk passed, ...; walked since, not over the roads: 4210`. The length walked is counted from
the last plan on, on the level as the plan's lengths are, over map borders too; a teleport is left out. It is the measure
the weight of ground no walk passed (2.5 for now) is to be judged by, and it changes nothing of the run.

## Trying a route in a playtest

`python3 tools/waypoint_presets.py try FILE [--start START] [--saves DIR] [--place X Y Z] [--how walk|run] [--no-path]
[--assist] [--out SESSION]`
writes a test-harness session that walks one route once: a file of the library or a path to one (a route just drawn).
The session carries the file, switches the trail on, walks the route by run over the path grid, waits up to 30 minutes
for its done line (the harness's own wait for a console line after a mark) and switches the trail off:

```text
awpoint waypoints/NAME N
(the file's N lines)
until loaded 180
cmd dbg writemap on NAME
mark
cmd dbg goto waypoint NAME run path
saw 1800 goto: done
cmd dbg writemap off
```

A session's own steps wait for a console line with `mark` and `saw SECONDS TEXT`; `waitfor line "TEXT" timeout S`
is a step of a macro or a batch, which the game runs, and at a session's top level it is refused.

START is a library entry's start form (`map ID`, `save NAME from ENTRY` or `save file NAME from ENTRY` with the saves
folder of a run of ENTRY, `in-play`); the walk starts where the player stands, so the start must put him at the
route's first point. When no save stands there, `--place X Y Z` (the debug HUD's global, Z the floor under the
feet) adds `dbg tp X Y Z` after the start: a setup step, said in the session's head, never part of the walk, which
never teleports. `--assist` adds the declared debug help of a route walk (below, **Walked with debug help**).
`python3 tools/waypoint_presets.py walks RUN` then reads the walk from the run's console log.

## From a drawn route to a verified one

A route drawn on the Toolkit's map goes through four states, each written by a tool, never by hand:

1. **Drawn.** The map page saves it into its inbox: `saved/` with its index line, or `examples/` and `paths/` as it
   was drawn ([The Map's inbox](TOOLKIT_MAP.md#the-maps-inbox)). The map shows it as waiting.
2. **Checked.** Its points are read against the map (the crossing check, the heights under a deck, the steep legs:
   `saved/checks.txt`) and put right where needed, in a checked copy that replaces the drawn line.
   `python3 tools/route_walks.py checked SAVED ID --item examples/NAME.awpoint --note TEXT`, or
   `... checked SAVED --copy FILE --title TITLE --replaces ID ...` to write the copy and its index line in the same
   step, writes the finishing record beside the route, beside the route it replaces and beside the item it came from.
   The map shows them as finished, NOT VERIFIED.
3. **Walked.** `python3 tools/route_walks.py batch SAVED --out DIR` writes one test-harness session for every route that
   no other index line replaces, and `DIR/walks-batch.txt`, the list to launch them from (the session, the start, the
   setup place, the points, the length, the expected time at a new character's pace and the session's wait). A
   session starts where the route does: from a kept save of the macro library that stands at its first point
   (`--saves ENTRY=DIR`), else the map of the town that holds its first point (or the debug start's), then `dbg tp`
   to the first point, a setup step said in the session's head. A route whose file the game refuses, or a route in a
   room, gets no session: the list names it and why. Each session is run with `tools/engine_smoke.py --script SESSION
   --map MAP` on the image under test.
   With `--map MAP` (a game map, [the Toolkit map](TOOLKIT_MAP.md)) each start is first checked on the map, before
   any walk: the surface the route's first point is walked on (a deck under it, read from the deck's collision, else
   the land, or the water over it) against where the start puts the player (the `dbg tp` lands on the first floor at
   or below its height; a save stands where it was made). A start more than a step (34 units) under or over that
   surface gets no session, and the list says both heights and what they are, for example "the start lands on the
   land at Z 435 (dbg tp to Z 499), 650 under the first point's surface, building ref 41510
   ex_hlaalu_striderport_01 at Z 1085: more than a step (34)". `python3 tools/route_walks.py start FILE ... --map MAP`
   makes the same check for route files alone (exit 1 when one is refused). The first point is walked at the Z its
   `# deck:` line carries when it has one, and the `dbg tp` goes 64 over that Z. `python3 tools/route_walks.py decks
   FILE --out COPY --map MAP` writes a copy of a route drawn before the map knew its decks, with a `# deck:` line
   after each point at the land or the water under a deck, steps or stairs: the object and the Z of its walking
   surface there (on the level nearest the point before, never simply the highest; the first point on the deck's
   main level; steps and stairs on their tread). The file as drawn, and the file the Map page saves with its
   `# deck:` lines, are never changed. In the copy, the point's own line stays as drawn, except the walked copy's
   height of a point on a measured deck: a point whose `# deck:` line names an object whose walking surface this map
   has read, at a level of it within a unit, gets that Z in its own line, X and Y as drawn, and its Z as drawn in a
   `# drawn z Z` line after it, so the walk arrives on the platform, the stair and the landing it climbs, never on
   the land under them (a `# heights:` comment before the place counts them, and the output names each point with
   both heights). The walk record of that copy lists those points: "its Z from the measured walking surface at
   points 1-6". The heights come only from a walking surface the map has read from the object's collision:
   `start`, `decks` and `batch` refuse a map made before tools/game_map.py version 8 (exit 2, naming the map and its
   version), and a point on an object whose walking surface the map has not read is said **UNMEASURED** (exit 1):
   no height is given for it, never the object's top (the silt strider port's top is 1095, its platform 1085) nor
   the land under it.
   **Every bridge is walked in a straight line along its deck.** In the same copy, the route's consecutive points
   on one bridge (a deck whose record says bridge, or a Vivec bridge piece; never a platform, a dock or a strider's
   port) are one bridge stretch, and their lines are replaced by one straight leg: a `# bridge: KIND ref N RECORD;
   drawn points A-B walked as one straight leg on its deck, Z ZA to ZB` line and two points, where the route comes
   onto the deck and where it leaves it (on the line along the deck when the route runs within 30 degrees of it,
   16 units inside its ends), each at the deck's height there with its `# deck:` line. Every 16 units of the leg is
   checked to stand on the deck, with no rise between two of them that a step does not make. A stretch the straight
   line cannot keep to (a deck that turns, one point of it with a NOTE, a node or a USE) is kept as drawn, with a
   `# bridge: ...; drawn points A-B kept as drawn: WHY` line. The output names each stretch, its entry and exit. The
   engine passes these comment lines by: the leg is walked by the walk's usual way between two points, so the
   straight line is what the file asks for, not yet a mode of the walk itself.
4. **Verified.** `python3 tools/route_walks.py walked SAVED RUN ...` reads the finished runs' console logs and adds one
   record a walk to `saved/walks.txt`: **passed** when it reached its last point (and its FIND) with nothing standing
   in for the player; **failed** at point N, with the place it ended at; **intervened** when anything between the walk's
   start line and its done line stood in for the player (a teleport, `dbg levitate`'s flight, the assisted lane, a
   STUCK's teleport, a debug step of the session or the console). The setup before the walk's start line never counts.
   A walk read in part or in reverse records nothing. A failed walk that stopped on a bridge stretch, or on the leg
   onto it, of the very file it walked says so first: "at the bridge KIND ref N RECORD: stopped on its deck (its
   straight leg, points A-B)" or "stopped before its deck (the leg onto it, point N)", a failure at that bridge,
   never a way round below it. A walk that ended with the player dead names what killed him, read from that run's
   console, and only on a line's evidence: the game's own killing line (the blow or the shot just before it by the
   attacker it names, else the world's damage it names, such as a fall); else the last change of his health before
   the death when that change, by its own values, took him from some health to none (a blow or a shot from the
   health the lines last read, a spell's landing by its own "health A -> B", one damage effect's second); else one
   damage effect's second printed just after the death that left him none. It says who, which attack or spell, the
   damage and over what time, his health before it, and the hostiles whose fights on him had started and not ended,
   newest last: "killed by ash_slave's Spark: shock damage 10.2 in 1.0 s, health 10.2 before; attacking:
   corprus_stalker, cliff racer, rat_blighted, ash_slave". A shot is said as a shot ("killed by archer's shot: 5.0
   health"). A later reading of his health never makes an earlier hit the kill, and a reading that disagrees with the
   health kept (a change the console did not print) drops the hit before it: one on the other side of none, however
   close (alive at 0.1 after a hit that left him none), is judged so before any allowance for the lines' rounding,
   and a landing's own "0.1 -> 0.0" is a change from some health to none. The game prints the damage effects of a
   second together, one line each in a fixed order and each with the same health left; when two or more of them left
   him none they are named together ("fire damage 1.0, shock damage 4.0 in 1.0 s, health 0.0 left"), and which of
   them ended him and his health just before it are said unconfirmed. With no evidence at all (the combat readout
   off prints none of these lines) the killing event is said unconfirmed. In both cases the record keeps what hurt
   him last by the engine's own word from the done line ("his last hurt by the engine: archer's shot, 5.0 health,
   0.0 s before"), else the last hurt the console printed, said as not shown to end him; a hurt printed before the
   readout went off is never named the kill. Only the last life counts: the death is the walk's own, between its
   start line and the next walk's (a console that ends at the done line has none after it: the done line stands for
   it); an earlier death clears the fights, the health, and the spells cast and landed before it, and a damage second
   printed just after it (the dead body's, with no health left, before the next walk starts) stays with that death,
   never the next life's kill. Two walks of one route that print the same done line (the file changed between them)
   are each read at their own done line's place in the console. A death in a walk with god mode declared says so as
   a fault of its own. The record's 400 characters hold whole items only, never one cut in two. Reserved first: the
   kill's shortest words with his last hurt, and that fault; the debug help item beside them, said in fewer whole
   entries when it must be, god mode named and the count of the rest given ("... "dbg god on" (god), "dbg maxstats"
   (set-stats) and 4 more"). Then, as room runs short, the kill's wording is said shorter, the attackers go (to
   none), the done line's own words are cut after a whole word to its first clauses, the measured-height note and
   the bridge stop are said shorter ("at bridge ref 77 ex_t_bridge_07: on its deck, points 2-3", "measured Z at
   points 2-3"), the kill shortest ("the kill unconfirmed: fire 1.0, shock 4.0 together in 1.0 s") with the engine's
   last hurt said shorter but whole, and only then the done line's words, other notes, the note and the bridge stop
   are left out. The kill, his last hurt and that fault are never left out or cut. The engine's done line also says
   what hurt him last ("the player died (last hurt 0.4 s before: cliff racer's blow, 2.7 health)"), on a death
   in `dbg autorest`'s fight back or while the walk holds for its rest too; what hurt him on an earlier map is
   forgotten at a new map. Up to v0.0.77-dev5 both said only that the player died. A session that ended before its walk began (its script runs the walk's `dbg goto waypoint` step, but its
   console has no start line of that walk: the map did not settle after the setup teleport, the game stopped) is
   recorded **not walked**, with the session's own reason (its report's result, cut to the first clause: "the map did
   not load and settle in 120 s"), the map it last loaded and the setup position; up to v0.0.77-dev5 such a run wrote
   nothing and the route read as never walked. It says nothing of the path: the route's verdict stays its newest
   walk's, with the session said after it. Then `checks.txt` and every finishing record are written again:
   a route is VERIFIED when its newest walk passed on the bytes its file holds now, and the records of the routes and
   items it stands for say so.

**Walked with debug help.** A route walk tests the path, not the character, so a fight or a fall on the way need not
end it. `route_walks.py batch SAVED --out DIR --assist` (and `waypoint_presets.py try ... --assist`) writes every
session with the declared debug help: one line in its head says it, and its setup steps run after the start and the
`dbg tp`, before the walk's start line, so they never count as standing in for the player:

```text
# walked with debug help: god mode, every attribute and skill 100, fightallhostiles on, smite on: it verifies the path, never the play
...
cmd dbg god on
wait 1
cmd dbg maxstats
wait 1
cmd dbg fightallhostiles on
wait 1
cmd dbg smite on
wait 1
cmd dbg writemap on NAME
mark
cmd dbg goto waypoint NAME run path
```

God mode takes no damage; `dbg maxstats` raises every attribute and skill to 100 where it stands (`dbg aw nerevarine`
is not used: it moves the player); `dbg fightallhostiles on` fights for the player
([Automated fights](COMBAT.md#automated-fights-v0073)); `dbg smite on` kills at once, by the game's own death, every
actor that fights the player within 2048 units. `walks-batch.txt` says whether its sessions carry the help.

`route_walks.py walked` reads the help from the session the run ran (its `script.txt`), never from an option typed
when the walk is read back: the head's line, and any debug help set up before the walk that the head does not declare
(a step the macro checker counts as a shortcut, the start's teleport apart, or a fight played for the player), each
such step named, within 200 characters by whole entries (the count of those left out given: "and 3 more"), an entry
naming god mode kept to the last. The walk record carries it in its why field (the walk record format is unchanged),
as one item: `walked with debug help: WORDS: it verifies the path, never the play`. A walk with it that passes makes
the route VERIFIED as a path, and `checks.txt`, the finishing records and the Map say "passed with debug help" and
name it; a failed or intervened walk names it beside its reason (in fewer whole entries when the record must keep
its death's words beside it). It never verifies the play: the main quest's played runs use no debug help of any kind.

Whether `dbg fightallhostiles` takes the walker off its route: it does not. Both write the player's movement each
frame, the fight first (the keys it holds, its view turned toward its target) and the walk after it (the command it
sends: its own speed forward, its own facing), so the walk's movement and facing are the ones sent; only a frame in
which the walk counts a point reached and sends nothing of its own lets the fight's keys through for that frame. A
fight's swing still goes out (the walk never touches the attack button), but toward where the walk faces; its
approach never closes, so its target ends as not reached after ten seconds, and with `on` it picks the next. While a stalled walk's recovery holds for a
fight, the walk sends no movement and leaves the facing alone, so the fight can turn and strike an enemy in reach but
cannot walk to one. A run shows it as the fight's "not reached" lines between the walk's point lines, its trace line
each second with a gap that does not close, and a trail that stays on the route. `dbg smite`, which acts before the
fight in the same frame, kills an enemy in its radius before the fight takes it on.

## The road network

The routes saved on the Toolkit map page are pieces of road: one from a town to a crossroads, the next from there to a
camp. `tools/route_network.py` joins every route of a saved folder that no other line of its index replaces into one
network, and plans a walk between two places over it as one waypoint file.

| Command | What it does |
|---|---|
| `python3 tools/route_network.py report SAVED` | The groups of routes joined together with the places at their ends, every join (a run of joins along a road two routes share on one line), the joins not made and why, the near misses (a route end within 2048 units of a route it does not join: where a link may be missing), the one-way legs, and the lone pieces (routes that join nothing) |
| `python3 tools/route_network.py plan SAVED FROM TO [--out FILE]` | The shortest walk from FROM to TO: its pieces, the stretches it leaves out, the route check of the planned file, and the file itself (into FILE with `--out`) |
| `python3 tools/route_network.py build SAVED [--out FILE]` | The counts (routes, points, joins, groups), and with `--out` the whole network as one file |

Each takes `--map MAP`, the game map folder the map page draws from (`tools/game_map.py make`): with it, the joins are
checked against the placed objects and the route ends are also named by the map's places. `--join UNITS` sets the join
distance. Exit 0 is done; 1 a plan with no walk between the two places (it names the group each place is in); 2 a
folder without an index, an unknown place (the known ones are listed) or a map folder that is not a map.

How the routes join:

- Two routes in the same place (outside, or the same room) join where a point of one lies within 256 units (level
  distance) of a point of the other; when no point of the other is that near, within 256 units of one of its legs, and
  a point is put on that leg where it comes nearest. Two legs that cross where the routes have no join near are joined
  where they cross. 256 units are two squares of the land's height grid: the gaps between one route's end and the
  next route's start measured 41 to 205 units, the gaps across a town wall or a gate more than 300.
- A join is a leg nobody drew, so it is made only where a walker can take it: a rise of at most a step (34 units), or
  a slope no steeper than 30 degrees, the line above which the route check lists a leg as steep. A drawn point's
  height is its own. A point put on a leg takes, with the map, the ground's height there (or the water's surface over
  it) when its leg is drawn on the ground at both ends and the spot is on no deck; otherwise it stands for the range of
  its leg's two heights. The report says which height each such point was judged by.
- A join that climbs more than a step is not made where the one road lies over the other: where, up to 512 units along
  both from the join, the two come within 128 units of each other, more than a step apart in height and more steeply than
  can be walked. A line from a bridge to the road under it, drawn long enough, is a gentle slope through the air. This is
  the rule of [the roads](#the-roads) in the game's own table, asked of the same code, with the map or without. Between
  two points of a long leg the heights are those of the paragraph above, so a leg whose height there is not known refuses
  nothing.
- With the map, a join is not made when it runs into a placed object (a wall, a gate, a building, stairs from the side),
  when one of its points lies on the ground under a deck and the other more than a step higher, or when two legs cross
  on a deck (which of them is on it is not known).
- A route is walked as drawn and backwards, except a leg that walked backwards would climb steeper than the engine's
  walk limit (46.4 degrees): that leg goes one way.

A route's first point is named by its index line's `from`, its last by its `to`; with the map also by the named place
whose cells hold it, and a route that ends at a door by the place the door leads to. FROM and TO are such a name,
whole or the part before a comma or a bracket (`Vivec` finds `Vivec, Hlaalu`), case and punctuation not counted, or a
route: `r005` is its first point as a start and its last point as an end, `r005:12` its point 12. A route end that both
places name is walked to, never from.

The plan is the shortest walk by level distance from any route end of FROM to any route end of TO. Each change of route
counts 256 units more in the search, so the walk changes route only where that saves more than a join's reach, never
zigzagging between two routes drawn along one road; the units printed are the walk's own. The planned file is a
waypoint file like any other: the title `FROM to TO (planned)`, then a head that names its pieces in the order walked,

```text
# pieces: r005 1-118, r007 2-18, r008 1-15, r009 1-99
```

each a route and its points (`18-2` walked backwards, `33.42` a point put on leg 33, 42 % along it; a long list goes on
in `# pieces+` lines), then its `# cut:` lines, its ends and how it was made, and the points with their notes. The last
route's `FIND` comes last when the walk ends at that route's own end. A cut is a stretch the walk leaves out where two
routes drawn along one road in opposite ways meet, a way into a camp and the next route's way back out of it: the
line names both stretches, their units and the place they lead to, and the routes themselves still walk there. The
planned file gets the route check of a saved route (steep legs; with the map, what the legs cross), and like every
drawn route it is not verified until a walk in the game has passed it.

The network file (`build --out`, format `aw-route-network-1`) holds the rules it was built by, the routes, every point
of the network (its route, its point number, X, Y and Z, and the places it is named by), every leg in each way it is
walked with its units and its cost in the search (a join's units plus 256), the joins, the joins not made and the
groups.

## Planned walks: walker v1 and v2

`tools/walk_route.py` plans a walk over the open world on a build's standing collision: the points that a macro's
`seg_road_point` calls walk. The map page's Plan button uses the same planner (`tools/map_route_check.py`), with the
walker picked in the Walker box beside it ([the Map page](TOOLKIT_MAP.md)). The planner
has two walkers, and every output names the one that planned it: a `# walker: v2` line before the macro's calls, and a
`walker` field in the map page's answer.

| Walker | How it chooses |
|---|---|
| v2 (the default) | It prefers room round the player. Each point of the planner's grid knows how far it is, up to 160 units, to the edge of valid movement: a wall, a rock, a stair's side, ground too steep, a drop, or water that is not swum. Each floor keeps its own room, so a wall under a bridge does not count against the bridge's deck. The edge of the planned area and missing collision count as unknown, not as walls. A unit walked with no room costs three times a unit in the open, falling smoothly to no extra cost at 160 units; this holds on a path grid link too. The search, the straightening of the found way and the splits made for the engine's own route rules all use this one cost. A straight line replaces the found way only when it is walkable and costs no more, so a way kept clear of a building is never straightened back along its wall. A narrow door or passage stays walkable, at its cost. |
| v1 | The planner as it was before: a fixed extra cost next to a blocked point, and a straightened line kept off points next to a blocked one. It is kept for comparing routes. |

Choose with `--walker v1` or `--walker v2` on `tools/walk_route.py`, or with `"walker": "v1"` in a map page route check
request; without either, v2 plans. `walk_route.py` also prints a `measure:` line for the planned walk, and with
`--compare` the same for the hand-drawn points. It gives the walk's length, its cost, the least and the mean room along
it, the units walked with less than 32 and less than 64 units of room, the units walked by unknown ground, and the units
climbed and dropped. Every walk is measured the v2 way, whichever walker planned it, so two walks compare on one scale.
The starting values (160 units, three times the cost at no room, the fall-off by the square) are still to be tried in
play.

## Linking the routes

Three tools join the saved routes into one network from what was walked, not only from what was drawn. Each keeps the
drawing, the walked evidence and the verdict apart: a route is verified only when a walk in the game passed it whole,
and a link between two routes only when its own walk passed.

| Command | What it does |
|---|---|
| `python3 tools/route_spans.py SAVED RUN ... [--out FILE] [--samples]` | The walked evidence, span by span: what the player walked between two points a walk credited, read from the runs' console logs. A failed walk keeps every span before the point it failed at, and the way it walked toward that point. Each span is graded validated, assisted (god mode or the fight helper was on) or uncertain (a gap in the trail, a jump, a load that was not a map border), with its direction and its footsteps (`--samples`). A run read twice adds nothing. |
| `python3 tools/route_stitch.py SAVED [--spans FILE] [--out FILE]` | The junctions along whole legs, not only at the route ends: crossings, ends, near passes, two routes along one road (an overlap, or a parallel pair), points two routes share. Each contact says whether its two sides are on one layer or one over the other (a bridge over a road: never joined), and which side has walked evidence. Two graphs side by side: the candidate one, where every contact on one layer joins its routes into a group, and the verified one, where only the walks join routes (two validated walks that met at one spot at one height, by direction). Between two groups of either, the nearest points within 2048 units are gaps; only the verified graph's gaps say a connector is still needed. |
| `python3 tools/route_links.py SAVED --stitch FILE --spans FILE --world BUILD --data-files DIR --queue DIR [--out FILE]` | Each contact and gap, in each direction, as a short walk from the incoming route onto the outgoing one, checked on the build's collision, and the ones to walk in the game written as a queue of waypoint files. |
| `python3 tools/route_samples.py select SPANS [--out FILE]`, `... near FILE X Y Z [--owed X Y Z]` | The walked samples that feed the recovery's network (docs/ROUTE_RECOVERY.md): the stretches validated walks passed, one walk per leg, the newest, samples at least 64 units apart with each credited point kept, by exterior cell, with their counts and sizes; assisted walks apart. `near` lists the stretches a stalled walk could join round a place, best first, and why the others were passed over (another floor, a stretch that ends there). |
| `python3 tools/route_stretch_lut.py digest --spans SPANS --saved DIR --out config/route-stretches-walks.json`, `... write --digest FILE --out route-stretches.lut [--report FILE]`, `... check FILE` | The validated stretches table the recovery reads (`id1/route-stretches.lut`, version 1, `engine/aga/src/aw_routenet.h`): each stretch one leg of a route as the newest validated walk walked it, by exterior cell, a route named by its stem and its points (docs/ROUTE_RECOVERY.md). `digest` writes the repository's evidence, the kept legs only, which the image builds the table from; `check` makes the reader's checks and names a refusal by the reader's code. A stem over 39 bytes, a walked file the saved routes do not hold, a route whose points have changed since the walk and a leg too short to keep are left out with the reason. |
| `python3 tools/route_road_lut.py write --stretches route-stretches.lut --out route-roads.lut [--report FILE]`, `... check FILE --stretches route-stretches.lut [--json]` | The roads table (`id1/route-roads.lut`, version 1, `engine/aga/src/aw_roadplan.h`): the stretches joined into one graph ([The roads](#the-roads)). `write` prints its places, junctions and joins, how many groups the roads fall into and what one plan takes; `check` makes the reader's checks, then compares every place, length, one-way mark and join with the stretches table. |

A contact the drawing finds is only a candidate. The verified graph takes what the walks showed: each run of one
walk's validated spans (never assisted) is a trace of the places the player walked through, in the walk's order,
the spot where the session placed him left out. Two traces of two routes meet where they come within 64 units of each
other at heights a step apart; the meeting verifies the way from one route to the other when the first walk came at
least 64 units into the spot and the second went at least 64 units on from it, so a walk that ended there verifies
nothing onward, and a walk in one direction never verifies the other. The gaps between the verified groups include
the drawn contacts (each one then a connector still to be walked); a gap inside one candidate group is one the drawing
hid. The connectors still needed are the fewest of those gaps, on one layer and nearest first, that join every
verified group they can reach.

A link's walk starts on the incoming route at least 512 units before the contact, at the first point a validated walk
reached (looked for up to 2048 units back; when none is there, the walk says it starts on drawn points only), passes
the contact and goes on along the outgoing route as far. A route is walked in its drawn direction, except where the
contact is at its first point (walked back to it) or at its last (walked back from it); no walk in the drawn
direction counts for a stretch walked back.

Every stretch of that walk that no validated span covers is checked: the stretches touching the contact, the join of
a gap, and every leg never walked. Assisted walks count apart and do not stand in for a validated one.

1. The straight line, on the standing collision the planner walks (steps, rises, walls), from the place the player
   actually stood at the contact where a walk passed it, else from the drawn point.
2. When the straight line stops, walker v2 plans a way round between its ends; its points go into the walk, each
   marked as generated.
3. The engine's own local route search walks each stretch over the same collision, with the ground loaded round the
   player as the game loads it, until it is within the engine's own arrival window of the point (1.2 times the
   player's half width, at least 8 units on the map's scale).

Ground with no collision baked, no land under it, or outside the planned area is unknown, never a pass; the distances
the junctions were looked for within are never used as an arrival window. The checks are themselves checked against
the game: the stretches of a queued walk that a validated walk already passed are checked too, and where the checks
find no way on a stretch the game was walked along (or on the turn onto a leg a walk passed), the collision model
disagrees with play there and its failures on that walk count as unknown. A direction is "failed offline" when a
stretch has no way or the engine's search does not reach its end and the model agrees with every walked stretch it
was asked about, "unknown" when ground was not read or the model disagreed with a walk, and "offline-checked"
otherwise. None of these is a walk.

The queue, in its order: the gaps first (per pair of groups the shortest, the nearer stage first, then the gap that
joins more routes), then the crossings and overlaps where a side has no walked evidence, one per pair of routes and
direction, the one nearest a validated span first; a direction that failed offline gives way to the next contact of
its pair; then the connectors the verified graph still needs, each direction the queue does not walk yet between
those two routes, whatever its offline verdict (a route that begins on another is walked from where the session
placed the player, so its own walk never shows the way onto it). Each entry is a waypoint file with an index line (`index.txt`, the saved folder's format), so
`tools/route_walks.py batch` makes a session for each, and `queue.txt` lists the contact, the direction, the verdict
and what an entry waits for (`--waiting CONTACT=ITEM`, for example a gate that opens by a switch). The walks are
`q001`, `q002` and on in `queue.txt` and the links file; the index gives each an id from `r900001` up (the
`index_id` column beside it), and a walk record of such an id is never credited in a folder of the map's routes.

The links file (`--out`, format `aw-route-links-1`) holds every direction with its walk and its checks, the queue, the
missing connections (for the groups no gap joins: the shortest set of connections that would join them all, with the
two nearest points and their places; no route is made for them), the contacts on another layer, and the rows for the
map's overlay: drawn (a saved route), generated (a line the tool planned), awaiting a walk (a queued link), alternate
(a link not queued), failed (failed offline, or its walk failed) and selected (a queued link whose walk passed, read
from the queue folder's `walks.txt` once `tools/route_walks.py walked` has written it).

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
