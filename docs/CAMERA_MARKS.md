# Camera marks

_Last updated with AmiWind v0.0.79-dev2 (1 January 2027)._

<!-- contents start -->
## Contents

- [What a recall does](#what-a-recall-does)
- [The marks files](#the-marks-files)
- [Marks from the bug register](#marks-from-the-bug-register)
- [In scripts](#in-scripts)
- [Orbit](#orbit)
- [Pan](#pan)
- [Track](#track)
- [Pan and track together](#pan-and-track-together)
- [Fight](#fight)
- [Debug marks](#debug-marks)
- [Face tracking](#face-tracking)

<!-- contents end -->

A camera mark is a named shot: the map (or the original Morrowind position), the position, heading and pitch, the
time of day, the headlamp and the fog distance. One console command saves the shot you are looking at, another
brings you back to exactly that shot, so speed measurements, bug reports and before/after screenshots can name a
mark instead of repeating coordinates.

The commands live under `dbg cam`; `dbg mark` and `dbg recall` are the numbered [debug marks](#debug-marks), places
to return to without a camera shot's time, headlamp and fog:

| Command | What it does |
| --- | --- |
| `dbg cam mark NAME` | saves the current shot as a private mark (replaces a private mark of that name) |
| `dbg cam recall NAME` | restores a public or a private mark |
| `dbg cam list` | lists the public marks, then the private ones |

`NAME` is 1 to 31 letters, digits, `_`, `-` or `.`; names are matched without regard to case. A private mark cannot
take the name of a public one.

The same command moves the camera for clips and demo reels: [`dbg cam orbit`](#orbit) circles something,
[`dbg cam pan`](#pan) turns the view through a smooth pan from where it is, [`dbg cam track`](#track) glides it
along a line or to a mark, and [`dbg cam fight`](#fight) watches a fight from outside while the player plays on. The
game's own idle camera, the vanity camera (`dbg vanitycamera`, see
[THIRD_PERSON.md](THIRD_PERSON.md)), circles the player.

## What a recall does

In this order, as the benchmark method does it by hand:

1. With a time in the mark: the day/night cycle is switched off (the clock is held) and the clock set to that time
   (`dbg daynightcycle off`, `dbg set time HHMM`).
2. The headlamp on or off (`dbg headlamp`), and the fog/draw distance (`dbg fog distance`), when the mark gives them.
3. The travel:
   - a mark in original Morrowind coordinates travels as `dbg tp X Y` (or `dbg tp X Y Z`) does: the same map
     choice, the same arrival placement on the ground, the same checks. The heading and pitch are applied once the
     map has loaded. Recalling it again while you are already there (on that map, within 48 units) only sets the
     view again, which is what `aw_aim` after the arrival did in the benchmark method;
   - a mark on a map places the camera exactly at that point in noclip: at once on the current map (nothing is
     touched: no door, trigger or pick-up fires), or after loading that map through the same map load as
     `dbg tp`.

A recall is a debug teleport, nothing more: it does not detach the player from the world. The planned camera modes
(docs/history/plans/PLAN-v0.0.42.md 1.2c) add that (no enemy notices, no triggers) and will take marks by name.

## The marks files

| File | Who writes it | Holds |
| --- | --- | --- |
| `config/camera-marks.txt` in the repository, `camera-marks.txt` in the game data | the project | the ten emulator benchmark cameras (`bm1` to `bm5` in Balmora, `sn1` to `sn5` in Seyda Neen, as in [HARDWARE-BENCHMARK.md](HARDWARE-BENCHMARK.md#frame-time-in-the-game)) and bug-evidence spots (`vivec-palace`) |
| `saves/camera-marks.txt` in the game folder | `dbg cam mark` | your own marks |

The builder copies the public file onto the boot disk with the debug command catalogue and refuses a file that
does not pass the check below. Both files have the same format, plain ASCII with LF line ends, at most 16384 bytes:

```
AWCM1
# name|place|position|yaw pitch|time|headlamp|fog|note
bm1|global|-20088 -14638|113 -3|1200|off|540|Balmora 1 (benchmark camera)
vivec-palace|vpi015|0 -64.7 -83.9|90 0|1200|off|-|Palace of Vivec
```

- The first line is `AWCM1`; lines starting with `#` and empty lines are comments. At most 383 characters a line.
- `place`: `global` for original Morrowind coordinates, or a map name (lower-case letters, digits and `_`, at most
  15) for that map's local units.
- `position`: `X Y` or `X Y Z` for `global` (as `dbg tp`), `X Y Z` for a map; numbers with at most two decimals,
  separated by single spaces.
- `yaw pitch`: yaw 0 up to 360 (not included), pitch -89 to 89 (the player's look range, almost straight up to almost
  straight down), as `aw_aim` and `aw_view` take them. Files written before v0.0.76 (-80 to 80) read the same.
- `time`: `HHMM` (0000 to 2359), or `-` to leave the clock alone.
- `headlamp`: `on`, `off` or `-`.
- `fog`: the fog/draw distance 100 to 4096 local units, or `-`. A number is set as your own fog distance (Fog
  distance auto goes off, as with `dbg fog distance N`); `-` leaves the setting alone.
- `note`: free text without `|`, at most 159 characters.

`dbg cam mark` writes a map mark at the exact point (with the original Morrowind position in the note when the map
has one), the current time to the minute, the headlamp and the fog distance: your own value when Fog distance auto is
off, `-` when it is on (the place's own default then makes the same picture).

Check a file with `python3 tools/camera_marks.py check [FILE ...]` (default: the public file); `show NAME` prints
one mark. The engine reads the same format (`engine/aga/src/aw_cam_rules.c`), and the tests check that both accept
and refuse the same lines and that the benchmark marks match the benchmark table.

## Marks from the bug register

A fault seen in the game is filed with its place: the map, the local position, the compass heading and the tilt of
the debug overlay (`dbg hud on`), as typed fields of its register entry and of each sighting
([BUGS.md](BUGS.md)). `tools/camera_marks.py from-register` writes a marks file from exactly those fields, so a check
at a reported spot never takes its position or view from a copy typed by hand:

```
python3 tools/camera_marks.py from-register census-hole=CENSUS-FLOOR-CEILING-NOT-DRAWN-73 \
    census-hall=CENSUS-FLOOR-CEILING-NOT-DRAWN-73@1 --out camera-marks.txt
```

`NAME=ID` is the entry's own place, `NAME=ID@N` the place of its Nth sighting (counted from 1). Each mark is a map mark:
the map the entry names, its local position, the yaw `90 - heading` (the overlay shows the compass heading, north 0,
which is the engine's yaw 90), and the tilt as the pitch; the clock, the headlamp and the fog are left alone, and the
note names the entry and the spot as the overlay showed it. An entry whose place is not complete (no map, no position,
no heading or no tilt), or whose tilt is past what a mark holds (80 degrees either way), is refused with the field
named: a spot that was not recorded is never guessed.

The file goes into the game as the private marks (`saves/camera-marks.txt`); the look book's pages at a reported spot
are composed this way ([LOOKBOOK.md](LOOKBOOK.md#pages-at-a-reported-spot)).

## In scripts

An exec file or a scripted headless run can replace the benchmark's coordinates with marks:

```
dbg cam recall bm3
```

then, once the map has loaded and settled, `dbg cam recall bm3` once more (the view only). The frames are the same
as with `dbg daynightcycle off`, `dbg set time 1200`, `dbg headlamp off`, `dbg tp -21800 -12300` and
`aw_aim 90 0`.

## Orbit

`dbg cam orbit` circles the camera around something, for inspection and short clips:

| Command | What it does |
| --- | --- |
| `dbg cam orbit` | orbits what is under the crosshair: a character or creature (followed as it moves, around the middle of its drawn pose), a placed model, or the point the view ray hits |
| `dbg cam orbit ref N` | orbits the entity with original reference number `N` on this map (`dbg ent` shows a target's reference) |
| `dbg cam orbit mark NAME` | recalls the mark first, then orbits what that shot shows once it has arrived |
| `dbg cam orbit photo ...` | the same without the HUD, full screen (as photo mode) |
| `dbg cam orbit speed DEG ...` | the speed in degrees a second (default 36: one orbit in 10 seconds; negative turns the other way); alone, while orbiting, it changes the speed |
| `dbg cam orbit off` | ends the orbit |

While it runs: `+` and `-` change the speed by 6 degrees a second, `0` holds the camera still, the mouse wheel
moves it closer or further, the mouse turns it around the target, and the right mouse button or Esc ends it. The
camera starts where the view is and keeps that distance; walls between the target and the camera pull it in, as
in third person.

The orbit is the game's own idle (vanity) camera turned on another centre: the same placement, the same pull-in in
front of walls, the same full view. While it runs the player is not there for the game: noclip and god mode, Quake's
notarget (fighting characters stop chasing and attacking, nobody starts an idle line), the player's body hidden, the
position held and every game key taken by the orbit, so no door, trigger, pick-up or dialogue starts. When it ends
the position, view, movement mode and the god and notarget switches are as they were before.

In the model gallery (`dbg npcgallery`, `dbg modelgallery`) the R key starts and stops this orbit round the model on
show, framed on the model's whole drawn box (its middle, at the distance where all of the model stays in the picture
from every side) instead of the view's distance, its - and + are the orbit's own 6-degree steps (the speed is kept
for the next turn), and H hides the HUD and the gallery's text:
[CHARACTER_MODEL_GALLERY.md](CHARACTER_MODEL_GALLERY.md#looking-at-a-model-from-every-side).

## Pan

`dbg cam pan` (also `dbg pan cam`) is a pan as a film camera on a tripod makes it: the camera stays where the view
is and turns about its own point, level, at a steady speed, with a held frame at each end.

| Command | What it does |
| --- | --- |
| `dbg cam pan` | a 360-degree pan to the right from the view now, ending where it began |
| `dbg cam pan DEGREES` | a pan through `DEGREES` (up to 3600); a negative angle pans to the left |
| `dbg cam pan DEGREES HOLD` | the opening and the closing frame held `HOLD` seconds each (default 3, up to 60): `dbg cam pan 180 5` holds 5 s, pans 180 degrees, holds 5 s |
| `... speed DEG` | the speed in degrees a second (1 to 90) |
| `... photo` | the same without the HUD, full screen (as photo mode) |
| `dbg cam pan off` | ends the pan early (as Esc or the right mouse button) |

The shot, in order:

1. The opening frame, held for `HOLD` seconds.
2. The move: the speed rises smoothly over 1.25 s (the same easing curve as the Halloween scene's camera director),
   stays steady, and falls smoothly over the last 1.25 s, so it never starts or stops with a jerk. A pan too short for
   that eases over less time at each end.
3. The closing frame, held for `HOLD` seconds; then the shot ends and the view is the player's again.

The default speed follows film's rule of thumb for a pan that does not judder: anything in the picture should take
at least 5 to 7 seconds to cross the frame. The pan takes 6 seconds per frame width, the horizontal field of view
over 6 seconds: 15 degrees a second at the game's field of view of 90 degrees (the `fov` setting). So the default
360-degree pan lasts 3 + 25.25 + 3 = 31.25 seconds, and `dbg cam pan 180 5` lasts 5 + 13.25 + 5 = 23.25 seconds.

The pan starts from what is on the screen: in first person the camera turns at the player's eye; in third person
it turns at the third-person camera's own point, with the player's body standing in the picture. The pitch stays as
it was.

## Track

`dbg cam track` is a steadicam glide: the camera leaves the view's point and moves along a straight line, through
walls if need be (noclip for the camera only: the player stays where it was), with the same eased start and stop and
the same held frames as the pan.

| Command | What it does |
| --- | --- |
| `dbg cam track forward N` | glides `N` map units along the view's heading, level (the height and the pitch kept); a negative `N` moves back while looking ahead |
| `dbg cam track to MARK` | glides to a camera mark on this map (see the marks above), the view turning smoothly to the mark's own heading and pitch, the short way round; the mark's time, headlamp and fog are not applied (`dbg cam recall` does that) |
| `dbg cam track SPEED ...` or `... speed U` | the speed in map units a second (1 to 1024; default 32, a slow walk) |
| `... HOLD` after the target, or `... hold S` | the held frames at each end, seconds (default 3) |
| `... photo` | the same without the HUD, full screen |
| `dbg cam track off` | ends the glide early (as Esc or the right mouse button) |

A mark on another map is refused (`dbg cam recall` travels there). A mark in original coordinates without a height
ends at the floor `dbg tp X Y` would put the player on, at eye height. The game around the player is what is loaded
and sent to the screen: a long glide far away from the player, or into another room, can reach places whose
characters and objects the player's own place does not see.

## Pan and track together

Both run on the orbit's camera, one at a time (a new camera move replaces the running one), and both detach the
player as the orbit does (noclip, god mode, notarget, the position held, every game key taken; only Esc and the right
mouse button do something: they end the shot). The mouse does not move a shot. Nothing is printed on the screen while
a shot runs: its lines go to the console and the log only, so a recording shows the world alone; with photo mode
(`dbg photomode`, `dbg killhud`) the HUD is gone as well. The shot's clock runs while the game is played: typed in the
console, a shot starts when the console closes; from a session script (one command, no console) it starts at once.

Each shot prints, to the console and the log only:

```
Camera pan: 3.00 s held, 25.25 s moving, 3.00 s held: 31.25 s in all; Esc or right click ends it.
Camera pan: 360 degrees to the right at 15.0 degrees a second (field of view 90).
...
Camera pan ended: position, view, movement and flags restored.
```

A script can wait for the `Camera pan ended` (or `Camera track ended`) line; an early end says `stopped early`. In a
session script:

```
mark
rec seyda-pan
cmd dbg cam pan 360 3
saw 60 Camera pan ended
recstop
```

The shot is a function of its own clock: frame times that add up to the same time give the same frame, and a slow
frame moves further, never a fixed step per frame. A frame longer than a quarter of a second (a load) counts as a
quarter of a second, so a hitch never makes the camera jump.

## Fight

`dbg cam fight` (v0.0.73) is an observer's camera on a fight: it keeps the player and the enemy he is fighting in the
picture, follows the fight as it moves, and turns to the next enemy when the fight moves on to it. Unlike the orbit,
pan and track it detaches nothing: the player plays on with every key and the mouse, and what he hits, what sees him
and where he aims are the game's as before. The camera only draws the picture from another place. That holds for the
automated fights too (`dbg fightallhostiles`, `dbg npcattack`): they strike when the enemy is on the line from the
player's own eye along his view. Up to v0.0.79-dev2 they took that line from the drawn view, and while this camera ran
the player stood in front of a thin enemy without a blow.

| Command | What it does |
| --- | --- |
| `dbg cam fight` | starts the fight camera |
| `dbg cam fight distance N` | the least distance from the middle of the fight, 8 to 1024 map units (default 96) |
| `... photo` | the same without the HUD, full screen |
| `dbg cam fight status` | prints the enemy framed, the camera's distance, heading and pitch, which side it is on, how many enemies it has framed and how often a wall turned it |
| `dbg cam fight off` | ends it; the view is the player's again |

Typed again while it runs, `dbg cam fight distance N` or `dbg cam fight photo` changes those settings and keeps the
camera where it is.

**The enemy** comes from the game's combat state, as the enemy health bar does: the actor the player last struck, shot
or cast a harmful spell at, while its health bar shows and it lives; otherwise an actor whose fight is with the player
(the one framed before while it fights on, else the nearest). With no enemy the camera stays behind the player at his
heading.

**The picture**: the camera looks at the middle between the two, from 60 degrees off the line from the player to the
enemy (behind the player, over his right shoulder: a three-quarter view of both) and 20 degrees above, at the distance
where both stay whole in the picture (the same framing as the model gallery's turn: the sphere round both inside the
narrower field of view, 10 % more), never nearer than the least distance and never further than 1024 map units. It
eases toward that place (about two thirds of a change covered in a third of a second), so a new enemy or a jump never
makes it jump. A wall between the fight and the camera pulls it in, as in third person; when a wall holds it at less than
half its distance for a second, it moves round to the other side, and not again for the next two seconds. The player's
body is drawn, in first person too, and the crosshair is hidden, as it would point from the camera and not along the
player's aim.

It ends with `dbg cam fight off`, with an orbit, pan or track (one camera at a time; starting the fight camera ends a
running orbit too), with the player's death, on a new map (a door to another map, a load, New Game) and when the story
takes the view back to first person; each says so on the console. While it is off it costs one test a frame in first
person ([DEBUG_COST.md](performance/DEBUG_COST.md)).

In a test session's script ([FS-UAE-DEVELOPMENT.md](FS-UAE-DEVELOPMENT.md#engine-boot-and-map-load-smoke)), next to
a mudcrab, with stills while the fight goes on:

```
cmd dbg tp id mudcrab 1
until loaded 60
cmd dbg cam fight
wait 5
shot fight-1
wait 10
shot fight-2
cmd dbg cam fight status
cmd dbg cam fight off
```

## Debug marks

A debug mark is a numbered place the player stood, to come back to from anywhere: a test, a quest macro or a bug
report starts from it instead of repeating coordinates. It is the debug tool beside the game's own Mark and Recall
spells, and it is independent of them:

| Command | What it does |
| --- | --- |
| `dbg mark` | marks the place you stand as the next number (1, 2, 3 ...) |
| `dbg mark NAME` | the same with a name; a name used before is set here again and keeps its number |
| `dbg mark list` | every mark: its number and name, the place, the map, the position and the view |
| `dbg mark del N` or `dbg mark del NAME` | removes that mark; the others keep their numbers |
| `dbg mark clear` | says how many marks there are; `dbg mark clear yes` removes them all, and numbering starts at 1 again |
| `dbg mark spell` | shows the game's own mark (the one the Mark spell keeps in the saved game), whether the scripts allow teleporting now, the counts of Marks and Recalls since the start, and where Divine and Almsivi Intervention would take the player from where he stands (the marker, its cell, the landing's place and facing, by the ring of cells or the doors) with their counts; then the last travel spell that landed on the player (Mark, Recall or an Intervention: where he stood, where it sent him, what it did, the followers it left behind) with a verdict on where he stands now, and the followers with him on this map ([Magic effects](MAGIC_EFFECTS.md#mark-and-recall-v0073)); it changes nothing |
| `dbg recall N` or `dbg recall NAME` | back to that mark (alone: the list) |

`NAME` is 1 to 31 letters, digits, `_`, `-` or `.`, starting with a letter, matched without regard to case; `list`,
`del`, `clear`, `spell` and `yes` are the commands' own words and cannot be names. A number or name that is not in the
file is refused and nothing moves.

What a debug mark is not:

- It is never in a saved game and never in memory between commands: the marks live in `saves/debug-marks.txt` in the
  game folder, which each command reads and, when it changes, writes again in one go. They outlast saving, loading and
  New Game, cost no memory while playing, and the file can be edited, kept or sent with a test.
- A recall casts nothing, uses no magicka and gives no skill progress, takes no companion along, and never touches the
  game's own Mark (the spell's), the scripts' switch that forbids teleporting, the clock, the headlamp or the fog.
- It has no counterpart in the original game, so it plays no sound and shows no spell look; the game's own Mark and
  Recall play the original's (docs/MAGIC_EFFECTS.md "Mark and Recall").

The travel:

- outdoors the mark keeps the original Morrowind position of the feet, and the recall travels as `dbg tp X Y Z` does:
  the map that holds the point, the first floor at or below it, the same checks;
- in a room (or a place whose map has no original position) the recall loads that map as a door loads it and puts
  the player at the marked point in the map's own units.

The heading and pitch are set once the place has loaded. A recall typed while a load is still running waits for the
load and then runs, as `dbg tp` does. Each recall loads the place again, even when you are already there.

The file, plain ASCII with LF line ends, at most 32768 bytes:

```
AWDM1
1|-|seyda|1234.5 -2.5 40|90 0|-9876.5 -71234 152|CELL -2,-9 Bitter Coast Region|AmiWind v0.0.73-dev2, game day 16.8.427 09:12
2|office|census|-68.6 -1.5 38.8|266.7 0|-|INT Seyda Neen, Census and Excise Office|AmiWind v0.0.73-dev2, game day 16.8.427 09:20
```

- The first line is `AWDM1`; lines starting with `#` and empty lines are comments. At most 383 characters a line.
- The fields: the number (1 to 9999), the name or `-`, the map, the player's position in the map's own units, the
  yaw (0 up to 360, not included) and pitch (-89 to 89), the original position of the feet or `-` in a room, the place
  as the HUD names it, and a note (the game version and the game's own date and time when the mark was set). The
  place and the note are free printable text without `|`, at most 95 characters each.
- The engine reads and writes this format (`engine/aga/src/aw_dbgmark_rules.c`); a file it cannot read is left as it
  is and the command says so.

## Face tracking

`dbg facetrack` is a camera with one job: it shows the front of a face (a person's, a creature's head end, or the
front of a thing) and keeps it in the middle of the picture while the world goes on around it. It is for close stills
and clips of faces and heads while the character walks, talks, works or fights.

| Command | What it does |
| --- | --- |
| `dbg facetrack ID` | the front of that person's or creature's face, at the distance where the whole head fits |
| `dbg facetrack ID dist N` | the same, with the camera `N` map units from the middle of the head (at most 1024; never nearer than 8 units in front of the face) |
| `dbg facetrack ID orbit` | circles the head, at the distance where it fits |
| `dbg facetrack ID orbit dist N` | circles the head at `N` units |
| `dbg facetrack NAME ...` | a person's or creature's name from the teleport list instead of the record id |
| `dbg facetrack ID N ...` | copy `N` of an id placed more than once (as `dbg tp id ID N`); without `N` such an id lists its copies and nothing changes |
| `dbg facetrack ref N ...` | the entity with original reference `N` on this map (`dbg ent` shows a target's reference) |
| `dbg facetrack ... fov F` | a narrower or wider view while it runs (10 to 170 degrees; the setting returns when it ends) |
| `dbg facetrack orbit`, `dbg facetrack front` | switch between circling and the front while it runs |
| `dbg facetrack status` | the place line again |
| `dbg facetrack off` | ends it |
| `dbg facetrack` | the find menu |

The words after the id may stand in any order; `distance` is the same as `dist`. `dbg facetrack ID` is always the
front view.

The camera:

- stands on the head's own forward axis, the way the face looks in the frame being drawn: the model's front turned by
  the head bone's turn from its idle pose, so a head that turns aside or bows turns the camera with it; it looks back
  at the middle of the head;
- keeps the middle of the head (the mean of the points on the head bone as drawn, the hair included) at the exact
  centre of the picture in every frame, easing over a few frames when the head moves fast;
- goes as near as lets every point of the head lie within 80 % of the picture's width and height at the field of view
  in use, worked out point by point every frame, and never nearer than 8 units in front of the face (the model clip);
  at a wide field of view the near limit holds for a person's head and the head fills less of the picture, and
  `fov 30` brings it close;
- for a creature whose skeleton has no head bone: the front of its head end (the front 30 % of the model along the
  way it faces), or the whole model when that share has fewer than four points; the console says which;
- for an item or object: its box, framed whole, from the side the arrival faces it from (the id table holds no facing
  for things). The box is the one `dbg tp id` measures, indoors and outdoors: the box the use key's focus itself
  tests, else the room's own placement, else the model the placed list draws. An object with none of these is framed
  as a box 32 units across round its placed point, and the console says so.

`orbit` circles the head at the speed of `dbg cam orbit` (36 degrees a second): `+` and `-` change it by 6 degrees a
second and `0` holds the camera still. The middle of the head stays at the centre and the whole head in the picture
from every side.

**From anywhere.** An id that is not in the current scene is looked up in the id table of `dbg tp id` and the camera
travels there as `dbg tp id` does; a person or creature is then looked for in its scene for 8 seconds. One that its
schedule or a script has taken elsewhere is reported, and the player goes back. An id that is placed nowhere is
reported and nothing changes.

**While it runs.**

- The picture is photo mode's: no HUD, crosshair, hands, prompts, names or notices; Ctrl+F switches the fog and Ctrl+H
  the debug HUD. At the bottom, centred, in the game's font, one line says `Ctrl+X: leave face tracking`; Ctrl+H hides
  it too, and `set aw_facetrack_hint 0` keeps it hidden. Set `aw_facetrack_hint 0` before taking stills or clips.
- The player is a ghost, as with `dbg vanish`: no damage, through walls, and no person or creature sees, hears,
  greets, turns to face, chases, reports or attacks the player; nothing counts as a crime and no disposition changes.
  Starting it ends the fights on the player, as `dbg vanish` does. The player's body is hidden and every game key is
  taken by the camera.
- The world is not paused, not frozen, not slowed and not copied: no character, creature, script, schedule, timer or
  animation is touched, and the tracked character goes on with what it was doing. The ghost stands at the camera's
  point, so the scene is loaded and run around the camera as it would be for a player standing there: a character
  that walks off is never left outside the loaded scene, characters near the camera are active, and those far from
  it rest, as they would for any player there. A script that measures its distance to the player measures it to the
  camera's point, as with `dbg vanish`.
- A wall between the face and the camera: the camera stays in front of the face and the wall is seen through; the
  console says so once.

**The place line.** On start and on `dbg facetrack status` one console line names where it is: the map, Interior or
Exterior, the cell (outdoors its grid and region), the target's record id and reference, its position (outdoors also
the original global position), the camera's position, facing and tilt, front or orbit with the distance, and what is
framed. With `dbg hud on` the same place is on the picture, for a bug report.

**Leaving.** Ctrl+X, Esc, the right mouse button, `dbg facetrack off`, the target gone, dead, unloaded or not drawn
for 2 seconds, a map change it did not make, or another camera command: the player is put back at the place where
the command was typed. On the same map at once, position and view exact; on another map (an interior left for the land
or the other way round) by the route of `dbg recall`, then position and view exact on arrival. Movement, god mode,
notarget, `dbg vanish` and photo mode are as they were before, and the console names the place. A load or a New Game
ends it without going back (they place the player themselves).

**The menu.** `dbg facetrack` alone opens a list of the record ids of the id table, found by type (All, People,
Creatures, Items, Objects) and by typed text. Under the list, Tab (or Down past the last row) reaches two settings:
`Orbit the head` (Space switches it) and `Distance` (Left and Right step Fit head, Close 40, Medium 96, Far 200).
Enter on a row runs the command those settings make, as typed: `dbg facetrack ID [1] [orbit] [dist N]`, copy 1 of an id
placed more than once. The settings are kept for the game session, not saved. The rows are record ids, not the game's
display names.

A session in Balmora:

```
dbg facetrack dralsea arethi        the front of her face as she walks
set aw_facetrack_hint 0             stills without the hint line
dbg hud on                          the place on the picture
dbg facetrack orbit                 circle her head; + and - change the speed
dbg facetrack front
dbg facetrack dralsea arethi dist 80   the same at 80 units
dbg facetrack off                   back where it was typed
dbg facetrack                       the menu: Creatures, a row, Enter
```

**Cost.** Off: one flag test a frame and one a key; nothing held. On: the target's head posed once a frame (its head
points only; a creature without a head bone its whole model, twice), one trace, and the bones (about 3 KB) held while it
runs; the menu holds 41 bytes an id while it is open (the id rows read page by page when memory is short). The
row: [DEBUG_COST.md](performance/DEBUG_COST.md).
