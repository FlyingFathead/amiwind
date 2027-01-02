# CHIM-32MB-SAVE-ENTRY-48: a save, a start or a console jump into a place marked for 32 MB of Fast RAM was not refused on 16 MB

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 24 October 2026, in v0.0.48 |
| Last checked | 23 October 2026, in v0.0.48-dev2, a report (time not recorded) |
| Status reason | Fixed in v0.0.48; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By someone not recorded, on 24 October 2026, time not recorded, in v0.0.48 |
| Closed | By someone not recorded, on 24 October 2026, time not recorded, in v0.0.48; the maintainer's approval not recorded; fixed |
| Where | aw_save.c AW_SaveRead, aw_scene.c load_scene / quick_go, host_cmd.c map / changelevel / load |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 23 October 2026, in v0.0.48-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.48 |
| Severity | high: loading a save made in a marked room or frame on a 16 MB start loads a place the zone does not fit |
| Family | Scene changes, arrivals and handoffs (`transitions-arrivals`) |
| CHIM | Engine streaming and memory ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source 7f5d043, engine 7f5d043, CHIM world 7f5d043 |
| CHIM engine version | CHIM 0.2.1, engine 7f5d043, world format 0.12 |
| Platform or emulator | not in game (found by reading the engine's entry paths; engine tests only) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-23: reported in v0.0.48-dev2
- 2026-10-23: CHIM-32MB-SAVE-ENTRY-48 fixed; BUILD-ACTOR-MODEL-UNSUPPORTED-48 closed, ACTOR-MODEL-ERROR-UNNAMED-48 registered: CHIM-32MB-SAVE-ENTRY-48: on 16 MB of Fast RAM (or Extra RAM off) a save, a start or a console jump into a room or frame marked ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.48 (23 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 23 October 2026](#status-23-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 23 October 2026

Fixed in v0.0.48 (branch v0.0.48-fix-32mb-saves, 23 October 2026). Engine tests pass; not yet seen in a build or in
the game.

## Symptom

The builder marks the CHIM rooms and region frames that need 32 MB of Fast RAM (`"_chim_room_fast_mb" "32"`,
`"_chim_frame_fast_mb" "32"` in the map's worldspawn; CHIM-ROOM-16MB-REFUSAL-48 and CHIM-FRAME-16MB-REFUSAL-48 in
the [register](../BUGS.md)). On 16 MB (or with Options > Video > Extra RAM off) the
engine refused only the two walking ways in: the door of a marked room and the crossing into a marked frame. Every
other way loaded the place anyway, with the zone the marked place does not fit:

- loading a save made inside a marked room or frame (the Load game menu, the quick load, "Load your last save" on
  the death screen);
- a start that lands in one (a quick start, a direct-start build's start line);
- the console: `dbg tp <name>`, `dbg tp X Y [Z]`, the camera marks, the silt strider, a door out of a room into a
  marked frame, and a raw `map`, `changelevel` or Quake `load`.

## Where

`engine/aga/src/aw_save.c` AW_SaveRead, `engine/aga/src/aw_scene.c` (load_scene, quick_go),
`engine/aga/src/host_cmd.c` (Host_Map_f, Host_Changelevel_f, Host_Loadgame_f). The builder marks are unchanged.

## How it happened

The room check (AW_SceneRoomRefuse) was placed at the door, and the frame check (AW_SceneFrameRefuse) at the
crossing in AW_SceneTick. The save load and the other scene changes issue their own `map` command and never asked
either check.

## Why it was not caught

The engine tests covered the door and the crossing only; the frame entry's status already named the gap ("a start
or a saved game inside a marked frame is not refused").

## Reproduction

On a 16 MB start (or Extra RAM off), save inside a marked room on a 32 MB machine, then load that save; or type
`dbg tp <marked room>`: the place loads.

## Repair

One check for every entry, AW_SceneEntryRefuse (aw_scene.c): the room mark or the frame mark of the target map,
and for a save also the frame that holds the saved position when it lies past the scene's own core (a save written
after a streamed crossing). On less Fast RAM nothing is left or loaded; the same screen as at a door says why
("Sorry, but this interior cannot be run with 16MB of Fast RAM." / "this area" for a frame, "Press ENTER to
return.") over the loading art. ENTER returns to:

- the main menu for a save load or a start (AW_SaveRead returns 2: refused and handled, so the Load game menu and
  the death screen close; there is no previous place to return to, or it is the death screen);
- the game where the player stood for a console jump during play (dbg tp, the strider, a door, a raw `map`); the
  main menu when no game runs.

Callers: AW_SaveRead through the hook `aw_save_entry_refuse` (bound in aw_debug.c), load_scene (every scene change
except a region crossing, which the tick checks), quick_go, and AW_SceneMapRefuse in Host_Map_f,
Host_Changelevel_f and Host_Loadgame_f before the running game is left (a scene change this file started itself
passes, as it was checked already).

## Verification

`tests/aga_scene_test.c` (a save in a marked room and in a marked frame, Extra RAM off, dbg tp to a marked room
during play, a raw map during play and from the main menu, a quick start refused and the same start going on with
32 MB, the pending start's own map command passing), `tests/aga_chim_save_test.c` (the load asks the check with
the saved scene and position before anything is queued; refused: 2, no map command, nothing pending), and
`tests/test_chim_room_fast_ram.py` (every entry asks the check before it leaves the game). In-game check on a
16 MB start pending.

## Prevention

The source test pins the check in each entry path; a new entry path that issues `map` itself still meets the check
in Host_Map_f.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.48 (branch v0.0.48-fix-32mb-saves, 23 October 2026): every entry into a place goes through one check, AW_SceneEntryRefuse (aw_scene.c): the room mark or frame mark of the target map, and for a save also the frame holding the saved position. Loading a save (Load game, quick load, the death screen), a quick or direct start, dbg tp / aw_scene / the camera marks / the strider / a door out of a room, and a raw map, changelevel or Quake load are refused on less Fast RAM (16 MB found, or Extra RAM off) before anything is left or loaded, with the refused-room screen (interior / area). ENTER returns to the main menu for a load or a start, to the game where the player stood for a console jump during play. Engine tests (aga_scene_test.c, aga_chim_save_test.c, test_chim_room_fast_ram.py); not yet in a build or in game.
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

Related bugs in other categories:

- [CHIM-FRAME-16MB-REFUSAL-48](CHIM-FRAME-16MB-REFUSAL-48.md): Five CHIM region frames are over or within 64 KiB of the 16 MB heap budget: on 16 MB of Fast RAM (or with Extra RAM off) their rings may not fit the zone
- [CHIM-ROOM-16MB-REFUSAL-48](CHIM-ROOM-16MB-REFUSAL-48.md): On 16 MB of Fast RAM (or with Extra RAM off) a CHIM room larger than the zone ended the game with a host error at its door

<!-- END GENERATED CATEGORY -->
