# VIVEC-TEXINFO-31: dense Vivec canton regions exceed the 32,767 texture-mapping limit

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 8 October 2026, in v0.0.32-dev, a report (time not recorded) |
| Status reason | Fixed in v0.0.32; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | Vivec exterior converter (16-bit texinfo limit) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.32 |
| Severity | high: 52 dense Vivec regions stop with Texture mapping budget exceeded. |
| Family | Engine table limits (`engine-limits`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: Vivec limits repaired in source; ERICW-TEXINFO-SIGNED-31, EXTENTS-FPU-RULE-31, VIVEC-HEAP-31 found: VIVEC-TEXINFO-31 and MODEL-MARKSURF-SIGNED-31: the engine reads face texinfo indices, marksurface entries and leaf mark ranges unsigned ...
- 2026-10-08: Whole-world measurement findings: Estimating every map of the world with every object placed found silent drops (night lamps in Vivec, static flames), the 220-object interior ceiling, out-of-range interior coordinates, unsupported ...
- 2026-10-08: ENGINE-BUILD-REPRO-31 and VIVEC-TEXINFO-31: from tonight's reports: Two engine builds from the same source gave different binaries; and 52 dense Vivec exterior regions stop on the 32,767 texture-mapping limit (unsigned texinfo planned).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41 (16 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 8 October 2026](#status-8-october-2026)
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

## Status: 8 October 2026

Open. Repaired in source on the v0.0.32 Vivec fixes branch (8 October 2026);
not shipped.

## Symptom

Converting Vivec's exterior, 52 regions (mostly the Temple, St. Delyn, St. Olms
and the Foreign Quarter) stop with "Texture mapping budget exceeded".

## Where

`tools/prepare_mesh_bsp.py` (the texture mapping budget check) and the BSP29
face record, whose texinfo field is 16 bits wide.

## How it happened

Each face stores its texture mapping as a signed 16-bit index, so a map can
use 32,767 mappings. Vivec's canton meshes have thousands of triangles with
their own mappings; the converter already shares identical ones. The engine
reads the field signed and without a bounds check
(`engine/aga/src/model.c`, `Mod_LoadFaces`).

## Why it was not caught

No earlier converted area reached the limit.

## Reproduction

Convert Vivec's exterior frames with the town converter at Balmora's settings.

## Repair

- Engine: `Mod_LoadFaces` reads the face texinfo index unsigned, as face plane
  indices already were, and stops the load with "Face texinfo index outside
  texinfo lump" before forming a pointer when it is out of range. No memory
  cost. The Quake mechanism is unchanged: the same 16-bit BSP29 field, read
  with the full range.
- Converter: `tools/prepare_mesh_bsp.py` allows 65,536 mappings (indices up
  to 65,535). Every BSP face reader and writer in `tools/` (struct formats
  `'<HhihH4Bi'`, the shared `FORMATS` tables, the numpy face dtype in
  `analyze_subcell_redundancy.py`, `replace_bsp_world.py`'s combined limit) and
  the map inspector read the field unsigned.
- `qbsp` (ericw-tools v0.18.1) writes indices above 32,767 correctly (measured
  up to 36,060 on a synthetic map); `vis` and `light` of that release do not
  handle them ([ERICW-TEXINFO-SIGNED-31](ERICW-TEXINFO-SIGNED-31.md)). The
  converters run those two only before meshes are appended, so no map is
  affected.

## Verification

- Native fixture `tests/aga_face_texinfo_test.c`: indices 0, 32,767, 32,768,
  40,000 and 65,535 resolve to the right mapping; an index one past the lump
  stops the load before the surface gets a mapping, at counts 32,767, 32,768,
  40,000 and 65,535. Fails on the previous loader.
- `tests/test_surface_grid.py`: the tool readers accept 32,767, 32,768 and
  65,535 and reject an index one past the lump with a texinfo error.
- Vivec dry run with the repaired converter: all 32 exterior regions of the
  three Vivec frames that stopped on this limit now convert; the densest uses
  51,583 mappings (f02045, 79 % of the new limit). 18 of them then exceed the
  loader heap budget ([VIVEC-HEAP-31](VIVEC-HEAP-31.md)); none fails on
  mappings.
- Full Linux suite and warning-free engine build. In game: pending.

## Prevention

The converter reports texture mappings per map (`texinfo` in its result); the
planned builder limits check should report them per map too.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.32: face texinfo read unsigned with a bounds check, tools allow 65,535; tests/aga_face_texinfo_test.c, tests/test_surface_grid.py.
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
- [RENDER-SURFACE-OVERFLOW-SILENT-36](RENDER-SURFACE-OVERFLOW-SILENT-36.md): Faces past r_maxsurfs (12,288) or edges past r_maxedges (24,576) are dropped without a warning: Vivec views send up to 37,112 placement faces
- [RENDER-VISEDICTS-OVERFLOW-32](RENDER-VISEDICTS-OVERFLOW-32.md): Entities beyond MAX_VISEDICTS (1,112) are dropped silently
- [SAVE-ACTOR-ROWS-256-66](SAVE-ACTOR-ROWS-256-66.md): The save keeps at most 256 saved actor rows: at the 256th row the capture stops and the rest of that place's NPCs (their greetings, place and health) are left out of the save without a word; only NPCs were looked at
- [SAVE-CHANGE-ENTRIES-FIXED-TABLES-72](SAVE-CHANGE-ENTRIES-FIXED-TABLES-72.md): The save's list of actor changes was four fixed tables of 2,048 entries held for the whole game (320 KB of memory), and the 2,049th entry refused every save
- [TOWN-FLORA-BUDGET-004](TOWN-FLORA-BUDGET-004.md): World 4 MiB file budget wrongly applied to town flora maps
- [VISEDICT-LIMIT-ULUMMUSA-DEATH-71](VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md): After the player's death in the Ulummusa mine the list of visible objects filled up (1112 entries) and some objects were not drawn

Related bugs in other categories:

- [MESH-EXTENT-GRID-31](MESH-EXTENT-GRID-31.md): Grid-exact mesh faces exceed the 256-texel surface limit on the 68040
- [VIVEC-HEAP-31](VIVEC-HEAP-31.md): Dense Vivec maps exceed the loader heap budget once mappings and extents no longer stop them

<!-- END GENERATED CATEGORY -->
