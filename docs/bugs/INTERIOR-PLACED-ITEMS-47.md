# INTERIOR-PLACED-ITEMS-47: takeable and movable items and containers in converted interiors are not live objects (placed items are left out)

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 5 times; something has to be done

- Reported with v0.0.54-dev1 at 2026-10-27 17:17 +0200: PERSISTING (27 October 2026, the NPC docs audit): 6 of 2,031 placed items in interiors are takeable.
- Reported with v0.0.58-dev4 at 2026-11-01 05:16 +0000: The office's 124 takeable items now share one inline model per equal item (57 models instead of 124), the shared bake taken from the first equal item, so the office stays under the engine's model table. Each item keeps its own func_wall edict and reference, so the aim box, taking with the activate key and the saved taken state work as before.
- Reported with v0.0.58-dev3 at 2026-11-01 05:33 +0200: PERSISTING (v0.0.58-dev3 test image): the opening's Census and Excise Office is a compiled room map (tools/prepare_census.py) that leaves all 124 small items out (Iron Dagger 119577, Quill Pen 406347, the meal on the back-room table and others): they are not drawn and cannot be taken. Only the registration paper is kept, as the opening's own object.
- Reported with v0.0.61 at 2026-11-07 (time not recorded): Seen again on the v0.0.61 release image: in the Andrano Ancestral Tomb no container or placed item can be used (ROOM-OBJECTS-MISSING-62).
- Reported with v0.0.67 at 2026-11-20 15:58 +0200: Seen again on the v0.0.67 release image: many takeable items that the original places in interiors of the main game are not there. The first room to be counted against the game data is the Census and Excise Office.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 30 November 2026, in v0.0.70 |
| Last checked | 20 November 2026 13:58 UTC, in v0.0.67, a report |
| Status reason | Not seen or checked since v0.0.67 (12 releases); the last look: a sighting, 20 November 2026. |
| Filed | By the maintainer, on 21 October 2026, time not recorded, in v0.0.47-dev3 |
| Closed | Not closed |
| Where | Every converted interior (small items deferred by the interior converter) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 21 October 2026, in v0.0.46 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.46 (last seen) |
| Severity | medium: Original loot and ingredients missing from every room; no crash or data loss |
| Family | Content silently missing from a build (`build-content-missing`) |
| Feature | Interiors (`interiors`) |
| Playtest version | v0.0.46 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.1, engine unknown, world format 0.7 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | not in game (counted from the master and the image's entity tracker data) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-21 | v0.0.47-dev3 | filed | - | - | - | - | the maintainer | - |
| 2026-10-21 | v0.0.46 | noticed | v0.0.46 | - | - | - | maintainer | - |
| 2026-10-27 17:17 +0200 | v0.0.54-dev1 | seen again | - | - | - | - | - | PERSISTING (27 October 2026, the NPC docs audit): 6 of 2,031 placed items in interiors are takeable. |
| 2026-11-01 05:33 +0200 | v0.0.58-dev3 | seen again | - | - | - | - | - | PERSISTING (v0.0.58-dev3 test image): the opening's Census and Excise Office is a compiled room map (tools/prepare_census.py) that leaves all 124 small items out (Iron Dagger 119577, Quill Pen 406347, the meal on the back-room table and ... |
| 2026-11-01 05:16 +0000 | v0.0.58-dev4 | seen again | - | - | - | - | - | The office's 124 takeable items now share one inline model per equal item (57 models instead of 124), the shared bake taken from the first equal item, so the office stays under the engine's model table. |
| 2026-11-07 | v0.0.61 | seen again | - | - | - | - | - | Seen again on the v0.0.61 release image: in the Andrano Ancestral Tomb no container or placed item can be used (ROOM-OBJECTS-MISSING-62). |
| 2026-11-20 15:58 +0200 | v0.0.67 | seen again | - | - | - | - | - | Seen again on the v0.0.67 release image: many takeable items that the original places in interiors of the main game are not there. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-21: reported in v0.0.46
- 2026-10-21: HARVEST-INTERIOR-PICK-47 found and fixed on a branch; INTERIOR-PLACED-ITEMS-47 and HARVEST-ORGANIC-PLANTS-47 registered: HARVEST-INTERIOR-PICK-47: in the v0.0.46 image a mushroom inside an interior is drawn but cannot be picked (checked in ...
- 2026-10-27 17:17 +0200: seen again in v0.0.54-dev1: PERSISTING (27 October 2026, the NPC docs audit): 6 of 2,031 placed items in interiors are takeable.
- 2026-11-01 05:16 +0000: seen again in v0.0.58-dev4: The office's 124 takeable items now share one inline model per equal item (57 models instead of 124), the shared bake taken from the first equal item, so the office stays under the engine's model table.
- 2026-11-01 05:33 +0200: seen again in v0.0.58-dev3: PERSISTING (v0.0.58-dev3 test image): the opening's Census and Excise Office is a compiled room map (tools/prepare_census.py) that leaves all 124 small items out (Iron Dagger 119577, Quill Pen 406347, the meal on the back-room table and ...
- 2026-11-07: seen again in v0.0.61: Seen again on the v0.0.61 release image: in the Andrano Ancestral Tomb no container or placed item can be used (ROOM-OBJECTS-MISSING-62).
- 2026-11-20 15:58 +0200: seen again in v0.0.67: Seen again on the v0.0.67 release image: many takeable items that the original places in interiors of the main game are not there.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.56 (30 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 5 times; something has to be done](#persisting-reported-5-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 21 October 2026](#status-21-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Design of record: the shell is baked, everything that can be taken is an object](#design-of-record-the-shell-is-baked-everything-that-can-be-taken-is-an-object)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 21 October 2026

Open. Present in v0.0.46 and every earlier build with converted interiors (the converter has always deferred them).
No repair yet: a placed item with state needs a live pickup object, not baked scenery; see Repair.

## Symptom

The maintainer, 21 October 2026, about the Luminous Russula in caves, which goes straight into the inventory: in the original game
some ingredients lie in rooms as items (an `ingred_russula_01` on a shelf or a table) and are taken straight into the
inventory. In AmiWind's converted interiors those items are not there at all: nothing is drawn and nothing can be
taken.

## Where

Every converted interior. The interior converters keep only static scenery, doors, containers, lights and a few
activators; every placed item (ingredients `INGR`, and also `MISC`, `BOOK`, `WEAP`, `ARMO`, `CLOT`, `ALCH`, `APPA`,
`LOCK`, `PROB`, `REPA`, `LEVI`) is left out with the reason "small item or actor deferred"
(`src/mwad/interior.py` `omission_reason`).

Counted from the master against the v0.0.46 image (entity tracker data): 2,581 placed ingredients in interiors, 294 of
them in the shipped interiors, none drawn, none takeable. The shipped rooms with the most: Vivec, Hlaalu Alchemist
21; Vivec, Telvanni Alchemist 20; Vivec, St. Olms Farmers and Laborers Hall 20; Vivec, Aurane Frernis: Apothecary 16;
Vivec, St. Delyn Canal North-Two 12; Vivec, St. Olms Tanners and Miners Hall 12. The Luminous Russula as a placed
ingredient (`ingred_russula_01`) is in 15 interior placements, 8 of them in shipped rooms; the cave mushrooms
themselves are organic containers (HARVEST-INTERIOR-PICK-47), not items.

## How it happened

Items were deferred when the interior converter was written: a placed item that can be taken has state (taken, its
count, its owner), and the runtime has no placed-item object yet; leaving it out was chosen over drawing an item that
cannot be taken. The player's own dropped items are a separate, small mechanism (`aw_inventory_state_t` drops,
UI-INVENTORY-INTEGRATION-40).

## Why it was not caught

The entity tracker counts the omission as deliberate ("deliberately_skipped") and the tracker gate only fails on a
category that loses placements against its baseline, so a category that was never placed never shows as a loss.

## Reproduction

Any shop or house with items in the original, for example Balmora, Morag Tong Guild (7 placed ingredients in the
original): the shelves are empty in AmiWind. The image's `entity-tracker.json` lists the interior items under
"skipped": "small item or actor deferred".

## Design of record: the shell is baked, everything that can be taken is an object

Decided for the project, 21 October 2026. The maintainer: interiors cannot be fully pre-baked, because rooms are where
the things on tables and shelves are, the items a player can take. An interior is therefore two kinds of content:

1. **The shell:** walls, floors, stairs, fixed furniture and fixtures. Baked into the room's map as today (lightmaps,
   visibility and collision compiled once).
2. **Everything that can be taken, moved or opened:** items on tables and shelves, books, bottles, plates, weapons on
   racks, containers and their contents, ingredients. Never baked. Each one is its own object with an identity and a
   state.

How it works:

- At build time the builder splits each room's references. The shell is baked; every takeable, movable or openable
  reference goes into a per-room object table, with one shared model per item type placed by reference (the same
  pattern as the outdoor actor table).
- In the engine each object is a Quake entity, drawn with the light sampled from the baked lightmap at its spot.
- The state per room (taken, moved, emptied) is part of the save. On machines with little RAM it is kept on disk and
  loaded with the room (roadmap: object and container state).
- Measure first: a counting pass reports the takeable objects per room (entities, memory, draw cost on a 68040). A
  busy room may need its untouched clutter grouped into one object until the player touches it.
- Proven small first: picking mushrooms indoors ([HARVEST-INTERIOR-PICK-47](HARVEST-INTERIOR-PICK-47.md), v0.0.47).

Order: interiors next after v0.0.47, then object and container state, then the game logic (MWScript compiled to
bytecode). See the [roadmap](../ROADMAP.md#interiors-shell-baked-takeable-things-as-objects).

## Repair

Not repaired. What the original and OpenMW do (OpenMW 0.51 `apps/openmw/mwclass/ingredient.cpp` activation and
`apps/openmw/mwworld/actiontake.cpp`): activating a placed item takes it into the inventory and deletes the reference
from the cell; the cell's saved state keeps it deleted; placed items do not respawn; an item with an owner is stolen
when taken (crime). The design for AmiWind, on the same principle as the harvest plants: a placed item with state is
a live object, never baked; taken = gone and remembered in the save (one fact per original placement, keyed by its
original identity like the harvest slots). Ownership needs the theft rules first; until then an owned item cannot be
offered as free loot (the harvest step applies the same rule to owned plants).

## Verification

Counts above from the master and the v0.0.46 image's entity tracker data, 21 October 2026. Nothing repaired yet.

## Prevention

When placed items are added, the entity tracker's item category for interiors becomes a counted category with a
baseline, so a later loss fails the gate.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Content silently missing from a build (`build-content-missing`). Every omission is receipted; payload and entity counts are compared with the last release; shipped features are on by default. See [families](README.md#families).

- [ACTOR-LIBRARY-BASE-ARCHIVE-66](ACTOR-LIBRARY-BASE-ARCHIVE-66.md): The actor library baked the creatures from the base game archive alone, so the 37 creature meshes of Tribunal and Bloodmoon were missing
- [ACTOR-LIBRARY-LEFT-OUT-48](ACTOR-LIBRARY-LEFT-OUT-48.md): The actor library made no model for corpse creatures and for town NPCs standing outside the towns: 9 outdoor references left out
- [ACTOR-MOVING-RUNTIME-GROUND-48](ACTOR-MOVING-RUNTIME-GROUND-48.md): Moving actors (levitation, flying creatures, jumping, swimming, knockback, scripted SetPos) need runtime grounding beyond the build-time bake
- [ARENA-PIT-NO-INTERIOR-33](ARENA-PIT-NO-INTERIOR-33.md): The Vivec Arena minigame fights on the test floor: the Arena Pit interior is not in v0.0.33 builds
- [AUDIO-MISSING-SOURCES-32](AUDIO-MISSING-SOURCES-32.md): The image step reports missing sources for 7 voices and 2 effects
- [BARROW-ICE-CORPSE-NOT-DRAWN-72](BARROW-ICE-CORPSE-NOT-DRAWN-72.md): In the Solstheim barrows a body that the original encases in translucent ice lies in the open without its ice
- [BUILD-AWF-AWS-EXTENSION-CLASH-54](BUILD-AWF-AWS-EXTENSION-CLASH-54.md): New fog and smoke tables took the extensions .awf and .aws, which already mean font and sprite: the palette overlay parsed the fog table as a font
- [BUILD-CHIM-ROOMS-IMAGE-RACE-36](BUILD-CHIM-ROOMS-IMAGE-RACE-36.md): The image step ran beside a CHIM town's room stage and read its record before it existed
- [BUILD-CHIM-SANDBOX-NO-SHARED-SKY-36](BUILD-CHIM-SANDBOX-NO-SHARED-SKY-36.md): An area build of a CHIM town without exterior BSP maps ships no shared sky although its CHIM frame names it
- [BUILD-CHIM-SOL-TEST-IMAGE-NO-WAIT-68](BUILD-CHIM-SOL-TEST-IMAGE-NO-WAIT-68.md): In a Solstheim test image build the image step did not wait for the Solstheim test world it installs, so a build with everything else reused assembled the image before that world existed
- [BUILD-DRESSING-EXCLUDED-32](BUILD-DRESSING-EXCLUDED-32.md): The repository builder drops lantern hooks and other dressing in Seyda Neen maps without a receipt
- [BUILD-EXTRA-TOWN-OPTIN-32](BUILD-EXTRA-TOWN-OPTIN-32.md): A default build leaves out the Vivec Arena preview that v0.0.32 ships
- [BUILD-FLORA-OPTIN-32](BUILD-FLORA-OPTIN-32.md): A from-scratch build without --tree-sprites leaves out the trees and grass every release ships
- [BUILD-HANDS-NOT-BUILT-32](BUILD-HANDS-NOT-BUILT-32.md): Per-race first-person hands are not built by the builder
- [BUILD-HARVEST-NATIVE-TOWN-ORDER-36](BUILD-HARVEST-NATIVE-TOWN-ORDER-36.md): The image step's harvest check refused a CHIM-native town's catalogues before its frame map was written
- [BUILD-HARVEST-NOT-BUILT-32](BUILD-HARVEST-NOT-BUILT-32.md): Mushroom harvest data is not built by the builder
- [BUILD-IMAGE-NATIVE-BALMORA-CACHE-36](BUILD-IMAGE-NATIVE-BALMORA-CACHE-36.md): The image step asked for the legacy Balmora cache when Balmora is CHIM-native
- [BUILD-INTRO-SEAM-STOP-CHARGEN-CLASS-64](BUILD-INTRO-SEAM-STOP-CHARGEN-CLASS-64.md): A MiniWind build of the v0.0.64-dev2 line stops in the intro stage: the seam check stops the bake of the character creation class NPC with 14 new uncovered openings
- [BUILD-LAVA-COVERAGE-38](BUILD-LAVA-COVERAGE-38.md): Full dev2 world omits the reported lava cells
- [BUILD-LAYER-SETS-NEVER-TAKEN-67](BUILD-LAYER-SETS-NEVER-TAKEN-67.md): A default build with expansions selected took none of their finished outdoor cells: the cell list was resolved before the expansions were selected
- [BUILD-LEGACY-TOWN-MAPS-SHIPPED-36](BUILD-LEGACY-TOWN-MAPS-SHIPPED-36.md): CHIM-native Seyda Neen is still built through the legacy chain: 65 sn maps are built and removed before packing (build time, not payload)
- [BUILD-MINIWIND-ARENA-PIT-REFUSED-36](BUILD-MINIWIND-ARENA-PIT-REFUSED-36.md): Regression against v0.0.35: the Vivec Arena Pit is in no CHIM build (no CHIM-native stage made the Arena's rooms), and its start was refused as not converted
- [BUILD-MINIWIND-BALMORA-ASSUMED-36](BUILD-MINIWIND-BALMORA-ASSUMED-36.md): A MiniWind image of another town fails its content fingerprint: the Balmora region table was always required
- [BUILD-MINIWIND-DIRECT-START-TOWN-36](BUILD-MINIWIND-DIRECT-START-TOWN-36.md): A MiniWind build of another town refuses its own direct start: the start check assumed Balmora
- [BUILD-NIGHT-TABLES-31](BUILD-NIGHT-TABLES-31.md): Repository image builds have no night lamp, glowing glass or location fog tables
- [BUILD-NPC-GALLERY-MISSING-25](BUILD-NPC-GALLERY-MISSING-25.md): Normal images had no NPC gallery: the builder never ran the gallery stage (Gallery catalogue missing)
- [BUILD-RUN-FOLDER-PRECREATED-36](BUILD-RUN-FOLDER-PRECREATED-36.md): Every real CHIM build is refused at its start: the plan writes the world map manifest into the run folder before the run makes it
- [BUILD-STANDALONE-STAGES-32](BUILD-STANDALONE-STAGES-32.md): Door overlay and interior section tools are outside the builder; their use in v0.0.31 is unverified
- [CENSUS-EFFECT-ROW-DRAWS-NOTHING-72](CENSUS-EFFECT-ROW-DRAWS-NOTHING-72.md): The world census counts a steam or smoke effect as in the build when the room carries its effect row, without checking that its puff frames draw anything
- [CENSUS-EFFECT-TABLES-MISSED-72](CENSUS-EFFECT-TABLES-MISSED-72.md): The world census counts the outdoor steam, chimney smoke, Ghostfence pylon and blight cloud emitters as missing although the image's smoke and glow tables carry them
- [CENSUS-LAVA-ROUTE-MISSED-72](CENSUS-LAVA-ROUTE-MISSED-72.md): The world census lists the 349 outdoor lava pools as missing although the ground carries them as lava
- [CENSUS-LOCKED-STALE-REASON-72](CENSUS-LOCKED-STALE-REASON-72.md): The world census still counts 1,142 locked containers as unusable for a reason that no longer applies
- [CENSUS-MOVER-PARTS-MISSED-72](CENSUS-MOVER-PARTS-MISSED-72.md): The world census counts Akulakhan and the rope bridge of Akulakhan's Chamber as not converted, although the room carries both as their moving parts
- [CHIM-CELL-FEATURE-LIST-INCOMPLETE-38](CHIM-CELL-FEATURE-LIST-INCOMPLETE-38.md): Cell feature list incomplete: original placements and gameplay support are not reconciled with packaged coverage
- [CHIM-COAST-OBJECTS-MISSING-36](CHIM-COAST-OBJECTS-MISSING-36.md): Objects including Dwemer ruins are reported missing from the CHIM coast
- [CHIM-FENCE-WRONG-ARCHIVE-64](CHIM-FENCE-WRONG-ARCHIVE-64.md): The see-through texture check read a texture from the wrong archive and stopped the CHIM stage
- [CHIM-LARGE-ROOMS-EXPANSIONS-66](CHIM-LARGE-ROOMS-EXPANSIONS-66.md): With the expansions selected, the CHIM interiors stage stopped: the large-rooms table listed none of their large rooms
- [CHIM-LAVA-TERRAIN-SPIKES-38](CHIM-LAVA-TERRAIN-SPIKES-38.md): Angular terrain wedges cross a lava pool in the final-image inspection
- [CHIM-NATIVE-IMAGE-NO-SHARED-SKY-36](CHIM-NATIVE-IMAGE-NO-SHARED-SKY-36.md): CHIM-native images with no legacy exterior (MiniWinds of one town) ship without the shared sky their frame maps name
- [CHIM-REGION-DOORS-NO-ROOMS-48](CHIM-REGION-DOORS-NO-ROOMS-48.md): The load doors of CHIM region frames never lead into a room
- [CHIM-ROOM-FAST-MB-AFTER-OPTIMIZER-48](CHIM-ROOM-FAST-MB-AFTER-OPTIMIZER-48.md): Marking rooms as needing 32 MB rewrote 16 room maps after the optimizer receipt, and the image step stopped
- [CHIM-ROOM-LAVA-UNDER-WATER-48](CHIM-ROOM-LAVA-UNDER-WATER-48.md): CHIM rooms could not hold a lava pool whose bed reaches under the water level: 3 base-game rooms set aside
- [CHIM-ROOM-SHELL-NO-HULL-48](CHIM-ROOM-SHELL-NO-HULL-48.md): Batch CHIM rooms declared no standing hull, so the actor ground check refused all 1,910 of their residents
- [CHIM-TRACKER-APRON-40](CHIM-TRACKER-APRON-40.md): Tracker counts town apron dependencies as complete original cells
- [DISTRICT-SMOKE-NOT-IN-TABLE-72](DISTRICT-SMOKE-NOT-IN-TABLE-72.md): The chimney smoke of Mournhold's districts is not drawn: the smoke table reads only the exterior cells, not the districts the build presents as outdoors
- [EFFECT-ACTIVATORS-NOT-DRAWN-72](EFFECT-ACTIVATORS-NOT-DRAWN-72.md): No waterfall, mist, steam, bubble, smoke, particle or lava vent effect is drawn: the room converter leaves out 845 of them in 101 rooms, and the 431 outdoors in 96 cells have no converted model
- [EFFECT-FLAGS-NOT-BUILT-74](EFFECT-FLAGS-NOT-BUILT-74.md): The magic effect table leaves out the original's fixed effect flags, so Paralyze and Silence are resisted in part instead of all or nothing
- [EXPANSION-DOORS-HELD-BACK-66](EXPANSION-DOORS-HELD-BACK-66.md): With the expansions selected, the image step would stop on 273 doors and markers that lead to places the build does not hold
- [EXPANSION-TABLES-BASE-ONLY-66](EXPANSION-TABLES-BASE-ONLY-66.md): Some of the builder's tables read the base game only while Tribunal and Bloodmoon are selected
- [EXTERIOR-EXPANSION-ONLY-CELLS-66](EXTERIOR-EXPANSION-ONLY-CELLS-66.md): With the expansions selected, the world scenery and world flora stages would stop on the placements of Solstheim's exterior cells
- [EXTERIOR-PLAN-MASTER-LAYERS-66](EXTERIOR-PLAN-MASTER-LAYERS-66.md): With the expansions selected, the world terrain stage stopped: the exterior plan and the world survey hashed different game data
- [FLORA-FAUNA-PARITY-SWEEP-76](FLORA-FAUNA-PARITY-SWEEP-76.md): Plants and creatures of the original are missing in places, Solstheim at least: a census per region of what the build places against the masters
- [FOCUS-ROOM-BACK-TABLE-58](FOCUS-ROOM-BACK-TABLE-58.md): In the Census and Excise Office the back-room table with the Iron Dagger is not drawn and aiming at the dagger shows no item box
- [GODSREACH-CANAL-NO-WATER-67](GODSREACH-CANAL-NO-WATER-67.md): Godsreach's canal is dry: the district has no water below its streets
- [GUARD-TORCH-REBAKE-MISMATCH-48](GUARD-TORCH-REBAKE-MISMATCH-48.md): Eight guards first staged in v0.0.48 get no torch: their base models do not rebake exactly
- [GUARD-TORCH-TYPES-LIMIT-48](GUARD-TORCH-TYPES-LIMIT-48.md): The image step stops on Too many distinct staged guard models: the batch rooms bring more than 32 guard types
- [HEART-DEATH-LIGHT-BURST-MISSING-72](HEART-DEATH-LIGHT-BURST-MISSING-72.md): The Heart of Lorkhan shrinks and vanishes without its light burst when destroyed
- [IMAGE-IDE-CYLINDER-TAIL-59](IMAGE-IDE-CYLINDER-TAIL-59.md): On the emulated A1200 IDE port the last 144 sectors of the world partition AW_WORLD0 were unreadable, so loading Khuul stopped the game
- [IMAGE-WORLD-BATCH-PAIRS-52](IMAGE-WORLD-BATCH-PAIRS-52.md): The image stopped writing a world partition: the boot units moved off DH0 (source, volume path pairs) were turned into paths before the pairs were read
- [INTERIOR-ACTIVATORS-LEFT-OUT-52](INTERIOR-ACTIVATORS-LEFT-OUT-52.md): Interiors leave out every activator but the beds: the heart of Lorkhan is missing from Akulakhan s Chamber, and bar counters, shrines and Dwemer machinery from hundreds of rooms
- [INTERIOR-NO-AMBI-66](INTERIOR-NO-AMBI-66.md): The room stage stops on interior cells without AMBI: the Mournhold plazas with Tribunal on
- [INTERIOR-RENDER-WHITE-TEXTURES-54](INTERIOR-RENDER-WHITE-TEXTURES-54.md): In test renders of an interior the surfaces around the doorways and windows are white, as if their textures were not loaded; the fog is not the cause
- [INVISIBLE-WALLS-NOT-BUILT-68](INVISIBLE-WALLS-NOT-BUILT-68.md): Invisible walls of the game outside the opening are not built: five at Mournhold's city edges, which show "You may not leave the city this way." in the original, and one at exterior cell 15,5, so the player can walk where the original stops him
- [JOURNAL-EXPANSION-OVERRIDES-66](JOURNAL-EXPANSION-OVERRIDES-66.md): With the expansions selected, the world UI stage stopped on a journal stage both the base game and an expansion hold
- [LAVA-NOT-IMPLEMENTED-33](LAVA-NOT-IMPLEMENTED-33.md): Lava is drawn as plain static meshes: no liquid surface, no damage, no view tint, never tracked
- [LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72](LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72.md): The lava river steam's sparks are not drawn: its steam shows, but the three spark emitters of its model draw nothing, outdoors and in rooms
- [LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76](LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76.md): Levelled lists that name people give nothing: 96 placed points spawn no one
- [LIGHT-SOURCES-NO-MODEL-NOT-CARRIED-72](LIGHT-SOURCES-NO-MODEL-NOT-CARRIED-72.md): Light sources without a model of their own (5,127: 2,812 in 536 rooms, 2,315 outdoors in 634 cells) are named by no table of the build, so whether they light their place is not known
- [MAP-SWITCHES-NOT-DRAWN-77](MAP-SWITCHES-NOT-DRAWN-77.md): The game map leaves out switches and levers, so the Ghostgate's gate switch pylons are not on it
- [MINIWIND-EXTERIOR-CHIM-INTERIORS-52](MINIWIND-EXTERIOR-CHIM-INTERIORS-52.md): An exterior MiniWind stops in its image step: the image is told to install the CHIM interior store that the exterior scope does not build
- [MINIWIND-PAYLOAD-NOT-SLIM-33](MINIWIND-PAYLOAD-NOT-SLIM-33.md): MiniWind #2 was built with the full movie and voice payload
- [MINIWIND-SOLID-BOX-ROOM-REFUSED-70](MINIWIND-SOLID-BOX-ROOM-REFUSED-70.md): A MiniWind build stops in its image step on a Mournhold solid box because the scene does not present Mournhold's districts
- [NIGHT-WINDOWS-LOST-CHIM-36](NIGHT-WINDOWS-LOST-CHIM-36.md): Windows no longer glow at night: the night-windows table has been empty since the towns moved to CHIM
- [OPENING-HATCH-OUT-OF-REACH-DEV1-76](OPENING-HATCH-OUT-OF-REACH-DEV1-76.md): In a development build the prison ship's hatch is out of reach, so a new game cannot leave the ship
- [OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72](OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72.md): Outdoors the bubbles of the ash mires, the sparks over lava and the Bloodmoon ritual effects are not drawn: no outdoor table carries bubbles, sparks or other particle kinds
- [PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72](PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72.md): Indoors, statics and lights that carry a particle effect draw none of it: the mist of tombs and caves, the smoke of censers and the sparks of Sotha Sil's lamps are missing
- [PERSON-RECIPES-BEFORE-FRAME-MAPS-72](PERSON-RECIPES-BEFORE-FRAME-MAPS-72.md): The image step stopped: the people's recipes were written before the image held the town and region maps that place them, so seven residents of the stages' tables had no recipe
- [PLAYER-WEREWOLF-ROBE-NOT-BAKED-66](PLAYER-WEREWOLF-ROBE-NOT-BAKED-66.md): With Bloodmoon selected, the player parts stage stopped on the werewolf robe, a worn part with no player model
- [PLAYTEST-PAYLOAD-COVERAGE-32](PLAYTEST-PAYLOAD-COVERAGE-32.md): The v0.0.32-dev1 playtest has no first-person hands and no harvest
- [PRISON-SHIP-DRESSING-LEFT-OUT-69](PRISON-SHIP-DRESSING-LEFT-OUT-69.md): The Imperial Prison Ship leaves out 80 of the original's small decorations (ropes, hooks, hanging baskets, bones)
- [PUFF-FRAMES-PAST-TEXTURE-ALPHA-72](PUFF-FRAMES-PAST-TEXTURE-ALPHA-72.md): Steam and smoke puffs disappear part way up their rise: the steam is drawn only in its lowest quarter and the smoke vanishes at mid-rise
- [REF-IDENTITY-MERGED-MASTER-66](REF-IDENTITY-MERGED-MASTER-66.md): With both expansions selected the build stops in its focus stage: a merged reference number does not fit the stable id
- [RELEASE-PRIVATE-NAMES-48](RELEASE-PRIVATE-NAMES-48.md): Two public files named the private working folder, and seven public lines used a banned abbreviation for actor behaviour
- [ROBE-PART-NOT-BAKED-62](ROBE-PART-NOT-BAKED-62.md): An equipped robe taken from Tarhiel is drawn in first person but not on the third-person body or in the inventory picture
- [ROOM-ACTORS-FLOATING-48](ROOM-ACTORS-FLOATING-48.md): Regression: 1,662 residents of batch CHIM rooms stood above the floor, never fitted to it
- [ROOM-BATCH-HARVEST-48](ROOM-BATCH-HARVEST-48.md): Harvestable plants in batch rooms may stay baked scenery
- [ROOM-BATCH-NPC-GROUNDING-48](ROOM-BATCH-NPC-GROUNDING-48.md): The residents of rooms no town list holds have no grounding class: --room-batches 5 is refused (62 NPCs in 22 rooms)
- [ROOM-BATCH-WATER-OUTSIDE-48](ROOM-BATCH-WATER-OUTSIDE-48.md): Room batches refused rooms whose cell water lies under or over everything the room places (water outside the room bounds)
- [ROOM-EMPTY-CELL-66](ROOM-EMPTY-CELL-66.md): Four expansion interior cells with no scenery were refused by the room batches stage as having no placement to convert
- [ROOM-OBJECTS-MISSING-62](ROOM-OBJECTS-MISSING-62.md): In the Andrano Ancestral Tomb only the doors can be used: no containers, items or creatures
- [ROOM-VAI000-PLACEMENT-MODEL-UNLISTED-72](ROOM-VAI000-PLACEMENT-MODEL-UNLISTED-72.md): The Vivec Arena Pit cannot be loaded in v0.0.72-dev6: one of its placements names a model its room record does not list
- [ROOMS-SET-ASIDE-NOT-BUILT-67](ROOMS-SET-ASIDE-NOT-BUILT-67.md): Rooms that no door leads to are set aside and not built, although a script, a teleport or travel can lead there
- [SCRIPTED-TARGETS-NOT-IN-IMAGE-68](SCRIPTED-TARGETS-NOT-IN-IMAGE-68.md): Outdoor objects that the game's scripts switch on and off (the Ghostfence's glow, the opening's barriers, parts of the Telvanni stronghold) are not in the built world at all
- [SEYDA-CONTAINERS-NOT-DRAWN-67](SEYDA-CONTAINERS-NOT-DRAWN-67.md): Seyda Neen's crates, barrels, chest and sacks are not drawn and cannot be opened
- [SEYDA-LANTERNS-MISSING-31](SEYDA-LANTERNS-MISSING-31.md): Seyda Neen lanterns light the night but are not in its maps
- [SKY-FLAT-PALETTE-DRIFT-41](SKY-FLAT-PALETTE-DRIFT-41.md): Exterior sky flat with no clouds: the sampled palette drifted and the shared cloud sky silently fell back to a one-colour placeholder
- [SOL-ACTORS-860-DEFERRED-76](SOL-ACTORS-860-DEFERRED-76.md): Solstheim's exterior store places 202 creatures and defers 860 levelled ones to a run-time roll that is not shown to happen
- [SOL-MODULE-CACHE-NOT-PICKLED-68](SOL-MODULE-CACHE-NOT-PICKLED-68.md): The Solstheim build module's world stage stopped at once: the shared unit cache it installs could not be handed to the converter's worker processes
- [SPELLS-NOT-NAMED-LEFT-OUT-OF-BUILD-74](SPELLS-NOT-NAMED-LEFT-OUT-OF-BUILD-74.md): Spells that no character, script, trap, birthsign or starting rule names are left out of the game's spell table
- [STAGE-READS-SELECTED-MASTERS-67](STAGE-READS-SELECTED-MASTERS-67.md): No build stage proves it read the game files the build selected, so a stage that reads only the base game goes unnoticed
- [SWIM-SINKS-BELOW-SURFACE-68](SWIM-SINKS-BELOW-SURFACE-68.md): A swimming player sinks back below the surface after swimming up: the crossing is swum fully under water
- [TORCH-PARTICLES-NOT-DRAWN-72](TORCH-PARTICLES-NOT-DRAWN-72.md): Torches, sconces, braziers and fire pits draw their flames but not their smoke, sparks and ash: indoors none of it, outdoors the smoke only
- [TP-LIST-MODULE-STORE-PLACES-68](TP-LIST-MODULE-STORE-PLACES-68.md): The teleport list leaves out the Solstheim places and beings of an image that holds the island
- [TP-LIST-UNBUILT-EXTERIORS-66](TP-LIST-UNBUILT-EXTERIORS-66.md): The teleport place list would list Solstheim places the image has no world for
- [TREE-SCALE-001](TREE-SCALE-001.md): Non-unit-scale tree sprites omitted; bounds too conservative
- [UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72](UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72.md): The Telvanni stronghold the player raises at Uvirith's Grave is missing from the build: none of its 33 parts is carried, so no stage of it can appear
- [VIVEC-CANTONS-NOT-DRAWN-32](VIVEC-CANTONS-NOT-DRAWN-32.md): In a v0.0.32 development build the Vivec cantons are not drawn: in St. Olms, in St. Delyn and looking at the city from the south and east only a flat grey plane is shown
- [VIVEC-HOVER-VERIFY-48](VIVEC-HOVER-VERIFY-48.md): Vivec (the god) floats in meditation: verify whether it is his animation over a grounded collision origin or an active effect
- [WORLD-SURVEY-EXPANSION-ATLAS-66](WORLD-SURVEY-EXPANSION-ATLAS-66.md): With both expansions selected the build stops in its world survey: a terrain subdivision outside the island's atlas

Related bugs in other categories:

- [CENSUS-BACK-TABLE-NOT-DRAWN-58](CENSUS-BACK-TABLE-NOT-DRAWN-58.md): The back-room table of the Census and Excise Office is not drawn
- [CENSUS-SHELF-PLATE-BAKED-67](CENSUS-SHELF-PLATE-BAKED-67.md): Census and Excise Office: a plate on the bookshelf is drawn as part of the room and cannot be taken, although in the original it is a separate item
- [CONTAINER-BRUSH-ROWS-67](CONTAINER-BRUSH-ROWS-67.md): The containers of the Imperial Prison Ship and the Census and Excise Office cannot be opened: drawn as brushes of their own, their use rows are skipped
- [FOCUS-BOX-UNDRAWN-ITEMS-58](FOCUS-BOX-UNDRAWN-ITEMS-58.md): The focus box showed for room items that the room does not draw, and the activate key then took nothing
- [HARVEST-INTERIOR-PICK-47](HARVEST-INTERIOR-PICK-47.md): Mushrooms inside interiors cannot be picked
- [HARVEST-ORGANIC-PLANTS-47](HARVEST-ORGANIC-PLANTS-47.md): Only the small mushrooms can be picked; every other harvestable plant is scenery
- [UI-INVENTORY-INTEGRATION-40](UI-INVENTORY-INTEGRATION-40.md): Inventory integration and safe world placement remain incomplete

<!-- END GENERATED CATEGORY -->
