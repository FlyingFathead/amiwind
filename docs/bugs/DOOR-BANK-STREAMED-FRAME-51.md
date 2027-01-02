# DOOR-BANK-STREAMED-FRAME-51: After a streamed crossing into another region frame, that frame's doors cannot be used: the engine reads only the start frame's door bank (830 of 1,102 entrances)

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 27 October 2026, in v0.0.53 |
| Last checked | 25 October 2026, in v0.0.51, a report (time not recorded) |
| Status reason | Fixed in v0.0.53; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 26 October 2026, time not recorded, in v0.0.52 |
| Closed | By someone not recorded, on 27 October 2026, time not recorded, in v0.0.53; the maintainer's approval not recorded; fixed |
| Where | engine/aga/src/aw_scene.c read_links, aimed_door, door_status (sv.name, not the logical frame) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 25 October 2026, in v0.0.51 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.53 |
| Severity | critical: Every region entrance (830 of 1,102) is dead once the player walks into its frame; five found in two hours of play |
| Family | Scene changes, arrivals and handoffs (`transitions-arrivals`) |
| CHIM | Engine streaming and memory ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_25_v0.0.51_final_d74cc652 |
| From commit | source 3c0c6c8, engine 3c0c6c8, CHIM world 3c0c6c8 |
| CHIM engine version | CHIM 0.2.2, engine 3c0c6c8, world format 0.12 |
| Platform or emulator | FS-UAE, JIT, A1200 profile, 32 MB Fast RAM |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.52 (26 October 2026)._

## Status: 26 October 2026

Open. Found on 25 October 2026 by the door audit (`tools/door_audit.py`), from the five dead entrances the maintainer
reported (CHIM-REGION-DOORS-NO-PROMPT-42). Not fixed in v0.0.52.

## Symptom

With `chim crossing 1` (the type 1 window, the default since v0.0.47) a walk into another region frame streams that
frame in, and the engine still names the start frame as the scene. The doors of the frame the player now stands in
give no prompt and cannot be used, although each is placed, linked and correct in its own frame; each of the five
reported ones was 14 to 35 map units from the player, inside the 56-unit reach. Of the 1,102 exterior entrances, all
usable on arrival by a level change, only 272 (the Balmora, Seyda Neen and Vivec town frames) are usable after walking
in: Grazelands 0 of 67, Azure's Coast 0 of 171, Red Mountain 0 of 12. Five were found in two hours of play.

## Where

`engine/aga/src/aw_scene.c`: `read_links` reads the door bank of the start frame's name, and `aimed_door`,
`door_status`, `AW_SceneActivate` and the door-ready check compare against it, while the frame the player stands in
is the logical scene (`logical_map` and `logical_offset`, already used for crossings). The hinged doors
(`aw_hinged_door.c`) have to be checked the same way.

## What has to be done

Read the door bank of the logical frame (or of every frame the window holds), with the player's eye moved by the
logical offset, in `read_links`, `aimed_door`, `door_status`, `AW_SceneActivate` and the door-ready check, and check
the hinged doors the same way. Then run the door audit again: every entrance must be usable after walking in, as it
is on arrival by a level change.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Open: found by the door audit (tools/door_audit.py, 2026-10-25 17:54 +0200 / 2026-10-25 15:54 UTC) from the five dead entrances the maintainer reported (CHIM-REGION-DOORS-NO-PROMPT-42). With chim crossing 1 (the type 1 window, default since v0.0.47) a walk into another region frame streams it and sv.name stays the start frame; aw_scene.c read_links reads doors-&lt;sv.name>.txt and aimed_door, door_status, AW_SceneActivate and the door_ready check compare against sv.name, while the frame the player stands in is the logical scene (logical_map, logical_offset, already used for crossings). Every one of the five doors is placed, linked and correct in its own frame; each was 14 to 35 map units from the player, inside the 56-unit reach, with no row read. Of the 1,102 exterior entrances, all usable on arrival by a level change, only 272 (the Balmora, Seyda Neen and Vivec town frames) are usable after walking in; Grazelands 0 of 67, Azure s Coast 0 of 171, Red Mountain 0 of 12. Fix: read the door bank of the logical frame (or of every frame the window holds), with the player s eye moved by the logical offset; check the hinged doors (aw_hinged_door.c) the same way. 2026-10-26 14:50 +0200 / 2026-10-26 12:50 UTC: fixed in source, b7af3db8, test tests/aga_scene_test.c (test_scene_links_preserve_state_and_find_hatch_floor: a streamed crossing seyda -> vf0000 picks vf0000's door from its own table with the eye shifted into its coordinates, the wall trace back in the running map, the timed door opening in the same frame; fails on the v0.0.52 aw_scene.c); in-game door audit across a crossing to do. Not covered yet: AW_SceneActivate and the hinged doors (aw_hinged_door.c). 2026-10-26 17:50 +0200 / 2026-10-26 15:50 UTC: the two paths left are covered. A script's Activate on a load door (AW_SceneActivate) now reads the door table of the frame the player stands in and takes only that frame's rows after a streamed crossing; before, it looped over the table read last (the start frame's when no pick had run since the crossing: the start frame's doors opened from the new frame, the new frame's were no doors). Test: tests/aga_scene_test.c (test_scene_links_preserve_state_and_find_hatch_floor: after seyda -> vf0000 by a streamed crossing, Activate on seyda's Registration entrance does nothing and on vf0000's mine entrance opens it; fails on 7cb82391's aw_scene.c). The hinged doors (aw_hinged_door.c) needed no change: CHIM places a streamed frame's placements at its window slot's offset, in the running map's coordinates like the player, so they are picked and turned with no shift; the game data has 11 exterior hinged doors in 6 cells, far under the 256-door table. A guard case in tests/aga_hinged_door_test.c (chim: a placement 2048 east and 1024 north of the start frame's origin, picked and opened from there) passes before and after. In-game audit across a crossing in v0.0.53-dev1/dev2 to do. 2026-10-26 21:58 +0200 / 2026-10-26 19:58 UTC: checked across a crossing on the v0.0.53-dev2 image. Natively, tools/door_engine_check.py (the engine's own aw_scene.c over the image's door banks, maps and directory, every region-frame door reached by a walk over a frame border from a neighbouring frame): 1,102 of 1,102 exterior entrances give the prompt, load their room by the use key and by Activate, and lead back out; the same image through the v0.0.52 aw_scene.c: 272. In game (FS-UAE, the dev2 engine and image, a teleport into a neighbouring frame and a noclip walk over the border, then walking at the door): the maintainer's five and four more entered (Yassu Mine, Nerano Ancestral Tomb, Tel Vos Dungeon, Indoranyon, Hanud, Pelagiad North Wall, Gnisis Abelmawia Hut, Ald-ruhn Council Club). Fixed in v0.0.53-dev1 (picking) and dev2 (Activate). Shipped in v0.0.53 (2026-10-26 23:48 +0200 / 2026-10-26 21:48 UTC): the door engine check, now part of every build, gives 1,102 of 1,102 after a walk over a frame border.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Scene changes, arrivals and handoffs (`transitions-arrivals`). Cell, region and scene changes keep the player, view, equipment and sound intact. See [families](README.md#families).

- [ACTOR-FRAME-FIT-MARGINAL-53](ACTOR-FRAME-FIT-MARGINAL-53.md): The v0.0.53-dev3 image stopped in the actor placement gate: Mivul Urvon (Vivec frame, reference 135239) no longer fits, after the shared table grew by the dancers groups
- [ARRIVAL-CEILING-28](ARRIVAL-CEILING-28.md): Coordinate arrivals start inside solid ceiling shell
- [AW-20260928-01](AW-20260928-01.md): Prison ship to deck transition is intermittently very slow or freezes (FS-UAE)
- [AW-20260929-04](AW-20260929-04.md): Loading artwork flashes after intro movie
- [AW25-01](AW25-01.md): Seyda Neen walking reaches water before the island handoff
- [CAST-DROPPED-AFTER-LOAD-73](CAST-DROPPED-AFTER-LOAD-73.md): A spell cast shortly after a load can be dropped without any message
- [CENSUS-JAIL-SPOT-NO-FLOOR-65](CENSUS-JAIL-SPOT-NO-FLOOR-65.md): The Seyda Neen jail spot in the census office has no floor under it
- [CHIM-32MB-SAVE-ENTRY-48](CHIM-32MB-SAVE-ENTRY-48.md): A save, a start or a console jump into a place marked for 32 MB of Fast RAM was not refused on 16 MB
- [CHIM-INTRO-TP-OTHER-TOWN-33](CHIM-INTRO-TP-OTHER-TOWN-33.md): During the intro stages, travelling to Balmora on CHIM loads Seyda Neen's intro-docks frame map: the player lands in empty water
- [DISTRICT-ARRIVAL-DRIFT-67](DISTRICT-ARRIVAL-DRIFT-67.md): After a teleport into three of Mournhold's districts the player does not stand still: 9 to 48 units of drift in four seconds
- [DISTRICT-DOOR-SIDE-WALL-NO-FOCUS-67](DISTRICT-DOOR-SIDE-WALL-NO-FOCUS-67.md): Two doors of the Royal Palace courtyard cannot be used from outside: the game focuses nothing when the player stands in front of them
- [DOOR-CHECK-SEA-STORE-NAMES-68](DOOR-CHECK-SEA-STORE-NAMES-68.md): The image's door check traced Solstheim's doors in the far sea's world and counted 83 of them as unreachable
- [DOOR-HALL-SWING-DIRECTION-48](DOOR-HALL-SWING-DIRECTION-48.md): The census hall door may open the opposite way from the original game: it turns to closed plus 90 degrees where the original rule gives closed minus 90
- [DOOR-MOVERS-NOT-IN-55](DOOR-MOVERS-NOT-IN-55.md): Gates, trapdoors and bar counter flaps do not move: only doors that turn on a vertical hinge open
- [DOOR-PRISON-MARKER-65](DOOR-PRISON-MARKER-65.md): An invisible door by the census office in Seyda Neen drops the player under the office floor
- [DOOR-USE-ACROSS-FRAME-EDGE-68](DOOR-USE-ACROSS-FRAME-EDGE-68.md): A load door that stands on the edge between two outdoor frames cannot be used from the far side: at Mournhold's ladder down to Bamz-Amschend, the use key does nothing where the way out arrives
- [DOOR-USE-BLOCKED-53](DOOR-USE-BLOCKED-53.md): 50 region-frame entrances cannot be used from where a player can stand: the use ray meets the entrance structure or the ground before the door, or there is no standing spot at it
- [DOOR-USE-COLLISION-FILLED-53](DOOR-USE-COLLISION-FILLED-53.md): 35 region-frame entrances cannot be reached through their converted collision: 24 Daedric shrine steps the player slides off, raised trapdoors under their tower hulls, Dwemer doors inside the terrain chunk
- [DRAUGR-GHOSTS-AFTER-BARROW-72](DRAUGR-GHOSTS-AFTER-BARROW-72.md): After leaving a Solstheim barrow, its draugr are drawn flickering on a creature outside
- [ENGINE-SCENE-NAME-BOUND-35](ENGINE-SCENE-NAME-BOUND-35.md): Scene links copied map names into 16-byte fields with strcpy
- [FOLLOW-CROSSING-ANY-FIGHT-SKIPPED-74](FOLLOW-CROSSING-ANY-FIGHT-SKIPPED-74.md): A follower with any fight in progress is left behind at a load door
- [INPUT-01](INPUT-01.md): Held Ctrl/Shift flight modifiers reset on cell changes
- [INTERIOR-SPAWN-UNDERWATER-41](INTERIOR-SPAWN-UNDERWATER-41.md): Vivec underworks rooms spawn under their water
- [INTRO-ROLES-30](INTRO-ROLES-30.md): NUM_FOR_EDICT bad-pointer crash on a Seyda Neen region change
- [LOAD-CLIENT-HALF-CONNECTED-67](LOAD-CLIENT-HALF-CONNECTED-67.md): A model file a map needs that is missing, or a bad server message, leaves the game on the loading screen: the client stops reading the map half connected
- [LOAD-ERROR-NOT-NAMED-67](LOAD-ERROR-NOT-NAMED-67.md): A place that cannot be reached or loaded is not named on screen: a dbg tp refusal is a console line only, and the failed-load box says only to look at the console
- [LOAD-FATAL-ERRORS-67](LOAD-FATAL-ERRORS-67.md): Memory that runs out or a damaged map file while a place loads ends the game instead of going back where the player was
- [MOURNHOLD-BAZAAR-UNDER-WATER-67](MOURNHOLD-BAZAAR-UNDER-WATER-67.md): Mournhold's Great Bazaar is under water: the player arrives and walks below a water surface, with the breath bar on, and drowns
- [PUNCH-3P-HEART-CHAMBER-67](PUNCH-3P-HEART-CHAMBER-67.md): After a teleport to the Heart Chamber the player's punch at a dreamer does not land or does not show in third-person view; in first person it works
- [PURSUER-GOES-THROUGH-DOOR-74](PURSUER-GOES-THROUGH-DOOR-74.md): A guard in pursuit goes through a load door with the player
- [ROOM-ARRIVAL-FLOODED-ON-ROOF-67](ROOM-ARRIVAL-FLOODED-ON-ROOF-67.md): Arriving in a flooded room puts the player on top of the room instead of in its water (Sotha Sil, Outer Flooded Halls)
- [ROOM-ARRIVAL-STAND-NO-SPOT-67](ROOM-ARRIVAL-STAND-NO-SPOT-67.md): About 146 room arrivals still find no place to set the player down (flooded rooms closed above, markers inside solid geometry)
- [ROOM-EMPTY-START-ON-REFERENCES-67](ROOM-EMPTY-START-ON-REFERENCES-67.md): The start of a room without scenery is the middle of the box around its references: the player lands on a person or falls
- [SEYDA-TRANSITION-29](SEYDA-TRANSITION-29.md): v0.0.29-dev1: Cell/sub-cell passage problems around Seyda Neen
- [TP-BAZAAR-ARRIVAL-UNDER-FLOOR-67](TP-BAZAAR-ARRIVAL-UNDER-FLOOR-67.md): The teleport to Mournhold's Great Bazaar leaves the player under the district's floor, in water
- [TRANSITION-EQUIPMENT-29](TRANSITION-EQUIPMENT-29.md): Carried torch blinks out on cell/sub-cell arrival
- [TRANSITION-VIEW-29](TRANSITION-VIEW-29.md): Automatic cell handoff forgets mouse orientation
- [TRANSITION-VOICE-29](TRANSITION-VOICE-29.md): Automatic cell handoff cuts active speech
- [VIEW-AUTOCENTER-29](VIEW-AUTOCENTER-29.md): Reported viewport/yaw resets while walking or crossing cells

Related bugs in other categories:

- [DOOR-ENTRANCE-AUDIT-51](DOOR-ENTRANCE-AUDIT-51.md): Requested: an entrance check in every build: each exterior entrance of the original must have a door that leads into its interior, found from the map, missing ones listed

<!-- END GENERATED CATEGORY -->
