# PUNCH-3P-HEART-CHAMBER-67: After a teleport to the Heart Chamber the player's punch at a dreamer does not land or does not show in third-person view; in first person it works

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 7 December 2026, in v0.0.72-dev7 |
| Last checked | 7 December 2026, in v0.0.71, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.71 (5fadedf28, build 2026_12_02_v0.0.71_full-v0.0.71-reuse-check_0978884), 7 December 2026. |
| Filed | By the maintainer, on 19 November 2026, time not recorded, in v0.0.67-dev3 |
| Closed | By a worker, on 7 December 2026 at 19:00 UTC, in v0.0.72-dev7; the maintainer was not asked; fixed (5fadedf, gate 15001) |
| Where | the Heart Chamber (Akulakhan's Chamber), reached with a debug teleport; punching a dreamer worker in third-person view; after a teleport on to Ald'ruhn, punches in third-person view work again, so it is tied to that chamber or to the player's state after arriving there |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 18 November 2026, in v0.0.67-dev2 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | fixed in v0.0.71 |
| Severity | medium: hand-to-hand fighting in third-person view fails in the final chamber of the main quest |
| Family | Scene changes, arrivals and handoffs (`transitions-arrivals`) |
| Feature | The fight in the chamber of the Heart (`quest-main-ending-chamber-fight`) |
| Playtest version | v0.0.67-dev2 |
| From commit | source 0d6f7ab, engine 0d6f7ab, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine 0d6f7ab, world format 0.11 |
| Unknown because | the build receipt does not record the world commit |
| Platform or emulator | the v0.0.67-dev2 image (playtest) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| confirmed in play | a play check on the v0.0.71 release image | v0.0.71 (5fadedf28, build 2026_12_02_v0.0.71_full-v0.0.71-reuse-check_0978884) | 2026-12-03 | a scripted session without warp at 32 MB Fast: a teleport to Akulakhan's Chamber with god mode on, the fists readied with F, swings by the mouse button at Dagoth Ur 42 units away: two in first person and three in third person, each with its own combat line for the player (all missed by the roll, chance 2 to 4 percent); the third-person clip shows the player's arms rise in each swing and come down again | after a teleport to the chamber a punch shows and is resolved in third person as in first person |
| shipped | the v0.0.71 release build | v0.0.71 (5fadedf28) | 2026-12-03 15:15 +0200 | the delivered build's commit 5fadedf28 holds the fix commit 5fadedf2 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |
| fixed in source | a gated commit | v0.0.71 (5fadedf2) | 2026-12-04 | gate 15001 | a punch shows and is resolved in third person after a teleport to the Heart Chamber; seen in play on the v0.0.71 release image (the cause was never named; the release holds the fix) |
| confirmed in play | a play check on the v0.0.71 release image | v0.0.71 (5fadedf28, build 2026_12_02_v0.0.71_full-v0.0.71-reuse-check_0978884) | 2026-12-07 | closing record: the play confirmation of 2026-12-03 read against the whole entry: after a teleport to the chamber, punches in first and in third person | after a teleport to the Heart Chamber a punch shows and is resolved in third person as in first person, which is the whole entry |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-18: reported in v0.0.67-dev2
- 2026-11-18: v0.0.67-dev2: Registered as its own entry, not as PLAYER-READY-THIRDPERSON-38: that entry is the third-person body's missing fists-up and draw animation everywhere, while this one is tied to one place (third-person punches work again after a teleport ...
- 2026-12-03: confirmed in play: a play check on the v0.0.71 release image, v0.0.71 (5fadedf28, build 2026_12_02_v0.0.71_full-v0.0.71-reuse-check_0978884); a scripted session without warp at 32 MB Fast: a teleport to Akulakhan's Chamber with god mode on, the fists readied with F, swings by the mouse button at Dagoth Ur 42 units away: two in first person and three in third person, each with its own combat line for the player (all missed by the roll, chance 2 to 4 percent); the third-person clip shows the player's arms rise in each swing and come down again: after a teleport to the chamber a punch shows and is resolved in third person as in first person
- 2026-12-03 15:15 +0200: shipped: the v0.0.71 release build, v0.0.71 (5fadedf28); the delivered build's commit 5fadedf28 holds the fix commit 5fadedf2 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it
- 2026-12-04: fixed in source: a gated commit, v0.0.71 (5fadedf2); gate 15001: a punch shows and is resolved in third person after a teleport to the Heart Chamber; seen in play on the v0.0.71 release image (the cause was never named; the release holds the fix)
- 2026-12-07: confirmed in play: a play check on the v0.0.71 release image, v0.0.71 (5fadedf28, build 2026_12_02_v0.0.71_full-v0.0.71-reuse-check_0978884); closing record: the play confirmation of 2026-12-03 read against the whole entry: after a teleport to the chamber, punches in first and in third person: after a teleport to the Heart Chamber a punch shows and is resolved in third person as in first person, which is the whole entry

<!-- END GENERATED TIMELINE -->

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

- [PLAYER-READY-THIRDPERSON-38](PLAYER-READY-THIRDPERSON-38.md): Third-person player lacks fists-up and weapon-draw animation

<!-- END GENERATED CATEGORY -->
