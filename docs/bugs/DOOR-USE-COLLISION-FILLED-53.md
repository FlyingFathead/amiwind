# DOOR-USE-COLLISION-FILLED-53: 35 region-frame entrances cannot be reached through their converted collision

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 28 October 2026, in v0.0.54 |
| Last checked | 26 October 2026, in v0.0.53-dev2, a report (time not recorded) |
| Status reason | Fixed in v0.0.54-dev2; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 27 October 2026, time not recorded, in v0.0.53 |
| Closed | By someone not recorded, on 28 October 2026, time not recorded, in v0.0.54; the maintainer's approval not recorded; fixed |
| Where | CHIM collision at load doors: tower and fort hulls, terrain chunks (region frames) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 26 October 2026, in v0.0.53-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.54-dev2 |
| Severity | medium: 10 of 1,102 exterior entrances cannot be entered; the other 1,092 can |
| Family | Scene changes, arrivals and handoffs (`transitions-arrivals`) |
| CHIM | Engine streaming and memory ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_26_v0.0.53-dev2_dev2_eb5511aa |
| From commit | source eb5511a, engine eb5511a, CHIM world eb5511a |
| CHIM engine version | CHIM 0.2.2, engine eb5511a, world format 0.13 |
| Platform or emulator | not in game (found by the native door engine check over the image) |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.53 (27 October 2026)._

## Status: 27 October 2026

Open, scheduled for v0.0.54. Found on 26 October 2026 by the door engine check of the v0.0.53 builds (the engine's own
door code over the finished image), after the doorway slack of
[DOOR-USE-BLOCKED-53](../BUGS.md) had made the other entrances usable. The fix changes the CHIM world's collision, so
it comes with a v0.0.54 build; `config/door-check-baseline.json` holds 1,067 usable entrances until then.

## Symptom

35 of the 1,102 exterior entrances keep the use key out of reach, because the converted collision fills the space the
player needs at the door:

- 24 Daedric shrine doors whose step collision is steeper than the walk, so the player slides back down the steps
  (confirmed in game at Kaushtarari and Ebernanit);
- 7 raised trapdoors under their tower or fort hulls (the Redoran guard towers of Ald-ruhn and Maar Gan, the Ald Velothi
  outpost, the Indarys Manor fort): the hull is solid from 2 to 44 units above the trapdoor;
- 2 Dwemer doors (Nchuleft, Bthungthumz) inside the frame's terrain chunk collision, which stands 90 to 124 units over
  the threshold where the original ground is at the threshold;
- an Ald-ruhn Redoran hut door and the Unmarked Shipwreck's upper trapdoor.

## Where

The CHIM collision at load doors in the region frames: the expanded standing hull of curved shrine steps, the tower and
fort hulls, and the terrain chunks near doors.

## What has to be done

Check each class against the original (OpenMW) and fix the collision conversion, not the doors one by one; then the
door engine check's usable count goes up to 1,102 and its baseline with it.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.54-dev2 (80988f21 last, gate 4235; in the v0.0.54 release): 34 of the 35 entrances can be used: the standing-room table (the Redoran guard tower, the Daedric shrine entry), the exact plate bevels and the original ground around doors in a dip; the build's door check over every exterior entrance passed in the dev2 and release images. The Unmarked Shipwreck's upper trapdoor stays listed in config/door-check-known.json: its tilted deck is steeper than the walk. Not checked in game yet.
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
- [DOOR-BANK-STREAMED-FRAME-51](DOOR-BANK-STREAMED-FRAME-51.md): After a streamed crossing into another region frame, that frame s doors cannot be used: the engine reads only the start frame s door bank (830 of 1,102 entrances)
- [DOOR-CHECK-SEA-STORE-NAMES-68](DOOR-CHECK-SEA-STORE-NAMES-68.md): The image's door check traced Solstheim's doors in the far sea's world and counted 83 of them as unreachable
- [DOOR-HALL-SWING-DIRECTION-48](DOOR-HALL-SWING-DIRECTION-48.md): The census hall door may open the opposite way from the original game: it turns to closed plus 90 degrees where the original rule gives closed minus 90
- [DOOR-MOVERS-NOT-IN-55](DOOR-MOVERS-NOT-IN-55.md): Gates, trapdoors and bar counter flaps do not move: only doors that turn on a vertical hinge open
- [DOOR-PRISON-MARKER-65](DOOR-PRISON-MARKER-65.md): An invisible door by the census office in Seyda Neen drops the player under the office floor
- [DOOR-USE-ACROSS-FRAME-EDGE-68](DOOR-USE-ACROSS-FRAME-EDGE-68.md): A load door that stands on the edge between two outdoor frames cannot be used from the far side: at Mournhold's ladder down to Bamz-Amschend, the use key does nothing where the way out arrives
- [DOOR-USE-BLOCKED-53](DOOR-USE-BLOCKED-53.md): 50 region-frame entrances cannot be used from where a player can stand: the use ray meets the entrance structure or the ground before the door, or there is no standing spot at it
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

- [CHIM-REGION-DOORS-NO-PROMPT-42](CHIM-REGION-DOORS-NO-PROMPT-42.md): Doors in CHIM region cells show no entrance at all (no prompt, not even Interior unavailable), e.g. every door in Khuul
- [DOOR-ENTRANCE-AUDIT-51](DOOR-ENTRANCE-AUDIT-51.md): Requested: an entrance check in every build: each exterior entrance of the original must have a door that leads into its interior, found from the map, missing ones listed
- [DOOR-USE-COLLISION-EXPANSIONS-68](DOOR-USE-COLLISION-EXPANSIONS-68.md): 13 exterior entrances of Solstheim and Mournhold cannot be reached in the converted collision: no standing spot at the threshold, or the door out of the use reach

<!-- END GENERATED CATEGORY -->
