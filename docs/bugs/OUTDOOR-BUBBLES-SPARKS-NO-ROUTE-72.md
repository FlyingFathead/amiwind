# OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72: Outdoors the bubbles of the ash mires, the sparks over lava and the Bloodmoon ritual effects are not drawn: no outdoor table carries bubbles, sparks or other particle kinds

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 21 December 2026, in v0.0.75 |
| Last checked | 8 December 2026 14:31 UTC, in v0.0.72-dev9, a report |
| Status reason | Not seen or checked since v0.0.72-dev9 (7 releases); the last look: a return, 8 December 2026. Its last fix step: shipped, v0.0.72-dev10 (3fc6217e9, build 2026_12_08_v0.0.72-dev10_full-v0.0.72-dev10_3fc6217), 8 December 2026. Came back 1 time; last between v0.0.72-dev9 and v0.0.72-dev9. |
| Filed | By a worker, on 7 December 2026 at 18:13 UTC, in v0.0.72-dev7 |
| Closed | Not closed |
| Reopened | &bull; 8 December 2026, 14:31 UTC, version v0.0.72-dev9 |
| Where | Outdoors: 78 ash mire bubblers (terrain_ashmire_02 reference 246358, exterior cell 7,15, at 59835.8 127467.6 1007.7, master placement), 6 lava spark statics (ex_lavaspark03 reference 396587, cell 8,0), the Skaal ritual activators of Solstheim, the fire lake of Lake Fjalding |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 December 2026, in v0.0.72-dev7 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.72-dev9 (last seen) |
| Severity | medium: Regressed in v0.0.72-dev9 (was low): The bubbling of the ash mires, the sparks over lava and the ritual effects are missing; the places themselves are drawn |
| Family | Content silently missing from a build (`build-content-missing`) |
| Feature | World effects (`world-effects`) |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between v0.0.72-dev9 (df3b7ba) and v0.0.72-dev9 (31b8eb4) |
| Playtest version | v0.0.72-dev7 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | not in game (found by reading the v0.0.72-dev7 build's outdoor effect tables against the masters' placements and the original models' particle systems) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.72-dev10 (f742f7bbb, after v0.0.72-dev9) | 2026-12-08 | gate 17163 (tests/aga_efx_test.c thrown_apart, tests/test_effect_kinds.py ThrownApart) and a replay of the engine row choice over 4,165,248 views of the rooms and outdoor cells of the v0.0.72-dev8 and v0.0.72-dev9 builds and a test build with the lava river steam sparks | The lava sparks and the Sotha Sil lights sparks are chosen apart from the steam, smoke and mist rows (277bc8a18, aw_efx_apart 1): every other row is chosen, emits and is budgeted exactly as in a view without them. In the replay 0 rows are pushed out of the 16 nearest and 0 other rows get fewer sprites; the steam of the Dome of Serlyn, which had no sprite in 38.7 % of its views with the sparks among the 16, keeps its sprites, and no spark row of the v0.0.72-dev9 data loses one. Not yet built or seen in play. |
| shipped | the v0.0.72-dev10 snapshot build | v0.0.72-dev10 (3fc6217e9, build 2026_12_08_v0.0.72-dev10_full-v0.0.72-dev10_3fc6217) | 2026-12-08 22:21 +0200 | the delivered build's commit 3fc6217e9 holds the fix commit f742f7bbb (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-07 | v0.0.72-dev7 | noticed | v0.0.72-dev7 | - | - | - | audit | - |
| 2026-12-07T18:13Z | v0.0.72-dev7 | filed | - | - | - | - | a worker | - |
| 2026-12-08 16:31 +0200 | v0.0.72-dev9 | seen again | - | - | - | - | - | Found in v0.0.72-dev9 by replaying how the engine picks the effect rows of a frame (not yet seen in play). |
| 2026-12-08T14:31Z | v0.0.72-dev9 | came back | 2026_12_08_v0.0.72-dev9_full-v0.0.72-dev9_31b8eb4 | `ri2fc7e42bc8` (interior, Tribunal; map file `maps/ri2fc7e42bc8.chim`) | - | - | a worker | Came back between v0.0.72-dev9 (df3b7ba) and v0.0.72-dev9 (31b8eb4). |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 8 December 2026, 14:31 UTC | v0.0.72-dev9 | Came back between v0.0.72-dev9 (df3b7ba) and v0.0.72-dev9 (31b8eb4) | `ri2fc7e42bc8` (interior, Tribunal; map file `maps/ri2fc7e42bc8.chim`) | Found in v0.0.72-dev9 by replaying how the engine picks the effect rows of a frame (not yet seen in play). |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-07: reported in v0.0.72-dev7
- 2026-12-08: Before the regression: fixed in source, v0.0.72-dev9 (ea7e90a36) (a gated commit; gate 16992 (tests/aga_efx_test.c version_two_rules, tests/test_effect_kinds.py Motion and Places) and a bake of the effect table on the game data: Part of ...
- 2026-12-08: Before the regression: fixed in source, v0.0.72-dev9 (c9fcc860f) (a gated commit; gate 16993 (tests/aga_efx_test.c version_two_rules, the ring; tests/test_effect_kinds.py Motion; tests/test_room_effects.py MovingTests) and a bake of the ...
- 2026-12-08: Before the regression: fixed in source, v0.0.72-dev9 (df3b7ba7a) (a gated commit; gate 16995 (all six parts; tests/aga_efx_test.c, test_effect_kinds.py, test_room_effects.py) and a bake on the game data: The lava sparks (ex_lavaspark03 and ...
- 2026-12-08: fixed in source: a gated commit, v0.0.72-dev10 (f742f7bbb, after v0.0.72-dev9); gate 17163 (tests/aga_efx_test.c thrown_apart, tests/test_effect_kinds.py ThrownApart) and a replay of the engine row choice over 4,165,248 views of the rooms and outdoor cells of the v0.0.72-dev8 and v0.0.72-dev9 builds and a test build with the lava river steam sparks: The lava sparks and the Sotha Sil lights sparks are chosen apart from the steam, smoke and mist rows (277bc8a18, aw_efx_apart 1): every other row is chosen, emits and is budgeted exactly as in a view without them.
- 2026-12-08 13:37 +0200: Before the regression: shipped, v0.0.72-dev9 (31b8eb483, build 2026_12_08_v0.0.72-dev9_full-v0.0.72-dev9_31b8eb4) (the v0.0.72-dev9 snapshot build; the delivered build's commit 31b8eb483 holds the fix commits ea7e90a36, c9fcc860f ...
- 2026-12-08 16:31 +0200: seen again in v0.0.72-dev9: Found in v0.0.72-dev9 by replaying how the engine picks the effect rows of a frame (not yet seen in play).
- 2026-12-08 16:31 +0200: v0.0.72-dev9: Came back in v0.0.72-dev9 after its fix (v0.0.72-dev9, closed internally) did not hold: Found in v0.0.72-dev9 by replaying how the engine picks the effect rows of a frame (not yet seen in play).
- 2026-12-08 22:21 +0200: shipped: the v0.0.72-dev10 snapshot build, v0.0.72-dev10 (3fc6217e9, build 2026_12_08_v0.0.72-dev10_full-v0.0.72-dev10_3fc6217); the delivered build's commit 3fc6217e9 holds the fix commit f742f7bbb (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it
- 2026-12-08T14:31Z: came back in v0.0.72-dev9 (closed internally in v0.0.72-dev9 before): Found in v0.0.72-dev9 by replaying how the engine picks the effect rows of a frame (not yet seen in play).

<!-- END GENERATED TIMELINE -->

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
- [INTERIOR-PLACED-ITEMS-47](INTERIOR-PLACED-ITEMS-47.md): Takeable and movable items and containers in converted interiors are not live objects (placed items are left out)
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

<!-- END GENERATED CATEGORY -->
