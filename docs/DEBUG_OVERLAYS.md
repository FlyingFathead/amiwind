# Development overlays

_Last updated with AmiWind v0.0.79-dev2 (1 January 2027)._

<!-- contents start -->
## Contents

- [Named debug scenes and character UI versions (v0.0.29 candidate)](#named-debug-scenes-and-character-ui-versions-v0029-candidate)
- [v0.0.29 navigation and character-HUD work](#v0029-navigation-and-character-hud-work)
- [Open map-teleport regression - 4 October 2026](#open-map-teleport-regression---4-october-2026)
- [Original cell in the debug HUD](#original-cell-in-the-debug-hud)
- [Noclip and god mode in the debug HUD](#noclip-and-god-mode-in-the-debug-hud)
- [Sea-height visibility](#sea-height-visibility)
- [Flight and recall](#flight-and-recall)
- [Readable console and space-separated commands](#readable-console-and-space-separated-commands)
- [The console stream and dbg all off (v0.0.73)](#the-console-stream-and-dbg-all-off-v0073)
- [Compact console in checkpoint-016](#compact-console-in-checkpoint-016)
- [Reproducing a reported view](#reproducing-a-reported-view)
- [Teleport shortcuts and destination menu (v0.0.24-dev4)](#teleport-shortcuts-and-destination-menu-v0024-dev4)
  - [The settlement list (v0.0.57)](#the-settlement-list-v0057)
  - [To a placed thing by its record id (v0.0.73)](#to-a-placed-thing-by-its-record-id-v0073)
- [Live exterior fog/draw distance (checkpoint-017)](#live-exterior-fogdraw-distance-checkpoint-017)
- [FPS display](#fps-display)
- [Loading presentation](#loading-presentation)
  - [Loading bar](#loading-bar)
- [Dialogue, target names and time](#dialogue-target-names-and-time)
- [dev4 layout and opening quote](#dev4-layout-and-opening-quote)
- [dev5 playtest controls](#dev5-playtest-controls)
- [Reconciled input and defaults](#reconciled-input-and-defaults)
- [rc7 navigation and cave lighting](#rc7-navigation-and-cave-lighting)
- [Version, world and original region](#version-world-and-original-region)
- [HUD source-candidate evidence, 4 October 2026](#hud-source-candidate-evidence-4-october-2026)
- [Modal background controls](#modal-background-controls)
- [Mushroom pickup checkpoint (next v0.0.29 build)](#mushroom-pickup-checkpoint-next-v0029-build)
- [Disk-backed debug catalogue and numbered mushroom checks (next build)](#disk-backed-debug-catalogue-and-numbered-mushroom-checks-next-build)
- [Rc1 video-player aliases](#rc1-video-player-aliases)
- [NPC companion test](#npc-companion-test)

<!-- contents end -->

## Named debug scenes and character UI versions (v0.0.29 candidate)

From the local main menu or game, open F10 and enter
`dbg tpscene headselection`. `tpscene` means transport/teleport to a named scene;
it is intended for repeatable testing without replaying the intro. Use
`dbg tpscene` or `dbg tpscene list` to list implemented destinations. The first
destination is `headselection`; future scenes need explicit setup and tests.
This is separate from geographic `dbg tp` and does not accept arbitrary commands.

This starts a **fresh disposable character-creation session** named Scene Tester.
It resets unsaved in-memory story/character progress and save-session bookkeeping;
it does not delete or overwrite disk saves. It loads the local dock scene, checks
guard/navigation/barrier/arrival prerequisites, waits for sign-on and opens the
real appearance UI. Acceptance resumes the ordinary dock registration flow.
It skips the movie, Jiub name prompt and initial escort/dialogue waits. It does
not finish registration, grant quest items or unlock all story gates. The normal
New Game path and original name-entry screen remain unchanged. Video/reader/
gallery playback, remote sessions and invalid names are refused. Missing assets
are reported instead of being represented as a successful scene arrival.

`aw_ui_mode 2` is the saved **default** for appearance, class, birthsign and review.
It adds a framed bottom-right OK button on the footer row. In appearance, Enter
advances Race -> Sex -> Face -> Hair -> OK; the next Enter opens confirmation.
The mouse can activate OK directly. It uses the same validation and confirmation
as Enter; review subedits return to review first. Footer hints are not click targets.
`aw_ui_mode 1` restores the previous full-width footer and its input behavior.
Saved configuration overrides the default; `config/game.cfg` also selects V2.
These modes do not change `aw_modal_freeze`, `aw_modal_black` or music policy.

Source changes and synthetic checks are distinct from native acceptance. The
maintainer has accepted the preceding appearance/class blackout/freeze presentation;
the new OK buttons and scene shortcut still need a matching target build check.

## v0.0.29 navigation and character-HUD work

Requested default **Debug HUD V2** retains global/local coordinates and adds
eight-point geographic heading (N, NE, E, SE, S, SW, W, NW) and saved-world-clock
**24-hour HH:MM**. Preserve V1 and the independent normal compass switch; verify
native-width layout and distinguish raw engine yaw from compass bearing.
This is candidate work until the matching HUD fixtures and native view pass.

Health, magicka and fatigue must show independent current/max fractions; the
health denominator currently uses fixed 100. See
[HUD-STATS-29](bugs/HUD-STATS-29.md).
The later requested `dbg god on/off` (`true/false`, `1/0`) is separately planned;
do not imply that this command or its save semantics are already implemented.
Recurring F/V hand readiness in debug play is tracked independently in
[TORCH-INPUT-29](BUGS.md).

## Open map-teleport regression - 4 October 2026

The maintainer reports that both `dbg tp map` and `dbg map tp` no longer work from
F10 in the post-release v0.0.28 playtest; a later `dbg tp map` retry worked.
Both aliases route to `aw_teleport_map` in the source. The report remains
intermittent and open. The instructions below describe the
intended behavior, not final target verification. Source diagnosis found an
incorrect dependency on visible HUD overlays; a v0.0.29 candidate removes it,
preserving explicit map/story gates. Actual C fixtures pass; exact owner-state
replay and native acceptance remain pending.
See [MAP-TELEPORT-28](BUGS.md).

Runtime command reference, updated for the v0.0.28 candidate on 4 October 2026.
Open the console with F10 or the key left of 1 (normally
§ on the Finnish layout). Boolean commands accept on/off, true/false and 1/0,
case-insensitively. With no value they report their setting.

| Command | Default | Purpose |
| --- | --- | --- |
| `amiwind_show_debug on` | off | Master switch; enabling also turns coordinates on |
| `amiwind_debug_all on` | off | Alias of the master switch |
| `amiwind_debug_coords on` | off until master enabled | Player XYZ, DEG heading and P pitch in the bottom-right strip |
| `amiwind_debug_showram on` | off | Alias of the actual `showram` setting |
| `showram 0` | 0 | Original numeric cache-thrashing indicator setting |

Master off hides the title/place, control hints, coordinates and renderer debug
indicators. Every explicit master enable also enables coordinates; an existing
saved coordinate-off preference does not prevent this. Use `debug coords off`
afterward to hide coordinates separately. Master-off also sets coordinates off.
Queries and invalid arguments leave
the selection unchanged. Enabling master does not enable showram or FPS.
Crosshair, menus, dialogue/subtitles and loading
feedback remain visible; they are not debug overlays. Commands are small
resident handlers; no disk lookup is needed for these toggles.

The compact console-font rows show **GLOBAL XYZ** in original source units and
**LOCAL XYZ** in converted scene units (one quarter scale). Both report the
simulated player origin, not eye height. Exterior source coordinates are
`(local + region_origin) * 4`, including the region's Z origin. Interior global
coordinates are explicitly unavailable. DEG is engine yaw, normalized to 0..359
(0=+X, 90=+Y); P is pitch. The normal HUD compass uses geographic north (+Y),
clockwise bearings and eight direction labels. When enabled with `dbg compass on`,
it remains visible with debug off; rc6 defaults it to hidden.

![GLOBAL and LOCAL coordinates with compass](images/amiwind-v0.0.25-rc1-navigation.png)

For a missing wall, record both coordinate rows plus view direction. `aw_pos`
prints local and global position, the scene name and source cell; local XYZ alone
does not identify an island region. `aw_view x y z yaw pitch` reproduces a local
camera in the same scene while noclip is enabled.
For collision add `aw_blockers`. Use `aw_recover` to return to the safe spawn.
The reserved strip slightly changes the viewport, so keep its setting identical
for performance/visibility comparisons. Hiding overlays restores the view area.

The blue square was the cache-thrashing indicator, not a gameplay element. Its
absence with showram disabled does not prove cache thrashing has stopped; retain
profiles and model-load diagnostics during memory-budget changes.

## Original cell in the debug HUD

The debug HUD also names the original Morrowind cell, at the end of whichever
coordinate row is shorter (the block keeps its two rows):

- Outdoors: `CELL x,y`, the original exterior grid cell, from the GLOBAL
  position: `floor(global / 8192)` on each axis (8,192 original units per
  cell; floor, so the cell west or south of zero is -1). Balmora is around
  `CELL -3,-2`, Seyda Neen around `CELL -2,-9`. On CHIM frames and legacy
  region maps alike it uses the same transform as GLOBAL XYZ. On a disk
  without the world directory (a MiniWind) both come from the active CHIM
  frame: global = local x 4 + the frame centre, the inverse of `chim_tp`.
- Indoors: `INT n`, a plain interior number. The builder numbers every
  interior cell of the masters the same way in every build: the base
  master's interior cells sorted by cell ID take 1..N, then each expansion
  (Tribunal, then Bloodmoon) appends the cells it adds, sorted the same way,
  so a missing expansion never renumbers the others. Each interior map
  carries its number and full cell ID in worldspawn (`_aw_cell_int`,
  `_aw_cell_id`); the whole table is written to `cell-numbers.json` in the
  build folder (also listed in `build.json` under `cell_numbers`), and
  `python3 tools/cell_numbers.py DATA_FILES [--find TEXT]` prints it from
  the game data.
- When the full form does not fit the row at the current screen width, the
  compact `C x,y` / `I n` is used; when neither fits, the cell is left out
  rather than cutting a coordinate.

`dbg cell` prints the cell in full: the grid, global X/Y, region and scene
outdoors, or `INT n = "<cell ID>"` and the map name indoors.

## Noclip and god mode in the debug HUD

While noclip, fly or god mode is on, the debug HUD says so on the same two rows as the
cell, by the same rule (the shorter row that still has room): `NOCLIP: ON`, `FLY: ON`,
`GOD: ON`, or the short forms `NOCLIP`, `FLY`, `GOD` when the row is short of room.
The text disappears when the mode is turned off.

## Sea-height visibility

`amiwind_debug_sealevel on/off` defaults **on** and accepts the same boolean
spellings. It shows/hides the converted `*water` surface. The exterior datum is
global **source Z=0**; in a rebased terrain region its local Z is `-origin.z`.
This can help inspect the shoreline, low terrain and pier clearance. It does
not change water contents, swimming, collision or terrain heights. It is
independent of the overlay master; hiding text overlays does not remove the sea.

The old bounded demo backdrop is historical. The island conversion covers the
frozen survey's 1,404 cells and 2,526 regions. rc1 preserves original shoreline
samples where coarse triangulation changed land/water classification. See
[WORLD_TERRAIN.md](WORLD_TERRAIN.md) for coverage and remaining limits.

## Flight and recall

Noclip W/S follows the full view direction, including pitch; A/D strafe and
Shift boosts speed. With debug enabled, Ctrl gives twice the Shift speed;
Ctrl+Shift does not add a further multiplier. E/Q remains world up/down. No inertia on key release and
no diagonal speed bonus. Safe collision re-entry is unchanged.

M remains the map in debug/noclip, and M/N remain ordinary console letters.
Alt+M deliberately exposes the desktop only with debug enabled. Default and
personal bindings are separate from graphics/settings configuration; see the
maintained [keyboard and command reference](KEYMAPS.md).

`amiwind_debug_reset_location 0` returns to the validated Seyda Neen town spawn
and restores walking. Other IDs are rejected without moving the player. From the ship this loads the town first; in town it uses the existing checked
recovery path. It is a fixed diagnostic link, not general fast travel.
`aw_recover` remains available. Future IDs will need explicit scene identity,
position/orientation and safe-spawn validation.

## Readable console and space-separated commands

Checkpoint-015 adds `debug help` (or `dbg help`), which lists the supported commands and their
arguments. `dbg ...` and `amiwind debug ...` are equivalent prefixes. Old underscore commands
remain valid. Use PageUp/PageDown to scroll help. The command line edits like a terminal
prompt (cursor keys, Home/End, Del, history kept between sessions; `aw_console_mode 0` for
id's classic editor); see [console line editing](KEYMAPS.md#console-line-editing).

| Command | Purpose |
| --- | --- |
| `debug reset location 0` | Safe town recall and return to walking |
| `debug coords on` | Show XYZ |
| `debug all off` | Every debug display off at once: the console stream (to off), the debug HUD, overlays, coordinates, FPS counter, RAM icon and the reports the engine pushes; `dbg all on` brings back the overlays, coordinates and the console stream ([the console stream](#the-console-stream-and-dbg-all-off-v0073)) |
| `debug showram on` | Explicitly enable the cache indicator |
| `debug sealevel off` | Hide temporary sea geometry |
| `debug pos` / `debug blockers` | Position/collision diagnostics |
| `debug noclip` / `debug recover` | Fly through geometry / safe town recovery |
| `debug view x y z yaw pitch` | Repeatable camera while noclip is on |
| `debug console bg color black` | Solid console background, default black |
| `debug console bg color blue` | Nearest available palette blue |
| `debug console bg color gray` | Nearest available palette gray |
| `debug console bg color 24 24 32` | Nearest palette entry to RGB values 0–255 |
| `debug font readable` | New original 5x7 glyphs in the existing 8x8 cells |
| `debug font retro` | Retained previous font, unchanged |

Colors are palette matches, not new palette allocations. Solid fill replaces
cached console artwork and covers every visible console row each draw. There
is no opacity mode or extra framebuffer. The readable/retro atlas choice affects normal-size console/menu/HUD
and lasts for the session; restart defaults to readable. Both atlases are stored
on disk; one 16 KiB atlas remains active. A validated font switch uses a temporary
16 KiB stack buffer, not a second permanently resident atlas.

`dbg daynightcycle on/off` controls automatic game-time advancement; `dbg sky
on/off` independently controls sky/fog presentation. Both are implemented and
default on. See [day/night controls and limits](DAY_NIGHT_AND_SKY.md).

## The console stream and dbg all off (v0.0.73)

The engine prints a running feed of console lines by itself: load reports, counters, traces, script notes. They show
over the view for a few seconds and are copied to DEBUG.TXT and, while it is on, the remote log. The console stream
setting decides how much of that a player gets. It has three levels:

| Level | Command | What a player gets |
| --- | --- | --- |
| On (the default) | `dbg consolestream on` | Every console line, as before. |
| Off | `dbg consolestream off` | No running feed: lines nobody asked for are not printed, logged or drawn over the view. The replies to commands typed at the console, replies a script asks for, the game's own messages and errors to act on still show. |
| Silent | `dbg consolestream silent` or `dbg quietconsole` | The replies are not shown either. Only errors to act on reach the screen (the load error's block, the start-up notice box) and the switch's own replies. A reply a script or the remote console asked for still goes to its result file and to the remote log while that is on, and a script's `waitfor line` still sees it, so automated tests lose nothing. |

`dbg verbose`, `dbg consoleout` and `dbg consolelog` are the same command as `dbg consolestream`. `dbg consolestream
status` (or the command alone) prints the level, what still shows, and how many lines were printed, left unformatted
and sent to the asker only since the start, with the rate a minute. The setting is `aw_consolestream` (2 on, 1 off,
0 silent), saved in config.cfg, and Options > Prefs > Console stream switches it too (Enter and Right step On, Off,
Silent; Left the other way).

The original game's own messages are message boxes, not console lines, so they show at every level. The crash log is
written either way.

For a bug report, turn the stream on (`dbg consolestream on`) before reproducing: off or silent, the lines left out are
not in DEBUG.TXT or the remote log either. `dbg all on` restores it as well. Results printed later with the console
closed, such as the result of `dbg bench`, are in their files, not on screen, when the stream is off.

`dbg all off` turns every debug display off at once: the console stream (to off; silent stays silent), the debug HUD
(`dbg hud`), the overlays and coordinates, the FPS counter, the RAM icon, and the reports the engine pushes by itself
(rcount, fpucount, the input trace, the load trace, the combat readout, the NPC level labels, the game event lines and
the [play readout](EXPERIMENTAL-SERIAL.md#the-play-readout)).
The map compass is a player's setting and stays. `dbg all on` brings back the overlays, the coordinates and the
console stream; the debug HUD and the reports have their own commands. `dbg all` alone turns it the other way.
`dbg status` lists in one short block which of these are on.

`dbg consolestream bench [N]` measures the cost on the machine it runs on: one line printed N times (10 to 1000,
default 200) at each level, a reply at silent, and the notify lines drawn over the view with four shown and with none.
The numbers measured in the emulator are kept with the other debug costs under `docs/performance/` (DEBUG_COST.md).

Older builds without the switch: `con_notifytime 0` in id1/autoexec.cfg keeps the lines off the view (they still go to
the console and the logs).

`dbg logtofile NAME` (v0.0.74) also writes the console's lines into `logs/NAME.log` of the game folder, at the level
they are printed: what the stream leaves out is not in that log either, and a reply asked for at the silent level is.
A second NAME closes the first and opens the next, one log a segment of a run; `dbg logtofile off` closes it. Each
segment opens and closes with a line naming it, its place and the game time. Beside its log each segment writes
`logs/NAME/frames.csv` (a row a second: the place, the frames, FPS and frame times, the memory) and
`logs/NAME/combat.csv` (a row a blow: who struck whom, with what, the outcome and the damage). It is off by default and
not saved ([Shots and console logs](FS-UAE-DEVELOPMENT.md#shots-and-console-logs)).

## Compact console in checkpoint-016

The default console font is original 3x5 glyphs in 4x6 cells. It has a 475-byte
glyph table and reuses the existing 16 KiB text history. `dbg console font normal`
returns to 8x8 cells; `dbg console font small` restores compact text. For the old
look use both `dbg console font normal` and `dbg font retro`. Small text does not
replace the retained atlases. Font/size choices are session settings.

Shift plus the physical key left of 1 (Finnish §) opens/toggles full-height
console; Shift+F10 is the fallback. Ordinary §/F10 opens/closes it. PageUp and
PageDown scroll by a page; Shift+Up/Down are layout fallbacks. New messages keep
a scrolled view anchored. Size changes retain text, although old soft line wraps
remain line breaks. No new GUI or unbounded scrollback allocation.

`debug overlay off` / `dbg overlay true` / `amiwind debug overlay 0` all address
the existing debug master; on/off, true/false and 1/0 are accepted. This does not
hide gameplay menus or the crosshair.

`dbg scene ship` and `dbg scene town` retain their aliases. The scene picker and
`dbg scene <map>` also cover the 13 town interiors and Addamasartus; see
[the scene list](history/superseded/SEYDA_NEEN_INTERIORS.md). `dbg recover`
finds a checked spawn in the current scene; `dbg reset location 0` returns to town.
`dbg eyeheight` reports eye offset and height above the feet. An optional numeric
offset (4..24 runtime units above the hull origin) supports comparison, e.g.
`dbg eyeheight 13.3` restores the old nominal camera for this scene session.

`dbg dimensions` reports the live player box and BSP standing-hull dimensions,
then compares standing-body and point sweeps along all six axes. In a known flat
calibration room, subtract their stopping coordinates to measure the effective
physical half-extents. In ordinary scenery the two sweeps can hit different
surfaces; do not interpret those differences as a new player size.

## Reproducing a reported view

`dbg coords on` in v0.0.15-dev2 already shows XYZ, DEG (horizontal yaw) and P
(vertical pitch). Capture all fields plus version and area. Keep the same fog,
overlay/viewport and hand mode for comparisons. Existing maintainer lower-hold views:
(12,142,-9), DEG47/P11; (-3,276,-8), DEG282/P10; (7,234,-9), DEG95/P-8.

`dbg screenshot [NAME]` (v0.0.74) writes the frame as a PCX in `shots/` of the game folder and prints the place with
it in one line, as the debug HUD shows it: the map id, interior or exterior, the base game, Tribunal or Bloodmoon, the
cell and region, the global and local XYZ, the facing and tilt, the game time, and the clicked object's pinned lines
(`dbg hud on`, then a click). The line goes into the report as it stands
([Shots and console logs](FS-UAE-DEVELOPMENT.md#shots-and-console-logs)). Since v0.0.76-dev3 the PCX carries the
palette shown on the screen (a book's, a scroll's or the journal's paper too), and `tools/pcx_to_png.py` turns the
pictures into PNG files.

## Teleport shortcuts and destination menu (v0.0.24-dev4)

Use these during play:

| Command | Destination / action |
| --- | --- |
| `dbg tp` | Open the settlement list (below); on a disk without it, the scene picker |
| `dbg tp menu` | Open the scene picker |
| `dbg tp X Y` | Original Morrowind global XY; checked terrain/water arrival |
| `dbg tp balmora` | Balmora exterior at the converted arrival point |
| `dbg tp seydaneen` | Seyda Neen exterior at the checked town recall point |
| `dbg tp prisonship` | Imperial Prison Ship interior |
| `dbg tp census` | Census and Excise Office |
| `dbg tp tradehouse` | Arrille's Tradehouse |
| `dbg tp lighthouse` | Lighthouse interior |
| `dbg tp addamasartus` | Addamasartus |

Other converted map names from [the scene list](history/superseded/SEYDA_NEEN_INTERIORS.md) work too.
Names are case-insensitive. `seyda` / `town` and `ship` retain their short aliases.

### The settlement list (v0.0.57)

`dbg tp` with no argument opens a box on top of the game (the view stays behind it, as with the console; the
world waits while it is open, so the view is drawn once and kept, and an open box costs almost nothing), in the
console font, with every named place of the
island: towns, villages, camps, forts, strongholds and ruins, taken from the game's own place names (the names
its world map shows). Type to search: letters and digits only, case ignored, so `aldruhn` finds Ald-ruhn and
`vivecar` finds Vivec, Arena; Backspace takes a letter back. Up/Down, PgUp/PgDn, Home/End and the mouse wheel
move, Enter or a click on a name takes you there, Escape closes the box.

You arrive where the game itself would put you on the street: the place's own teleport marker when it has one,
else the outside end of a door into the place, the one nearest the place's middle among the doors on its street
(on land the doors that stand lowest over the ground, so not a tower or ruin top; over the water, as in Vivec, the
lowest walkway near the middle), else where a placed object stands on land near the middle, on the ground there. The choice runs the same coordinate teleport as `dbg tp X Y Z`, so a place
that is not on this disk says so and leaves you where you are.

The list also holds every converted room the disk carries (v0.0.63), each shown with its cell name and
"(interior)" after it, so a room never shares a name with an outdoor place and typing `interior` lists only the
rooms; `andrano` finds Andrano Ancestral Tomb (interior). Choosing a room runs `dbg tp` with its room map, so you
enter at the arrival point of its door, as with `dbg tp <room map>`. A long room name may run past the right edge
of the box; the search still finds it.

Since v0.0.66 four buttons sit above the search: All (the default), Exteriors, Interiors and Beings; Left and Right
or a click choose one, and the search filters within it. Beings are people and creatures together, each by its own
name in the game (Fargoth, Vivec, Slaughterfish), never a record id. One placed once takes you to it; a name placed
in a few places is listed once per place (Dagoth Ur, Facility Cavern and Dagoth Ur, Akulakhan's Chamber); a common
kind placed five times or more (slaughterfish, mudcrabs, generic guards) is listed once and takes you to the nearest
one, in the room you are in first, else outdoors nearest to you. You arrive on a free spot beside the being, facing
it: the player's size is tested against the walls, the furniture and the other actors at up to 48 points around
it, never through a wall, standing on the being's own floor. The being is found by its record id among the living
people and creatures of the scene; outdoors, where the actors join over the first moments after you arrive, it is
looked for for up to three seconds. A dead one is not taken, and the console says the being is not in the scene, with
you at its placed position (since v0.0.69: before, the search passed over every actor, so it said that for every
being, and the spot test stood the player's size inside the floor, so no spot beside a being was ever free). If its
area is loaded, that is where it stands now (one that walks about); otherwise its placed position. Outdoors the ground
is solid only near you, so a being of the loaded area more than 512 units off with no free spot beside it from where
you stand is reached by a teleport to where it stands now, and you are put beside it on that arrival (since v0.0.76:
before, you stayed where you were, up to the whole loaded area away, and every spot beside it was said to have no
floor). In a room you first arrive the way a door brings you in, standing on the being's floor at its
placed position, and are then moved beside it (since v0.0.67: before, the arrival was taken at the being's feet, so
the floor search began inside the floor and could take the floor under the room). `tools/tp_arrivals.py ID1` checks
every such arrival of an image by number, with the rooms' teleports and every door into a room: it runs the game's
floor search on each room's collision and fails on any arrival that ends under its floor. A being whose area this
disk does not hold is not listed (the build report names it). A place,
room or being that an expansion adds carries the expansion's name in this list only, for example Raven Rock
(Bloodmoon) or Almalexia (Tribunal); a base-game place an expansion only changes keeps its plain name, and typing
the plain name finds a tagged entry.

The list comes from tables the builder makes from the game data and the rooms in the image (`tools/tp_places_lut.py`):
`tp-names.lut` holds the names, `tp-places.lut` each entry's arrival (128 bytes a row), and `tpk/` the placements of
each common kind. While the box is open the game holds only the names list, as one block taken when the box opens and
given back when it closes (the world waits behind the box, so nothing loads in the meantime); an entry's details are
read from the disk only when you choose it. When memory is low, the game keeps only one offset per entry and reads
the names from the disk page by page; the entries, the search and the buttons are the same. Nothing of it stays in
memory while you play. The same box is meant for the weapon and gear pickers next.

### To a placed thing by its record id (v0.0.73)

`dbg tp id <record id> [N] [god] [vanish] [photo] [use]` takes you to anything placed in the world by the id the
game data gives it: a person (`dbg tp id fargoth`, `dbg tp id caius cosades`; an id with spaces is typed as it is),
a creature, a container, a door, an activator, a light, an item lying in the world or a levelled spawn point. Case is
ignored. An id the disk does not hold says `not found` and nothing moves.

An id placed more than once (`dbg tp id imperial guard`) lists its placements, at most 24 of them with the count of
the rest: the kind, the room's map and name or the outdoor cell, its point and the game part it comes from (base
game, Tribunal or Bloodmoon); nothing moves. `dbg tp id imperial guard 3` then takes the third.

`dbg tp id ref <reference> [god] [vanish] [photo] [use]` (since v0.0.76) takes you to one placement by its reference,
the number the debug position display shows for a selected thing (its stable number, or the merged master's number of
a Tribunal or Bloodmoon placement): the table's placement of it in any map, else one of the map in play's own
placements. The table leaves out statics (trees, rocks, walls and other scenery), so those are found in the loaded
world itself: a person or creature of the scene with that reference, else its placement in the room in play or in the
loaded outdoor frames, read from the disk only while the command runs. The console names what it found first (`dbg tp
id: reference 2098595 is no placement of tp-ids.lut: the map in play's own placement P, model f/flora_tree_bm_07@s1
(its frames read: N chunks, M reads)`); the thing's id in the lines is its model's name, and it is measured by its
placement's drawn box when no other box below measures it. A reference neither holds says `not found` with what was
looked through, and nothing moves. `dbg goto ref` and `dbg interact ref` teleport this way.

A person or creature is reached the way the list's Beings entries are (above): beside it on a free spot of its
floor, and since this command is for looking at the thing, within the reach at which it can be talked to (72 units
from the eye to its body), facing it and tilted to the middle of its body. Anything else is reached by its box, in a
room as outdoors: first the box the use key's focus itself tests (a named activator's, such as a sign board, a shrine,
a standing stone or a bar's hinged flap, and an outdoor container's, such as a hollow stump), then the room's own
placement, then the model the placed list draws for an item. It is reached on a floor near it from which the line
from the eye to the box's point nearest the eye (kept 12 units in from its faces, so a small thing's middle) enters
the box within the use reach (48 units), with nothing between the eye and the thing, facing that point. An object
the use key can aim at in its scene (an item, container, plant or named activator the scene's use key data holds; not
a door) is reached only where the use key's own focus, from that eye turned and tilted to that point, is the object:
a spot below a table's edge, where the table top stands between the eye and a book on it, or one where an urn stands
in front of a scroll, is passed over, and the console counts the spots passed over and names the last focus met there.
A thing with none of these boxes (and a being that is not in the scene) is aimed at its placed point, and the console
says so and why. The floor is the map's own: the back of a creature or the top of a thing is never stood on. When no
such spot exists (a being with no free floor beside it, an object walled in), the console counts why each of the 48
spots tried was turned down (in a wall or a thing, no floor, out of reach, something between, and for an object the
use key can aim at, its focus on something else) and you stay where the teleport put you, turned and tilted to its
middle (an object: the point of its box nearest the eye).

The console then says where you are as the debug position display does: the map, Interior or Exterior, the game
part, the cell, the local and global points, the heading and the tilt written as that display's row writes them
(`facing W 270 P:19`: the compass point, the heading with north 000 and east 090, the tilt positive looking down), then what you face:
its kind, id, stable reference number (the one the position display shows for a selected thing), the point faced and
its distance from the eye (to where the line enters the box), and which box it was.

The words after it:

- `god` and `vanish` switch those on when you arrive (`dbg god`, `dbg vanish`).
- `use` waits until the console is closed and the view has arrived, says what the view is on, then presses the
  activate key once through the key's own command, so the game does what the key does there (talk, open, pick up,
  go through a door, with its sounds). A second later the console says what is on screen (the dialogue window, a
  container, a book, the game) and what the view is on.
- `photo` turns on photo mode last (full screen, no interface). With `vanish` too it turns on `dbg vanish photo`
  instead: the same two, the idle orbit camera held off, and one `dbg vanish photo off` for both.

The table is `tp-ids.lut` beside `tp-places.lut`, made by `tools/tp_places_lut.py` from the same game data and the
same rooms and outdoor cells as the list: an id row of 40 bytes, a map row of 16 and a placement row of 20 (about
three megabytes for the whole game). The game reads only the rows it needs, by a binary search on the disk, and holds
none of it. On a disk without the table, `dbg tp id` finds the list's people and creatures only.
`debug tp ...` and `amiwind debug tp ...` use the same handler. Teleport uses the
existing scene state capture and checked arrival path, not a New Game reset.
Missing map files and unknown destinations are rejected before leaving the scene.
This is a development shortcut and can bypass the intended opening route.

`dbg scene change` remains an alias for the same menu. The picker lists all 17
converted logical scenes, including Balmora, plus Cancel. Arrows/Tab scroll the
list; Enter or mouse selects; Escape returns without loading. Missing scene files
are disabled. It does not expose arbitrary filenames, individual `bmNNN` regions,
or unconverted Balmora interiors. Legacy `dbg scene <map>` commands remain.

The entrance lookup for an interior now uses its destination catalogue even
when invoked from Balmora. Previously the picker could offer a Seyda Neen interior
but search Balmora's unconverted door catalogue and fail to find the entrance.

## Live exterior fog/draw distance (checkpoint-017)

`dbg fog distance 500` and `debug draw distance 500` set the same value. Both
other prefixes and the old `dbg drawdistance` spelling work. No value prints
the current distance; new commands accept whole numbers 100..1500 and reject
invalid input. The default/Medium value remains **700**. One local unit equals
four source Morrowind units; 700 is 2800 source units. This is forward view
depth, not a radius or a real-world metre measurement.

Escape → Options → Graphics has a live slider. Select Fog distance and use
Left/Right (10-unit steps), Shift+Left/Right (1-unit nudges), or click the bar. Select Medium/default to restore
700. Escape/Back returns to the main menu; Return to game resumes. Try 500 or
400 for a shorter view. **Alt+V** cycles requested 450/540/1000 distance (Shift+V before v0.0.43).
Bare 1/2/3 no longer set distance. Startup removes only the exact old generated
numeric distance bindings; unrelated custom bindings survive. Both Balmora and
Seyda Neen region exteriors cap effective distance at 540 so the view stays within
converted overlap. The larger stored request remains available in other scenes.

Fog still starts at 40% of the selected depth and becomes opaque at 100%; BSP
and model rejection use the same distance with the existing small safety margin.
Changing it does not reload geometry or resize the heap. Only the existing
32 KiB inverse-depth table is refreshed: 15 integer divisions and band fills
replace 32,767 floating-point divisions. That distance-setting optimization left
per-pixel fog and culling work unchanged. The later day/night candidate adds cached
color selection and direction-based sky haze without changing the depth bands.
Potential savings from a shorter distance come from rejected geometry,
not from making a menu value adjustable. Indoor visibility remains unchanged;
setting the distance indoors affects the next exterior view.

The live slider is a session adjustment. Explicit settings persistence and a
more complete Options UI remain later work. Increasing distance cannot load
geometry missing from the converted scene.

## FPS display

`dbg fps on/off` (also true/false/1/0 and the other debug prefixes) controls a
FPS readout, small, in the bottom-left corner of the screen. By default it comes on
with `dbg hud`; `dbg fps on` shows it always, without the debug HUD too, and
`dbg fps off` hides it, the debug HUD's as well (before v0.0.56 it needed the debug
HUD on and was off by default). It shows in every view, the vanity camera shots too. Photo mode hides it, unless Ctrl+H
brings the HUD back. The Halloween benchmark shows the same counter in the same place. It averages rendered game
frames over approximately one second using the profiler's existing time sample.
No extra clock call, file access or unbounded history is added. The number is
AmiWind's frame rate, not the emulator's video refresh rate or host compositor FPS.
Use the same overlay/viewport settings when comparing views.

## Loading presentation

For exterior sub-cell crossings, Options → Area loading selects **Freeze frame**
(default) or **Black screen**. `aw_region_loading 1` holds the last frame/palette
with a small top Loading box; `aw_region_loading 0` restores blank transitions.
The setting is saved in the configuration. Neither option changes BSP loading
latency or enables background streaming.

`aw_loading_style normal` is the default for ordinary scene loads. `aw_loading_style blank` selects a
black loading frame with no artwork or text for subsequent loads. Other values
fall back to normal. This setting lasts for the session. The opening movie uses
a one-transition blank override; ordinary doors return to the selected default.

### Loading bar

The loading box has a bar under its word, in the menus' colours, so that a long
load is seen to move and a load that stops shows where. Morrowind and OpenMW show
a bar on their longer loading screens too; this one is AmiWind's own. Each step of
a map load owns a part of the bar (the server's program, the world model, the
scenery, the entities, the settle frames, the client's models and sounds, the
sign-on), sized by that step's time on the longest load it was measured in: a
room's scenery half of the bar, the start's entities, first settle frame, first
frame after connecting and sign-on 18, 8, 6 and 10.5 per cent, the steps of a few
milliseconds a sliver each; inside a step the load's own work moves it: a room's
models one by one, and every 4 KiB read, every file looked up, opened or sought and every parsed
entity inch it on toward the step's end (each of them services the loading music
too). When a room's model count starts, it counts on from where its own file's
reads have taken the bar. It never goes back. While the plaque is up the screen
is drawn again when the bar has moved, at most twice a second, so a long room
load moves about every half second. When the load keeps ticking but its ticks no
longer move a pixel (near the end of a step's part each tick moves it less, and a
step can end in a few slow file calls), the bar moves one pixel on half a second
after its last move, never past half of what is left of the step's part, nor for
a room's models past the next model's mark.
The black loading screen (the opening movie, `aw_loading_style blank`) shows no
bar; the small top box of an area crossing has one.

The bar is 5 pixels tall and starts 8 pixels in from both sides of its box, so
the black between the box's drawn border and the bar is the same on the left and
the right (4 pixels inside the 4-pixel frame art), and the box is 3 pixels
shorter than the 8-pixel bar's box of v0.0.75-dev12. It is drawn in six fixed
antique golds: a 1-pixel frame (143,119,71) around a dark track (25,23,17); the
filled part has three rows, a lighter top (233,206,135), the gold body
(198,160,82) and a darker bottom (152,117,53); the word above it is
(229,208,154). These colours are shown exactly on every loading screen:

- the loading pictures: the converter keeps the six colours in each picture's
  own palette, in entries the picture does not need;
- the area crossing over the held view: the colours go into six palette
  entries the held picture does not use (nor the box's frame art, the font's
  inks, black, or entries 0 and 255); every other pixel keeps its colour;
- the area crossing over black: the game palette with the six colours in
  entries that black screen does not use.

Before this the bar asked for its golds by the nearest colour of the game
palette, which gave a salmon fill (214,154,123) on every loading screen. When a
held picture uses every palette entry, the bar falls back to the nearest
colours rather than change the picture. `aw_ui_palette` names the crossing's
black palette as the game palette with the loading bar's six colours.

Each step that ends writes one console line: its name, its count done of its total
(a room's models) and its ticks (reads, file calls and entities), its time, how
much of that time went to file calls and how many files it looked up, and the bar
before and after
(`Loading step: NAME: DONE of TOTAL, TICKS ticks, MS ms (disk MS ms, N lookups), bar A% to B%`,
without `DONE of TOTAL, ` for a step without a count).
The load's end writes one more: its time, its steps, the redraws the bar asked for
and what they cost, the load's ticks and how often the bar read the clock, and the
longest time the bar stood still with the steps at both ends (`Loading bar: MS ms,
N steps, N redraws (MS ms), N ticks, N clock reads, longest without a move MS ms
(FROM to TO)`). A clock read is a timer call and a load ticks thousands of times a
second, so the bar asks the clock only while it has something new to show or the
load has ticked, and on the ticks once 32 ticks or 20 ms of file work have passed
since its last read. With `dbg hud on` the step's
name, and a room's model count, show under the bar, so a picture of a stopped
load names its step. A step that makes no file call and parses no entity gives no
tick, so the bar stands still through it; its line gives its time, and its disk
time says whether that time was file work or the processor's.

`aw_loading_bar 0` (also `dbg ui loadingbar 0`; saved) shows the box of before,
without the bar, with no redraws and no lines; `1` is the default.

Loading style controls presentation only. Map loads preserve the selected music
track and buffered samples, and service playback between bounded reads and
decode batches. Deliberate track changes, pauses and movie audio retain their
existing meaning. This is cooperative servicing on the main Amiga task; slow
individual disk operations can still exceed a playback deadline.

`soundinfo` also prints the live sound channels (sample name, emitter gain,
left/right volume and playback position), plus the loading-music flag. This helps
separate a missing loop from a quiet or distant one. Its `mixer:` line says how far
ahead the sound is prepared and how often a mix came too late, its `effects:` line whether
short sounds join that (`dbg prompteffects`) and how near to the playing place they were written
([AUDIO.md](AUDIO.md#how-far-ahead-the-sound-is-prepared-v0079)). Ship waves now use the
converted source gain; the earlier extra 5 dB reduction is removed.

## Dialogue, target names and time

- `dbg ui dialogue 2`: default speaker above; `1`: classic inside name;
  `3`: target-only identity; `4`: speaker at upper right.
  Archived parameter: `aw_dialogue_box_display_method`.
- `dbg ui targetnames on/off`: independent upper-right aimed NPC label, default
  on; enabled only after Census review or in the inspection demo. Archived
  parameter `aw_target_names`; unrelated to the master diagnostics overlay.
- `dbg ui targetplace below/topright/hudleft`: place aimed NPC names.
  `dbg ui labels below/topright/hudleft`: independently place object/action labels.
- `dbg ui namelabels amiwind/morrowind`: the name-label style. AmiWind (default) shows the title and the action
  only below the view, and under the action a status line for a locked or trapped door or container ("(Locked,
  level 50, trapped)"); the action itself is key first ("(E: Open)", "(E: Unlock)", "(Mouse1: Pick lock)",
  "(Mouse1: Disarm trap)"; v0.0.75); Morrowind shows only the framed box over the view. Archived parameter
  `aw_name_labels`, also Options > Prefs > Name labels.
- `dbg timeofday`: show time/date; append an hour in [0,24), or `morning`,
  `night`, `midday`, `day`, `evening`, `sunset`, `sunrise`, `dawn`, `dusk`.
  Preserves legacy evening=18:00 / sunset=19:00 aliases.
- `dbg set time 0630`: exact four-digit HHMM, preserving date; rejects invalid
  hours/minutes. Named snapshots: dawn=05:30, sunrise=06:00, morning=09:00,
  midday=12:00, day=14:00, evening=17:00, sunset=18:00, dusk=19:00, night=00:00.
- `dbg daynightcycle on/off` (true/false, 1/0): archived `aw_daynightcycle`,
  default on. Off pauses automatic clock/cloud progression while preserving the
  chosen timescale. Explicit `dbg set time`, `dbg timeofday` changes and T waits
  still advance/set the same saved clock. On resumes without wall-time catch-up.
- `dbg sky on/off` (true/false, 1/0): archived `aw_daynight`, default on.
  Shared exterior sky and distance fog follow the saved clock; off restores the
  original sky and baseline fog independently of the cycle switch. Interiors
  retain their authored environment. The current candidate includes sun, original
  night textures and both moons; regional weather remains follow-up work. `aw_timescale 0` also freezes
  automatic time; 30 remains the default rate.
- `aw_wait` opens the hours selector (T by default); `aw_quick_help` opens help
  (F1). `bind t aw_wait` and `bind F1 aw_quick_help` restore these defaults.

Boolean forms are case-insensitive; either switch without an argument reports
its setting. Invalid values leave it unchanged. Shipped defaults are overridden by
saved user configuration. For repeatable captures use `dbg daynightcycle off`,
then `dbg set time 0630` (or another exact/named time); resume with
`dbg daynightcycle on`. Automatic ticks now retain sub-millisecond fractions to
avoid frame-rate-dependent drift; the saved world clock remains the only calendar.

The earlier V1 Clear-profile sky/fog checkpoint replaced coarse ordered
dithering with cached remaps; its approximately 8 KiB table growth and 63-method
09:05 EEST fixture result are historical. The corrected V3/night/guard source
passes full 822-test gates and matching Amiga compiles, including tiny-star,
arrival and cloud-speed corrections. Native replay remains pending; earlier
startup/default/clock results do not validate those changed bytes. See [day/night implementation and
limits](DAY_NIGHT_AND_SKY.md), [v0.0.28 release evidence](releases/notes/RELEASE-v0.0.28.md) and
[dialogue and waiting](DIALOGUE_AND_WAIT.md).

`aw_show_speaker_name_during_voiceovers 0/1` controls voiced speaker identity
(default 0). Options → Interface provides these same persisted settings.

Voiceover identity: `aw_voice_dialogue_display_style 2` (default) forces aim-only
identity and suppresses all speaker headers. Style 1 honours
`aw_show_speaker_name_during_voiceovers 0/1` and the dialogue layout.

## dev4 layout and opening quote

`dbg ui layout 3` selects padded content-sized dialogue (default); `2` keeps full
width with centered text, `1` retains the fixed legacy body. Saved parameter:
`aw_dialogue_box_layout`. Classic speaker method 1 keeps its exact older layout.

`aw_intro_text_overlay 0/1` switches original/readable first movie text, when the
private optional opening card is present. Aim-only identity also works during
sampled introductory speech; input prompts and character selectors suppress it.

## dev5 playtest controls

`dbg hud type 2` is the default compact version/location banner; type 1 retains
the original size. `dbg render order 2` selects the corrected mesh span ordering;
type 1 keeps the legacy renderer for matched-camera comparisons.

`dbg aw hors 0` resets to Hors (male Nord, Barbarian, The Steed), after Census in
Seyda Neen square: the same state as `dbg aw hors` (the census office's own
scripts run to their end, no tutorial hint left), only placed in the square
instead of at the office's exit door. `dbg aw hors super` loads the Hors test save of a finished
main quest (`hors-super.aws` in the image) into a fresh profile at its recorded place, Tyravel Manor
in Balmora, with that save's quest stages, faction ranks and clock. `dbg aw hors supergear`, in play
with a living character, replaces the character sheet's values, the carried items, the worn items
and the spells in place, and keeps the character's identity, place, quest stages, clock and
factions. Both mark the game as helped by debug commands. The test save is a partial import of an
original save; SAVEGAME_PLAN.md lists what it leaves out. `dbg tp balmora` creates Hors only without
an existing character. `dbg door sounds on/off` controls authored opening/closing samples.
`dbg inputtrace on/off` logs raw key and mouse events in the console; with
`-condebug` they also reach the debug log. It accepts `true/false` and `1/0`,
case-insensitively. No argument reports its state. Tracing defaults off and is
not an archived preference; `dbg input trace` remains an alias. Use
`dbg inputtrace off` immediately after collecting the needed input evidence,
because mouse motion produces many lines. Visual playtests and sky captures
keep tracing off.

`dbg daynight off` sets the game clock to 12:00 (midday) and holds it there.
It goes through the same clock as `dbg time 1200`, so the sky, daylight, light
tables, night lamps, night windows, guard torches, location fog and the HUD
`TIME` all show midday; no system has a switch of its own. While it holds,
automatic time, waiting, `dbg time HHMM`, `dbg timeofday` and `dbg 24hrcycle`
do not move the clock (they say so); `dbg time` without an argument still
reports the time and the hold. Turning it off also ends a running 24 h cycle
and any sky or light-gallery time preview; previews started afterwards still
work, since they never change the saved clock. The hold is a session setting:
it survives map changes, a loaded save and a new game (every frame puts the
clock back to 12:00, keeping the date), is never written to a savegame (a save
made during the hold simply records 12:00), and lasts until `dbg daynight on`
or quitting. `dbg daynight on` resumes the normal cycle from the current time
(automatic time still follows `dbg daynightcycle`); `dbg daynight` alone
prints the state, and the remote state file carries `daynight on|off`.
`dbg sky` is a different switch: it turns the sky/fog presentation off while
time keeps passing.

`dbg daycycle gallery` previews eight sky stages in a camera tour, eight seconds
each. On the tested Seyda Neen town map it uses the recorded scenic viewpoints;
other exteriors use the current eye with changing look directions. Add `here` to
keep the current view. The player is never moved. Escape, command repetition or `dbg daycycle gallery off`
returns to real game time without changing the saved date or sky settings.
`dbg nightgallery [here/off]` gives a four-stage 23:00 tour: current wide view,
Masser, Secunda, then overhead stars, eight seconds each. Eye position never
changes. Moon directions use the saved date and the renderer's orbit; a moon
below the horizon is labelled and that stage keeps the current view. `here`
keeps all camera angles unchanged too. Escape, repetition, `off`, completion or
map change restores the normal view/time. Console/menu pauses the tour. Saved
clock, date, player and sky settings remain untouched; clouds/scenery still
occlude the sky. Native verification of this new command remains pending.

`dbg skyspeed [0..100]` controls only cloud scrolling. The default multiplier
`0.00333333333` is approximately one-three-hundredth of the old cloud speed
and one third of the preceding `0.01` setting; `0` stops clouds and `1`
restores the old speed. The sun and saved clock keep their existing rate. See [sky controls](DAY_NIGHT_AND_SKY.md).
`dbg starsky on/off` controls the stars and nebula; `dbg nightsky on/off` controls
the complete night layer including Masser and Secunda. Both also accept `1/0` and
`true/false`, default on and save as `aw_starsky` and `aw_nightsky`. Query either
without an argument. The master `dbg sky` switch and interior isolation still apply.
Selected bright stars have gentle, sometimes cool-blue twinkle (`dbg startwinkle
on/off`, saved as `aw_star_twinkle`, default on; off = steady stars); the complete
moon discs, including their unlit phases, occlude the stars.

`dbg guardtorch on/off/auto` controls the current guard-torch candidate. On/off
also accept `true/false` and `1/0`; `auto` clears the session override. The
archived `guards_torch_cycle` setting defaults true and accepts those Boolean
forms. Automatic use requires an original inventory torch and a validated
exterior, strictly before 06:00 or after 20:00. `on` includes supported Imperial
and Hlaalu guard records regardless of inventory or time; it does not equip
unrelated NPC classes. Corpse/dead, swimming and asset-validity checks still
apply. Final combined native acceptance is pending. See [guard torch policy,
source rules and resource limits](TORCH.md#guard-torches-and-the-clock--scoped-native-verification-passed).

Frame CSV now also records server time and surface-order mode, separating
movement/logic cost from world rendering. Alt+V (Shift+V before v0.0.43) stays unchanged.

## Reconciled input and defaults

Shift/Ctrl/Alt are refreshed from each native input qualifier, with Caps Lock
limited to letters and focus changes clearing held input. Legacy personal
keymap.cfg loads before keymaps.cfg. The maintained canonical reference is
KEYMAPS.md. Autosave default is five; aw_autosaves 0..16 remains an archived
setting in config.cfg and Options > Prefs > Autosave history.


The compass/heading HUD defaults to hidden in rc6. Use `dbg compass on` or
`dbg compass off`; `1/0` and `true/false` are also accepted, case-insensitively.
`dbg compass` alone reports the current setting. It remains independent of
`dbg all`/`dbg hud`. The archived config variable is `aw_compass`, with shipped
`config/game.cfg` default `aw_compass 0`; saved user settings override that
default on startup. Invalid values leave the setting unchanged.

## rc7 navigation and cave lighting

`dbg compass on` now displays heading plus the original game's region name at
the player's coordinates. The compass remains off by default. The ordinary M
map shows the same region below its viewport regardless of compass visibility.
See [map lookup and teleport](WORLD_MAP_AND_JOURNAL.md#region-name-and-debug-teleport).

`dbg tp map` (or `dbg map tp`) selects a point with a red crosshair, then requires the TELEPORT
button or Enter to confirm. Escape cancels.

During play, `dbg tp -14231 -76109` uses original Morrowind global X/Y,
without a Z argument. Decimal coordinates and exponents are accepted; invalid,
non-finite, out-of-range or extra arguments leave state unchanged. Coordinates
must resolve to an available converted destination. The existing checked map
teleport route preserves player state and validates the standing hull at arrival.
It places the feet above terrain, or above the actual BSP water surface when
terrain is submerged. A blocked arrival uses the existing checked scene-spawn
fallback and reports it. With a height (`dbg tp X Y Z`, and the Position function
of scripts) whose standing box has its feet in the water, the player is set at
that point and swims there, as the original sets him: no lift to the surface and
no fallback, and under the water a living swimmer stays at its depth until it
moves (since v0.0.68; a point under the frame's terrain is not taken this way). The four focused Linux native fixtures pass; emulator/target acceptance is pending.

 **F, then V** equips the temporary
[carried torch](TORCH.md); Alt+V (Shift+V before v0.0.43) continues to cycle draw distance.

## Version, world and original region

The exterior debug header reads `AmiWind v<version> Vvardenfell / <region>`.
The simulated player's coordinates are converted to original world coordinates,
then to the source CELL and its RGNN region ID. Display text comes from that
REGN record's FNAM, including the original wording. No nearest-region guessing
or generated terrain IDs are used. The heading/compass remains separate.
Interior headers show the level's original area name; unavailable exterior
region data is labelled unavailable. Long headers are clipped with an ellipsis
at the selected HUD font width. This does not change normal compass defaults.

## HUD source-candidate evidence, 4 October 2026

The source candidate now uses independent stat current/max values, with
live single-player health authoritative where applicable and safe invalid-max
handling. Actual UI pixel tests cover 55/55 full, independent half/quarter bars,
live health, zero, overheal and invalid maxima, without character-state mutation.
Default Debug HUD V2 now adds eight-point compass/numeric bearing, pitch and
saved-clock `HH:MM` (`--:--` when unavailable), retaining V1 raw DEG behavior.
Bounded 320-wide layout and the focused HUD/UI/sprite runner methods pass 3/3
on Linux. Native display, save/load and gameplay acceptance remain pending.

## Modal background controls

The v0.0.29 candidate keeps the existing live 3D background selectable and makes
background freeze plus black coverage the new default. `config/game.cfg` exposes
two independent saved numeric switches, each defaulting to1:

| Setting | 1 | 0 |
| --- | --- | --- |
| `aw_modal_freeze` | Suspend background world simulation and client world clocks during blocking overlays | Keep background world work running |
| `aw_modal_black` | Paint the modal background black and skip hidden world drawing | Draw the existing 3D background |

New default:

```text
aw_modal_freeze 1
aw_modal_black 1
```

Restore the existing live-background method:

```text
aw_modal_freeze 0
aw_modal_black 0
```

Head/race selection, subsequent character pages, journals and other blocking
overlays use this policy. Since v0.0.72 the ship's name entry uses it too.

Since v0.0.72 one rule decides what holds the world, as in the original game:
every window does. Besides the menus, the inventory, the dialogue window, the
character windows, books and the boxes that wait for a choice, the container
window (a container, a body, a companion's share) and the console hold it too:
no actor moves, thinks or greets, no script timer or game hour advances and no
animation steps until the window closes (LOOT-WINDOW-GAME-NOT-PAUSED-72; before,
a bystander could walk up and greet the player over a body being searched). The
container window and the console are drawn over the frozen view, never over
black. A voice line already playing goes on, and its speaker's mouth moves with
it (the census officer over the class questions, a dialogue window's speaker).
The ship's name entry and the guard's movement box hold the world like every
other window (the original's name window is a window of its own, and the
movement box waits for its Ok button); the frozen ship stays drawn behind them.
`aw_modal_freeze 0` applies to every window alike.
UI/head animation and soundtrack servicing continue with either mode or mixed
settings; modal freezing never issues a music stop. Closing a modal or changing
black coverage requests a fresh world redraw. Existing explicit pause ownership
and deliberate wait/rest clock changes remain separate.

User values saved in `id1/config.cfg` override `config/game.cfg` defaults at
startup. These controls are source-tested candidates; native visual, music and
performance acceptance remains recorded in [MODAL-WORLD-29](BUGS.md).

## Mushroom pickup checkpoint (next v0.0.29 build)

`dbg shroompicker` is the one-command pickup regression location for the
**More Mushrooms!** release. During unrestricted single-player gameplay it uses
the normal checked teleport route to original global XY **-10920, -75120**, then
sets yaw **4** and pitch **64** after final signon. Close the console, target a
Luminous Russula cap and press **E** when **E: Pick** appears. The default is spot1; the numbered extension is described below. It preserves character, equipment, inventory, harvest seed and picked
facts; picked or empty placements remain absent. It does not respawn mushrooms.

The location and picking were confirmed in dev4; the shortcut came after
dev4 and is in later builds, not in the dev4 binary. In dev4 use these commands
separately, waiting for the teleport to finish before setting the view:

```text
dbg tp -10920 -75120
aw_aim 4 64
```

Use `dbg shroomtracker` before and after picking. Regression checks cover the
original name/action prompt, actual ingredient quantity, disappearance, no repeat
award, map return and save/load persistence. Use a fresh playtest save when testing
the first pickup; reuse the same save when testing that the picked plant stays gone.
This small cluster is a repeatable checkpoint, not proof of worldwide coverage.

## Disk-backed debug catalogue and numbered mushroom checks (next build)

The next source candidate reads `id1/debug-commands.txt` only when submitting a
`dbg` command or requesting help. Opening the console and typing do not read it.
The bounded reader keeps one row at a time and closes the file afterward; there
is no permanent command-description table. Handler code and the engine's small
registered-command list still occupy RAM. This is metadata loading, not executable
code overlays, and the operating system may maintain its own disk cache.

`dbg help` groups AUDIO, VIDEO, PLAYTESTING, WORLD / TRAVEL, SKY / LIGHTING,
UI / CONSOLE, INPUT and DIAGNOSTICS, with a dashed line beneath each heading.
The catalogue is limited to 128 KiB and 384 bytes per row including termination;
malformed or missing metadata produces a diagnostic, while direct legacy
handler names remain available. Both loose files and bounded packed members are
supported. Normal image creation must include the matching catalogue. A test
keeps the shipped catalogue at least 8 KiB below the limit
(tests/test_debug_catalogue_package.py), more than twice the largest growth of
the list in one development round, so a merge that nears the limit is caught
before an image is built and the limit is raised or rows are shortened in the
next round.

The earlier no-argument-only proposal is extended: `dbg shroompicker` and
`dbg shroompicker 1` use the confirmed Seyda checkpoint; `2` through `10` select
source-derived locations across the map; `dbg shroompicker list` lists their
verification status. Destinations live in the separate4-KiB-bounded
`id1/shroompicker.txt`. Slots2–10 are source-checked candidates, not yet accepted
native standing/aiming locations. Checked teleport and map-identity validation
remain mandatory; no command restores already-picked or empty plants.
These additions are not retroactively present in the shipped dev4 binary.

## Rc1 video-player aliases

`dbg playvid 15` plays the original Morrowind intro when included. IDs `1..17`
(also `01..17`) or an included catalogue name select other videos. The rc1
candidate also accepts `dbg vidplay`, `dbg playvideo` and `dbg videoplay`, all
routing to the same player and arguments. The current dev4 uses `dbg playvid`.
The aliases are listed under VIDEO in the disk-backed debug catalogue.

## NPC companion test

A pathfinding test: one NPC follows the player. Nothing of it is saved.

| Command | What it does |
| --- | --- |
| `dbg companion` | Who follows, its distance and the counters (see below). |
| `dbg companion pick` / `dbg companion choose` | Pick mode: the crosshair turns red while it points at an NPC within 384 units; attack makes that NPC follow. Again, or Escape, leaves pick mode. |
| `dbg companion test` | Spawns a test companion (a copy of the nearest resident, preferring one with walk frames) beside you. |
| `dbg companion off` | A picked NPC walks no further and is put back at its home spot with its own behaviour; a test companion is removed. |
| `dbg companion distance [N]` | How close it keeps, feet to feet: 48..512 game units, default 96 (out of your way in a doorway). No number prints the value. |
| `dbg companion mimic speed [on/off]` | On (default): it matches your horizontal speed, a quarter faster beyond twice the distance, at most 360 units/s, slowing over the last half distance so it stops at the distance. Off: walk 120, run 200 beyond twice the distance. Also true/false, 1/0. No value prints it. |

Aliases: `dbg companiontest on/off` (= `companion test` / `companion off`; no
argument prints the status), `dbg pickcompanion` and `dbg choosecompanion`
(= `companion pick`).

How it moves (the Quake way): the follower is an entity with a think every
0.1 s (`aw_companion_think`, 0.05..0.2), run where Quake runs entity thinks.
Each think it walks with the player's own step physics (stairs up to the
player's 8.5-unit step, slopes up to the walkable limit), so it climbs what
the player climbs. When it is within the distance it stands and does no
collision work at all. When walking stops making progress for four thinks it
"pings": short standing-hull sweeps fanned around it, nearest the player's
direction first (Quake's chase-direction idea), at most two sweeps a think;
the first clear one that brings it nearer is walked for half a second. After
three failed detours it floods an 8 x 8 grid of 16-unit step cells around
itself, at most two cells a think, and walks the cells to the reached cell
nearest the player. If it still cannot follow (less than 48 units of net
movement in six seconds) or falls more than 640 units (or three times the
distance) behind, it is placed beside the player, behind them first, and the
console says so. Neither blocks the other: the follower is not solid and the
player is ignored by its own sweeps. After a scene change the test companion
rejoins you; a picked NPC stays in its own scene.

The same follow moves every follower and escort of the game's scripts (they
are never placed inside a map: they keep trying), and it walks as OpenMW's
follow does. Straight at the player only while one sweep of its body finds
that way clear on its own level; otherwise along the player's own trail (the
player's feet every 16 units, the last 16 points), so it goes round a corner
or a person the way the player went, and keeps to the level of the trail: a
stair the player never took is not taken because it leads nearer on the map
(before, a follower could go down a stairway beside a walkway to a dead end
under the player's corridor and stand there). No nearer for a second and a
half, it evades for a second as OpenMW's obstacle check does: right and
forward first, then right, right and back, back, left and back, left, left
and forward in turn, its step sliding along what it meets. Every evade and
every stuck response is a console line with the follower's place, its
distance from the player and what its search is doing, for example
`Follower evades (no nearer for a second and a half, evade 3): to the right
and back; at 987 999 3360, 417 away, its search on a detour`; a follower that
stays stuck says so again at least every 5 seconds. Keep trying keeps the
search's count of failed detours, so a stall that comes back reaches the flood
fill. None of it costs a trace while the follower stands: the trail is kept
from positions, the clear-way check is one sweep a walking think, an evade
uses only its step.

Status line counters: thinks, stuck events, pings and their sweeps, detours,
flood fills and their cells, routes found and lost, teleports (too far /
stuck), respawns, search and movement traces per second, milliseconds per
think (average, worst) and the thinks over 20 ms (the console names what a new worst think did: walk, ping, flood or teleport, and its trace count), unstick steps (a step that ran Quake's unstick search because the box started in solid: it costs up to 164 traces, so after two in a row the follower is placed beside you instead), the follow distance, mimic speed, and the memory it
uses (one 48-byte navigation state, the companion record, the shared flood
scratch; no allocation). Emulator timings are relative.
