# DOOR-USE-BLOCKED-53: 50 region-frame entrances cannot be used from where a player can stand: the use ray meets the entrance structure or the ground before the door, or there is no standing spot at it

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 27 October 2026, in v0.0.53 |
| Last checked | 26 October 2026, in v0.0.53-dev2, a report (time not recorded) |
| Status reason | Fixed in v0.0.53; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 27 October 2026, time not recorded, in v0.0.53 |
| Closed | By someone not recorded, on 27 October 2026, time not recorded, in v0.0.53; the maintainer's approval not recorded; fixed |
| Where | CHIM region frames: collision at exterior load doors (aw_scene.c aimed_door wall trace) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 26 October 2026, in v0.0.53-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.53 |
| Severity | high: Doors the player cannot enter: Daedric shrines, Dwemer ruins, tombs, forts and guard towers, 50 of 830 region-frame entrances |
| Family | Scene changes, arrivals and handoffs (`transitions-arrivals`) |
| CHIM | Engine streaming and memory ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_26_v0.0.53-dev2_dev2_eb5511aa |
| From commit | source eb5511a, engine eb5511a, CHIM world eb5511a |
| CHIM engine version | CHIM 0.2.2, engine eb5511a, world format 0.13 |
| Platform or emulator | FS-UAE, JIT, A1200 profile, 64 MB Fast RAM |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Open (2026-10-26 21:58 +0200 / 2026-10-26 19:58 UTC): found by the new wall check of tools/door_engine_check.py on the v0.0.53-dev2 image. 50 of the 830 region-frame exterior entrances cannot be used from any spot a player can stand on in front of them (straight out from the door's face and toward the room's way-out arrival, at the 56-unit use reach and nearer, looking at the middle, upper and lower part): the use ray meets another placement 1 to 33 units before the door (21: the Daedric shrine oval doors of Kaushtarari, Zergonipal, Assurdirapal, Ebernanit, Ashalmimilkala, Bal Ur, Ashalmawia, Maelkashishi, Assarnatamat, Bal Fell; the Rethan and Indarys Manor fort doors; the End of the World renter rooms; the Neglected Shipwreck cabin), no standing spot within 48 units above the threshold (18: Dwemer ruin doors of Arkngthand, Nchuleft, Dagoth Ur Outer Facility, Sorkvild's Tower; Redoran guard tower and outpost trapdoors; Sarys and Odirniran tombs), the ground in front of the door within the ray (9: Velothi tombs and caves such as Andas, Orethi, Senim, Mababi, Sargon, Zenarbael, Endusal, Bthungthumz) or out of reach (2). Seen in game the same evening (FS-UAE, dev2): Kaushtarari and Ebernanit shrines (no prompt; the player stops 63 units from the door), Sadrith Mora Gateway Inn North Wing (no prompt, the ground 13 units above the threshold) and Arkngthand (the use ray meets the doorway arch 8 units before the door; the ground in front lies over the door's lower part). The original LAND at these doors is at the threshold, so the blocking is in the converted collision of the entrance structures and the ground in front of them, not in the original. The full list: door-engine-check.md of the build (private). The count of usable doors with the wall traced (1,052) is in config/door-check-baseline.json and may only go up. 2026-10-26 23:15 +0200 / 2026-10-26 21:15 UTC: fixed in source for 40 of the 50. Cause of the largest class: the converted collision of an entrance (the Daedric shrine oval doorways, the Rethan and Indarys fort doors, the End of the World renter rooms, the Neglected Shipwreck cabin; the doorway of some Velothi tombs and caves) closes the doorway 1 to 11 units in front of the door's use box, and aw_scene.c aimed_door refused the use when any surface lay more than 1 unit before the box. Now the doorway slack DOOR_USE_SLACK (16 units) lets the use ray meet a surface that near before the door; a wall farther out still refuses it (tests/aga_scene_test.c: 8 units passes, 24 refused; fails on e088083d's aw_scene.c). The door engine check reads the engine's value and its standing model was made closer to the game (a player may stand up to 80 units over the threshold on the doorway structure itself, and on a trapdoor). On the v0.0.53-dev2 image with the new rule: 1,092 of 1,102 usable with the wall traced (was 1,052), all 1,102 after walking in. The CHIM world is not re-keyed: the change is in the engine and the check only. The 10 left are DOOR-USE-COLLISION-FILLED-53 (v0.0.54). 2026-10-26 23:37 +0200 / 2026-10-26 21:37 UTC: in game on the dev2 image with gate 4068's engine (the doorway slack): the Gateway Inn North Wing (Sadrith Mora) and Arkngthand now prompt and enter (the use ray meets their doorway 12 and 7 units before the door); Kaushtarari and Ebernanit still do not: the player slides back down the shrine steps to 62 units from the door, out of the 56-unit reach. The door engine check now also requires a walkable floor where the player stands (Quake's 0.7 normal) and tries spots beside the line out from the door; like for like on the dev2 image: 1,036 usable with the wall traced with the old 1-unit rule, 1,067 with the doorway slack (+31). The 35 left, among them every Daedric shrine whose steps slide, are DOOR-USE-COLLISION-FILLED-53 (v0.0.54). Shipped in v0.0.53 (2026-10-26 23:53 +0200 / 2026-10-26 21:53 UTC): the doorway slack is in; all 1,102 entrances usable after walking in and both ways, 1,067 with the wall traced (+31). The 35 left are DOOR-USE-COLLISION-FILLED-53, v0.0.54.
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

- [CHIM-REGION-DOORS-NO-PROMPT-42](CHIM-REGION-DOORS-NO-PROMPT-42.md): Doors in CHIM region cells show no entrance at all (no prompt, not even Interior unavailable), e.g. every door in Khuul
- [DOOR-ENTRANCE-AUDIT-51](DOOR-ENTRANCE-AUDIT-51.md): Requested: an entrance check in every build: each exterior entrance of the original must have a door that leads into its interior, found from the map, missing ones listed

<!-- END GENERATED CATEGORY -->
