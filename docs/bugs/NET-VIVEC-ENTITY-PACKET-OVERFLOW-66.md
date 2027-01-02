# NET-VIVEC-ENTITY-PACKET-OVERFLOW-66: In Vivec the server's entity update overflows the client datagram every frame: packet overflow printed 1,938 times during one 45-second stay

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 5 December 2026, in v0.0.72-dev4 |
| Last checked | 5 December 2026, in v0.0.72-dev4, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.72-dev4 (1d7ed40), 5 December 2026. |
| Filed | By a build check, on 16 November 2026, time not recorded, in v0.0.66-dev10 |
| Closed | By someone not recorded, on 5 December 2026, time not recorded, in v0.0.72-dev4; the maintainer's approval not recorded; fixed (5fadedf) |
| Where | engine/aga/src/sv_main.c SV_WriteEntitiesToClient; maps/vivec_city-chim.chim (the delivery's area hops console) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 15 November 2026, in v0.0.66-dev7 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.72-dev1 |
| Severity | critical: in a full frame the message ran past its buffer and the game stopped on the loading screen (the v0.0.66 release, outdoors); the highest entity numbers, the joined creatures and residents, were left out of every full frame |
| Family | Engine table limits (`engine-limits`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| Playtest version | 2026_11_15_v0.0.66-dev7_full-v0.0.66-dev7_a33bba9 |
| From commit | source and engine a33bba9 |
| CHIM engine version | none: legacy engine |
| Platform or emulator | FS-UAE 3.1.66, JIT, A1200 68040 preset, 32 MB Fast |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.71 (5fadedf2) | 2026-12-03 | gate 15001 | the item that carried the fix is finished |
| shipped | a numbered build | v0.0.72-dev1 (34e3557, build 2026_12_03_v0.0.72-dev1_full-build-chim-main-memory-46-whole-world-proof_34e3557) | 2026-12-03 | the delivered build's commit holds the fix commit 5fadedf2 (git merge-base, checked 2026-12-04); the fix commit is the integration head the sweep recorded; the earliest delivered build holding it | a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order) |
| confirmed in play | a play session | v0.0.72-dev4 (1d7ed40) | 2026-12-05 | an emulator session at 32 MB Fast RAM: a teleport to Vivec, a sweep of the loaded area and a 360 degree pan of the debug camera, the network counters read twice over about 70 seconds | No packet overflow line in the whole stay: 2,912 frames with no update waiting and none unsent, the fullest frame 2,010 bytes (6 percent of the room) for 168 entities in sight. |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-15 | v0.0.66-dev7 | noticed | 2026_11_15_v0.0.66-dev7_full-v0.0.66-dev7_a33bba9 | - | - | - | build | - |
| 2026-11-16 | v0.0.66-dev10 | filed | - | - | - | - | a build check | - |
| 2026-11-17 | v0.0.66 | seen again | - | - | - | - | - | Seen in the v0.0.66 release outdoors, by the maintainer: the Bitter Coast, cell -2,-8 (global -13677 -61720 604), no door used; about 30 "packet overflow" lines, then "SZ_GetSpace: overflow" and "CL_ParseServerMessage: Illegible server ... |
| 2026-12-05 | v0.0.72-dev4 | fixed | 5fadedf | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-15: reported in v0.0.66-dev7
- 2026-11-17: seen again in v0.0.66: Seen in the v0.0.66 release outdoors, by the maintainer: the Bitter Coast, cell -2,-8 (global -13677 -61720 604), no door used; about 30 "packet overflow" lines, then "SZ_GetSpace: overflow" and "CL_ParseServerMessage: Illegible server ...
- 2026-11-17: v0.0.67-dev1: Cause found on 17 November 2026 (v0.0.67 line, from the engine source and the stop the maintainer met in the v0.0.66 release on the Bitter Coast, cell -2,-8, about 30 "packet overflow" lines, then "SZ_GetSpace: overflow" and ...
- 2026-11-17: v0.0.66: A second console picture of the same error was sent: the game breaks with the overflow lines and the Host_Error.
- 2026-11-17: v0.0.66: Seen outdoors on the v0.0.66 release, walking away from a tree in the Bitter Coast region (cell -2,-8, local about -603 2489 151) with no door or travel: the loading screen showed and stayed.
- 2026-11-17: v0.0.67-dev1: Follow-up on the v0.0.67 line (17 November 2026): on the game's own connection the frame message's room is no longer fixed.
- 2026-12-03: fixed in source: a gated commit, v0.0.71 (5fadedf2); gate 15001: the item that carried the fix is finished
- 2026-12-03: shipped: a numbered build, v0.0.72-dev1 (34e3557, build 2026_12_03_v0.0.72-dev1_full-build-chim-main-memory-46-whole-world-proof_34e3557); the delivered build's commit holds the fix commit 5fadedf2 (git merge-base, checked 2026-12-04); the fix commit is the integration head the sweep recorded; the earliest delivered build holding it: a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order)
- 2026-12-05: confirmed in play: a play session, v0.0.72-dev4 (1d7ed40); an emulator session at 32 MB Fast RAM: a teleport to Vivec, a sweep of the loaded area and a 360 degree pan of the debug camera, the network counters read twice over about 70 seconds: No packet overflow line in the whole stay: 2,912 frames with no update waiting and none unsent, the fullest frame 2,010 bytes (6 percent of the room) for 168 entities in sight.

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Engine table limits (`engine-limits`). Fixed engine tables (models, entities, faces, texinfo, flames, lamps, door rows) are checked by the builder before a map ships, never discovered in play. See [families](README.md#families).

- [ACTOR-SPAWN-FULL-TABLE-ENDS-SESSION-77](ACTOR-SPAWN-FULL-TABLE-ENDS-SESSION-77.md): An actor spawned while the entity table is full ends the session
- [ALIAS-BUDGET-32MB-48](ALIAS-BUDGET-32MB-48.md): The alias model budget is still the 16 MB era's 512 KiB: two NPCs fall back to standing-only animations
- [ANIM-TABLE-SLOTS-RUN-OUT-76](ANIM-TABLE-SLOTS-RUN-OUT-76.md): After about 18 different creature kinds have been met in one session, a newly met kind stands in its rest pose without animating
- [AW-20260928-16](AW-20260928-16.md): Two compiler-reported array bounds violations
- [AW-20260929-02](AW-20260929-02.md): NPCs missing from expanded town render
- [AW-CLIP-NOT-A-FIELD-54](AW-CLIP-NOT-A-FIELD-54.md): Every CHIM room and frame map load prints 'aw_clip' is not a field once per clip wall
- [AW-TILE-OF-NOT-A-FIELD-72](AW-TILE-OF-NOT-A-FIELD-72.md): The prison ship's 32 draw tiles each print an unknown-field warning (aw_tile_of) when the ship loads
- [BALMORA-CAPACITY-005](BALMORA-CAPACITY-005.md): Bounded Balmora maps exceed the 600-entity limit
- [BMODEL-EDGES-OUT-SEYDA-72](BMODEL-EDGES-OUT-SEYDA-72.md): Near Seyda Neen the console fills with "Out of edges for bmodel" every frame: a brush model runs out of the renderer's clip edge table and loses faces
- [BUILD-BUDGET-ENGINE-LIMITS-35](BUILD-BUDGET-ENGINE-LIMITS-35.md): Town entity and model budgets were not tied to the engine's per-map tables
- [BUILD-LEGACY-ENGINE-PATHS-48](BUILD-LEGACY-ENGINE-PATHS-48.md): The engine's legacy town region streaming was not marked or fenced as legacy
- [CHIM-ROOM-CLIPNODE-BUDGET-48](CHIM-ROOM-CLIPNODE-BUDGET-48.md): Akulakhan's Chamber cannot be made as a CHIM room: a model's collision exceeds the clipnode budget
- [CRASH-ANCESTRAL-TOMB-AUDIO-LOOP-65](CRASH-ANCESTRAL-TOMB-AUDIO-LOOP-65.md): The game froze in an ancestral tomb (the one with a chandelier), with the sound stuck in a loop
- [EFRAG-01](EFRAG-01.md): Static foliage leaf links exhausted ('Too many efrags!')
- [ENGINE-ENTITY-TEXT-UNBOUNDED-35](ENGINE-ENTITY-TEXT-UNBOUNDED-35.md): Entity and QuakeC text was copied into fixed buffers without a bound
- [ENGINE-FATAL-PATH-SWEEP-35](ENGINE-FATAL-PATH-SWEEP-35.md): Sweep of every engine fatal path that data or a player can reach
- [ENGINE-FILEBASE-UNBOUNDED-35](ENGINE-FILEBASE-UNBOUNDED-35.md): COM_FileBase copied a name of any length into a 32-byte buffer and walked before the start of a name without a slash
- [ENGINE-LEAF-LIMIT-UNCHECKED-35](ENGINE-LEAF-LIMIT-UNCHECKED-35.md): A map with more leaves than MAX_MAP_LEAFS overflowed the PVS buffers silently
- [ENGINE-MODEL-NAME-SYSERROR-35](ENGINE-MODEL-NAME-SYSERROR-35.md): Model names of any length went into 64-byte model slots, and a missing model file stopped the program
- [ENGINE-RESIDENT-REGISTRY-GROWTH-36](ENGINE-RESIDENT-REGISTRY-GROWTH-36.md): Console commands, console variables and static name tables stay resident for the whole session, and nothing stopped them from growing
- [ENGINE-SUBMODEL-LIMIT-32](ENGINE-SUBMODEL-LIMIT-32.md): Map loading does not check the submodel count against MAX_MODELS
- [ENGINE-UDP-ADDRESS-OVERFLOW-35](ENGINE-UDP-ADDRESS-OVERFLOW-35.md): A typed network connect address longer than 254 characters overflowed a stack buffer
- [ENGINE-VA-UNBOUNDED-35](ENGINE-VA-UNBOUNDED-35.md): va() formatted into its 1 KiB buffer without a bound
- [ENTITY-DIAGNOSTIC-009](ENTITY-DIAGNOSTIC-009.md): Entity-exhaustion warning reports the high-water count as live slots
- [ENTITY-EXHAUSTION-007](ENTITY-EXHAUSTION-007.md): Entity slot exhaustion terminated the game with Sys_Error
- [ERICW-TEXINFO-SIGNED-31](ERICW-TEXINFO-SIGNED-31.md): ericw vis crashes and ericw light leaves faces unlit above texinfo 32,767
- [FENCE-LIST-FULL-ROOM-FACES-SOLID-72](FENCE-LIST-FULL-ROOM-FACES-SOLID-72.md): In rooms with more than 384 see-through faces in view, the faces past the engine's per-frame list are drawn solid, their holes black: a Vivec Canalworks waterfall sheet shows as a black panel
- [FLAMES-CAP-31](FLAMES-CAP-31.md): Static flames above 128 per map are silently dropped
- [FLORA-ENTITY-001](FLORA-ENTITY-001.md): Dense vegetation exceeds the per-map entity reserve
- [FLORA-RESERVE-002](FLORA-RESERVE-002.md): Two world flora maps exceed storage and clipnode reserves
- [GEO-04](GEO-04.md): Canonical-terrain world rebuild fails VIS (too many portals)
- [IMPORT-DOORBANK-LIMIT-32](IMPORT-DOORBANK-LIMIT-32.md): Town importer did not check the engine's 128-row door bank limit
- [INTERIOR-COORDS-31](INTERIOR-COORDS-31.md): Some interiors place objects beyond the +/-4096 coordinate range
- [INTERIOR-EXCLUDE-STALE-41](INTERIOR-EXCLUDE-STALE-41.md): Two Vivec rooms stayed left out on heap numbers from an older build
- [INTERIOR-INLINE-LIMIT-31](INTERIOR-INLINE-LIMIT-31.md): Every interior object is its own inline model: 220 objects per interior at most
- [LAMPS-CACHE-31](LAMPS-CACHE-31.md): Night lamps beyond 96 per 3x3 cells are silently dropped (Vivec)
- [MAP-EXPLORED-ROOMS-CAP-66](MAP-EXPLORED-ROOMS-CAP-66.md): The explored map remembers at most 256 rooms: a room visited after the 256th never clears, so its local map stays dark with its doors hidden; the local map also searched every room name 256 times a frame
- [MAP-EXPLORED-SAVE-BLOCK-66](MAP-EXPLORED-SAVE-BLOCK-66.md): A well explored map can refuse the whole save: the explored land is written into the save's fixed 32 KB actor block with the dead counts, topics, spell effects and the other parts, and when its rows do not fit the save is refused
- [MODEL-MARKSURF-SIGNED-31](MODEL-MARKSURF-SIGNED-31.md): Face indices above 32,767 in leaf face lists become bad pointers
- [MODEL-SLOTS-256-32](MODEL-SLOTS-256-32.md): Some Vivec interiors exceed the engine's 256 model slots; the heap check does not catch it
- [MWVM-INSTANCES-256-66](MWVM-INSTANCES-256-66.md): At most 256 scripted objects run per loaded map: a map with more leaves the rest without their scripts
- [MWVM-PARKING-STORE-SMALL-66](MWVM-PARKING-STORE-SMALL-66.md): The store that keeps script values of unloaded maps holds 2,304 objects and 8,192 values: with the expansions the game has about 3,278 scripted objects with about 11,000 values
- [MWVM-PLACE-COPIES-FOUR-66](MWVM-PLACE-COPIES-FOUR-66.md): The script engine plans 4 live copies per scripted Place row in one map, and a fifth copy is refused
- [REDUCE-CEILING-GL-HEADER-LIMIT-72](REDUCE-CEILING-GL-HEADER-LIMIT-72.md): The actor model reduction's upper search limit of 2,048 triangles, described as the engine's limit, comes from a renderer header the engine does not build; the engine allows any triangle count on at most 2,000 stored vertices
- [REMOTE-STATE-FILE-STACK-IN-3D-VIEW-75](REMOTE-STATE-FILE-STACK-IN-3D-VIEW-75.md): With aw_remote on, the state file written while the 3D view is drawn needs about 271,000 bytes of stack, more than the 262,144 the engine accepts at its start
- [RENDER-SURFACE-OVERFLOW-SILENT-36](RENDER-SURFACE-OVERFLOW-SILENT-36.md): Faces past r_maxsurfs (12,288) or edges past r_maxedges (24,576) are dropped without a warning: Vivec views send up to 37,112 placement faces
- [RENDER-VISEDICTS-OVERFLOW-32](RENDER-VISEDICTS-OVERFLOW-32.md): Entities beyond MAX_VISEDICTS (1,112) are dropped silently
- [SAVE-ACTOR-ROWS-256-66](SAVE-ACTOR-ROWS-256-66.md): The save keeps at most 256 saved actor rows: at the 256th row the capture stops and the rest of that place's NPCs (their greetings, place and health) are left out of the save without a word; only NPCs were looked at
- [SAVE-CHANGE-ENTRIES-FIXED-TABLES-72](SAVE-CHANGE-ENTRIES-FIXED-TABLES-72.md): The save's list of actor changes was four fixed tables of 2,048 entries held for the whole game (320 KB of memory), and the 2,049th entry refused every save
- [TOWN-FLORA-BUDGET-004](TOWN-FLORA-BUDGET-004.md): World 4 MiB file budget wrongly applied to town flora maps
- [VISEDICT-LIMIT-ULUMMUSA-DEATH-71](VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md): After the player's death in the Ulummusa mine the list of visible objects filled up (1112 entries) and some objects were not drawn
- [VIVEC-TEXINFO-31](VIVEC-TEXINFO-31.md): Dense Vivec canton regions exceed the 32,767 texture-mapping limit

Related bugs in other categories:

- [CHECKS-NO-WILD-WALK-67](CHECKS-NO-WILD-WALK-67.md): The delivery checks never walk through the open world and never fail on engine error lines in the console, so the packet overflow reached the release
- [CHIM-SEYDA-BALMORA-LOAD-HANG-43](CHIM-SEYDA-BALMORA-LOAD-HANG-43.md): Travelling from Seyda Neen to Balmora sometimes hangs on the Loading screen (boot smoke, 2 of about 5 runs)
- [OUTDOOR-CREATURES-HOME-CELL-67](OUTDOOR-CREATURES-HOME-CELL-67.md): The cell the player arrives in has none of its levelled creatures: the window's home frame never joins the actor table
- [SAVE-AUTOSAVE-NOT-WRITTEN-67](SAVE-AUTOSAVE-NOT-WRITTEN-67.md): Autosaves are not written at all in a played game of the v0.0.66 release
- [SMOKE-NETSTAT-READING-NEVER-READ-71](SMOKE-NETSTAT-READING-NEVER-READ-71.md): The smoke check's frame-message reading is never read: it looks for lines the game no longer prints, so a frame message over its room would pass
- [STALL-PROBE-NAME-BPTR-66](STALL-PROBE-NAME-BPTR-66.md): The stall examination showed no file name for a stuck open, lock or delete: it read the name at the raw BCPL pointer instead of the pointer times 4

<!-- END GENERATED CATEGORY -->
