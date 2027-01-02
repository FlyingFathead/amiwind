# CAST-DROPPED-AFTER-LOAD-73: A spell cast shortly after a load can be dropped without any message

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 13 December 2026, in v0.0.73-dev9 |
| Last checked | 13 December 2026, in v0.0.73-dev9, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e), 13 December 2026. |
| Filed | By a worker, on 10 December 2026 at 23:52 UTC, in v0.0.73-dev2 |
| Closed | By the developer, on 13 December 2026 at 13:28 UTC, in v0.0.73-dev9; the maintainer was not asked; fixed (11e434e) |
| Where | casting right after arriving through a load (a door, a Recall, a teleport), when the new place's clock stands within one cast's length after the time of the last cast in the previous place |
| Map | `rid3587e40b7` (interior, Tribunal; map file `maps/rid3587e40b7.chim`) |
| Coordinates | local 62 0 112; facing W 270, tilt P:0; cell Mournhold, Royal Palace: Reception Area; from a picture's debug HUD |
| First noticed | 10 December 2026, in v0.0.73-dev2 |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | fixed in v0.0.73-dev4 |
| Severity | medium: the cast does nothing and says nothing; casting again a moment later works |
| Family | Scene changes, arrivals and handoffs (`transitions-arrivals`) |
| Feature | Player casting (`casting`) |
| Playtest version | v0.0.73-dev2 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | FS-UAE, JIT, 2 MB Chip and 32 MB Fast (the test session harness) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.73-dev3 (eb19ccc8, after v0.0.73-dev2) | 2026-12-11 | gate 17464 | A cast just after a load goes off: the one-cast lock and a held cast end with the place they began in; 50 Recalls each cast 2 s after an arrival all went off in the confirming run |
| shipped | the v0.0.73-dev4 snapshot build | v0.0.73-dev4 (3cbaec7ae, build 2026_12_11_v0.0.73-dev4_full-v0.0.73-dev4_3cbaec7) | 2026-12-11 15:32 +0200 | the delivered build's commit 3cbaec7ae holds the fix commit eb19ccc8 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |
| confirmed in play | a test session in the emulator | v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e) | 2026-12-13 | A session cast the Recall spell through the game's own cast at once after each of eight arrivals in Mournhold's Royal Palace Reception Area by a load; every cast took the player back to the Mark in Seyda Neen within a second of the cast, the sixth included | A spell cast just after a load goes off; on v0.0.73-dev2 the sixth such cast was dropped without a message |
| confirmed in play | a test session in the emulator | v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e) | 2026-12-13 | The same session run a second time (2 sessions, 16 casts in all): eight Recall casts at once after eight arrivals by a load, each taking the player back to the Mark in Seyda Neen within two seconds | A spell cast just after a load goes off every time |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-10: reported in v0.0.73-dev2
- 2026-12-11: fixed in source: a gated commit, v0.0.73-dev3 (eb19ccc8, after v0.0.73-dev2); gate 17464: A cast just after a load goes off: the one-cast lock and a held cast end with the place they began in; 50 Recalls each cast 2 s after an arrival all went off in the confirming run
- 2026-12-11 15:32 +0200: shipped: the v0.0.73-dev4 snapshot build, v0.0.73-dev4 (3cbaec7ae, build 2026_12_11_v0.0.73-dev4_full-v0.0.73-dev4_3cbaec7); the delivered build's commit 3cbaec7ae holds the fix commit eb19ccc8 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it
- 2026-12-13: confirmed in play: a test session in the emulator, v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e); A session cast the Recall spell through the game's own cast at once after each of eight arrivals in Mournhold's Royal Palace Reception Area by a load; every cast took the player back to the Mark in Seyda Neen within a second of the cast, the sixth included: A spell cast just after a load goes off; on v0.0.73-dev2 the sixth such cast was dropped without a message
- 2026-12-13: confirmed in play: a test session in the emulator, v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e); The same session run a second time (2 sessions, 16 casts in all): eight Recall casts at once after eight arrivals by a load, each taking the player back to the Mark in Seyda Neen within two seconds: A spell cast just after a load goes off every time

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Scene changes, arrivals and handoffs (`transitions-arrivals`). Cell, region and scene changes keep the player, view, equipment and sound intact. See [families](README.md#families).

- [ACTOR-FRAME-FIT-MARGINAL-53](ACTOR-FRAME-FIT-MARGINAL-53.md): The v0.0.53-dev3 image stopped in the actor placement gate: Mivul Urvon (Vivec frame, reference 135239) no longer fits, after the shared table grew by the dancers groups
- [ARRIVAL-CEILING-28](ARRIVAL-CEILING-28.md): Coordinate arrivals start inside solid ceiling shell
- [AW-20260928-01](AW-20260928-01.md): Prison ship to deck transition is intermittently very slow or freezes (FS-UAE)
- [AW-20260929-04](AW-20260929-04.md): Loading artwork flashes after intro movie
- [AW25-01](AW25-01.md): Seyda Neen walking reaches water before the island handoff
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

<!-- END GENERATED CATEGORY -->
