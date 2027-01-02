# Look book page PRISON-SHIP-UPPER-DECK-WHOLE

_Generated from tests/lookbook/pages.json with AmiWind v0.0.79-dev3._

The Imperial Prison Ship's upper deck is drawn with its floors and walls.

## What the maintainer confirmed

On the upper deck of the prison ship, right after the stairs and at the top of them, the ship's own floors and walls are drawn with the placed objects and the people: every frame there fits the renderer's surface and edge tables, so nothing of the view is dropped.

- 2026-12-11, on v0.0.73-dev3: the maintainer's report of the regression on the v0.0.73-dev3 image, seen again on v0.0.73-dev4: right after the stairs the ship's floors and walls had always been drawn before; measured at that camera, the v0.0.71 image draws the deck whole with no shortage

## How it is checked

A scripted session step of the look book (`tests/lookbook/prison_ship_upper_deck_whole.txt`), run with every other page in one emulator session on every development build before it is delivered. Its numbers are the check; its pictures are compared with their references where it has them.

- picture `prison-deck-first`: the maintainer's spot on the upper deck right after the stairs, with the debug HUD
- picture `prison-stairs-first`: the top of the stairs, the spot of the sighting on v0.0.73-dev4, with the debug HUD

Its spots are the register's own place rows, written as camera marks when the session is composed (`tools/camera_marks.py from-register`), never typed in the page:

- spot `prison-deck` (the upper deck right after the stairs): PRISON-SHIP-UPPER-DECK-WORLD-GONE-73: local -39 310 43, facing S 159, tilt P:4 (debug HUD); recalled on map `prison` at -39 310 43, yaw 291, pitch 4
- spot `prison-stairs` (the top of the stairs, the sighting on v0.0.73-dev4): PRISON-SHIP-UPPER-DECK-WORLD-GONE-73 sighting 1 (v0.0.73-dev4): local -18 345 43, facing S 173, tilt P:0 (debug HUD); recalled on map `prison` at -18 345 43, yaw 277, pitch 0

- frame check `prison-deck`: 10 seconds with the renderer's shortage reports on (`r_reportsurfout`, `r_reportedgeout`); any "Short N surfaces" or "Short roughly N edges" line fails the page, with the number of frames and the largest shortage
- frame check `prison-stairs`: 10 seconds with the renderer's shortage reports on (`r_reportsurfout`, `r_reportedgeout`); any "Short N surfaces" or "Short roughly N edges" line fails the page, with the number of frames and the largest shortage

- each spot is the register entry's own place row, recalled as a camera mark: the engine answers in place, and the position (aw_pos), the map, first person and the view's pitch (dbg camera) are the mark's
- the surfaces missing at the spot, measured: the renderer's own count of the view's surfaces and edges it had no room for (r_outofsurfaces, r_outofedges), printed every such frame; 10 seconds at each spot with the reports on, any frame short of surfaces or edges fails the page, with the number of frames and the largest shortage
- the session placed the camera marks composed from the register (its prep.log), else every spot page of it fails

Status: checked on every development build.

## The code it lives in

- `tools/room_map_dressing.py`: `carry` (the hold's small decorations: none under the default method, so the upper deck's views fit the surface table)
- `engine/aga/src/r_main.c`: `R_RenderView_` (the frame's surface and edge shortage reports (r_reportsurfout, r_reportedgeout))
- `tools/camera_marks.py`: `register_mark`, `yaw_from_heading` (the spots written as camera marks from the register's place rows)

## The code it guards

No code is marked yet: the marker goes on the code once the page passes.

## Feature pages

- [SHIP_INTERIOR.md](../SHIP_INTERIOR.md)
- [CAMERA_MARKS.md](../CAMERA_MARKS.md)

## Register entries

<!-- the register history below is rendered from docs/bugs/bugs.json when the page is rendered -->

### [PRISON-SHIP-UPPER-DECK-WORLD-GONE-73](../bugs/PRISON-SHIP-UPPER-DECK-WORLD-GONE-73.md)

On the upper deck of the Imperial Prison Ship the ship's floors and walls are not drawn: only the placed objects and people show. State: fixed, fixed in v0.0.73-dev5; found in v0.0.73-dev3.

- 2026-12-11 fixed in source: a gated commit, v0.0.73-dev5 line (ff35b6c36, merged 81e6f3fd5) (tests/test_room_map_dressing.py test_the_budget_keeps_the_hold_as_it_was (fails on the code of v0.0.72-dev3 to v0.0.73-dev4); gate 17911 passed)
- 2026-12-11 17:22 +0200 seen again on v0.0.73-dev4: Seen again in v0.0.73-dev4 at the top of the stairs: the decorations drawn, the walls and floor not.
- 2026-12-11 23:48 +0200 shipped: the v0.0.73-dev5 snapshot build, v0.0.73-dev5 (492b54042, build 2026_12_11_v0.0.73-dev5_full-v0.0.73-dev5_492b540) (the delivered build's commit 492b54042 holds the fix commits ff35b6c36, 81e6f3fd5 (in its git history); it is the first delivered build that does)
- 2026-12-12 confirmed by a test: an emulated session at the reported spots, v0.0.73-dev5 (492b54042) (a scripted session on the v0.0.73-dev5 image placed the camera at the two reported spots of the Imperial Prison Ship from the entry's place rows: local -39 310 43 facing S 160 tilt 2, and local 14 269 44 facing S 167 tilt 12, each also turned west; the upper deck, its walls, tables and the people on it are drawn, and the engine reported no surface or edge overflow)
- 2026-12-13 confirmed in play: a test session in the emulator, v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e) (A session put the camera at the reported spot on the prison ship's upper deck, taken from the entry's own place, and looked ahead, around, up and down: the ship's plank walls, the doorway to the deck below and the floor were all drawn.)
- 2026-12-18 confirmed in play: a scripted test session, v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d) (The look book page `prison-ship-upper-deck-whole` (macro mechanics/interiors/prison_ship_upper_deck_whole) on the v0.0.75-dev1 image in FS-UAE at 32 MB Fast: at both reported spots of the Imperial Prison Ship's upper deck its floors and walls are drawn, and the overflow windows at both show no frame short of surfaces or edges. The page passed; stills and a clip in the gallery.)
