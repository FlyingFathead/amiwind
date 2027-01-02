# RENDER-SURFACE-OVERFLOW-SILENT-36: Faces past r_maxsurfs (12,288) or edges past r_maxedges (24,576) are dropped without a warning: Vivec views send up to 37,112 placement faces

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.73-dev3 at 2026-12-11 17:19 +0200: Seen again on the prison ship's upper deck: about 4,800 surfaces past the 12,288 table every frame, and the ones dropped were the ship's own floors and walls; nothing reported it.
- Reported with v0.0.79-dev3 at 2027-01-02 00:45 +0200: Seen in the Tower of Dusk in Ghostgate: the table of face edges fills up at the place where one arrives, and about 7,400 edges a picture are left out. In the pictures looked at no face was missing: the player stands a step from a wall that covers the rest. The work for the covered faces is still done.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 10 October 2026, in v0.0.36-dev3 |
| Last checked | 1 January 2027 22:45 UTC, in v0.0.79-dev3, a report |
| Status reason | Seen within the last 3 releases: last seen 2 January 2027, in v0.0.79-dev3. |
| Filed | By someone not recorded, on 11 October 2026, time not recorded, in v0.0.36 |
| Closed | Not closed |
| Where | engine/aga/src/r_draw.c face emit paths; r_reportsurfout 0 by default |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 10 October 2026, in v0.0.36-dev3 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.36-dev3 (last seen) |
| Severity | medium: A dropped face shows sky or the face behind it; only an aw_profile log counts the frames, so a dense view (the Vivec Temple) can lose faces unnoticed |
| Family | Engine table limits (`engine-limits`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine 3b5e7a9 |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-10 | v0.0.36-dev3 | noticed | source | - | - | - | review | - |
| 2026-10-11 | v0.0.36 | filed | - | - | - | - | someone not recorded | - |
| 2026-12-11 17:19 +0200 | v0.0.73-dev3 | seen again | 2026_12_11_v0.0.73-dev3_full-v0.0.73-dev3_980a8cf | `prison` (interior, the base game; map file `maps/prison.bsp`) | local -39 310 43; facing S 160, tilt P:4; cell Imperial Prison Ship (interior 471); unavailable; from a session report | - | session | Seen again on the prison ship's upper deck: about 4,800 surfaces past the 12,288 table every frame, and the ones dropped were the ship's own floors and walls; nothing reported it. |
| 2027-01-02 00:45 +0200 | v0.0.79-dev3 | seen again | - | `ri2e6f186241` (interior, the base game; map file `maps/ri2e6f186241.chim`) | local -3 1 1; facing E 090, tilt P:5; cell Ghostgate, Tower of Dusk; unavailable; from a session report | - | session | Seen in the Tower of Dusk in Ghostgate: the table of face edges fills up at the place where one arrives, and about 7,400 edges a picture are left out. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-10: reported in v0.0.36-dev3
- 2026-10-10: CHIM-PREDICT-VIVEC-LOW-36 and CHIM-DETAIL-BUDGET-SEAM-UNAUDITED-36; CHIM-FRAME-COORD-RANGE-33 measured: Found by the Vivec on CHIM preflight (milestone M3, phase 1: read-only, no build).
- 2026-12-11 17:19 +0200: seen again in v0.0.73-dev3: Seen again on the prison ship's upper deck: about 4,800 surfaces past the 12,288 table every frame, and the ones dropped were the ship's own floors and walls; nothing reported it.
- 2027-01-02 00:45 +0200: seen again in v0.0.79-dev3: Seen in the Tower of Dusk in Ghostgate: the table of face edges fills up at the place where one arrives, and about 7,400 edges a picture are left out.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41 (16 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 2 times; something has to be done](#persisting-reported-2-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 10 October 2026](#status-10-october-2026)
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

## Status: 10 October 2026

Open. Found in source by a review during the Vivec on CHIM preflight (milestone M3). Not yet seen in a
measured frame; whether a Vivec view reaches the limits is to measure.

## Symptom

When a frame needs more span surfaces than `r_maxsurfs` or more edges than `r_maxedges`, the renderer skips the
remaining faces. A skipped face leaves a hole: sky or whatever lies behind it shows through. Nothing is printed
unless `r_reportsurfout` or `r_reportedgeout` is set (both 0 by default), and `dbg rcount` does not show it;
only an `aw_profile` log counts the frames with an overflow.

The Vivec Temple CHIM frame (9 October build) sends up to 37,112 placement faces per view position (median
14,205) before the view frustum, against 12,288 surfaces and 24,576 edges. VIVEC-CANTON-SKY-HOLE-32 (a jagged
sky-coloured opening in a canton wall) has an unknown cause; an overflow is one candidate, not a finding.

## Where

`engine/aga/src/r_draw.c`: the world and brush-model face paths count `r_outofsurfaces` / `r_outofedges` and
return. The game configuration sets `r_maxsurfs 12288` and `r_maxedges 24576` (`tools/prepare_quake.py`,
`tools/build_aga.py`); `r_main.c` prints a line only with the report variables on.

## How it happened

This is Quake's behaviour: the limits were raised for AmiWind's denser maps, but the silent drop stayed.

## Why it was not caught

No gate or counter in the normal debug output reports an overflow; the profile log is read only in profiling
runs.

## Reproduction

To measure: `aw_profile` (max_surfaces_seen, surface_overflow_frames, edge_overflow_frames) at the densest
Vivec poses (the Temple plaza's north end, a canton top looking over the city).

## Repair

To do: an overflow counter in `dbg rcount` and one console warning per map when faces are dropped (the pattern
of RENDER-VISEDICTS-OVERFLOW-32), then the measurement above; the limits are raised only if a measured view needs
it (each surface costs 64 bytes and each edge 32 bytes of Hunk).

## Verification

To do: the counter on a synthetic overflow (host test) and the Vivec poses measured.

## Prevention

Every engine table that drops work when full counts the drops where the debug counters show them.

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
- [NET-VIVEC-ENTITY-PACKET-OVERFLOW-66](NET-VIVEC-ENTITY-PACKET-OVERFLOW-66.md): In Vivec the server's entity update overflows the client datagram every frame: packet overflow printed 1,938 times during one 45-second stay
- [REDUCE-CEILING-GL-HEADER-LIMIT-72](REDUCE-CEILING-GL-HEADER-LIMIT-72.md): The actor model reduction's upper search limit of 2,048 triangles, described as the engine's limit, comes from a renderer header the engine does not build; the engine allows any triangle count on at most 2,000 stored vertices
- [REMOTE-STATE-FILE-STACK-IN-3D-VIEW-75](REMOTE-STATE-FILE-STACK-IN-3D-VIEW-75.md): With aw_remote on, the state file written while the 3D view is drawn needs about 271,000 bytes of stack, more than the 262,144 the engine accepts at its start
- [RENDER-VISEDICTS-OVERFLOW-32](RENDER-VISEDICTS-OVERFLOW-32.md): Entities beyond MAX_VISEDICTS (1,112) are dropped silently
- [SAVE-ACTOR-ROWS-256-66](SAVE-ACTOR-ROWS-256-66.md): The save keeps at most 256 saved actor rows: at the 256th row the capture stops and the rest of that place's NPCs (their greetings, place and health) are left out of the save without a word; only NPCs were looked at
- [SAVE-CHANGE-ENTRIES-FIXED-TABLES-72](SAVE-CHANGE-ENTRIES-FIXED-TABLES-72.md): The save's list of actor changes was four fixed tables of 2,048 entries held for the whole game (320 KB of memory), and the 2,049th entry refused every save
- [TOWN-FLORA-BUDGET-004](TOWN-FLORA-BUDGET-004.md): World 4 MiB file budget wrongly applied to town flora maps
- [VISEDICT-LIMIT-ULUMMUSA-DEATH-71](VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md): After the player's death in the Ulummusa mine the list of visible objects filled up (1112 entries) and some objects were not drawn
- [VIVEC-TEXINFO-31](VIVEC-TEXINFO-31.md): Dense Vivec canton regions exceed the 32,767 texture-mapping limit

Related bugs in other categories:

- [CHIM-VIEW-FACES-33](CHIM-VIEW-FACES-33.md): Model faces dominate each Balmora view: the streamer alone does not fix frame rate
- [VIVEC-CANTON-SKY-HOLE-32](VIVEC-CANTON-SKY-HOLE-32.md): Sky shows through a Vivec canton wall seen from below

<!-- END GENERATED CATEGORY -->
