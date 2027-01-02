# Look book page CENSUS-OFFICE-WHOLE

_Generated from tests/lookbook/pages.json with AmiWind v0.0.79-dev3._

The Census and Excise Office is drawn whole: its floor, walls and ceiling where the player stands.

## What the maintainer confirmed

Inside the Census and Excise Office the floor, the walls and the ceiling are drawn where the player stands on them, after a new game in Seyda Neen as well: the office's room pieces stay at their map placements, and the views fit the renderer's surface and edge tables.

- 2026-10-07, on v0.0.30-rc1: the maintainer's playtest of the v0.0.30-rc1 image: the office's interiors work (CENSUS-ENTITIES-30, its misplaced objects and the hole seen in its ceiling, accepted)
- 2026-12-11, on v0.0.73-dev3: the maintainer's report of the regression on the v0.0.73-dev3 image, seen again on v0.0.73-dev4: a section of the office's floor, a wall and the ceiling not drawn again, at the spots the register entry records

## How it is checked

A scripted session step of the look book (`tests/lookbook/census_office_whole.txt`), run with every other page in one emulator session on every development build before it is delivered. Its numbers are the check; its pictures are compared with their references where it has them.

- picture `census-hole-first`: the maintainer's spot over the hole in the floor, with the debug HUD
- picture `census-hall-first`: leaving the clerk's room, the spot of the sighting on v0.0.73-dev4, with the debug HUD
- picture `census-hole-up-first`: the maintainer's spot over the hole, the view turned up at the ceiling (the mark's heading, pitch -60), with the debug HUD
- picture `census-hall-up-first`: leaving the clerk's room, the spot of the sighting on v0.0.73-dev4, the view turned up at the ceiling (the mark's heading, pitch -60), with the debug HUD

Its spots are the register's own place rows, written as camera marks when the session is composed (`tools/camera_marks.py from-register`), never typed in the page:

- spot `census-hole` (the hole in the floor the maintainer pointed at): CENSUS-FLOOR-CEILING-NOT-DRAWN-73: local 82 205 64, facing NE 062, tilt P:68 (debug HUD); recalled on map `census` at 82 205 64, yaw 28, pitch 68
- spot `census-hall` (leaving the clerk's room, the section seen again on v0.0.73-dev4): CENSUS-FLOOR-CEILING-NOT-DRAWN-73 sighting 1 (v0.0.73-dev4): local 51 193 64, facing NE 052, tilt P:29 (debug HUD); recalled on map `census` at 51 193 64, yaw 38, pitch 29

- frame check `census-hole`: 10 seconds with the renderer's shortage reports on (`r_reportsurfout`, `r_reportedgeout`); any "Short N surfaces" or "Short roughly N edges" line fails the page, with the number of frames and the largest shortage
- frame check `census-hole-up`: 10 seconds with the renderer's shortage reports on (`r_reportsurfout`, `r_reportedgeout`); any "Short N surfaces" or "Short roughly N edges" line fails the page, with the number of frames and the largest shortage
- frame check `census-hall`: 10 seconds with the renderer's shortage reports on (`r_reportsurfout`, `r_reportedgeout`); any "Short N surfaces" or "Short roughly N edges" line fails the page, with the number of frames and the largest shortage
- frame check `census-hall-up`: 10 seconds with the renderer's shortage reports on (`r_reportsurfout`, `r_reportedgeout`); any "Short N surfaces" or "Short roughly N edges" line fails the page, with the number of frames and the largest shortage

- the fault's condition first: a new game in Seyda Neen, and the town's dead-body list holds a body before the office loads (aw_mwscript_status: 1 or more at rest or falling here)
- each spot is the register entry's own place row, recalled as a camera mark: the engine answers in place, and the position (aw_pos), the map, first person and the view's pitch (dbg camera) are the mark's
- the surfaces missing at the spot, measured: the office's room piece the maintainer clicked (edict 3, func_wall *1, reference 172861) stands at its map placement, origin height 48 within 0.5; a piece moved off it draws its floor and ceiling elsewhere
- 10 seconds at each spot with the renderer's shortage reports on: any frame short of surfaces or edges fails the page, with the number of frames and the largest shortage
- the session placed the camera marks composed from the register (its prep.log), else every spot page of it fails

Status: checked on every development build.

## The code it lives in

- `engine/aga/src/aw_fall.c`: `body_class`, `bodies_tick`, `AW_FallServerReset` (the dead-body and held-actor lists: emptied at every map load, and a body let go the moment its edict holds anything else)
- `engine/aga/src/sv_main.c`: `SV_SpawnServer` (the map load that empties them)
- `engine/aga/src/r_main.c`: `R_RenderView_` (the frame's surface and edge shortage reports (r_reportsurfout, r_reportedgeout))
- `tools/camera_marks.py`: `register_mark`, `yaw_from_heading` (the spots written as camera marks from the register's place rows)

## The code it guards

No code is marked yet: the marker goes on the code once the page passes.

## Feature pages

- [CHARACTER_CREATION.md](../CHARACTER_CREATION.md)
- [CAMERA_MARKS.md](../CAMERA_MARKS.md)

## Register entries

<!-- the register history below is rendered from docs/bugs/bugs.json when the page is rendered -->

### [CENSUS-FLOOR-CEILING-NOT-DRAWN-73](../bugs/CENSUS-FLOOR-CEILING-NOT-DRAWN-73.md)

In the Census and Excise Office parts of the floor, a wall and the ceiling are not drawn, though the player still stands on them. State: fixed, fixed in v0.0.73-dev5; found in v0.0.73-dev3.

- 2026-12-11 fixed in source: a gated commit, v0.0.73-dev5 (8431bfe0d) (tests/test_actor_death_native.py FallListsNewMapTests (2 tests; they fail on the v0.0.73-dev4 sources and pass on the fix), gate 17913 on the branch v0.0.73-censusfall)
- 2026-12-11 17:37 +0200 seen again on v0.0.73-dev4: Seen again in v0.0.73-dev4 after a new game through character creation: leaving the clerk's room, a section of the office's floor, wall and ceiling is not drawn (a lower floor shows through it) while the player still stands on it. The section is the room piece the opening's back-room script belongs to. Loading the office directly draws it.
- 2026-12-11 23:48 +0200 shipped: the v0.0.73-dev5 snapshot build, v0.0.73-dev5 (492b54042, build 2026_12_11_v0.0.73-dev5_full-v0.0.73-dev5_492b540) (the delivered build's commit 492b54042 holds the fix commit 8431bfe0d (in its git history); it is the first delivered build that does)
- 2026-12-12 confirmed by a test: an emulated session at the reported spots, v0.0.73-dev5 (492b54042) (a scripted session on the v0.0.73-dev5 image placed the camera at the four reported spots of the Census and Excise Office from the entry's place rows: local 33 196 64 facing NE 063 tilt 23, local 82 205 64 facing NE 063 tilt 67, local 151 212 64 facing W 270 tilt 49 and facing W 288 tilt -39; the floor, the floor where the hole was reported and the ceiling are drawn, and the engine reported no surface or edge overflow at these spots)
- 2026-12-12 00:34 +0200 confirmed by a test: the census journey, v0.0.73-dev5 (492b54042, build 2026_12_11_v0.0.73-dev5_full-v0.0.73-dev5_492b540) (the census fall journey (journey_census_fall.txt) on the dev5 image at 32 MB Fast in FS-UAE: a new game through the opening, the script status and the office piece read on the docks, at the office load and a second later; all 10 of its checks passed)
- 2026-12-13 confirmed in play: a test session in the emulator, v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e) (A session played a new game through the prison ship and the registration into the Census and Excise Office and looked at the four reported views: the floor, the walls and the ceiling were all drawn, and the office's wall piece stayed in its place at every view.)
- 2026-12-13 23:05 +0200 confirmed by the maintainer: the maintainer, v0.0.73-dev11 (34bafaec1) (his own play on the Raspberry Pi 4B stick: a new game, the Census and Excise Office's second room after the paperwork)
- 2026-12-18 confirmed in play: a scripted test session, v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d) (The look book page `census-office-whole` (macro mechanics/interiors/census_office_whole) on the v0.0.75-dev1 image in FS-UAE at 32 MB Fast: at both reported spots of the Census and Excise Office the floor and, with the view turned up, the ceiling are drawn whole, and the overflow windows at both spots, looking down and looking up, show no frame short of surfaces or edges. The page passed; stills and a clip in the gallery.)
