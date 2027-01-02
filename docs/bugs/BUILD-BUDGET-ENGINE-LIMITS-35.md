# BUILD-BUDGET-ENGINE-LIMITS-35: Town entity and model budgets were not tied to the engine's per-map tables

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 1 November 2026 05:16 UTC, in v0.0.58-dev4, a report |
| Status reason | Fixed in v0.0.35; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By someone not recorded, on 10 October 2026, time not recorded, in v0.0.35 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | config town budgets; tools/import_town.py; engine MAX_EDICTS, MAX_MODELS, scenery catalogue |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 10 October 2026, in v0.0.34 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.35 |
| Severity | high: A map over an engine table stops the game at load (no free edicts, precache overflow, scenery catalogue) |
| Family | Engine table limits (`engine-limits`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine 3b72d32 |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-10 | v0.0.35 | filed | - | - | - | - | someone not recorded | - |
| 2026-10-10 | v0.0.34 | noticed | source | - | - | - | review | - |
| 2026-10-17 | v0.0.42-dev1 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |
| 2026-11-01 05:16 +0000 | v0.0.58-dev4 | seen again | - | - | - | - | - | Seen again: the v0.0.58-dev4 image preflight refused the Census and Excise Office map with 284 models against the engine's 256, after its 124 small items became func_walls with a lit model each. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-10: reported in v0.0.34
- 2026-10-10: Engine crash paths and engine table limits (BUILD-BUDGET-ENGINE-LIMITS-35 and fifteen more)
- 2026-11-01 05:16 +0000: seen again in v0.0.58-dev4: Seen again: the v0.0.58-dev4 image preflight refused the Census and Excise Office map with 284 models against the engine's 256, after its 124 small items became func_walls with a lit model each.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.58-dev4 (1 November 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Update: 1 November 2026, the model table holds 512](#update-1-november-2026-the-model-table-holds-512)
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

## Update: 1 November 2026, the model table holds 512

`MAX_MODELS` (`quakedef.h`) is 512 from v0.0.59 on (ENGINE-MODEL-TABLE-58), one define; it was 256. The Census
Office map needed more than 256 model precaches once its small items were placed, so they were left out of
v0.0.58-dev4. A model index now travels as a short in every message that carries one (entity updates,
baselines, static entities, the view weapon), so the protocol number went up by one (1016, or 16 with narrow
coordinates): an older engine and a newer one never read each other's messages or demos. Saved games are not
affected: they store entity fields as text, and loading respawns the map, which precaches its models in the
same order. The first 256 loaded-model slots stay static; slots 257 to 512 are allocated
in pages of 64 only when a map loads more than 256 models. `tools/map_engine_limits.py` reads the define, so
the builder's per-map gate follows it; `tests/test_map_engine_limits.py` checks the define and a map of 300
models. No map of the v0.0.58-dev4 image is near 512 (the highest is 161 models).

## Status: 10 October 2026

Fixed in source on v0.0.35-crash-fixes-2, not shipped at the time of writing. Every map the image ships is
checked against the engine's per-map tables; no shipped map of v0.0.32 or v0.0.34 is over one (measured below).

## Symptom

None seen in play. The town configs (`config/balmora.json`, `config/vivec_*.json`) set `"entity_budget": 1000`
and `"model_budget": 220`, while the engine holds `MAX_EDICTS` 600 edicts and `MAX_MODELS` 256 model precaches
per map. A map over one of the engine's tables stops at load: `ED_Alloc: no free edicts` (or the session ends
with the soft-fail cvar), a precache overflow, "Too many static entities", or the scenery catalogue's error.

## Where

`config/*.json` budgets; `tools/import_town.py` (the only check, per region, against the config numbers);
the engine: `quakedef.h` (`MAX_EDICTS`, `MAX_MODELS`, `MAX_SOUNDS`), `client.h` (`MAX_STATIC_ENTITIES`,
`MAX_VISEDICTS`), `aw_scenery.c` (the scenery catalogue), `sv_main.c` and `pr_cmds.c` (precaches).

## How it happened

The budgets were chosen per town before the engine limits had one source (`tools/engine_limits.py`), and the
region check compared them with themselves. The engine's own use of edicts and precaches (the world, the
client, the player and hand models the QuakeC precaches, the arena opponent and test companion) was not
counted anywhere.

What the engine really does (read from the source): on a scenery town's region maps (`AW_TOWN_SCENERY`:
Balmora's `bm000`-`bm063` and the Vivec districts) every `func_wall` goes into the scenery catalogue, not into
an edict (`AW_SceneryCapture`), except the ones a harvest catalogue binds; the catalogue holds 1000 placements
(now `AW_SCENERY_MAX_PLACEMENTS`) and is linked into `cl_visedicts` after the edicts in one go (a Host_Error
above `MAX_VISEDICTS` 1112). So the 1000 of the town configs is the catalogue's limit, not an edict count; on
any other map a `func_wall` is an edict. Static entities (`aw_static`, `aw_flora`) and removed entities
(`aw_flame`, `aw_lava`, entities without a spawn function) free their edict at once.

## Why it was not caught

No gate read a finished map the way the engine spawns it; the per-town budget was the only check.

## Reproduction

A town config with a budget above the engine's room, or a map whose entities, inline models plus precached
models, sounds or statics pass the engine's tables.

## Repair

- `tools/map_engine_limits.py` counts each finished map as the engine loads it: edicts at the load peak (world,
  one client, every entity whose QuakeC spawn function keeps its edict, one reused slot for freed ones, the ten
  edicts engine code adds at run time: test companion, arena opponent, weapon and shield of up to four hostiles), model precaches (slot 0, the world, its inline models, the worldspawn
  precaches, every `precache_model(self.model)`, each actor model's carried items from its `.tag`, one run-time
  slot), sound precaches (with each actor model's `.anm` animation sounds), sound precaches, static entities, the
  scenery catalogue, the visible-entity table at the scenery link and the leaves. The spawn functions and fixed precaches
  are read from `engine/aga/qc/world.qc`, the scenery towns from the engine's town table, the limits from the
  engine headers: nothing is copied.
- The payload preflight runs it on the staged maps before the image step writes anything; the image step runs
  it again on the final map set (after the CHIM frame maps, before the stair and heap gates) and writes
  `engine-map-limits.json`.
- A config budget may only tighten the engine: the build preflight refuses a town config whose entity budget
  passes the scenery catalogue (scenery towns) or `MAX_EDICTS` less the fixed edicts (other towns), or whose
  model budget passes `MAX_MODELS` less the fixed precaches.
- The engine's literal 1000 became `AW_SCENERY_MAX_PLACEMENTS` (`aw_town.h`), read by the builder.

CHIMport cell settings (`tools/chimport.py`) keep `"entity_budget": 1000` (project decision, 10 October 2026):
their region maps are not scenery towns, but they only feed the CHIM builder and never ship as maps; the final
gate covers every map that does.

The gate also counts leaves against `MAX_MAP_LEAFS` ([ENGINE-LEAF-LIMIT-UNCHECKED-35](ENGINE-LEAF-LIMIT-UNCHECKED-35.md)).

## Verification

`tests/test_map_engine_limits.py`: the limits are the engine's defines; every engine `ED_Alloc` call outside the
map load, QuakeC spawn and the NPC gallery is counted; spawn rules come from the QuakeC; synthetic maps at and
one over each table; every `config/*.json` passes; the gates run in the preflight and the image step.

Measured on the shipped builds (read only), worst map per table:

| Table (limit) | v0.0.34 image (629 maps) | v0.0.34 all staged maps (2185) | v0.0.32 image (486 maps) |
| --- | --- | --- | --- |
| Edicts at load (600) | vf0141 372 | vf1025 400 | vf0141 372 |
| Model precaches (256) | vf0453 203 | vf1258 231 | bm020 224 |
| Sound precaches (256) | balmora-chim 16 | bm063 16 | bm063 16 |
| Static entities (512) | seyda-chim 229 | vf1907 202 | vf0229 110 |
| Scenery catalogue (1000) | none (Balmora on CHIM) | bm028 654 | bm028 654 |
| Visible entities at the scenery link (1112) | none | bm028 685 | bm028 685 |
| Leaves (8192) | vf0256 3145 | vf2251 4175 | vf0256 3145 |

The closest is the model table: 25 slots left on vf1258 (the staged world map set of v0.0.34).

## Prevention

One count of what the engine loads, read from the engine and the QuakeC, run on every map before it ships; a
test over every config.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.35 (ee93488): every output map is gated on the engine per-map tables in the payload preflight and the image step; tests/test_map_engine_limits.py.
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
- [VIVEC-TEXINFO-31](VIVEC-TEXINFO-31.md): Dense Vivec canton regions exceed the 32,767 texture-mapping limit

Related bugs in other categories:

- [VIVEC-ROOM-PRECACHE-LIMIT-42](VIVEC-ROOM-PRECACHE-LIMIT-42.md): Telvanni Tower was listed again although its map needs 257 model precaches; the engine holds 256

<!-- END GENERATED CATEGORY -->
