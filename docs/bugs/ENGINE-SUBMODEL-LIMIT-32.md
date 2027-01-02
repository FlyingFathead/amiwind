# ENGINE-SUBMODEL-LIMIT-32: Map loading does not check the submodel count against MAX_MODELS

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 8 October 2026, in v0.0.32-dev, a report (time not recorded) |
| Status reason | Fixed in v0.0.35; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the developer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | engine SV_SpawnServer submodel precache (sv_main.c) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.35 |
| Severity | low: Latent overflow; the builder model budget prevents it today. |
| Family | Engine table limits (`engine-limits`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: ENGINE-SUBMODEL-LIMIT-32, TOOL-SIMPLIFY-MANIFOLD-32, SHELL-TEXTURE-VOTE-32: distant shell prototype: Map loading does not check the submodel count; mesh reduction can open closed meshes; the shell texture vote picks door textures for walls.
- 2026-10-10: Engine crash paths and engine table limits (BUILD-BUDGET-ENGINE-LIMITS-35 and fifteen more): ENGINE-SUBMODEL-LIMIT-32: fixed in source (map unavailable instead of a precache overflow).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41 (16 October 2026)._

## Status: 10 October 2026

Fixed in source on v0.0.35-crash-fixes-2, not shipped at the time of writing.

Earlier (8 October 2026): open, latent; found by the distant shell prototype.

## Symptom

`SV_SpawnServer` copies every submodel of the map into the model precache (256 entries)
without checking the count, as in stock Quake. A map with more submodels than fit would
write past the precache and the inline-model name table.

## Where

`engine/aga/src/sv_main.c` (`SV_SpawnServer`, `localmodels`).

## How it happened

Inherited from Quake, where maps never came close.

## Why it was not caught

The builder caps models per map, so no map reached it.

## Reproduction

Load a map with more than 255 submodels.

## Repair

10 October 2026 (v0.0.35-crash-fixes-2): `SV_SpawnServer` checks `numsubmodels` against `MAX_MODELS - 1`
before the precache loop and refuses the map as unavailable (as a missing map), with a message. The builder
counts every map's model precaches against `MAX_MODELS` before it ships
([BUILD-BUDGET-ENGINE-LIMITS-35](BUILD-BUDGET-ENGINE-LIMITS-35.md)).

## Verification

`tests/test_engine_crash_paths.py` (the check precedes the precache loop); `tests/test_map_engine_limits.py`
(a map one model over the table is refused by the builder gate).

## Prevention

Engine test with an oversized submodel count.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.35 (ee93488 crash-path guards, shipped in the v0.0.35 release): SV_SpawnServer refuses a map with more inline models than the precache; builder map gate; tests/test_engine_crash_paths.py, tests/test_map_engine_limits.py.
<!-- END GENERATED ACCOUNT -->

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
- [NET-VIVEC-ENTITY-PACKET-OVERFLOW-66](NET-VIVEC-ENTITY-PACKET-OVERFLOW-66.md): In Vivec the server's entity update overflows the client datagram every frame: packet overflow printed 1,938 times during one 45-second stay
- [REDUCE-CEILING-GL-HEADER-LIMIT-72](REDUCE-CEILING-GL-HEADER-LIMIT-72.md): The actor model reduction's upper search limit of 2,048 triangles, described as the engine's limit, comes from a renderer header the engine does not build; the engine allows any triangle count on at most 2,000 stored vertices
- [REMOTE-STATE-FILE-STACK-IN-3D-VIEW-75](REMOTE-STATE-FILE-STACK-IN-3D-VIEW-75.md): With aw_remote on, the state file written while the 3D view is drawn needs about 271,000 bytes of stack, more than the 262,144 the engine accepts at its start
- [RENDER-SURFACE-OVERFLOW-SILENT-36](RENDER-SURFACE-OVERFLOW-SILENT-36.md): Faces past r_maxsurfs (12,288) or edges past r_maxedges (24,576) are dropped without a warning: Vivec views send up to 37,112 placement faces
- [RENDER-VISEDICTS-OVERFLOW-32](RENDER-VISEDICTS-OVERFLOW-32.md): Entities beyond MAX_VISEDICTS (1,112) are dropped silently
- [SAVE-ACTOR-ROWS-256-66](SAVE-ACTOR-ROWS-256-66.md): The save keeps at most 256 saved actor rows: at the 256th row the capture stops and the rest of that place's NPCs (their greetings, place and health) are left out of the save without a word; only NPCs were looked at
- [SAVE-CHANGE-ENTRIES-FIXED-TABLES-72](SAVE-CHANGE-ENTRIES-FIXED-TABLES-72.md): The save's list of actor changes was four fixed tables of 2,048 entries held for the whole game (320 KB of memory), and the 2,049th entry refused every save
- [TOWN-FLORA-BUDGET-004](TOWN-FLORA-BUDGET-004.md): World 4 MiB file budget wrongly applied to town flora maps
- [VISEDICT-LIMIT-ULUMMUSA-DEATH-71](VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md): After the player's death in the Ulummusa mine the list of visible objects filled up (1112 entries) and some objects were not drawn
- [VIVEC-TEXINFO-31](VIVEC-TEXINFO-31.md): Dense Vivec canton regions exceed the 32,767 texture-mapping limit

<!-- END GENERATED CATEGORY -->
