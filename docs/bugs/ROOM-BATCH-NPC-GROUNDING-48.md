# ROOM-BATCH-NPC-GROUNDING-48: the residents of rooms no town list holds have no grounding class

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 November 2026, in v0.0.66 |
| Last checked | 15 November 2026, in v0.0.66-dev2, a build, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed by a build, v0.0.66-dev2 (3988c6e4, build 2026_11_14_v0.0.66-dev2_full), 15 November 2026. |
| Filed | By a build check, on 24 October 2026, time not recorded, in v0.0.48 |
| Closed | By someone not recorded, on 17 November 2026, time not recorded, in v0.0.66; the maintainer's approval not recorded; fixed (85255fd) |
| Reopened | &bull; 14 November 2026, 00:06 UTC, version v0.0.66-dev2 |
| Where | config/actor_grounding.json; tools/actor_grounding_census.py (exterior only) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 23 October 2026, in v0.0.48-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.66-dev2 |
| Severity | critical: Regressed in v0.0.66-dev2 (was high): every batch past the rooms the towns list is refused until its residents are classified |
| Family | Content silently missing from a build (`build-content-missing`) |
| Fix commit | `85255fdf` |
| Planning item | `REGISTER-STALE-SWEEP-66` |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between v0.0.48-dev2 (commit not recorded) and v0.0.66-dev2 (commit not recorded) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source f2b9693, engine f2b9693, CHIM world f2b9693 |
| CHIM engine version | CHIM 0.2.1, engine f2b9693, world format 0.12 |
| Platform or emulator | not in game (a builder stage refuses the batch; nothing reaches the game) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.66-dev2 (85255fdf) | 2026-11-14 | tools/actor_grounding_census.py measures the rooms the build converts; the expansions' classes in a file beside the base game's; the build preflight checks every room resident before any stage | every resident of the selected masters' rooms has a grounding class, so the room batches stage no longer stops on an unclassified resident |
| shipped | the v0.0.66-dev2 release build | v0.0.66-dev2 (3988c6e4, build 2026_11_14_v0.0.66-dev2_full) | 2026-11-15 | the delivered dev2 build holds the commit (its source commit is a descendant of the fix) | a numbered build carries the fix |
| confirmed by a build | the v0.0.66-dev2 and later chain builds | v0.0.66-dev2 (3988c6e4, build 2026_11_14_v0.0.66-dev2_full) | 2026-11-15 | the chim-room-batches stage ran in full (1,059 room units, 2,147 resident bakes) and the build was delivered; every later dev build reused or ran the stage without a refusal | a builder-only fix: the stage that was refused runs to its end, nothing changes in play |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-23 | v0.0.48-dev2 | noticed | source | - | - | - | build | - |
| 2026-10-24 | v0.0.48 | filed | - | - | - | - | a build check | - |
| 2026-11-14T00:06Z | v0.0.66-dev2 | came back | not recorded | - | - | - | someone not recorded | Came back between v0.0.48-dev2 (commit not recorded) and v0.0.66-dev2 (commit not recorded). |
| 2026-11-17 | v0.0.66 | fixed | 85255fd | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |
| unknown | v0.0.48-dev2 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 14 November 2026, 00:06 UTC | v0.0.66-dev2 | Came back between v0.0.48-dev2 (commit not recorded) and v0.0.66-dev2 (commit not recorded) | not recorded | Seen again with both expansions on: the room batches stage stopped on 179 NPCs in 78 Tribunal and Bloodmoon rooms without a class; the list had gained their rooms, not their classes |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-23: reported in v0.0.48-dev2
- 2026-11-14: fixed in source: a gated commit, v0.0.66-dev2 (85255fdf); tools/actor_grounding_census.py measures the rooms the build converts; the expansions' classes in a file beside the base game's; the build preflight checks every room resident before any stage: every resident of the selected masters' rooms has a grounding class, so the room batches stage no longer stops on an unclassified resident
- 2026-11-14T00:06Z: came back in v0.0.66-dev2 (fixed in v0.0.48-dev2 before): Seen again with both expansions on: the room batches stage stopped on 179 NPCs in 78 Tribunal and Bloodmoon rooms without a class; the list had gained their rooms, not their classes
- 2026-11-15: shipped: the v0.0.66-dev2 release build, v0.0.66-dev2 (3988c6e4, build 2026_11_14_v0.0.66-dev2_full); the delivered dev2 build holds the commit (its source commit is a descendant of the fix): a numbered build carries the fix
- 2026-11-15: confirmed by a build: the v0.0.66-dev2 and later chain builds, v0.0.66-dev2 (3988c6e4, build 2026_11_14_v0.0.66-dev2_full); the chim-room-batches stage ran in full (1,059 room units, 2,147 resident bakes) and the build was delivered; every later dev build reused or ran the stage without a refusal: a builder-only fix: the stage that was refused runs to its end, nothing changes in play

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.66-dev2 (14 November 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 14 November 2026 (came back in v0.0.66-dev2)](#status-14-november-2026-came-back-in-v0066-dev2)
- [Status: 23 October 2026](#status-23-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [What was done](#what-was-done)
- [Verification](#verification)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 14 November 2026 (came back in v0.0.66-dev2)

Seen again in the v0.0.66-dev2 build, the first with both expansions on by default: the room batches stage stopped
before its first room on 179 resident NPCs in 78 Tribunal and Bloodmoon rooms without a grounding class. The room list
had gained the expansions' rooms as layer batches (eb32036b) but the classes file had not been made again, and the
census that makes it refused: it asked the interior reader for every room of the list whatever the selected masters,
so with the base game alone it stopped on the first expansion room, a Mournhold district that the room stage sets
aside as an exterior ([INTERIOR-NO-AMBI-66](INTERIOR-NO-AMBI-66.md)).

Fixed on the v0.0.66 line, not yet in a build:

- `tools/actor_grounding_census.py --rooms` measures the rooms the build converts, by the build's own rules: the
  batches of the selected masters only, and the cells flagged "behave like exterior" set aside by the same code the
  stage runs (`chim_room_batches.exterior_like_rooms`), each named with its master. `--write-rooms` measures the whole
  list with every master it names (the two room files below hold the whole list) and refuses a master selection that
  would leave a layer out.
- The classes now cover 1,323 rooms and 3,637 references: 3,422 on the floor, 157 authored dead, 56 kept off the floor
  and 2 with no floor under them, kept where the game puts them. The base game's 3,007 references keep exactly their
  classes; 356 references are Tribunal's (one of them in a base-game room, Ebonheart's Grand Council Chambers) and 274
  Bloodmoon's. The expansions' references kept off the floor: four creatures in Old Mournhold and the Sotha Sil halls,
  two draugr and a frost atronach, three ice trolls in the Caverns of Karstaag and a werewolf of the Mortrag Glacier
  maze; with no floor under them, a smuggler in the Royal Palace and the other maze werewolf. Five Mournhold districts
  are set aside, as the stage sets them aside.
- The expansions' references are in a file of their own, `config/actor_grounding_rooms_layers.json`, which
  `tools/actor_grounding.py` reads together with the base game's `config/actor_grounding_rooms.json`. The base game's
  file keeps its bytes. Written into it, the new classes also moved the key of every actor ground-fit unit, whose code
  names that file; in a file of their own they move only the keys of the 13 stages that look up a room class (the
  CHIM world, the towns and the image among them, their units restored from the unit cache) and no unit key.
- The build preflight checks every NPC and creature resident of every room the room batches convert, with the selected
  expansions, before any stage: about 6 seconds with both expansions, 2 with the base game alone. With the classes of
  before it names 627 unclassified references in 135 rooms in the first minute instead of 14 minutes in.

## Status: 23 October 2026

Fixed in v0.0.48-dev2 (branch v0.0.48-room-grounding), by rule rather than by a class per NPC: every NPC and
creature reference of every room of the list is classified per reference from the game data, by the maintainer's rule
of 22 October 2026 (actors start where the game puts them; see
[room residents by rule](../NPC_GROUND_CONTACT.md#room-residents-by-rule)). `tools/actor_grounding_census.py --rooms`
measures the feet against the room's own floor (its placements' visible and collision triangles) and writes
`config/actor_grounding_rooms.json`; `tools/actor_grounding.py` reads it by reference number for an actor the policy
does not name. 1,134 rooms, 3,007 references: 2,819 on the floor, 143 authored dead, 45 kept off the floor (43
swimming or flying creatures and two NPCs, listed with their heights), none without a floor; 1,270 levelled lists
deferred. Measured in the stage on every batch: no batch is refused for grounding any more (Ald-ruhn's first batch,
refused before for 62 NPCs, converts its 28 rooms). Not yet seen in a build or in the game.

## Symptom

`--room-batches 5` (Ald-ruhn, part 1): the room batches stage converted the 27 rooms (56 s on 5.6 of 8 cores), then
stopped in the residents step: `Unclassified initial support state: tuundir`. The fail-fast check added on the branch
now lists the whole gap in 4 s: 62 resident NPCs in 22 of the 27 rooms.

## Where

`config/actor_grounding.json`, `tools/actor_grounding.py` `initial_state`, and the residents step
(`prepare_area.populate`).

## How it happened

The grounding policy (CHIM-ACTOR-GROUNDING-POLICY-36) is an explicit list: every placed NPC is either standing on the
ground or a documented exception, and nothing is guessed. `tools/actor_grounding_census.py` fills the list by measuring
the exterior placements. Interior NPCs were added room by room when a town listed its rooms (the Arena Waistworks
precedent, be71cd90). Rooms by batch bring in hundreds of rooms no town lists, and their residents were never measured.

## What was done

Not a hand-made class per NPC (the plan above this fix): the rule the region frames use
(`tools/chim/region_actors.py`), per reference. Classes: `floor` (ordinary contact), `off_floor` and `no_floor`
(kept at the authored spot, `aw_ground_mode 1`, listed with the script), `authored_dead`. The tolerance is the
exterior census's (32 game units up, 128 down: the fitter's reach and `AW_NPCFloor`). The policy keeps its word for the
ids it names; one conflict is listed to check (a Hlaalu guard in Caldera Mine, 177 units above its floor, policy
ground).

## Verification

`tests/test_room_grounding.py` (synthetic rooms: standing, sitting on a chair, authored high with a script, no floor,
authored dead; the file holds no positions; lookup only by reference; the preflight passes with the file and still
refuses an actor neither names), `tests/test_room_batches.py` `GroundingPreflight`. In the stage on all 40 batches:
no grounding refusal.

v0.0.66-dev2: `tests/test_room_grounding_layers.py` (synthetic base and Tribunal masters with an exterior-like
district: the base game alone measures the base batches only, where the earlier census stopped on the district; with
Tribunal the district is set aside and named; `--write-rooms` holds the whole list and refuses a selection without a
layer; the build preflight names an unclassified room resident, passes with the written classes with and without the
expansion, and runs before any stage). On the game data: the build preflight finds no unclassified resident with both
expansions (3,637 references in 1,323 rooms) or with the base game alone (3,007 in 1,134), and the stage's own check
on its plan of the v0.0.66-dev2 build (1,124 rooms) finds none.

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
